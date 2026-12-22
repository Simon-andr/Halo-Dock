"""Données locales du calendrier, des tâches et des notes."""
import copy
import json
import os
from pathlib import Path
import uuid


class OrganizerStore:
    def __init__(self):
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        self.path = base / "HaloDock" / "organizer.json"
        self.data = {"events": [], "tasks": [], "notes": ""}
        self.error = ""
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if (not isinstance(data, dict) or not isinstance(data.get("events"), list)
                        or not isinstance(data.get("tasks"), list)
                        or not isinstance(data.get("notes"), str)):
                    raise ValueError("Format de fichier invalide")
                self.data = data
            except (OSError, ValueError) as exc:
                self.error = f"Lecture impossible de {self.path} · {exc}"

    def commit(self, change):
        if self.error:
            raise OSError(self.error)
        updated = copy.deepcopy(self.data)
        result = change(updated)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, self.path)
        finally:
            if temporary.exists():
                temporary.unlink()
        self.data = updated
        return result

    def items(self, kind):
        return self.data[kind]

    def find(self, kind, item_id):
        return next((item for item in self.items(kind) if item["id"] == item_id), None)

    def upsert(self, kind, fields, item_id=None):
        item_id = item_id or uuid.uuid4().hex
        def change(data):
            item = next((i for i in data[kind] if i["id"] == item_id), None)
            if item is None:
                data[kind].append({"id": item_id, **fields})
            else:
                item.update(fields)
            return item_id
        return self.commit(change)

    def delete(self, kind, item_id):
        def change(data):
            item = next((i for i in data[kind] if i["id"] == item_id), None)
            if item:
                data[kind].remove(item)
            return item
        return self.commit(change)

    def set_notes(self, notes):
        self.commit(lambda data: data.update(notes=notes))
