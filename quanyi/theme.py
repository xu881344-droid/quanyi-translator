from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

# 天蓝 / 海蓝 / 湖蓝
SKY = "#38BDF8"
SKY_LIGHT = "#BAE6FD"
SKY_SOFT = "#E0F2FE"
SEA = "#0369A1"
SEA_DEEP = "#075985"
LAKE = "#06B6D4"

BG = "#EAF8FF"
CARD = "#F8FDFF"
CARD_ALT = "#F0FAFF"
CARD_HOVER = "#E2F5FE"
BORDER = "#C8E8F7"
BORDER_LIGHT = "#93D5F0"
TEXT = "#0B2A43"
TEXT_SOFT = "#264F6B"
MUTED = "#61839A"
ACCENT = "#0EA5E9"
ACCENT_HOVER = "#38BDF8"
ACCENT_SOFT = "rgba(14, 165, 233, 0.12)"
DANGER = "#D9534F"
SUCCESS = "#0F9D8A"
WARNING = "#D58C1F"

CARD_GRADIENT = (
    "qlineargradient(x1:0, y1:0, x2:1, y2:1,"
    " stop:0 #FFFFFF, stop:0.48 #F7FDFF, stop:1 #DFF4FF)"
)
PRIMARY_GRADIENT = (
    "qlineargradient(x1:0, y1:0, x2:1, y2:0,"
    " stop:0 #38BDF8, stop:1 #06B6D4)"
)


def preferred_font_family() -> str:
    """Return the font the user is already using for the Windows UI."""
    try:
        system_font = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.GeneralFont
        )
        if system_font.family():
            return system_font.family()
    except Exception:
        pass
    app_font = QApplication.font()
    return app_font.family() or "Microsoft YaHei UI"


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    # Honour the current system UI font instead of imposing a custom typeface.
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    if not font.family():
        font = QFont(app.font())
    font.setPointSize(10)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    app.setFont(font)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(CARD))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(CARD_ALT))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(SEA_DEEP))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.Link, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(SKY))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#9AB4C4"))
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#9AB4C4")
    )
    app.setPalette(palette)
    app.setStyleSheet(APP_QSS)


APP_QSS = f"""
* {{
    outline: none;
}}
QWidget {{
    color: {TEXT};
}}
QToolTip {{
    background: #FFFFFF;
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 7px;
    padding: 6px 9px;
}}
QLabel {{
    background: transparent;
    color: {TEXT};
}}
QLabel#muted, QLabel#metaLabel {{
    color: {MUTED};
}}
QLabel#sectionLabel {{
    color: {SEA};
    font-size: 11px;
    font-weight: 600;
}}
QLabel#titleLabel {{
    color: {SEA_DEEP};
    font-size: 15px;
    font-weight: 600;
}}
QLabel#bigTitle {{
    color: {SEA_DEEP};
    font-size: 22px;
    font-weight: 700;
}}
QPushButton {{
    background: rgba(255, 255, 255, 200);
    color: {SEA_DEEP};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px 14px;
    font-size: 12px;
}}
QPushButton:pressed {{
    background: {CARD_HOVER};
}}
QPushButton:disabled {{
    color: #A8BFCD;
    background: rgba(243, 250, 254, 170);
    border-color: #DCEFF9;
}}
QPushButton#primaryButton {{
    background: {PRIMARY_GRADIENT};
    border: 1px solid rgba(14, 165, 233, 80);
    color: white;
    font-weight: 600;
    padding: 9px 18px;
}}
QPushButton#primaryButton:disabled {{
    background: #C9E8F5;
    border-color: #C9E8F5;
    color: #FFFFFF;
}}
QPushButton#ghostButton {{
    background: transparent;
    border: 1px solid transparent;
    color: {MUTED};
    padding: 7px 11px;
}}
QPushButton#dangerButton {{
    background: rgba(217, 83, 79, 0.08);
    border-color: rgba(217, 83, 79, 0.20);
    color: {DANGER};
}}
QPushButton#iconButton {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 5px;
}}
QLineEdit {{
    background: #FFFFFF;
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 8px 11px;
    selection-background-color: {SKY};
    selection-color: white;
}}
QLineEdit:focus {{
    border-color: {SKY};
}}
QLineEdit:disabled {{
    color: {MUTED};
    background: #F2FAFE;
}}
QTextBrowser {{
    background: transparent;
    border: none;
    color: {TEXT};
    selection-background-color: {SKY};
    selection-color: white;
}}
QComboBox {{
    background: #FFFFFF;
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 6px 28px 6px 11px;
    min-height: 22px;
    font-size: 12px;
}}
QComboBox:focus {{
    border-color: {SKY};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 25px;
    border: none;
}}
QComboBox QAbstractItemView {{
    background: #FFFFFF;
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 9px;
    padding: 5px;
    selection-background-color: {SKY_SOFT};
    selection-color: {SEA_DEEP};
    outline: 0;
}}
QComboBox QAbstractItemView::item {{
    min-height: 27px;
    padding: 2px 9px;
    border-radius: 6px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {SKY_LIGHT};
    min-height: 28px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {SKY};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
}}
QScrollBar::handle:horizontal {{
    background: {SKY_LIGHT};
    min-width: 28px;
    border-radius: 4px;
}}
QCheckBox {{
    color: {TEXT_SOFT};
    spacing: 8px;
    font-size: 12px;
}}
QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1px solid {BORDER_LIGHT};
    background: #FFFFFF;
}}
QCheckBox::indicator:checked {{
    background: {SKY};
    border-color: {SKY};
}}
QMenu {{
    background: #FFFFFF;
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 10px;
    padding: 7px;
}}
QMenu::item {{
    padding: 8px 28px 8px 13px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background: {SKY_SOFT};
    color: {SEA_DEEP};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 5px 8px;
}}
QProgressBar {{
    background: {CARD_ALT};
    border: none;
    border-radius: 3px;
    height: 4px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {SKY};
    border-radius: 3px;
}}
QFrame#languageBar {{
    background: rgba(255, 255, 255, 170);
    border: 1px solid {BORDER};
    border-radius: 13px;
}}
QFrame#sourceCard {{
    background: rgba(255, 255, 255, 185);
    border: 1px solid #D7EEF9;
    border-radius: 14px;
}}
QFrame#translationCard {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #F1FBFF, stop:1 #E2F6FF);
    border: 1px solid {SKY_LIGHT};
    border-left: 3px solid {SKY};
    border-radius: 14px;
}}
QFrame#statusChip {{
    background: rgba(224, 242, 254, 210);
    border: 1px solid {SKY_LIGHT};
    border-radius: 11px;
}}
QFrame#sectionFrame {{
    background: rgba(255, 255, 255, 175);
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#hotkeyCard {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #F0FAFF, stop:1 #DDF3FF);
    border: 1px solid {SKY_LIGHT};
    border-radius: 14px;
}}
QFrame#errorFrame {{
    background: rgba(217, 83, 79, 0.07);
    border: 1px solid rgba(217, 83, 79, 0.24);
    border-radius: 10px;
}}
QFrame#accentBadge {{
    background: {PRIMARY_GRADIENT};
    border-radius: 7px;
}}
"""
