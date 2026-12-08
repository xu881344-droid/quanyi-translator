from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QPoint,
    QRect,
    QRectF,
    QRunnable,
    QSize,
    Qt,
    QThreadPool,
    QTimer,
    Signal,
    QLocale,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPixmap,
    QShortcut,
    QTextOption,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .config import HOTKEY_DEFAULT, Settings
from .languages import (
    AUTO,
    LANGUAGES,
    Language,
    get_language,
    language_for_ocr_tag,
    language_name,
    is_rtl,
)
from .ocr import OcrError, OcrNoText, OcrOutput, OcrService
from .overlay import CaptureSelection
from .textutil import detect_language
from .translate import TranslationError, TranslationResult, TranslationService
from .widgets import CardWindow, DragBar, SmoothButton, Spinner, hline, make_label

log = logging.getLogger(__name__)

WINDOW_WIDTH = 736
try:
    from PySide6.QtTextToSpeech import QTextToSpeech
except Exception:  # pragma: no cover - optional Qt module
    QTextToSpeech = None  # type: ignore[assignment]


class _TaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str, str)


class _OcrTask(QRunnable):
    def __init__(
        self,
        engine: OcrService,
        image,
        polygon,
        preferred_language: str,
    ) -> None:
        super().__init__()
        self.signals = _TaskSignals()
        self._engine = engine
        self._image = image
        self._polygon = polygon
        self._preferred = preferred_language

    def run(self) -> None:
        try:
            result = self._engine.recognize(
                self._image, polygon=self._polygon, preferred_language=self._preferred
            )
        except Exception as exc:  # noqa: BLE001
            message = str(exc) if isinstance(exc, OcrError) else "文字识别失败，请重试"
            detail = "" if isinstance(exc, OcrError) else repr(exc)
            log.exception("OCR task failed")
            self.signals.failed.emit(message, detail)
            return
        self.signals.succeeded.emit(result)


class _TranslateTask(QRunnable):
    def __init__(
        self,
        service: TranslationService,
        text: str,
        source: str,
        target: str,
        settings: Settings,
    ) -> None:
        super().__init__()
        self.signals = _TaskSignals()
        self._service = service
        self._text = text
        self._source = source
        self._target = target
        self._settings = settings

    def run(self) -> None:
        try:
            result = self._service.translate(
                self._text, self._source, self._target, self._settings
            )
        except Exception as exc:  # noqa: BLE001
            message = (
                exc.message
                if isinstance(exc, TranslationError)
                else "翻译失败，请稍后重试"
            )
            detail = exc.detail if isinstance(exc, TranslationError) else repr(exc)
            log.exception("translation task failed")
            self.signals.failed.emit(message, detail)
            return
        self.signals.succeeded.emit(result)


class ResultWindow(CardWindow):
    settings_requested = Signal()
    capture_requested = Signal()

    def __init__(
        self, translation_service: TranslationService, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent, always_on_top=True, tool_window=True)
        self.setWindowTitle("泉译 · 翻译结果")
        self.setFixedWidth(WINDOW_WIDTH)
        self._service = translation_service
        self._ocr = OcrService()
        self._thread_pool = QThreadPool.globalInstance()
        self._request_id = 0
        self._translate_id = 0
        self._tasks: set[QRunnable] = set()
        self._capture: CaptureSelection | None = None
        self._settings = Settings()
        self._anchor: QRectF | None = None
        self._user_moved = False
        self._current_text = ""
        self._error_kind: str | None = None
        self._loading = False
        self._tts = None
        self._speaking = False
        self._build_ui()
        self._connect_shortcuts()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(12)

        self.header = DragBar(self.card)
        self.header.dragged.connect(self._on_drag)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(10)
        logo = QLabel(self.header)
        logo.setPixmap(icons.app_logo_pixmap(34))
        logo.setFixedSize(34, 34)
        logo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        header_layout.addWidget(logo)
        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(1)
        title = make_label("泉译", color=theme.SEA_DEEP, size=16, weight=700)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        subtitle = make_label(
            "截图 · 识别 · 翻译", object_name="metaLabel", size=10
        )
        subtitle.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch(1)
        self.status_chip = QFrame(self.header)
        self.status_chip.setObjectName("statusChip")
        chip_layout = QHBoxLayout(self.status_chip)
        chip_layout.setContentsMargins(9, 4, 10, 4)
        chip_layout.setSpacing(5)
        self.spinner = Spinner(self.status_chip, 14)
        chip_layout.addWidget(self.spinner)
        self.status_label = make_label("准备就绪", size=10, color=theme.SEA)
        self.status_label.setMaximumWidth(255)
        chip_layout.addWidget(self.status_label)
        header_layout.addWidget(self.status_chip)
        self.settings_button = self._icon_button("settings", "设置")
        self.settings_button.clicked.connect(self.settings_requested.emit)
        header_layout.addWidget(self.settings_button)
        self.close_button = self._icon_button("close", "关闭 (Esc)")
        self.close_button.clicked.connect(self.close)
        header_layout.addWidget(self.close_button)
        layout.addWidget(self.header)

        language_bar = QFrame()
        language_bar.setObjectName("languageBar")
        language_row = QHBoxLayout(language_bar)
        language_row.setContentsMargins(7, 6, 7, 6)
        language_row.setSpacing(7)
        self.source_combo = QComboBox()
        self.source_combo.setMinimumWidth(170)
        self.source_combo.setMaximumWidth(220)
        self.source_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.source_combo.setMinimumContentsLength(10)
        self.source_combo.setMaxVisibleItems(18)
        self._fill_source_combo()
        language_row.addWidget(self.source_combo)
        arrow = QLabel()
        arrow.setPixmap(icons.make_icon("arrow-right", theme.SKY).pixmap(17, 17))
        arrow.setFixedSize(22, 22)
        arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        language_row.addWidget(arrow)
        self.target_combo = QComboBox()
        self.target_combo.setMinimumWidth(170)
        self.target_combo.setMaximumWidth(220)
        self.target_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.target_combo.setMinimumContentsLength(10)
        self.target_combo.setMaxVisibleItems(18)
        self._fill_target_combo()
        language_row.addWidget(self.target_combo)
        language_row.addStretch(1)
        self.recapture_button = SmoothButton("重新截图", hover_alpha=28)
        self.recapture_button.setObjectName("ghostButton")
        self.recapture_button.setIcon(icons.make_icon("camera", theme.SEA))
        self.recapture_button.setIconSize(QSize(15, 15))
        self.recapture_button.setToolTip(f"重新框选截图 ({HOTKEY_DEFAULT})")
        self.recapture_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.recapture_button.clicked.connect(self._on_recapture)
        language_row.addWidget(self.recapture_button)
        layout.addWidget(language_bar)

        # Source block
        source_card = QFrame()
        source_card.setObjectName("sourceCard")
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(14, 11, 14, 11)
        source_layout.setSpacing(4)
        source_header = QHBoxLayout()
        source_header.setSpacing(6)
        self.source_title = make_label("原文", object_name="sectionLabel")
        source_header.addWidget(self.source_title)
        self.source_meta = make_label("", object_name="metaLabel", size=10)
        source_header.addWidget(self.source_meta)
        source_header.addStretch(1)
        self.copy_source_button = self._icon_button("copy", "复制原文")
        self.copy_source_button.clicked.connect(self._copy_source)
        source_header.addWidget(self.copy_source_button)
        source_layout.addLayout(source_header)
        self.source_browser = self._make_browser(
            font_size=12, color=theme.TEXT_SOFT, min_height=30, max_height=100
        )
        source_layout.addWidget(self.source_browser)
        layout.addWidget(source_card)

        # Translation block
        translation_card = QFrame()
        translation_card.setObjectName("translationCard")
        translation_layout = QVBoxLayout(translation_card)
        translation_layout.setContentsMargins(15, 12, 15, 13)
        translation_layout.setSpacing(5)
        translation_header = QHBoxLayout()
        translation_header.setSpacing(6)
        self.translation_title = make_label("译文", object_name="sectionLabel")
        translation_header.addWidget(self.translation_title)
        translation_header.addStretch(1)
        self.copy_button = SmoothButton(
            "复制译文", hover_alpha=26, hover_tint="#FFFFFF"
        )
        self.copy_button.setObjectName("primaryButton")
        self.copy_button.setIcon(icons.make_icon("copy", "#FFFFFF"))
        self.copy_button.setIconSize(QSize(15, 15))
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(self._copy_translation)
        translation_header.addWidget(self.copy_button)
        self.speak_button = SmoothButton("朗读", hover_alpha=26)
        self.speak_button.setObjectName("ghostButton")
        self.speak_button.setIcon(icons.make_icon("speaker", theme.SEA))
        self.speak_button.setIconSize(QSize(15, 15))
        self.speak_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.speak_button.clicked.connect(self._toggle_speech)
        if QTextToSpeech is None:
            self.speak_button.hide()
        translation_header.addWidget(self.speak_button)
        translation_layout.addLayout(translation_header)
        self.translation_browser = self._make_browser(
            font_size=16, color=theme.TEXT, min_height=62, max_height=300
        )
        translation_layout.addWidget(self.translation_browser)
        layout.addWidget(translation_card)

        self.error_frame = QFrame()
        self.error_frame.setObjectName("errorFrame")
        error_layout = QHBoxLayout(self.error_frame)
        error_layout.setContentsMargins(12, 8, 8, 8)
        error_layout.setSpacing(8)
        self.error_label = make_label("", wrap=True, color=theme.DANGER, size=11)
        self.error_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        error_layout.addWidget(self.error_label, 1)
        self.retry_button = SmoothButton("重试", hover_alpha=24)
        self.retry_button.setObjectName("ghostButton")
        self.retry_button.setIcon(icons.make_icon("refresh", theme.SEA))
        self.retry_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retry_button.clicked.connect(self._retry)
        error_layout.addWidget(self.retry_button)
        self.error_frame.hide()
        layout.addWidget(self.error_frame)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.ocr_meta = make_label("高精度 OCR", object_name="metaLabel", size=10)
        footer.addWidget(self.ocr_meta)
        footer.addStretch(1)
        self.footer_hint = make_label(
            "拖动标题栏移动 · Esc 关闭", object_name="metaLabel", size=10
        )
        footer.addWidget(self.footer_hint)
        layout.addLayout(footer)

        self.source_browser.setHtml("")
        self.translation_browser.setHtml(
            f"<span style='color:{theme.MUTED}'>截图后会自动识别文字并翻译。</span>"
        )
        self.copy_button.setEnabled(False)
        self.speak_button.setEnabled(False)
        self.copy_source_button.setEnabled(False)
        self._set_status("准备就绪")
        self._fit_browsers()
        self.adjustSize()
        self.source_combo.currentIndexChanged.connect(self._on_language_changed)
        self.target_combo.currentIndexChanged.connect(self._on_language_changed)
        self._update_target_title()

    def _connect_shortcuts(self) -> None:
        shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.close)

    def _fill_source_combo(self) -> None:
        self.source_combo.clear()
        self.source_combo.addItem("自动检测", AUTO)
        for language in LANGUAGES:
            self.source_combo.addItem(language.name, language.code)

    def _fill_target_combo(self) -> None:
        self.target_combo.clear()
        for language in LANGUAGES:
            self.target_combo.addItem(language.name, language.code)

    @staticmethod
    def _make_browser(
        *, font_size: int, color: str, min_height: int, max_height: int
    ) -> QTextBrowser:
        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setFrameShape(QFrame.Shape.NoFrame)
        browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        browser.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        browser.setMinimumHeight(min_height)
        browser.setMaximumHeight(max_height)
        browser.setProperty("minHeight", min_height)
        browser.setProperty("maxHeight", max_height)
        font = QFont(browser.font())
        font.setPixelSize(font_size)
        browser.setFont(font)
        browser.document().setDefaultFont(font)
        browser.document().setDocumentMargin(0)
        browser.setContentsMargins(0, 0, 0, 0)
        browser.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {color}; }}"
            "QScrollBar:vertical { width: 7px; }"
        )
        browser.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        browser.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        browser.viewport().setAutoFillBackground(False)
        return browser

    def _icon_button(self, kind: str, tooltip: str) -> QPushButton:
        button = SmoothButton(hover_alpha=30, hover_radius=7.0)
        button.setObjectName("iconButton")
        button.setIcon(icons.make_icon(kind, theme.SEA))
        button.setIconSize(QSize(16, 16))
        button.setFixedSize(30, 30)
        button.setToolTip(tooltip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    # ------------------------------------------------------------ lifecycle
    def _next_request(self) -> int:
        self._request_id += 1
        self._translate_id += 1
        self._stop_speech()
        return self._request_id

    def prewarm_ocr(self) -> None:
        self._ocr.prewarm_async()

    def show_capture(
        self, capture: CaptureSelection, settings: Settings, anchor: QRectF
    ) -> None:
        request_id = self._next_request()
        self._capture = capture
        self._settings = settings.copy()
        self._anchor = QRectF(anchor)
        self._user_moved = False
        self._current_text = ""
        self._error_kind = None
        self.error_frame.hide()
        self._hide_error()
        self._set_combos(settings.source_language, settings.target_language)
        self.status_label.setText("正在识别文字…")
        self.spinner.start()
        self._show_placeholder("正在识别截图中的文字…")
        self.source_meta.setText("Windows OCR")
        self.ocr_meta.setText("Windows OCR")
        self._set_translation_placeholder("正在识别并翻译，请稍候…")
        self._set_loading_controls(True)
        self._show_and_focus()
        self._start_ocr(request_id)

    def show_text(self, text: str, settings: Settings, anchor: QRectF | None = None) -> None:
        request_id = self._next_request()
        self._capture = None
        self._settings = settings.copy()
        if anchor is None:
            cursor = QCursor.pos()
            anchor = QRectF(cursor.x(), cursor.y(), 1, 1)
        self._anchor = QRectF(anchor)
        self._user_moved = False
        self._current_text = (text or "").strip()
        self._error_kind = None
        self._hide_error()
        self._set_combos(settings.source_language, settings.target_language)
        if not self._current_text:
            self._set_status("剪贴板为空")
            self._show_placeholder("剪贴板里没有可翻译的文字。")
            self._set_loading_controls(False)
            self._set_translation_placeholder("请先复制一段文字。")
            self._show_and_focus()
            return
        self.spinner.stop()
        self._set_status("准备翻译…")
        self.source_meta.setText("来自剪贴板")
        self.ocr_meta.setText("剪贴板文本")
        self._set_source_text(self._current_text)
        self._show_and_focus()
        self._start_translation(request_id)

    def _show_and_focus(self) -> None:
        was_visible = self.isVisible()
        self._refresh_layout()
        if not was_visible:
            self.show_fade()
        else:
            self.show()
            self.raise_()
            self.activateWindow()
        self._refresh_layout()
        QTimer.singleShot(0, self._focus_window)
        log.info("result window shown")

    def _focus_window(self) -> None:
        try:
            self.raise_()
            self.activateWindow()
        except Exception:
            log.debug("focus result window failed", exc_info=True)

    def _set_combos(self, source: str, target: str) -> None:
        self.source_combo.blockSignals(True)
        self.target_combo.blockSignals(True)
        source_index = self.source_combo.findData(source if source == AUTO else source)
        if source_index < 0:
            source_index = 0
        self.source_combo.setCurrentIndex(source_index)
        target_index = self.target_combo.findData(target)
        if target_index < 0:
            target_index = max(0, self.target_combo.findData("zh-Hans"))
        self.target_combo.setCurrentIndex(target_index)
        self.source_combo.blockSignals(False)
        self.target_combo.blockSignals(False)
        self._update_target_title()

    def _on_language_changed(self) -> None:
        self._update_target_title()
        if self._current_text and not self._loading:
            self._start_translation(self._request_id)

    def _update_target_title(self) -> None:
        code = self.target_combo.currentData()
        name = language_name(code) if code else ""
        self.translation_title.setText(f"译文 · {name}" if name else "译文")

    # --------------------------------------------------------------- states
    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _set_loading_controls(self, loading: bool) -> None:
        self._loading = loading
        self.copy_button.setEnabled(bool(self._current_text) and not loading)
        self.copy_source_button.setEnabled(bool(self._current_text) and not loading)
        self.speak_button.setEnabled(bool(self._current_text) and not loading and QTextToSpeech is not None)
        self.source_combo.setEnabled(not loading)
        self.target_combo.setEnabled(not loading)
        self.retry_button.setEnabled(not loading)
        if loading:
            self.spinner.start()
        else:
            self.spinner.stop()

    def _set_source_text(self, text: str) -> None:
        self.source_browser.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {theme.TEXT_SOFT}; }}"
        )
        self.source_browser.setPlainText(text)
        self._current_text = text
        self.copy_source_button.setEnabled(bool(text))
        self._fit_browsers()
        self._refresh_layout()

    def _show_placeholder(self, text: str, color: str = theme.MUTED) -> None:
        self.source_browser.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {color}; }}"
        )
        self.source_browser.setPlainText(text)
        self._fit_browsers()

    def _set_translation_placeholder(self, text: str, color: str = theme.MUTED) -> None:
        self.translation_browser.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {color}; }}"
        )
        self.translation_browser.setHtml(
            f"<span style='color:{color}'>{self._escape(text)}</span>"
        )
        self._fit_browsers()

    @staticmethod
    def _escape(text: str) -> str:
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br>")
        )

    def _show_translation(self, result: TranslationResult) -> None:
        color = theme.TEXT
        self.translation_browser.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {color}; }}"
        )
        self.translation_browser.setPlainText(result.text)
        target = self.target_combo.currentData()
        option = self.translation_browser.document().defaultTextOption()
        option.setAlignment(
            Qt.AlignmentFlag.AlignRight
            if is_rtl(target)
            else Qt.AlignmentFlag.AlignLeft
        )
        self.translation_browser.document().setDefaultTextOption(option)
        self._fit_browsers()
        self._refresh_layout()

    def _set_translation_error(self, text: str) -> None:
        color = theme.DANGER
        self.translation_browser.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {color}; }}"
        )
        self.translation_browser.setPlainText(text)
        self._fit_browsers()

    def _show_error(self, message: str, kind: str) -> None:
        self._error_kind = kind
        self.error_label.setText(message)
        self.error_frame.show()
        self.retry_button.setEnabled(True)
        self._refresh_layout()

    def _hide_error(self) -> None:
        self._error_kind = None
        self.error_frame.hide()

    # ------------------------------------------------------------------ OCR
    def _start_ocr(self, request_id: int) -> None:
        if request_id != self._request_id or self._capture is None:
            return
        self._set_loading_controls(True)
        self.spinner.start()
        self.status_label.setText("正在识别文字…")
        self.source_meta.setText("高精度 OCR")
        self._show_placeholder("正在识别截图中的文字…")
        self._set_translation_placeholder("正在识别并翻译，请稍候…")
        self._hide_error()
        task = _OcrTask(
            self._ocr,
            self._capture.image,
            self._capture.polygon,
            self._settings.ocr_language,
        )
        self._tasks.add(task)

        def _done(result, rid=request_id, current_task=task):
            self._tasks.discard(current_task)
            self._on_ocr_done(rid, result)

        def _failed(message, detail, rid=request_id, current_task=task):
            self._tasks.discard(current_task)
            self._on_ocr_failed(rid, message, detail)

        task.signals.succeeded.connect(_done)
        task.signals.failed.connect(_failed)
        self._thread_pool.start(task)

    def _on_ocr_done(self, request_id: int, result: OcrOutput) -> None:
        if request_id != self._request_id:
            return
        if not result.text.strip():
            self._on_ocr_failed(request_id, "没有识别到文字，请重新框选。", "")
            return
        self._ocr_result = result
        self._current_text = result.text
        self.source_combo.setEnabled(True)
        self.target_combo.setEnabled(True)
        engine_name = result.engine_tag
        if result.language is not None:
            engine_name = f"{result.language.name} · {result.engine_tag}"
        backend_name = "高精度 OCR" if result.backend == "rapid" else "Windows OCR"
        self.ocr_meta.setText(f"{backend_name} · {result.elapsed_ms} ms")
        self.source_meta.setText(f"文字识别 · {result.engine_tag}")
        self._set_source_text(result.text)
        self._start_translation(request_id)

    def _on_ocr_failed(self, request_id: int, message: str, detail: str) -> None:
        if request_id != self._request_id:
            return
        log.warning("OCR failed: %s %s", message, detail)
        self._set_loading_controls(False)
        self.spinner.stop()
        self.status_label.setText("文字识别失败")
        self._show_placeholder("未识别到可用文字。", theme.DANGER)
        self._set_translation_placeholder("可以重新截图，或安装更多 Windows OCR 语言包后再试。")
        self.copy_button.setEnabled(False)
        self.copy_source_button.setEnabled(False)
        self.speak_button.setEnabled(False)
        tips = message
        if "语言包" not in message:
            tips += " 提示：框选清晰、对比度高的文字效果更好。"
        self._show_error(tips, "ocr")
        self._refresh_layout()

    # ---------------------------------------------------------- translation
    def _start_translation(self, request_id: int) -> None:
        if request_id != self._request_id:
            return
        text = self._current_text.strip()
        if not text:
            return
        self._stop_speech()
        self._translate_id += 1
        translate_id = self._translate_id
        source = self.source_combo.currentData() or AUTO
        target = self.target_combo.currentData()
        if not target:
            return
        self._hide_error()
        self._set_loading_controls(True)
        self.spinner.start()
        self.status_label.setText("正在翻译…")
        self._set_translation_placeholder("正在翻译…")
        self.copy_button.setEnabled(False)
        self.speak_button.setEnabled(False)
        settings = self._settings.copy()
        task = _TranslateTask(self._service, text, source, target, settings)
        self._tasks.add(task)

        def _done(result, rid=request_id, tid=translate_id, current_task=task):
            self._tasks.discard(current_task)
            self._on_translation_done(rid, tid, result)

        def _failed(message, detail, rid=request_id, tid=translate_id, current_task=task):
            self._tasks.discard(current_task)
            self._on_translation_failed(rid, tid, message, detail)

        task.signals.succeeded.connect(_done)
        task.signals.failed.connect(_failed)
        self._thread_pool.start(task)

    def _on_translation_done(
        self, request_id: int, translate_id: int, result: TranslationResult
    ) -> None:
        if request_id != self._request_id or translate_id != self._translate_id:
            return
        self._set_loading_controls(False)
        self.spinner.stop()
        self._show_translation(result)
        self.status_label.setText(
            f"{result.provider_label} · {'缓存' if result.cached else str(result.elapsed_ms) + ' ms'}"
        )
        detected = result.detected_language
        local_detected = detect_language(self._current_text)
        if local_detected in {
            "zh-Hans", "zh-Hant", "ja", "ko", "ar", "fa", "ur", "he", "th",
            "hi", "bn", "ru", "uk", "el", "km", "lo", "my", "ta", "te",
            "mr", "gu", "pa", "ne", "ka", "hy",
        } and detected not in {
            "zh-Hans", "zh-Hant", "ja", "ko", "ar", "fa", "ur", "he", "th",
            "hi", "bn", "ru", "uk", "el", "km", "lo", "my", "ta", "te",
            "mr", "gu", "pa", "ne", "ka", "hy",
        }:
            detected = local_detected
        source_selection = self.source_combo.currentData()
        if source_selection and source_selection != AUTO:
            self.source_meta.setText(f"原文 · {language_name(source_selection)}")
        elif detected:
            detected_name = language_name(detected)
            self.source_meta.setText(f"自动检测 · {detected_name}")
        self.copy_button.setEnabled(True)
        self.speak_button.setEnabled(QTextToSpeech is not None)
        self.copy_source_button.setEnabled(True)
        if result.unchanged:
            self.status_label.setText(f"{result.provider_label} · 原文已是目标语言")
        self._refresh_layout()

    def _on_translation_failed(
        self, request_id: int, translate_id: int, message: str, detail: str
    ) -> None:
        if request_id != self._request_id or translate_id != self._translate_id:
            return
        log.warning("translation failed: %s %s", message, detail)
        self._set_loading_controls(False)
        self.spinner.stop()
        self.status_label.setText("翻译失败")
        self._set_translation_error("翻译没有完成。")
        self._show_error(message, "translation")
        self.copy_button.setEnabled(False)
        self.speak_button.setEnabled(False)
        self._refresh_layout()

    def _retry(self) -> None:
        if self._loading:
            return
        if self._error_kind == "ocr" and self._capture is not None:
            self._hide_error()
            request_id = self._request_id
            self._start_ocr(request_id)
        elif self._error_kind == "translation" and self._current_text:
            self._hide_error()
            self._start_translation(self._request_id)

    # ------------------------------------------------------------------ TTS
    def _ensure_tts(self) -> bool:
        if QTextToSpeech is None:
            return False
        if self._tts is not None:
            return True
        try:
            self._tts = QTextToSpeech(self)
        except Exception:
            log.exception("failed to initialize text to speech")
            self.speak_button.hide()
            return False
        try:
            self._tts.stateChanged.connect(self._on_speech_state)
            self._tts.errorOccurred.connect(self._on_speech_error)
        except Exception:
            log.debug("could not connect TTS signals", exc_info=True)
        return True

    def _on_speech_state(self, state) -> None:
        try:
            speaking = state == QTextToSpeech.State.Speaking
        except Exception:
            speaking = False
        self._speaking = speaking
        self.speak_button.setText("停止" if speaking else "朗读")
        if not speaking:
            self.spinner.stop()

    def _on_speech_error(self, reason) -> None:
        log.warning("speech error: %s", reason)
        self.speak_button.setText("朗读")
        self._speaking = False
        self.status_label.setText("系统缺少该语言的语音，或朗读失败")

    def _toggle_speech(self) -> None:
        if not self._current_text or QTextToSpeech is None:
            return
        target = self.target_combo.currentData()
        lang = get_language(target)
        if not self._ensure_tts():
            return
        assert self._tts is not None
        if self._tts.state() == QTextToSpeech.State.Speaking:
            self._tts.stop()
            self.speak_button.setText("朗读")
            return
        text = self.translation_browser.toPlainText().strip()
        if not text:
            return
        try:
            locale = QLocale(lang.tts_locale) if lang else QLocale()
            self._tts.setLocale(locale)
            self._tts.setRate(-0.05)
            self._tts.say(text[:7000])
            self.speak_button.setText("停止")
        except Exception as exc:
            log.warning("speech failed: %s", exc)
            self.status_label.setText("朗读失败，系统可能缺少对应语音")

    def _stop_speech(self) -> None:
        if self._tts is not None:
            try:
                self._tts.stop()
            except Exception:
                pass
        self._speaking = False
        if hasattr(self, "speak_button"):
            self.speak_button.setText("朗读")

    # --------------------------------------------------------------- copy
    def _copy_source(self) -> None:
        if not self._current_text:
            return
        QApplication.clipboard().setText(self._current_text)
        self.copy_source_button.setIcon(icons.make_icon("check", theme.SUCCESS))
        QTimer.singleShot(
            1200,
            lambda: self.copy_source_button.setIcon(icons.make_icon("copy", theme.SEA)),
        )

    def _copy_translation(self) -> None:
        text = self.translation_browser.toPlainText().strip()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.copy_button.setText("已复制")
        self.copy_button.setIcon(icons.make_icon("check", "#FFFFFF"))
        QTimer.singleShot(1200, self._restore_copy_button)

    def _restore_copy_button(self) -> None:
        self.copy_button.setText("复制译文")
        self.copy_button.setIcon(icons.make_icon("copy", "#FFFFFF"))

    # ------------------------------------------------------------- layout
    def _fit_browsers(self) -> None:
        for browser in (self.source_browser, self.translation_browser):
            min_height = int(browser.property("minHeight") or 30)
            max_height = int(browser.property("maxHeight") or 300)
            width = max(220, self.card.width() - 84)
            browser.document().setTextWidth(width)
            doc_height = browser.document().size().height()
            target = int(max(min_height, min(max_height, doc_height + 6)))
            browser.setFixedHeight(target)

    def _refresh_layout(self) -> None:
        self._fit_browsers()
        self.layout().activate()
        self.adjustSize()
        available = self._screen_available()
        max_height = max(300, available.height() - 28)
        guard = 0
        while self.height() > max_height and guard < 8:
            current = self.translation_browser.height()
            if current <= 100:
                break
            self.translation_browser.setFixedHeight(max(90, current - 40))
            self.layout().activate()
            self.adjustSize()
            guard += 1
        if not self._user_moved:
            self._place_window()
        else:
            self._clamp_window()

    def _screen_available(self) -> QRect:
        screen = None
        if self._anchor is not None:
            screen = QGuiApplication.screenAt(self._anchor.center().toPoint())
        if screen is None:
            screen = QGuiApplication.screenAt(QCursor.pos())
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)

    def _place_window(self) -> None:
        available = self._screen_available()
        width = self.width()
        height = self.height()
        anchor = self._anchor
        if anchor is None:
            x = available.center().x() - width // 2
            y = available.top() + 70
        elif (
            anchor.width() >= available.width() * 0.72
            or anchor.height() >= available.height() * 0.62
        ):
            x = available.center().x() - width // 2
            y = available.top() + max(24, (available.height() - height) // 3)
        else:
            x = round(anchor.center().x() - width / 2)
            y = round(anchor.bottom() + 8)
            if y + height > available.bottom() - 8:
                y = round(anchor.top() - height - 8)
        margin = 8
        x = max(available.left() + margin, min(x, available.right() - width - margin + 1))
        y = max(available.top() + margin, min(y, available.bottom() - height - margin + 1))
        self.move(x, y)

    def _clamp_window(self) -> None:
        available = self._screen_available()
        geo = self.frameGeometry()
        x = max(available.left() + 8, min(geo.x(), available.right() - geo.width() - 7))
        y = max(available.top() + 8, min(geo.y(), available.bottom() - geo.height() - 7))
        if x != geo.x() or y != geo.y():
            self.move(x, y)

    def _on_drag(self) -> None:
        self._user_moved = True

    def _on_recapture(self) -> None:
        self.capture_requested.emit()

    # ------------------------------------------------------------ closing
    def closeEvent(self, event) -> None:  # noqa: N802
        self._request_id += 1
        self._translate_id += 1
        self.spinner.stop()
        self._stop_speech()
        self.hide()
        event.ignore()
        self.closed.emit()

    @property
    def current_text(self) -> str:
        return self._current_text
