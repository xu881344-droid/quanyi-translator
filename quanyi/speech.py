"""Windows speech recognition bridge.

Recognition runs in a short-lived PowerShell process using the Windows
System.Speech dictation engine.  It is deliberately a helper process: the
recognizer only supports one microphone session at a time and can be stopped
by terminating the helper without leaving audio threads in the Qt app.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from .paths import resource_path

log = logging.getLogger(__name__)

_CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_POWERSHELL = str(
    Path(os.environ.get("SystemRoot", r"C:\Windows"))
    / "System32"
    / "WindowsPowerShell"
    / "v1.0"
    / "powershell.exe"
)
if not Path(_POWERSHELL).exists():
    _POWERSHELL = "powershell.exe"

_LANGUAGE_LABELS = {
    "zh-CN": "中文普通话",
    "zh-TW": "中文（台湾）",
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "ja-JP": "日本語",
    "ko-KR": "한국어",
    "fr-FR": "Français",
    "de-DE": "Deutsch",
    "es-ES": "Español",
}

_lock = threading.Lock()
_cached_languages: list[tuple[str, str]] | None = None


class SpeechError(RuntimeError):
    pass


@dataclass(slots=True)
class SpeechResult:
    text: str
    confidence: float
    language: str


def _decode(data: bytes) -> str:
    if not data:
        return ""
    for encoding in ("utf-8", "utf-16-le", "mbcs"):
        try:
            return data.decode(encoding)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def _helper_path() -> Path:
    path = resource_path("tools/speech_input.ps1")
    if not path.exists():
        raise SpeechError("缺少语音识别组件，请重新安装泉译")
    return path


def available_languages(force: bool = False) -> list[tuple[str, str]]:
    """Return installed recognition cultures as ``(tag, friendly name)``."""
    global _cached_languages
    with _lock:
        if _cached_languages is not None and not force:
            return list(_cached_languages)
        command = (
            "Add-Type -AssemblyName System.Speech; "
            "[System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | "
            "ForEach-Object { $_.Culture.Name }"
        )
        try:
            proc = subprocess.run(
                [
                    _POWERSHELL,
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    command,
                ],
                capture_output=True,
                timeout=20,
                creationflags=_CREATE_NO_WINDOW,
            )
        except Exception:
            log.debug("failed to query speech recognizers", exc_info=True)
            return []
        if proc.returncode != 0:
            log.warning("speech recognizer query failed: %s", _decode(proc.stderr)[:400])
            return []
        seen: set[str] = set()
        result: list[tuple[str, str]] = []
        for line in _decode(proc.stdout).splitlines():
            tag = line.strip()
            if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", tag):
                continue
            if tag in seen:
                continue
            seen.add(tag)
            result.append((tag, _LANGUAGE_LABELS.get(tag, tag)))
        _cached_languages = result
        log.info("speech recognition languages: %s", ", ".join(t for t, _ in result))
        return list(result)


def recognize_once(language: str, timeout_seconds: int = 15) -> SpeechResult:
    helper = _helper_path()
    with tempfile.TemporaryDirectory(prefix="quanyi-speech-") as temp_dir:
        output = Path(temp_dir) / "speech.json"
        timeout = max(8, min(50, timeout_seconds + 20))
        try:
            proc = subprocess.run(
                [
                    _POWERSHELL,
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(helper),
                    "-Language",
                    language,
                    "-TimeoutSeconds",
                    str(max(3, min(45, timeout_seconds))),
                    "-OutputFile",
                    str(output),
                ],
                capture_output=True,
                timeout=timeout,
                creationflags=_CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired as exc:
            raise SpeechError("语音识别超时，请重试") from exc
        except Exception as exc:
            raise SpeechError(f"无法启动语音识别：{exc}") from exc
        if not output.exists():
            detail = _decode(proc.stderr).strip()
            raise SpeechError(detail[:300] or "语音识别没有返回结果")
        try:
            data = json.loads(output.read_text(encoding="utf-8"))
        except Exception as exc:
            raise SpeechError("语音识别返回格式无效") from exc
        if not data.get("ok"):
            code = str(data.get("error") or "")
            if code == "no_recognizer":
                raise SpeechError("本机未安装该语言的语音识别组件")
            if code == "no_speech":
                raise SpeechError("没有听到声音，请靠近麦克风再试一次")
            if code == "mic_unavailable":
                raise SpeechError("无法使用麦克风，请检查 Windows 麦克风权限")
            raise SpeechError(code.removeprefix("error: ").strip() or "语音识别失败")
        text = str(data.get("text") or "").strip()
        confidence = float(data.get("confidence") or 0.0)
        if not text:
            raise SpeechError("没有识别到内容，请再说一次")
        # Dictation engines sometimes turn background noise into a long,
        # extremely low-confidence phrase.  Treat that as "didn't hear you"
        # instead of translating gibberish.
        if confidence < 0.25:
            raise SpeechError("没有听清，请靠近麦克风清楚地说一遍")
        return SpeechResult(
            text=text,
            confidence=confidence,
            language=str(data.get("language") or language),
        )


def microphone_hint() -> str:
    return "首次使用需要在 Windows 设置 → 隐私和安全性 → 麦克风 中允许桌面应用访问。"
