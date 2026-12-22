"""Cercle du minuteur affiché par Windows avec alpha par pixel."""
import ctypes as C
from ctypes import wintypes as W
import math
import os


class BitmapInfoHeader(C.Structure):
    _fields_ = [
        ("size", W.DWORD), ("width", W.LONG), ("height", W.LONG),
        ("planes", W.WORD), ("bits", W.WORD), ("compression", W.DWORD),
        ("image_size", W.DWORD), ("xppm", W.LONG), ("yppm", W.LONG),
        ("used", W.DWORD), ("important", W.DWORD),
    ]


class BitmapInfo(C.Structure):
    _fields_ = [("header", BitmapInfoHeader), ("colors", W.DWORD * 1)]


class Blend(C.Structure):
    _fields_ = [("operation", W.BYTE), ("flags", W.BYTE),
                ("opacity", W.BYTE), ("alpha", W.BYTE)]


class Size(C.Structure):
    _fields_ = [("cx", W.LONG), ("cy", W.LONG)]


class NativeBadge:
    SIZE = 44

    def __init__(self, root, on_click):
        self.root, self.on_click = root, on_click
        self.user = C.WinDLL("user32", use_last_error=True)
        self.gdi = C.WinDLL("gdi32", use_last_error=True)
        self.kernel = C.WinDLL("kernel32", use_last_error=True)
        self.hwnd = self.dc = self.bitmap = self.old_bitmap = None
        self.last = None
        self.visible = False
        self.click_pending = False
        self._declare()
        self.instance = self.kernel.GetModuleHandleW(None)
        self.class_name = f"HaloDockTimerBadge_{os.getpid()}"
        self.proc = self.WndProc(self._window_proc)
        wc = self.WindowClass()
        wc.proc, wc.instance, wc.name = self.proc, self.instance, self.class_name
        if not self.user.RegisterClassW(C.byref(wc)):
            raise C.WinError(C.get_last_error())
        try:
            self.hwnd = self.user.CreateWindowExW(
                0x00080000 | 0x00000080 | 0x00000008 | 0x08000000,
                self.class_name, "", 0x80000000, 0, 0, self.SIZE, self.SIZE,
                None, None, self.instance, None)
            if not self.hwnd:
                raise C.WinError(C.get_last_error())
            self.dc = self.gdi.CreateCompatibleDC(None)
            info = BitmapInfo()
            info.header.size = C.sizeof(BitmapInfoHeader)
            info.header.width, info.header.height = self.SIZE, -self.SIZE
            info.header.planes, info.header.bits = 1, 32
            self.bits = C.c_void_p()
            self.bitmap = self.gdi.CreateDIBSection(self.dc, C.byref(info), 0,
                                                    C.byref(self.bits), None, 0)
            if not self.dc or not self.bitmap or not self.bits.value:
                raise C.WinError(C.get_last_error())
            self.old_bitmap = self.gdi.SelectObject(self.dc, self.bitmap)
        except Exception:
            self.close()
            raise

    def _declare(self):
        H, P, I, D = W.HANDLE, C.c_void_p, C.c_int, W.DWORD
        self.WndProc = C.WINFUNCTYPE(C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        class WindowClass(C.Structure):
            _fields_ = [("style", W.UINT), ("proc", self.WndProc), ("extra_class", I),
                        ("extra_window", I), ("instance", H), ("icon", H),
                        ("cursor", H), ("background", H), ("menu", W.LPCWSTR),
                        ("name", W.LPCWSTR)]
        self.WindowClass = WindowClass
        def bind(lib, name, args, result):
            fn = getattr(lib, name)
            fn.argtypes, fn.restype = args, result
        bind(self.kernel, "GetModuleHandleW", [W.LPCWSTR], H)
        bind(self.user, "RegisterClassW", [C.POINTER(WindowClass)], W.WORD)
        bind(self.user, "UnregisterClassW", [W.LPCWSTR, H], W.BOOL)
        bind(self.user, "CreateWindowExW",
             [D, W.LPCWSTR, W.LPCWSTR, D, I, I, I, I, H, H, H, P], W.HWND)
        bind(self.user, "DefWindowProcW", [W.HWND, W.UINT, W.WPARAM, W.LPARAM], C.c_ssize_t)
        bind(self.user, "DestroyWindow", [W.HWND], W.BOOL)
        bind(self.user, "ShowWindow", [W.HWND, I], W.BOOL)
        bind(self.user, "UpdateLayeredWindow", [W.HWND, H, C.POINTER(W.POINT),
             C.POINTER(Size), H, C.POINTER(W.POINT), D, C.POINTER(Blend), D], W.BOOL)
        bind(self.gdi, "CreateCompatibleDC", [H], H)
        bind(self.gdi, "CreateDIBSection", [H, C.POINTER(BitmapInfo), W.UINT,
             C.POINTER(P), H, D], H)
        bind(self.gdi, "SelectObject", [H, H], H)
        bind(self.gdi, "DeleteObject", [H], W.BOOL)
        bind(self.gdi, "DeleteDC", [H], W.BOOL)
        bind(self.gdi, "CreateFontW", [I]*5 + [D]*8 + [W.LPCWSTR], H)
        bind(self.gdi, "SetBkMode", [H, I], I)
        bind(self.gdi, "SetTextColor", [H, D], D)
        bind(self.gdi, "GetTextExtentPoint32W", [H, W.LPCWSTR, I, C.POINTER(Size)], W.BOOL)
        bind(self.gdi, "TextOutW", [H, I, I, W.LPCWSTR, I], W.BOOL)
        bind(self.gdi, "GdiFlush", [], W.BOOL)

    def _window_proc(self, hwnd, message, wp, lp):
        if message == 0x0021:  # WM_MOUSEACTIVATE
            return 3
        if message == 0x0201:  # WM_LBUTTONDOWN
            return 0
        if message == 0x0202:  # WM_LBUTTONUP
            # Defer Tk calls until the regular Tk tick, outside the native callback.
            self.click_pending = True
            return 0
        return self.user.DefWindowProcW(hwnd, message, wp, lp)

    def dispatch_click(self):
        if self.click_pending:
            self.click_pending = False
            self.on_click()

    def _text_mask(self, lines):
        length = self.SIZE * self.SIZE * 4
        C.memset(self.bits, 0, length)
        font = self.gdi.CreateFontW(-9 if len(lines) > 1 else -11, 0, 0, 0, 600,
                                   0, 0, 0, 1, 0, 0, 4, 0, "Segoe UI")
        if font:
            old = self.gdi.SelectObject(self.dc, font)
            self.gdi.SetBkMode(self.dc, 1)
            self.gdi.SetTextColor(self.dc, 0xffffff)
            for index, line in enumerate(lines):
                extent = Size()
                self.gdi.GetTextExtentPoint32W(self.dc, line, len(line), C.byref(extent))
                x = (self.SIZE - extent.cx) // 2
                y = ((self.SIZE - extent.cy) // 2 if len(lines) == 1
                     else 10 + index * 11)
                self.gdi.TextOutW(self.dc, x, y, line, len(line))
            self.gdi.GdiFlush()
            self.gdi.SelectObject(self.dc, old)
            self.gdi.DeleteObject(font)
        return C.string_at(self.bits, length)

    def update(self, x, y, progress, lines):
        key = (x, y, progress, tuple(lines))
        if key == self.last and self.visible:
            return
        mask = self._text_mask(lines)
        end = max(0, min(720, progress)) * math.tau / 720
        center = self.SIZE / 2
        radius = 15.5
        ex, ey = radius * math.sin(end), -radius * math.cos(end)
        pixels = bytearray(self.SIZE * self.SIZE * 4)
        def coverage(v):
            return max(0.0, min(1.0, v))
        for row in range(self.SIZE):
            for col in range(self.SIZE):
                i = (row * self.SIZE + col) * 4
                dx, dy = col + .5 - center, row + .5 - center
                distance = math.hypot(dx, dy)
                alpha = coverage(21.5 - distance)
                if not alpha:
                    continue
                edge = 39 * coverage(distance - 19.8)
                red = green = blue = edge
                track = coverage(1.7 - abs(distance - radius))
                red = red*(1-track) + 74*track
                green = green*(1-track) + 50*track
                blue = blue*(1-track) + 20*track
                if end:
                    angle = math.atan2(dx, -dy) % math.tau
                    d = (abs(distance-radius) if angle <= end else
                         min(math.hypot(dx, dy+radius), math.hypot(dx-ex, dy-ey)))
                    arc = coverage(1.7 - d)
                    red = red*(1-arc) + 255*arc
                    green = green*(1-arc) + 159*arc
                    blue = blue*(1-arc) + 10*arc
                text = max(mask[i], mask[i+1], mask[i+2]) / 255
                red = red*(1-text) + 255*text
                green = green*(1-text) + 159*text
                blue = blue*(1-text) + 10*text
                pixels[i:i+4] = bytes((round(blue*alpha), round(green*alpha),
                                       round(red*alpha), round(255*alpha)))
        C.memmove(self.bits, bytes(pixels), len(pixels))
        dest, size, source = W.POINT(x, y), Size(self.SIZE, self.SIZE), W.POINT(0, 0)
        blend = Blend(0, 0, 255, 1)
        if not self.user.UpdateLayeredWindow(self.hwnd, None, C.byref(dest), C.byref(size),
                                             self.dc, C.byref(source), 0, C.byref(blend), 2):
            raise C.WinError(C.get_last_error())
        if not self.visible:
            self.user.ShowWindow(self.hwnd, 4)
        self.last, self.visible = key, True

    def hide(self):
        if self.hwnd and self.visible:
            self.user.ShowWindow(self.hwnd, 0)
        self.visible = False

    def close(self):
        if self.dc and self.old_bitmap:
            self.gdi.SelectObject(self.dc, self.old_bitmap)
        if self.bitmap:
            self.gdi.DeleteObject(self.bitmap)
        if self.dc:
            self.gdi.DeleteDC(self.dc)
        if self.hwnd:
            self.user.DestroyWindow(self.hwnd)
        if getattr(self, "instance", None) and getattr(self, "class_name", None):
            self.user.UnregisterClassW(self.class_name, self.instance)
        self.hwnd = self.dc = self.bitmap = self.old_bitmap = None
