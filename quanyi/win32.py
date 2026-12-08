from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import logging
from dataclasses import dataclass

from PySide6.QtGui import QImage

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0
BI_RGB = 0
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
MONITORINFOF_PRIMARY = 0x00000001
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

CAPTUREBLT = 0x40000000


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wt.LONG),
        ("top", wt.LONG),
        ("right", wt.LONG),
        ("bottom", wt.LONG),
    ]

    def width(self) -> int:
        return int(self.right - self.left)

    def height(self) -> int:
        return int(self.bottom - self.top)


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wt.DWORD),
        ("szDevice", wt.WCHAR * 32),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD),
        ("biWidth", wt.LONG),
        ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [
        ("length", wt.UINT),
        ("flags", wt.UINT),
        ("showCmd", wt.UINT),
        ("ptMinPosition", wt.POINT),
        ("ptMaxPosition", wt.POINT),
        ("rcNormalPosition", RECT),
    ]


@dataclass(frozen=True, slots=True)
class Monitor:
    handle: int
    device: str
    x: int
    y: int
    width: int
    height: int
    primary: bool

    @property
    def rect(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.width, self.height)


@dataclass(frozen=True, slots=True)
class WindowInfo:
    hwnd: int
    title: str
    class_name: str
    pid: int
    x: int
    y: int
    width: int
    height: int

    @property
    def rect(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.width, self.height)

    def contains(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height


class CaptureError(RuntimeError):
    pass


class HotkeyError(RuntimeError):
    pass


user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.ReleaseDC.restype = ctypes.c_int
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.BitBlt.argtypes = [
    wt.HDC,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wt.HDC,
    ctypes.c_int,
    ctypes.c_int,
    wt.DWORD,
]
gdi32.BitBlt.restype = wt.BOOL
gdi32.GetDIBits.argtypes = [
    wt.HDC,
    wt.HBITMAP,
    wt.UINT,
    wt.UINT,
    ctypes.c_void_p,
    ctypes.POINTER(BITMAPINFO),
    wt.UINT,
]
gdi32.GetDIBits.restype = ctypes.c_int
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteObject.restype = wt.BOOL
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.DeleteDC.restype = wt.BOOL

user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.GetCursorPos.restype = wt.BOOL
user32.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
user32.GetMonitorInfoW.restype = wt.BOOL
user32.EnumDisplayMonitors.argtypes = [
    wt.HDC,
    ctypes.POINTER(RECT),
    ctypes.c_void_p,
    wt.LPARAM,
]
user32.EnumDisplayMonitors.restype = wt.BOOL
user32.EnumWindows.argtypes = [ctypes.c_void_p, wt.LPARAM]
user32.EnumWindows.restype = wt.BOOL
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindowVisible.restype = wt.BOOL
user32.IsIconic.argtypes = [wt.HWND]
user32.IsIconic.restype = wt.BOOL
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wt.BOOL
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.RegisterHotKey.restype = wt.BOOL
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wt.BOOL
user32.GetForegroundWindow.restype = wt.HWND
user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
user32.AttachThreadInput.restype = wt.BOOL
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.restype = wt.BOOL
user32.BringWindowToTop.argtypes = [wt.HWND]
user32.BringWindowToTop.restype = wt.BOOL
user32.SetActiveWindow.argtypes = [wt.HWND]
user32.SetActiveWindow.restype = wt.HWND
user32.SetFocus.argtypes = [wt.HWND]
user32.SetFocus.restype = wt.HWND
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.ShowWindow.restype = wt.BOOL
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GetCurrentThreadId.restype = wt.DWORD
dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

try:
    user32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
except AttributeError:  # pragma: no cover - 32 bit fallback
    user32.GetWindowLongPtrW = user32.GetWindowLongW
    user32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_long

_SHELL_CLASSES = {
    "progman",
    "workerw",
    "shell_traywnd",
    "shell_secondarytraywnd",
    "windows.ui.core.corewindow",
    "foregroundstaging",
    "applicationmanager_desktopshellwindow",
}


def cursor_pos() -> tuple[int, int]:
    point = wt.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)):
        raise CaptureError("无法获取鼠标位置")
    return int(point.x), int(point.y)


def monitor_list() -> list[Monitor]:
    monitors: list[Monitor] = []
    callback_type = ctypes.WINFUNCTYPE(
        ctypes.c_int, wt.HMONITOR, wt.HDC, ctypes.POINTER(RECT), wt.LPARAM
    )

    def _callback(hmonitor, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            rect = info.rcMonitor
            monitors.append(
                Monitor(
                    handle=int(hmonitor or 0),
                    device=str(info.szDevice),
                    x=int(rect.left),
                    y=int(rect.top),
                    width=int(rect.right - rect.left),
                    height=int(rect.bottom - rect.top),
                    primary=bool(info.dwFlags & MONITORINFOF_PRIMARY),
                )
            )
        return 1

    cb = callback_type(_callback)
    if not user32.EnumDisplayMonitors(None, None, cb, 0):
        error = ctypes.get_last_error()
        raise CaptureError(f"枚举显示器失败（错误码 {error}）")
    if not monitors:
        raise CaptureError("未找到显示器")
    monitors.sort(key=lambda m: (not m.primary, m.x, m.y))
    return monitors


def capture_rect(x: int, y: int, width: int, height: int) -> QImage:
    if width <= 0 or height <= 0:
        raise CaptureError("截图区域尺寸无效")
    screen_dc = user32.GetDC(None)
    if not screen_dc:
        raise CaptureError("无法获取屏幕设备上下文")
    mem_dc = None
    bitmap = None
    old_object = None
    try:
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        if not mem_dc:
            raise CaptureError("创建截图缓冲区失败")
        bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
        if not bitmap:
            raise CaptureError("创建截图位图失败")
        old_object = gdi32.SelectObject(mem_dc, bitmap)
        if not gdi32.BitBlt(mem_dc, 0, 0, width, height, screen_dc, x, y, SRCCOPY):
            raise CaptureError(f"抓取屏幕失败（错误码 {ctypes.get_last_error()}）")
        info = BITMAPINFO()
        info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        info.bmiHeader.biCompression = BI_RGB
        stride = width * 4
        buffer = ctypes.create_string_buffer(stride * height)
        lines = gdi32.GetDIBits(
            mem_dc, bitmap, 0, height, buffer, ctypes.byref(info), DIB_RGB_COLORS
        )
        if lines != height:
            raise CaptureError(f"读取截图像素失败（{lines}/{height}）")
        image = QImage(
            buffer,
            width,
            height,
            stride,
            QImage.Format.Format_RGB32,
        ).copy()
        if image.isNull():
            raise CaptureError("生成截图图像失败")
        return image
    finally:
        if old_object:
            gdi32.SelectObject(mem_dc, old_object)
        if bitmap:
            gdi32.DeleteObject(bitmap)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        if screen_dc:
            user32.ReleaseDC(None, screen_dc)


def _window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    rect = RECT()
    result = dwmapi.DwmGetWindowAttribute(
        hwnd,
        DWMWA_EXTENDED_FRAME_BOUNDS,
        ctypes.byref(rect),
        ctypes.sizeof(rect),
    )
    if result != 0 or rect.width() <= 0 or rect.height() <= 0:
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
    if rect.width() <= 0 or rect.height() <= 0:
        return None
    return int(rect.left), int(rect.top), int(rect.width()), int(rect.height())


def _is_cloaked(hwnd: int) -> bool:
    cloaked = ctypes.c_int(0)
    result = dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
    )
    return result == 0 and cloaked.value != 0


def list_windows(exclude_pid: int | None = None) -> list[WindowInfo]:
    current_pid = int(exclude_pid or 0)
    windows: list[WindowInfo] = []
    callback_type = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def _callback(hwnd, _data):
        try:
            hwnd_int = int(hwnd)
            if not user32.IsWindowVisible(hwnd):
                return True
            if user32.IsIconic(hwnd):
                return True
            if _is_cloaked(hwnd_int):
                return True
            process_id = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
            if current_pid and int(process_id.value) == current_pid:
                return True
            text_len = user32.GetWindowTextLengthW(hwnd)
            if text_len <= 0:
                return True
            title_buffer = ctypes.create_unicode_buffer(text_len + 1)
            user32.GetWindowTextW(hwnd, title_buffer, text_len + 1)
            title = title_buffer.value.strip()
            if not title:
                return True
            class_buffer = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, class_buffer, 256)
            class_name = class_buffer.value.strip()
            if class_name.lower() in _SHELL_CLASSES:
                return True
            extended_style = int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) or 0)
            if extended_style & (WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE):
                return True
            rect = _window_rect(hwnd_int)
            if not rect:
                return True
            x, y, width, height = rect
            if width < 60 or height < 40:
                return True
            windows.append(
                WindowInfo(
                    hwnd=hwnd_int,
                    title=title,
                    class_name=class_name,
                    pid=int(process_id.value),
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                )
            )
        except Exception:  # noqa: BLE001 - never break the enumeration callback
            log.debug("failed to inspect a window", exc_info=True)
        return True

    callback = callback_type(_callback)
    if not user32.EnumWindows(callback, 0):
        raise CaptureError("枚举窗口失败")
    return windows


def find_window_at(windows: list[WindowInfo], x: int, y: int) -> WindowInfo | None:
    for window in windows:
        if window.contains(x, y):
            return window
    return None


_MOD_NAMES = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
    "super": MOD_WIN,
}

_KEY_NAMES: dict[str, int] = {
    "space": 0x20,
    "spacebar": 0x20,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "backspace": 0x08,
    "insert": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "printscreen": 0x2C,
    "prtsc": 0x2C,
    "pause": 0x13,
}
_KEY_NAMES.update({f"f{i}": 0x6F + i for i in range(1, 25)})

# Windows itself owns these shortcuts.  We deliberately do not allow them to
# be registered by the app, and Windows-key combinations are rejected entirely
# because the shell reserves most of them.
_RESERVED_WINDOWS_HOTKEYS: set[tuple[int, int]] = {
    (MOD_ALT, 0x73),  # Alt+F4: close active window
    (MOD_ALT, 0x09),  # Alt+Tab: switch windows
    (MOD_ALT, 0x1B),  # Alt+Esc: cycle windows
    (MOD_ALT, 0x20),  # Alt+Space: window menu
    (MOD_ALT, 0x2C),  # Alt+PrintScreen: capture active window
    (MOD_CONTROL, 0x1B),  # Ctrl+Esc: Start menu
    (MOD_CONTROL | MOD_SHIFT, 0x1B),  # Ctrl+Shift+Esc: Task Manager
    (MOD_CONTROL | MOD_ALT, 0x2E),  # Ctrl+Alt+Delete (also protected by the OS)
    (MOD_CONTROL | MOD_ALT, 0x09),  # Ctrl+Alt+Tab
}


def _is_reserved_windows_hotkey(modifiers: int, vk: int) -> bool:
    return (modifiers, vk) in _RESERVED_WINDOWS_HOTKEYS


def parse_hotkey(spec: str) -> tuple[int, int, str]:
    if not isinstance(spec, str) or not spec.strip():
        raise HotkeyError("快捷键不能为空")
    parts = [part.strip() for part in spec.replace("＋", "+").split("+") if part.strip()]
    modifiers = 0
    key_name: str | None = None
    for part in parts:
        low = part.lower()
        if low in _MOD_NAMES:
            bit = _MOD_NAMES[low]
            if modifiers & bit:
                raise HotkeyError("快捷键中包含重复的修饰键")
            modifiers |= bit
            continue
        if key_name is not None:
            raise HotkeyError("快捷键只能包含一个主按键")
        key_name = part
    if key_name is None:
        raise HotkeyError("快捷键缺少主按键")
    if modifiers & MOD_WIN:
        raise HotkeyError(
            "Windows 键组合会和系统快捷键冲突，请改用 Ctrl、Alt 或 Shift"
        )
    if modifiers == 0:
        raise HotkeyError("快捷键至少需要 Ctrl 或 Alt（Shift 可叠加）")
    low_key = key_name.lower()
    if len(low_key) == 1 and low_key.isalnum():
        vk = ord(low_key.upper())
    elif low_key in _KEY_NAMES:
        vk = _KEY_NAMES[low_key]
    else:
        raise HotkeyError(f"不支持的主按键：{key_name}")
    if _is_reserved_windows_hotkey(modifiers, vk):
        display = format_hotkey(modifiers, vk)
        raise HotkeyError(f"{display} 是 Windows 系统快捷键，请换一个组合")
    display = format_hotkey(modifiers, vk)
    return modifiers, vk, display


_MOD_LABELS = [
    (MOD_CONTROL, "Ctrl"),
    (MOD_ALT, "Alt"),
    (MOD_SHIFT, "Shift"),
    (MOD_WIN, "Win"),
]
_VK_LABELS = {value: key.upper() for key, value in _KEY_NAMES.items() if len(key) <= 10}
_VK_LABELS.update({0x20: "Space", 0x09: "Tab", 0x0D: "Enter", 0x1B: "Esc"})


def format_hotkey(modifiers: int, vk: int) -> str:
    names = [label for bit, label in _MOD_LABELS if modifiers & bit]
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        key = chr(vk)
    elif 0x70 <= vk <= 0x87:
        key = f"F{vk - 0x6F}"
    else:
        key = _VK_LABELS.get(vk, f"VK{vk:02X}")
    names.append(key)
    return "+".join(names)


def normalized_hotkey(spec: str) -> str:
    modifiers, vk, display = parse_hotkey(spec)
    return display


def register_hotkey(hwnd: int, hotkey_id: int, spec: str) -> bool:
    modifiers, vk, _display = parse_hotkey(spec)
    if not user32.RegisterHotKey(hwnd, hotkey_id, modifiers | MOD_NOREPEAT, vk):
        error = ctypes.get_last_error()
        if error == 1409:
            raise HotkeyError("这个快捷键已经被其它程序占用，请换一个组合")
        raise HotkeyError(f"注册快捷键失败（错误码 {error}）")
    return True


def unregister_hotkey(hwnd: int, hotkey_id: int) -> None:
    try:
        user32.UnregisterHotKey(hwnd, hotkey_id)
    except Exception:
        log.debug("unregister hotkey failed", exc_info=True)


def foreground_window() -> int:
    return int(user32.GetForegroundWindow() or 0)


def force_foreground_window(hwnd: int) -> bool:
    """Bring a window to the foreground for immediate keyboard input.

    Windows can refuse SetForegroundWindow while another app owns the
    foreground.  Temporarily attaching to the foreground thread is the
    standard way for a screenshot overlay to receive keys such as Esc.
    """
    if not hwnd:
        return False
    target = wt.HWND(hwnd)
    foreground = user32.GetForegroundWindow()
    foreground_thread = 0
    attached = False
    try:
        if foreground:
            foreground_thread = int(
                user32.GetWindowThreadProcessId(foreground, None) or 0
            )
        current_thread = int(kernel32.GetCurrentThreadId())
        if foreground_thread and foreground_thread != current_thread:
            attached = bool(
                user32.AttachThreadInput(current_thread, foreground_thread, True)
            )
        user32.ShowWindow(target, 5)  # SW_SHOW
        user32.BringWindowToTop(target)
        user32.SetForegroundWindow(target)
        user32.SetActiveWindow(target)
        user32.SetFocus(target)
        return int(user32.GetForegroundWindow() or 0) == hwnd
    except Exception:
        log.debug("failed to force overlay foreground", exc_info=True)
        return False
    finally:
        if attached:
            try:
                user32.AttachThreadInput(current_thread, foreground_thread, False)
            except Exception:
                pass
