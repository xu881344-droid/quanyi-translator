from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import logging

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget

from . import win32

log = logging.getLogger(__name__)

HOTKEY_ID = 0x5348


class _NativeHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, manager: "HotkeyManager") -> None:
        super().__init__()
        self._manager = manager

    def nativeEventFilter(self, event_type, message):  # noqa: N802
        try:
            msg = wt.MSG.from_address(int(message))
            if msg.message == win32.WM_HOTKEY and int(msg.wParam) == HOTKEY_ID:
                self._manager.activated.emit()
        except Exception:
            log.debug("native hotkey filter error", exc_info=True)
        return False, 0


class HotkeyManager(QObject):
    activated = Signal()

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._app = app
        self._filter = _NativeHotkeyFilter(self)
        app.installNativeEventFilter(self._filter)
        self._window = QWidget()
        self._window.setWindowTitle("QuanYi Hotkey Window")
        self._window.setObjectName("QuanYiHotkeyWindow")
        self._window.resize(1, 1)
        self._window.move(-10000, -10000)
        self._spec = ""
        self._registered = False

    @property
    def current_spec(self) -> str:
        return self._spec

    @property
    def hwnd(self) -> int:
        return int(self._window.winId())

    def _unregister_current(self) -> None:
        if self._registered:
            win32.unregister_hotkey(self.hwnd, HOTKEY_ID)
            self._registered = False

    def register(self, spec: str) -> str:
        modifiers, vk, display = win32.parse_hotkey(spec)
        previous = self._spec
        was_registered = self._registered
        self._unregister_current()
        try:
            win32.register_hotkey(self.hwnd, HOTKEY_ID, display)
        except Exception:
            if was_registered and previous:
                try:
                    win32.register_hotkey(self.hwnd, HOTKEY_ID, previous)
                    self._registered = True
                except Exception:
                    self._registered = False
                    log.exception("failed to restore previous global hotkey")
            raise
        self._spec = display
        self._registered = True
        log.info("global hotkey registered: %s", display)
        return display

    def unregister(self) -> None:
        self._unregister_current()
        self._spec = ""

    def shutdown(self) -> None:
        self.unregister()
        try:
            self._app.removeNativeEventFilter(self._filter)
        except Exception:
            log.debug("failed to remove native event filter", exc_info=True)


_QT_KEY_NAMES = {
    Qt.Key.Key_Space: "Space",
}
for _letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    _QT_KEY_NAMES[getattr(Qt.Key, f"Key_{_letter}")] = _letter
for _digit in "0123456789":
    _QT_KEY_NAMES[getattr(Qt.Key, f"Key_{_digit}")] = _digit
for _number in range(1, 13):
    _QT_KEY_NAMES[getattr(Qt.Key, f"Key_F{_number}")] = f"F{_number}"


def hotkey_from_key_event(event) -> tuple[str | None, str]:
    """Convert a Qt key press to a canonical hotkey string.

    Returns (hotkey, message).  hotkey is None while the user has only pressed
    modifier keys or an unsupported key.
    """
    key = event.key()
    if key in {
        Qt.Key.Key_Control,
        Qt.Key.Key_Shift,
        Qt.Key.Key_Alt,
        Qt.Key.Key_Meta,
        Qt.Key.Key_AltGr,
    }:
        return None, "请继续按下字母、数字或 F1–F12"
    key_name = _QT_KEY_NAMES.get(key)
    if key_name is None:
        return None, "仅支持字母、数字或 F1–F12"
    modifiers = event.modifiers()
    names: list[str] = []
    if modifiers & Qt.KeyboardModifier.ControlModifier:
        names.append("Ctrl")
    if modifiers & Qt.KeyboardModifier.AltModifier:
        names.append("Alt")
    if modifiers & Qt.KeyboardModifier.ShiftModifier:
        names.append("Shift")
    if modifiers & Qt.KeyboardModifier.MetaModifier:
        names.append("Win")
    if not any(name in {"Ctrl", "Alt"} for name in names):
        return None, "至少需要同时按住 Ctrl 或 Alt（Shift 可叠加）"
    names.append(key_name)
    spec = "+".join(names)
    try:
        _mods, _vk, display = win32.parse_hotkey(spec)
    except win32.HotkeyError as exc:
        return None, str(exc)
    return display, ""
