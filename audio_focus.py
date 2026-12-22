"""Volume des applications dans le mixeur Windows."""
import os


class AudioFocus:
    def __init__(self, root):
        self.root = root
        self.target = None
        self.factor = 0.25
        self.saved = {}
        self.job = None
        self.duck_saved = {}
        self.duck_job = None
        self.duck_active = False

    @staticmethod
    def sessions():
        from pycaw.pycaw import AudioUtilities
        result = []
        for session in AudioUtilities.GetAllSessions():
            try:
                if session.Process:
                    result.append((session.Process.name().lower(), session))
            except Exception:
                continue
        return result

    def names(self):
        return sorted({name for name, _ in self.sessions()})

    def get_volume(self, name):
        for app, session in self.sessions():
            if app == name:
                return round(session.SimpleAudioVolume.GetMasterVolume() * 100)
        return None

    def set_volume(self, name, level):
        for app, session in self.sessions():
            if app == name:
                session.SimpleAudioVolume.SetMasterVolume(max(0, min(100, level)) / 100, None)

    def activate(self, name, factor):
        self.restore()
        if name not in self.names():
            return False
        self.target = name
        self.factor = max(0, min(100, factor)) / 100
        self.apply()
        return True

    def apply(self):
        self.job = None
        if not self.target:
            return
        try:
            sessions = self.sessions()
            if not any(name == self.target for name, _ in sessions):
                self.restore()
                return
            for name, session in sessions:
                if name == self.target:
                    continue
                try:
                    key = session.InstanceIdentifier
                    if key not in self.saved:
                        volume = session.SimpleAudioVolume
                        original = volume.GetMasterVolume()
                        reduced = original * self.factor
                        volume.SetMasterVolume(reduced, None)
                        self.saved[key] = (original, reduced)
                except Exception:
                    continue
        except Exception:
            pass
        self.job = self.root.after(2000, self.apply)

    def restore(self):
        self.target = None
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        if not self.saved:
            return
        try:
            for _, session in self.sessions():
                try:
                    entry = self.saved.get(session.InstanceIdentifier)
                    if entry:
                        original, reduced = entry
                        volume = session.SimpleAudioVolume
                        if abs(volume.GetMasterVolume() - reduced) < 0.01:
                            volume.SetMasterVolume(original, None)
                except Exception:
                    continue
        except Exception:
            pass
        self.saved.clear()

    def alarm_duck(self):
        if self.duck_active:
            return True
        try:
            self.sessions()
        except Exception:
            return False
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        self.duck_active = True
        self.update_alarm_duck()
        return True

    def update_alarm_duck(self):
        self.duck_job = None
        if not self.duck_active:
            return
        try:
            for _, session in self.sessions():
                try:
                    if session.ProcessId == os.getpid():
                        continue
                    key = session.InstanceIdentifier
                    if key not in self.duck_saved:
                        volume = session.SimpleAudioVolume
                        original = volume.GetMasterVolume()
                        reduced = original * 0.2
                        volume.SetMasterVolume(reduced, None)
                        self.duck_saved[key] = (original, reduced)
                except Exception:
                    continue
        except Exception:
            pass
        self.duck_job = self.root.after(1500, self.update_alarm_duck)

    def alarm_restore(self):
        if not self.duck_active:
            return
        self.duck_active = False
        if self.duck_job:
            self.root.after_cancel(self.duck_job)
            self.duck_job = None
        try:
            for _, session in self.sessions():
                try:
                    entry = self.duck_saved.get(session.InstanceIdentifier)
                    if entry:
                        original, reduced = entry
                        volume = session.SimpleAudioVolume
                        if abs(volume.GetMasterVolume() - reduced) < 0.01:
                            volume.SetMasterVolume(original, None)
                except Exception:
                    continue
        except Exception:
            pass
        self.duck_saved.clear()
        if self.target:
            self.apply()

    def close(self):
        self.alarm_restore()
        self.restore()
