from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

from .paths import icon_path, resource_path


def _canvas(size: int = 64) -> tuple[QPixmap, QPainter]:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    return pixmap, painter


def _pen(color: str, width: float = 4.0) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def make_icon(kind: str, color: str = "#E9EBF0", size: int = 64) -> QIcon:
    pixmap, p = _canvas(size)
    scale = size / 64.0
    p.scale(scale, scale)
    p.setPen(_pen(color, 4.2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if kind == "rectangle":
        pen = _pen(color, 4.2)
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setDashPattern([3.0, 2.2])
        p.setPen(pen)
        p.drawRoundedRect(QRectF(12, 14, 40, 36), 5, 5)
        p.setPen(_pen(color, 4.8))
        for x1, y1, dx, dy in [
            (11, 11, 12, 0),
            (11, 11, 0, 12),
            (53, 11, -12, 0),
            (53, 11, 0, 12),
            (11, 53, 12, 0),
            (11, 53, 0, -12),
            (53, 53, -12, 0),
            (53, 53, 0, -12),
        ]:
            p.drawLine(QPointF(x1, y1), QPointF(x1 + dx, y1 + dy))
    elif kind == "window":
        p.drawRoundedRect(QRectF(12, 13, 40, 38), 6, 6)
        p.drawLine(QPointF(12, 26), QPointF(52, 26))
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        for cx in (19, 25.5):
            p.drawEllipse(QPointF(cx, 20), 1.8, 1.8)
    elif kind == "fullscreen":
        for x1, y1, dx, dy in [
            (12, 12, 15, 0),
            (12, 12, 0, 15),
            (52, 12, -15, 0),
            (52, 12, 0, 15),
            (12, 52, 15, 0),
            (12, 52, 0, -15),
            (52, 52, -15, 0),
            (52, 52, 0, -15),
        ]:
            p.drawLine(QPointF(x1, y1), QPointF(x1 + dx, y1 + dy))
        p.setPen(_pen(color, 2.2))
        p.drawRoundedRect(QRectF(24, 24, 16, 16), 3, 3)
    elif kind == "polygon":
        points = [QPointF(32, 10), QPointF(53, 25), QPointF(45, 50), QPointF(17, 51), QPointF(11, 26)]
        p.drawPolygon(QPolygonF(points))
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        for point in points:
            p.drawEllipse(point, 2.4, 2.4)
    elif kind == "close":
        p.drawLine(QPointF(20, 20), QPointF(44, 44))
        p.drawLine(QPointF(44, 20), QPointF(20, 44))
    elif kind == "copy":
        p.setPen(_pen(color, 3.4))
        p.drawRoundedRect(QRectF(21, 12, 27, 31), 4, 4)
        p.drawRoundedRect(QRectF(12, 22, 27, 31), 4, 4)
    elif kind == "mic":
        p.drawRoundedRect(QRectF(24, 10, 16, 28), 8, 8)
        p.drawArc(QRectF(18, 25, 28, 23), 180 * 16, 180 * 16)
        p.drawLine(QPointF(32, 48), QPointF(32, 54))
        p.drawLine(QPointF(23, 54), QPointF(41, 54))
    elif kind == "speaker":
        path = QPainterPath()
        path.moveTo(12, 26)
        path.lineTo(20, 26)
        path.lineTo(31, 16)
        path.lineTo(31, 48)
        path.lineTo(20, 38)
        path.lineTo(12, 38)
        path.closeSubpath()
        p.drawPath(path)
        p.setPen(_pen(color, 3.4))
        p.drawArc(QRectF(31, 19, 20, 26), -60 * 16, 120 * 16)
        p.drawArc(QRectF(34, 13, 26, 38), -60 * 16, 120 * 16)
    elif kind == "stop":
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(20, 20, 24, 24), 5, 5)
    elif kind == "settings":
        p.translate(32, 32)
        p.setPen(_pen(color, 3.4))
        p.drawEllipse(QPointF(0, 0), 16.5, 16.5)
        p.drawEllipse(QPointF(0, 0), 6, 6)
        p.setPen(_pen(color, 4.8))
        for index in range(8):
            angle = index * 45
            p.save()
            p.rotate(angle)
            p.drawLine(QPointF(0, -19), QPointF(0, -25))
            p.restore()
    elif kind == "refresh":
        p.drawArc(QRectF(13, 13, 38, 38), 35 * 16, 285 * 16)
        path = QPainterPath()
        path.moveTo(49, 13)
        path.lineTo(51, 27)
        path.lineTo(37, 24)
        path.closeSubpath()
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)
    elif kind == "camera":
        p.drawRoundedRect(QRectF(9, 18, 46, 32), 7, 7)
        path = QPainterPath()
        path.moveTo(21, 18)
        path.lineTo(25, 11)
        path.lineTo(39, 11)
        path.lineTo(43, 18)
        p.drawPath(path)
        p.drawEllipse(QPointF(32, 34), 10, 10)
    elif kind == "arrow-right":
        p.drawLine(QPointF(14, 32), QPointF(48, 32))
        p.drawLine(QPointF(36, 20), QPointF(49, 32))
        p.drawLine(QPointF(36, 44), QPointF(49, 32))
    elif kind == "chevron-down":
        p.drawLine(QPointF(19, 26), QPointF(32, 39))
        p.drawLine(QPointF(45, 26), QPointF(32, 39))
    elif kind == "check":
        p.setPen(_pen(color, 4.6))
        p.drawLine(QPointF(14, 33), QPointF(27, 46))
        p.drawLine(QPointF(27, 46), QPointF(51, 18))
    elif kind == "help":
        p.setPen(_pen(color, 4.0))
        p.drawEllipse(QRectF(12, 12, 40, 40))
        font = QFont("Segoe UI Variable Text")
        font.setPixelSize(30)
        font.setBold(True)
        p.setFont(font)
        p.drawText(QRectF(12, 8, 40, 40), Qt.AlignmentFlag.AlignCenter, "?")
    elif kind == "translate":
        p.setPen(_pen(color, 3.2))
        p.drawLine(QPointF(16, 15), QPointF(31, 15))
        p.drawLine(QPointF(23, 11), QPointF(23, 16))
        p.drawArc(QRectF(14, 15, 20, 18), 210 * 16, 240 * 16)
        p.drawLine(QPointF(17, 27), QPointF(29, 27))
        p.drawLine(QPointF(40, 49), QPointF(52, 19))
        p.drawLine(QPointF(40, 19), QPointF(52, 49))
        p.drawLine(QPointF(43, 40), QPointF(49, 40))
    elif kind == "image":
        p.drawRoundedRect(QRectF(11, 15, 42, 34), 5, 5)
        p.drawEllipse(QPointF(23, 26), 3, 3)
        path = QPainterPath()
        path.moveTo(14, 44)
        path.lineTo(26, 32)
        path.lineTo(35, 40)
        path.lineTo(42, 34)
        path.lineTo(50, 44)
        p.drawPath(path)
    elif kind == "sparkle":
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        path = QPainterPath()
        path.moveTo(32, 8)
        path.quadTo(37, 27, 56, 32)
        path.quadTo(37, 37, 32, 56)
        path.quadTo(27, 37, 8, 32)
        path.quadTo(27, 27, 32, 8)
        p.drawPath(path)
    else:
        p.drawEllipse(QRectF(14, 14, 36, 36))
    p.end()
    return QIcon(pixmap)


def app_logo_pixmap(logical_size: int) -> QPixmap:
    """Load the production 泉 icon at crisp high-DPI resolution."""
    dpr = 1.0
    try:
        instance = QGuiApplication.instance()
        if instance is not None:
            screen = instance.primaryScreen()
            if screen is not None:
                dpr = max(1.0, screen.devicePixelRatio())
    except Exception:
        dpr = 1.0
    pixels = max(1, int(round(logical_size * dpr)))
    # Prefer the lossless PNG master. QPixmap may pick a tiny 16 px frame from
    # a multi-size ICO, which looks blurry in the header.
    logo_file = resource_path("assets/icon.png")
    if not logo_file.exists():
        logo_file = icon_path()
    pixmap = QPixmap(str(logo_file))
    if pixmap.isNull():
        pixmap = make_app_pixmap(pixels)
    else:
        pixmap = pixmap.scaled(
            pixels,
            pixels,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def make_app_pixmap(size: int = 256) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    p.scale(size / 256.0, size / 256.0)
    gradient = QLinearGradient(0, 0, 256, 256)
    gradient.setColorAt(0.0, QColor("#2F6BFF"))
    gradient.setColorAt(0.55, QColor("#1D8BFF"))
    gradient.setColorAt(1.0, QColor("#16C6E8"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient)
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 54, 54)
    # crop corner marks
    pen = QPen(QColor(255, 255, 255, 220))
    pen.setWidthF(13)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for x, y, dx, dy in [
        (66, 62, 42, 0),
        (66, 62, 0, 42),
        (190, 62, -42, 0),
        (190, 62, 0, 42),
        (66, 196, 42, 0),
        (66, 196, 0, -42),
        (190, 196, -42, 0),
        (190, 196, 0, -42),
    ]:
        p.drawLine(QPointF(x, y), QPointF(x + dx, y + dy))
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(92)
    font.setWeight(QFont.Weight.Bold)
    p.setFont(font)
    p.setPen(QColor(255, 255, 255))
    p.drawText(QRectF(58, 66, 140, 128), Qt.AlignmentFlag.AlignCenter, "译")
    p.end()
    return pixmap


def make_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_app_pixmap(size))
    return icon
