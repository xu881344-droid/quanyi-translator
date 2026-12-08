from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "QuanYi"
APP_DISPLAY_NAME = "泉译"
APP_VERSION = "1.1.1"
ORG_NAME = "QuanYi"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Return a bundled resource path both in source and PyInstaller builds."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    return project_root() / relative


def appdata_dir() -> Path:
    raw = os.environ.get("APPDATA")
    base = Path(raw) if raw else Path.home() / "AppData" / "Roaming"
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def localappdata_dir() -> Path:
    raw = os.environ.get("LOCALAPPDATA")
    base = Path(raw) if raw else Path.home() / "AppData" / "Local"
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_file() -> Path:
    return appdata_dir() / "settings.json"


def log_dir() -> Path:
    path = localappdata_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def icon_path() -> Path:
    return resource_path("assets/icon.ico")


def ocr_script_path() -> Path:
    return resource_path("tools/win_ocr.ps1")
