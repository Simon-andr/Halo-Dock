"""Rappels et notifications affichés dans la capsule."""
import base64
from collections import deque
from datetime import datetime, timedelta, date
import math
import queue
import time
import tkinter as tk


class Notifications:
    def init_notifications(self):
        self.notice_queue = deque()
        self.notice_history = list(self.org.data.get("notice_history", []))[:50]
        self.notice_seen = set(self.org.data.get("notice_seen", []))
        self.current_notice = None
        self.notice_until = 0
        self.next_reminder_check = 0
        self.notice_page = 0
        self.notice_unread = False
        self.notice_error = ""
        self.windows_notice_access = ""
        self.windows_notice_message = ""
        self.windows_notice_error = ""
        self.windows_notice_service = None

    def init_windows_notifications(self):
        from notification_service import NotificationService
        self.windows_notice_service = NotificationService()
        # La demande d'accès WinRT part du thread de l'interface, sans attente bloquante.
        self.windows_notice_service.start()

    def poll_windows_notifications(self):
        service = self.windows_notice_service
        if not service:
            return
        while True:
            try:
                event = service.events.get_nowait()
            except queue.Empty:
                break
            kind = event[0]
            if kind == "access":
                self.windows_notice_access = event[1]
                if event[1] == "allowed":
                    self.windows_notice_message = ""
                    self.windows_notice_error = ""
                elif event[1] == "denied":
                    self.windows_notice_message = (
                        "Accès aux notifications Windows refusé. Ouvrez Paramètres > Système > "
                        "Notifications, activez « Accès aux notifications à partir d’autres "
                        "applications » pour Halo Dock, puis relancez Halo Dock.")
                    self.queue_windows_info(
                        "Notifications Windows",
                        "Accès refusé. Autorisez Halo Dock dans les paramètres Windows.",
                        "inbox")
                elif event[1] == "unspecified":
                    self.windows_notice_message = (
                        "Demande d’accès aux notifications Windows en attente. "
                        "Acceptez la demande affichée par Windows.")
                elif event[1] == "request_failed":
                    self.windows_notice_message = (
                        "Impossible de demander l’accès aux notifications Windows. "
                        "Vérifiez les paramètres de notifications de Windows.")
                elif event[1] == "error":
                    self.windows_notice_message = (
                        "Notifications Windows indisponibles pour le moment. "
                        "Vérifiez les paramètres de notifications de Windows.")
                else:
                    self.windows_notice_message = (
                        "Notifications Windows indisponibles. Installez les dépendances avec : "
                        "python -m pip install -r requirements.txt")
                    self.queue_windows_info(
                        "Notifications Windows",
                        "Indisponibles. Installez les dépendances winrt.",
                        "inbox")
            elif kind == "added":
                self.queue_windows_notification(event[1])
            elif kind == "removed":
                self.drop_windows_notification(event[1])
            elif kind == "error":
                self.windows_notice_error = (
                    "Lecture des notifications Windows impossible." if event[1] else "")

    def queue_windows_notification(self, notice):
        photo = None
        logo = notice.get("logo")
        if logo:
            try:
                photo = tk.PhotoImage(data=base64.b64encode(logo))
                # get_logo peut renvoyer un grand PNG (souvent 300 px) : réduire sans dépendance.
                factor = max(1, math.ceil(max(photo.width(), photo.height()) / 32))
                if factor > 1:
                    photo = photo.subsample(factor, factor)
            except (tk.TclError, ValueError, TypeError):
                photo = None
        entry = {"kind": "windows", "id": notice["id"],
                 "title": notice.get("title", ""), "detail": notice.get("body", ""),
                 "app": notice.get("app") or "Application", "photo": photo,
                 "target": None, "duration": 5, "at": ""}
        # Jamais ajouté à notice_history ni au fichier organizer.json.
        self.notice_queue.append(entry)

    def queue_windows_info(self, title, detail, target):
        self.notice_queue.append({"title": title, "detail": detail, "target": target,
                                  "at": "", "duration": 10})

    def drop_windows_notification(self, notification_id):
        notice = self.current_notice
        if notice and notice.get("kind") == "windows" and notice.get("id") == notification_id:
            if self.mode == "notice":
                self.dismiss_notice(remove=False)
            else:
                self.current_notice = None
        self.notice_queue = deque(
            item for item in self.notice_queue
            if not (item.get("kind") == "windows" and item.get("id") == notification_id))

    def windows_notice_status(self):
        if self.windows_notice_access not in ("", "allowed"):
            return self.windows_notice_message
        return self.windows_notice_error

    def windows_notice_color(self):
        if self.windows_notice_access == "unspecified":
            return "#ff9f0a"
        if self.windows_notice_access not in ("", "allowed") or self.windows_notice_error:
            return "#ff6969"
        return "#a1a1a6"

    def notify(self, title, detail, target=None, key=None):
        if key and key in self.notice_seen:
            return
        if key:
            self.notice_seen.add(key)
        notice = {"title": title, "detail": detail, "target": target,
                  "at": datetime.now().isoformat(timespec="minutes")}
        self.notice_queue.append(notice)
        self.notice_unread = True
        self.notice_history.insert(0, notice)
        del self.notice_history[50:]
        try:
            seen = sorted(self.notice_seen)[-3000:]
            self.org.commit(lambda data: data.update(notice_history=self.notice_history, notice_seen=seen))
        except OSError:
            pass

    def check_reminders(self):
        now = datetime.now()
        for event in self.org.items("events"):
            try:
                day = date.fromisoformat(event["date"])
                hour = datetime.strptime(event.get("time") or "09:00", "%H:%M").time()
                start = datetime.combine(day, hour)
                if start-timedelta(minutes=5) <= now <= start+timedelta(minutes=5):
                    key = f"event:{event['id']}:{start.isoformat()}"
                    self.notify("Événement bientôt", event["title"] + " · " + start.strftime("%H:%M"),
                                "calendar:"+day.isoformat(), key)
            except (ValueError, KeyError, TypeError):
                continue
        for task in self.org.items("tasks"):
            if task.get("done") or task.get("date") != now.date().isoformat() or now.hour < 9:
                continue
            self.notify("Tâche à faire", task.get("title", ""), "tasks",
                        "task:"+task["id"]+":"+task["date"])

    def poll_notifications(self):
        now = time.monotonic()
        if now >= self.next_reminder_check:
            self.check_reminders()
            self.next_reminder_check = now + 15
        if self.current_notice:
            if self.mode != "notice":
                self.notice_queue.appendleft(self.current_notice)
                self.current_notice = None
            elif now >= self.notice_until:
                x, y = self.root.winfo_pointerxy()
                rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
                if rx <= x < rx+self.w and ry <= y < ry+self.h:
                    self.notice_until = now + 2
                else:
                    self.dismiss_notice(remove=False)
        if (self.notice_queue and not self.current_notice and not self.expanded
                and self.mode == "home" and not self.drag):
            self.current_notice = self.notice_queue.popleft()
            self.notice_until = now + self.current_notice.get("duration", 10)
            self.show_panel("notice")

    def draw_notice(self):
        notice = self.current_notice
        if not notice:
            return
        self.label(26, 22, "Notification", 10, "#a1a1a6", "w", True)
        self.label(450, 22, "×", 16, "#a1a1a6")
        self.actions.append((430, 3, 474, 40, "notice:dismiss"))
        if notice.get("kind") == "windows":
            self.draw_windows_notice(notice)
            return
        self.roundrect(24, 44, 432, 70, 18, "#1c1c1e")
        self.label(42, 63, self.fit(notice["title"], 392, 12, True), 12, "#ffffff", "w", True)
        self.label(42, 91, self.fit(notice["detail"].replace("\n", " "), 390, 10),
                   10, "#a1a1a6", "w")
        if notice.get("target"):
            self.button(160, 126, 160, 32, "Ouvrir", "notice:open", True)
        else:
            self.button(160, 126, 160, 32, "Fermer", "notice:dismiss")

    def draw_windows_notice(self, notice):
        c = self.canvas
        self.roundrect(24, 44, 432, 78, 18, "#1c1c1e")
        photo = notice.get("photo")
        if photo is not None:
            c.create_image(56, 83, image=photo)
        else:
            self.roundrect(40, 67, 32, 32, 9, "#2c2c2e")
            self.label(56, 83, (notice.get("app") or "?")[:1].upper(), 12, "#ffffff", bold=True)
        app = self.fit(notice.get("app") or "Application", 354, 9, True)
        title = self.fit(notice.get("title") or notice.get("app") or "Notification", 354, 12, True)
        body = " ".join((notice.get("detail") or "").split())
        body = self.fit(body or "Notification sans texte", 354, 10)
        self.label(84, 59, app, 9, "#a1a1a6", "w", True)
        self.label(84, 78, title, 12, "#ffffff", "w", True)
        self.label(84, 98, body, 10, "#a1a1a6", "w")
        self.button(160, 130, 160, 32, "Fermer", "notice:dismiss")

    def draw_inbox(self):
        self.panel_header("Notifications")
        self.button(208, 7, 144, 29, "Tout effacer", "notice:clear")
        self.button(368, 7, 96, 29, "Aperçu", "notice:demo")
        history = self.notice_history
        self.notice_page = min(self.notice_page, max(0, (len(history)-1)//5))
        message = self.windows_notice_status()
        if not history:
            if message:
                self.canvas.create_text(240, 150, text=message, width=408,
                                        fill=self.windows_notice_color(),
                                        font=self.ui_font(10), justify="center")
            else:
                self.label(240, 150, "Aucune notification", 12, "#a1a1a6")
        for index, notice in enumerate(history[self.notice_page*5:self.notice_page*5+5]):
            y = 68 + index*48
            self.roundrect(24, y-18, 432, 40, 16, "#1c1c1e")
            self.label(38, y-6, self.fit(notice["title"], 370, 10, True), 10, "#ffffff", "w", True)
            self.label(38, y+10, self.fit(notice["detail"], 390, 9), 9, "#a1a1a6", "w")
            self.actions.append((24, y-18, 456, y+22, f"notice:history:{self.notice_page*5+index}"))
        if len(history) > 5 and not message:
            self.button(150, 300, 42, 28, "‹", "notice:prev")
            self.label(240, 314, f"{self.notice_page+1}/{(len(history)+4)//5}", 9, "#a1a1a6")
            self.button(288, 300, 42, 28, "›", "notice:next")
        if message:
            self.canvas.create_text(240, 318, text=message, width=408,
                                    fill=self.windows_notice_color(),
                                    font=self.ui_font(9), justify="center")
        elif self.notice_error:
            self.label(240, 338, self.fit(self.notice_error, 420, 9), 9, "#ff6969")

    def dismiss_notice(self, remove=True):
        notice = self.current_notice
        self.current_notice = None
        if (remove and notice and notice.get("kind") == "windows"
                and self.windows_notice_service):
            self.windows_notice_service.remove(notice["id"])
        self.show_panel("home")
        self.collapse()

    def open_notice(self, notice):
        target = notice.get("target")
        self.current_notice = None
        if not target:
            self.show_panel("home")
            return
        if target.startswith("calendar:"):
            self.org_day = date.fromisoformat(target.split(":", 1)[1])
            self.org_month = self.org_day.replace(day=1)
            self.event_page = 0
            target = "calendar"
        self.show_panel(target)

    def notice_action(self, action):
        parts = action.split(":")
        if parts[1] == "dismiss":
            self.dismiss_notice()
        elif parts[1] == "inbox":
            self.notice_page = 0
            self.notice_unread = False
            self.show_panel("inbox")
        elif parts[1] == "demo":
            self.notify("Halo Dock", "Voici l’aperçu d’une notification.")
            self.show_panel("home")
            self.collapse()
        elif parts[1] == "clear":
            try:
                self.org.commit(lambda data: data.update(notice_history=[]))
                self.notice_history.clear()
                self.notice_queue.clear()
                self.notice_unread = False
                self.notice_page = 0
                self.notice_error = ""
            except OSError as exc:
                self.notice_error = str(exc)
            self.draw()
        elif parts[1] == "open" and self.current_notice:
            self.open_notice(self.current_notice)
        elif parts[1] == "history":
            self.open_notice(self.notice_history[int(parts[2])])
        elif parts[1] in ("prev", "next"):
            self.notice_page = max(0, self.notice_page + (1 if parts[1] == "next" else -1))
            self.draw()
