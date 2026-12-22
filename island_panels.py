"""Vues intégrées de Halo Dock."""
import math
import re
import time
import tkinter as tk


class IslandPanels:
    def init_panels(self):
        self.mode = "home"
        self.drag = None
        self.time_entry = None
        self.last_time_edit = 0
        self.time_text = tk.StringVar(value="00:05:00")
        self.dial_seconds = 300
        self.dial_angle = 0
        self.wheel_column = None
        self.wheel_moved = False
        self.app_names = []
        self.app_index = 0
        self.music_level = 100
        self.other_level = 25
        self.audio_error = ""
        self.canvas.bind("<B1-Motion>", self.panel_drag)
        self.canvas.bind("<ButtonRelease-1>", self.panel_release)
        self.canvas.bind("<MouseWheel>", self.panel_wheel)

    def show_panel(self, mode):
        self.org_clear()
        if self.time_entry:
            self.time_entry.destroy()
            self.time_entry = None
        self.mode = mode
        self.expanded = True
        self.drag = None
        if mode == "volume":
            self.refresh_apps()
        self.position()
        if mode in ("timer", "dial"):
            self.time_entry = tk.Entry(
                self.root, textvariable=self.time_text, justify="center",
                font=("Segoe UI", 13, "bold"), bg="#000000", fg="#ffffff",
                insertbackground="#ffffff", relief="flat", borderwidth=0,
                highlightthickness=0, width=9)
            self.time_entry.place(x=240, y=224 if mode == "timer" else 128, anchor="center")
            self.time_entry.bind("<KeyRelease>", self.time_edited)
            self.time_entry.bind("<FocusIn>", lambda _: setattr(self, "last_time_edit", time.monotonic()))
            self.time_entry.bind("<Return>", self.start_dial_timer)
            self.time_entry.bind("<Escape>", self.back_from_entry)
            self.time_entry.bind("<FocusOut>", lambda _: self.root.after(400, self.check_leave))
        if mode in self.org_modes:
            self.org_mount(mode)
        self.draw()

    def back_from_entry(self, _=None):
        self.show_panel("home")
        return "break"

    def refresh_apps(self):
        try:
            self.app_names = self.audio_focus.names()
            self.audio_error = ""
            source = self.media.source.lower()
            preferred = next((i for i, n in enumerate(self.app_names)
                              if n.split(".")[0] in source or
                              any(k in n and k in source for k in ("spotify", "deezer"))), 0)
            if not source:
                preferred = next((i for i, n in enumerate(self.app_names)
                                  if any(k in n for k in ("spotify", "deezer"))), 0)
            self.app_index = preferred if self.app_names else 0
            self.read_app_level()
        except ImportError:
            self.app_names = []
            self.audio_error = "Installez pycaw avec la commande dans README.md."
        except Exception as exc:
            self.app_names = []
            self.audio_error = str(exc)[:65]

    def read_app_level(self):
        if self.app_names:
            try:
                level = self.audio_focus.get_volume(self.app_names[self.app_index])
                if level is not None:
                    self.music_level = level
            except Exception:
                pass

    def panel_header(self, title):
        self.label(25, 22, "‹", 19, "#ffffff")
        self.actions.append((8, 3, 43, 41, "panel:back"))
        self.label(48, 22, title, 11, "#ffffff", "w", True)

    def slider(self, y, value, action):
        c = self.canvas
        self.roundrect(40, y-4, 400, 8, 4, "#333336")
        if value > 0:
            self.roundrect(40, y-4, max(8, value*4), 8, 4, "#ffffff")
        x = 40 + value*4
        c.create_oval(x-8, y-8, x+8, y+8, fill="#ffffff", outline="")
        self.actions.append((28, y-16, 452, y+16, action))

    def draw_volume(self):
        self.panel_header("Réglages audio")
        if not self.app_names:
            self.label(240, 104, self.audio_error or "Aucune application audio détectée.", 10, "#a1a1a6")
            self.button(176, 175, 128, 32, "Actualiser", "panel:refresh")
            return
        name = self.app_names[self.app_index]
        self.roundrect(24, 40, 432, 40, 20, "#1c1c1e")
        self.label(240, 60, self.fit(name, 330, 11, True), 11, "#ffffff", bold=True)
        self.label(46, 60, "‹", 17, "#ffffff")
        self.label(434, 60, "›", 17, "#ffffff")
        self.actions.extend([(24, 40, 70, 80, "panel:prev_app"),
                             (410, 40, 456, 80, "panel:next_app")])
        self.label(40, 98, "Volume de l’application choisie", 10, "#ffffff", "w", True)
        self.label(440, 98, f"{round(self.music_level)} %", 10, "#ffffff", "e")
        self.slider(119, self.music_level, "panel:music_slider")
        self.label(40, 149, "Volume des autres applications", 10, "#ffffff", "w", True)
        self.label(440, 149, f"{round(self.other_level)} %", 10, "#ffffff", "e")
        self.slider(170, self.other_level, "panel:other_slider")
        active = self.audio_focus.target == name
        self.label(240, 195, f"Les autres gardent {round(self.other_level)} % de leur volume initial.", 9, "#a1a1a6")
        self.button(112, 218, 256, 36, "Restaurer les autres volumes" if active else "Appliquer la réduction",
                    "panel:focus", True)
        if self.audio_focus.target:
            self.label(240, 273, self.fit("Réduction active pour " + self.audio_focus.target, 410, 9), 9, "#a1a1a6")

    def draw_timer(self):
        self.panel_header("Durée du minuteur")
        self.button(390, 6, 74, 30, "Cadran", "panel:dial")
        c = self.canvas
        self.roundrect(40, 108, 400, 36, 18, "#29292c")
        parts = self.time_parts()
        for column, (x, unit) in enumerate([(112, "heures"), (240, "minutes"), (368, "secondes")]):
            self.label(x, 52, unit, 9, "#a1a1a6")
            for offset in range(-2, 3):
                number = (parts[column] + offset) % (24 if column == 0 else 60)
                self.label(x, 126 + offset*28, f"{number:02d}", 21 if offset == 0 else 13,
                           "#ffffff" if offset == 0 else "#69696e", bold=offset == 0)
        c.create_line(176, 70, 176, 182, fill="#242426")
        c.create_line(304, 70, 304, 182, fill="#242426")
        self.label(40, 224, "Saisie directe", 9, "#a1a1a6", "w")
        self.label(440, 224, "hh:mm:ss", 9, "#a1a1a6", "e")
        self.button(145, 260, 190, 36, "Démarrer", "panel:start", True)

    def draw_dial(self):
        self.panel_header("Minuteur personnalisé")
        self.button(390, 6, 74, 30, "Roues", "panel:timer")
        c = self.canvas
        cx, cy, r = 240, 128, 79
        c.create_oval(cx-r, cy-r, cx+r, cy+r, outline="#303033", width=5)
        fraction = (self.dial_seconds % 3600) / 3600
        if self.dial_seconds and fraction == 0:
            fraction = 1
        if fraction:
            c.create_arc(cx-r, cy-r, cx+r, cy+r, start=90, extent=-360*fraction,
                         style="arc", outline="#ffffff", width=5)
        for i in range(60):
            angle = math.radians(i*6)
            inner = r-12 if i % 5 == 0 else r-8
            c.create_line(cx+inner*math.sin(angle), cy-inner*math.cos(angle),
                          cx+(r-4)*math.sin(angle), cy-(r-4)*math.cos(angle),
                          fill="#747477" if i % 5 == 0 else "#38383a", width=1)
        angle = fraction * 2 * math.pi
        x, y = cx+r*math.sin(angle), cy-r*math.cos(angle)
        c.create_oval(x-6, y-6, x+6, y+6, fill="#ffffff", outline="")
        self.label(cx, 153, "hh:mm:ss", 8, "#a1a1a6")
        self.label(cx, 220, "Tournez la molette ou saisissez la durée", 9, "#a1a1a6")
        self.button(145, 242, 190, 36, "Démarrer", "panel:start", True)

    def draw_alarm(self):
        c = self.canvas
        pulse = (math.sin(time.monotonic()*4) + 1) / 2
        radius = 30 + 4*pulse
        c.create_oval(240-radius, 69-radius, 240+radius, 69+radius,
                      fill="#33200a", outline="#ff9f0a", width=2, tags="alarm_pulse")
        c.create_arc(228, 56, 252, 81, start=0, extent=180, style="arc",
                     outline="#ff9f0a", width=3)
        c.create_line(228, 68, 225, 77, 255, 77, 252, 68, fill="#ff9f0a", width=3,
                      capstyle="round", joinstyle="round")
        c.create_oval(237, 80, 243, 85, fill="#ff9f0a", outline="")
        self.label(240, 119, "Minuteur terminé", 15, "#ffffff", bold=True)
        status = "Autres sons réduits" if self.audio_focus.duck_active else "L’alarme sonne"
        self.label(240, 143, status, 10, "#a1a1a6")
        self.roundrect(146, 164, 188, 36, 18, "#ff9f0a")
        self.label(240, 182, "Arrêter l’alarme", 11, "#000000", bold=True)
        self.actions.append((146, 164, 334, 200, "panel:dismiss"))

    def draw_countdown(self):
        self.panel_header("Minuteur en pause" if self.paused_remaining is not None else "Temps restant")
        self.label(240, 76, self.fmt(self.remaining()), 25, "#ff9f0a", bold=True)
        c = self.canvas
        for x, action, color in [(204, "panel:pause_timer", "#ffffff"),
                                 (276, "panel:cancel_timer", "#303033")]:
            c.create_oval(x-22, 111, x+22, 155, fill=color, outline="")
            self.actions.append((x-22, 111, x+22, 155, action))
        if self.paused_remaining is not None:
            c.create_polygon(199, 122, 199, 144, 216, 133, fill="#000000", outline="")
        else:
            for x in (197, 207):
                self.roundrect(x, 125, 4, 16, 2, "#000000")
        self.roundrect(269, 126, 14, 14, 3, "#ffffff")
        self.label(204, 169, "Reprendre" if self.paused_remaining is not None else "Pause", 9, "#a1a1a6")
        self.label(276, 169, "Arrêter", 9, "#a1a1a6")

    def time_parts(self):
        seconds = self.dial_seconds
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return [hours, minutes, seconds]

    def set_time_parts(self, parts):
        h, m, s = parts
        self.dial_seconds = h*3600 + m*60 + s
        self.time_text.set(f"{h:02d}:{m:02d}:{s:02d}")
        if self.time_entry:
            self.time_entry.configure(fg="#ffffff")

    def step_wheel(self, column, steps):
        parts = self.time_parts()
        parts[column] = (parts[column] + steps) % (24 if column == 0 else 60)
        self.set_time_parts(parts)
        self.draw()

    def wheel_at(self, x, y):
        if 48 <= x <= 432 and 64 <= y <= 188:
            return 0 if x < 176 else 1 if x < 304 else 2
        return None

    def panel_wheel(self, event):
        if self.mode == "timer":
            column = self.wheel_at(event.x, event.y)
            if column is not None and event.delta:
                self.step_wheel(column, 1 if event.delta > 0 else -1)

    @staticmethod
    def parse_time(value):
        match = re.fullmatch(r"(\d{1,2}):([0-5]\d):([0-5]\d)", value.strip())
        if not match:
            return None
        h, m, s = map(int, match.groups())
        if h > 23:
            return None
        return h*3600 + m*60 + s

    def time_edited(self, event):
        self.last_time_edit = time.monotonic()
        value = self.parse_time(self.time_text.get())
        if value is not None:
            self.dial_seconds = value
            self.time_entry.configure(fg="#ffffff")
            self.draw()

    def start_dial_timer(self, _=None):
        value = self.parse_time(self.time_text.get())
        if not value:
            if self.time_entry:
                self.time_entry.configure(fg="#ff6969")
            return "break"
        self.start_timer(value)
        self.show_panel("home")
        return "break"

    def dial_update(self, x, y, first=False):
        angle = math.atan2(x-240, 128-y) % (2*math.pi)
        if first:
            candidate = (self.dial_seconds//3600)*3600 + angle/(2*math.pi)*3600
            delta = candidate - self.dial_seconds
            if delta > 1800:
                candidate -= 3600
            elif delta < -1800:
                candidate += 3600
        else:
            delta = (angle-self.dial_angle+math.pi) % (2*math.pi) - math.pi
            candidate = self.dial_float + delta/(2*math.pi)*3600
        self.dial_float = max(0, min(86399, candidate))
        self.dial_seconds = round(self.dial_float)
        self.dial_angle = angle
        h, rem = divmod(self.dial_seconds, 3600)
        m, s = divmod(rem, 60)
        self.time_text.set(f"{h:02d}:{m:02d}:{s:02d}")
        if self.time_entry:
            self.time_entry.configure(fg="#ffffff")

    def panel_press(self, event):
        if self.mode == "timer":
            column = self.wheel_at(event.x, event.y)
            if column is not None:
                self.drag = "wheel"
                self.wheel_column = column
                self.wheel_start_y = event.y
                self.wheel_start_parts = self.time_parts()
                self.wheel_moved = False
                return True
        if self.mode == "dial":
            distance = math.hypot(event.x-240, event.y-128)
            if 62 <= distance <= 91:
                self.drag = "dial"
                self.dial_update(event.x, event.y, True)
                self.draw()
                return True
        if self.mode == "volume":
            for x1,y1,x2,y2,action in self.actions:
                if action in ("panel:music_slider", "panel:other_slider") and x1 <= event.x <= x2 and y1 <= event.y <= y2:
                    self.drag = action
                    self.panel_drag(event)
                    return True
        return False

    def panel_drag(self, event):
        if self.drag == "wheel":
            steps = round((self.wheel_start_y - event.y) / 28)
            if steps or self.wheel_moved:
                self.wheel_moved = True
            parts = self.wheel_start_parts.copy()
            column = self.wheel_column
            parts[column] = (parts[column] + steps) % (24 if column == 0 else 60)
            self.set_time_parts(parts)
        elif self.drag == "dial":
            self.dial_update(event.x, event.y)
        elif self.drag == "panel:music_slider":
            self.music_level = max(0, min(100, (event.x-40)/4))
        elif self.drag == "panel:other_slider":
            self.other_level = max(0, min(100, (event.x-40)/4))
        if self.drag:
            self.request_draw()

    def panel_release(self, event):
        drag, self.drag = self.drag, None
        try:
            if drag == "wheel" and not self.wheel_moved:
                self.step_wheel(self.wheel_column, round((self.wheel_start_y - 126) / 28))
            elif drag == "panel:music_slider" and self.app_names:
                self.audio_focus.set_volume(self.app_names[self.app_index], self.music_level)
            elif drag == "panel:other_slider" and self.audio_focus.target:
                self.audio_focus.activate(self.audio_focus.target, self.other_level)
        except Exception as exc:
            self.audio_error = str(exc)
        if drag:
            self.root.after(350, self.check_leave)

    def panel_action(self, action):
        if action == "panel:back":
            self.show_panel("home")
        elif action == "panel:start":
            self.start_dial_timer()
        elif action == "panel:dial":
            self.show_panel("dial")
        elif action == "panel:timer":
            self.show_panel("timer")
        elif action == "panel:dismiss":
            self.dismiss_alarm()
        elif action == "panel:pause_timer":
            self.toggle_timer_pause()
        elif action == "panel:cancel_timer":
            self.cancel_timer()
            self.show_panel("home")
        elif action == "panel:refresh":
            self.refresh_apps()
        elif action in ("panel:prev_app", "panel:next_app") and self.app_names:
            self.app_index = (self.app_index + (1 if action == "panel:next_app" else -1)) % len(self.app_names)
            self.read_app_level()
        elif action == "panel:focus" and self.app_names:
            try:
                if self.audio_focus.target == self.app_names[self.app_index]:
                    self.audio_focus.restore()
                else:
                    self.audio_focus.activate(self.app_names[self.app_index], self.other_level)
            except Exception as exc:
                self.audio_error = str(exc)
        self.draw()
