from __future__ import annotations

import ctypes
import logging
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRect, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QSystemTrayIcon,
)

from . import autostart, icons
from .config import Settings, load_settings, save_settings
from .hotkeys import HotkeyManager
from .languages import language_name
from .logging_setup import set_error_notifier
from .ocr import get_installed_ocr_languages
from .overlay import CaptureSelection, CaptureSession
from .paths import APP_DISPLAY_NAME, icon_path
from .result_window import ResultWindow
from .settings_window import SettingsWindow
from .translate import TranslationService
from .voice_window import VoiceWindow
from .welcome import WelcomeWindow
from .widgets import CardWindow

log = logging.getLogger(__name__)


def _app_icon() -> QIcon:
    path = icon_path()
    if path.exists():
        icon = QIcon(str(path))
        if not icon.isNull():
            return icon
    return icons.make_app_icon()


def _sync_autostart(settings: Settings) -> None:
    try:
        enabled = autostart.is_enabled()
        if settings.autostart != enabled:
            settings.autostart = enabled
            save_settings(settings)
            log.info("autostart state synced from registry: %s", enabled)
        elif enabled and not autostart.current_command_is_current():
            autostart.set_enabled(True)
            log.info("autostart command refreshed")
    except Exception:
        log.debug("could not sync autostart state", exc_info=True)


class QuanYiApplication(QObject):
    def __init__(
        self,
        app: QApplication,
        server: QLocalServer | None = None,
    ) -> None:
        super().__init__()
        self.app = app
        self.settings = load_settings()
        self._server = server
        self._server_sockets: list[QLocalSocket] = []
        self._server_buffers: dict[int, bytearray] = {}
        self._translation = TranslationService()
        self._hotkey = HotkeyManager(app)
        self._hotkey.activated.connect(self._on_hotkey)
        self._hotkey_ok = False
        self._pending_notice: tuple[str, str] | None = None
        self._result: ResultWindow | None = None
        self._welcome: WelcomeWindow | None = None
        self._settings_window: SettingsWindow | None = None
        self._voice_window: VoiceWindow | None = None
        self._overlay_session: CaptureSession | None = None
        self._capture_pending = False
        self._restore_result_after_cancel = False
        self._last_hotkey_at = 0.0
        self._shutting_down = False
        self._welcome_timer = QTimer(self)
        self._welcome_timer.setSingleShot(True)
        self._welcome_timer.timeout.connect(self.show_welcome)
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(self._show_pending_notice)
        self._cleaned_up = False
        self._tray = None
        self._menu = None
        self._capture_action = None
        self._clipboard_action = None
        self._settings_action = None
        self._help_action = None
        self._quit_action = None
        _sync_autostart(self.settings)
        self._build_tray()
        self._install_server(server)
        self._register_hotkey()
        set_error_notifier(self._notify_error)
        self.app.aboutToQuit.connect(self._cleanup)
        log.info("application initialized")

    # --------------------------------------------------------------- startup
    def start(self, initial_action: str | None = None, autostart_launch: bool = False) -> None:
        if self._tray is not None:
            self._tray.show()
        self._update_hotkey_ui()
        try:
            self._ensure_result().prewarm_ocr()
        except Exception:
            log.debug("could not prewarm OCR", exc_info=True)
        if self.settings.provider == "auto":
            self._translation.prewarm_async()
        self._install_initial_actions(initial_action, autostart_launch)
        if self._pending_notice is not None:
            self._notice_timer.start(700)
        if not self._hotkey_ok and initial_action not in {"capture", "clipboard"}:
            QTimer.singleShot(900, self.open_settings)

    def _show_pending_notice(self) -> None:
        if self._pending_notice is None:
            return
        title, message = self._pending_notice
        self._pending_notice = None
        self._notify(title, message)

    def _stop_startup_popups(self) -> None:
        self._welcome_timer.stop()
        self._notice_timer.stop()

    def _install_initial_actions(self, initial_action: str | None, autostart_launch: bool) -> None:
        if initial_action == "capture":
            self._mark_first_run_seen()
            QTimer.singleShot(350, self.start_capture)
            return
        if initial_action == "settings":
            self._mark_first_run_seen()
            QTimer.singleShot(250, self.open_settings)
            return
        if initial_action == "clipboard":
            self._mark_first_run_seen()
            QTimer.singleShot(300, self.translate_clipboard)
            return
        if initial_action == "voice":
            self._mark_first_run_seen()
            QTimer.singleShot(300, self.open_voice)
            return
        if autostart_launch:
            return
        if self.settings.first_run and self._hotkey_ok:
            self._welcome_timer.start(400)
        else:
            self._mark_first_run_seen()

    def _build_tray(self) -> None:
        available = QSystemTrayIcon.isSystemTrayAvailable()
        if not available:
            log.warning("system tray is not available")
        tray = QSystemTrayIcon(_app_icon(), self)
        menu = QMenu()
        menu.setStyleSheet(
            "QMenu { padding: 6px; } QMenu::item { min-width: 190px; }"
        )
        self._capture_action = QAction(icons.make_icon("camera", "#E9EBF0"), "截图翻译", menu)
        self._capture_action.triggered.connect(self.start_capture)
        menu.addAction(self._capture_action)
        self._clipboard_action = QAction(
            icons.make_icon("translate", "#E9EBF0"), "翻译剪贴板", menu
        )
        self._clipboard_action.triggered.connect(self.translate_clipboard)
        menu.addAction(self._clipboard_action)
        self._voice_action = QAction(
            icons.make_icon("mic", "#E9EBF0"), "语音输入", menu
        )
        self._voice_action.triggered.connect(self.open_voice)
        menu.addAction(self._voice_action)
        menu.addSeparator()
        self._settings_action = QAction(icons.make_icon("settings", "#E9EBF0"), "设置", menu)
        self._settings_action.triggered.connect(self.open_settings)
        menu.addAction(self._settings_action)
        self._help_action = QAction(icons.make_icon("help", "#E9EBF0"), "使用说明", menu)
        self._help_action.triggered.connect(self.show_welcome)
        menu.addAction(self._help_action)
        menu.addSeparator()
        self._quit_action = QAction(icons.make_icon("close", "#E9EBF0"), "退出泉译", menu)
        self._quit_action.triggered.connect(self.quit_app)
        menu.addAction(self._quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.setToolTip(f"{APP_DISPLAY_NAME} · 截图翻译")
        self._tray = tray
        self._menu = menu
        if available:
            tray.show()

    def _update_hotkey_ui(self) -> None:
        hotkey = self._hotkey.current_spec or self.settings.hotkey
        if self._tray is not None:
            self._tray.setToolTip(f"{APP_DISPLAY_NAME} · {hotkey or '快捷键未注册'}")
        if self._capture_action is not None:
            self._capture_action.setText(f"截图翻译    {hotkey}" if hotkey else "截图翻译")
        if self._result is not None and self._hotkey.current_spec:
            self._result.recapture_button.setToolTip(
                f"重新框选截图 ({self._hotkey.current_spec})"
            )

    def _on_tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.start_capture()

    def _register_hotkey(self) -> None:
        configured = self.settings.hotkey
        candidates: list[str] = []
        for candidate in [
            configured,
            "Alt+Q",
            "Alt+Z",
            "Ctrl+Alt+Q",
            "Ctrl+Alt+T",
            "Ctrl+Alt+Shift+T",
        ]:
            if candidate and candidate not in candidates:
                candidates.append(candidate)
        last_error: Exception | None = None
        for candidate in candidates:
            try:
                actual = self._hotkey.register(candidate)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue
            self._hotkey_ok = True
            if actual != configured:
                self.settings.hotkey = actual
                try:
                    save_settings(self.settings)
                except Exception:
                    log.exception("failed to persist fallback hotkey")
                self._pending_notice = (
                    "快捷键已调整",
                    f"原快捷键不可用，已改用 {actual}。可以在设置中重新选择。",
                )
            log.info("hotkey ready: %s", actual)
            self._update_hotkey_ui()
            return
        log.error("all hotkey candidates failed: %s", last_error)
        self._hotkey_ok = False
        self._pending_notice = (
            "快捷键注册失败",
            "可能被其他程序占用。请从托盘菜单打开设置，选择新的快捷键。",
        )

    # ------------------------------------------------------------- commands
    def _install_server(self, server: QLocalServer | None) -> None:
        if server is None:
            return
        server.newConnection.connect(self._accept_connections)

    def _accept_connections(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                break
            self._server_sockets.append(socket)
            self._server_buffers[id(socket)] = bytearray()
            socket.readyRead.connect(lambda s=socket: self._read_server_socket(s))
            socket.disconnected.connect(lambda s=socket: self._drop_server_socket(s))
            if socket.bytesAvailable():
                self._read_server_socket(socket)

    def _read_server_socket(self, socket: QLocalSocket) -> None:
        key = id(socket)
        buffer = self._server_buffers.setdefault(key, bytearray())
        try:
            buffer.extend(bytes(socket.readAll()))
        except Exception:
            log.debug("failed reading local command", exc_info=True)
            self._drop_server_socket(socket)
            return
        while b"\n" in buffer:
            raw, _, rest = bytes(buffer).partition(b"\n")
            buffer[:] = rest
            command = raw.decode("utf-8", "replace").strip()
            if command:
                self._dispatch_command(command)
                self._drop_server_socket(socket)
                return

    def _drop_server_socket(self, socket: QLocalSocket) -> None:
        self._server_buffers.pop(id(socket), None)
        try:
            if socket in self._server_sockets:
                self._server_sockets.remove(socket)
            socket.deleteLater()
        except Exception:
            pass

    def _dispatch_command(self, command: str) -> None:
        log.info("received instance command: %s", command)
        if command == "capture":
            self.start_capture()
        elif command == "clipboard":
            self.translate_clipboard()
        elif command == "voice":
            self.open_voice()
        elif command == "settings":
            self.open_settings()
        elif command == "help":
            self.show_welcome()
        elif command == "quit":
            self.quit_app()
        elif command == "activate":
            if self._welcome is not None and self._welcome.isVisible():
                self._welcome.raise_()
            elif self.settings.first_run:
                self.show_welcome()
            else:
                self._notify(
                    APP_DISPLAY_NAME,
                    f"泉译已在后台运行。按 {self._hotkey.current_spec or '托盘菜单'} 截图翻译。",
                )
        elif command == "quiet":
            log.debug("quiet activation command ignored")

    # --------------------------------------------------------------- capture
    def _on_hotkey(self) -> None:
        now = time.monotonic()
        if now - self._last_hotkey_at < 0.42:
            return
        self._last_hotkey_at = now
        self.start_capture()

    def start_capture(self) -> None:
        if self._shutting_down:
            return
        if self._settings_window is not None and self._settings_window.isVisible():
            QApplication.beep()
            self._settings_window.raise_()
            return
        if self._capture_pending or self._overlay_session is not None:
            return
        self._stop_startup_popups()
        self._mark_first_run_seen()
        hide_delay = 0
        if self._voice_window is not None and self._voice_window.isVisible():
            self._voice_window.close()
            hide_delay = 60
        if self._welcome is not None and self._welcome.isVisible():
            self._welcome.close()
            hide_delay = 60
        self._restore_result_after_cancel = bool(
            self._result is not None and self._result.isVisible()
        )
        if self._restore_result_after_cancel and self._result is not None:
            self._result.hide()
            hide_delay = 60
        self._capture_pending = True
        self._capture_requested_at = time.monotonic()
        QTimer.singleShot(hide_delay, self._begin_capture)

    def _begin_capture(self) -> None:
        self._capture_pending = False
        if self._shutting_down:
            return
        session = CaptureSession()
        session.finished.connect(self._on_capture_finished)
        session.cancelled.connect(self._on_capture_cancelled)
        self._overlay_session = session
        try:
            session.start()
            started_at = getattr(self, "_capture_requested_at", time.monotonic())
            log.info(
                "overlay ready in %d ms",
                int((time.monotonic() - started_at) * 1000),
            )
        except Exception as exc:
            log.exception("failed to start capture")
            self._overlay_session = None
            try:
                session.finished.disconnect()
                session.cancelled.disconnect()
                session.cancel()
                session.deleteLater()
            except Exception:
                pass
            self._restore_result_window()
            self._notify(
                "无法开始截图",
                str(exc) or "屏幕截图失败，请稍后重试。",
            )

    def _on_capture_finished(self, selection: CaptureSelection) -> None:
        session = self._overlay_session
        self._overlay_session = None
        self._restore_result_after_cancel = False
        if session is not None:
            session.deleteLater()
        self._show_result(selection)

    def _on_capture_cancelled(self) -> None:
        session = self._overlay_session
        self._overlay_session = None
        if session is not None:
            session.deleteLater()
        self._restore_result_window()

    def _restore_result_window(self) -> None:
        if self._restore_result_after_cancel and self._result is not None:
            self._result.show()
            self._result.raise_()
        self._restore_result_after_cancel = False

    def _show_result(self, selection: CaptureSelection) -> None:
        result = self._ensure_result()
        result.show_capture(selection, self.settings, selection.anchor_rect)
        self._mark_first_run_seen()

    def _ensure_result(self) -> ResultWindow:
        if self._result is None:
            result = ResultWindow(self._translation)
            result.settings_requested.connect(self.open_settings)
            result.capture_requested.connect(self.start_capture)
            result.voice_requested.connect(self.open_voice)
            result.setWindowIcon(_app_icon())
            self._result = result
            self._update_hotkey_ui()
        return self._result

    # ------------------------------------------------------------- clipboard
    def translate_clipboard(self) -> None:
        if self._shutting_down:
            return
        if self._settings_window is not None and self._settings_window.isVisible():
            QApplication.beep()
            return
        if self._overlay_session is not None or self._capture_pending:
            return
        self._stop_startup_popups()
        self._mark_first_run_seen()
        if self._welcome is not None and self._welcome.isVisible():
            self._welcome.close()
        text = self.app.clipboard().text()
        if not text or not text.strip():
            self._notify("剪贴板为空", "先复制一段文字，再从托盘选择“翻译剪贴板”。")
            return
        result = self._ensure_result()
        result.show_text(text, self.settings, anchor=None)

    # ------------------------------------------------------------------ voice
    def open_voice(self) -> None:
        if self._shutting_down:
            return
        if self._settings_window is not None and self._settings_window.isVisible():
            # Voice input is an explicit user action; close the settings dialog
            # rather than silently ignoring the command behind it.
            self._settings_window.close()
        if self._overlay_session is not None or self._capture_pending:
            QApplication.beep()
            return
        if self._voice_window is not None and self._voice_window.isVisible():
            self._voice_window.raise_()
            self._voice_window.activateWindow()
            return
        self._stop_startup_popups()
        self._mark_first_run_seen()
        if self._welcome is not None and self._welcome.isVisible():
            self._welcome.close()
        if self._voice_window is not None:
            try:
                self._voice_window.deleteLater()
            except Exception:
                pass
            self._voice_window = None
        window = VoiceWindow(self.settings.target_language)
        window.translation_requested.connect(self._translate_voice_text)
        window.closed.connect(self._on_voice_closed)
        window.setWindowIcon(_app_icon())
        self._voice_window = window
        window.show_fade()
        window.raise_()
        window.activateWindow()

    def _on_voice_closed(self) -> None:
        window = self._voice_window
        self._voice_window = None
        if window is not None:
            window.deleteLater()

    def _translate_voice_text(self, text: str) -> None:
        if not text.strip():
            return
        window = self._voice_window
        self._voice_window = None
        if window is not None:
            try:
                window.close()
                window.deleteLater()
            except Exception:
                pass
        result = self._ensure_result()
        result.show_text(text, self.settings, anchor=None)

    # -------------------------------------------------------------- windows
    def _create_welcome(self) -> WelcomeWindow:
        hotkey = self._hotkey.current_spec or self.settings.hotkey or "快捷键未注册"
        window = WelcomeWindow(hotkey)
        window.capture_requested.connect(self.start_capture)
        window.settings_requested.connect(self.open_settings)
        window.closed.connect(self._on_welcome_closed)
        window.setWindowIcon(_app_icon())
        return window

    def show_welcome(self) -> None:
        if self._shutting_down:
            return
        if self._settings_window is not None and self._settings_window.isVisible():
            self._settings_window.raise_()
            return
        if self._overlay_session is not None or self._capture_pending:
            return
        if self._welcome is not None and self._welcome.isVisible():
            self._welcome.raise_()
            self._welcome.activateWindow()
            return
        if self._welcome is not None:
            try:
                self._welcome.deleteLater()
            except Exception:
                pass
            self._welcome = None
        self._welcome = self._create_welcome()
        self._welcome.show_fade()
        self._welcome.raise_()
        self._welcome.activateWindow()

    def _on_welcome_closed(self) -> None:
        self._mark_first_run_seen()
        window = self._welcome
        self._welcome = None
        if window is not None:
            window.deleteLater()

    def open_settings(self) -> None:
        if self._shutting_down:
            return
        if self._overlay_session is not None or self._capture_pending:
            QApplication.beep()
            return
        if self._settings_window is not None and self._settings_window.isVisible():
            self._settings_window.raise_()
            self._settings_window.activateWindow()
            return
        self._stop_startup_popups()
        self._mark_first_run_seen()
        if self._welcome is not None and self._welcome.isVisible():
            self._welcome.close()
        languages: list[str] = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            languages = get_installed_ocr_languages()
        finally:
            QApplication.restoreOverrideCursor()
        window = SettingsWindow(
            self.settings,
            self._apply_settings,
            installed_ocr_languages=languages,
        )
        window.closed.connect(self._on_settings_closed)
        window.setWindowIcon(_app_icon())
        self._settings_window = window
        window._center_on_screen(self._settings_screen())
        window.show_fade()
        window.raise_()
        window.activateWindow()

    def _settings_screen(self):
        if self._result is not None and self._result.isVisible():
            return self._result.screen()
        return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()

    def _on_settings_closed(self) -> None:
        window = self._settings_window
        self._settings_window = None
        if window is not None:
            window.deleteLater()

    def _apply_settings(self, new_settings: Settings) -> tuple[bool, str]:
        if self._shutting_down:
            return False, "泉译正在退出。"
        old_settings = self.settings.copy()
        old_hotkey = self._hotkey.current_spec
        hotkey_changed = new_settings.hotkey != old_hotkey
        autostart_changed = new_settings.autostart != old_settings.autostart
        registered_new = False
        if hotkey_changed:
            try:
                actual = self._hotkey.register(new_settings.hotkey)
            except Exception as exc:  # noqa: BLE001
                return False, str(exc)
            new_settings.hotkey = actual
            registered_new = True
        if autostart_changed:
            try:
                autostart.set_enabled(new_settings.autostart)
            except Exception as exc:  # noqa: BLE001
                log.exception("failed to update autostart")
                if registered_new:
                    self._restore_hotkey(old_hotkey, old_settings.hotkey)
                return False, str(exc)
        new_settings.first_run = self.settings.first_run
        try:
            save_settings(new_settings)
        except Exception as exc:  # noqa: BLE001
            log.exception("failed to save applied settings")
            if registered_new:
                self._restore_hotkey(old_hotkey, old_settings.hotkey)
            if autostart_changed:
                try:
                    autostart.set_enabled(old_settings.autostart)
                except Exception:
                    log.exception("failed to roll back autostart")
            return False, f"保存设置失败：{exc}"
        self.settings = new_settings
        self._update_hotkey_ui()
        if self._result is not None:
            self._result.recapture_button.setToolTip(
                f"重新框选截图 ({self._hotkey.current_spec})"
            )
        self._notify("设置已保存", "新的设置已经生效。")
        log.info("settings applied")
        return True, ""

    def _restore_hotkey(self, old_spec: str, fallback_spec: str) -> None:
        try:
            if old_spec:
                self._hotkey.register(old_spec)
            else:
                self._hotkey.register(fallback_spec)
        except Exception:
            log.exception("failed to restore previous hotkey")

    # ---------------------------------------------------------------- first
    def _mark_first_run_seen(self) -> None:
        if not self.settings.first_run:
            return
        self.settings.first_run = False
        try:
            save_settings(self.settings)
        except Exception:
            log.exception("failed to persist first-run flag")

    # --------------------------------------------------------------- notices
    def _notify(self, title: str, message: str) -> None:
        if self._tray is not None and self._tray.isVisible():
            try:
                self._tray.showMessage(
                    title,
                    message,
                    QSystemTrayIcon.MessageIcon.Information,
                    4000,
                )
                return
            except Exception:
                log.debug("tray notification failed", exc_info=True)
        log.info("notification: %s — %s", title, message)

    def _notify_error(self, message: str) -> None:
        if self._shutting_down:
            return
        self._notify("泉译遇到问题", message)

    # ------------------------------------------------------------------ quit
    def quit_app(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        log.info("quit requested")
        session = self._overlay_session
        self._overlay_session = None
        if session is not None:
            try:
                session.finished.disconnect()
                session.cancelled.disconnect()
                session.cancel()
                session.deleteLater()
            except Exception:
                log.debug("failed to close capture session during quit", exc_info=True)
        for window in (self._settings_window, self._welcome, self._result):
            if window is not None:
                try:
                    window.close()
                except Exception:
                    log.debug("failed to close window during quit", exc_info=True)
        self._settings_window = None
        self._welcome = None
        self._result = None
        self._cleanup()
        self.app.quit()

    def _cleanup(self) -> None:
        if self._cleaned_up:
            return
        self._cleaned_up = True
        self._shutting_down = True
        log.info("cleaning up")
        try:
            set_error_notifier(None)
        except Exception:
            pass
        try:
            self._hotkey.shutdown()
        except Exception:
            log.debug("failed to unregister hotkey", exc_info=True)
        if self._server is not None:
            try:
                self._server.close()
            except Exception:
                pass
        if self._tray is not None:
            try:
                self._tray.hide()
            except Exception:
                pass
        try:
            QThreadPool.globalInstance().clear()
            QThreadPool.globalInstance().waitForDone(1200)
        except Exception:
            pass
