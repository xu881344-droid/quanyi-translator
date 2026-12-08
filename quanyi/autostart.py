from __future__ import annotations

import logging
import os
import subprocess
import sys
import winreg
from pathlib import Path

from .paths import project_root

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "QuanYiTranslator"


class AutostartError(RuntimeError):
    pass


def launch_command() -> str:
    if getattr(sys, "frozen", False):
        executable = sys.executable
        args = [executable, "--autostart"]
    else:
        executable = sys.executable
        pythonw = Path(executable).with_name("pythonw.exe")
        if pythonw.exists():
            executable = str(pythonw)
        script = project_root() / "app.py"
        args = [executable, str(script), "--autostart"]
    return subprocess.list2cmdline(args)


def is_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            value, _kind = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(isinstance(value, str) and value.strip())
    except FileNotFoundError:
        return False
    except OSError:
        log.debug("failed to read autostart registry value", exc_info=True)
        return False


def set_enabled(enabled: bool) -> None:
    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
    except OSError as exc:
        raise AutostartError(f"更新开机自启动设置失败：{exc}") from exc


def current_command_is_current() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            value, _kind = winreg.QueryValueEx(key, VALUE_NAME)
            return os.path.normcase(str(value)) == os.path.normcase(launch_command())
    except Exception:  # noqa: BLE001
        return False
