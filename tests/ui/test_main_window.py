import json
import sys
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QTest

from handwriting_sim.core.project import Project, Style, Zone, save_project
from handwriting_sim.ui.main_window import MainWindow

LEFT, NO_MOD = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


@pytest.fixture
def window(qapp, wait_until, tmp_path_factory):
    # A throw-away settings file, so the tests never touch the real per-machine settings.
    settings = QSettings(str(tmp_path_factory.mktemp("settings") / "s.ini"), QSettings.Format.IniFormat)
    w = MainWindow(delay_ms=10, settings=settings)
    w.resize(1200, 800)
    w.show()
    qapp.processEvents()
    yield w
    w._can_continue = lambda: True  # never leave a prompt open at teardown
    w.close()


def rendered(w, wait_until, count=1):
    assert wait_until(lambda: w.manager.render_count >= count and w.manager.idle)


def make_form(folder: Path) -> Path:
    Image.new("RGB", (827, 1169), "white").save(folder / "form.png")
    save_project(
        Project(
            dpi=100,
            template="form.png",
            style=Style(size_pt=12, jitter=0),
            zones=[Zone("Name", 40, 50, 100, 12, text="Jane Example")],
            base_dir=folder,
        ),
        folder / "p.json",
    )
    return folder / "p.json"


class Answer:
    """Stands in for the dialogs so no real window opens."""

    def __init__(self, window, **paths):
        self.asked = []
        for name, value in paths.items():
            setattr(window, name, lambda v=value, n=name: (self.asked.append(n), v)[1])


def test_the_window_starts_empty_and_clean(window):
    assert window.windowTitle() == "untitled - Handwriting Simulator"
    assert window.state.project.zones == [] and not window.state.dirty


def test_opening_a_project_shows_zones_and_renders_the_page(window, wait_until, tmp_path):
    path = make_form(tmp_path)
    Answer(window, choose_open_path=path)
    window.open_project()
    assert window.windowTitle() == "p.json - Handwriting Simulator"
    assert window.display.view.zone_rect_mm("Name") == pytest.approx((40, 50, 100, 12))
    assert window.editor.zones_tab.list.count() == 1
    rendered(window, wait_until)
    assert window.display.banner.isHidden() and "Page updated" in window.statusBar().currentMessage()


def test_a_change_in_the_editor_rerenders_and_marks_the_project_unsaved(window, wait_until, tmp_path):
    window.state.open(make_form(tmp_path))
    rendered(window, wait_until)
    before = window.manager.render_count
    window.editor.style_tab.form.size.setValue(20)
    rendered(window, wait_until, before + 1)
    assert window.windowTitle() == "p.json* - Handwriting Simulator"


def test_drawing_a_zone_selects_it_and_opens_the_text_box(window, wait_until, tmp_path):
    window.state.open(make_form(tmp_path))
    rendered(window, wait_until)
    v = window.display.view
    s = v.px_per_mm
    p1, p2 = v.mapFromScene(30 * s, 100 * s), v.mapFromScene(120 * s, 120 * s)
    QTest.mousePress(v.viewport(), LEFT, NO_MOD, p1)
    QTest.mouseMove(v.viewport(), p2)
    QTest.mouseRelease(v.viewport(), LEFT, NO_MOD, p2)
    assert window.state.selected == "Zone 1"
    assert window.editor.tabs.currentWidget() is window.editor.zones_tab
    window.editor.zones_tab.text.setPlainText("typed here")
    assert window.state.zone("Zone 1").text == "typed here"
    rendered(window, wait_until, 2)


def test_moving_a_zone_with_the_mouse_updates_the_editor_boxes(window, wait_until, tmp_path):
    window.state.open(make_form(tmp_path))
    rendered(window, wait_until)
    v = window.display.view
    s = v.px_per_mm
    p1, p2 = v.mapFromScene(90 * s, 56 * s), v.mapFromScene(100 * s, 66 * s)
    QTest.mousePress(v.viewport(), LEFT, NO_MOD, p1)
    QTest.mouseMove(v.viewport(), p2)
    QTest.mouseRelease(v.viewport(), LEFT, NO_MOD, p2)
    z = window.state.zone("Name")
    assert (z.x_mm, z.y_mm) == pytest.approx((50, 60), abs=0.6) and window.state.selected == "Name"
    assert window.editor.zones_tab.x.value() == pytest.approx(z.x_mm)


def test_text_that_does_not_fit_turns_the_zone_red_and_says_so(window, wait_until, tmp_path):
    window.state.open(make_form(tmp_path))
    rendered(window, wait_until)
    window.state.set_zone("Name", text="one\ntwo\nthree\nfour\nfive")
    rendered(window, wait_until, 2)
    assert window.display.view._zones["Name"].pen().color().name() == "#d62b2b"
    assert "Name" in window.statusBar().currentMessage()


def test_a_failed_render_shows_a_banner_and_keeps_going(window, wait_until, tmp_path):
    window.state.open(make_form(tmp_path))
    rendered(window, wait_until)
    window.state.set_template(str(tmp_path / "gone.png"))
    assert wait_until(lambda: not window.display.banner.isHidden())
    assert "not found" in window.display.banner.text()
    window.state.set_template(str(tmp_path / "form.png"))
    assert wait_until(lambda: window.display.banner.isHidden())


def test_a_refused_change_is_reported_in_the_status_bar(window):
    window.state.add_zone(150, 20, 50, 10)
    window.state.set_page_size(60, 60)
    assert "sticks out" in window.statusBar().currentMessage()


def test_new_from_template_image(window, wait_until, tmp_path):
    Image.new("RGB", (1700, 2200), "white").save(tmp_path / "scan.png")
    Answer(window, choose_template_path=tmp_path / "scan.png")
    window.new_from_template()
    assert (window.state.project.page_width_mm, window.state.project.page_height_mm) == (215.9, 279.4)
    assert window.state.dirty and window.state.path is None
    rendered(window, wait_until)
    assert window.display.banner.isHidden()


def test_cancelled_dialogs_change_nothing(window):
    Answer(window, choose_open_path=None, choose_template_path=None, choose_save_path=None, choose_export_path=None)
    window.open_project()
    window.new_from_template()
    assert window.save() is False and window.save_as() is False and window.export_png() is False
    assert window.state.path is None


def test_save_as_adds_the_json_ending_and_then_save_reuses_the_file(window, tmp_path):
    window.state.add_zone(10, 10, 50, 10)
    Answer(window, choose_save_path=tmp_path / "mine")
    assert window.save()
    assert (tmp_path / "mine.json").is_file() and window.windowTitle() == "mine.json - Handwriting Simulator"
    window.state.set_style(size_pt=18)
    assert window.windowTitle().startswith("mine.json*")
    Answer(window, choose_save_path=None)  # Save must not ask again now
    assert window.save() and not window.state.dirty
    assert json.loads((tmp_path / "mine.json").read_text(encoding="utf-8"))["style"]["size_pt"] == 18


def test_export_png_writes_a_page_with_the_right_size_and_dpi(window, tmp_path):
    window.state.open(make_form(tmp_path))
    Answer(window, choose_export_path=tmp_path / "out" / "page")
    assert window.export_png()
    out = tmp_path / "out" / "page.png"
    with Image.open(out) as image:
        assert image.size == (827, 1169) and round(image.info["dpi"][0]) == 100
    assert "Exported" in window.statusBar().currentMessage()


def test_export_reports_a_problem_instead_of_crashing(window, tmp_path):
    window.state.set_template(str(tmp_path / "gone.png"))
    Answer(window, choose_export_path=tmp_path / "x.png")
    assert window.export_png() is False
    assert "Could not export" in window.statusBar().currentMessage() and not (tmp_path / "x.png").exists()


@pytest.mark.parametrize("answer, opened", [("cancel", False), ("discard", True), ("save", True)])
def test_unsaved_changes_are_asked_about_before_opening_another_project(window, tmp_path, answer, opened):
    other = make_form(tmp_path)
    window.state.add_zone(10, 10, 50, 10, name="Mine")
    Answer(window, choose_open_path=other, choose_save_path=tmp_path / "saved.json")
    window.ask_discard = lambda: answer
    window.open_project()
    assert (window.state.path == other.resolve()) is opened
    assert (tmp_path / "saved.json").exists() is (answer == "save")


def test_a_failed_save_stops_the_open_so_nothing_is_lost(window, tmp_path):
    window.state.add_zone(10, 10, 50, 10, name="Mine")
    Answer(window, choose_open_path=make_form(tmp_path), choose_save_path=None)
    window.ask_discard = lambda: "save"
    window.open_project()  # the user cancels the Save As dialog
    assert window.state.zone_names() == ["Mine"]


def test_no_question_is_asked_when_nothing_changed(window, tmp_path):
    window.state.open(make_form(tmp_path))
    asked = []
    window.ask_discard = lambda: asked.append(1) or "cancel"
    assert window._can_continue() and asked == []


@pytest.mark.parametrize("answer, closes", [("cancel", False), ("discard", True)])
def test_closing_with_unsaved_changes_can_be_cancelled(window, answer, closes):
    window.state.add_zone(10, 10, 50, 10)
    window.ask_discard = lambda: answer
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() is closes


def test_a_bad_project_file_is_reported_and_the_old_one_stays(window, tmp_path):
    window.state.add_zone(10, 10, 50, 10, name="Mine")
    window.state.dirty_changed  # noqa: B018
    (tmp_path / "bad.json").write_text("{ nope", encoding="utf-8")
    window.state.open(tmp_path / "bad.json")
    assert "Cannot open" in window.statusBar().currentMessage() and window.state.zone_names() == ["Mine"]


def test_the_pointer_position_shows_in_the_status_bar(window):
    v = window.display.view
    QTest.mouseMove(v.viewport(), v.mapFromScene(100 * v.px_per_mm, 100 * v.px_per_mm))
    assert "mm" in window.cursor_label.text()


def test_the_view_menu_toggles_the_zone_boxes(window):
    window.state.add_zone(10, 10, 50, 10)
    assert window.display.view._zones["Zone 1"].isVisible()
    window.display.zones_box.setChecked(False)
    assert not window.display.view._zones["Zone 1"].isVisible()


def test_a_missing_pyside6_gives_a_friendly_message_and_exit_code_1(monkeypatch, capsys):
    import handwriting_sim.__main__ as entry

    monkeypatch.delitem(sys.modules, "handwriting_sim.ui.main_window")  # force a fresh import...
    for name in [n for n in sys.modules if n == "PySide6" or n.startswith("PySide6.")]:
        monkeypatch.setitem(sys.modules, name, None)  # ...that cannot find PySide6 at all
    assert entry.run([]) == 1
    assert "pip install" in capsys.readouterr().err
