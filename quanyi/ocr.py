from __future__ import annotations

import difflib
import importlib.util
import io
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageStat
from PySide6.QtCore import QBuffer, QIODevice, QPointF
from PySide6.QtGui import QImage

from .languages import Language, language_for_ocr_tag
from .paths import ocr_script_path
from .textutil import (
    char_stats,
    cleanup_ocr_lines,
    is_meaningful_text,
    normalize_ocr_text,
    ocr_candidate_score,
)

log = logging.getLogger(__name__)

WINDOWS_AUTO = "__windows__"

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


class OcrError(RuntimeError):
    pass


class OcrNoText(OcrError):
    pass


class OcrUnavailable(OcrError):
    pass


@dataclass(slots=True)
class OcrEngineResult:
    language_tag: str
    text: str
    lines: list[str] = field(default_factory=list)
    error: str = ""


@dataclass(slots=True)
class OcrOutput:
    text: str
    engine_tag: str
    language: Language | None
    elapsed_ms: int
    candidates: list[OcrEngineResult] = field(default_factory=list)
    used_enhancement: bool = False
    backend: str = "windows"
    confidence: float = 0.0


@dataclass(slots=True)
class RapidLine:
    text: str
    score: float
    top: float
    left: float
    height: float


def rapid_ocr_available() -> bool:
    try:
        return importlib.util.find_spec("rapidocr_onnxruntime") is not None
    except Exception:
        return False


_installed_lock = threading.Lock()
_installed_cache: list[str] | None = None


def powershell_path() -> str:
    return _POWERSHELL


def decode_powershell_output(data: bytes) -> str:
    if not data:
        return ""
    for encoding in ("utf-8", "utf-16-le", "mbcs"):
        try:
            return data.decode(encoding)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def get_installed_ocr_languages(force: bool = False) -> list[str]:
    global _installed_cache
    with _installed_lock:
        if _installed_cache is not None and not force:
            return list(_installed_cache)
        command = (
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null; "
            "[Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | "
            "ForEach-Object { $_.LanguageTag }"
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
            if proc.returncode != 0:
                log.warning(
                    "failed to query OCR languages: %s",
                    decode_powershell_output(proc.stderr)[:500],
                )
                return []
            tags = [
                line.strip()
                for line in decode_powershell_output(proc.stdout).splitlines()
                if line.strip()
            ]
            _installed_cache = tags
            log.info("Windows OCR languages: %s", ", ".join(tags) or "(none)")
            return list(tags)
        except Exception:
            log.exception("failed to query OCR languages")
            return []


def _qimage_to_pil(image: QImage) -> Image.Image:
    if image.isNull():
        raise OcrError("待识别的截图无效")
    try:
        converted = image.convertToFormat(QImage.Format.Format_RGBA8888)
        width = converted.width()
        height = converted.height()
        stride = converted.bytesPerLine()
        data = bytes(converted.constBits())
        if len(data) < stride * height:
            raise ValueError("image buffer is smaller than expected")
        pil = Image.frombuffer(
            "RGBA", (width, height), data, "raw", "RGBA", stride, 1
        ).copy()
        return pil.convert("RGB")
    except Exception as exc:
        raise OcrError(f"无法读取待识别图像：{exc}") from exc


def _mask_polygon(
    image: Image.Image, polygon: list[QPointF]
) -> Image.Image:
    if not polygon:
        return image.convert("RGB")
    image = image.convert("RGB")
    width, height = image.size
    if width < 2 or height < 2:
        return image
    points = [(float(p.x()), float(p.y())) for p in polygon]
    super_scale = 4
    mask_big = Image.new("L", (width * super_scale, height * super_scale), 0)
    draw = ImageDraw.Draw(mask_big)
    draw.polygon(
        [(x * super_scale, y * super_scale) for x, y in points], fill=255
    )
    mask = mask_big.resize((width, height), Image.Resampling.LANCZOS)
    gray = image.convert("L")
    try:
        mean_brightness = ImageStat.Stat(gray, mask=mask).mean[0]
    except Exception:
        mean_brightness = 128.0
    fill = (248, 248, 248) if mean_brightness > 128 else (12, 13, 16)
    background = Image.new("RGB", (width, height), fill)
    background.paste(image, (0, 0), mask)
    return background


def _maybe_resize(image: Image.Image) -> Image.Image:
    width, height = image.size
    max_side = max(width, height)
    if max_side > 3300:
        factor = 3300 / max_side
        return image.resize(
            (max(1, int(width * factor)), max(1, int(height * factor))),
            Image.Resampling.LANCZOS,
        )
    if width < 1400 and height < 320:
        factor = 2.0
        if max(width, height) * factor <= 3300:
            return image.resize(
                (max(1, int(width * factor)), max(1, int(height * factor))),
                Image.Resampling.LANCZOS,
            )
    return image


def _enhanced(image: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(image)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    stats = ImageStat.Stat(gray)
    if stats.mean and stats.mean[0] < 120:
        gray = ImageOps.invert(gray)
    width, height = gray.size
    if max(width, height) < 2800 and min(width, height) < 900:
        factor = 2
        gray = gray.resize(
            (max(1, width * factor), max(1, height * factor)),
            Image.Resampling.LANCZOS,
        )
    return gray.convert("RGB")


def _parse_response(payload: dict) -> list[OcrEngineResult]:
    results: list[OcrEngineResult] = []
    for item in payload.get("engines") or []:
        if not isinstance(item, dict):
            continue
        language_tag = str(item.get("language") or "")
        error = str(item.get("error") or "")
        lines = item.get("lines") or []
        line_texts: list[str] = []
        if isinstance(lines, list):
            for line in lines:
                if isinstance(line, dict):
                    value = normalize_ocr_text(str(line.get("text") or ""))
                    if value:
                        line_texts.append(value)
        raw_text = str(item.get("text") or "")
        text = cleanup_ocr_lines(line_texts) if line_texts else normalize_ocr_text(raw_text)
        if not line_texts:
            line_texts = [line for line in text.splitlines() if line.strip()]
        results.append(
            OcrEngineResult(
                language_tag=language_tag,
                text=text,
                lines=line_texts,
                error=error,
            )
        )
    return results


_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def _latin_key(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum() or ch.isspace()).strip()


def _merge_mixed_ocr(
    primary: OcrEngineResult, candidates: list[OcrEngineResult]
) -> tuple[str, int]:
    """Use the Latin OCR engine to repair Latin lines in a CJK result.

    Windows' Chinese OCR engine can read embedded English, but often changes
    letter shapes (for example ``Hello`` becomes ``4ellO``).  The dedicated
    Latin engine reads those lines correctly.  Lines that contain any CJK
    characters are always kept from the primary engine; predominantly Latin
    lines are matched by similarity and replaced.
    """
    primary_lines = primary.lines or [line for line in primary.text.splitlines() if line.strip()]
    if not any(_CJK_RE.search(line) for line in primary_lines):
        return primary.text, 0
    latin_lines: list[str] = []
    for candidate in candidates:
        if candidate is primary or not candidate.text:
            continue
        for line in candidate.lines:
            if _CJK_RE.search(line):
                continue
            if len(_LATIN_RE.findall(line)) >= 3:
                latin_lines.append(line)
    if not latin_lines:
        return cleanup_ocr_lines(primary_lines), 0
    replacements = 0
    merged: list[str] = []
    for line in primary_lines:
        if _CJK_RE.search(line):
            merged.append(line)
            continue
        key = _latin_key(line)
        if len(_LATIN_RE.findall(line)) < 2 or len(key) < 3:
            merged.append(line)
            continue
        best_line = ""
        best_ratio = 0.0
        for candidate_line in latin_lines:
            candidate_key = _latin_key(candidate_line)
            if not candidate_key:
                continue
            ratio = difflib.SequenceMatcher(None, key, candidate_key).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_line = candidate_line
        if best_ratio >= 0.72 and best_line:
            if best_line != line:
                replacements += 1
            merged.append(best_line)
        else:
            merged.append(line)
    return cleanup_ocr_lines(merged), replacements


class _RapidOcrBackend:
    """Thin, lazily initialised wrapper around the optional high precision OCR."""

    NAME = "RapidOCR · PP-OCRv3"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._engine = None
        self._failed = False

    def available(self) -> bool:
        return rapid_ocr_available()

    def _ensure_engine_locked(self):
        if self._engine is not None or self._failed:
            return self._engine
        try:
            from rapidocr_onnxruntime import RapidOCR

            log.info("initializing high precision OCR engine")
            self._engine = RapidOCR(use_angle_cls=False)
            log.info("high precision OCR engine ready")
        except Exception:
            self._failed = True
            log.exception("failed to initialize high precision OCR engine")
        return self._engine

    def prewarm(self) -> None:
        with self._lock:
            self._ensure_engine_locked()

    def recognize(self, image: Image.Image) -> list[RapidLine]:
        with self._lock:
            engine = self._ensure_engine_locked()
            if engine is None:
                raise OcrUnavailable("高精度 OCR 引擎不可用")
            try:
                import numpy as np

                rgb = np.asarray(image.convert("RGB"))
                bgr = np.ascontiguousarray(rgb[:, :, ::-1])
                raw, _elapsed = engine(bgr)
            except Exception as exc:
                log.exception("high precision OCR inference failed")
                raise OcrError(f"高精度 OCR 识别失败：{exc}") from exc
        lines: list[RapidLine] = []
        for item in raw or []:
            try:
                box, text, score = item
            except Exception:
                continue
            text = normalize_ocr_text(str(text or ""))
            if not text:
                continue
            try:
                points = [(float(point[0]), float(point[1])) for point in box]
                top = min(point[1] for point in points)
                bottom = max(point[1] for point in points)
                left = min(point[0] for point in points)
                height = max(1.0, bottom - top)
                score_value = float(score)
            except Exception:
                top, left, height, score_value = 0.0, 0.0, 1.0, 0.0
            if score_value < 0.30:
                continue
            lines.append(
                RapidLine(
                    text=text,
                    score=score_value,
                    top=top,
                    left=left,
                    height=height,
                )
            )
        lines.sort(key=lambda line: (round(line.top / 8.0), line.left))
        return lines


class OcrService:
    def __init__(self) -> None:
        self._script = ocr_script_path()
        self._rapid = _RapidOcrBackend()
        self._prewarm_started = False

    @property
    def script_path(self) -> Path:
        return self._script

    def prewarm_async(self) -> None:
        if self._prewarm_started or not self._rapid.available():
            return
        self._prewarm_started = True
        thread = threading.Thread(
            target=self._rapid.prewarm,
            name="rapid-ocr-prewarm",
            daemon=True,
        )
        thread.start()

    def recognize(
        self,
        image: QImage,
        polygon: list[QPointF] | None = None,
        preferred_language: str = "",
    ) -> OcrOutput:
        started = time.perf_counter()
        preferred = (preferred_language or "").strip()
        base = _qimage_to_pil(image)
        base = _mask_polygon(base, polygon or [])
        use_rapid = preferred == "" and self._rapid.available()
        if use_rapid:
            try:
                rapid_output = self._recognize_rapid(base, started)
                if rapid_output is not None:
                    return rapid_output
            except OcrNoText:
                raise
            except Exception:
                log.exception("high precision OCR failed; falling back to Windows OCR")
        return self._recognize_windows(base, preferred, started)

    def _recognize_rapid(self, base: Image.Image, started: float) -> OcrOutput | None:
        max_side = max(base.size)
        if max_side > 1600:
            factor = 1600 / max_side
            base = base.resize(
                (max(1, int(base.width * factor)), max(1, int(base.height * factor))),
                Image.Resampling.LANCZOS,
            )
        lines = self._rapid.recognize(base)
        if not lines:
            return None
        text = cleanup_ocr_lines([line.text for line in lines])
        if not is_meaningful_text(text):
            return None
        scores = [line.score for line in lines]
        average = sum(scores) / len(scores) if scores else 0.0
        if average < 0.45:
            log.info("high precision OCR confidence too low (%.2f); trying Windows OCR", average)
            return None
        stats = char_stats(text)
        has_cjk = stats["han"] + stats["kana"] + stats["hangul"] > 0
        tag = "zh-Hans" if has_cjk else "en-US"
        language = language_for_ocr_tag(tag)
        elapsed = int((time.perf_counter() - started) * 1000)
        log.info(
            "OCR done in %d ms (backend=rapid, chars=%d, confidence=%.2f, lines=%d)",
            elapsed,
            len(text),
            average,
            len(lines),
        )
        if os.environ.get("QUANYI_DEBUG_TEXT") == "1":
            log.info("OCR text: %s", text.replace("\n", " / ")[:2000])
        return OcrOutput(
            text=text,
            engine_tag=f"{self._rapid.NAME}",
            language=language,
            elapsed_ms=elapsed,
            candidates=[],
            used_enhancement=False,
            backend="rapid",
            confidence=average,
        )

    def _recognize_windows(
        self, base: Image.Image, preferred: str, started: float
    ) -> OcrOutput:
        if not self._script.exists():
            raise OcrUnavailable(
                "缺少 Windows OCR 组件（tools/win_ocr.ps1），请重新安装泉译"
            )
        installed = get_installed_ocr_languages()
        if not installed:
            raise OcrUnavailable(
                "未检测到 Windows OCR 语言包。请在 Windows「设置 → 时间和语言 → "
                "语言和区域」中为语言添加“光学字符识别”功能后重试。"
            )
        languages = preferred
        if languages == WINDOWS_AUTO:
            languages = ""
        if languages and languages not in installed:
            log.info("preferred OCR language %s is not installed; using auto", languages)
            languages = ""
        if not languages and len(installed) > 6:
            # More engines means more latency.  The most common engines are
            # tried first; all installed engines are still available through
            # the explicit setting.
            ordered = sorted(
                installed,
                key=lambda tag: (
                    0
                    if tag.lower().startswith("zh-hans")
                    else 1
                    if tag.lower().startswith("en")
                    else 2
                    if tag.lower().startswith("zh")
                    else 3
                ),
            )
            languages = ",".join(ordered[:6])
        base = _maybe_resize(base)
        with tempfile.TemporaryDirectory(prefix="quanyi-ocr-") as temp_dir:
            base_path = Path(temp_dir) / "capture.png"
            base.save(base_path, "PNG")
            results = self._run_ocr(base_path, languages)
            best = self._best_result(results)
            used_enhancement = False
            if not best or not is_meaningful_text(best.text):
                enhanced = _enhanced(base)
                enhanced_path = Path(temp_dir) / "capture_enhanced.png"
                enhanced.save(enhanced_path, "PNG")
                try:
                    extra = self._run_ocr(enhanced_path, languages)
                    used_enhancement = True
                    combined = results + [
                        OcrEngineResult(
                            language_tag=item.language_tag,
                            text=item.text,
                            lines=item.lines,
                            error=item.error,
                        )
                        for item in extra
                    ]
                    best_extra = self._best_result(extra)
                    if best_extra is not None and (
                        best is None
                        or ocr_candidate_score(best_extra.text, best_extra.language_tag)
                        > ocr_candidate_score(best.text, best.language_tag)
                    ):
                        best = best_extra
                        results = combined
                except Exception:
                    log.debug("enhanced OCR pass failed", exc_info=True)
            if best is None or not is_meaningful_text(best.text):
                raise OcrNoText(
                    "没有识别到文字。请扩大选区、避开模糊小字，或安装更多 Windows OCR 语言包。"
                )
            reconstructed, merged_lines = _merge_mixed_ocr(best, results)
            text = normalize_ocr_text(reconstructed or best.text)
            tag = best.language_tag
            language = language_for_ocr_tag(tag)
            elapsed = int((time.perf_counter() - started) * 1000)
            log.info(
                "OCR done in %d ms (engine=%s, chars=%d, latin_merge=%d, enhanced=%s)",
                elapsed,
                tag,
                len(text),
                merged_lines,
                used_enhancement,
            )
            if os.environ.get("QUANYI_DEBUG_TEXT") == "1":
                log.info("OCR text: %s", text.replace("\n", " / ")[:2000])
            return OcrOutput(
                text=text,
                engine_tag=tag,
                language=language,
                elapsed_ms=elapsed,
                candidates=results,
                used_enhancement=used_enhancement,
                backend="windows",
            )

    def _best_result(self, results: list[OcrEngineResult]) -> OcrEngineResult | None:
        usable = [item for item in results if item.text and item.text.strip()]
        if not usable:
            return None
        return max(
            usable,
            key=lambda item: ocr_candidate_score(item.text, item.language_tag),
        )

    def _run_ocr(self, image_path: Path, languages: str) -> list[OcrEngineResult]:
        out_path = image_path.with_suffix(".json")
        command = [
            _POWERSHELL,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(self._script),
            "-ImagePath",
            str(image_path),
            "-OutPath",
            str(out_path),
        ]
        if languages:
            command.extend(["-Languages", languages])
        try:
            proc = subprocess.run(
                command,
                capture_output=True,
                timeout=35,
                creationflags=_CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired as exc:
            raise OcrError("OCR 识别超时，请尝试更小的选区") from exc
        except Exception as exc:
            raise OcrError(f"无法启动 Windows OCR：{exc}") from exc
        if not out_path.exists():
            stderr = decode_powershell_output(proc.stderr)[:600]
            raise OcrError(f"OCR 组件没有返回结果。{stderr}")
        try:
            payload = json.loads(out_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            raise OcrError(f"OCR 返回结果无法解析：{exc}") from exc
        if not isinstance(payload, dict):
            raise OcrError("OCR 返回结果格式无效")
        if not payload.get("ok"):
            message = str(payload.get("error") or "").strip()
            if "language" in message.lower():
                message = "Windows OCR 语言包不可用，请在系统设置中安装"
            raise OcrError(f"OCR 识别失败：{message or '未知错误'}")
        results = _parse_response(payload)
        if not results:
            if languages:
                # A preferred language may have been removed since the cache
                # was populated.  Fall back to all installed engines once.
                log.info("requested OCR languages unavailable, retrying with auto")
                return self._run_ocr(image_path, "")
            raise OcrUnavailable("Windows OCR 没有可用的识别引擎")
        errors = [item.error for item in results if item.error]
        if errors and all(not item.text for item in results):
            raise OcrError(f"OCR 识别失败：{errors[0][:200]}")
        return results


# Backwards-compatible alias for callers/tests from the Windows-only version.
WindowsOcr = OcrService

