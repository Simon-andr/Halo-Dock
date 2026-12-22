"""Calendrier, tâches et notes intégrés à la capsule."""
import calendar
from datetime import date, datetime
import tkinter as tk

from organizer_store import OrganizerStore
import localization


ORG_MODES = {"calendar", "tasks", "notes", "event_form", "task_form", "google"}
ORG_PINNED = {"notes", "event_form", "task_form", "google"}
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin",
          "juillet", "août", "septembre", "octobre", "novembre", "décembre")
WEEKDAYS = ("L", "M", "M", "J", "V", "S", "D")


class OrganizerPanels:
    def init_organizer(self):
        self.org = OrganizerStore()
        self.org_day = date.today()
        self.org_month = self.org_day.replace(day=1)
        self.event_page = self.task_page = 0
        self.org_widgets = []
        self.org_fields = {}
        self.org_form_data = {}
        self.org_form_id = None
        self.org_return = "home"
        self.org_error = self.org.error
        self.org_undo = None
        self.org_note_draft = None

    def org_clear(self):
        if self.mode == "notes" and "notes" in self.org_fields:
            draft = self.org_fields["notes"].get("1.0", "end-1c")
            if draft != self.org.data["notes"]:
                try:
                    self.org.set_notes(draft)
                    self.org_note_draft = None
                except OSError:
                    self.org_note_draft = draft
        for widget in self.org_widgets:
            widget.destroy()
        self.org_widgets = []
        self.org_fields = {}

    def org_entry(self, key, value, x, y, width=28):
        entry = tk.Entry(self.root, width=width, bg="#1c1c1e", fg="#ffffff",
                         insertbackground="#ffffff", relief="flat", borderwidth=0,
                         font=("Segoe UI", 11))
        entry.insert(0, value)
        entry.place(x=x, y=y, anchor="center", height=30)
        self.org_widgets.append(entry)
        self.org_fields[key] = entry
        entry.bind("<Return>", lambda _: self.save_org_form())

    def org_mount(self, mode):
        if mode in ("event_form", "task_form"):
            self.org_entry("title", self.org_form_data.get("title", ""), 298, 70)
            self.org_entry("date", self.org_form_data.get("date", ""), 298, 110)
            if mode == "event_form":
                self.org_entry("time", self.org_form_data.get("time", ""), 298, 150)
            self.org_fields["title"].focus_set()
        elif mode == "notes":
            box = tk.Text(self.root, bg="#1c1c1e", fg="#ffffff", insertbackground="#ffffff",
                          relief="flat", borderwidth=0, font=("Segoe UI", 11),
                          wrap="word", undo=True, padx=10, pady=8)
            box.insert("1.0", self.org_note_draft if self.org_note_draft is not None else self.org.data["notes"])
            box.place(x=24, y=48, width=432, height=198)
            self.org_widgets.append(box)
            self.org_fields["notes"] = box
            box.bind("<Control-s>", lambda _: self.save_notes())

    @staticmethod
    def display_date(iso):
        if not iso:
            return ""
        try:
            return date.fromisoformat(iso).strftime("%d/%m/%Y")
        except ValueError:
            return iso

    @staticmethod
    def parse_date(value):
        return datetime.strptime(value.strip(), "%d/%m/%Y").date().isoformat()

    def org_header(self, title):
        self.panel_header(title)
        if self.org_undo:
            self.button(312, 7, 152, 29, "Annuler suppression", "org:undo")

    def draw_calendar(self):
        self.panel_header("Calendrier")
        if self.org_undo:
            self.button(206, 7, 152, 29, "Annuler suppression", "org:undo")
        self.button(368, 7, 96, 29, "Google", "org:google")
        month = self.org_month
        self.label(240, 56, f"{MONTHS[month.month-1].capitalize()} {month.year}", 13, "#ffffff", bold=True)
        self.button(32, 40, 42, 30, "‹", "org:month:-1")
        self.button(406, 40, 42, 30, "›", "org:month:1")
        for i, day in enumerate(("M", "T", "W", "T", "F", "S", "S") if localization.LANGUAGE == "en" else WEEKDAYS):
            self.label(48+i*64, 82, day, 9, "#a1a1a6")
        event_days = {e["date"] for e in self.org.items("events")}
        task_days = {t.get("date") for t in self.org.items("tasks") if not t.get("done")}
        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month)
        for row, week in enumerate(weeks):
            for col, day in enumerate(week):
                x, y = 48+col*64, 103+row*23
                iso = day.isoformat()
                if day == self.org_day:
                    self.roundrect(x-19, y-11, 38, 22, 11, "#ffffff")
                color = ("#000000" if day == self.org_day else
                         "#ffffff" if day.month == month.month else "#66666b")
                self.label(x, y, str(day.day), 10, color, bold=day == date.today())
                if iso in event_days or iso in task_days:
                    self.canvas.create_oval(x-2, y+8, x+2, y+12, fill="#ff9f0a", outline="")
                self.actions.append((x-30, y-11, x+30, y+12, "org:day:"+iso))
        self.canvas.create_line(24, 246, 456, 246, fill="#272727")
        self.label(24, 261, self.org_day.strftime("%d/%m/%Y"), 10, "#ffffff", "w", True)
        events = sorted((e for e in self.org.items("events") if e["date"] == self.org_day.isoformat()),
                        key=lambda e: (e.get("time", ""), e["title"]))
        self.event_page = min(self.event_page, max(0, (len(events)-1)//3))
        if len(events) > 3:
            self.button(364, 249, 40, 25, "‹", "org:event_page:-1")
            self.button(410, 249, 40, 25, "›", "org:event_page:1")
        if not events:
            self.label(24, 298, "Aucun événement ce jour", 10, "#a1a1a6", "w")
        for i, item in enumerate(events[self.event_page*3:self.event_page*3+3]):
            self.org_row(282+i*24, item.get("time", ""), item["title"], "event", item["id"])
        self.button(145, 352, 190, 32, "+ Événement", "org:new_event", True)
        self.org_error_label(340)

    def org_row(self, y, prefix, title, kind, item_id, done=False):
        color = "#77777c" if done else "#ffffff"
        self.roundrect(24, y-11, 432, 22, 11, "#1c1c1e")
        if prefix:
            self.label(36, y, prefix, 9, "#ff9f0a", "w")
        self.label(90 if prefix else 36, y, self.fit(title, 310 if prefix else 365, 10),
                   10, color, "w")
        self.actions.append((26, y-11, 420, y+11, "org:edit_"+kind+":"+item_id))
        self.label(437, y, "×", 12, "#a1a1a6")
        self.actions.append((420, y-11, 454, y+11, "org:delete_"+kind+":"+item_id))

    def task_items(self):
        return sorted(self.org.items("tasks"),
                      key=lambda t: (t.get("done", False), t.get("date") or "9999", t["title"].lower()))

    def draw_tasks(self):
        self.org_header("Liste de tâches")
        items = self.task_items()
        count = sum(not t.get("done", False) for t in items)
        self.label(24, 53, f"{count} tâche(s) à faire", 10, "#a1a1a6", "w")
        self.task_page = min(self.task_page, max(0, (len(items)-1)//5))
        if not items:
            self.label(240, 157, "Aucune tâche pour le moment", 12, "#a1a1a6")
        for i, item in enumerate(items[self.task_page*5:self.task_page*5+5]):
            y = 85+i*39
            self.roundrect(24, y-16, 432, 32, 16, "#1c1c1e")
            done = item.get("done", False)
            self.canvas.create_oval(35, y-8, 51, y+8, outline="#a1a1a6",
                                    fill="#ff9f0a" if done else "#1c1c1e", width=2)
            if done:
                self.label(43, y, "✓", 9, "#000000", bold=True)
            self.actions.append((26, y-16, 58, y+16, "org:toggle:"+item["id"]))
            self.label(64, y-4, self.fit(item["title"], 325, 10), 10,
                       "#77777c" if done else "#ffffff", "w")
            if item.get("date"):
                self.label(64, y+9, self.display_date(item["date"]), 8, "#a1a1a6", "w")
            self.actions.append((58, y-16, 420, y+16, "org:edit_task:"+item["id"]))
            self.label(437, y, "×", 13, "#a1a1a6")
            self.actions.append((420, y-16, 454, y+16, "org:delete_task:"+item["id"]))
        if len(items) > 5:
            self.button(160, 278, 42, 26, "‹", "org:task_page:-1")
            self.label(240, 291, f"{self.task_page+1}/{(len(items)+4)//5}", 9, "#a1a1a6")
            self.button(278, 278, 42, 26, "›", "org:task_page:1")
        self.button(145, 312, 190, 34, "+ Tâche", "org:new_task", True)
        self.org_error_label(355)

    def draw_org_form(self):
        event = self.mode == "event_form"
        self.label(25, 22, "‹", 19, "#ffffff")
        self.actions.append((8, 3, 43, 41, "org:form_back"))
        self.label(48, 22, ("Modifier l’événement" if self.org_form_id else "Nouvel événement") if event
                   else ("Modifier la tâche" if self.org_form_id else "Nouvelle tâche"),
                   11, "#ffffff", "w", True)
        self.label(28, 70, "Titre", 10, "#a1a1a6", "w")
        self.label(28, 110, "Date (jj/mm/aaaa)" if event else "Échéance (facultative)", 9, "#a1a1a6", "w")
        if event:
            self.label(28, 150, "Heure (hh:mm)", 9, "#a1a1a6", "w")
        self.org_error_label(180 if event else 142)
        self.button(145, 199 if event else 163, 190, 34, "Enregistrer", "org:save", True)

    def draw_notes(self):
        self.label(25, 22, "‹", 19, "#ffffff")
        self.actions.append((8, 3, 43, 41, "org:save_notes"))
        self.label(48, 22, "Notes", 11, "#ffffff", "w", True)
        self.org_error_label(264)
        self.button(145, 284, 190, 34, "Enregistrer", "org:save_notes", True)

    def org_error_label(self, y):
        if self.org_error:
            self.label(240, y, self.fit(self.org_error, 420, 9), 9, "#ff6969")

    def draw_organizer(self):
        if self.mode == "calendar":
            self.draw_calendar()
        elif self.mode == "tasks":
            self.draw_tasks()
        elif self.mode == "notes":
            self.draw_notes()
        elif self.mode == "google":
            self.draw_google()
        else:
            self.draw_org_form()

    def open_org_form(self, kind, item_id=None):
        self.org_return = self.mode
        self.org_form_id = item_id
        self.org_error = ""
        item = self.org.find(kind+"s", item_id) if item_id else None
        item = item or {}
        self.org_form_data = {
            "title": item.get("title", ""),
            "date": self.display_date(item.get("date", self.org_day.isoformat())),
            "time": item.get("time", "09:00"),
        }
        self.show_panel(kind+"_form")

    def save_org_form(self):
        if self.mode not in ("event_form", "task_form"):
            return "break"
        event = self.mode == "event_form"
        try:
            title = self.org_fields["title"].get().strip()
            raw_date = self.org_fields["date"].get().strip()
            if not title or len(title) > 120:
                raise ValueError("Saisissez un titre de 1 à 120 caractères.")
            if event and not raw_date:
                raise ValueError("La date est obligatoire.")
            day = self.parse_date(raw_date) if raw_date else ""
            fields = {"title": title, "date": day}
            if event:
                raw_time = self.org_fields["time"].get().strip()
                if raw_time:
                    raw_time = datetime.strptime(raw_time, "%H:%M").strftime("%H:%M")
                fields["time"] = raw_time
            else:
                old = self.org.find("tasks", self.org_form_id) if self.org_form_id else None
                fields["done"] = old.get("done", False) if old else False
            self.org.upsert("events" if event else "tasks", fields, self.org_form_id)
            if event:
                self.org_day = date.fromisoformat(day)
                self.org_month = self.org_day.replace(day=1)
                self.event_page = 0
            self.org_error = ""
            self.show_panel(self.org_return)
        except ValueError as exc:
            self.org_error = (str(exc) if str(exc).startswith(("Saisissez", "La date"))
                              else "Vérifiez la date (jj/mm/aaaa) et l’heure (hh:mm).")
            self.draw()
        except OSError as exc:
            self.org_error = str(exc)
            self.draw()
        return "break"

    def save_notes(self):
        try:
            self.org.set_notes(self.org_fields["notes"].get("1.0", "end-1c"))
            self.org_note_draft = None
            self.org_error = ""
            self.show_panel("home")
        except OSError as exc:
            self.org_error = str(exc)
            self.draw()
        return "break"

    def org_action(self, action):
        parts = action.split(":")
        cmd = parts[1]
        if cmd == "google":
            self.show_panel("google")
            return
        if cmd.startswith("google_"):
            self.google_action(cmd)
            return
        try:
            if cmd == "month":
                number = self.org_month.year*12 + self.org_month.month-1 + int(parts[2])
                year, month = divmod(number, 12)
                self.org_month = date(year, month+1, 1)
                day = min(self.org_day.day, calendar.monthrange(year, month+1)[1])
                self.org_day = self.org_month.replace(day=day)
                self.event_page = 0
            elif cmd == "day":
                self.org_day = date.fromisoformat(parts[2])
                self.org_month = self.org_day.replace(day=1)
                self.event_page = 0
            elif cmd == "event_page":
                self.event_page = max(0, self.event_page + int(parts[2]))
            elif cmd == "task_page":
                self.task_page = max(0, self.task_page + int(parts[2]))
            elif cmd in ("new_event", "new_task"):
                self.open_org_form(cmd[4:])
                return
            elif cmd in ("edit_event", "edit_task"):
                self.open_org_form(cmd[5:], parts[2])
                return
            elif cmd in ("delete_event", "delete_task"):
                kind = cmd[7:] + "s"
                item = self.org.delete(kind, parts[2])
                if item:
                    self.org_undo = (kind, item)
            elif cmd == "undo" and self.org_undo:
                kind, item = self.org_undo
                self.org.upsert(kind, {k: v for k, v in item.items() if k != "id"}, item["id"])
                self.org_undo = None
            elif cmd == "toggle":
                item = self.org.find("tasks", parts[2])
                if item:
                    self.org.upsert("tasks", {"done": not item.get("done", False)}, item["id"])
            elif cmd == "form_back":
                self.org_error = ""
                self.show_panel(self.org_return)
                return
            elif cmd == "save":
                self.save_org_form()
                return
            elif cmd == "save_notes":
                self.save_notes()
                return
            self.org_error = ""
        except (OSError, ValueError) as exc:
            self.org_error = str(exc)
        self.draw()
