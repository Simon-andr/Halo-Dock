"""Interface de connexion Google Agenda."""
import copy
import importlib.util
import queue
import threading
import time

from google_calendar import GoogleCalendar
from localization import tr


class GooglePanels:
    def init_google(self):
        self.google = GoogleCalendar(self.org.path.parent)
        self.google_busy = False
        self.google_status = ""
        self.google_auto = bool(self.org.data.get("google_auto", False))
        self.next_google_sync = time.monotonic() + 300

    def draw_google(self):
        self.label(25, 22, "‹", 19, "#ffffff")
        self.actions.append((8, 3, 43, 41, "org:google_back"))
        self.label(48, 22, "Google Agenda", 11, "#ffffff", "w", True)
        connected = self.google.token_file.exists()
        self.label(240, 56, "Compte connecté" if connected else "Compte non connecté", 11,
                   "#ffffff" if connected else "#a1a1a6", bold=True)
        if connected:
            self.button(84, 84, 312, 34, "Synchroniser les événements", "org:google_sync", True)
            self.button(84, 128, 312, 34, "Sync auto activée" if self.google_auto else "Activer la sync auto",
                        "org:google_auto", self.google_auto)
            self.button(132, 176, 216, 30, "Déconnecter de ce PC", "org:google_disconnect")
        else:
            self.button(84, 84, 312, 34, "Connecter mon compte Google", "org:google_connect", True)
        message = self.google_status or ("Les événements sont échangés avec l’agenda principal."
                                         if connected else "Connectez votre compte pour accéder à l’agenda.")
        self.canvas.create_text(240, 260, text=tr("Synchronisation en cours…" if self.google_busy else message),
                                width=420, fill="#a1a1a6", font=self.ui_font(10), justify="center")

    def google_action(self, action):
        if action == "google_back":
            self.show_panel("calendar")
            return
        if self.google_busy:
            return
        if action == "google_disconnect":
            try:
                self.google.disconnect()
                self.google_auto = False
                self.org.commit(lambda data: data.update(google_auto=False))
                self.google_status = "Compte déconnecté de ce PC."
            except OSError as exc:
                self.google_status = str(exc)
        elif action == "google_auto":
            try:
                self.org.commit(lambda data: data.update(google_auto=not self.google_auto))
                self.google_auto = not self.google_auto
                self.next_google_sync = time.monotonic() + 300
                self.google_status = "Synchronisation toutes les 5 minutes." if self.google_auto else "Sync auto désactivée."
            except OSError as exc:
                self.google_status = str(exc)
        elif action in ("google_connect", "google_sync"):
            if importlib.util.find_spec("google_auth_oauthlib") is None:
                self.google_status = "Installez les dépendances avec python -m pip install -r requirements-google.txt"
                self.draw()
                return
            if action == "google_connect" and not self.google.client_file.exists():
                self.google_status = "La configuration Google locale est introuvable."
                self.draw()
                return
            self.start_google_job(action)
        self.draw()

    def poll_google_auto(self):
        if (self.google_auto and not self.google_busy and self.google.token_file.exists()
                and time.monotonic() >= self.next_google_sync
                and (not self.expanded or self.mode in ("home", "calendar", "google"))):
            self.start_google_job("google_sync", automatic=True)

    def start_google_job(self, action, automatic=False):
        self.google_busy = True
        self.next_google_sync = time.monotonic() + 300
        self.google_status = ""
        result = queue.Queue()
        snapshot = copy.deepcopy(self.org.items("events"))
        state = copy.deepcopy(self.org.data.get("google", {}))
        def worker():
            try:
                value = self.google.connect() if action == "google_connect" else self.google.sync(snapshot, state)
                result.put((True, value))
            except Exception as exc:
                result.put((False, str(exc)))
        threading.Thread(target=worker, daemon=True).start()
        def poll():
            try:
                ok, value = result.get_nowait()
            except queue.Empty:
                self.root.after(200, poll)
                return
            self.google_busy = False
            if not ok:
                self.google_status = value[:240]
            elif action == "google_connect":
                self.google_status = "Compte connecté. Vous pouvez synchroniser."
                self.notify("Google Agenda", "Compte connecté.", "calendar")
            elif self.org.items("events") != snapshot:
                self.google_status = "Le calendrier local a changé pendant la synchronisation. Relancez-la."
            else:
                events, links, stats = value
                try:
                    self.org.commit(lambda data: data.update(events=events, google=links))
                    self.google_status = (f"{stats['importés']} importé(s), {stats['envoyés']} envoyé(s), "
                                          f"{stats['conflits']} conflit(s).")
                except OSError as exc:
                    self.google_status = str(exc)
            if self.mode == "google":
                self.draw()
        self.root.after(200, poll)
