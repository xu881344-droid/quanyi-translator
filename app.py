from __future__ import annotations

import argparse
import ctypes
import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from quanyi import __version__
from quanyi.application import QuanYiApplication, _app_icon
from quanyi.logging_setup import configure_logging
from quanyi.paths import APP_DISPLAY_NAME, APP_NAME, ORG_NAME
from quanyi.single_instance import create_server, send_command
from quanyi.theme import apply_theme

log = logging.getLogger(__name__)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="QuanYi",
        description="泉译 — 全局截图翻译",
    )
    parser.add_argument("--capture", action="store_true", help="启动后立即开始截图翻译")
    parser.add_argument("--settings", action="store_true", help="启动后打开设置")
    parser.add_argument("--clipboard", action="store_true", help="翻译当前剪贴板文字")
    parser.add_argument("--voice", action="store_true", help="打开语音输入")
    parser.add_argument("--quit", action="store_true", help="退出正在运行的泉译")
    parser.add_argument("--autostart", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--version", action="store_true", help="显示版本后退出")
    args, _unknown = parser.parse_known_args(argv)
    return args


def _set_app_user_model_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("QuanYi.Translator.1")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    args = parse_args(argv[1:])
    if args.version:
        print(f"泉译 QuanYi {__version__}")
        return 0
    configure_logging()
    log.info("starting %s %s, args=%s", APP_DISPLAY_NAME, __version__, argv[1:])
    _set_app_user_model_id()
    if sys.platform != "win32":
        log.error("QuanYi only supports Windows")
        return 2

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setQuitOnLastWindowClosed(False)
    apply_theme(app)
    app.setWindowIcon(_app_icon())

    if args.quit:
        target = "quit"
    elif args.capture:
        target = "capture"
    elif args.settings:
        target = "settings"
    elif args.clipboard:
        target = "clipboard"
    elif args.voice:
        target = "voice"
    elif args.autostart:
        target = "quiet"
    else:
        target = "activate"

    if send_command(target):
        log.info("command forwarded to running instance: %s", target)
        return 0
    if args.quit:
        log.info("quit requested but no running instance was found")
        return 0

    server = create_server()
    initial_action = None
    if args.capture:
        initial_action = "capture"
    elif args.settings:
        initial_action = "settings"
    elif args.clipboard:
        initial_action = "clipboard"
    elif args.voice:
        initial_action = "voice"

    try:
        controller = QuanYiApplication(app, server)
        controller.start(initial_action=initial_action, autostart_launch=args.autostart)
    except Exception as exc:  # noqa: BLE001
        log.exception("failed to start application")
        QMessageBox.critical(
            None,
            "泉译启动失败",
            f"泉译无法启动：{exc}\n\n详细信息已写入日志：%LOCALAPPDATA%\\QuanYi\\logs\\quanyi.log",
        )
        return 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
