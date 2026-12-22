"""Notifications Windows lues via UserNotificationListener, sans code d'interface."""
import queue
import threading
import time

_api = None
_api_loaded = False


def _load_api():
    global _api, _api_loaded
    if not _api_loaded:
        _api_loaded = True
        try:
            from winrt.runtime import ApartmentType, init_apartment
            from winrt.windows.foundation import Size
            from winrt.windows.storage.streams import DataReader
            from winrt.windows.ui.notifications import (
                KnownNotificationBindings, NotificationKinds)
            from winrt.windows.ui.notifications.management import (
                UserNotificationListener, UserNotificationListenerAccessStatus)
        except ImportError:
            _api = None
        else:
            _api = {
                "ApartmentType": ApartmentType,
                "init_apartment": init_apartment,
                "Size": Size,
                "DataReader": DataReader,
                "KnownNotificationBindings": KnownNotificationBindings,
                "NotificationKinds": NotificationKinds,
                "UserNotificationListener": UserNotificationListener,
                "AccessStatus": UserNotificationListenerAccessStatus,
            }
    return _api


class NotificationService:
    """Lit les notifications Windows dans un thread dédié et publie les changements."""

    CHECK_INTERVAL = 1.0
    SAFETY_POLL = 5.0
    LOGO_SIZE = 32
    MAX_LOGO_BYTES = 256 * 1024

    def __init__(self):
        self.events = queue.Queue()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._removals = queue.Queue()
        self._thread = None
        self._access_op = None
        self._listener = None
        self._token = None
        self._subscribed = False
        self._started = False
        self._request_failed = False
        self._read_failed = False
        self._known = set()
        self._baseline = False

    def start(self):
        """À appeler depuis le thread de l'interface : demande l'accès sans bloquer."""
        if self._started:
            return
        api = _load_api()
        if api is None:
            self._publish(("access", "unavailable"))
            return
        self._started = True
        self._thread = threading.Thread(
            target=self._run, name="HaloDockWindowsNotifications", daemon=True)
        self._thread.start()
        try:
            listener = api["UserNotificationListener"].current
            operation = listener.request_access_async()
            self._access_op = operation
            operation.completed = self._access_requested
        except Exception:
            self._request_failed = True
            self._wake.set()

    def remove(self, notification_id):
        """Retire une notification précise, jamais l'historique complet."""
        if not self._started:
            return
        self._removals.put(notification_id)
        self._wake.set()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def _publish(self, event):
        self.events.put(event)

    def _access_requested(self, operation, status):
        # Rappel WinRT sur un thread système : réveiller le travailleur suffit.
        self._wake.set()

    def _run(self):
        api = _load_api()
        try:
            api["init_apartment"](api["ApartmentType"].MULTI_THREADED)
        except Exception:
            pass
        try:
            listener = api["UserNotificationListener"].current
        except Exception:
            self._publish(("access", "unavailable"))
            return
        self._listener = listener
        self._subscribe(listener)
        last_access = None
        last_read = 0.0
        try:
            while not self._stop.is_set():
                woken = self._wake.wait(self.CHECK_INTERVAL)
                if self._stop.is_set():
                    break
                self._wake.clear()
                self._process_removals(listener)
                try:
                    access = self._access_name(api, listener.get_access_status())
                except Exception:
                    access = "error"
                if access == "unspecified" and self._request_failed:
                    access = "request_failed"
                if access != last_access:
                    last_access = access
                    self._publish(("access", access))
                    if access != "allowed":
                        self._known.clear()
                        self._baseline = False
                        self._read_failed = False
                        last_read = 0.0
                if access != "allowed":
                    continue
                now = time.monotonic()
                if not self._subscribed or woken or now - last_read >= self.SAFETY_POLL:
                    self._read(api, listener)
                    last_read = time.monotonic()
        finally:
            if self._subscribed and self._token is not None:
                try:
                    listener.remove_notification_changed(self._token)
                except Exception:
                    pass
            self._subscribed = False

    def _subscribe(self, listener):
        try:
            self._token = listener.add_notification_changed(self._on_changed)
        except Exception:
            self._subscribed = False
            return
        self._subscribed = True

    def _on_changed(self, sender, args):
        # Rappel WinRT : ne jamais toucher à l'interface ici, seulement réveiller.
        self._wake.set()

    def _process_removals(self, listener):
        while True:
            try:
                notification_id = self._removals.get_nowait()
            except queue.Empty:
                return
            try:
                listener.remove_notification(int(notification_id))
            except Exception:
                pass

    @staticmethod
    def _access_name(api, status):
        access = api["AccessStatus"]
        if status == access.ALLOWED:
            return "allowed"
        if status == access.DENIED:
            return "denied"
        return "unspecified"

    def _read(self, api, listener):
        try:
            items = listener.get_notifications_async(api["NotificationKinds"].TOAST).get()
        except Exception:
            if not self._read_failed:
                self._read_failed = True
                self._publish(("error", "read"))
            return
        if self._read_failed:
            self._read_failed = False
            self._publish(("error", ""))
        current = {}
        for item in items:
            try:
                notice = self._extract(item, api)
            except Exception:
                continue
            if notice is not None:
                current[notice["id"]] = notice
        added = [key for key in current if key not in self._known]
        removed = [key for key in self._known if key not in current]
        self._known = set(current)
        if not self._baseline:
            # Premier passage : les notifications déjà présentes ne s'affichent pas.
            self._baseline = True
            return
        for key in removed:
            self._publish(("removed", key))
        added.sort(key=lambda key: current[key]["date"])
        for key in added:
            self._publish(("added", current[key]))

    def _extract(self, item, api):
        notification_id = int(item.id)
        date = item.creation_time.isoformat()
        app_name, logo = "Application", None
        try:
            app_info = item.app_info
            display = app_info.display_info if app_info is not None else None
            if display is not None:
                try:
                    app_name = (display.display_name or "").strip() or app_name
                except Exception:
                    pass
                try:
                    logo = self._read_logo(display, api)
                except Exception:
                    logo = None
            if app_name == "Application" and app_info is not None:
                try:
                    model_id = (app_info.app_user_model_id or "").split("!")[0].strip()
                    if model_id:
                        app_name = model_id
                except Exception:
                    pass
        except Exception:
            pass
        title, body = "", ""
        binding = None
        try:
            visual = item.notification.visual
            if visual is not None:
                binding = visual.get_binding(api["KnownNotificationBindings"].toast_generic)
        except Exception:
            binding = None
        if binding is not None:
            try:
                texts = []
                for element in binding.get_text_elements():
                    try:
                        text = (element.text or "").strip()
                    except Exception:
                        text = ""
                    if text:
                        texts.append(text)
                if texts:
                    title = texts[0]
                    body = "\n".join(texts[1:])
            except Exception:
                pass
        return {"id": notification_id, "date": date, "app": app_name, "logo": logo,
                "title": title, "body": body}

    def _read_logo(self, display, api):
        reference = display.get_logo(api["Size"](self.LOGO_SIZE, self.LOGO_SIZE))
        if reference is None:
            return None
        stream = reference.open_read_async().get()
        if stream is None:
            return None
        reader = None
        try:
            size = int(stream.size)
            if size <= 0 or size > self.MAX_LOGO_BYTES:
                return None
            reader = api["DataReader"](stream.get_input_stream_at(0))
            reader.load_async(size).get()
            buffer = reader.read_buffer(size)
            return bytes(memoryview(buffer))
        finally:
            if reader is not None:
                try:
                    reader.close()
                except Exception:
                    pass
            try:
                stream.close()
            except Exception:
                pass
