"""0.10.0: the parts of the self-check that need Qt (a QApplication in the test process)."""

from pathlib import Path

from handwriting_sim import check
from handwriting_sim.check import format_report, run_checks


def test_qt_starts_headless_in_a_test_process(qapp):
    assert check.check_qt_starts().status == "OK"


def test_a_qt_that_cannot_start_is_a_fail_with_a_hint(qapp, monkeypatch):
    import PySide6.QtWidgets as widgets

    class Broken:
        @staticmethod
        def instance():
            return None

        def __init__(self, *a):
            raise RuntimeError("could not load the platform plugin")

    monkeypatch.setattr(widgets, "QApplication", Broken)
    result = check.check_qt_starts()
    assert result.status == "FAIL" and "platform plugin" in result.detail and "force-reinstall" in result.detail


def test_printers_are_counted_and_none_is_only_a_warning(qapp, monkeypatch):
    from PySide6.QtPrintSupport import QPrinterInfo

    monkeypatch.setattr(QPrinterInfo, "availablePrinterNames", staticmethod(lambda: ["A", "B"]))
    monkeypatch.setattr(QPrinterInfo, "defaultPrinterName", staticmethod(lambda: "A"))
    result = check.check_printers()
    assert result.status == "OK" and "2 found" in result.detail and "default: A" in result.detail
    monkeypatch.setattr(QPrinterInfo, "availablePrinterNames", staticmethod(lambda: []))
    result = check.check_printers()
    assert result.status == "WARN" and "export PNG and PDF" in result.detail


def test_the_data_folder_is_the_one_the_window_uses(qapp):
    folder = check.data_folder()
    assert folder is not None and folder.name == "handwriting-sim"


def test_every_check_runs_and_a_healthy_machine_has_no_fail(qapp):
    results = run_checks()
    assert len(results) == len(check.CHECKS) and not [r for r in results if r.status == "FAIL"], format_report(results)
