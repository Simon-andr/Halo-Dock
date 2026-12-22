"""Titres affichés par les fenêtres des lecteurs lorsque Windows ne répond pas."""
import ctypes
from ctypes import wintypes


def player_title():
    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    found = []

    @callback_type
    def visit(hwnd, _):
        length = user.GetWindowTextLengthW(hwnd)
        if not 3 <= length <= 1000:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
        if " - " not in title and " | " not in title and " – " not in title:
            return True
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = kernel.OpenProcess(0x1000, False, pid.value)
        if not handle:
            return True
        try:
            path = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(path))
            if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                return True
            exe = path.value.rsplit("\\", 1)[-1].lower()
            if exe in ("spotify.exe", "deezer.exe"):
                parts = title.split(" - ", 1) if " - " in title else title.split(" – ", 1)
                if len(parts) == 2 and parts[0].lower() not in ("spotify", "deezer"):
                    found.append((parts[1].strip(), parts[0].strip(), exe))
            elif exe in ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe"):
                for brand in ("Spotify", "Deezer"):
                    marker = " | " + brand
                    if marker.lower() in title.lower():
                        end = title.lower().index(marker.lower())
                        found.append((title[:end].strip(), brand, exe))
                        break
        finally:
            kernel.CloseHandle(handle)
        return True

    user.EnumWindows(visit, 0)
    return found[0] if found else None
