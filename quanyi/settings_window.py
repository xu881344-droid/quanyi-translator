from __future__ import annotations

import logging
from typing import Callable

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme, win32
from .config import HOTKEY_DEFAULT, Settings
from .hotkeys import hotkey_from_key_event
from .languages import BY_CODE, UI_LANGUAGES, language_for_ocr_tag, language_name
from .ocr import WINDOWS_AUTO, get_installed_ocr_languages, rapid_ocr_available
from .widgets import CardWindow, DragBar, SmoothButton, make_label

log = logging.getLogger(__name__)


class HotkeyEdit(QLineEdit):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setReadOnly(True)
        self.setPlaceholderText("点击这里，然后按下新的快捷键")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._status_callback: Callable[[str], None] | None = None

    def set_status_callback(self, callback: Callable[[str], None]) -> None:
        self._status_callback = callback

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.selectAll()
        if self._status_callback:
            self._status_callback("请按下新的快捷键组合（不要使用 Win 组合）…")

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clearFocus()
            event.accept()
            return
        key, message = hotkey_from_key_event(event)
        if key:
            self.setText(key)
            if self._status_callback:
                self._status_callback("已记录，保存后生效")
            event.accept()
            return
        if message and self._status_callback:
            self._status_callback(message)
        event.accept()


class SettingsWindow(CardWindow):
    def __init__(
        self,
        settings: Settings,
        on_save: Callable[[Settings], tuple[bool, str]],
        installed_ocr_languages: list[str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, always_on_top=True, tool_window=True)
        self._settings = settings.copy()
        self._on_save = on_save
        self._installed_ocr = installed_ocr_languages or []
        self.setWindowTitle("泉译 · 设置")
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setFixedWidth(836)
        self.resize(836, 900)
        self._build_ui()
        self._load_settings()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self.card)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(12)

        header = DragBar(self.card)
        header_row = QHBoxLayout(header)
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(11)
        logo = QLabel(header)
        logo.setPixmap(icons.app_logo_pixmap(32))
        logo.setFixedSize(32, 32)
        logo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        header_row.addWidget(logo)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = make_label("设置", color=theme.SEA_DEEP, size=17, weight=700)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        subtitle = make_label(
            "泉译 · 快捷键 / 翻译服务 / OCR 识别",
            object_name="metaLabel",
            size=10,
        )
        subtitle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_row.addLayout(title_box)
        header_row.addStretch(1)
        close_button = SmoothButton(hover_alpha=30, hover_radius=7.0)
        close_button.setObjectName("iconButton")
        close_button.setIcon(icons.make_icon("close", theme.SEA))
        close_button.setIconSize(QSize(16, 16))
        close_button.setFixedSize(30, 30)
        close_button.setToolTip("关闭")
        close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        close_button.clicked.connect(self.close)
        header_row.addWidget(close_button)
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 8, 4)
        content_layout.setSpacing(12)
        content_layout.addWidget(self._build_general_section())
        content_layout.addWidget(self._build_translation_section())
        content_layout.addWidget(self._build_ocr_section())
        content_layout.addWidget(self._build_startup_section())
        content_layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        self.error_label = make_label("", wrap=True, color=theme.DANGER, size=11)
        self.error_label.hide()
        root.addWidget(self.error_label)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        hint = make_label(
            "设置会保存在本机。点击保存后立即生效。",
            object_name="metaLabel",
            size=10,
        )
        footer.addWidget(hint)
        footer.addStretch(1)
        cancel = SmoothButton("取消", hover_alpha=26)
        cancel.setObjectName("ghostButton")
        cancel.clicked.connect(self.close)
        footer.addWidget(cancel)
        save = SmoothButton("保存设置", hover_alpha=26, hover_tint="#FFFFFF")
        save.setObjectName("primaryButton")
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.clicked.connect(self._save)
        footer.addWidget(save)
        root.addLayout(footer)

    def _section(self, title_text: str, subtitle_text: str = "") -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("sectionFrame")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 15, 18, 16)
        layout.setSpacing(9)
        header_row = QHBoxLayout()
        header_row.setSpacing(9)
        accent = QFrame()
        accent.setFixedSize(3, 17)
        accent.setStyleSheet(
            f"background: {theme.PRIMARY_GRADIENT}; border-radius: 1px;"
        )
        header_row.addWidget(accent, 0, Qt.AlignmentFlag.AlignVCenter)
        title = make_label(title_text, color=theme.SEA_DEEP, size=13, weight=600)
        header_row.addWidget(title)
        header_row.addStretch(1)
        layout.addLayout(header_row)
        if subtitle_text:
            subtitle = make_label(subtitle_text, wrap=True, color=theme.MUTED, size=10)
            layout.addWidget(subtitle)
        return frame, layout

    def _small_label(self, text: str) -> QLabel:
        return make_label(text, object_name="metaLabel", size=10)

    def _build_general_section(self) -> QFrame:
        frame, layout = self._section(
            "唤起与目标语言",
            "在任何程序中按快捷键即可开始截图。翻译结果默认使用下面选择的语言。",
        )
        row = QHBoxLayout()
        row.setSpacing(22)
        left = QVBoxLayout()
        left.setSpacing(5)
        left.addWidget(self._small_label("唤起快捷键"))
        hotkey_row = QHBoxLayout()
        hotkey_row.setSpacing(8)
        self.hotkey_edit = HotkeyEdit(self._settings.hotkey)
        self.hotkey_edit.setMinimumWidth(210)
        self.hotkey_edit.setMaximumWidth(280)
        self.hotkey_edit.set_status_callback(self._set_hotkey_status)
        self.hotkey_edit.setStyleSheet(
            f"QLineEdit {{ background: #FFFFFF; color: {theme.SEA_DEEP};"
            f" border: 1px solid {theme.BORDER}; border-radius: 9px;"
            f" padding: 9px 11px; font-weight: 600; letter-spacing: 0.5px; }}"
            f"QLineEdit:focus {{ border-color: {theme.SKY}; }}"
        )
        hotkey_row.addWidget(self.hotkey_edit, 1)
        reset_button = SmoothButton("恢复默认", hover_alpha=28)
        reset_button.setObjectName("ghostButton")
        reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_button.clicked.connect(lambda: self.hotkey_edit.setText(HOTKEY_DEFAULT))
        hotkey_row.addWidget(reset_button, 0)
        left.addLayout(hotkey_row)
        self.hotkey_status = make_label(
            "默认 Alt+Q；不支持 Win 键和 Windows 系统保留快捷键。",
            object_name="metaLabel",
            size=10,
        )
        left.addWidget(self.hotkey_status)
        row.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(5)
        right.addWidget(self._small_label("默认译文语言"))
        self.target_combo = QComboBox()
        for language in UI_LANGUAGES:
            self.target_combo.addItem(language.name, language.code)
        self.target_combo.setMinimumWidth(230)
        self.target_combo.setMaxVisibleItems(14)
        right.addWidget(self.target_combo)
        right.addWidget(
            make_label(
                "自动检测原文语言，只把识别出的文字发送给翻译服务。",
                object_name="metaLabel",
                size=10,
            )
        )
        row.addLayout(right, 1)
        layout.addLayout(row)
        return frame

    def _build_translation_section(self) -> QFrame:
        frame, layout = self._section(
            "翻译服务",
            "默认使用 Microsoft 翻译的双通道加速，异常时自动回退 MyMemory；也可接入自己的大模型接口。",
        )
        self.provider_combo = QComboBox()
        self.provider_combo.addItem("智能模式（推荐，自动回退）", "auto")
        self.provider_combo.addItem("MyMemory（免费备用）", "mymemory")
        self.provider_combo.addItem("大模型翻译（OpenAI 兼容接口）", "llm")
        self.provider_combo.setMinimumWidth(340)
        layout.addWidget(self.provider_combo)
        self.provider_note = make_label("", wrap=True, object_name="metaLabel", size=10)
        layout.addWidget(self.provider_note)

        self.mymemory_box = QWidget()
        my_layout = QVBoxLayout(self.mymemory_box)
        my_layout.setContentsMargins(0, 2, 0, 0)
        my_layout.setSpacing(5)
        my_layout.addWidget(self._small_label("MyMemory 联系邮箱（可选，用于提高免费额度）"))
        self.mymemory_email = QLineEdit()
        self.mymemory_email.setPlaceholderText("name@example.com")
        self.mymemory_email.setMaximumWidth(340)
        my_layout.addWidget(self.mymemory_email)
        layout.addWidget(self.mymemory_box)

        self.llm_box = QWidget()
        llm_layout = QVBoxLayout(self.llm_box)
        llm_layout.setContentsMargins(0, 2, 0, 0)
        llm_layout.setSpacing(5)
        base_label = self._small_label("API 地址（需兼容 OpenAI Chat Completions）")
        llm_layout.addWidget(base_label)
        self.llm_base = QLineEdit()
        self.llm_base.setPlaceholderText("https://api.deepseek.com/v1")
        llm_layout.addWidget(self.llm_base)
        model_label = self._small_label("模型名称")
        llm_layout.addWidget(model_label)
        self.llm_model = QLineEdit()
        self.llm_model.setPlaceholderText("deepseek-chat")
        llm_layout.addWidget(self.llm_model)
        key_label = self._small_label("API Key")
        llm_layout.addWidget(key_label)
        self.llm_key = QLineEdit()
        self.llm_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.llm_key.setPlaceholderText("sk-…")
        llm_layout.addWidget(self.llm_key)
        show_key = QCheckBox("显示密钥")
        show_key.toggled.connect(
            lambda checked: self.llm_key.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        llm_layout.addWidget(show_key)
        layout.addWidget(self.llm_box)

        self.provider_combo.currentIndexChanged.connect(self._provider_changed)
        privacy = make_label(
            "隐私说明：截图只在你的电脑上识别，不会上传图片；识别出的文字会发送给选中的在线翻译服务。",
            wrap=True,
            object_name="metaLabel",
            size=10,
        )
        layout.addWidget(privacy)
        return frame

    def _build_ocr_section(self) -> QFrame:
        frame, layout = self._section(
            "截图文字识别",
            "默认使用本地高精度 OCR（中文/英文），识别不准时可切换 Windows OCR 或指定语言包。",
        )
        self.ocr_combo = QComboBox()
        self.ocr_combo.setMinimumWidth(320)
        layout.addWidget(self.ocr_combo)
        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.ocr_hint = make_label("", wrap=True, object_name="metaLabel", size=10)
        self.ocr_hint.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        action_row.addWidget(self.ocr_hint, 1)
        refresh = SmoothButton("刷新", hover_alpha=28)
        refresh.setObjectName("ghostButton")
        refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh.clicked.connect(self._refresh_ocr_languages)
        action_row.addWidget(refresh, 0, Qt.AlignmentFlag.AlignBottom)
        settings_button = SmoothButton("打开 Windows 语言设置", hover_alpha=28)
        settings_button.setObjectName("ghostButton")
        settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("ms-settings:regionlanguage"))
        )
        action_row.addWidget(settings_button, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(action_row)
        self._populate_ocr_combo()
        return frame

    def _build_startup_section(self) -> QFrame:
        frame, layout = self._section(
            "启动",
            "开机后自动在系统托盘运行，随时可按快捷键唤起。",
        )
        self.autostart_check = QCheckBox("开机时自动启动泉译")
        layout.addWidget(self.autostart_check)
        layout.addWidget(
            make_label(
                "泉译 v1.0.0 · 设置只保存在本机 · 截图不会上传",
                object_name="metaLabel",
                size=10,
            )
        )
        return frame

    def _load_settings(self) -> None:
        settings = self._settings
        index = self.target_combo.findData(settings.target_language)
        if index < 0:
            index = self.target_combo.findData("zh-Hans")
        if index >= 0:
            self.target_combo.setCurrentIndex(index)
        provider_index = self.provider_combo.findData(settings.provider)
        if provider_index >= 0:
            self.provider_combo.setCurrentIndex(provider_index)
        self.mymemory_email.setText(settings.mymemory_email)
        self.llm_base.setText(settings.llm_base_url)
        self.llm_key.setText(settings.llm_api_key)
        self.llm_model.setText(settings.llm_model)
        self.autostart_check.setChecked(settings.autostart)
        self.hotkey_edit.setText(settings.hotkey)
        self._provider_changed()
        self._select_ocr_language(settings.ocr_language)

    def _provider_changed(self) -> None:
        provider = self.provider_combo.currentData()
        self.llm_box.setVisible(provider == "llm")
        self.mymemory_box.setVisible(provider in {"auto", "mymemory"})
        if provider == "auto":
            self.provider_note.setText(
                "同时使用 Microsoft 的快速通道和 Bing 通道，取最快返回的结果；两条通道都异常时再使用 MyMemory。"
            )
        elif provider == "mymemory":
            self.provider_note.setText("只使用 MyMemory 免费接口；每个请求不超过 450 字符，泉译会自动分段。")
        else:
            self.provider_note.setText(
                "文字会发送到你填写的大模型接口，质量通常更高。请确认地址、模型名称和 API Key 正确。"
            )
        self.layout().activate()

    def _populate_ocr_combo(self) -> None:
        current = self.ocr_combo.currentData() if self.ocr_combo.count() else ""
        self.ocr_combo.clear()
        high_precision = rapid_ocr_available()
        self.ocr_combo.addItem(
            "高精度自动（中文/英文，推荐）"
            if high_precision
            else "高精度自动（当前未安装高精度引擎）",
            "",
        )
        self.ocr_combo.addItem("Windows OCR（自动）", WINDOWS_AUTO)
        if not self._installed_ocr:
            self.ocr_combo.addItem("未检测到 Windows OCR 语言包", "__none__")
            self.ocr_hint.setText(
                "高精度引擎适合中文/英文；要识别其他语言，请打开 Windows 语言设置，"
                "为需要的语言添加“光学字符识别”。"
            )
            return
        for tag in self._installed_ocr:
            language = language_for_ocr_tag(tag)
            label = f"Windows OCR · {language.name}（{tag}）" if language else f"Windows OCR · {tag}"
            self.ocr_combo.addItem(label, tag)
        self.ocr_hint.setText(
            "高精度引擎用于中文/英文截图；其他语言可指定已安装的 Windows 语言包："
            + "、".join(self._installed_ocr)
            + "。"
        )
        index = self.ocr_combo.findData(current)
        if index >= 0:
            self.ocr_combo.setCurrentIndex(index)

    def _select_ocr_language(self, tag: str) -> None:
        index = self.ocr_combo.findData(tag or "")
        if index >= 0:
            self.ocr_combo.setCurrentIndex(index)

    def _center_on_screen(self, screen) -> None:
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        self.setFixedHeight(min(900, max(560, available.height() - 56)))
        self.move(
            available.center().x() - self.width() // 2,
            available.center().y() - self.height() // 2,
        )

    def _refresh_ocr_languages(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self._installed_ocr = get_installed_ocr_languages(force=True)
        finally:
            QApplication.restoreOverrideCursor()
        self._populate_ocr_combo()
        self._select_ocr_language(self._settings.ocr_language)

    def _set_hotkey_status(self, message: str) -> None:
        self.hotkey_status.setText(message)

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()

    def _save(self) -> None:
        self.error_label.hide()
        hotkey_text = self.hotkey_edit.text().strip()
        try:
            _modifiers, _vk, hotkey_text = win32.parse_hotkey(hotkey_text)
        except win32.HotkeyError as exc:
            self._show_error(str(exc))
            return
        target = self.target_combo.currentData()
        if not target or target not in BY_CODE:
            self._show_error("请选择有效的目标语言。")
            return
        provider = self.provider_combo.currentData()
        mymemory_email = self.mymemory_email.text().strip()
        llm_base = self.llm_base.text().strip()
        llm_key = self.llm_key.text().strip()
        llm_model = self.llm_model.text().strip()
        if provider == "llm":
            if not llm_base.lower().startswith(("http://", "https://")):
                self._show_error("大模型 API 地址必须以 http:// 或 https:// 开头。")
                return
            if not llm_model:
                self._show_error("请填写大模型名称。")
                return
            if not llm_key:
                self._show_error("请填写 API Key，或切换回智能模式。")
                return
        if mymemory_email and "@" not in mymemory_email:
            self._show_error("MyMemory 联系邮箱格式看起来不正确。")
            return
        ocr_tag = self.ocr_combo.currentData() if self.ocr_combo.count() else ""
        if ocr_tag == "__none__":
            ocr_tag = ""
        if ocr_tag is None:
            ocr_tag = ""
        new_settings = self._settings.copy()
        new_settings.hotkey = hotkey_text
        new_settings.target_language = target
        new_settings.provider = provider
        new_settings.mymemory_email = mymemory_email
        new_settings.llm_base_url = llm_base
        new_settings.llm_api_key = llm_key
        new_settings.llm_model = llm_model
        new_settings.ocr_language = ocr_tag or ""
        new_settings.autostart = self.autostart_check.isChecked()
        try:
            ok, message = self._on_save(new_settings)
        except Exception as exc:  # noqa: BLE001
            log.exception("failed to apply settings")
            self._show_error(f"保存设置失败：{exc}")
            return
        if not ok:
            self._show_error(message or "保存失败")
            return
        self.close()
