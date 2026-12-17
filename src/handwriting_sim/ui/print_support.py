"""Printing for the window: draw a page on a printer at its real size, and the print adjustment.

The print adjustment (shift and scale that correct a printer that prints a little off or a
little small) belongs to the printer, not to the form. It is kept per machine in ``QSettings``
and is applied to printing only; exported PNG and PDF files are always exact.
"""

from dataclasses import dataclass

from PIL import Image
from PySide6.QtCore import QMarginsF, QSettings, QSizeF
from PySide6.QtGui import QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from handwriting_sim.core.export import (
    CALIBRATION_BAR_MM,
    MAX_SHIFT_MM,
    MAX_SCALE,
    MIN_SCALE,
    scale_from_measured,
)
from handwriting_sim.ui.render_manager import pil_to_qimage

STANDARD_SIZES = {
    QPageSize.PageSizeId.A4: (210.0, 297.0),
    QPageSize.PageSizeId.A5: (148.0, 210.0),
    QPageSize.PageSizeId.Letter: (215.9, 279.4),
}


@dataclass(frozen=True)
class PrintAdjust:
    dx_mm: float = 0.0
    dy_mm: float = 0.0
    scale_percent: float = 100.0

    @property
    def is_neutral(self) -> bool:
        return self == PrintAdjust()


def new_settings() -> QSettings:
    """The per-machine settings of this program."""
    return QSettings("handwriting-sim", "handwriting-sim")


def load_adjust(settings: QSettings) -> PrintAdjust:
    """The saved adjustment; anything missing or out of range falls back to no adjustment."""

    def number(key: str, default: float, low: float, high: float) -> float:
        try:
            value = float(settings.value(key, default))
        except (TypeError, ValueError):
            return default
        return value if low <= value <= high else default

    return PrintAdjust(
        number("print/dx_mm", 0.0, -MAX_SHIFT_MM, MAX_SHIFT_MM),
        number("print/dy_mm", 0.0, -MAX_SHIFT_MM, MAX_SHIFT_MM),
        number("print/scale_percent", 100.0, MIN_SCALE, MAX_SCALE),
    )


def save_adjust(settings: QSettings, adjust: PrintAdjust) -> None:
    settings.setValue("print/dx_mm", adjust.dx_mm)
    settings.setValue("print/dy_mm", adjust.dy_mm)
    settings.setValue("print/scale_percent", adjust.scale_percent)
    settings.sync()


def page_size_for(width_mm: float, height_mm: float) -> tuple[QPageSize, QPageLayout.Orientation]:
    """Qt page size and orientation for a page. A4, A5 and Letter use the standard sizes so the
    printer driver recognises them; anything else is a custom size in millimetres."""
    short, long = sorted((width_mm, height_mm))
    orientation = QPageLayout.Orientation.Landscape if width_mm > height_mm else QPageLayout.Orientation.Portrait
    for size_id, (w, h) in STANDARD_SIZES.items():
        if abs(short - w) < 0.5 and abs(long - h) < 0.5:
            return QPageSize(size_id), orientation
    return QPageSize(QSizeF(short, long), QPageSize.Unit.Millimeter, "Custom"), orientation


def print_page(printer: QPrinter, page: Image.Image, width_mm: float, height_mm: float) -> bool:
    """Draw ``page`` on the whole sheet, so that it is exactly ``width_mm`` x ``height_mm`` on paper.

    The sheet is used in full-page mode with no margins added by Qt. (Many printers cannot print
    right to the edge of the paper; that is what the calibration page and the print adjustment are for.)
    """
    size, orientation = page_size_for(width_mm, height_mm)
    printer.setPageSize(size)
    printer.setPageOrientation(orientation)
    printer.setFullPage(True)
    printer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
    painter = QPainter()
    if not painter.begin(printer):
        return False
    try:
        painter.drawImage(printer.pageRect(QPrinter.Unit.DevicePixel), pil_to_qimage(page))
    finally:
        painter.end()
    return True


class PrintAdjustDialog(QDialog):
    """Edit the shift and scale; the scale can be worked out from a measured calibration bar."""

    def __init__(self, current: PrintAdjust, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Print adjustment")
        self.dx = self._spin(-MAX_SHIFT_MM, MAX_SHIFT_MM, 0.1, 1, " mm")
        self.dy = self._spin(-MAX_SHIFT_MM, MAX_SHIFT_MM, 0.1, 1, " mm")
        self.scale = self._spin(MIN_SCALE, MAX_SCALE, 0.1, 2, " %")
        self.measured = self._spin(50.0, 150.0, 0.1, 1, " mm")
        self.measured.setValue(CALIBRATION_BAR_MM)
        self.use_measured = QPushButton("Use this to set the scale")
        self.reset = QPushButton("Reset")
        form = QFormLayout()
        form.addRow("Shift right (negative = left)", self.dx)
        form.addRow("Shift down (negative = up)", self.dy)
        form.addRow("Scale", self.scale)
        measure_row = QHBoxLayout()
        measure_row.addWidget(self.measured, 1)
        measure_row.addWidget(self.use_measured)
        form.addRow(f"Measured length of the {CALIBRATION_BAR_MM:g} mm bar", measure_row)
        note = QLabel(
            "Print the calibration page at 100% and measure the bar with a ruler. Enter the length "
            "you measured and press the button: the scale is set so the bar prints at the right size. "
            "The shift moves the whole page; use it if the crosses are not 10 mm from the paper edges."
        )
        note.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(self.reset)
        layout.addWidget(buttons)
        self.use_measured.clicked.connect(self._scale_from_measured)
        self.reset.clicked.connect(lambda: self.set_values(PrintAdjust()))
        self.set_values(current)

    @staticmethod
    def _spin(low, high, step, decimals, suffix) -> QDoubleSpinBox:
        box = QDoubleSpinBox()
        box.setRange(low, high)
        box.setSingleStep(step)
        box.setDecimals(decimals)
        box.setSuffix(suffix)
        return box

    def _scale_from_measured(self) -> None:
        wanted = scale_from_measured(self.measured.value())
        self.scale.setValue(min(max(wanted, MIN_SCALE), MAX_SCALE))  # the box keeps it in range

    def set_values(self, adjust: PrintAdjust) -> None:
        self.dx.setValue(adjust.dx_mm)
        self.dy.setValue(adjust.dy_mm)
        self.scale.setValue(adjust.scale_percent)

    def values(self) -> PrintAdjust:
        return PrintAdjust(round(self.dx.value(), 1), round(self.dy.value(), 1), round(self.scale.value(), 2))
