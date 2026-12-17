import re
import sys
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QSettings
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
from PySide6.QtWidgets import QApplication

import handwriting_sim.ui.main_window as mw
from handwriting_sim.core.compose import render_project
from handwriting_sim.core.export import MAX_SCALE, MAX_SHIFT_MM, MIN_SCALE, apply_print_adjust, calibration_page
from handwriting_sim.core.project import Project, Style, Zone, save_project
from handwriting_sim.ui.main_window import MainWindow
from handwriting_sim.ui.print_support import (
    PrintAdjust,
    PrintAdjustDialog,
    load_adjust,
    page_size_for,
    print_page,
    save_adjust,
)


def pdf_printer(path: Path) -> QPrinter:
    # Building a QPrinter asks Windows for the default printer, which can take about a minute with
    # a slow driver (measured on the development machine). "Microsoft Print to PDF" answers at
    # once, so use it when it exists; the output is still written as a PDF by Qt.
    info = QPrinterInfo.printerInfo("Microsoft Print to PDF")
    printer = QPrinter(info, QPrinter.PrinterMode.HighResolution) if not info.isNull() else QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(path))
    return printer


def media_box(path: Path) -> tuple[float, float]:
    m = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]", path.read_bytes())
    assert m, "no MediaBox"
    return float(m.group(3)) - float(m.group(1)), float(m.group(4)) - float(m.group(2))


def mm(points: float) -> float:
    return points / 72 * 25.4


def size_mm(path: Path) -> tuple[float, float]:
    width, height = media_box(path)
    return mm(width), mm(height)


@pytest.fixture
def settings(tmp_path):
    return QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)


# ----- the print adjustment settings -----


def test_the_default_adjustment_is_neutral(settings):
    assert load_adjust(settings) == PrintAdjust() and PrintAdjust().is_neutral


def test_adjustment_round_trips_through_the_settings(settings):
    save_adjust(settings, PrintAdjust(1.5, -2.0, 101.25))
    again = QSettings(settings.fileName(), QSettings.Format.IniFormat)  # a fresh object reading the file
    assert load_adjust(again) == PrintAdjust(1.5, -2.0, 101.25) and not load_adjust(again).is_neutral


@pytest.mark.parametrize("key, value", [("print/dx_mm", 99), ("print/dy_mm", "abc"), ("print/scale_percent", 50)])
def test_bad_saved_values_fall_back_to_neutral(settings, key, value):
    settings.setValue(key, value)
    assert load_adjust(settings) == PrintAdjust()


# ----- page size and drawing -----


def test_standard_sizes_are_recognised_and_others_are_custom():
    size, orientation = page_size_for(210, 297)
    assert size.id() == QPageSize.PageSizeId.A4 and orientation == QPageLayout.Orientation.Portrait
    assert page_size_for(148, 210)[0].id() == QPageSize.PageSizeId.A5
    assert page_size_for(215.9, 279.4)[0].id() == QPageSize.PageSizeId.Letter
    size, orientation = page_size_for(297, 210)
    assert size.id() == QPageSize.PageSizeId.A4 and orientation == QPageLayout.Orientation.Landscape
    custom, _ = page_size_for(100, 150)
    assert custom.id() == QPageSize.PageSizeId.Custom
    assert custom.size(QPageSize.Unit.Millimeter).width() == pytest.approx(100)


@pytest.mark.parametrize("w, h", [(210, 297), (148, 210), (215.9, 279.4), (100, 150), (297, 210)])
def test_printing_gives_a_sheet_of_the_real_size(tmp_path, qapp, w, h):
    page = Image.new("RGB", (round(w / 25.4 * 100), round(h / 25.4 * 100)), "white")
    assert print_page(pdf_printer(tmp_path / "out.pdf"), page, w, h)
    assert size_mm(tmp_path / "out.pdf") == pytest.approx((w, h), abs=0.5)


def test_the_whole_sheet_is_used_with_no_margins(tmp_path, qapp):
    printer = pdf_printer(tmp_path / "out.pdf")
    assert print_page(printer, Image.new("RGB", (100, 141), "white"), 210, 297)
    assert printer.fullPage()
    paper = printer.paperRect(QPrinter.Unit.Millimeter)
    area = printer.pageRect(QPrinter.Unit.Millimeter)
    assert (area.width(), area.height()) == pytest.approx((paper.width(), paper.height()), abs=0.1)
    assert (paper.width(), paper.height()) == pytest.approx((210, 297), abs=0.5)


def test_a_printer_that_cannot_start_returns_false(qapp, tmp_path):
    printer = pdf_printer(tmp_path / "no_such_folder" / "out.pdf")  # the file cannot be created
    assert print_page(printer, Image.new("RGB", (100, 141), "white"), 210, 297) is False


# ----- the adjustment dialog -----


def test_dialog_shows_and_returns_the_values(qapp):
    dialog = PrintAdjustDialog(PrintAdjust(1.0, -1.5, 99.5))
    assert (dialog.dx.value(), dialog.dy.value(), dialog.scale.value()) == (1.0, -1.5, 99.5)
    assert dialog.values() == PrintAdjust(1.0, -1.5, 99.5)


def test_measured_bar_sets_the_scale(qapp):
    dialog = PrintAdjustDialog(PrintAdjust())
    dialog.measured.setValue(98.0)
    dialog.use_measured.click()
    assert dialog.values().scale_percent == pytest.approx(102.04)
    dialog.measured.setValue(105.0)
    dialog.use_measured.click()
    assert dialog.values().scale_percent == pytest.approx(95.24)


def test_a_measurement_that_needs_more_than_the_allowed_scale_is_held_at_the_limit(qapp):
    dialog = PrintAdjustDialog(PrintAdjust())
    dialog.measured.setValue(50.0)  # would need 200 %
    dialog.use_measured.click()
    assert dialog.scale.value() == MAX_SCALE


def test_dialog_limits_and_reset(qapp):
    dialog = PrintAdjustDialog(PrintAdjust(5, 5, 105))
    dialog.dx.setValue(500)
    dialog.scale.setValue(10)
    assert dialog.dx.value() == MAX_SHIFT_MM and dialog.scale.value() == MIN_SCALE
    dialog.reset.click()
    assert dialog.values() == PrintAdjust()


# ----- the window -----


@pytest.fixture
def window(qapp, settings, tmp_path):
    save_project(
        Project(dpi=100, style=Style(size_pt=12, jitter=0), zones=[Zone("A", 40, 50, 100, 12, text="Hello")], base_dir=tmp_path),
        tmp_path / "p.json",
    )
    w = MainWindow(delay_ms=10, settings=settings)
    w.state.open(tmp_path / "p.json")
    w.show()
    yield w
    w._can_continue = lambda: True
    w.close()


class FakePrinting:
    """Replaces the system print dialog: prints into a PDF file, or says the user pressed Cancel."""

    def __init__(self, window, path, accept=True):
        self.asked = 0
        self.accept = accept
        window.make_printer = lambda: pdf_printer(path)
        window.run_print_dialog = self._dialog

    def _dialog(self, printer):
        self.asked += 1
        return self.accept


def capture_pages(monkeypatch) -> list:
    """Make the window's print_page record the page instead of drawing it."""
    seen = []
    monkeypatch.setattr(mw, "print_page", lambda printer, page, w, h: seen.append(page) or True)
    return seen


def test_the_menu_has_the_new_actions(window):
    names = [a.text() for a in window.menuBar().actions()[0].menu().actions()]
    for wanted in ("Export PDF…", "Print…", "Print calibration page…", "Print adjustment…"):
        assert wanted in names
    assert window.action_print.shortcut().toString() == "Ctrl+P"


def test_export_pdf_writes_a_pdf_of_the_page_size(window, tmp_path):
    window.choose_pdf_path = lambda: tmp_path / "out" / "page"
    assert window.export_pdf()
    out = tmp_path / "out" / "page.pdf"
    assert out.read_bytes().startswith(b"%PDF")
    assert size_mm(out) == pytest.approx((210, 297), abs=0.3)
    assert "Exported" in window.statusBar().currentMessage()


def test_export_pdf_ignores_the_print_adjustment(window, tmp_path, monkeypatch):
    save_adjust(window.settings, PrintAdjust(5.0, 5.0, 105.0))
    seen = []
    real = mw.save_pdf
    monkeypatch.setattr(mw, "save_pdf", lambda pages, path, dpi: seen.extend(pages) or real(pages, path, dpi))
    window.choose_pdf_path = lambda: tmp_path / "x.pdf"
    assert window.export_pdf()
    assert seen[0].tobytes() == render_project(window.state.project).page.tobytes()


def test_export_pdf_cancel_and_problems(window, tmp_path, monkeypatch):
    window.choose_pdf_path = lambda: None
    assert window.export_pdf() is False
    window.choose_pdf_path = lambda: tmp_path / "x.pdf"
    window.state.set_template(str(tmp_path / "gone.png"))
    assert window.export_pdf() is False and "Could not export" in window.statusBar().currentMessage()
    window.state.set_template(None)
    monkeypatch.setitem(sys.modules, "img2pdf", None)
    assert window.export_pdf() is False and "img2pdf" in window.statusBar().currentMessage()
    assert not (tmp_path / "x.pdf").exists()


def test_the_user_is_told_about_a_slow_printer_before_it_is_asked(window, tmp_path):
    said = []
    window.make_printer = lambda: said.append(window.statusBar().currentMessage()) or pdf_printer(tmp_path / "job.pdf")
    window.run_print_dialog = lambda printer: False
    window.print_page_now()
    assert said and "Contacting the printer" in said[0]
    assert window.statusBar().currentMessage() == ""  # and the message goes away when the user cancels
    assert QApplication.overrideCursor() is None  # the wait cursor is always put back


def test_print_sends_the_page_to_the_printer(window, tmp_path):
    fake = FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_page_now()
    assert fake.asked == 1 and size_mm(tmp_path / "job.pdf") == pytest.approx((210, 297), abs=0.5)
    assert "100%" in window.statusBar().currentMessage()


def test_cancelling_the_print_dialog_prints_nothing(window, tmp_path):
    fake = FakePrinting(window, tmp_path / "job.pdf", accept=False)
    assert window.print_page_now() is False and window.print_calibration() is False
    assert fake.asked == 2 and not (tmp_path / "job.pdf").exists()


def test_print_uses_the_saved_adjustment_and_calibration_does_not(window, tmp_path, monkeypatch):
    save_adjust(window.settings, PrintAdjust(3.0, 0.0, 101.0))
    seen = capture_pages(monkeypatch)
    FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_page_now() and window.print_calibration()
    exact = render_project(window.state.project).page
    adjusted = apply_print_adjust(exact, 3.0, 0.0, 101.0, 100)
    assert seen[0].tobytes() == adjusted.tobytes() and seen[0].tobytes() != exact.tobytes()
    assert seen[1].tobytes() == calibration_page(210, 297, 100).tobytes()  # raw: no adjustment


def test_print_without_an_adjustment_is_the_exact_page(window, tmp_path, monkeypatch):
    seen = capture_pages(monkeypatch)
    FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_page_now()
    assert seen[0].tobytes() == render_project(window.state.project).page.tobytes()


def test_a_printer_that_refuses_the_job_is_reported(window, tmp_path, monkeypatch):
    monkeypatch.setattr(mw, "print_page", lambda *a: False)
    FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_page_now() is False and "did not accept" in window.statusBar().currentMessage()


def test_printing_reports_text_that_does_not_fit(window, tmp_path):
    window.state.set_zone("A", text="one\ntwo\nthree\nfour\nfive")
    FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_page_now() and "does not all fit" in window.statusBar().currentMessage()


def test_printing_a_project_with_a_broken_template_is_reported(window, tmp_path):
    window.state.set_template(str(tmp_path / "gone.png"))
    fake = FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_page_now() is False and fake.asked == 0
    assert "Could not print" in window.statusBar().currentMessage()


def test_the_calibration_page_is_refused_on_a_tiny_page(window, tmp_path):
    window.state.delete_zone("A")  # otherwise the zone would stick out and the new size be refused
    assert window.state.set_page_size(100, 60)
    fake = FakePrinting(window, tmp_path / "job.pdf")
    assert window.print_calibration() is False and fake.asked == 0
    assert "calibration" in window.statusBar().currentMessage()


def test_editing_the_adjustment_saves_it_and_cancel_keeps_the_old_one(window):
    window.run_adjust_dialog = lambda current: PrintAdjust(2.0, 1.0, 99.0)
    assert window.edit_print_adjustment() and window.print_adjust() == PrintAdjust(2.0, 1.0, 99.0)
    window.run_adjust_dialog = lambda current: None
    assert window.edit_print_adjustment() is False and window.print_adjust() == PrintAdjust(2.0, 1.0, 99.0)


def test_the_dialog_gets_the_current_values(window):
    save_adjust(window.settings, PrintAdjust(4.0, 0.5, 100.5))
    got = []
    window.run_adjust_dialog = lambda current: got.append(current)
    window.edit_print_adjustment()
    assert got == [PrintAdjust(4.0, 0.5, 100.5)]
