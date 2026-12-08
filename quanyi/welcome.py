from __future__ import annotations

import logging

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import CardWindow, SmoothButton, make_label

log = logging.getLogger(__name__)


class KeyCap(QLabel):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(36)
        self.setMinimumWidth(42)
        self.setStyleSheet(
            f"""
            QLabel {{
                background: rgba(255, 255, 255, 235);
                color: {theme.SEA_DEEP};
                border: 1px solid {theme.SKY_LIGHT};
                border-bottom: 2px solid {theme.SKY};
                border-radius: 9px;
                padding: 0 10px;
                font-size: 13px;
                font-weight: 600;
            }}
            """
        )


class WelcomeWindow(CardWindow):
    capture_requested = Signal()
    settings_requested = Signal()

    def __init__(self, hotkey: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, always_on_top=True, tool_window=True)
        self.setWindowTitle("泉译 · 使用说明")
        self.setFixedWidth(648)
        self._build_ui(hotkey)
        self.adjustSize()
        self._center()

    def _build_ui(self, hotkey: str) -> None:
        root = QVBoxLayout(self.card)
        root.setContentsMargins(30, 24, 30, 24)
        root.setSpacing(17)

        top = QHBoxLayout()
        top.setSpacing(15)
        logo = QLabel()
        logo.setPixmap(icons.app_logo_pixmap(58))
        logo.setFixedSize(58, 58)
        top.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(3)
        top.addLayout(titles)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title = make_label("泉译", color=theme.SEA_DEEP, size=24, weight=700)
        title_row.addWidget(title)
        badge = make_label("截图翻译", size=10, color=theme.SEA)
        badge.setStyleSheet(
            f"background: rgba(224, 242, 254, 220); color: {theme.SEA};"
            f" border: 1px solid {theme.SKY_LIGHT}; border-radius: 8px;"
            " padding: 3px 8px;"
        )
        title_row.addWidget(badge)
        title_row.addStretch(1)
        titles.addLayout(title_row)
        subtitle = make_label("选中文字，立刻翻译", color=theme.MUTED, size=11)
        titles.addWidget(subtitle)
        top.addStretch(1)
        close = SmoothButton(hover_alpha=30, hover_radius=7.0)
        close.setObjectName("iconButton")
        close.setIcon(icons.make_icon("close", theme.SEA))
        close.setIconSize(QSize(16, 16))
        close.setFixedSize(30, 30)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.close)
        top.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(top)

        hotkey_card = QFrame()
        hotkey_card.setObjectName("hotkeyCard")
        hotkey_layout = QVBoxLayout(hotkey_card)
        hotkey_layout.setContentsMargins(18, 14, 18, 15)
        hotkey_layout.setSpacing(9)
        hotkey_layout.addWidget(
            make_label("随时唤起截图翻译", color=theme.SEA, size=10, weight=600)
        )
        caps = QHBoxLayout()
        caps.setSpacing(6)
        parts = [part.strip() for part in hotkey.split("+") if part.strip()]
        for index, part in enumerate(parts):
            caps.addWidget(KeyCap(part))
            if index < len(parts) - 1:
                plus = QLabel("+")
                plus.setAlignment(Qt.AlignmentFlag.AlignCenter)
                plus.setStyleSheet(f"color: {theme.SEA}; font-size: 13px;")
                plus.setFixedWidth(11)
                caps.addWidget(plus)
        caps.addSpacing(11)
        caps.addWidget(
            make_label("在任意窗口按下即可", color=theme.MUTED, size=10)
        )
        caps.addStretch(1)
        hotkey_layout.addLayout(caps)
        root.addWidget(hotkey_card)

        features = [
            (
                "rectangle",
                "四种选取方式",
                "矩形、窗口、全屏、多边形，像系统截图一样顺手",
                theme.SKY,
            ),
            (
                "translate",
                "常用语言翻译",
                "高精度 OCR 识别，在线翻译 16 种常用语言",
                theme.LAKE,
            ),
            (
                "copy",
                "结果与语音",
                "一键复制译文，也可以用语音输入发起翻译",
                theme.SEA,
            ),
        ]
        for icon_name, title_text, desc, color in features:
            row = QHBoxLayout()
            row.setSpacing(12)
            icon_box = QLabel()
            icon_box.setFixedSize(36, 36)
            icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_box.setPixmap(
                icons.make_icon(icon_name, color).pixmap(21, 21)
            )
            icon_box.setStyleSheet(
                "QLabel { background: rgba(224, 242, 254, 190);"
                f" border: 1px solid {theme.SKY_LIGHT}; border-radius: 11px; }}"
            )
            row.addWidget(icon_box, 0, Qt.AlignmentFlag.AlignTop)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            texts.addWidget(
                make_label(title_text, color=theme.SEA_DEEP, size=12, weight=600)
            )
            texts.addWidget(make_label(desc, color=theme.MUTED, size=10, wrap=True))
            row.addLayout(texts, 1)
            root.addLayout(row)

        root.addSpacing(2)
        footer = QHBoxLayout()
        footer.setSpacing(8)
        tip = make_label(
            "Esc 取消截图 · 泉译常驻系统托盘",
            object_name="metaLabel",
            size=10,
        )
        footer.addWidget(tip)
        footer.addStretch(1)
        later = SmoothButton("以后再说", hover_alpha=26)
        later.setObjectName("ghostButton")
        later.setCursor(Qt.CursorShape.PointingHandCursor)
        later.clicked.connect(self.close)
        footer.addWidget(later)
        settings = SmoothButton("打开设置", hover_alpha=26)
        settings.setObjectName("ghostButton")
        settings.setCursor(Qt.CursorShape.PointingHandCursor)
        settings.clicked.connect(self._on_settings)
        footer.addWidget(settings)
        start = SmoothButton("开始截图", hover_alpha=26, hover_tint="#FFFFFF")
        start.setObjectName("primaryButton")
        start.setCursor(Qt.CursorShape.PointingHandCursor)
        start.clicked.connect(self._on_capture)
        footer.addWidget(start)
        root.addLayout(footer)

    def _on_capture(self) -> None:
        self.close()
        self.capture_requested.emit()

    def _on_settings(self) -> None:
        self.close()
        self.settings_requested.emit()

    def _center(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        self.move(
            available.center().x() - self.width() // 2,
            available.center().y() - self.height() // 2,
        )
