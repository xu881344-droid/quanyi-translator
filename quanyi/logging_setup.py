from __future__ import annotations

import faulthandler
import logging
import logging.handlers
import os
import sys
import threading
from typing import Callable

from .paths import log_dir

_notifier: Callable[[str], None] | None = None
_fault_file = None


def configure_logging() -> None:
    global _fault_file
    level_name = os.environ.get("QUANYI_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        root.removeHandler(handler)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
    )
    file_handler = logging.handlers.RotatingFileHandler(
        log_dir() / "quanyi.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
    if sys.stderr is not None and not getattr(sys, "frozen", False):
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(formatter)
        root.addHandler(stream)
    logging.getLogger("urllib").setLevel(logging.WARNING)
    try:
        _fault_file = open(log_dir() / "crash.log", "a", encoding="utf-8")
        faulthandler.enable(file=_fault_file, all_threads=True)
    except Exception:
        pass
    sys.excepthook = _excepthook
    threading.excepthook = _thread_excepthook
    logging.getLogger(__name__).info(
        "logging initialized (pid=%s, frozen=%s)", os.getpid(), getattr(sys, "frozen", False)
    )


def set_error_notifier(callback: Callable[[str], None] | None) -> None:
    global _notifier
    _notifier = callback


def _notify_safely(message: str) -> None:
    if _notifier is None:
        return
    try:
        _notifier(message)
    except Exception:
        logging.getLogger(__name__).debug("error notifier failed", exc_info=True)


def _excepthook(exc_type, exc_value, exc_tb) -> None:
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    logging.getLogger("unhandled").critical(
        "unhandled exception", exc_info=(exc_type, exc_value, exc_tb)
    )
    _notify_safely("泉译遇到一个意外错误，详细信息已写入日志。如果功能异常，请重启泉译。")


def _thread_excepthook(args) -> None:
    if args.exc_type is SystemExit:
        return
    logging.getLogger("unhandled").critical(
        "unhandled exception in thread %s",
        getattr(args.thread, "name", "?"),
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )
    _notify_safely("后台任务出现错误，详细信息已写入日志。")
