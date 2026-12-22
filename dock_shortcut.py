"""Raccourci global Windows pour afficher ou masquer la capsule."""
import ctypes
from ctypes import wintypes
import queue
import threading


class DockShortcut:
    def __init__(self):
        self.events = queue.SimpleQueue()
        self.thread_id = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        user = ctypes.WinDLL('user32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        user.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        kernel.GetCurrentThreadId.restype = wintypes.DWORD
        self.thread_id = kernel.GetCurrentThreadId()
        # Ctrl + Alt + H, sans répétition lorsque la touche reste enfoncée.
        if not user.RegisterHotKey(None, 1, 0x4000 | 0x0002 | 0x0001, 0x48):
            self.events.put('unavailable')
            return
        self.events.put('ready')
        message = wintypes.MSG()
        try:
            while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == 0x0312 and message.wParam == 1:
                    self.events.put('toggle')
        finally:
            user.UnregisterHotKey(None, 1)

    def close(self):
        if self.thread_id and self.thread.is_alive():
            user = ctypes.WinDLL('user32', use_last_error=True)
            user.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)
