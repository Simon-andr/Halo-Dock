"""Connexion et synchronisation explicite avec Google Agenda."""
import copy
from datetime import datetime, date, time as daytime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import uuid

SCOPES = ["https://www.googleapis.com/auth/calendar.events",
          "https://www.googleapis.com/auth/calendar.calendarlist.readonly"]
API = "https://www.googleapis.com/calendar/v3"


def write_private(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def parse_stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def normalize(event):
    start = event.get("start", {})
    if "dateTime" in start:
        dt = parse_stamp(start["dateTime"]).astimezone()
        day, hour = dt.date().isoformat(), dt.strftime("%H:%M")
    else:
        day, hour = start.get("date", ""), ""
    return {"title": event.get("summary") or "(Sans titre)", "date": day, "time": hour}


def local_fields(event):
    return {"title": event.get("title", ""), "date": event.get("date", ""),
            "time": event.get("time", "")}


def event_body(fields, original=None):
    """Conserve la durée lors du déplacement d’un événement existant."""
    day, hour = fields["date"], fields["time"]
    start = (original or {}).get("start", {})
    end = (original or {}).get("end", {})
    duration = timedelta(hours=1)
    if "dateTime" in start and "dateTime" in end:
        duration = parse_stamp(end["dateTime"]) - parse_stamp(start["dateTime"])
    elif "date" in start and "date" in end:
        duration = date.fromisoformat(end["date"]) - date.fromisoformat(start["date"])
    if duration <= timedelta(0):
        duration = timedelta(hours=1)
    if hour:
        dt = datetime.combine(date.fromisoformat(day), daytime.fromisoformat(hour)).astimezone()
        finish = dt + duration
        begin, finish = {"dateTime": dt.isoformat()}, {"dateTime": finish.isoformat()}
    else:
        dt = date.fromisoformat(day)
        days = max(1, duration.days)
        begin, finish = {"date": dt.isoformat()}, {"date": (dt+timedelta(days=days)).isoformat()}
    return {"summary": fields["title"], "start": begin, "end": finish}


class GoogleCalendar:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.client_file = self.directory / "google_credentials.json"
        self.token_file = self.directory / "google_token.json"

    def credentials(self, interactive=False):
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        creds = None
        if self.token_file.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_file), SCOPES)
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                if not interactive:
                    raise ValueError("Connexion expirée. Reconnectez Google.")
                creds = None
        if not creds or not creds.valid:
            if not interactive:
                raise ValueError("Connectez d’abord votre compte Google.")
            if not self.client_file.exists():
                raise ValueError("Ajoutez d’abord le fichier OAuth de bureau.")
            from google_auth_oauthlib.flow import InstalledAppFlow
            flow = InstalledAppFlow.from_client_secrets_file(str(self.client_file), SCOPES)
            creds = flow.run_local_server(port=0, open_browser=True, timeout_seconds=180)
        write_private(self.token_file, creds.to_json())
        return creds

    def connect(self):
        self.credentials(interactive=True)

    def disconnect(self):
        if self.token_file.exists():
            self.token_file.unlink()

    def sync(self, events, saved_state):
        from google.auth.transport.requests import AuthorizedSession
        session = AuthorizedSession(self.credentials())
        def request(method, path, **kwargs):
            response = session.request(method, API + path, timeout=30, **kwargs)
            if response.status_code in (404, 410) and method == "GET":
                return None
            if response.status_code == 204:
                return {}
            if not response.ok:
                try:
                    error = response.json().get("error", {})
                    details = error.get("details", [])
                    if any(d.get("reason") == "SERVICE_DISABLED" for d in details):
                        raise RuntimeError("Activez Google Calendar API dans le projet Google Cloud, puis réessayez.")
                except (ValueError, AttributeError):
                    pass
                raise RuntimeError(f"Google Agenda a répondu {response.status_code}.")
            return response.json()

        primary = request("GET", "/users/me/calendarList/primary")
        if not primary:
            raise ValueError("Agenda principal introuvable.")
        calendar_id = primary["id"]
        if saved_state.get("calendar_id") not in (None, calendar_id):
            raise ValueError("Ce calendrier appartient à un autre compte. Reconnectez le compte initial.")
        links = copy.deepcopy(saved_state.get("links", {}))
        local = {e["id"]: copy.deepcopy(e) for e in events}
        now = datetime.now(timezone.utc)
        params = {"singleEvents": "true", "showDeleted": "false", "maxResults": 2500,
                  "timeMin": (now-timedelta(days=365)).isoformat(),
                  "timeMax": (now+timedelta(days=730)).isoformat()}
        remote = {}
        while True:
            page = request("GET", "/calendars/primary/events", params=params)
            for item in page.get("items", []):
                if item.get("status") != "cancelled" and item.get("eventType", "default") == "default":
                    remote[item["id"]] = item
            if not page.get("nextPageToken"):
                break
            params["pageToken"] = page["nextPageToken"]
        stats = {"importés": 0, "envoyés": 0, "conflits": 0}
        blocked = set()
        for rid, link in list(links.items()):
            lid, base = link["local_id"], link["base"]
            item = remote.get(rid)
            if item is None:
                item = request("GET", "/calendars/primary/events/" + rid)
                if item and item.get("status") == "cancelled":
                    item = None
            here = local.get(lid)
            if not item:
                if here and local_fields(here) != base:
                    stats["conflits"] += 1
                    blocked.add(lid)
                    continue
                local.pop(lid, None)
                links.pop(rid, None)
                continue
            there = normalize(item)
            if here is None:
                if there == base:
                    request("DELETE", "/calendars/primary/events/" + rid,
                            params={"sendUpdates": "none"})
                    links.pop(rid, None)
                else:
                    local[lid] = {"id": lid, **there}
                    links[rid] = {"local_id": lid, "base": there}
                    stats["conflits"] += 1
                continue
            current = local_fields(here)
            if current != base and there != base and current != there:
                stats["conflits"] += 1
                blocked.add(lid)
                continue
            if current != base and current != there:
                body = ({"summary": current["title"]} if
                        (current["date"], current["time"]) == (base["date"], base["time"])
                        else event_body(current, item))
                updated = request("PATCH", "/calendars/primary/events/" + rid,
                                  json=body, params={"sendUpdates": "none"})
                there = normalize(updated)
                stats["envoyés"] += 1
            else:
                here.update(there)
            links[rid] = {"local_id": lid, "base": there}
        linked_ids = {link["local_id"] for link in links.values()}
        for rid, item in remote.items():
            if rid in links:
                continue
            private = item.get("extendedProperties", {}).get("private", {})
            lid = private.get("haloDockId")
            fields = normalize(item)
            if lid and lid in local:
                links[rid] = {"local_id": lid, "base": fields}
                linked_ids.add(lid)
                continue
            lid = uuid.uuid5(uuid.NAMESPACE_URL, calendar_id + "/" + rid).hex
            if lid not in local:
                local[lid] = {"id": lid, **fields}
                stats["importés"] += 1
            links[rid] = {"local_id": lid, "base": fields}
            linked_ids.add(lid)
        for lid, item in local.items():
            if lid in linked_ids or lid in blocked:
                continue
            fields = local_fields(item)
            safe_id = hashlib.sha256(lid.encode()).hexdigest()
            body = event_body(fields)
            body["id"] = "hd" + safe_id
            body["extendedProperties"] = {"private": {"haloDockId": lid}}
            try:
                created = request("POST", "/calendars/primary/events", json=body,
                                  params={"sendUpdates": "none"})
            except RuntimeError as exc:
                if "409" not in str(exc):
                    raise
                body["id"] = "hd" + uuid.uuid4().hex
                created = request("POST", "/calendars/primary/events", json=body,
                                  params={"sendUpdates": "none"})
            links[created["id"]] = {"local_id": lid, "base": normalize(created)}
            stats["envoyés"] += 1
        return list(local.values()), {"calendar_id": calendar_id, "links": links}, stats
