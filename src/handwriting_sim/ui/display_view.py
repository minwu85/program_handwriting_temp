"""The Display section: shows the page, and lets the user draw, move and resize zone boxes.

The Display never changes the project. It reports what the user did through
signals (``zone_drawn``, ``zone_clicked``, ``zone_changed``) and the window passes
those to ``ProjectState``. Zone boxes are an overlay: they are not part of the page.

Scene units are page pixels at the project's DPI; the page picture is scaled to fit.
"""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QCheckBox,
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from handwriting_sim.ui.state import MIN_ZONE_MM

HANDLE_PX = 10  # size of a corner's grab area, in screen pixels (stays the same when zoomed)
LABEL_LIFT = 15  # how far above its box a zone's name is drawn, in screen pixels
ZOOM_MIN, ZOOM_MAX = 0.05, 8.0

NORMAL, SELECTED, OVERFLOW = QColor("#2b7bd6"), QColor("#ff8c00"), QColor("#d62b2b")


class ZoneItem(QGraphicsRectItem):
    """One zone box. Drag inside to move it, drag a corner to resize it."""

    def __init__(self, view: "DisplayView", name: str, rect: QRectF):
        super().__init__(rect)
        self._view, self.name = view, name
        self._mode: str | None = None
        self._start = QPointF()
        self._orig = QRectF()
        self._moved = False
        self.setAcceptHoverEvents(True)
        self._label = QGraphicsSimpleTextItem(name, self)
        self._label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        font = self._label.font()
        font.setPointSize(8)
        self._label.setFont(font)
        # The label does not scale with the zoom, so lift it by screen pixels, not page pixels.
        self._label.setTransform(QTransform.fromTranslate(0, -LABEL_LIFT))
        self.set_look(selected=False, overflow=False)
        self.setRect(rect)

    def setRect(self, rect: QRectF) -> None:  # noqa: N802 (Qt name)
        super().setRect(rect)
        self._label.setPos(rect.topLeft())  # drawn just above the box (see LABEL_LIFT)

    def set_look(self, selected: bool, overflow: bool, missing: bool = False) -> None:
        colour = OVERFLOW if overflow or missing else SELECTED if selected else NORMAL
        pen = QPen(colour, 3 if selected else 2)
        pen.setCosmetic(True)  # the line stays the same width when zoomed
        if missing and not overflow:
            pen.setStyle(Qt.PenStyle.DashLine)  # red and dashed: the font cannot draw some characters
        self.setPen(pen)
        fill = QColor(colour)
        fill.setAlpha(45 if selected else 22)
        self.setBrush(QBrush(fill))
        self._label.setBrush(QBrush(colour))
        self.setZValue(2 if selected else 1)

    # ----- where the pointer is -----

    def _handle(self) -> float:
        rect = self.rect()
        return min(HANDLE_PX / self._view.transform().m11(), rect.width() / 3, rect.height() / 3)

    def region(self, pos: QPointF) -> str:
        """'tl', 'tr', 'bl', 'br' for a corner, otherwise 'move'."""
        rect, h = self.rect(), self._handle()
        near_left, near_right = abs(pos.x() - rect.left()) <= h, abs(pos.x() - rect.right()) <= h
        near_top, near_bottom = abs(pos.y() - rect.top()) <= h, abs(pos.y() - rect.bottom()) <= h
        if near_top and near_left:
            return "tl"
        if near_top and near_right:
            return "tr"
        if near_bottom and near_left:
            return "bl"
        if near_bottom and near_right:
            return "br"
        return "move"

    def hoverMoveEvent(self, event) -> None:  # noqa: N802
        shape = {
            "tl": Qt.CursorShape.SizeFDiagCursor,
            "br": Qt.CursorShape.SizeFDiagCursor,
            "tr": Qt.CursorShape.SizeBDiagCursor,
            "bl": Qt.CursorShape.SizeBDiagCursor,
            "move": Qt.CursorShape.SizeAllCursor,
        }[self.region(event.pos())]
        self.setCursor(shape)

    # ----- dragging -----

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self._view.setFocus()  # so the keyboard (Delete) acts on this zone
        self._mode = self.region(event.pos())
        self._start, self._orig, self._moved = event.scenePos(), QRectF(self.rect()), False
        self._view.zone_clicked.emit(self.name)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._mode is None:
            return
        delta = event.scenePos() - self._start
        bounds, orig = self._view.sceneRect(), self._orig
        if self._mode == "move":
            left = min(max(orig.left() + delta.x(), 0.0), bounds.width() - orig.width())
            top = min(max(orig.top() + delta.y(), 0.0), bounds.height() - orig.height())
            rect = QRectF(left, top, orig.width(), orig.height())
        else:
            smallest = MIN_ZONE_MM * self._view.px_per_mm
            left, top, right, bottom = orig.left(), orig.top(), orig.right(), orig.bottom()
            if "l" in self._mode:
                left = min(max(left + delta.x(), 0.0), right - smallest)
            if "r" in self._mode:
                right = max(min(right + delta.x(), bounds.width()), left + smallest)
            if "t" in self._mode:
                top = min(max(top + delta.y(), 0.0), bottom - smallest)
            if "b" in self._mode:
                bottom = max(min(bottom + delta.y(), bounds.height()), top + smallest)
            rect = QRectF(QPointF(left, top), QPointF(right, bottom))
        self.setRect(rect)
        self._moved = True

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._mode is not None and self._moved:
            self._view.report_geometry(self.name, self.rect())
        self._mode = None


class DisplayView(QGraphicsView):
    zone_drawn = Signal(float, float, float, float)  # x, y, width, height in mm
    zone_clicked = Signal(object)  # zone name, or None for empty space
    zone_delete_requested = Signal(str)  # the user pressed Delete or Backspace with this zone selected
    zone_changed = Signal(str, float, float, float, float)  # name, x, y, width, height in mm
    cursor_moved = Signal(float, float)  # pointer position in mm

    def __init__(self):
        super().__init__()
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._width_mm, self._height_mm, self._dpi = 210.0, 297.0, 300
        white = QPixmap(1, 1)
        white.fill(Qt.GlobalColor.white)
        self._page = QGraphicsPixmapItem(white)  # until the first render arrives
        self._page.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._scene.addItem(self._page)
        self._zones: dict[str, ZoneItem] = {}
        self._zone_mm: dict[str, tuple[float, float, float, float]] = {}  # x, y, w, h in mm
        self._selected: str | None = None
        self._overflow: set[str] = set()
        self._missing: set[str] = set()
        self._zones_visible = True
        self._draw_start: QPointF | None = None
        self._draw_item: QGraphicsRectItem | None = None
        self._pan_last = None
        self._fit_mode = True
        self.setBackgroundBrush(QColor("#c9c9c9"))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.set_page(self._width_mm, self._height_mm, self._dpi)

    # ----- geometry -----

    @property
    def px_per_mm(self) -> float:
        return self._dpi / 25.4

    @property
    def zoom(self) -> float:
        return self.transform().m11()

    def set_page(self, width_mm: float, height_mm: float, dpi: int) -> None:
        changed = (width_mm, height_mm, dpi) != (self._width_mm, self._height_mm, self._dpi)
        self._width_mm, self._height_mm, self._dpi = width_mm, height_mm, dpi
        width_px, height_px = width_mm * self.px_per_mm, height_mm * self.px_per_mm
        self._scene.setSceneRect(0, 0, width_px, height_px)
        pixmap_width = self._page.pixmap().width()
        self._page.setScale(width_px / pixmap_width)
        if changed:
            for name, item in self._zones.items():  # boxes are kept in mm, so move them
                item.setRect(self._rect_px(*self._zone_mm[name]))
            if self._fit_mode:
                self.fit()

    def set_image(self, image: QImage) -> None:
        pixmap = QPixmap.fromImage(image)
        self._page.setPixmap(pixmap)
        self._page.setScale(self._scene.sceneRect().width() / pixmap.width())

    # ----- zone boxes -----

    def _rect_px(self, x: float, y: float, w: float, h: float) -> QRectF:
        s = self.px_per_mm
        return QRectF(x * s, y * s, w * s, h * s)

    def set_zones(self, zones: list[tuple[str, float, float, float, float]]) -> None:
        """Show these zones (name, x, y, width, height in mm). Existing boxes are updated in
        place, so this is safe to call while a box is being dragged."""
        wanted = {z[0] for z in zones}
        for name in [n for n in self._zones if n not in wanted]:
            self._scene.removeItem(self._zones.pop(name))
            self._zone_mm.pop(name, None)
        for name, x, y, w, h in zones:
            item = self._zones.get(name)
            if item is None:
                item = ZoneItem(self, name, self._rect_px(x, y, w, h))
                self._scene.addItem(item)
                self._zones[name] = item
            else:
                item.setRect(self._rect_px(x, y, w, h))
            self._zone_mm[name] = (x, y, w, h)
            item.setVisible(self._zones_visible)
        self._refresh_looks()

    def set_selected(self, name: str | None) -> None:
        self._selected = name
        self._refresh_looks()

    def set_overflow(self, names) -> None:
        self._overflow = set(names)
        self._refresh_looks()

    def set_missing(self, names) -> None:
        self._missing = set(names)
        self._refresh_looks()

    def set_zones_visible(self, visible: bool) -> None:
        self._zones_visible = visible
        for item in self._zones.values():
            item.setVisible(visible)

    def _refresh_looks(self) -> None:
        for name, item in self._zones.items():
            item.set_look(selected=name == self._selected, overflow=name in self._overflow, missing=name in self._missing)

    def zone_rect_mm(self, name: str) -> tuple[float, float, float, float] | None:
        item = self._zones.get(name)
        if item is None:
            return None
        r, s = item.rect(), self.px_per_mm
        return (r.x() / s, r.y() / s, r.width() / s, r.height() / s)

    def report_geometry(self, name: str, rect: QRectF) -> None:
        s = self.px_per_mm
        self.zone_changed.emit(name, rect.x() / s, rect.y() / s, rect.width() / s, rect.height() / s)

    # ----- zoom -----

    def fit(self) -> None:
        self._fit_mode = True
        self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def zoom_100(self) -> None:
        self._fit_mode = False
        self.resetTransform()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self._selected is not None:
            self.zone_delete_requested.emit(self._selected)  # the window decides (it may ask first)
            event.accept()
            return
        super().keyPressEvent(event)

    def zoom_by(self, factor: float) -> None:
        self._fit_mode = False
        target = min(max(self.zoom * factor, ZOOM_MIN), ZOOM_MAX)
        self.scale(target / self.zoom, target / self.zoom)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._fit_mode:
            self.fit()

    def wheelEvent(self, event) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.15 ** (event.angleDelta().y() / 120))
            event.accept()
        else:
            super().wheelEvent(event)

    # ----- mouse: draw a new zone, pan -----

    def _clamped(self, scene_pos: QPointF) -> QPointF:
        bounds = self._scene.sceneRect()
        return QPointF(min(max(scene_pos.x(), 0.0), bounds.width()), min(max(scene_pos.y(), 0.0), bounds.height()))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.MiddleButton:
            self._pan_last = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and not isinstance(
            self.itemAt(event.position().toPoint()), (ZoneItem, QGraphicsSimpleTextItem)
        ):
            self._draw_start = self._clamped(self.mapToScene(event.position().toPoint()))
            self._draw_item = QGraphicsRectItem()
            pen = QPen(SELECTED, 2, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            self._draw_item.setPen(pen)
            self._draw_item.setZValue(3)
            self._scene.addItem(self._draw_item)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        scene_pos = self.mapToScene(event.position().toPoint())
        s = self.px_per_mm
        self.cursor_moved.emit(scene_pos.x() / s, scene_pos.y() / s)
        if self._pan_last is not None:
            delta = event.position() - self._pan_last
            self._pan_last = event.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - round(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - round(delta.y()))
            event.accept()
            return
        if self._draw_start is not None and self._draw_item is not None:
            end = self._clamped(scene_pos)
            self._draw_item.setRect(QRectF(self._draw_start, end).normalized())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.MiddleButton and self._pan_last is not None:
            self._pan_last = None
            self.unsetCursor()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._draw_item is not None:
            rect, s = self._draw_item.rect(), self.px_per_mm
            self._scene.removeItem(self._draw_item)
            self._draw_item, self._draw_start = None, None
            if rect.width() / s >= MIN_ZONE_MM and rect.height() / s >= MIN_ZONE_MM:
                self.zone_drawn.emit(rect.x() / s, rect.y() / s, rect.width() / s, rect.height() / s)
            else:
                self.zone_clicked.emit(None)  # a plain click on empty space
            event.accept()
            return
        super().mouseReleaseEvent(event)


class DisplayPanel(QWidget):
    """The Display section: toolbar, an error banner and the page view."""

    def __init__(self):
        super().__init__()
        self.view = DisplayView()
        bar = QHBoxLayout()
        self.fit_button = QPushButton("Fit")
        self.actual_button = QPushButton("100%")
        self.out_button, self.in_button = QPushButton("−"), QPushButton("+")
        self.zones_box = QCheckBox("Show zones")
        self.zones_box.setChecked(True)
        self.busy_label = QLabel("")
        for button in (self.fit_button, self.actual_button, self.out_button, self.in_button):
            button.setFixedWidth(46)
            bar.addWidget(button)
        bar.addWidget(self.zones_box)
        bar.addStretch(1)
        bar.addWidget(self.busy_label)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        self.banner.setStyleSheet("background:#fde7e7; color:#8a1f1f; padding:6px; border:1px solid #d62b2b;")
        self.banner.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(bar)
        layout.addWidget(self.banner)
        layout.addWidget(self.view, 1)
        self.fit_button.clicked.connect(self.view.fit)
        self.actual_button.clicked.connect(self.view.zoom_100)
        self.out_button.clicked.connect(lambda: self.view.zoom_by(1 / 1.25))
        self.in_button.clicked.connect(lambda: self.view.zoom_by(1.25))
        self.zones_box.toggled.connect(self.view.set_zones_visible)

    def set_error(self, message: str | None) -> None:
        self.banner.setText(f"Could not draw the page: {message}" if message else "")
        self.banner.setVisible(bool(message))

    def set_busy(self, busy: bool) -> None:
        self.busy_label.setText("Rendering…" if busy else "")
