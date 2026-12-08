from __future__ import annotations

from dataclasses import dataclass

AUTO = "auto"


@dataclass(frozen=True, slots=True)
class Language:
    code: str
    name: str
    english: str
    bing: str
    mymemory: str


# Order matters: the list opens with the most commonly used languages.
_RAW: list[tuple[str, str, str, str, str]] = [
    ("zh-Hans", "简体中文", "Chinese (Simplified)", "zh-Hans", "zh-CN"),
    ("zh-Hant", "繁體中文", "Chinese (Traditional)", "zh-Hant", "zh-TW"),
    ("en", "英语", "English", "en", "en-GB"),
    ("ja", "日语", "Japanese", "ja", "ja-JP"),
    ("ko", "韩语", "Korean", "ko", "ko-KR"),
    ("fr", "法语", "French", "fr", "fr-FR"),
    ("de", "德语", "German", "de", "de-DE"),
    ("es", "西班牙语", "Spanish", "es", "es-ES"),
    ("pt", "葡萄牙语", "Portuguese", "pt", "pt-PT"),
    ("ru", "俄语", "Russian", "ru", "ru-RU"),
    ("ar", "阿拉伯语", "Arabic", "ar", "ar-SA"),
    ("it", "意大利语", "Italian", "it", "it-IT"),
    ("nl", "荷兰语", "Dutch", "nl", "nl-NL"),
    ("pl", "波兰语", "Polish", "pl", "pl-PL"),
    ("tr", "土耳其语", "Turkish", "tr", "tr-TR"),
    ("th", "泰语", "Thai", "th", "th-TH"),
    ("vi", "越南语", "Vietnamese", "vi", "vi-VN"),
    ("id", "印度尼西亚语", "Indonesian", "id", "id-ID"),
    ("ms", "马来语", "Malay", "ms", "ms-MY"),
    ("hi", "印地语", "Hindi", "hi", "hi-IN"),
    ("bn", "孟加拉语", "Bengali", "bn", "bn-BD"),
    ("ur", "乌尔都语", "Urdu", "ur", "ur-PK"),
    ("fa", "波斯语", "Persian", "fa", "fa-IR"),
    ("he", "希伯来语", "Hebrew", "he", "he-IL"),
    ("el", "希腊语", "Greek", "el", "el-GR"),
    ("cs", "捷克语", "Czech", "cs", "cs-CZ"),
    ("da", "丹麦语", "Danish", "da", "da-DK"),
    ("fi", "芬兰语", "Finnish", "fi", "fi-FI"),
    ("nb", "挪威语", "Norwegian", "nb", "nb-NO"),
    ("sv", "瑞典语", "Swedish", "sv", "sv-SE"),
    ("ro", "罗马尼亚语", "Romanian", "ro", "ro-RO"),
    ("hu", "匈牙利语", "Hungarian", "hu", "hu-HU"),
    ("uk", "乌克兰语", "Ukrainian", "uk", "uk-UA"),
    ("bg", "保加利亚语", "Bulgarian", "bg", "bg-BG"),
    ("sk", "斯洛伐克语", "Slovak", "sk", "sk-SK"),
    ("hr", "克罗地亚语", "Croatian", "hr", "hr-HR"),
    ("sr-Cyrl", "塞尔维亚语", "Serbian", "sr-Cyrl", "sr-RS"),
    ("sl", "斯洛文尼亚语", "Slovenian", "sl", "sl-SI"),
    ("et", "爱沙尼亚语", "Estonian", "et", "et-EE"),
    ("lv", "拉脱维亚语", "Latvian", "lv", "lv-LV"),
    ("lt", "立陶宛语", "Lithuanian", "lt", "lt-LT"),
    ("fil", "菲律宾语", "Filipino", "fil", "fil-PH"),
    ("sw", "斯瓦希里语", "Swahili", "sw", "sw-KE"),
    ("ta", "泰米尔语", "Tamil", "ta", "ta-IN"),
    ("te", "泰卢固语", "Telugu", "te", "te-IN"),
    ("mr", "马拉地语", "Marathi", "mr", "mr-IN"),
    ("gu", "古吉拉特语", "Gujarati", "gu", "gu-IN"),
    ("pa", "旁遮普语", "Punjabi", "pa", "pa-IN"),
    ("ne", "尼泊尔语", "Nepali", "ne", "ne-NP"),
    ("km", "高棉语", "Khmer", "km", "km-KH"),
    ("lo", "老挝语", "Lao", "lo", "lo-LA"),
    ("my", "缅甸语", "Burmese", "my", "my-MM"),
    ("mn-Cyrl", "蒙古语", "Mongolian", "mn-Cyrl", "mn-MN"),
    ("kk", "哈萨克语", "Kazakh", "kk", "kk-KZ"),
    ("uz", "乌兹别克语", "Uzbek", "uz", "uz-UZ"),
    ("az", "阿塞拜疆语", "Azerbaijani", "az", "az-AZ"),
    ("ka", "格鲁吉亚语", "Georgian", "ka", "ka-GE"),
    ("hy", "亚美尼亚语", "Armenian", "hy", "hy-AM"),
    ("is", "冰岛语", "Icelandic", "is", "is-IS"),
    ("ga", "爱尔兰语", "Irish", "ga", "ga-IE"),
    ("cy", "威尔士语", "Welsh", "cy", "cy-GB"),
    ("af", "南非荷兰语", "Afrikaans", "af", "af-ZA"),
    ("sq", "阿尔巴尼亚语", "Albanian", "sq", "sq-AL"),
    ("mk", "马其顿语", "Macedonian", "mk", "mk-MK"),
    ("bs", "波斯尼亚语", "Bosnian", "bs", "bs-BA"),
    ("ca", "加泰罗尼亚语", "Catalan", "ca", "ca-ES"),
    ("eu", "巴斯克语", "Basque", "eu", "eu-ES"),
    ("gl", "加利西亚语", "Galician", "gl", "gl-ES"),
]

LANGUAGES: tuple[Language, ...] = tuple(Language(*row) for row in _RAW)
BY_CODE: dict[str, Language] = {lang.code: lang for lang in LANGUAGES}
BY_BING: dict[str, Language] = {lang.bing: lang for lang in LANGUAGES}
BY_MYMEMORY: dict[str, Language] = {lang.mymemory: lang for lang in LANGUAGES}

# The full table is still needed for auto-detection, OCR tags and provider
# code mappings, but a 68-item dropdown is not friendly.  The picker shows a
# curated mainstream set; older configs outside this list are still preserved
# by the UI fallback logic.
UI_LANGUAGE_CODES: tuple[str, ...] = (
    "zh-Hans",
    "zh-Hant",
    "en",
    "ja",
    "ko",
    "fr",
    "de",
    "es",
    "pt",
    "ru",
    "it",
    "ar",
    "hi",
    "th",
    "vi",
    "id",
)
UI_LANGUAGES: tuple[Language, ...] = tuple(BY_CODE[code] for code in UI_LANGUAGE_CODES)

DEFAULT_TARGET = "zh-Hans"

RTL_LANGUAGES = frozenset({"ar", "fa", "ur", "he"})


def get_language(code: str) -> Language | None:
    return BY_CODE.get(code)


def language_name(code: str) -> str:
    if code == AUTO:
        return "自动检测"
    lang = BY_CODE.get(code)
    return lang.name if lang else code


def language_english_name(code: str) -> str:
    lang = BY_CODE.get(code)
    return lang.english if lang else code


def language_for_ocr_tag(tag: str) -> Language | None:
    if not tag:
        return None
    lower = tag.lower()
    if lower.startswith("zh-hant") or lower in {"zh-tw", "zh-hk", "zh-mo"}:
        return BY_CODE["zh-Hant"]
    if lower.startswith("zh"):
        return BY_CODE["zh-Hans"]
    base = lower.split("-")[0]
    for lang in LANGUAGES:
        if lang.code.lower() == lower or lang.code.lower().split("-")[0] == base:
            return lang
    for lang in LANGUAGES:
        if lang.bing.lower() == lower or lang.mymemory.lower() == lower:
            return lang
    return None


def language_for_bing_code(code: str | None) -> Language | None:
    if not code:
        return None
    return BY_BING.get(code)


def language_for_mymemory_code(code: str | None) -> Language | None:
    if not code:
        return None
    if code in BY_MYMEMORY:
        return BY_MYMEMORY[code]
    base = code.split("-")[0].lower()
    for lang in LANGUAGES:
        if lang.mymemory.split("-")[0].lower() == base:
            return lang
    return None


def is_rtl(code: str) -> bool:
    return code in RTL_LANGUAGES


def normalized_code(code: str) -> str:
    return code.strip()
