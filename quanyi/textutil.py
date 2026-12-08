from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_CJK = (
    r"\u1100-\u11ff"  # Hangul Jamo
    r"\u2e80-\u2eff"
    r"\u3001-\u303f"
    r"\u3040-\u30ff"  # kana
    r"\u3130-\u318f"
    r"\u3400-\u4dbf"
    r"\u4e00-\u9fff"
    r"\uf900-\ufaff"
    r"\uff01-\uff60"  # full-width punctuation/forms
    r"\uffe0-\uffe6"
)
_CJK_RE = re.compile(f"[{_CJK}]")
_HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_KANA_RE = re.compile(r"[\u3040-\u30ff\u31f0-\u31ff]")
_HANGUL_RE = re.compile(r"[\uac00-\ud7af\u1100-\u11ff\u3130-\u318f]")
_LATIN_RE = re.compile(r"[A-Za-z\u00c0-\u024f]")
_CYRILLIC_RE = re.compile(r"[\u0400-\u052f]")
_ARABIC_RE = re.compile(r"[\u0600-\u06ff\u0750-\u077f]")
_HEBREW_RE = re.compile(r"[\u0590-\u05ff]")
_GREEK_RE = re.compile(r"[\u0370-\u03ff]")
_THAI_RE = re.compile(r"[\u0e00-\u0e7f]")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")
_BENGALI_RE = re.compile(r"[\u0980-\u09ff]")
_GEORGIAN_RE = re.compile(r"[\u10a0-\u10ff]")
_ARMENIAN_RE = re.compile(r"[\u0530-\u058f]")
_KHMER_RE = re.compile(r"[\u1780-\u17ff]")
_LAO_RE = re.compile(r"[\u0e80-\u0eff]")
_MYANMAR_RE = re.compile(r"[\u1000-\u109f]")
_TAMIL_RE = re.compile(r"[\u0b80-\u0bff]")
_TELUGU_RE = re.compile(r"[\u0c00-\u0c7f]")
_GUJARATI_RE = re.compile(r"[\u0a80-\u0aff]")
_GURMUKHI_RE = re.compile(r"[\u0a00-\u0a7f]")
_SINHALA_RE = re.compile(r"[\u0d80-\u0dff]")

_SPACE_RE = re.compile(r"[ \t\u00a0\u2000-\u200b\u3000]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_CJK_SPACE_RE = re.compile(
    rf"(?<=[{_CJK}])(?:[ \t\u00a0\u3000]+)(?=[{_CJK}])"
)
_BEFORE_PUNCT_RE = re.compile(r"[ \t\u00a0\u3000]+([，。！？；：、,.!?;:）】》」』])")
_AFTER_OPEN_RE = re.compile(r"([（【《「『])[ \t\u00a0\u3000]+")


def char_stats(text: str) -> dict[str, int]:
    return {
        "han": len(_HAN_RE.findall(text)),
        "kana": len(_KANA_RE.findall(text)),
        "hangul": len(_HANGUL_RE.findall(text)),
        "latin": len(_LATIN_RE.findall(text)),
        "cyrillic": len(_CYRILLIC_RE.findall(text)),
        "arabic": len(_ARABIC_RE.findall(text)),
        "hebrew": len(_HEBREW_RE.findall(text)),
        "greek": len(_GREEK_RE.findall(text)),
        "thai": len(_THAI_RE.findall(text)),
        "devanagari": len(_DEVANAGARI_RE.findall(text)),
        "bengali": len(_BENGALI_RE.findall(text)),
        "georgian": len(_GEORGIAN_RE.findall(text)),
        "armenian": len(_ARMENIAN_RE.findall(text)),
        "khmer": len(_KHMER_RE.findall(text)),
        "lao": len(_LAO_RE.findall(text)),
        "myanmar": len(_MYANMAR_RE.findall(text)),
        "tamil": len(_TAMIL_RE.findall(text)),
        "telugu": len(_TELUGU_RE.findall(text)),
        "gujarati": len(_GUJARATI_RE.findall(text)),
        "gurmukhi": len(_GURMUKHI_RE.findall(text)),
        "sinhala": len(_SINHALA_RE.findall(text)),
    }


def detect_language(text: str) -> str:
    """Best-effort local detection used for labels and OCR selection.

    It intentionally only claims scripts it can distinguish.  For Latin text
    without a reliable signal it returns English; the online translator does
    its own auto detection in that case.
    """
    clean = (text or "").strip()
    if not clean:
        return "en"
    stats = char_stats(clean)
    non_space = len(re.sub(r"\s", "", clean))
    if non_space == 0:
        return "en"
    if stats["kana"] >= 1:
        return "ja"
    if stats["hangul"] >= 1:
        return "ko"
    if stats["han"] >= 1:
        # Han-only text could be Japanese, but a Chinese reading is the most
        # useful default when no kana are present.
        return "zh-Hans"
    checks = [
        ("arabic", 1.0, "ar"),
        ("hebrew", 1.0, "he"),
        ("thai", 1.0, "th"),
        ("devanagari", 1.0, "hi"),
        ("bengali", 1.0, "bn"),
        ("greek", 1.0, "el"),
        ("georgian", 1.0, "ka"),
        ("armenian", 1.0, "hy"),
        ("khmer", 1.0, "km"),
        ("lao", 1.0, "lo"),
        ("myanmar", 1.0, "my"),
        ("tamil", 1.0, "ta"),
        ("telugu", 1.0, "te"),
        ("gujarati", 1.0, "gu"),
        ("gurmukhi", 1.0, "pa"),
        ("sinhala", 1.0, "si"),
        ("cyrillic", 0.35, "ru"),
    ]
    for key, _threshold, code in checks:
        if stats[key] / max(non_space, 1) >= _threshold:
            return code
    return "en"


def normalize_ocr_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = _SPACE_RE.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = _CJK_SPACE_RE.sub("", text)
    text = _BEFORE_PUNCT_RE.sub(r"\1", text)
    text = _AFTER_OPEN_RE.sub(r"\1", text)
    text = _MULTI_NEWLINE_RE.sub("\n\n", text)
    # Remove stray spaces at line edges after the CJK substitutions.
    text = "\n".join(line.strip() for line in text.split("\n"))
    return text.strip()


def cleanup_ocr_lines(lines: list[str]) -> str:
    cleaned: list[str] = []
    for line in lines:
        value = normalize_ocr_text(str(line))
        if value:
            cleaned.append(value)
    return normalize_ocr_text("\n".join(cleaned))


def _informative_ratio(text: str) -> float:
    if not text:
        return 0.0
    usable = 0
    for ch in text:
        if ch.isspace():
            continue
        category = unicodedata.category(ch)
        if category.startswith("L") or category.startswith("N") or category.startswith("P"):
            usable += 1
        elif ch in ".,!?;:'\"()[]{}<>-/%+&@#，。！？；：、“”‘’（）【】《》…—·":
            usable += 1
    return usable / max(1, sum(1 for ch in text if not ch.isspace()))


def ocr_candidate_score(text: str, engine: str) -> float:
    clean = normalize_ocr_text(text)
    if not clean:
        return -1.0
    stats = char_stats(clean)
    nospace = sum(1 for ch in clean if not ch.isspace())
    if nospace == 0:
        return -1.0
    cjk = stats["han"] + stats["kana"] + stats["hangul"]
    score = (
        stats["latin"] * 1.0
        + stats["han"] * 1.15
        + stats["kana"] * 1.35
        + stats["hangul"] * 1.3
        + (nospace - cjk) * 0.35
    )
    score *= 0.35 + 0.65 * _informative_ratio(clean)
    score += min(len(clean), 500) * 0.02
    if cjk:
        score += 1.5
    if stats["kana"]:
        score += 2.5
    if engine.lower().startswith("zh") and stats["kana"]:
        score -= 1.0
    if engine.lower().startswith("en") and cjk == 0:
        score += 2.0
    return score


def is_meaningful_text(text: str) -> bool:
    if not text:
        return False
    stats = char_stats(text)
    return bool(
        stats["han"] + stats["kana"] + stats["hangul"] + stats["latin"] + stats["cyrillic"]
        + stats["arabic"] + stats["hebrew"] + stats["greek"] + stats["thai"]
        + stats["devanagari"] + stats["bengali"] + stats["georgian"] + stats["armenian"]
        + stats["khmer"] + stats["lao"] + stats["myanmar"] + stats["tamil"]
        + stats["telugu"] + stats["gujarati"] + stats["gurmukhi"] + stats["sinhala"]
    )


@dataclass(slots=True)
class TextChunk:
    text: str
    joiner: str = ""


def _needs_space_between(left: str, right: str) -> bool:
    if not left or not right:
        return False
    lc, rc = left[-1], right[0]
    if _CJK_RE.match(lc) or _CJK_RE.match(rc):
        return False
    if lc.isspace() or rc.isspace():
        return False
    return True


def _split_long_line(line: str, limit: int) -> list[str]:
    pieces: list[str] = []
    remaining = line
    while len(remaining) > limit:
        head = remaining[:limit]
        cut = -1
        # Prefer sentence punctuation, then comma/space.
        for pattern in ("。！？!?；;", "，,、", " \t"):
            for idx in range(len(head) - 1, max(0, int(limit * 0.35)) - 1, -1):
                if head[idx] in pattern:
                    cut = idx + 1
                    break
            if cut > 0:
                break
        if cut <= 0:
            cut = limit
        piece = remaining[:cut].rstrip()
        if piece:
            pieces.append(piece)
        remaining = remaining[cut:].lstrip()
    if remaining:
        pieces.append(remaining)
    return pieces


def split_text(text: str, limit: int) -> list[TextChunk]:
    """Split text into translation-sized chunks while preserving line breaks."""
    if limit < 50:
        raise ValueError("translation chunk limit is too small")
    clean = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not clean:
        return []
    if len(clean) <= limit:
        return [TextChunk(clean, "")]
    lines = clean.split("\n")
    chunks: list[TextChunk] = []
    buffer: list[str] = []
    buffer_len = 0

    def add_buffer(joiner: str) -> None:
        nonlocal buffer, buffer_len
        if not buffer:
            return
        value = "\n".join(buffer).strip("\n")
        if value:
            chunks.append(TextChunk(value, joiner))
        buffer = []
        buffer_len = 0

    for index, line in enumerate(lines):
        next_exists = index < len(lines) - 1
        if len(line) > limit:
            add_buffer("\n")
            pieces = _split_long_line(line, limit)
            for p_index, piece in enumerate(pieces):
                if p_index < len(pieces) - 1:
                    joiner = " " if _needs_space_between(piece, pieces[p_index + 1]) else ""
                else:
                    joiner = "\n" if next_exists else ""
                chunks.append(TextChunk(piece, joiner))
            continue
        addition = len(line) + (1 if buffer else 0)
        if buffer and buffer_len + addition > limit:
            add_buffer("\n")
        buffer.append(line)
        buffer_len += addition
    add_buffer("")
    merged: list[TextChunk] = []
    for chunk in chunks:
        if not chunk.text:
            continue
        if chunk.text.strip():
            merged.append(TextChunk(chunk.text, chunk.joiner))
    return merged


def join_translated_chunks(translations: list[str], chunks: list[TextChunk]) -> str:
    if len(translations) != len(chunks):
        raise ValueError("translation chunk count mismatch")
    parts: list[str] = []
    for value, chunk in zip(translations, chunks):
        piece = (value or "").strip()
        if not piece:
            continue
        parts.append(piece)
        parts.append(chunk.joiner)
    result = "".join(parts).strip()
    result = re.sub(r"[ \t]+\n", "\n", result)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip()
