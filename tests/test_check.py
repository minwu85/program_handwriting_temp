"""0.10.0: the self-check (python -m handwriting_sim --check) tells the truth about each part."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import handwriting_sim
from handwriting_sim import check
from handwriting_sim.check import Result, fail, format_report, ok, run_checks, warn


def run_module(*args, code=None, timeout=120):
    command = [sys.executable, *(["-c", code, *args] if code else ["-m", "handwriting_sim", *args])]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)


# ----- the individual checks -----


def test_python_ok_for_the_running_python():
    assert check.check_python().status == "OK"


def test_an_old_python_fails_with_what_is_needed(monkeypatch):
    monkeypatch.setattr(check.sys, "version_info", (3, 9, 1, "final", 0))
    result = check.check_python()
    assert result.status == "FAIL" and "3.9.1" in result.detail and "3.11" in result.detail


def test_python_version_boundaries(monkeypatch):
    monkeypatch.setattr(check.sys, "version_info", (3, 11, 0, "final", 0))
    assert check.check_python().status == "OK"
    monkeypatch.setattr(check.sys, "version_info", (3, 10, 99, "final", 0))
    assert check.check_python().status == "FAIL"
    monkeypatch.setattr(check.sys, "version_info", (4, 0, 0, "final", 0))
    assert check.check_python().status == "OK"


def test_the_program_version_is_reported():
    assert check.check_version().detail == handwriting_sim.__version__


def test_pillow_is_reported_with_its_version():
    result = check.check_pillow()
    assert result.status == "OK" and result.detail[0].isdigit()


def test_a_missing_required_package_fails_and_says_how_to_install_it(monkeypatch):
    monkeypatch.setitem(sys.modules, "PIL", None)  # an import of a None entry fails like a missing package
    result = check.check_pillow()
    assert result.status == "FAIL" and "pip install Pillow" in result.detail and "not installed" in result.detail


def test_a_missing_window_library_fails(monkeypatch):
    monkeypatch.setitem(sys.modules, "PySide6", None)
    result = check.check_pyside()
    assert result.status == "FAIL" and "PySide6-Essentials" in result.detail and "start.bat" in result.detail


def test_a_missing_optional_package_only_warns_and_says_what_is_lost(monkeypatch):
    monkeypatch.setitem(sys.modules, "img2pdf", None)
    result = check.check_img2pdf()
    assert result.status == "WARN" and "PDF export will not work" in result.detail and "pip install img2pdf" in result.detail


def test_a_package_without_a_version_still_reports(monkeypatch):
    class Bare:
        pass

    monkeypatch.setattr(check.importlib, "import_module", lambda name: Bare())
    assert check.check_package("anything", "Thing", True, "hint").detail == "version unknown"



def test_qt_missing_is_a_fail_not_a_crash(monkeypatch):
    monkeypatch.setitem(sys.modules, "PySide6", None)
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", None)
    result = check.check_qt_starts()
    assert result.status == "FAIL" and "not installed" in result.detail



def test_fonts_counts_what_it_finds(monkeypatch):
    monkeypatch.setattr("handwriting_sim.core.fonts.find_fonts", lambda *a, **k: [("a", Path("a.ttf")), ("b", Path("b.ttf"))])
    result = check.check_fonts()
    assert result.status == "OK" and "2 font files" in result.detail


def test_no_fonts_is_a_warning_that_names_the_way_out(monkeypatch):
    monkeypatch.setattr("handwriting_sim.core.fonts.find_fonts", lambda *a, **k: [])
    result = check.check_fonts()
    assert result.status == "WARN" and "built-in" in result.detail and "Browse" in result.detail


def test_drawing_works_with_the_real_code():
    assert check.check_drawing().status == "OK"


def test_a_blank_test_page_is_a_fail(monkeypatch):
    from PIL import Image

    from handwriting_sim.core.compose import RenderResult

    monkeypatch.setattr("handwriting_sim.core.compose.render_project", lambda project: RenderResult(Image.new("RGB", (413, 585), "white"), []))
    result = check.check_drawing()
    assert result.status == "FAIL" and "blank" in result.detail


def test_a_test_page_of_the_wrong_size_is_a_fail(monkeypatch):
    from PIL import Image

    from handwriting_sim.core.compose import RenderResult

    monkeypatch.setattr("handwriting_sim.core.compose.render_project", lambda project: RenderResult(Image.new("RGB", (10, 10), "black"), []))
    assert check.check_drawing().status == "FAIL"


def test_pdf_export_is_tested_for_real():
    assert check.check_pdf().status == "OK"


def test_pdf_check_is_skipped_with_a_warning_without_img2pdf(monkeypatch):
    monkeypatch.setitem(sys.modules, "img2pdf", None)
    result = check.check_pdf()
    assert result.status == "WARN" and "skipped" in result.detail


def test_a_pdf_that_is_not_a_pdf_is_a_fail(monkeypatch):
    def fake_save(pages, path, dpi):
        Path(path).write_bytes(b"not a pdf")
        return Path(path)

    monkeypatch.setattr("handwriting_sim.core.export.save_pdf", fake_save)
    assert check.check_pdf().status == "FAIL"



def test_data_folder_is_written_to_and_left_clean(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "data_folder", lambda: tmp_path / "data")
    result = check.check_data_folder()
    assert result.status == "OK" and str(tmp_path / "data") in result.detail
    assert list((tmp_path / "data").iterdir()) == []  # the test file was removed


def test_an_unwritable_data_folder_is_a_fail_that_says_what_will_not_work(monkeypatch, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("a file where a folder should be")
    monkeypatch.setattr(check, "data_folder", lambda: blocker / "data")
    result = check.check_data_folder()
    assert result.status == "FAIL" and "error log" in result.detail and "recovery" in result.detail


def test_no_data_folder_at_all_is_a_warning(monkeypatch):
    monkeypatch.setattr(check, "data_folder", lambda: None)
    assert check.check_data_folder().status == "WARN"



def test_a_leftover_recovery_copy_is_a_warning_that_says_it_will_be_offered(monkeypatch, tmp_path):
    from handwriting_sim.core.project import Project
    from handwriting_sim.core.recovery import write_recovery

    monkeypatch.setattr(check, "data_folder", lambda: tmp_path)
    assert check.check_leftover_recovery().status == "OK"
    write_recovery(Project(), None, tmp_path / "recovery")
    result = check.check_leftover_recovery()
    assert result.status == "WARN" and "restore" in result.detail


# ----- the report -----



def test_a_check_that_crashes_becomes_a_fail_line_and_the_report_is_complete():
    def check_exploding():
        raise ZeroDivisionError("boom")

    results = run_checks([lambda: ok("A", "fine"), check_exploding, lambda: warn("C", "meh")])
    assert [r.status for r in results] == ["OK", "FAIL", "WARN"]
    assert "exploding" in results[1].name and "ZeroDivisionError: boom" in results[1].detail


def test_the_report_is_aligned_and_says_whether_the_program_works():
    report = format_report([ok("Short", "yes"), ok("A longer name", "yes")])
    lines = report.splitlines()
    assert lines[0].index("yes") == lines[1].index("yes") and lines[0].startswith("OK")
    assert report.endswith("Everything works.")
    assert "works. 1 thing(s)" in format_report([ok("A", "x"), warn("B", "y")])
    failing = format_report([ok("A", "x"), fail("B", "y"), warn("C", "z")])
    assert "1 problem(s) will stop" in failing and "WARN" in failing


def test_an_empty_report_is_fine():
    assert format_report([]) == "\nEverything works."


def test_the_exit_code_is_1_only_when_something_failed(capsys):
    assert check.main([lambda: ok("A", "x"), lambda: warn("B", "y")]) == 0
    assert check.main([lambda: ok("A", "x"), lambda: fail("B", "y")]) == 1
    assert "FAIL" in capsys.readouterr().out


# ----- the real command -----


def test_the_check_command_works_in_a_separate_process_and_opens_no_window():
    done = run_module("--check")
    assert done.returncode == 0 and "FAIL" not in done.stdout and "Python" in done.stdout, done.stdout + done.stderr
    assert "Traceback" not in done.stderr


def test_the_check_command_reports_a_missing_window_library_without_crashing():
    code = (
        "import sys\n"
        "for name in ('PySide6', 'PySide6.QtWidgets', 'PySide6.QtCore', 'PySide6.QtPrintSupport'):\n"
        "    sys.modules[name] = None\n"
        "from handwriting_sim.__main__ import run\n"
        "raise SystemExit(run(sys.argv[1:]))\n"
    )
    done = run_module("--check", code=code)
    assert done.returncode == 1 and "Traceback" not in done.stderr, done.stdout + done.stderr
    assert "FAIL  PySide6" in done.stdout and "Pillow" in done.stdout and "Drawing" in done.stdout  # the rest was still tested
    assert "stop the program from working properly" in done.stdout


def test_help_lists_the_check_option():
    assert "--check" in run_module("--help").stdout
