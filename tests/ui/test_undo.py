"""0.8.0: undo and redo of every edit, and the missing-character warning in the window."""

import time

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest

from handwriting_sim.core.project import Project, Style, Zone, save_project
from handwriting_sim.ui import state as state_module
from handwriting_sim.ui.crash_guard import CrashGuard
from handwriting_sim.ui.main_window import MainWindow
from handwriting_sim.ui.state import HISTORY_LIMIT, ProjectState

CTRL = Qt.KeyboardModifier.ControlModifier


@pytest.fixture
def state(qapp):
    s = ProjectState()
    s.errors = []
    s.error.connect(s.errors.append)
    return s


@pytest.fixture
def clock(monkeypatch):
    """A clock the tests move by hand, so merging does not depend on how fast the machine is."""
    now = [1000.0]
    monkeypatch.setattr(state_module.time, "monotonic", lambda: now[0])
    return now


def zone_texts(s):
    return {z.name: z.text for z in s.project.zones}


# ----- the history in the state -----


def test_a_new_state_has_nothing_to_undo_or_redo(state):
    assert not state.can_undo and not state.can_redo
    assert state.undo() is False and state.redo() is False


def test_undo_and_redo_of_adding_a_zone(state):
    state.add_zone(10, 10, 50, 10, name="A")
    assert state.can_undo and not state.can_redo
    assert state.undo() and state.zone_names() == [] and state.can_redo
    assert state.redo() and state.zone_names() == ["A"] and not state.can_redo


def test_undo_of_a_delete_brings_back_the_zone_with_its_text_and_style(state):
    state.add_zone(10, 10, 50, 10, name="A")
    state.set_zone("A", text="Jane Example", valign="middle")
    state.set_zone_style("A", "size_pt", 20.0)
    state.delete_zone("A")
    assert state.zone_names() == []
    state.undo()
    zone = state.zone("A")
    assert (zone.text, zone.valign, zone.style["size_pt"]) == ("Jane Example", "middle", 20.0)
    assert (zone.x_mm, zone.width_mm) == (10, 50)


@pytest.mark.parametrize("name, do, check", [
    ("rename", lambda s: s.rename_zone("A", "B"), lambda s: s.zone_names() == ["A"]),
    ("box", lambda s: s.set_zone_box("A", 20, 20, 60, 12), lambda s: (s.zone("A").x_mm, s.zone("A").width_mm) == (10, 50)),
    ("zone text", lambda s: s.set_zone("A", text="new"), lambda s: s.zone("A").text == ""),
    ("zone style", lambda s: s.set_zone_style("A", "jitter", 2.0), lambda s: "jitter" not in s.zone("A").style),
    ("style", lambda s: s.set_style(size_pt=30.0), lambda s: s.project.style.size_pt == Style().size_pt),
    ("dpi", lambda s: s.set_dpi(150), lambda s: s.project.dpi == Project().dpi),
    ("seed", lambda s: s.set_seed(99), lambda s: s.project.seed == Project().seed),
    ("page size", lambda s: s.set_page_size(100, 150), lambda s: (s.project.page_width_mm, s.project.page_height_mm) == (210.0, 297.0)),
    ("template", lambda s: s.set_template("x.png"), lambda s: s.project.template is None),
])
def test_every_kind_of_change_can_be_undone_and_redone(state, name, do, check):
    state.add_zone(10, 10, 50, 10, name="A")
    state.set_dirty_baseline = None
    state._reset_history(clean=True)  # start counting from here
    assert do(state), state.errors
    after = state.project.to_dict()
    assert state.undo() and check(state)
    assert state.redo() and state.project.to_dict() == after


def test_a_refused_change_leaves_no_step_behind(state):
    state.add_zone(10, 10, 50, 10, name="A")
    before = len(state._undo)
    assert state.set_dpi(10) is False and state.errors  # outside the allowed range
    assert state.set_zone_box("A", 10, 10, 0, 0) is False
    assert len(state._undo) == before and state.project.dpi == Project().dpi


def test_a_new_edit_after_an_undo_ends_the_redo_list(state):
    state.add_zone(10, 10, 50, 10, name="A")
    state.add_zone(10, 30, 50, 10, name="B")
    state.undo()
    assert state.can_redo
    state.add_zone(10, 50, 50, 10, name="C")
    assert not state.can_redo and state.zone_names() == ["A", "C"]


def test_undo_goes_back_one_step_at_a_time_in_order(state):
    for name in "ABC":
        state.add_zone(10, 10, 50, 10, name=name)
    seen = []
    while state.undo():
        seen.append(state.zone_names())
    assert seen == [["A", "B"], ["A"], []]
    redone = []
    while state.redo():
        redone.append(state.zone_names())
    assert redone == [["A"], ["A", "B"], ["A", "B", "C"]]


def test_only_the_last_hundred_steps_are_kept(state):
    for i in range(HISTORY_LIMIT + 30):
        state.add_zone(10, 10, 20, 5, name=f"Z{i}")
    undone = 0
    while state.undo():
        undone += 1
    assert undone == HISTORY_LIMIT and len(state.zone_names()) == 30


def test_a_big_project_with_a_full_history_stays_small_enough(state):
    for i in range(HISTORY_LIMIT):
        state.add_zone(10, 10, 20, 5, name=f"Z{i}")
        state.set_zone(f"Z{i}", text="x" * 2000)
    import pickle

    assert len(pickle.dumps(state._undo)) < 50_000_000  # a full history of a heavy project is far below this


# ----- merging quick edits -----


def test_typing_in_one_zone_is_one_step_not_one_per_letter(state, clock):
    state.add_zone(10, 10, 50, 10, name="A")
    state._last_key = None
    for i, text in enumerate(["H", "He", "Hel", "Hell", "Hello"]):
        clock[0] += 0.2
        state.set_zone("A", text=text)
    assert state.undo() and zone_texts(state) == {"A": ""}  # one Ctrl+Z removes the whole word
    assert state.redo() and zone_texts(state) == {"A": "Hello"}


def test_a_pause_starts_a_new_step(state, clock):
    state.add_zone(10, 10, 50, 10, name="A")
    state.set_zone("A", text="one")
    clock[0] += 5  # longer than the merge time
    state.set_zone("A", text="one two")
    state.undo()
    assert zone_texts(state) == {"A": "one"}


def test_typing_in_two_zones_stays_two_steps(state, clock):
    state.add_zone(10, 10, 50, 10, name="A")
    state.add_zone(10, 30, 50, 10, name="B")
    state.set_zone("A", text="aaa")
    clock[0] += 0.1
    state.set_zone("B", text="bbb")
    state.undo()
    assert zone_texts(state) == {"A": "aaa", "B": ""}
    state.undo()
    assert zone_texts(state) == {"A": "", "B": ""}


def test_different_kinds_of_edit_are_never_merged(state, clock):
    state.add_zone(10, 10, 50, 10, name="A")
    state.set_zone("A", text="hi")
    clock[0] += 0.1
    state.set_zone("A", valign="middle")  # same zone, different field
    clock[0] += 0.1
    state.set_style(size_pt=20.0)
    clock[0] += 0.1
    state.set_style(ink="#ff0000")  # same object (style) but a different field
    steps = 0
    while state.undo():
        steps += 1
    assert steps == 5  # add, text, valign, size, ink


def test_dragging_a_box_is_one_step(state, clock):
    state.add_zone(10, 10, 50, 10, name="A")
    state._last_key = None
    for x in range(11, 31):
        clock[0] += 0.02
        state.set_zone_box("A", x, 10, 50, 10)
    state.undo()
    assert state.zone("A").x_mm == 10


def test_an_add_or_delete_in_between_breaks_a_merge(state, clock):
    state.add_zone(10, 10, 50, 10, name="A")
    state.set_zone("A", text="one")
    state.add_zone(10, 30, 50, 10, name="B")
    state.set_zone("A", text="one two")
    state.undo()
    assert zone_texts(state) == {"A": "one", "B": ""}


# ----- the "unsaved" marker follows the saved state -----


def test_undoing_back_to_the_saved_state_is_clean_again(state, tmp_path):
    state.add_zone(10, 10, 50, 10, name="A")
    assert state.save(tmp_path / "p.json") and not state.dirty
    state.set_zone("A", text="changed")
    assert state.dirty
    state.undo()
    assert not state.dirty
    state.redo()
    assert state.dirty


def test_saving_in_the_middle_of_the_history_marks_that_state_clean(state, tmp_path):
    state.add_zone(10, 10, 50, 10, name="A")
    state.add_zone(10, 30, 50, 10, name="B")
    state.save(tmp_path / "p.json")
    state.add_zone(10, 50, 50, 10, name="C")
    state.undo()
    assert not state.dirty and state.zone_names() == ["A", "B"]
    state.undo()
    assert state.dirty  # one more step back is no longer what is on disk


def test_an_edit_right_after_saving_is_its_own_step(state, clock, tmp_path):
    state.add_zone(10, 10, 50, 10, name="A")
    state.set_zone("A", text="one")
    state.save(tmp_path / "p.json")
    state.set_zone("A", text="one two")  # same kind and moments later: still a new step after a save
    state.undo()
    assert zone_texts(state) == {"A": "one"} and not state.dirty


def test_opening_or_starting_a_project_clears_the_history(state, tmp_path):
    state.add_zone(10, 10, 50, 10, name="A")
    save_project(Project(zones=[Zone("Other", 5, 5, 40, 8)], base_dir=tmp_path), tmp_path / "o.json")
    assert state.can_undo
    assert state.open(tmp_path / "o.json")
    assert not state.can_undo and not state.can_redo and not state.dirty
    state.set_zone("Other", text="x")
    state.undo()
    assert not state.dirty  # back to exactly what was opened


def test_new_from_template_clears_the_history(state, tmp_path):
    from PIL import Image

    Image.new("RGB", (100, 140), "white").save(tmp_path / "t.png")
    state.add_zone(10, 10, 50, 10, name="A")
    assert state.new_from_template(tmp_path / "t.png")
    assert not state.can_undo and state.dirty


def test_a_failed_open_keeps_the_history(state, tmp_path):
    state.add_zone(10, 10, 50, 10, name="A")
    assert state.open(tmp_path / "missing.json") is False
    assert state.can_undo and state.zone_names() == ["A"]


def test_the_selection_is_dropped_only_when_its_zone_is_gone(state):
    state.add_zone(10, 10, 50, 10, name="A")
    state.add_zone(10, 30, 50, 10, name="B")
    state.select("B")
    state.undo()  # B is removed
    assert state.selected is None
    state.redo()
    state.select("A")
    state.set_zone("A", text="x")
    state.undo()
    assert state.selected == "A"


def test_signals_announce_each_change_of_the_history_and_the_pages(state):
    seen = []
    state.history_changed.connect(lambda: seen.append("history"))
    state.page_changed.connect(lambda: seen.append("page"))
    state.zones_changed.connect(lambda: seen.append("zones"))
    state.changed.connect(lambda: seen.append("changed"))
    state.add_zone(10, 10, 50, 10, name="A")
    seen.clear()
    state.undo()
    assert {"history", "page", "zones", "changed"} <= set(seen)


# ----- the window -----


@pytest.fixture
def window(qapp, tmp_path):
    w = MainWindow(delay_ms=5, settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    w.resize(1200, 800)
    w.state.project.dpi = 100  # smaller pages, so the many renders in these tests are quick
    w.show()
    w.activateWindow()
    w.confirm_delete_zone = lambda name: True
    w.guard = CrashGuard(w, log_path=tmp_path / "guard.log", show_dialog=False)
    w.guard.install()
    yield w
    w._can_continue = lambda: True
    w.close()
    w.guard.uninstall()


def test_the_edit_menu_has_undo_and_redo_that_follow_the_history(window):
    titles = [a.text() for a in window.menuBar().actions()]
    assert titles.index("&Edit") == titles.index("&File") + 1
    assert not window.action_undo.isEnabled() and not window.action_redo.isEnabled()
    window.state.add_zone(10, 10, 50, 10, name="A")
    assert window.action_undo.isEnabled() and not window.action_redo.isEnabled()
    window.undo()
    assert not window.action_undo.isEnabled() and window.action_redo.isEnabled()
    window.redo()
    assert window.action_undo.isEnabled() and window.state.zone_names() == ["A"]


def test_the_shortcuts_are_the_usual_ones(window):
    assert window.action_undo.shortcut().toString() == "Ctrl+Z"
    assert sorted(s.toString() for s in window.action_redo.shortcuts()) == ["Ctrl+Shift+Z", "Ctrl+Y"]


def test_undo_with_nothing_to_undo_says_so(window):
    window.undo()
    window.redo()
    assert window.statusBar().currentMessage() == "Nothing to redo."
    assert window.guard.count == 0


def test_a_mistaken_delete_costs_one_ctrl_z(window, wait_until):
    state = window.state
    state.add_zone(20, 20, 80, 10, name="Name")
    state.set_zone("Name", text="Jane Example")
    state.select("Name")
    QTest.keyClick(window.display.view, Qt.Key.Key_Delete)
    assert state.zone_names() == []
    assert wait_until(window.isActiveWindow), "the window never became active, so shortcuts cannot work"
    QTest.keyClick(window, Qt.Key.Key_Z, CTRL)  # the real shortcut
    assert state.zone_names() == ["Name"] and state.zone("Name").text == "Jane Example"
    assert wait_until(lambda: window.manager.idle) and window.guard.count == 0


def test_undo_updates_everything_that_shows_the_project(window, wait_until):
    state = window.state
    state.add_zone(20, 20, 80, 10, name="A")
    state.set_style(size_pt=30.0)
    form = window.editor.style_tab.form
    assert form.size.value() == 30.0
    window.undo()
    assert form.size.value() == Style().size_pt  # the Style tab shows the restored value
    window.undo()
    assert window.display.view.zone_rect_mm("A") is None  # the zone box is gone from the Display
    window.redo()
    assert window.display.view.zone_rect_mm("A") is not None
    assert window.editor.zones_tab.list.count() == 1
    assert wait_until(lambda: window.manager.idle) and window.guard.count == 0


def test_undo_shows_the_zone_text_that_was_restored(window):
    state = window.state
    state.add_zone(20, 20, 80, 10, name="A")
    state.set_zone("A", text="first")
    window.state._last_key = None
    state.select("A")
    window.editor.show_zone_text()
    assert window.editor.zones_tab.text.toPlainText() == "first"
    window.undo()
    assert window.editor.zones_tab.text.toPlainText() == ""


def test_ctrl_z_in_the_zone_text_box_undoes_the_box_text_not_the_project(window):
    state = window.state
    state.add_zone(20, 20, 80, 10, name="A")
    state.select("A")
    window.editor.show_zone_text()
    box = window.editor.zones_tab.text
    box.setFocus()
    QTest.keyClicks(box, "typed")
    assert state.zone("A").text == "typed"
    QTest.keyClick(box, Qt.Key.Key_Z, CTRL)
    assert "A" in state.zone_names()  # the zone itself was not undone out from under the cursor


def test_the_title_shows_unsaved_changes_and_undo_can_clear_them(window, tmp_path):
    window.state.add_zone(10, 10, 50, 10, name="A")
    window.choose_save_path = lambda: tmp_path / "p"
    assert window.save() and not window.windowTitle().startswith("p.json*")
    window.state.set_zone("A", text="x")
    assert "*" in window.windowTitle()
    window.undo()
    assert "*" not in window.windowTitle()


# ----- the missing-character warning in the window -----


def test_typing_characters_the_font_cannot_draw_is_reported_and_the_zone_is_marked(window, wait_until):
    state = window.state
    state.add_zone(20, 20, 100, 12, name="Name")
    state.set_zone("Name", text="Jane 中文")
    assert wait_until(lambda: window.manager.idle and window.manager.render_count >= 1)
    message = window.statusBar().currentMessage()
    assert "'Name'" in message and "中 文" in message and "Choose another font" in message
    assert window.display.view._missing == {"Name"}


def test_fixing_the_text_clears_the_warning(window, wait_until):
    state = window.state
    state.add_zone(20, 20, 100, 12, name="Name")
    state.set_zone("Name", text="Jane 中")
    assert wait_until(lambda: window.manager.idle and window.display.view._missing == {"Name"})
    state.set_zone("Name", text="Jane")
    assert wait_until(lambda: window.manager.idle and window.display.view._missing == set())
    assert "Page updated" in window.statusBar().currentMessage()


def test_missing_characters_are_said_before_overflow(window, wait_until):
    state = window.state
    state.add_zone(20, 20, 12, 3, name="Tiny")  # far too small for this text
    state.set_zone("Tiny", text="中文 and a lot more text that cannot fit")
    assert wait_until(lambda: window.manager.idle and "Tiny" in window.display.view._overflow)
    assert "cannot draw" in window.statusBar().currentMessage()


def test_opening_another_project_clears_the_old_warning(window, wait_until, tmp_path):
    window.state.add_zone(20, 20, 100, 12, name="Name")
    window.state.set_zone("Name", text="中")
    assert wait_until(lambda: window.manager.idle and window.display.view._missing == {"Name"})
    save_project(Project(zones=[Zone("Fine", 5, 5, 60, 10, text="ok")], base_dir=tmp_path), tmp_path / "o.json")
    window._can_continue = lambda: True
    window.state.open(tmp_path / "o.json")
    assert window.display.view._missing == set()
    assert wait_until(lambda: window.manager.idle) and window._missing == {}


def test_the_warning_look_is_a_dashed_red_outline_unless_the_zone_also_overflows(window):
    window.state.add_zone(20, 20, 100, 12, name="Name")
    view = window.display.view
    view.set_missing(["Name"])
    pen = view._zones["Name"].pen()
    assert pen.style() == Qt.PenStyle.DashLine and pen.color().name() == "#d62b2b"
    view.set_overflow(["Name"])
    assert view._zones["Name"].pen().style() == Qt.PenStyle.SolidLine  # a cut text is the more urgent sign
    view.set_missing([])
    view.set_overflow([])
    assert view._zones["Name"].pen().color().name() != "#d62b2b"


def test_printing_a_page_with_boxes_says_so(window, tmp_path):
    from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

    window.state.add_zone(20, 20, 100, 12, name="Name")
    window.state.set_zone("Name", text="中")
    info = QPrinterInfo.printerInfo("Microsoft Print to PDF")  # answers at once; the default printer may take a minute
    printer = QPrinter(info, QPrinter.PrinterMode.HighResolution) if not info.isNull() else QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "p.pdf"))
    window.make_printer = lambda: printer
    window.run_print_dialog = lambda p: True
    assert window.print_page_now()
    assert "Printed, but" in window.statusBar().currentMessage() and "cannot draw" in window.statusBar().currentMessage()
