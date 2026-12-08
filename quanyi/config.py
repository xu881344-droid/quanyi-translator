from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from pathlib import Path
from typing import Any

from .languages import AUTO, BY_CODE, DEFAULT_TARGET
from .paths import config_file

log = logging.getLogger(__name__)

PROVIDERS = ("auto", "mymemory", "llm")
HOTKEY_DEFAULT = "Alt+Q"


@dataclass
class Settings:
    hotkey: str = HOTKEY_DEFAULT
    target_language: str = DEFAULT_TARGET
    source_language: str = AUTO
    provider: str = "auto"
    mymemory_email: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    ocr_language: str = ""
    autostart: bool = False
    first_run: bool = True

    def copy(self) -> "Settings":
        return Settings(**asdict(self))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["_version"] = 1
        return data


_VALID_FIELDS = {f.name for f in fields(Settings)}


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"1", "true", "yes", "on"}:
            return True
        if low in {"0", "false", "no", "off"}:
            return False
    return default


def _clean_str(value: Any, default: str, max_len: int = 2048) -> str:
    if not isinstance(value, str):
        return default
    value = value.strip()
    if len(value) > max_len:
        value = value[:max_len]
    return value


def normalize_settings(raw: dict[str, Any] | None) -> Settings:
    settings = Settings()
    if not isinstance(raw, dict):
        return settings

    hotkey = _clean_str(raw.get("hotkey"), settings.hotkey, 80) or settings.hotkey
    settings.hotkey = hotkey
    target = _clean_str(raw.get("target_language"), settings.target_language, 40)
    settings.target_language = target if target in BY_CODE else DEFAULT_TARGET
    source = _clean_str(raw.get("source_language"), AUTO, 40)
    settings.source_language = source if source == AUTO or source in BY_CODE else AUTO
    provider = _clean_str(raw.get("provider"), "auto", 20)
    settings.provider = provider if provider in PROVIDERS else "auto"
    settings.mymemory_email = _clean_str(raw.get("mymemory_email"), "", 254)
    settings.llm_base_url = _clean_str(
        raw.get("llm_base_url"), settings.llm_base_url, 500
    ) or settings.llm_base_url
    settings.llm_api_key = _clean_str(raw.get("llm_api_key"), "", 1000)
    settings.llm_model = _clean_str(raw.get("llm_model"), settings.llm_model, 120) or settings.llm_model
    settings.ocr_language = _clean_str(raw.get("ocr_language"), "", 64)
    settings.autostart = _as_bool(raw.get("autostart"), False)
    settings.first_run = _as_bool(raw.get("first_run"), True)
    return settings


def load_settings() -> Settings:
    path = config_file()
    if not path.exists():
        return Settings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict):
            raise ValueError("settings root is not an object")
        settings = normalize_settings(raw)
        log.info("settings loaded from %s", path)
        return settings
    except Exception as exc:  # noqa: BLE001
        log.exception("failed to load settings: %s", exc)
        try:
            backup = path.with_name(path.stem + f".broken-{datetime.now():%Y%m%d-%H%M%S}.json")
            os.replace(path, backup)
            log.warning("corrupt settings backed up to %s", backup)
        except OSError:
            log.exception("could not back up corrupt settings")
        return Settings()


def save_settings(settings: Settings) -> None:
    path = config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(settings.to_dict(), ensure_ascii=False, indent=2)
    fd, temp_name = tempfile.mkstemp(prefix="settings-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        log.info("settings saved to %s", path)
    except Exception:
        log.exception("failed to save settings")
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
