"""Halo Dock — capsule de bureau pour Windows."""
import ctypes
from ctypes import wintypes
import math
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
from island_panels import IslandPanels
from organizer_panels import OrganizerPanels, ORG_MODES, ORG_PINNED
from google_panels import GooglePanels
from notifications import Notifications
from alarm_sound import AlarmSound
from timer_badge import badge_png
from dock_shortcut import DockShortcut
import localization
from localization import tr


BG = "#000000"
EDGE = "#272727"
TEXT = "#ffffff"
MUTED = "#a1a1a6"
ACCENT = "#ffffff"
PANEL = "#1c1c1e"
TRANSPARENT = "#ff00ff"
GOOGLE_EVENT = r"Local\HaloDockOpenGoogle"


def google_window_event(kernel, create=False):
    if create:
        kernel.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.CreateEventW.restype = wintypes.HANDLE
        return kernel.CreateEventW(None, False, False, GOOGLE_EVENT)
    kernel.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.OpenEventW.restype = wintypes.HANDLE
    return kernel.OpenEventW(2, False, GOOGLE_EVENT)


def single_instance():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, r"Local\HaloDockDesktopInstance")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        kernel.CloseHandle(handle)
        return None, kernel
    return handle, kernel


class Media:
    """Lire les sessions multimédias Windows avec PowerShell intégré."""
    PAUSE_DISPLAY_SECONDS = 300

    def __init__(self):
        self.state = ("", "", False)
        self.available = False
        self.source = ""
        self.pending_toggle = None
        self.paused_at = None
        self.status = "Connexion aux sessions Windows…"
        self.stop = threading.Event()
        self.process = None
        self.script = (Path(__file__).resolve().parent / "windows_media.ps1").read_text(encoding="utf-8-sig")
        self.shell = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) /
                         "System32/WindowsPowerShell/v1.0/powershell.exe")
        threading.Thread(target=self.run, daemon=True).start()

    @property
    def visible(self):
        return bool(self.state[0] and (self.state[2] or
                    (self.paused_at is not None and time.monotonic() - self.paused_at < self.PAUSE_DISPLAY_SECONDS)))

    def clear(self):
        self.state = ("", "", False)
        self.source = ""
        self.paused_at = None
        self.pending_toggle = None

    def launch(self):
        return subprocess.Popen(
            [self.shell, "-NoProfile", "-NonInteractive", "-Command", self.script],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    def run(self):
        delay = 5
        while not self.stop.is_set():
            received = False
            try:
                self.process = self.launch()
                if self.stop.is_set():
                    self.process.terminate()
                    break
                for line in self.process.stdout:
                    if self.stop.is_set():
                        break
                    try:
                        data = json.loads(line.lstrip("\ufeff").strip())
                    except (ValueError, TypeError):
                        if line.strip():
                            self.status = line.strip()[:500]
                        continue
                    if not isinstance(data, dict):
                        continue
                    if data.get("error"):
                        self.status = "Erreur Windows : " + data["error"]
                        self.available = False
                        break
                    received = True
                    delay = 5
                    self.available = True
                    playing = bool(data.get("playing"))
                    title, artist = data.get("title", ""), data.get("artist", "")
                    source = data.get("source", "")
                    same_track = (title, source) == (self.state[0], self.source)
                    if not title or data.get("playback") not in (4, 5):
                        self.clear()
                        self.status = "Aucune lecture multimédia active."
                        continue
                    if self.pending_toggle:
                        expected, expires = self.pending_toggle
                        if playing == expected or time.monotonic() >= expires:
                            self.pending_toggle = None
                        else:
                            playing = expected
                    if playing:
                        self.paused_at = None
                    elif same_track and self.state[2]:
                        self.paused_at = time.monotonic()
                    elif not same_track:
                        self.paused_at = None
                    self.source = source
                    self.state = (title, artist, playing)
                    self.status = ("Session détectée : " + self.source) if self.source else "Aucune session multimédia Windows détectée."
            except Exception as exc:
                self.status = "Erreur de connexion : " + str(exc)
            finally:
                if self.process:
                    if self.process.poll() is None:
                        self.process.terminate()
                    self.process.wait()
                    if self.process.stdout:
                        self.process.stdout.close()
            self.available = False
            self.clear()
            # Windows peut refuser la session en permanence. Garder l'interface
            # active et espacer les nouveaux démarrages de PowerShell.
            retry_at = time.monotonic() + delay
            while not self.stop.is_set() and time.monotonic() < retry_at:
                self.stop.wait(min(1.5, max(0, retry_at - time.monotonic())))
            if not received:
                delay = min(60, delay * 2)

    def fallback(self, clear_missing=False):
        try:
            from windows_titles import player_title
            result = player_title()
            if result:
                title, artist, source = result
                self.state = (title, artist, True)
                self.source = source
                self.available = False
                if clear_missing:
                    self.status = self.status.split(" · Titre lu")[0] + " · Titre lu dans la fenêtre du lecteur."
            elif clear_missing:
                self.source = ""
                self.state = ("", "", False)
        except Exception:
            if clear_missing:
                self.source = ""
                self.state = ("", "", False)

    @staticmethod
    def key(command):
        code = {"toggle": 0xB3, "next": 0xB0, "previous": 0xB1}[command]
        ctypes.windll.user32.keybd_event(code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(code, 0, 2, 0)

    def send(self, command):
        if command == "toggle":
            title, artist, playing = self.state
            self.pending_toggle = (not playing, time.monotonic() + 1.5)
            self.paused_at = time.monotonic() if playing else None
            self.state = (title, artist, not playing)
        # Les touches Windows répondent immédiatement sans lancer PowerShell.
        self.key(command)

    def close(self):
        self.stop.set()
        if self.process and self.process.poll() is None:
            self.process.terminate()


class HaloDock(IslandPanels, OrganizerPanels, GooglePanels, Notifications):
    def __init__(self, open_google=False, google_event=None):
        self.google_event = google_event
        self.root = tk.Tk()
        self.root.title("Halo Dock")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=TRANSPARENT)
        self.root.attributes("-transparentcolor", TRANSPARENT)
        self.canvas = tk.Canvas(self.root, bg=TRANSPARENT, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.media = Media()
        self.last_media_visible = False
        self.expanded = False
        self.deadline = None
        self.paused_remaining = None
        self.timer_duration = 0
        self.finished = False
        self.alarm = AlarmSound()
        self.actions = []
        self.fonts = {}
        self.wave_lines = []
        self.badge_image = None
        self.badge_progress = None
        self.draw_pending = None
        self.last_tick_state = None
        self.leave_job = None
        self.dock_hidden = False
        self.visibility_fraction = 1.0
        self.visibility_job = None
        self.visibility_animating = False
        self.shortcut_ready = False
        self.shortcut = DockShortcut()
        from audio_focus import AudioFocus
        self.audio_focus = AudioFocus(self.root)
        self.init_panels()
        self.org_modes = ORG_MODES
        self.init_organizer()
        self.init_google()
        self.init_notifications()
        self.init_windows_notifications()
        self.native_badge = None
        try:
            from native_badge import NativeBadge
            self.native_badge = NativeBadge(
                self.root, lambda: self.show_panel("countdown") if self.timer_active else None)
        except (OSError, AttributeError, ImportError, ValueError, TypeError, ctypes.ArgumentError):
            pass
        self.menu = tk.Menu(self.root, tearoff=False)
        self.language_menu = None
        self.build_menu()
        self.canvas.bind("<Enter>", self.enter)
        self.canvas.bind("<Leave>", self.leave)
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Button-3>", self.context)
        self.root.bind("<Escape>", lambda _: self.collapse())
        self.position()
        if open_google:
            self.show_panel("google")
        if self.google.token_file.exists():
            self.root.after(500, lambda: self.start_google_job("google_sync", automatic=True)
                            if not self.google_busy and self.google.token_file.exists() else None)
        self.tick()

    def build_menu(self):
        self.menu.delete(0, "end")
        if self.language_menu:
            self.language_menu.destroy()
        self.menu.add_command(label=tr("Minuteur personnalisé"), command=self.custom_timer)
        self.menu.add_command(label=tr("Annuler le minuteur"), command=self.cancel_timer)
        self.menu.add_command(label=tr("Diagnostic musique"), command=self.music_diagnostic)
        self.menu.add_command(label=tr("Masquer Halo Dock · Ctrl+Alt+H"), command=self.toggle_dock)
        self.language_menu = tk.Menu(self.menu, tearoff=False)
        self.language_menu.add_command(label="Français", command=lambda: self.change_language("fr"))
        self.language_menu.add_command(label="English", command=lambda: self.change_language("en"))
        self.menu.add_cascade(label="Langue / Language", menu=self.language_menu)
        self.menu.add_separator()
        self.menu.add_command(label=tr("Quitter Halo Dock"), command=self.close)

    def change_language(self, language):
        try:
            localization.set_language(language)
        except OSError:
            from tkinter import messagebox
            messagebox.showerror("Halo Dock", "Impossible d’enregistrer la langue. / Unable to save the language.", parent=self.root)
            return
        self.build_menu()
        self.position()
        self.draw()

    def position(self):
        heights = {"home": 294, "volume": 294, "timer": 310, "dial": 292,
                   "alarm": 216, "countdown": 180, "calendar": 402, "tasks": 375,
                   "notes": 334, "event_form": 245, "task_form": 209,
                   "google": 354, "notice": 178, "inbox": 344}
        if not self.media.visible:
            heights["home"] = 166
        body_w, body_h = (480, heights[self.mode]) if self.expanded else (250, 44)
        has_timer = self.timer_active
        w = body_w + (48 if has_timer else 0)
        h = body_h
        x = (self.root.winfo_screenwidth() - body_w) // 2
        self.w, self.h, self.body_w, self.body_h = w, h, body_w, body_h
        if not self.dock_hidden and not self.visibility_animating:
            self.root.geometry(f"{w}x{h}+{x}+0")

    def toggle_dock(self):
        if not self.shortcut_ready and not self.dock_hidden:
            from tkinter import messagebox
            messagebox.showwarning(tr("Raccourci indisponible"), tr("Ctrl+Alt+H est peut-être déjà utilisé par une autre application."), parent=self.root)
            return
        self.set_dock_hidden(not self.dock_hidden)

    def set_dock_hidden(self, hidden):
        if self.visibility_job:
            self.root.after_cancel(self.visibility_job)
            self.visibility_job = None
        self.dock_hidden = hidden
        self.visibility_animating = True
        if self.native_badge:
            self.native_badge.hide()
        if not hidden:
            self.root.deiconify()
            self.root.lift()
        start = self.visibility_fraction
        target = 0.0 if hidden else 1.0
        started = time.monotonic()
        def animate():
            t = min(1.0, (time.monotonic() - started) / 0.22)
            ease = t*t*(3-2*t)
            self.visibility_fraction = start + (target-start)*ease
            x = (self.root.winfo_screenwidth() - self.body_w) // 2
            height = max(1, round(self.h*self.visibility_fraction))
            self.root.geometry(f"{self.w}x{height}+{x}+0")
            self.root.attributes("-alpha", max(0.05, self.visibility_fraction))
            if t < 1:
                self.visibility_job = self.root.after(16, animate)
            else:
                self.visibility_job = None
                self.visibility_animating = False
                if hidden:
                    self.root.withdraw()
                    self.root.attributes("-alpha", 1.0)
                else:
                    self.position()
                    self.draw()
        animate()

    def enter(self, event=None):
        if event and not self.expanded and event.x >= self.body_w:
            return
        if self.leave_job:
            self.root.after_cancel(self.leave_job)
            self.leave_job = None
        if not self.expanded:
            self.expanded = True
            self.position()
            self.draw()

    def leave(self, _=None):
        if self.leave_job:
            self.root.after_cancel(self.leave_job)
        self.leave_job = self.root.after(250, self.check_leave)

    def check_leave(self):
        self.leave_job = None
        if self.mode in ("alarm", "notice") or self.mode in ORG_PINNED or self.drag:
            return
        x, y = self.root.winfo_pointerxy()
        if not (self.root.winfo_rootx() <= x < self.root.winfo_rootx() + self.w
                and self.root.winfo_rooty() <= y < self.root.winfo_rooty() + self.h):
            if (self.time_entry and self.root.focus_get() == self.time_entry
                    and time.monotonic() - self.last_time_edit < 4):
                self.leave_job = self.root.after(1000, self.check_leave)
            else:
                self.collapse()

    def collapse(self):
        if self.mode == "alarm":
            return
        if self.mode == "notice":
            self.dismiss_notice()
            return
        if self.mode == "notes":
            self.save_notes()
            if self.mode == "notes":
                return
        if self.mode != "home":
            self.show_panel("home")
        self.expanded = False
        self.position()
        self.draw()

    def context(self, e):
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def roundrect(self, x, y, w, h, r, color, outline=""):
        r = min(r, w/2, h/2)
        points = []
        for cx, cy, start in [(x+w-r,y+r,-90), (x+w-r,y+h-r,0),
                              (x+r,y+h-r,90), (x+r,y+r,180)]:
            for step in range(13):
                angle = math.radians(start + step*90/12)
                points.extend((cx+r*math.cos(angle), cy+r*math.sin(angle)))
        self.canvas.create_polygon(points, fill=color, outline=outline, width=1)

    def ui_font(self, size, bold=False):
        key = (size, bold)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(family="Segoe UI", size=size,
                                          weight="bold" if bold else "normal")
        return self.fonts[key]

    def fit(self, value, width, size, bold=False):
        value = tr(value)
        font = self.ui_font(size, bold)
        if font.measure(value) <= width:
            return value
        while value and font.measure(value + "…") > width:
            value = value[:-1]
        return value.rstrip() + "…"

    def label(self, x, y, s, size=11, color=TEXT, anchor="center", bold=False):
        self.canvas.create_text(x, y, text=tr(s), fill=color, anchor=anchor,
                                font=self.ui_font(size, bold))

    def button(self, x, y, w, h, label, action, active=False):
        self.roundrect(x, y, w, h, h/2, ACCENT if active else PANEL)
        self.label(x+w/2, y+h/2, label, 11, BG if active else TEXT, bold=active)
        self.actions.append((x, y, x+w, y+h, action))

    @property
    def timer_active(self):
        return self.deadline is not None or self.paused_remaining is not None

    def remaining(self):
        if self.paused_remaining is not None:
            return math.ceil(self.paused_remaining)
        return max(0, math.ceil(self.deadline-time.monotonic())) if self.deadline else 0

    @staticmethod
    def fmt(seconds):
        if seconds >= 3600:
            h, rest = divmod(seconds, 3600)
            m, s = divmod(rest, 60)
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{seconds//60:02d}:{seconds%60:02d}"

    def timer_badge(self):
        if not self.timer_active or self.dock_hidden or self.visibility_animating:
            if self.native_badge:
                self.native_badge.hide()
            return
        x, y = self.body_w + 26, 22
        c = self.canvas
        remaining = self.remaining()
        fraction = min(1, remaining / max(1, self.timer_duration))
        progress = round(fraction * 720)
        if self.native_badge:
            lines = ([f"{remaining//3600}h", f"{remaining%3600//60}m"] if remaining >= 3600
                     else [f"{remaining//60}m"] if remaining >= 60 else [f"{remaining}s"])
            left = (self.root.winfo_screenwidth() - self.body_w) // 2 + self.body_w + 4
            try:
                self.native_badge.update(left, 0, progress, lines)
                return
            except (OSError, AttributeError, ValueError, TypeError, ctypes.ArgumentError):
                self.native_badge.close()
                self.native_badge = None
        if self.badge_image is None or progress != self.badge_progress:
            self.badge_image = tk.PhotoImage(data=badge_png(progress))
            self.badge_progress = progress
        c.create_image(x, y, image=self.badge_image)
        if remaining >= 3600:
            self.label(x, y-5, f"{remaining//3600}h", 7, "#ff9f0a", bold=True)
            self.label(x, y+6, f"{remaining%3600//60}m", 7, "#ff9f0a", bold=True)
        elif remaining >= 60:
            self.label(x, y, f"{remaining//60}m", 8, "#ff9f0a", bold=True)
        else:
            self.label(x, y, f"{remaining}s", 8, "#ff9f0a", bold=True)
        self.actions.append((self.body_w+4, 0, self.body_w+48, 44, "timer_status"))

    def waveform(self, x, y, playing, count=7):
        phase = time.monotonic() * 5
        for i in range(count):
            height = (5 + 15 * abs(math.sin(phase + i * 0.9) * math.cos(phase * 0.43 + i * 0.4))) if playing else 4
            item = self.canvas.create_line(x+i*4, y-height/2, x+i*4, y+height/2,
                                           fill=TEXT if playing else MUTED, width=2, capstyle="round")
            self.wave_lines.append((item, x+i*4, y, i))

    def animate_waveform(self):
        phase = time.monotonic() * 5
        for item, x, y, i in self.wave_lines:
            height = 5 + 15 * abs(math.sin(phase + i * .9) * math.cos(phase * .43 + i * .4))
            self.canvas.coords(item, x, y-height/2, x, y+height/2)

    def request_draw(self):
        if self.draw_pending is None:
            self.draw_pending = self.root.after_idle(self.flush_draw)

    def flush_draw(self):
        self.draw_pending = None
        self.draw()

    def transport(self, x, y, kind, primary=False):
        radius = 19 if primary else 16
        self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                                fill=TEXT if primary else PANEL, outline="")
        color = BG if primary else TEXT
        if kind == "pause":
            for dx in (-4, 3):
                self.roundrect(x+dx-1, y-7, 3, 14, 1.5, color)
        elif kind == "play":
            self.canvas.create_polygon(x-4, y-8, x+8, y, x-4, y+8, fill=color, outline="")
        else:
            direction = 1 if kind == "next" else -1
            self.canvas.create_polygon(x-5*direction, y-6, x+4*direction, y,
                                       x-5*direction, y+6, fill=color, outline="")
            self.canvas.create_line(x+6*direction, y-6, x+6*direction, y+6,
                                    fill=color, width=2, capstyle="round")
        self.actions.append((x-radius, y-radius, x+radius, y+radius,
                             "toggle" if primary else kind))

    def draw(self):
        c = self.canvas
        c.delete("all")
        self.wave_lines = []
        self.actions = []
        title, artist, playing = self.media.state
        if not self.media.visible:
            title, artist, playing = "", "", False
        self.roundrect(1, 1, self.body_w-2, self.body_h-2, 26, BG, EDGE)
        c.create_rectangle(1, 0, self.body_w-1, 18, fill=BG, outline="")
        self.timer_badge()
        if not self.expanded:
            self.roundrect(10, 8, 28, 28, 9, PANEL)
            self.label(24, 22, "♪" if title else "●", 13, TEXT)
            caption = title or (self.fmt(self.remaining()) if self.timer_active else "Terminé" if self.finished else "Halo Dock")
            self.label(47, 22, self.fit(caption, 158, 10, True), 10, TEXT, "w", True)
            if title:
                self.waveform(211, 22, playing)
            return
        if self.mode == "volume":
            self.draw_volume()
            return
        if self.mode == "timer":
            self.draw_timer()
            return
        if self.mode == "dial":
            self.draw_dial()
            return
        if self.mode == "alarm":
            self.draw_alarm()
            return
        if self.mode == "countdown":
            self.draw_countdown()
            return
        if self.mode == "notice":
            self.draw_notice()
            return
        if self.mode == "inbox":
            self.draw_inbox()
            return
        if self.mode in ORG_MODES:
            self.draw_organizer()
            return
        self.label(24, 22, ("À l’écoute" if playing else "Musique en pause") if title else "Halo Dock", 9, MUTED, "w", True)
        c.create_arc(398, 14, 412, 29, start=0, extent=180, style="arc", outline=MUTED, width=2)
        c.create_line(398, 21, 396, 27, 414, 27, 412, 21, fill=MUTED, width=2, joinstyle="round")
        c.create_oval(403, 29, 407, 32, fill=MUTED, outline="")
        if self.notice_unread:
            c.create_oval(412, 10, 419, 17, fill="#ff9f0a", outline=BG)
        self.actions.append((384, 3, 428, 40, "notice:inbox"))
        self.label(452, 22, "⋯", 16, MUTED)
        self.actions.append((432, 5, 474, 38, "menu"))
        if not title:
            self.label(24, 60, "Minuteur", 10, MUTED, "w", True)
            status = self.fmt(self.remaining()) if self.timer_active else "Terminé · Effacer" if self.finished else "Choisir une durée"
            self.label(456, 60, status, 9, TEXT, "e")
            if self.timer_active or self.finished:
                self.actions.append((300, 44, 468, 74, "timer_status" if self.timer_active else "cancel"))
            for x, label, action in [(24,"5 min",300),(134,"15 min",900),(244,"25 min",1500),(354,"+", "custom")]:
                self.button(x, 78, 102, 30, label, action)
            c.create_line(24, 119, 456, 119, fill=EDGE)
            for x, label, mode in [(24, "Calendrier", "calendar"), (172, "Tâches", "tasks"), (320, "Notes", "notes")]:
                self.button(x, 128, 136, 30, label, "open:"+mode)
            return
        self.roundrect(22, 42, 54, 54, 13, PANEL)
        self.label(49, 69, "♪", 23, TEXT)
        name = title or "Aucune musique"
        if self.ui_font(13, True).measure(name) > 290:
            cut = len(name)
            while cut > 1 and self.ui_font(13, True).measure(name[:cut]) > 290:
                cut -= 1
            space = name.rfind(" ", 0, cut + 1)
            if space > cut // 2:
                cut = space
            self.label(88, 49, name[:cut].rstrip(), 13, TEXT, "w", True)
            self.label(88, 70, self.fit(name[cut:].lstrip(), 290, 13, True), 13, TEXT, "w", True)
            self.label(88, 96, self.fit(artist or "Réglages du volume", 290, 10), 10, MUTED, "w")
        else:
            self.label(88, 55, name, 13, TEXT, "w", True)
            self.label(88, 80, self.fit(artist or "Spotify · Deezer · Windows", 290, 10), 10, MUTED, "w")
            self.label(88, 99, "Réglages du volume", 8, MUTED, "w")
        self.waveform(416, 69, playing, 9)
        self.actions.append((20, 38, 396, 108, "volume"))
        self.transport(180, 130, "previous")
        self.transport(240, 130, "pause" if playing else "play", True)
        self.transport(300, 130, "next")
        c.create_line(24, 157, 456, 157, fill=EDGE)
        self.label(24, 174, "Minuteur", 9, MUTED, "w", True)
        timer = "Gérer · " + self.fmt(self.remaining()) if self.timer_active else ("Terminé · Effacer" if self.finished else "Choisir une durée")
        self.label(456, 174, timer, 9, TEXT, "e")
        if self.timer_active:
            self.actions.append((340, 160, 468, 187, "timer_status"))
        elif self.finished:
            self.actions.append((340, 160, 468, 187, "cancel"))
        for x, label, action in [(24,"5 min",300),(134,"15 min",900),(244,"25 min",1500),(354,"+", "custom")]:
            self.button(x, 190, 102, 30, label, action)
        c.create_line(24, 232, 456, 232, fill=EDGE)
        for x, label, mode in [(24, "Calendrier", "calendar"), (172, "Tâches", "tasks"), (320, "Notes", "notes")]:
            self.button(x, 246, 136, 34, label, "open:"+mode)

    def motion(self, e):
        if not self.expanded and e.x < self.body_w:
            self.enter()
        self.canvas.configure(cursor="hand2" if any(a <= e.x <= c and b <= e.y <= d for a,b,c,d,_ in self.actions) else "")

    def click(self, e):
        if not self.expanded:
            if self.timer_active and e.x >= self.body_w:
                self.show_panel("countdown")
                return
            self.enter()
            return
        if self.panel_press(e):
            return
        for x,y,r,b,action in self.actions:
            if x <= e.x <= r and y <= e.y <= b:
                if isinstance(action, str) and action.startswith("notice:"):
                    self.notice_action(action)
                elif isinstance(action, str) and action.startswith("org:"):
                    self.org_action(action)
                elif isinstance(action, str) and action.startswith("open:"):
                    self.org_error = self.org.error
                    self.show_panel(action[5:])
                elif isinstance(action, str) and action.startswith("panel:"):
                    self.panel_action(action)
                elif isinstance(action, int):
                    self.start_timer(action)
                elif action == "custom":
                    self.custom_timer()
                elif action == "cancel":
                    self.cancel_timer()
                elif action == "menu":
                    self.context(e)
                elif action == "volume":
                    self.show_panel("volume")
                elif action == "timer_status":
                    self.show_panel("countdown")
                else:
                    self.media.send(action)
                    self.draw()
                break

    def start_timer(self, seconds):
        self.alarm.stop()
        self.audio_focus.alarm_restore()
        seconds = max(1, min(86399, seconds))
        self.timer_duration = seconds
        self.paused_remaining = None
        self.deadline = time.monotonic()+seconds
        self.finished = False
        self.position()
        self.draw()

    def custom_timer(self):
        if self.mode == "alarm":
            return
        self.show_panel("timer")

    def music_diagnostic(self):
        from tkinter import messagebox
        messagebox.showinfo("Diagnostic musique", self.media.status +
                            "\n\nLancez une musique dans Spotify ou Deezer, puis vérifiez que Windows affiche ses commandes multimédias.", parent=self.root)

    def cancel_timer(self):
        self.alarm.stop()
        self.audio_focus.alarm_restore()
        self.deadline = None
        self.paused_remaining = None
        self.finished = False
        if self.mode == "alarm":
            self.show_panel("home")
        self.position()
        self.draw()

    def toggle_timer_pause(self):
        if self.deadline is not None:
            self.paused_remaining = max(0, self.deadline - time.monotonic())
            self.deadline = None
        elif self.paused_remaining is not None:
            self.deadline = time.monotonic() + self.paused_remaining
            self.paused_remaining = None
        self.draw()

    def dismiss_alarm(self):
        self.alarm.stop()
        self.audio_focus.alarm_restore()
        self.finished = False
        self.show_panel("home")
        self.root.after(350, self.check_leave)

    def tick(self):
        while True:
            try:
                shortcut_event = self.shortcut.events.get_nowait()
            except queue.Empty:
                break
            if shortcut_event == "ready":
                self.shortcut_ready = True
            elif shortcut_event == "toggle":
                self.toggle_dock()
        if self.native_badge:
            self.native_badge.dispatch_click()
        if self.google_event:
            kernel = ctypes.windll.kernel32
            kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            if kernel.WaitForSingleObject(self.google_event, 0) == 0:
                if self.mode != "alarm":
                    if self.dock_hidden:
                        self.set_dock_hidden(False)
                    self.show_panel("google")
                    self.root.lift()
        if self.deadline and self.remaining() == 0:
            self.deadline = None
            self.finished = True
            self.show_panel("alarm")
            if self.dock_hidden:
                self.set_dock_hidden(False)
            self.root.lift()
            self.audio_focus.alarm_duck()
            self.alarm.start()
        self.poll_windows_notifications()
        if not self.dock_hidden:
            self.poll_notifications()
        self.poll_google_auto()
        media_visible = self.media.visible
        if media_visible != self.last_media_visible:
            self.last_media_visible = media_visible
            if self.mode == "home":
                self.position()
        state = (self.media.state, media_visible, self.expanded, self.mode, self.remaining(),
                 self.finished, self.audio_focus.target, self.audio_focus.duck_active,
                 self.notice_unread, self.windows_notice_access, self.windows_notice_error)
        if state != self.last_tick_state:
            self.draw()
            self.last_tick_state = state
        elif self.media.state[2] and self.wave_lines:
            self.animate_waveform()
        if self.mode == "alarm":
            radius = 30 + 2 * (1 + math.sin(time.monotonic()*4))
            self.canvas.coords("alarm_pulse", 240-radius, 69-radius, 240+radius, 69+radius)
        self.root.after(120 if self.media.state[2] or self.mode == "alarm" else 200, self.tick)

    def close(self):
        if self.mode == "notes":
            self.save_notes()
            if self.mode == "notes":
                return
        self.alarm.stop()
        self.shortcut.close()
        if self.native_badge:
            self.native_badge.close()
        self.audio_focus.close()
        if self.windows_notice_service:
            self.windows_notice_service.stop()
        self.media.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Halo Dock est prévu pour Windows.")
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    instance, kernel = single_instance()
    open_google = "--google" in sys.argv
    if instance:
        google_event = google_window_event(kernel, create=True)
        try:
            HaloDock(open_google=open_google, google_event=google_event).run()
        finally:
            if google_event:
                kernel.CloseHandle(google_event)
            kernel.CloseHandle(instance)
    elif open_google:
        google_event = google_window_event(kernel)
        if google_event:
            kernel.SetEvent.argtypes = [wintypes.HANDLE]
            kernel.SetEvent(google_event)
            kernel.CloseHandle(google_event)
