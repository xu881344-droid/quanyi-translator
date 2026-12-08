from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QScreen,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme


class CardSurface(QFrame):
    """Rounded frost-white card with very subtle water-ripple arcs."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = 20.0
        path = QPainterPath()
        path.addRoundedRect(bounds, radius, radius)
        painter.setClipPath(path)
        gradient = QLinearGradient(0, 0, bounds.width(), bounds.height())
        gradient.setColorAt(0.0, QColor("#FFFFFF"))
        gradient.setColorAt(0.5, QColor("#F7FDFF"))
        gradient.setColorAt(1.0, QColor("#E1F4FF"))
        painter.fillPath(path, gradient)

        # Signature water ripple arcs, echoing the app icon.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        ripples = [
            ((bounds.width() * 1.02, bounds.height() * 0.04), (90, 175, 260, 345), 26),
            ((bounds.width() * -0.02, bounds.height() * 0.99), (75, 145, 215), 22),
        ]
        for (cx, cy), radii, base_alpha in ripples:
            for index, r in enumerate(radii):
                color = QColor(56, 189, 248, max(6, base_alpha - index * 5))
                painter.setPen(QPen(color, 1.1))
                painter.drawEllipse(
                    QRectF(cx - r, cy - r * 0.78, r * 2, r * 1.56)
                )
        # a few bright bubbles
        for cx, cy, r, alpha in [
            (bounds.width() * 0.92, bounds.height() * 0.10, 4.0, 65),
            (bounds.width() * 0.88, bounds.height() * 0.17, 2.2, 55),
            (bounds.width() * 0.08, bounds.height() * 0.88, 3.0, 48),
        ]:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, alpha))
            painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(theme.BORDER), 1.0))
        painter.drawRoundedRect(bounds, radius, radius)
        painter.end()


class _SmoothHoverMixin:
    """Animated, soft hover tint shared by the custom buttons.

    Qt style sheets do not support transitions, so the hover feedback is
    painted on top of the button after the normal paint pass.  Keeping it as a
    low-alpha overlay preserves the text, icon and platform rendering while
    making the transition noticeably smoother than an instant style change.
    """

    _hover_alpha = 24
    _hover_radius = 8.0
    _hover_tint = theme.SKY

    def _init_hover_animation(
        self, alpha: int, radius: float, tint: str = theme.SKY
    ) -> None:
        self._hover_alpha = alpha
        self._hover_radius = radius
        self._hover_tint = tint
        self._hover_progress = 0.0
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_animation)

    def _on_hover_animation(self, value) -> None:
        try:
            self._hover_progress = float(value)
        except (TypeError, ValueError):
            return
        self.update()

    def _animate_hover(self, target: float) -> None:
        if not self.isEnabled():
            target = 0.0
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_progress)
        self._hover_anim.setEndValue(target)
        self._hover_anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def _paint_smooth_hover(self) -> None:
        if self._hover_progress <= 0.001:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        alpha = max(0, min(255, int(self._hover_alpha * self._hover_progress)))
        if alpha <= 0:
            painter.end()
            return
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        color = QColor(self._hover_tint)
        color.setAlpha(alpha)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(rect, self._hover_radius, self._hover_radius)
        painter.end()


class SmoothButton(_SmoothHoverMixin, QPushButton):
    def __init__(
        self,
        *args,
        hover_alpha: int = 24,
        hover_radius: float = 8.0,
        hover_tint: str = theme.SKY,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._init_hover_animation(hover_alpha, hover_radius, hover_tint)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        self._paint_smooth_hover()


class SmoothToolButton(_SmoothHoverMixin, QToolButton):
    def __init__(
        self,
        *args,
        hover_alpha: int = 30,
        hover_radius: float = 9.0,
        hover_tint: str = "#FFFFFF",
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._init_hover_animation(hover_alpha, hover_radius, hover_tint)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        self._paint_smooth_hover()


class Spinner(QWidget):
    def __init__(self, parent: QWidget | None = None, size: int = 18) -> None:
        super().__init__(parent)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._color = QColor(theme.ACCENT)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def start(self) -> None:
        self.show()
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    def _tick(self) -> None:
        self._angle = (self._angle + 9) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        margin = 2.5
        rect = QRectF(margin, margin, self.width() - 2 * margin, self.height() - 2 * margin)
        pen = QPen(QColor(14, 165, 233, 38))
        pen.setWidthF(2.4)
        p.setPen(pen)
        p.drawArc(rect, 0, 360 * 16)
        pen.setColor(self._color)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, (90 - self._angle) * 16, 110 * 16)


class DragBar(QWidget):
    dragged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._drag_origin: QPoint | None = None
        self._window_origin: QPoint | None = None
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint()
            self._window_origin = self.window().frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if (
            self._drag_origin is not None
            and self._window_origin is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            delta = event.globalPosition().toPoint() - self._drag_origin
            self.window().move(self._window_origin + delta)
            self.dragged.emit()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_origin = None
        self._window_origin = None
        super().mouseReleaseEvent(event)


class CardWindow(QWidget):
    """Frameless top-level window with a rounded card and a soft shadow."""

    closed = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        always_on_top: bool = True,
        tool_window: bool = True,
    ) -> None:
        super().__init__(parent)
        flags = Qt.WindowType.FramelessWindowHint
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if tool_window:
            flags |= Qt.WindowType.Tool
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.outer_layout = QVBoxLayout(self)
        self.outer_layout.setContentsMargins(26, 24, 26, 30)
        self.outer_layout.setSpacing(0)
        self.card = CardSurface(self)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(3, 105, 161, 85))
        self.card.setGraphicsEffect(shadow)
        self.outer_layout.addWidget(self.card)
        self._fade: QPropertyAnimation | None = None
        self._closed_by_user = False

    def show_fade(self) -> None:
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(90)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.start()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._closed_by_user = True
        super().closeEvent(event)
        self.closed.emit()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    def clamp_to_screen(self, screen: QScreen | None = None) -> None:
        screen = screen or self.screen()
        if screen is None:
            return
        available = screen.availableGeometry()
        geo = self.frameGeometry()
        margin = 10
        x = geo.x()
        y = geo.y()
        if geo.right() > available.right() - margin:
            x = available.right() - margin - geo.width() + 1
        if geo.left() < available.left() + margin:
            x = available.left() + margin
        if geo.bottom() > available.bottom() - margin:
            y = available.bottom() - margin - geo.height() + 1
        if geo.top() < available.top() + margin:
            y = available.top() + margin
        if x != geo.x() or y != geo.y():
            self.move(x, y)


def add_shadow(widget: QWidget, blur: int = 28, y: int = 6, alpha: int = 120) -> None:
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, y)
    shadow.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(shadow)


def make_button(
    text: str,
    *,
    icon=None,
    object_name: str | None = None,
    tooltip: str = "",
    fixed_height: int | None = None,
) -> QPushButton:
    button = QPushButton(text)
    if icon is not None:
        button.setIcon(icon)
        button.setIconSize(button.iconSize().expandedTo(button.iconSize()))
    if object_name:
        button.setObjectName(object_name)
    if tooltip:
        button.setToolTip(tooltip)
    if fixed_height:
        button.setFixedHeight(fixed_height)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def make_label(
    text: str = "",
    *,
    object_name: str = "",
    wrap: bool = False,
    selectable: bool = False,
    size: int | None = None,
    color: str | None = None,
    weight: int | None = None,
) -> QLabel:
    label = QLabel(text)
    label.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
        if selectable
        else Qt.TextInteractionFlag.NoTextInteraction
    )
    label.setWordWrap(wrap)
    if object_name:
        label.setObjectName(object_name)
    if color or size or weight:
        styles = []
        if color:
            styles.append(f"color: {color};")
        if size:
            styles.append(f"font-size: {size}px;")
        if weight:
            styles.append(f"font-weight: {weight};")
        label.setStyleSheet("".join(styles))
    return label


def hline(color: str = theme.BORDER) -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {color}; border: none;")
    return line


def row(*items, spacing: int = 8, margins: tuple[int, int, int, int] = (0, 0, 0, 0)) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch(1)
        elif isinstance(item, int):
            layout.addSpacing(item)
        elif isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return layout
