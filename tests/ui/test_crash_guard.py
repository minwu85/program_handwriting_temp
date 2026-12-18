import sys

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from handwriting_sim.ui import crash_guard
from handwriting_sim.ui.crash_guard import MIN_SECONDS_BETWEEN_DIALOGS, CrashGuard, default_log_path


def boom(message="kaboom") -> tuple:
    try:
        raise RuntimeError(message)
    except RuntimeError:
        return sys.exc_info()


@pytest.fixture
def guard(tmp_path):
    g = CrashGuard(None, log_path=tmp_path / "logs" / "error.log", show_dialog=False)
    g.install()
    yield g
    g.uninstall()


def test_installing_and_removing_restores_the_previous_hook(tmp_path):
    before = sys.excepthook
    g = CrashGuard(None, log_path=tmp_path / "e.log", show_dialog=False)
    g.install()
    assert sys.excepthook == g.handle
    g.uninstall()
    assert sys.excepthook == before
    g.uninstall()  # twice is harmless
    assert sys.excepthook == before


def test_an_error_is_written_to_the_log_with_its_traceback_and_a_time(guard):
    guard.handle(*boom("the cause"))
    text = guard.log_path.read_text(encoding="utf-8")
    assert "RuntimeError: the cause" in text and "Traceback" in text and "boom" in text
    assert text.startswith("--- 20")  # a date and time header
    guard.handle(*boom("second"))
    assert guard.log_path.read_text(encoding="utf-8").count("Traceback") == 2  # appended, not overwritten
    assert guard.count == 2


def test_an_exception_inside_a_qt_handler_is_caught_and_the_program_goes_on(guard, qapp, wait_until):
    def bad_slot():
        raise ValueError("raised inside a timer")

    QTimer.singleShot(0, bad_slot)
    assert wait_until(lambda: guard.count == 1)
    assert "ValueError: raised inside a timer" in guard.log_path.read_text(encoding="utf-8")
    ran_after = []
    QTimer.singleShot(0, lambda: ran_after.append(True))  # the event loop is still alive
    assert wait_until(lambda: ran_after)


def test_the_hook_never_raises_even_when_nothing_can_be_written(tmp_path, monkeypatch):
    blocker = tmp_path / "a_file"
    blocker.write_text("x")
    g = CrashGuard(None, log_path=blocker / "sub" / "error.log", show_dialog=False)  # a folder cannot be made under a file
    monkeypatch.setattr(sys, "stderr", None)  # a program started without a console has no stderr
    g.handle(*boom())
    assert g.count == 1


def test_the_user_is_told_once_and_not_buried(tmp_path, monkeypatch):
    shown = []
    g = CrashGuard(None, log_path=tmp_path / "e.log", show_dialog=True)
    monkeypatch.setattr(g, "_tell_user", lambda error, logged: shown.append((type(error).__name__, logged)))
    for _ in range(5):  # a handler that fails again and again
        g.handle(*boom())
    assert shown == [("RuntimeError", True)] and g.count == 5
    g.last_dialog -= MIN_SECONDS_BETWEEN_DIALOGS + 1  # enough time has passed
    g.handle(*boom())
    assert len(shown) == 2


def test_the_message_names_the_error_and_the_log_and_does_not_show_a_stack(tmp_path, monkeypatch, qapp):
    captured = {}

    def fake_exec(self):
        captured["text"], captured["more"], captured["title"] = self.text(), self.informativeText(), self.windowTitle()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    g = CrashGuard(None, log_path=tmp_path / "e.log", show_dialog=True)
    g.handle(*boom("secret internals"))
    assert "RuntimeError" in captured["text"] and "still running" in captured["text"]
    assert str(tmp_path / "e.log") in captured["more"]
    assert "Traceback" not in captured["text"] + captured["more"] and "secret internals" not in captured["text"]
    assert captured["title"] == "Something went wrong"


def test_the_message_is_honest_when_the_log_could_not_be_written(tmp_path, monkeypatch, qapp):
    captured = {}
    monkeypatch.setattr(QMessageBox, "exec", lambda self: captured.update(more=self.informativeText()) or 0)
    blocker = tmp_path / "a_file"
    blocker.write_text("x")
    g = CrashGuard(None, log_path=blocker / "error.log", show_dialog=True)
    g.handle(*boom())
    assert "could not be saved" in captured["more"]


def test_a_dialog_that_fails_to_open_does_not_hide_the_error(tmp_path, monkeypatch, qapp):
    def broken_exec(self):
        raise RuntimeError("no screen")

    monkeypatch.setattr(QMessageBox, "exec", broken_exec)
    g = CrashGuard(None, log_path=tmp_path / "e.log", show_dialog=True)
    g.handle(*boom("original"))  # must not raise
    assert "original" in (tmp_path / "e.log").read_text(encoding="utf-8")


def test_the_default_log_is_in_the_application_data_folder(qapp):
    path = default_log_path()
    assert path.name == "error.log" and path.parent.name  # a folder, not the current directory
    assert crash_guard.MIN_SECONDS_BETWEEN_DIALOGS > 0
