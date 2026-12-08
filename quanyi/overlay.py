from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QScreen,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QWidget,
)

from . import icons, theme, win32
from .widgets import SmoothToolButton

log = logging.getLogger(__name__)

PAD_PHYSICAL = 14
MIN_SELECTION = 8


@dataclass(slots=True)
class ScreenCapture:
    screen: QScreen
    monitor: win32.Monitor
    image: QImage

    @property
    def geometry(self) -> QRect:
        return self.screen.geometry()

    @property
    def scale_x(self) -> float:
        return self.monitor.width / max(1, self.geometry.width())

    @property
    def scale_y(self) -> float:
        return self.monitor.height / max(1, self.geometry.height())


@dataclass(slots=True)
class CaptureSelection:
    image: QImage
    polygon: list[QPointF] | None
    mode: str
    screen_geometry: QRect
    anchor_rect: QRectF
    title: str = ""
    screen_name: str = ""


def capture_screens() -> list[ScreenCapture]:
    monitors = win32.monitor_list()
    screens = list(QGuiApplication.screens())
    by_device = {monitor.device.lower(): monitor for monitor in monitors}
    matched: list[tuple[object, win32.Monitor]] = []
    used: set[int] = set()
    for screen in screens:
        name = str(screen.name()).lower()
        monitor = by_device.get(name)
        if monitor is not None and id(monitor) not in used:
            matched.append((screen, monitor))
            used.add(id(monitor))
    unmatched_screens = [s for s in screens if all(s is not pair[0] for pair in matched)]
    unmatched_monitors = [m for m in monitors if id(m) not in used]
    for screen, monitor in zip(unmatched_screens, unmatched_monitors):
        matched.append((screen, monitor))

    captures: list[ScreenCapture] = []
    for screen, monitor in matched:
        try:
            image = win32.capture_rect(monitor.x, monitor.y, monitor.width, monitor.height)
        except Exception:
            log.exception("failed to capture monitor %s", monitor.device)
            continue
        captures.append(ScreenCapture(screen=screen, monitor=monitor, image=image))
    if not captures:
        raise win32.CaptureError("无法抓取屏幕画面")
    captures.sort(key=lambda c: (not c.monitor.primary, c.monitor.x, c.monitor.y))
    return captures


_MODE_LABELS = {
    "rect": "矩形",
    "window": "窗口",
    "full": "全屏",
    "polygon": "多边形",
}

_MODE_ICONS = {
    "rect": "rectangle",
    "window": "window",
    "full": "fullscreen",
    "polygon": "polygon",
}

_MODE_TOOLTIPS = {
    "rect": "矩形选择 (R)",
    "window": "选择窗口 (W)",
    "full": "当前屏幕全屏 (F)",
    "polygon": "多边形选择 (P)",
}


class CaptureToolbar(QWidget):
    def __init__(self, parent: "ScreenOverlay", session: "CaptureSession") -> None:
        super().__init__(parent)
        self._session = session
        self._buttons: dict[str, QToolButton] = {}
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setFixedHeight(66)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for mode in ("rect", "window", "full", "polygon"):
            button = SmoothToolButton(self, hover_alpha=34, hover_radius=9.0)
            button.setObjectName("modeButton")
            button.setText(_MODE_LABELS[mode])
            button.setIcon(icons.make_icon(_MODE_ICONS[mode], "#E0F2FE"))
            button.setIconSize(QSize(21, 21))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedSize(64, 48)
            button.setToolTip(_MODE_TOOLTIPS[mode])
            button.clicked.connect(lambda _checked=False, m=mode: self._session.set_mode(m))
            group.addButton(button)
            layout.addWidget(button)
            self._buttons[mode] = button
        line = QFrame(self)
        line.setFixedSize(1, 28)
        line.setStyleSheet("background: rgba(255,255,255,22); border: none;")
        layout.addSpacing(4)
        layout.addWidget(line)
        layout.addSpacing(4)
        close = SmoothToolButton(self, hover_alpha=42, hover_radius=9.0)
        close.setObjectName("closeButton")
        close.setIcon(icons.make_icon("close", "#E0F2FE"))
        close.setIconSize(QSize(19, 19))
        close.setToolTip("取消截图 (Esc)")
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setFixedSize(40, 48)
        close.clicked.connect(self._session.cancel)
        layout.addWidget(close)
        self.setStyleSheet(
            f"""
            QToolButton#modeButton {{
                color: #C4E8FA;
                background: transparent;
                border: none;
                border-radius: 9px;
                font-size: 10px;
                padding: 3px 2px 2px 2px;
            }}
            QToolButton#modeButton:checked {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #38BDF8, stop:1 #06B6D4);
                color: white;
            }}
            QToolButton#closeButton {{
                background: transparent;
                border: none;
                border-radius: 9px;
            }}
            """
        )
        self.adjustSize()
        self.setFixedWidth(self.sizeHint().width())

    def set_mode(self, mode: str) -> None:
        button = self._buttons.get(mode)
        if button is not None:
            button.setChecked(True)

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.0, QColor(8, 51, 77, 246))
        gradient.setColorAt(1.0, QColor(5, 37, 59, 246))
        p.setPen(QPen(QColor(125, 211, 252, 80), 1))
        p.setBrush(gradient)
        p.drawRoundedRect(rect, 15, 15)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        event.accept()


class ScreenOverlay(QWidget):
    def __init__(self, capture: ScreenCapture, session: "CaptureSession") -> None:
        super().__init__(None)
        self.capture = capture
        self.session = session
        self.mode = "rect"
        self.is_active_overlay = False
        self._origin: QPointF | None = None
        self._cursor = QPointF(0, 0)
        self._dragging = False
        self._selection: QRectF | None = None
        self._polygon: list[QPointF] = []
        self._polygon_active = False
        self._hover_window: win32.WindowInfo | None = None
        self._hover_local_rect: QRectF | None = None
        self._hover_display_rect: QRectF | None = None
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(130)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_rect_animation)
        self._background: QPixmap | None = None
        self._background_dim: QPixmap | None = None
        self._paint_scale = 1.0
        self._toolbar = CaptureToolbar(self, session)
        self._hint = QLabel(self)
        self._hint.setObjectName("captureHint")
        self._hint.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._hint.setStyleSheet(
            f"""
            QLabel#captureHint {{
                background: rgba(6, 44, 67, 228);
                color: #DDF4FF;
                border: 1px solid rgba(125, 211, 252, 68);
                border-radius: 9px;
                padding: 7px 12px;
                font-size: 11px;
            }}
            """
        )
        self._toolbar.hide()
        self._hint.hide()
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setGeometry(capture.geometry)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setWindowTitle("泉译截图")
        self._update_hint()

    # ---------- display preparation ----------

    def _ensure_backgrounds(self) -> None:
        width = max(1, self.width())
        height = max(1, self.height())
        dpr = max(1.0, self.devicePixelRatioF())
        pixel_width = max(1, round(width * dpr))
        pixel_height = max(1, round(height * dpr))
        if (
            self._background is not None
            and self._background.width() == pixel_width
            and self._background.height() == pixel_height
        ):
            return
        source = QPixmap.fromImage(self.capture.image)
        scaled = source.scaled(
            pixel_width,
            pixel_height,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(dpr)
        self._paint_scale = pixel_width / max(1, self.capture.image.width())
        dim = QPixmap(scaled.size())
        dim.setDevicePixelRatio(dpr)
        dim.fill(QColor(4, 30, 50, 132))
        painter = QPainter(dim)
        painter.drawPixmap(0, 0, scaled)
        painter.fillRect(dim.rect(), QColor(4, 30, 50, 132))
        painter.end()
        self._background = scaled
        self._background_dim = dim

    def showEvent(self, event) -> None:  # noqa: N802
        self._ensure_backgrounds()
        super().showEvent(event)

    def _layout_children(self) -> None:
        self._toolbar.move(
            max(12, (self.width() - self._toolbar.width()) // 2),
            18,
        )
        self._position_hint()
        self._toolbar.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._layout_children()
        super().resizeEvent(event)

    def _position_hint(self) -> None:
        self._hint.adjustSize()
        available = self.capture.screen.availableGeometry()
        overlay_origin = self.capture.geometry.topLeft()
        usable_bottom = available.bottom() - overlay_origin.y()
        bottom_margin = 24
        y = self.height() - self._hint.height() - bottom_margin
        y = min(y, usable_bottom - self._hint.height() - 16)
        self._hint.move(
            max(12, (self.width() - self._hint.width()) // 2),
            max(12, y),
        )

    def _update_hint(self) -> None:
        if not self.is_active_overlay:
            self._hint.hide()
            return
        if self.mode == "rect":
            text = "拖动框选要翻译的文字　·　Enter 确认　·　Esc 取消"
        elif self.mode == "window":
            text = "移动鼠标选择窗口，单击截取　·　Esc 取消"
        elif self.mode == "full":
            text = "单击截取当前屏幕　·　Esc 取消"
        else:
            if self._polygon:
                text = "单击继续添加顶点　·　双击或 Enter 完成　·　Backspace 撤销　·　Esc 取消"
            else:
                text = "逐点单击绘制选区　·　双击或 Enter 完成　·　Esc 取消"
        self._hint.setText(text)
        self._position_hint()
        self._hint.show()
        self._hint.raise_()

    # ---------- activation ----------

    def _clear_hover_display(self) -> None:
        self._hover_anim.stop()
        self._hover_display_rect = None

    def _on_hover_rect_animation(self, value) -> None:
        self._hover_display_rect = QRectF(value)
        self.update()

    def _animate_hover_rect(self, target: QRectF | None) -> None:
        if target is None:
            self._clear_hover_display()
            self.update()
            return
        current = self._hover_display_rect
        if current is None:
            self._hover_display_rect = QRectF(target)
            self.update()
            return
        if (
            abs(current.x() - target.x()) < 0.5
            and abs(current.y() - target.y()) < 0.5
            and abs(current.width() - target.width()) < 0.5
            and abs(current.height() - target.height()) < 0.5
        ):
            return
        self._hover_anim.stop()
        self._hover_anim.setStartValue(QRectF(current))
        self._hover_anim.setEndValue(QRectF(target))
        self._hover_anim.start()

    def set_active_overlay(self, active: bool) -> None:
        self.is_active_overlay = active
        if not active:
            self._clear_hover_display()
        if active:
            self._toolbar.set_mode(self.mode)
            self._toolbar.show()
            self._toolbar.raise_()
            self._layout_children()
            self._update_hint()
            self.update()
        else:
            self._toolbar.hide()
            self._hint.hide()
            self.update()

    def request_keyboard_focus(self) -> None:
        try:
            self.show()
            self.raise_()
            self.activateWindow()
            self.setFocus(Qt.FocusReason.OtherFocusReason)
            focused = win32.force_foreground_window(int(self.winId()))
            if not focused:
                log.debug(
                    "overlay is not the foreground window (foreground=0x%X)",
                    win32.foreground_window(),
                )
        except Exception:
            log.debug("failed to focus overlay", exc_info=True)

    # ---------- mode state ----------

    def set_mode(self, mode: str) -> None:
        if mode not in _MODE_LABELS:
            return
        self.mode = mode
        self._origin = None
        self._dragging = False
        self._selection = None
        self._polygon = []
        self._polygon_active = False
        self._hover_window = None
        self._hover_local_rect = None
        self._clear_hover_display()
        if mode == "window":
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)
        self._toolbar.set_mode(mode)
        self._update_hint()
        self.update()

    def reset_mode_state(self) -> None:
        self.set_mode(self.mode)

    # ---------- coordinate helpers ----------

    def _clamp_point(self, point: QPointF) -> QPointF:
        return QPointF(
            min(max(point.x(), 0.0), float(self.width() - 1)),
            min(max(point.y(), 0.0), float(self.height() - 1)),
        )

    def _physical_point(self, local: QPointF) -> tuple[int, int]:
        return (
            self.capture.monitor.x + round(local.x() * self.capture.scale_x),
            self.capture.monitor.y + round(local.y() * self.capture.scale_y),
        )

    def _local_rect_from_physical(self, rect: tuple[int, int, int, int]) -> QRectF:
        x, y, w, h = rect
        sx = 1.0 / max(self.capture.scale_x, 1e-6)
        sy = 1.0 / max(self.capture.scale_y, 1e-6)
        return QRectF(
            (x - self.capture.monitor.x) * sx,
            (y - self.capture.monitor.y) * sy,
            w * sx,
            h * sy,
        )

    def _update_window_hover(self) -> None:
        if self.mode != "window" or not self.is_active_overlay:
            return
        point = self._physical_point(self._cursor)
        window = self.session.window_at(point[0], point[1])
        if window is self._hover_window:
            return
        self._hover_window = window
        self._hover_local_rect = None
        clamped = None
        if window is not None:
            local = self._local_rect_from_physical(window.rect)
            clipped = local.intersected(QRectF(self.rect()))
            if clipped.width() > 2 and clipped.height() > 2:
                self._hover_local_rect = clipped
                clamped = QRectF(clipped)
            else:
                self._hover_window = None
        self._animate_hover_rect(clamped)

    # ---------- selection finalization ----------

    def _make_crop(
        self,
        image_rect: QRect,
        polygon: list[QPointF] | None,
        mode: str,
        anchor_rect: QRectF,
        title: str = "",
    ) -> CaptureSelection | None:
        image_rect = image_rect.intersected(QRect(0, 0, self.capture.image.width(), self.capture.image.height()))
        if image_rect.width() < 4 or image_rect.height() < 4:
            return None
        cropped = self.capture.image.copy(image_rect)
        shifted_polygon = None
        if polygon:
            shifted_polygon = [
                QPointF(point.x() - image_rect.x(), point.y() - image_rect.y())
                for point in polygon
            ]
        return CaptureSelection(
            image=cropped,
            polygon=shifted_polygon,
            mode=mode,
            screen_geometry=self.capture.geometry,
            anchor_rect=anchor_rect,
            title=title,
            screen_name=str(self.capture.screen.name()),
        )

    def _finish_rect(self) -> None:
        if self._selection is None:
            return
        selection = self._selection.normalized()
        if selection.width() < MIN_SELECTION or selection.height() < MIN_SELECTION:
            self._selection = None
            self.update()
            return
        sx = self.capture.scale_x
        sy = self.capture.scale_y
        left = max(0, int(selection.left() * sx) - PAD_PHYSICAL)
        top = max(0, int(selection.top() * sy) - PAD_PHYSICAL)
        right = min(
            self.capture.image.width(),
            int(selection.right() * sx + 0.999) + PAD_PHYSICAL,
        )
        bottom = min(
            self.capture.image.height(),
            int(selection.bottom() * sy + 0.999) + PAD_PHYSICAL,
        )
        image_rect = QRect(left, top, right - left, bottom - top)
        global_anchor = QRectF(
            self.capture.geometry.x() + selection.x(),
            self.capture.geometry.y() + selection.y(),
            selection.width(),
            selection.height(),
        )
        result = self._make_crop(image_rect, None, "rect", global_anchor)
        if result is not None:
            self.session.finish(result)

    def _finish_window(self) -> None:
        if self._hover_window is None or self._hover_local_rect is None:
            log.info("window snip ignored: no hovered window at click point")
            return
        log.info(
            "window snip selected: %s (%d×%d)",
            self._hover_window.title[:80],
            self._hover_window.width,
            self._hover_window.height,
        )
        local = self._hover_local_rect
        x = max(0, int(local.left() * self.capture.scale_x))
        y = max(0, int(local.top() * self.capture.scale_y))
        right = min(
            self.capture.image.width(),
            int(local.right() * self.capture.scale_x + 0.999),
        )
        bottom = min(
            self.capture.image.height(),
            int(local.bottom() * self.capture.scale_y + 0.999),
        )
        image_rect = QRect(x, y, right - x, bottom - y)
        global_anchor = QRectF(
            self.capture.geometry.x() + local.x(),
            self.capture.geometry.y() + local.y(),
            local.width(),
            local.height(),
        )
        result = self._make_crop(
            image_rect, None, "window", global_anchor, self._hover_window.title
        )
        if result is not None:
            self.session.finish(result)

    def _finish_full(self) -> None:
        global_anchor = QRectF(self.capture.geometry)
        result = self._make_crop(
            QRect(0, 0, self.capture.image.width(), self.capture.image.height()),
            None,
            "full",
            global_anchor,
        )
        if result is not None:
            self.session.finish(result)

    def _finish_polygon(self) -> None:
        if len(self._polygon) < 3:
            return
        points = [self._clamp_point(point) for point in self._polygon]
        physical = [
            QPointF(point.x() * self.capture.scale_x, point.y() * self.capture.scale_y)
            for point in points
        ]
        xs = [point.x() for point in physical]
        ys = [point.y() for point in physical]
        left = max(0, int(min(xs)) - PAD_PHYSICAL)
        top = max(0, int(min(ys)) - PAD_PHYSICAL)
        right = min(self.capture.image.width(), int(max(xs) + 0.999) + PAD_PHYSICAL)
        bottom = min(self.capture.image.height(), int(max(ys) + 0.999) + PAD_PHYSICAL)
        if right - left < 4 or bottom - top < 4:
            return
        local_bounds = self._polygon_bounds()
        global_anchor = QRectF(
            self.capture.geometry.x() + local_bounds.left(),
            self.capture.geometry.y() + local_bounds.top(),
            local_bounds.width(),
            local_bounds.height(),
        )
        result = self._make_crop(
            QRect(left, top, right - left, bottom - top),
            physical,
            "polygon",
            global_anchor,
        )
        if result is not None:
            self.session.finish(result)

    def _polygon_bounds(self) -> QRectF:
        if not self._polygon:
            return QRectF()
        xs = [p.x() for p in self._polygon]
        ys = [p.y() for p in self._polygon]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    # ---------- painting ----------

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self._ensure_backgrounds()
        assert self._background is not None and self._background_dim is not None
        if self.mode == "full":
            p.drawPixmap(0, 0, self._background)
        else:
            p.drawPixmap(0, 0, self._background_dim)
        selection_rect: QRectF | None = None
        selection_path: QPainterPath | None = None
        if self.mode == "window":
            selection_rect = self._hover_display_rect
        elif self.mode == "full":
            selection_rect = QRectF(self.rect())
        elif self.mode == "polygon":
            if len(self._polygon) >= 2:
                path = QPainterPath()
                path.moveTo(self._polygon[0])
                for point in self._polygon[1:]:
                    path.lineTo(point)
                if self._polygon_active and len(self._polygon) >= 3:
                    path.closeSubpath()
                selection_path = path
                if self._polygon_active:
                    bounds = self._polygon_bounds()
                    selection_rect = bounds
        elif self._selection is not None:
            selection_rect = self._selection.normalized()
        if selection_rect is not None and selection_rect.width() > 0 and selection_rect.height() > 0:
            p.save()
            p.setClipRect(selection_rect)
            p.drawPixmap(0, 0, self._background)
            p.restore()
        if selection_path is not None:
            p.save()
            p.setClipPath(selection_path)
            p.drawPixmap(0, 0, self._background)
            p.restore()
        if self.mode == "full":
            self._paint_border(p, QRectF(self.rect()).adjusted(4, 4, -4, -4), 3.0)
        elif self.mode == "window" and self._hover_display_rect is not None:
            self._paint_border(p, self._hover_display_rect, 2.6)
            self._paint_window_label(p)
        elif self.mode == "polygon" and len(self._polygon) >= 2:
            pen = QPen(QColor(theme.ACCENT), 2.4)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            path = QPainterPath()
            path.moveTo(self._polygon[0])
            for point in self._polygon[1:]:
                path.lineTo(point)
            if self._polygon_active:
                path.closeSubpath()
            p.drawPath(path)
            if not self._polygon_active:
                cursor_point = self._polygon[-1]
                p.setPen(QPen(QColor(255, 255, 255, 180), 1, Qt.PenStyle.DashLine))
                p.drawLine(cursor_point, self._cursor)
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor(theme.ACCENT), 1.5))
            for point in self._polygon:
                p.drawEllipse(point, 3.6, 3.6)
        elif self._selection is not None:
            self._paint_border(p, self._selection.normalized(), 2.4)
            self._paint_size_label(p, self._selection.normalized())

    def _paint_border(self, painter: QPainter, rect: QRectF, width: float) -> None:
        if rect.width() <= 0 or rect.height() <= 0:
            return
        painter.setBrush(Qt.BrushStyle.NoBrush)
        outer = QPen(QColor(255, 255, 255, 215), max(1.0, width - 1.0))
        painter.setPen(outer)
        painter.drawRect(rect)
        inner = QPen(QColor(theme.ACCENT), 1.4)
        painter.setPen(inner)
        painter.drawRect(rect.adjusted(1.2, 1.2, -1.2, -1.2))

    def _paint_size_label(self, painter: QPainter, rect: QRectF) -> None:
        physical_w = round(rect.width() * self.capture.scale_x)
        physical_h = round(rect.height() * self.capture.scale_y)
        text = f"{physical_w} × {physical_h}"
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        text_width = metrics.horizontalAdvance(text) + 16
        height = 24
        x = rect.right() - text_width
        y = rect.bottom() + 8
        if y + height > self.height() - 8:
            y = rect.bottom() - height - 8
        x = max(8.0, min(x, self.width() - text_width - 8))
        label = QRectF(x, y, text_width, height)
        painter.setPen(QPen(QColor(125, 211, 252, 75), 1))
        painter.setBrush(QColor(6, 44, 67, 234))
        painter.drawRoundedRect(label, 7, 7)
        painter.setPen(QColor(224, 246, 255))
        painter.drawText(label, Qt.AlignmentFlag.AlignCenter, text)

    def _paint_window_label(self, painter: QPainter) -> None:
        if self._hover_window is None or self._hover_display_rect is None:
            return
        title = self._hover_window.title or self._hover_window.class_name
        font = QFont(self.font())
        font.setPixelSize(11)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        title = metrics.elidedText(title, Qt.TextElideMode.ElideRight, 420)
        text = f"{title}　{self._hover_window.width} × {self._hover_window.height}"
        text_width = metrics.horizontalAdvance(text) + 18
        height = 25
        x = self._hover_display_rect.left()
        y = self._hover_display_rect.top() - height - 7
        if y < 8:
            y = self._hover_display_rect.top() + 7
        if x + text_width > self.width() - 8:
            x = self.width() - text_width - 8
        x = max(8.0, x)
        label = QRectF(x, y, text_width, height)
        painter.setPen(QPen(QColor(125, 211, 252, 75), 1))
        painter.setBrush(QColor(6, 44, 67, 236))
        painter.drawRoundedRect(label, 7, 7)
        painter.setPen(QColor(224, 246, 255))
        painter.drawText(label, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)

    # ---------- events ----------

    def enterEvent(self, event) -> None:  # noqa: N802
        self.session.activate_overlay(self)
        if self.is_active_overlay:
            QTimer.singleShot(0, self.request_keyboard_focus)
        super().enterEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.session.activate_overlay(self)
        if event.button() == Qt.MouseButton.RightButton:
            self.session.cancel()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        point = self._clamp_point(event.position())
        self._cursor = point
        if self.mode == "rect":
            self._origin = point
            self._dragging = True
            self._selection = QRectF(point, point)
            self.update()
        elif self.mode == "window":
            self._update_window_hover()
        elif self.mode == "full":
            # Captured on release so an accidental click can still be cancelled.
            pass
        elif self.mode == "polygon":
            if len(self._polygon) >= 3:
                first = self._polygon[0]
                if (point - first).manhattanLength() <= 14:
                    self._finish_polygon()
                    return
            if not self._polygon or (point - self._polygon[-1]).manhattanLength() > 2:
                self._polygon.append(point)
                self._polygon_active = True
                self._update_hint()
            self.update()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.session.activate_overlay(self)
        point = self._clamp_point(event.position())
        self._cursor = point
        if self.mode == "rect" and self._dragging and self._origin is not None:
            self._selection = QRectF(self._origin, point).normalized()
            self.update()
        elif self.mode == "polygon":
            self.update()
        elif self.mode == "window":
            self._update_window_hover()
            self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        point = self._clamp_point(event.position())
        self._cursor = point
        if self.mode == "rect" and self._dragging:
            self._dragging = False
            if self._origin is not None:
                self._selection = QRectF(self._origin, point).normalized()
            self._origin = None
            self._finish_rect()
            return
        if self.mode == "full":
            self._finish_full()
            return
        if self.mode == "window":
            self._update_window_hover()
            if self._hover_window is not None:
                self._finish_window()
            return
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.mode == "polygon":
            points = [self._clamp_point(event.position())]
            if len(self._polygon) >= 3:
                self._finish_polygon()
            elif self._polygon:
                self._polygon.append(points[0])
                self._finish_polygon()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        log.debug("overlay key 0x%X received in mode %s", key, self.mode)
        if key == Qt.Key.Key_Escape:
            self.session.cancel()
            event.accept()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.mode == "polygon":
                self._finish_polygon()
            elif self.mode == "rect" and self._selection is not None:
                self._finish_rect()
            elif self.mode == "window":
                self._finish_window()
            elif self.mode == "full":
                self._finish_full()
            event.accept()
            return
        if key == Qt.Key.Key_Backspace and self.mode == "polygon":
            if self._polygon:
                self._polygon.pop()
                self._polygon_active = bool(self._polygon)
                self._update_hint()
                self.update()
            event.accept()
            return
        mode_keys = {
            Qt.Key.Key_R: "rect",
            Qt.Key.Key_W: "window",
            Qt.Key.Key_F: "full",
            Qt.Key.Key_P: "polygon",
        }
        mode = mode_keys.get(key)
        if mode is not None and not (event.modifiers() & (
            Qt.KeyboardModifier.ControlModifier
            | Qt.KeyboardModifier.AltModifier
            | Qt.KeyboardModifier.MetaModifier
        )):
            self.session.set_mode(mode)
            event.accept()
            return
        super().keyPressEvent(event)


class CaptureSession(QObject):
    finished = Signal(object)
    cancelled = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.mode = "rect"
        self.overlays: list[ScreenOverlay] = []
        self.active: ScreenOverlay | None = None
        self._done = False
        self._windows: list[win32.WindowInfo] = []
        try:
            self._windows = win32.list_windows(os.getpid())
            log.info("window selection candidates: %d", len(self._windows))
        except Exception:
            log.exception("failed to enumerate windows; window snip will be limited")
            self._windows = []

    def start(self) -> None:
        try:
            captures = capture_screens()
        except Exception:
            log.exception("failed to capture screens")
            raise
        for capture in captures:
            overlay = ScreenOverlay(capture, self)
            self.overlays.append(overlay)
        if not self.overlays:
            raise win32.CaptureError("没有可用的截图区域")
        for overlay in self.overlays:
            overlay.show()
            overlay.raise_()
            overlay.set_mode(self.mode)
        cursor = win32.cursor_pos()
        target = self._screen_contains(cursor[0], cursor[1]) or self.overlays[0]
        self.activate_overlay(target)
        QTimer.singleShot(0, target.request_keyboard_focus)
        QTimer.singleShot(120, target.request_keyboard_focus)

    def _screen_contains(self, x: int, y: int) -> ScreenOverlay | None:
        for overlay in self.overlays:
            monitor = overlay.capture.monitor
            if (
                monitor.x <= x < monitor.x + monitor.width
                and monitor.y <= y < monitor.y + monitor.height
            ):
                return overlay
        return None

    def window_at(self, x: int, y: int) -> win32.WindowInfo | None:
        return win32.find_window_at(self._windows, x, y)

    def activate_overlay(self, overlay: ScreenOverlay) -> None:
        if self._done or overlay is self.active:
            return
        previous = self.active
        self.active = overlay
        if previous is not None and previous is not overlay:
            previous.set_active_overlay(False)
        overlay.set_active_overlay(True)
        overlay.raise_()
        QTimer.singleShot(0, overlay.request_keyboard_focus)

    def set_mode(self, mode: str) -> None:
        if self._done or mode not in _MODE_LABELS:
            return
        log.info("capture mode changed to %s", mode)
        self.mode = mode
        for overlay in self.overlays:
            overlay.set_mode(mode)
        if self.active is not None:
            self.active.request_keyboard_focus()

    def finish(self, selection: CaptureSelection) -> None:
        if self._done:
            return
        log.info(
            "capture finished: mode=%s image=%d×%d screen=%s",
            selection.mode,
            selection.image.width(),
            selection.image.height(),
            selection.screen_name,
        )
        self._done = True
        self._close_overlays()
        QTimer.singleShot(0, lambda: self.finished.emit(selection))

    def cancel(self) -> None:
        if self._done:
            return
        self._done = True
        self._close_overlays()
        QTimer.singleShot(0, self.cancelled.emit)

    def _close_overlays(self) -> None:
        for overlay in self.overlays:
            try:
                overlay._toolbar.hide()
                overlay._hint.hide()
                overlay.hide()
                overlay.close()
                overlay.deleteLater()
            except Exception:
                log.debug("error closing overlay", exc_info=True)
        self.overlays = []
        self.active = None
