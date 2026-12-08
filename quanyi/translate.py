from __future__ import annotations

import html
import http.cookiejar
import json
import logging
import queue
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from .languages import (
    AUTO,
    Language,
    get_language,
    language_english_name,
    language_for_bing_code,
    language_for_mymemory_code,
    language_name,
)
from .textutil import detect_language, join_translated_chunks, split_text

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
BING_LIMIT = 1200
EDGE_LIMIT = 1000
MYMEMORY_LIMIT = 450
LLM_LIMIT = 2600


class TranslationError(RuntimeError):
    def __init__(self, message: str, *, detail: str = "", retryable: bool = True) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.retryable = retryable


@dataclass(slots=True)
class TranslationResult:
    text: str
    provider_label: str
    detected_language: str | None = None
    cached: bool = False
    unchanged: bool = False
    elapsed_ms: int = 0


def _http_error_message(exc: urllib.error.HTTPError) -> str:
    try:
        raw = exc.read().decode("utf-8", "replace")
    except Exception:
        try:
            raw = exc.read().decode("mbcs", "replace")
        except Exception:
            raw = ""
    if raw:
        try:
            payload = json.loads(raw)
            if isinstance(payload, dict):
                error = payload.get("error")
                if isinstance(error, dict) and error.get("message"):
                    return str(error["message"])
                if payload.get("message"):
                    return str(payload["message"])
        except Exception:
            pass
        return raw.strip()[:400]
    return f"HTTP {exc.code}"


class BingProvider:
    label = "Microsoft 翻译"
    PAGE_URL = "https://www.bing.com/translator"

    def __init__(self) -> None:
        self._session_lock = threading.Lock()
        self._cookie_jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cookie_jar)
        )
        self._host = "cn.bing.com"
        self._ig = ""
        self._iid = "translator.5023"
        self._token = ""
        self._key = ""
        self._fetched_at = 0.0
        self._headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        }

    def prewarm(self) -> None:
        try:
            self._ensure_session()
        except Exception:
            log.debug("Bing prewarm failed", exc_info=True)

    def _ensure_session(self, force: bool = False) -> None:
        with self._session_lock:
            if (
                not force
                and self._token
                and time.monotonic() - self._fetched_at < 3000
            ):
                return
            try:
                request = urllib.request.Request(self.PAGE_URL, headers=self._headers)
                with self._opener.open(request, timeout=20) as response:
                    final_url = response.geturl()
                    html = response.read().decode("utf-8", "replace")
                    status = response.status
            except urllib.error.HTTPError as exc:
                raise TranslationError(
                    "Microsoft 翻译初始化失败，请检查网络后重试",
                    detail=_http_error_message(exc),
                ) from exc
            except Exception as exc:
                raise TranslationError(
                    "无法连接 Microsoft 翻译，请检查网络后重试",
                    detail=str(exc),
                ) from exc
            if status >= 400 or not html:
                raise TranslationError("Microsoft 翻译初始化失败，请检查网络后重试")
            ig_match = re.search(r'IG:"([0-9A-Fa-f]+)"', html)
            abuse_match = re.search(
                r'params_AbusePreventionHelper\s*=\s*\[(\d+),"([^"]+)",', html
            )
            iid_match = re.search(r'data-iid="(translator\.\d+)"', html)
            if not ig_match or not abuse_match:
                raise TranslationError("Microsoft 翻译接口临时不可用，请稍后重试")
            self._host = urllib.parse.urlsplit(final_url).netloc or "cn.bing.com"
            self._ig = ig_match.group(1)
            self._key = abuse_match.group(1)
            self._token = abuse_match.group(2)
            self._iid = iid_match.group(1) if iid_match else "translator.5023"
            self._fetched_at = time.monotonic()
            log.info("Bing translation session initialized on %s", self._host)

    def _request_chunk(
        self, text: str, source_bing: str, target_bing: str
    ) -> tuple[str, str | None]:
        self._ensure_session()
        for attempt in range(2):
            url = (
                f"https://{self._host}/ttranslatev3?isVertical=1&&IG={self._ig}"
                f"&IID={self._iid}"
            )
            form = urllib.parse.urlencode(
                {
                    "fromLang": source_bing,
                    "to": target_bing,
                    "text": text,
                    "token": self._token,
                    "key": self._key,
                    "tryFetchingGenderDebiasedTranslations": "true",
                }
            ).encode("utf-8")
            headers = {
                **self._headers,
                "Accept": "application/json, text/plain, */*",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "Referer": f"https://{self._host}/translator",
                "Origin": f"https://{self._host}",
            }
            request = urllib.request.Request(url, data=form, headers=headers, method="POST")
            try:
                with self._opener.open(request, timeout=20) as response:
                    body = response.read().decode("utf-8", "replace")
                    status = response.status
            except urllib.error.HTTPError as exc:
                detail = _http_error_message(exc)
                if exc.code in {401, 403} and attempt == 0:
                    self._ensure_session(force=True)
                    continue
                if exc.code == 429:
                    raise TranslationError(
                        "Microsoft 翻译请求过于频繁，请稍后再试", detail=detail
                    ) from exc
                raise TranslationError("Microsoft 翻译请求失败", detail=detail) from exc
            except Exception as exc:
                raise TranslationError(
                    "Microsoft 翻译连接失败，请检查网络后重试", detail=str(exc)
                ) from exc
            if status >= 400 or not body.strip():
                if attempt == 0:
                    self._ensure_session(force=True)
                    continue
                raise TranslationError("Microsoft 翻译没有返回结果，请稍后重试")
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                if attempt == 0:
                    self._ensure_session(force=True)
                    continue
                raise TranslationError("Microsoft 翻译返回了无法解析的数据")
            if not isinstance(payload, list) or not payload:
                if isinstance(payload, dict) and (
                    payload.get("statusCode") or payload.get("error")
                ):
                    raise TranslationError(
                        "Microsoft 翻译拒绝了这次请求",
                        detail=str(payload.get("statusCode") or payload.get("error"))[:300],
                    )
                if attempt == 0:
                    self._ensure_session(force=True)
                    continue
                raise TranslationError("Microsoft 翻译没有返回译文")
            first = payload[0]
            if not isinstance(first, dict):
                raise TranslationError("Microsoft 翻译返回格式无效")
            translations = first.get("translations") or []
            if not translations:
                raise TranslationError("Microsoft 翻译没有返回译文")
            translated = translations[0].get("text") if isinstance(translations[0], dict) else None
            if not isinstance(translated, str) or not translated.strip():
                raise TranslationError("Microsoft 翻译返回了空译文")
            detected = first.get("detectedLanguage")
            detected_code = None
            if isinstance(detected, dict):
                detected_code = detected.get("language")
            return translated.strip(), detected_code
        raise TranslationError("Microsoft 翻译请求失败")

    def translate(self, text: str, source: str, target: str) -> tuple[str, str | None, str]:
        source_lang: Language | None = get_language(source) if source != AUTO else None
        target_lang = get_language(target)
        if target_lang is None:
            raise TranslationError("目标语言无效", retryable=False)
        source_bing = source_lang.bing if source_lang else "auto-detect"
        chunks = split_text(text, BING_LIMIT)
        if not chunks:
            raise TranslationError("没有可翻译的文字", retryable=False)
        translated_chunks: list[str] = []
        detected: str | None = None
        for index, chunk in enumerate(chunks):
            if index:
                time.sleep(0.12)
            value, lang_code = self._request_chunk(chunk.text, source_bing, target_lang.bing)
            translated_chunks.append(value)
            if detected is None and lang_code:
                detected = lang_code
        return (
            join_translated_chunks(translated_chunks, chunks),
            detected,
            self.label,
        )


class MicrosoftEdgeProvider:
    """Fast unauthenticated Microsoft translation endpoint (2026).

    It is the successor to the retired Edge token flow and is raced against
    the Bing translator page endpoint: whichever answers first with a usable
    result is shown, so translation latency is close to the faster of the two.
    """

    label = "Microsoft 翻译"
    ENDPOINT = "https://edge.microsoft.com/translate/translatetext"

    def __init__(self) -> None:
        self._headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": "https://www.microsoft.com",
            "Referer": "https://www.microsoft.com/",
        }

    def translate(self, text: str, source: str, target: str) -> tuple[str, str | None, str]:
        source_lang = get_language(source) if source != AUTO else None
        target_lang = get_language(target)
        if target_lang is None:
            raise TranslationError("目标语言无效", retryable=False)
        from_code = source_lang.bing if source_lang else ""
        chunks = split_text(text, EDGE_LIMIT)
        if not chunks:
            raise TranslationError("没有可翻译的文字", retryable=False)
        # The endpoint runs an HTML aligner over every request.  Escaping
        # angle brackets keeps ordinary code/text intact; entities are
        # unescaped after the response.
        payload = json.dumps(
            [html.escape(chunk.text, quote=False) for chunk in chunks],
            ensure_ascii=False,
        ).encode("utf-8")
        query = urllib.parse.urlencode(
            {
                "from": from_code,
                "to": target_lang.bing,
                "isEnterpriseClient": "false",
            }
        )
        request = urllib.request.Request(
            f"{self.ENDPOINT}?{query}",
            data=payload,
            headers=self._headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                body = response.read().decode("utf-8", "replace")
                status = response.status
        except urllib.error.HTTPError as exc:
            raise TranslationError(
                "Microsoft 翻译快捷通道请求失败",
                detail=f"HTTP {exc.code}",
            ) from exc
        except Exception as exc:
            raise TranslationError("Microsoft 翻译快捷通道连接失败", detail=str(exc)) from exc
        if status >= 400:
            raise TranslationError("Microsoft 翻译快捷通道请求失败", detail=f"HTTP {status}")
        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            raise TranslationError("Microsoft 翻译快捷通道返回格式无效") from exc
        if not isinstance(data, list) or len(data) != len(chunks):
            raise TranslationError("Microsoft 翻译快捷通道返回数量不匹配")
        translated_chunks: list[str] = []
        detected: str | None = None
        for item in data:
            if not isinstance(item, dict):
                raise TranslationError("Microsoft 翻译快捷通道返回格式无效")
            if detected is None:
                detected_data = item.get("detectedLanguage")
                if isinstance(detected_data, dict) and detected_data.get("language"):
                    detected = str(detected_data["language"])
            translations = item.get("translations") or []
            if not translations or not isinstance(translations[0], dict):
                raise TranslationError("Microsoft 翻译快捷通道没有返回译文")
            value = translations[0].get("text")
            if not isinstance(value, str) or not value.strip():
                raise TranslationError("Microsoft 翻译快捷通道返回了空译文")
            translated_chunks.append(html.unescape(value.strip()))
        return (
            join_translated_chunks(translated_chunks, chunks),
            detected,
            self.label,
        )


class MyMemoryProvider:
    label = "MyMemory"
    ENDPOINT = "https://api.mymemory.translated.net/get"

    def __init__(self, email: str = "") -> None:
        self._email = email.strip()

    @staticmethod
    def _detect_language(raw: Any) -> str | None:
        if not isinstance(raw, dict):
            return None
        direct = raw.get("detectedLanguage")
        if isinstance(direct, str) and direct:
            lang = language_for_mymemory_code(direct)
            return lang.code if lang else direct
        return None

    def _request_chunk(
        self, text: str, source_code: str, target_code: str
    ) -> tuple[str, str | None]:
        params = {
            "q": text,
            "langpair": f"{source_code}|{target_code}",
        }
        if self._email:
            params["de"] = self._email
        url = self.ENDPOINT + "?" + urllib.parse.urlencode(params)
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                request = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(request, timeout=20) as response:
                    body = response.read().decode("utf-8", "replace")
                    status = response.status
                if status >= 400:
                    raise TranslationError("MyMemory 翻译请求失败", detail=f"HTTP {status}")
                payload = json.loads(body)
                if not isinstance(payload, dict):
                    raise TranslationError("MyMemory 返回格式无效")
                data = payload.get("responseData")
                details = str(payload.get("responseDetails") or "").strip()
                response_status = payload.get("responseStatus")
                if not isinstance(data, dict):
                    raise TranslationError(
                        "MyMemory 没有返回译文",
                        detail=details[:300],
                    )
                translated = data.get("translatedText")
                if not isinstance(translated, str):
                    raise TranslationError("MyMemory 没有返回译文")
                if "PLEASE SELECT TWO DISTINCT LANGUAGES" in translated.upper():
                    return text, language_for_mymemory_code(source_code) and language_for_mymemory_code(source_code).code  # type: ignore[union-attr]
                try:
                    numeric_status = int(response_status)
                except (TypeError, ValueError):
                    numeric_status = 200
                if numeric_status != 200:
                    upper = (details + " " + translated).upper()
                    if "QUOTA" in upper or "ALL AVAILABLE FREE TRANSLATIONS" in upper:
                        raise TranslationError(
                            "MyMemory 今日免费翻译额度已用完，请明天再试或切换翻译服务",
                            retryable=False,
                        )
                    if "QUERY LENGTH" in upper:
                        raise TranslationError("译文过长，请缩小截图范围")
                    raise TranslationError(
                        "MyMemory 翻译失败",
                        detail=(details or translated)[:300],
                    )
                detected = self._detect_language(data)
                return translated.strip(), detected
            except TranslationError:
                raise
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code == 429:
                    raise TranslationError(
                        "MyMemory 请求过于频繁，请稍后再试",
                        detail=_http_error_message(exc),
                    ) from exc
                if attempt == 0:
                    time.sleep(0.6)
                    continue
                raise TranslationError(
                    "MyMemory 请求失败", detail=_http_error_message(exc)
                ) from exc
            except Exception as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(0.6)
                    continue
                raise TranslationError(
                    "无法连接 MyMemory，请检查网络后重试", detail=str(exc)
                ) from exc
        raise TranslationError("MyMemory 请求失败", detail=str(last_error or ""))

    def translate(self, text: str, source: str, target: str) -> tuple[str, str | None, str]:
        source_lang = get_language(source) if source != AUTO else None
        target_lang = get_language(target)
        if target_lang is None:
            raise TranslationError("目标语言无效", retryable=False)
        source_code = source_lang.mymemory if source_lang else "Autodetect"
        chunks = split_text(text, MYMEMORY_LIMIT)
        if not chunks:
            raise TranslationError("没有可翻译的文字", retryable=False)
        translated_chunks: list[str] = []
        detected: str | None = None
        for index, chunk in enumerate(chunks):
            if index:
                time.sleep(0.2)
            value, lang_code = self._request_chunk(
                chunk.text, source_code, target_lang.mymemory
            )
            translated_chunks.append(value)
            if detected is None and lang_code:
                detected = lang_code
        return (
            join_translated_chunks(translated_chunks, chunks),
            detected,
            self.label,
        )


class LlmProvider:
    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self._base_url = base_url.strip().rstrip("/")
        self._api_key = api_key.strip()
        self._model = model.strip() or "deepseek-chat"
        self.label = "大模型翻译"

    def _endpoint(self) -> str:
        if self._base_url.endswith("/chat/completions"):
            return self._base_url
        return self._base_url + "/chat/completions"

    def translate(self, text: str, source: str, target: str) -> tuple[str, str | None, str]:
        if not self._base_url:
            raise TranslationError("请先在设置中填写 API 地址", retryable=False)
        if not self._api_key:
            raise TranslationError("请先在设置中填写 API Key", retryable=False)
        target_name = language_name(target)
        source_name = (
            "自动检测"
            if source == AUTO
            else f"{language_name(source)}（{language_english_name(source)}）"
        )
        chunks = split_text(text, LLM_LIMIT)
        if not chunks:
            raise TranslationError("没有可翻译的文字", retryable=False)
        translated_chunks: list[str] = []
        for chunk in chunks:
            system_prompt = (
                "You are a professional translator. Translate the user text into "
                f"{target_name} ({language_english_name(target)}). The source language is "
                f"{source_name}. Preserve line breaks, paragraphs, names, numbers and "
                "formatting as much as possible. Output only the translation, with no "
                "explanations, quotes or extra labels."
            )
            payload = {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": chunk.text},
                ],
                "temperature": 0.2,
                "stream": False,
            }
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            request = urllib.request.Request(
                self._endpoint(),
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self._api_key}",
                    "User-Agent": USER_AGENT,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    body = response.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as exc:
                message = _http_error_message(exc)
                if exc.code == 401:
                    raise TranslationError(
                        "API Key 无效，请在设置中检查", detail=message, retryable=False
                    ) from exc
                if exc.code == 404:
                    raise TranslationError(
                        "API 地址或模型不存在，请在设置中检查", detail=message
                    ) from exc
                if exc.code == 429:
                    raise TranslationError("大模型接口请求过于频繁，请稍后重试", detail=message) from exc
                raise TranslationError("大模型翻译请求失败", detail=message) from exc
            except Exception as exc:
                raise TranslationError(
                    "无法连接大模型接口，请检查网络和 API 地址", detail=str(exc)
                ) from exc
            try:
                result = json.loads(body)
                content = result["choices"][0]["message"]["content"]
            except Exception as exc:
                raise TranslationError("大模型返回格式无效", detail=body[:300]) from exc
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            if not isinstance(content, str) or not content.strip():
                raise TranslationError("大模型返回了空译文")
            translated_chunks.append(content.strip())
        return (
            join_translated_chunks(translated_chunks, chunks),
            detect_language(text) if source == AUTO else source,
            self.label,
        )


class TranslationService:
    def __init__(self) -> None:
        self._cache: OrderedDict[tuple, TranslationResult] = OrderedDict()
        self._cache_lock = threading.Lock()
        self._bing = BingProvider()
        self._provider_lock = threading.Lock()

    def prewarm_async(self) -> None:
        thread = threading.Thread(target=self._bing.prewarm, name="bing-prewarm", daemon=True)
        thread.start()

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()

    def _cache_key(
        self, text: str, source: str, target: str, provider: str, settings
    ) -> tuple:
        extra = ""
        if provider == "mymemory":
            extra = settings.mymemory_email.strip().lower()
        elif provider == "llm":
            extra = "|".join(
                [
                    settings.llm_base_url.strip(),
                    settings.llm_model.strip(),
                    settings.llm_api_key.strip(),
                ]
            )
        return (provider, source, target, extra, text)

    def _cache_get(self, key: tuple) -> TranslationResult | None:
        with self._cache_lock:
            value = self._cache.get(key)
            if value is None:
                return None
            self._cache.move_to_end(key)
            return TranslationResult(
                text=value.text,
                provider_label=value.provider_label,
                detected_language=value.detected_language,
                cached=True,
                unchanged=value.unchanged,
                elapsed_ms=0,
            )

    def _cache_put(self, key: tuple, result: TranslationResult) -> None:
        with self._cache_lock:
            self._cache[key] = result
            self._cache.move_to_end(key)
            while len(self._cache) > 80:
                self._cache.popitem(last=False)

    def translate(self, text: str, source: str, target: str, settings) -> TranslationResult:
        text = (text or "").strip()
        if not text:
            raise TranslationError("没有可翻译的文字", retryable=False)
        if not get_language(target):
            raise TranslationError("目标语言无效", retryable=False)
        if source != AUTO and get_language(source) is None:
            source = AUTO
        if source != AUTO and source == target:
            return TranslationResult(
                text=text,
                provider_label="无需翻译",
                detected_language=source,
                unchanged=True,
            )
        provider_choice = settings.provider
        cache_key = self._cache_key(text, source, target, provider_choice, settings)
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        started = time.perf_counter()
        with self._provider_lock:
            result = self._translate_uncached(text, source, target, settings)
        result.elapsed_ms = int((time.perf_counter() - started) * 1000)
        result.cached = False
        self._cache_put(cache_key, result)
        log.info(
            "translation done provider=%s chars=%d source=%s target=%s elapsed=%dms",
            result.provider_label,
            len(text),
            source,
            target,
            result.elapsed_ms,
        )
        if result.detected_language:
            log.info("detected language: %s", result.detected_language)
        return result

    def _translate_uncached(
        self, text: str, source: str, target: str, settings
    ) -> TranslationResult:
        choice = settings.provider
        if choice == "auto":
            return self._translate_auto_race(text, source, target, settings)
        if choice == "mymemory":
            return self._translate_with_mymemory(text, source, target, settings)
        if choice == "llm":
            provider = LlmProvider(
                settings.llm_base_url, settings.llm_api_key, settings.llm_model
            )
            translated, detected_raw, label = provider.translate(text, source, target)
            return self._make_result(text, translated, label, detected_raw, source)
        raise TranslationError("翻译服务设置无效", retryable=False)

    def _translate_with_mymemory(
        self, text: str, source: str, target: str, settings
    ) -> TranslationResult:
        try:
            provider = MyMemoryProvider(settings.mymemory_email)
            translated, detected_raw, label = provider.translate(text, source, target)
        except Exception as exc:
            log.warning("MyMemory translation failed: %s", exc)
            raise TranslationError(
                "在线翻译暂时不可用，请检查网络后重试。",
                detail=f"MyMemory：{self._display_error(exc)}",
            ) from exc
        detected = self._map_mymemory_language(detected_raw)
        return self._make_result(text, translated, label, detected, source)

    def _translate_auto_race(
        self, text: str, source: str, target: str, settings
    ) -> TranslationResult:
        """Race the fast Edge endpoint against the richer Bing endpoint.

        Both are Microsoft translation services.  Whichever returns a usable
        result first is displayed; the other request is simply ignored.  That
        cuts the common translation wait roughly in half when the quick
        endpoint is warm, while Bing still covers slower/throttled moments.
        """
        results: queue.Queue = queue.Queue()
        edge = MicrosoftEdgeProvider()

        def worker(name: str, fn) -> None:
            try:
                payload = fn(text, source, target)
            except Exception as exc:  # noqa: BLE001
                results.put((name, None, exc))
            else:
                results.put((name, payload, None))

        jobs = [
            ("edge", edge.translate),
            ("bing", self._bing.translate),
        ]
        threads = [
            threading.Thread(
                target=worker,
                args=(name, fn),
                name=f"translate-{name}",
                daemon=True,
            )
            for name, fn in jobs
        ]
        for thread in threads:
            thread.start()
        errors: list[str] = []
        deadline = time.monotonic() + 18.0
        pending = len(threads)
        while pending > 0:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                errors.append("Microsoft 翻译双通道超时")
                break
            try:
                name, payload, error = results.get(timeout=remaining)
            except queue.Empty:
                errors.append("Microsoft 翻译双通道超时")
                break
            pending -= 1
            if payload is None:
                log.warning("%s translation failed: %s", name, error)
                errors.append(f"Microsoft/{name}：{self._display_error(error)}")
                continue
            translated, detected_raw, label = payload
            detected = self._map_bing_language(detected_raw)
            log.info("fast translation won by %s", name)
            return self._make_result(text, translated, label, detected, source)
        try:
            result = self._translate_with_mymemory(text, source, target, settings)
            return result
        except Exception as exc:
            errors.append(self._display_error(exc))
        raise TranslationError(
            "在线翻译暂时不可用，请检查网络后重试。",
            detail="；".join(errors),
        )

    @staticmethod
    def _display_error(exc: Exception) -> str:
        if isinstance(exc, TranslationError):
            return exc.message + (f"（{exc.detail[:160]}）" if exc.detail else "")
        return str(exc)[:200]

    @staticmethod
    def _map_bing_language(raw: str | None) -> str | None:
        if not raw:
            return None
        language = language_for_bing_code(raw)
        if language:
            return language.code
        lower = raw.lower()
        if lower.startswith("zh"):
            return "zh-Hant" if "hant" in lower or lower.endswith(("tw", "hk")) else "zh-Hans"
        if lower.startswith("no"):
            return "nb"
        if lower.startswith("tl"):
            return "fil"
        if lower.startswith("sr"):
            return "sr-Cyrl"
        return raw

    @staticmethod
    def _map_mymemory_language(raw: str | None) -> str | None:
        if not raw:
            return None
        language = language_for_mymemory_code(raw)
        return language.code if language else raw

    @staticmethod
    def _make_result(
        source_text: str,
        translated: str,
        label: str,
        detected_raw: str | None,
        requested_source: str,
    ) -> TranslationResult:
        translated = (translated or "").strip()
        detected = detected_raw if detected_raw else (
            None if requested_source == AUTO else requested_source
        )
        if not detected and requested_source == AUTO:
            detected = detect_language(source_text)
        unchanged = translated.strip() == source_text.strip()
        return TranslationResult(
            text=translated,
            provider_label=label,
            detected_language=detected,
            unchanged=unchanged,
        )
