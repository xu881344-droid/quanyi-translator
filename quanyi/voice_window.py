from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .languages import language_name
from .speech import (
    SpeechError,
    SpeechResult,
    available_languages,
    microphone_hint,
    recognize_once,
)
from .widgets import CardWindow, SmoothButton, make_label

log = logging.getLogger(__name__)


class _SpeechSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str, str)


class _SpeechTask(QRunnable):
    def __init__(self, language: str, timeout_seconds: int = 15) -> None:
        super().__init__()
        self.signals = _SpeechSignals()
        self._language = language
        self._timeout = timeout_seconds

    def run(self) -> None:
        try:
            result = recognize_once(self._language, self._timeout)
        except SpeechError as exc:
            log.warning("speech recognition failed: %s", exc)
            self.signals.failed.emit(str(exc), "")
            return
        except Exception as exc:  # noqa: BLE001
            log.exception("unexpected speech recognition failure")
            self.signals.failed.emit("语音识别失败，请重试", repr(exc))
            return
        self.signals.succeeded.emit(result)


class VoiceWindow(CardWindow):
    translation_requested = Signal(str)

    def __init__(
        self,
        target_language: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, always_on_top=True, tool_window=True)
        self.setWindowTitle("泉译 · 语音输入")
        self.setFixedWidth(560)
        self._thread_pool = QThreadPool.globalInstance()
        self._task: _SpeechTask | None = None
        self._listening = False
        self._target_language = target_language
        self._build_ui()
        self.adjustSize()
        self._center()
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self).activated.connect(self.close)
        QShortcut(QKeySequence("Ctrl+Return"), self).activated.connect(self._translate)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self.card)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(11)
        logo = QLabel()
        logo.setPixmap(icons.app_logo_pixmap(42))
        logo.setFixedSize(42, 42)
        header.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        title = make_label("语音输入", color=theme.SEA_DEEP, size=18, weight=700)
        subtitle = make_label(
            "说一句话，识别后直接翻译", object_name="metaLabel", size=10
        )
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        close = SmoothButton(hover_alpha=30, hover_radius=7.0)
        close.setObjectName("iconButton")
        close.setIcon(icons.make_icon("close", theme.SEA))
        close.setIconSize(QSize(16, 16))
        close.setFixedSize(30, 30)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.close)
        header.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        tip_card = QFrame()
        tip_card.setObjectName("hotkeyCard")
        tip_layout = QHBoxLayout(tip_card)
        tip_layout.setContentsMargins(15, 12, 15, 12)
        tip_layout.setSpacing(10)
        mic_badge = QLabel()
        mic_badge.setPixmap(icons.make_icon("mic", theme.SEA).pixmap(22, 22))
        mic_badge.setFixedSize(36, 36)
        mic_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mic_badge.setStyleSheet(
            "QLabel { background: rgba(224, 242, 254, 210);"
            f" border: 1px solid {theme.SKY_LIGHT}; border-radius: 11px; }}"
        )
        tip_layout.addWidget(mic_badge)
        tip_text = QVBoxLayout()
        tip_text.setSpacing(1)
        tip_text.addWidget(
            make_label("点击「开始说话」，对着麦克风说一句", color=theme.SEA_DEEP, size=11, weight=600)
        )
        tip_text.addWidget(
            make_label(
                f"译文默认：{language_name(self._target_language)} · {microphone_hint()}",
                object_name="metaLabel",
                size=9,
                wrap=True,
            )
        )
        tip_layout.addLayout(tip_text, 1)
        root.addWidget(tip_card)

        language_row = QHBoxLayout()
        language_row.setSpacing(9)
        language_row.addWidget(make_label("识别语言", color=theme.MUTED, size=10))
        self.language_combo = QComboBox()
        self.language_combo.setMinimumWidth(180)
        languages = available_languages()
        for tag, label in languages:
            self.language_combo.addItem(label, tag)
        if not languages:
            self.language_combo.addItem("未检测到语音识别组件", "")
        if self.language_combo.findData("zh-CN") >= 0:
            self.language_combo.setCurrentIndex(self.language_combo.findData("zh-CN"))
        language_row.addWidget(self.language_combo, 1)
        root.addLayout(language_row)

        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("识别出的文字会出现在这里，可以修改后再翻译…")
        self.text_edit.setFixedHeight(92)
        self.text_edit.setTabChangesFocus(True)
        self.text_edit.setStyleSheet(
            "QTextEdit {"
            " background: rgba(255, 255, 255, 238);"
            f" border: 1px solid {theme.SKY_LIGHT};"
            " border-radius: 12px; padding: 9px 11px;"
            f" color: {theme.TEXT}; font-size: 14px;"
            " selection-background-color: #BAE6FD;"
            "}"
            f"QTextEdit:focus {{ border: 1px solid {theme.SKY}; }}"
        )
        root.addWidget(self.text_edit)

        self.status_label = make_label(
            "准备就绪。" if languages else "本机未检测到 Windows 语音识别组件。",
            object_name="metaLabel",
            size=10,
            wrap=True,
        )
        root.addWidget(self.status_label)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.start_button = SmoothButton("开始说话", hover_alpha=26, hover_tint="#FFFFFF")
        self.start_button.setObjectName("primaryButton")
        self.start_button.setIcon(icons.make_icon("mic", "#FFFFFF"))
        self.start_button.setIconSize(QSize(18, 18))
        self.start_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_button.setMinimumHeight(44)
        self.start_button.clicked.connect(self._start_listening)
        actions.addWidget(self.start_button, 1)
        root.addLayout(actions)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        cancel = SmoothButton("取消", hover_alpha=26)
        cancel.setObjectName("ghostButton")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.close)
        footer.addWidget(cancel)
        footer.addStretch(1)
        self.translate_button = SmoothButton("翻译这段文字", hover_alpha=26, hover_tint="#FFFFFF")
        self.translate_button.setObjectName("primaryButton")
        self.translate_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.translate_button.setEnabled(False)
        self.translate_button.clicked.connect(self._translate)
        footer.addWidget(self.translate_button)
        root.addLayout(footer)

        if not languages:
            self.start_button.setEnabled(False)

    def _start_listening(self) -> None:
        if self._listening:
            return
        language = self.language_combo.currentData()
        if not language:
            self._set_status("本机没有可用的语音识别语言")
            return
        self._listening = True
        self.text_edit.clear()
        self.start_button.setEnabled(False)
        self.start_button.setText("正在听，请说话…")
        self.translate_button.setEnabled(False)
        self._set_status("正在获取麦克风，请说话；停顿一下会自动结束。")
        task = _SpeechTask(str(language), timeout_seconds=15)
        task.signals.succeeded.connect(self._on_speech_success)
        task.signals.failed.connect(self._on_speech_failure)
        self._task = task
        self._thread_pool.start(task)

    def _on_speech_success(self, result: SpeechResult) -> None:
        self._listening = False
        self._task = None
        self.text_edit.setPlainText(result.text)
        self.text_edit.setFocus()
        self.start_button.setEnabled(True)
        self.start_button.setText("再说一次")
        self.translate_button.setEnabled(bool(result.text.strip()))
        self._set_status(f"识别完成 · 置信度 {result.confidence:.0%}，可修改后翻译。")

    def _on_speech_failure(self, message: str, _detail: str) -> None:
        self._listening = False
        self._task = None
        self.start_button.setEnabled(True)
        self.start_button.setText("重新说话")
        self._set_status(message)

    def _translate(self) -> None:
        text = self.text_edit.toPlainText().strip()
        if not text:
            return
        self.translation_requested.emit(text)
        self.close()

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _center(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        self.move(
            available.center().x() - self.width() // 2,
            available.center().y() - self.height() // 2,
        )
