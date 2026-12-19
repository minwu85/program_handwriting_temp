"""0.9.0, window side: the recovery copy of unsaved work, and what happens at the next start."""

import time
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QSettings

from handwriting_sim.core.project import Project, Zone, save_project
from handwriting_sim.core.recovery import NOTE_NAME, PROJECT_NAME, has_recovery, read_recovery, write_recovery
from handwriting_sim.ui.crash_guard import CrashGuard
from handwriting_sim.ui.main_window import MainWindow, start_up


@pytest.fixture
def rec(tmp_path):
    return tmp_path / "recovery"


@pytest.fixture
def make_window(qapp, tmp_path, rec):
    """Windows that share one recovery folder, the way two runs of the program would."""
    made = []

    def make(recovery_dir=rec, recovery_ms=10**9):
        w = MainWindow(delay_ms=5, settings=QSettings(str(tmp_path / f"s{len(made)}.ini"), QSettings.Format.IniFormat),
                       recovery_dir=recovery_dir, recovery_ms=recovery_ms)
        w.resize(1100, 750)
        w.state.project.dpi = 100  # quick renders
        w.show()
        w.guard = CrashGuard(w, log_path=tmp_path / f"guard{len(made)}.log", show_dialog=False)
        w.guard.install()
        w.ask_restore = lambda saved_at, original: pytest.fail("an unexpected question about restoring")
        made.append(w)
        return w

    yield make
    for w in made:
        w._can_continue = lambda: True
        w._recovery_timer.stop()
        w.close()
        w.guard.uninstall()


def edit_something(w, text="precious work"):
    w.state.add_zone(10, 10, 80, 12, name="Name")
    w.state.set_zone("Name", text=text)


# ----- when the copy is written -----


def test_a_window_without_a_recovery_folder_never_writes_one(make_window, tmp_path):
    w = make_window(recovery_dir=None)
    edit_something(w)
    assert w.write_recovery_copy() is False and not w._recovery_timer.isActive()
    assert not (tmp_path / "recovery").exists()


def test_a_clean_project_is_not_copied(make_window, rec):
    w = make_window()
    assert w.write_recovery_copy() is False and not has_recovery(rec)


def test_unsaved_work_is_copied_and_the_copy_holds_the_work(make_window, rec):
    w = make_window()
    edit_something(w)
    assert w.write_recovery_copy() is True and has_recovery(rec)
    assert read_recovery(rec).project.zones[0].text == "precious work"


def test_nothing_is_written_again_until_something_changes(make_window, rec):
    w = make_window()
    edit_something(w)
    assert w.write_recovery_copy() is True
    stamp = (rec / PROJECT_NAME).stat().st_mtime_ns
    assert w.write_recovery_copy() is False and (rec / PROJECT_NAME).stat().st_mtime_ns == stamp
    w.state.set_zone("Name", text="more work")
    assert w.write_recovery_copy() is True and read_recovery(rec).project.zones[0].text == "more work"


def test_an_undo_counts_as_a_change(make_window, rec):
    w = make_window()
    edit_something(w)
    w.write_recovery_copy()
    w.undo()
    assert w.write_recovery_copy() is True and read_recovery(rec).project.zones[0].text == ""


def test_the_timer_writes_the_copy_by_itself(make_window, rec, wait_until):
    w = make_window(recovery_ms=30)
    edit_something(w)
    assert wait_until(lambda: has_recovery(rec), seconds=10), "the timer never wrote a copy"


def test_the_timer_is_quiet_when_there_is_nothing_unsaved(make_window, rec, wait_until):
    w = make_window(recovery_ms=20)
    wait_until(lambda: False, seconds=0.3)
    assert not has_recovery(rec) and w.guard.count == 0


def test_the_default_interval_is_thirty_seconds(qapp, tmp_path):
    w = MainWindow(settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat), recovery_dir=tmp_path / "r")
    try:
        assert w._recovery_timer.interval() == 30_000 and w._recovery_timer.isActive()
    finally:
        w._recovery_timer.stop()
        w._can_continue = lambda: True
        w.close()


def test_writing_a_copy_is_quick_enough_to_do_while_typing(make_window):
    w = make_window()
    for i in range(30):
        w.state.add_zone(5, 5 + i, 40, 5, name=f"Z{i}")
        w.state.set_zone(f"Z{i}", text="some text " * 20)
    start = time.perf_counter()
    for i in range(10):
        w.state.set_zone("Z0", text=f"changed {i}")
        assert w.write_recovery_copy()
    assert (time.perf_counter() - start) / 10 < 0.25  # per copy, with the disk flush included


def test_a_copy_that_cannot_be_written_is_a_message_not_a_crash(make_window, tmp_path):
    blocker = tmp_path / "in_the_way"
    blocker.write_text("a file where the folder should be")
    w = make_window(recovery_dir=blocker / "recovery")
    edit_something(w)
    assert w.write_recovery_copy() is False
    assert "recovery copy" in w.statusBar().currentMessage() and w.guard.count == 0
    assert w.write_recovery_copy() is False  # and it keeps trying later, quietly


# ----- when the copy is removed -----


@pytest.fixture
def at_risk(make_window, rec):
    w = make_window()
    edit_something(w)
    assert w.write_recovery_copy() and has_recovery(rec)
    return w


def test_saving_removes_the_copy(at_risk, rec, tmp_path):
    at_risk.choose_save_path = lambda: tmp_path / "p"
    assert at_risk.save() and not has_recovery(rec)


def test_undoing_back_to_the_saved_state_removes_the_copy(make_window, rec, tmp_path):
    w = make_window()
    edit_something(w)
    w.choose_save_path = lambda: tmp_path / "p"
    w.save()
    w.state.set_zone("Name", text="changed")
    w.write_recovery_copy()
    assert has_recovery(rec)
    w.undo()  # exactly what is on disk again
    assert not w.state.dirty and not has_recovery(rec)


def test_opening_a_project_removes_the_copy(at_risk, rec, tmp_path):
    save_project(Project(zones=[Zone("Other", 5, 5, 40, 8)], base_dir=tmp_path), tmp_path / "o.json")
    at_risk._can_continue = lambda: True
    assert at_risk.state.open(tmp_path / "o.json") and not has_recovery(rec)


def test_starting_from_a_template_removes_the_old_copy_and_guards_the_new_work(at_risk, rec, tmp_path):
    Image.new("RGB", (100, 140), "white").save(tmp_path / "t.png")
    assert at_risk.state.new_from_template(tmp_path / "t.png")
    assert not has_recovery(rec)  # the old work is replaced
    assert at_risk.write_recovery_copy() and read_recovery(rec).project.template == str(tmp_path / "t.png")


def test_discarding_and_moving_on_removes_the_copy(at_risk, rec, tmp_path):
    save_project(Project(base_dir=tmp_path), tmp_path / "o.json")
    at_risk.ask_discard = lambda: "discard"
    at_risk.choose_open_path = lambda: tmp_path / "o.json"
    at_risk.open_project()
    assert not has_recovery(rec)


def test_cancelling_keeps_the_copy(at_risk, rec, tmp_path):
    at_risk.ask_discard = lambda: "cancel"
    at_risk.choose_open_path = lambda: pytest.fail("must not ask for a file after cancel")
    at_risk.open_project()
    assert has_recovery(rec) and at_risk.state.zone_names() == ["Name"]


def test_a_normal_close_removes_the_copy(at_risk, rec):
    at_risk.ask_discard = lambda: "discard"
    at_risk.close()
    assert not has_recovery(rec) and not at_risk._recovery_timer.isActive()


def test_saving_while_closing_removes_the_copy(at_risk, rec, tmp_path):
    at_risk.ask_discard = lambda: "save"
    at_risk.choose_save_path = lambda: tmp_path / "p"
    at_risk.close()
    assert not has_recovery(rec) and (tmp_path / "p.json").is_file()


def test_cancelling_the_close_keeps_the_copy_and_the_timer(at_risk, rec):
    at_risk.ask_discard = lambda: "cancel"
    at_risk.close()
    assert has_recovery(rec) and at_risk._recovery_timer.isActive()


# ----- the next start -----


def crash_with(w):
    """What a crash leaves: the copy on disk, and no clean-up (the window is simply abandoned)."""
    w._recovery_timer.stop()


def test_nothing_to_restore_asks_nothing(make_window, rec):
    w = make_window()
    assert w.offer_recovery() is False  # ask_restore would fail the test if it were called
    assert w.state.zone_names() == []


def test_after_a_crash_the_work_is_offered_and_comes_back(make_window, rec, tmp_path):
    first = make_window()
    edit_something(first, "three hours of typing")
    first.state.set_style(size_pt=18.0)
    first.write_recovery_copy()
    crash_with(first)

    second = make_window()
    asked = []
    second.ask_restore = lambda saved_at, original: asked.append((saved_at, original)) or True
    assert second.offer_recovery() is True
    assert len(asked) == 1 and isinstance(asked[0][0], datetime) and asked[0][1] is None
    assert second.state.zone("Name").text == "three hours of typing" and second.state.project.style.size_pt == 18.0
    assert second.state.dirty and second.state.path is None  # still unsaved, untitled
    assert "Restored" in second.statusBar().currentMessage()


def test_work_from_a_saved_file_is_restored_to_that_file(make_window, rec, tmp_path):
    save_project(Project(zones=[Zone("Name", 10, 10, 80, 12, text="on disk")], base_dir=tmp_path), tmp_path / "mine.json")
    first = make_window()
    first.state.open(tmp_path / "mine.json")
    first.state.set_zone("Name", text="edited but not saved")
    first.write_recovery_copy()
    crash_with(first)

    second = make_window()
    seen = []
    second.ask_restore = lambda saved_at, original: seen.append(original) or True
    assert second.offer_recovery()
    assert seen == [(tmp_path / "mine.json").resolve()] and second.state.path == (tmp_path / "mine.json").resolve()
    assert second.state.zone("Name").text == "edited but not saved" and second.state.dirty
    second.choose_save_path = lambda: pytest.fail("Save must write to the original file without asking")
    assert second.save()
    assert read_text_of(tmp_path / "mine.json") == "edited but not saved"


def read_text_of(path):
    from handwriting_sim.core.project import load_project

    return load_project(path).zones[0].text


def test_if_the_original_file_is_gone_the_work_comes_back_untitled(make_window, rec, tmp_path):
    save_project(Project(zones=[Zone("Name", 10, 10, 80, 12)], base_dir=tmp_path), tmp_path / "gone.json")
    first = make_window()
    first.state.open(tmp_path / "gone.json")
    first.state.set_zone("Name", text="rescued")
    first.write_recovery_copy()
    crash_with(first)
    (tmp_path / "gone.json").unlink()

    second = make_window()
    second.ask_restore = lambda saved_at, original: True
    assert second.offer_recovery() and second.state.path is None and second.state.zone("Name").text == "rescued"


def test_declining_removes_the_copy_and_starts_empty(make_window, rec):
    first = make_window()
    edit_something(first)
    first.write_recovery_copy()
    crash_with(first)
    second = make_window()
    second.ask_restore = lambda saved_at, original: False
    assert second.offer_recovery() is False and not has_recovery(rec) and second.state.zone_names() == []
    third = make_window()
    assert third.offer_recovery() is False  # and it is not offered again


def test_a_restored_project_is_copied_aside_again_at_once(make_window, rec):
    first = make_window()
    edit_something(first, "keep")
    first.write_recovery_copy()
    crash_with(first)
    second = make_window()
    second.ask_restore = lambda saved_at, original: True
    second.offer_recovery()
    assert has_recovery(rec) and read_recovery(rec).project.zones[0].text == "keep"  # a second crash still loses nothing


def test_a_damaged_copy_is_removed_with_a_message_and_never_offered(make_window, rec):
    rec.mkdir(parents=True)
    (rec / PROJECT_NAME).write_text('{"zones": [', encoding="utf-8")
    (rec / NOTE_NAME).write_text("{}", encoding="utf-8")
    w = make_window()
    assert w.offer_recovery() is False and not has_recovery(rec)
    assert "unreadable recovery copy" in w.statusBar().currentMessage() and w.guard.count == 0


def test_the_question_names_the_file_and_the_time(qapp, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    w = MainWindow(settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    seen = {}

    def question(parent, title, text, buttons, default):
        seen.update(text=text, default=default)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    assert w.ask_restore(datetime(2026, 12, 19, 14, 32), Path("forms/mine.json")) is True
    assert "did not close normally" in seen["text"] and "mine.json" in seen["text"] and "14:32" in seen["text"]
    assert seen["default"] == QMessageBox.StandardButton.Yes
    w.ask_restore(datetime(2026, 12, 19, 14, 32), None)
    assert "unsaved work from 14:32" in seen["text"]
    w._can_continue = lambda: True
    w.close()


def test_a_template_outside_the_recovery_folder_is_still_found_after_restoring(make_window, rec, tmp_path, wait_until):
    Image.new("RGB", (827, 1169), "white").save(tmp_path / "form.png")
    first = make_window()
    first.state.add_zone(10, 10, 80, 12, name="Name")
    first.state.set_template(tmp_path / "form.png")
    first.write_recovery_copy()
    crash_with(first)
    second = make_window()
    second.ask_restore = lambda saved_at, original: True
    second.offer_recovery()
    assert wait_until(lambda: second.manager.idle and second.manager.render_count >= 1)
    assert second.display.banner.isHidden() and second.guard.count == 0  # the template was found


# ----- start_up: what main() does after the window is open -----


def test_start_up_opens_the_given_project_when_nothing_is_to_be_restored(make_window, tmp_path):
    save_project(Project(zones=[Zone("Given", 5, 5, 40, 8)], base_dir=tmp_path), tmp_path / "g.json")
    w = make_window()
    start_up(w, str(tmp_path / "g.json"))
    assert w.state.zone_names() == ["Given"]


def test_start_up_prefers_the_lost_work_over_the_given_project(make_window, rec, tmp_path):
    save_project(Project(zones=[Zone("Given", 5, 5, 40, 8)], base_dir=tmp_path), tmp_path / "g.json")
    first = make_window()
    edit_something(first)
    first.write_recovery_copy()
    crash_with(first)
    second = make_window()
    second.ask_restore = lambda saved_at, original: True
    start_up(second, str(tmp_path / "g.json"))
    assert second.state.zone_names() == ["Name"]  # restored; the argument is not allowed to bury it


def test_start_up_with_a_declined_restore_opens_the_given_project(make_window, rec, tmp_path):
    save_project(Project(zones=[Zone("Given", 5, 5, 40, 8)], base_dir=tmp_path), tmp_path / "g.json")
    first = make_window()
    edit_something(first)
    first.write_recovery_copy()
    crash_with(first)
    second = make_window()
    second.ask_restore = lambda saved_at, original: False
    start_up(second, str(tmp_path / "g.json"))
    assert second.state.zone_names() == ["Given"]


def test_start_up_with_a_missing_project_still_leaves_a_working_window(make_window, tmp_path):
    w = make_window()
    start_up(w, str(tmp_path / "nothing.json"))
    assert "Cannot open" in w.statusBar().currentMessage() and w.state.zone_names() == [] and w.guard.count == 0


def test_the_whole_story_edit_crash_restart_restore_save(make_window, rec, tmp_path, wait_until):
    first = make_window()
    first.state.add_zone(20, 20, 100, 12, name="Name")
    first.state.set_zone("Name", text="Jane Example")
    first.state.add_zone(20, 50, 100, 12, name="Address")
    first.state.set_zone("Address", text="12 Sample Street")
    first.write_recovery_copy()
    crash_with(first)  # power cut

    second = make_window()
    second.ask_restore = lambda saved_at, original: True
    start_up(second, None)
    assert second.state.zone_names() == ["Name", "Address"] and second.state.dirty
    assert wait_until(lambda: second.manager.idle and second.manager.render_count >= 1)
    second.choose_save_path = lambda: tmp_path / "saved"
    assert second.save() and not has_recovery(rec) and not second.state.dirty
    assert read_text_of(tmp_path / "saved.json") == "Jane Example"
    assert second.guard.count == 0
