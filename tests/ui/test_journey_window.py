"""0.7.0 release readiness, window side: the font search, the Delete key, and the whole user journey
from a template image to a printed page, driven through the real widgets."""

import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import QSettings, Qt
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from handwriting_sim.core.project import Project, Style, Zone, save_project
from handwriting_sim.ui import editor_panel
from handwriting_sim.ui.crash_guard import CrashGuard
from handwriting_sim.ui.editor_panel import BUILT_IN, FontChooser
from handwriting_sim.ui.main_window import MainWindow
from handwriting_sim.ui.render_manager import pil_to_qimage

LEFT, NO_MOD = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
FAKE_FONTS = (
    ("Arial Bold", "C:/fonts/arialbd.ttf"),
    ("Arial Regular", "C:/fonts/arial.ttf"),
    ("Ink Free Regular", "C:/fonts/Inkfree.ttf"),
    ("Segoe Print Regular", "C:/fonts/segoepr.ttf"),
)


# ----- R2: the searchable font box -----


@pytest.fixture
def chooser(qapp, monkeypatch):
    monkeypatch.setattr(editor_panel, "available_fonts", lambda: FAKE_FONTS)
    widget = FontChooser()
    widget.reported = []
    widget.changed.connect(widget.reported.append)
    widget.show()
    yield widget
    widget.close()


def names(chooser):
    return [chooser.combo.itemText(i) for i in range(chooser.combo.count())]


def test_the_list_shows_names_not_file_names_with_the_built_in_font_first(chooser):
    assert names(chooser) == [BUILT_IN, *[n for n, _ in FAKE_FONTS]]
    assert chooser.combo.itemData(3, Qt.ItemDataRole.ToolTipRole) == "C:/fonts/Inkfree.ttf"  # the path is one hover away
    assert chooser.combo.isEditable() and chooser.combo.lineEdit().placeholderText()


@pytest.mark.parametrize("typed, expected", [
    ("free", ["Ink Free Regular"]),      # the middle of a name, not just its start
    ("ARIAL", ["Arial Bold", "Arial Regular"]),  # any case
    ("print", ["Segoe Print Regular"]),
    ("zzz", []),
])
def test_typing_part_of_a_name_finds_the_fonts_that_contain_it(chooser, typed, expected):
    completer = chooser.combo.completer()
    completer.setCompletionPrefix(typed)
    model = completer.completionModel()
    found = [model.data(model.index(row, 0)) for row in range(model.rowCount())]
    assert found == expected


def test_choosing_from_the_list_reports_the_font_once(chooser):
    chooser.combo.setCurrentIndex(3)
    chooser.combo.activated.emit(3)
    chooser.combo.activated.emit(3)  # the same font again is not a change
    assert chooser.reported == ["C:/fonts/Inkfree.ttf"] and chooser.font() == "C:/fonts/Inkfree.ttf"
    chooser.combo.setCurrentIndex(0)
    chooser.combo.activated.emit(0)
    assert chooser.reported[-1] is None  # back to the built-in font


@pytest.mark.parametrize("typed", ["Arial Bold", "arial bold", "  ARIAL BOLD  "])
def test_typing_a_whole_name_and_pressing_enter_picks_that_font(chooser, typed):
    chooser.combo.lineEdit().setText(typed)
    chooser.combo.lineEdit().editingFinished.emit()
    assert chooser.reported == ["C:/fonts/arialbd.ttf"]
    assert chooser.combo.currentText() == "Arial Bold"  # shown with its proper spelling


def test_typing_something_that_is_not_a_font_puts_the_real_font_back(chooser):
    chooser.set_font("C:/fonts/Inkfree.ttf")
    chooser.combo.lineEdit().setText("no such font")
    chooser.combo.lineEdit().editingFinished.emit()
    assert chooser.reported == [] and chooser.font() == "C:/fonts/Inkfree.ttf"
    assert chooser.combo.currentText() == "Ink Free Regular"  # the box does not show a font that is not in use


def test_setting_a_font_from_the_project_is_silent_and_remembered(chooser):
    chooser.set_font("C:/fonts/arial.ttf")
    assert chooser.reported == [] and chooser.combo.currentText() == "Arial Regular"
    chooser.combo.activated.emit(chooser.combo.currentIndex())  # picking what is already shown changes nothing
    assert chooser.reported == []


def test_a_font_that_is_not_in_the_list_is_shown_as_custom_and_works_with_search(chooser):
    chooser.set_font("D:/mine/Odd Pen.ttf")
    assert chooser.combo.currentText() == "Custom: Odd Pen.ttf" and chooser.font() == "D:/mine/Odd Pen.ttf"
    chooser.set_font("C:/fonts/arial.ttf")
    assert not any(n.startswith("Custom:") for n in names(chooser))


# ----- R3: the Delete key -----


@pytest.fixture
def window(qapp, tmp_path):
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    w = MainWindow(delay_ms=5, settings=settings)
    w.resize(1200, 800)
    w.show()
    # A real modal dialog would wait for a person forever. Any test that reaches one fails at once instead.
    w.confirm_delete_zone = lambda name: pytest.fail(f"an unexpected question about deleting {name!r}")
    w.guard = CrashGuard(w, log_path=tmp_path / "guard.log", show_dialog=False)
    w.guard.install()
    yield w
    w._can_continue = lambda: True
    w.close()
    w.guard.uninstall()


def with_zones(w):
    w.state.add_zone(20, 20, 80, 10, name="Empty")
    w.state.add_zone(20, 40, 80, 10, name="Filled")
    w.state.set_zone("Filled", text="Jane Example")
    w.state.add_zone(20, 60, 80, 10, name="Blank")
    w.state.set_zone("Blank", text="  \n \t ")


def press(widget, key):
    QTest.keyClick(widget, key)


def test_delete_with_a_selected_zone_asks_the_window_to_delete_it(window):
    with_zones(window)
    asked, questions = [], []
    window.display.view.zone_delete_requested.connect(asked.append)
    window.confirm_delete_zone = lambda name: questions.append(name) or False  # keep the zone
    window.state.select("Filled")
    press(window.display.view, Qt.Key.Key_Delete)
    press(window.display.view, Qt.Key.Key_Backspace)
    assert asked == ["Filled", "Filled"] and questions == ["Filled", "Filled"]


def test_delete_with_nothing_selected_does_nothing(window):
    with_zones(window)
    asked = []
    window.display.view.zone_delete_requested.connect(asked.append)
    window.state.select(None)
    press(window.display.view, Qt.Key.Key_Delete)
    assert asked == [] and window.state.zone_names() == ["Empty", "Filled", "Blank"]


def test_an_empty_or_blank_zone_is_deleted_at_once_without_a_question(window):
    with_zones(window)
    window.confirm_delete_zone = lambda name: pytest.fail("must not ask for an empty zone")
    window.state.select("Empty")
    press(window.display.view, Qt.Key.Key_Delete)
    assert "Empty" not in window.state.zone_names() and window.state.selected is None
    window.state.select("Blank")  # only spaces, a newline and a tab: nothing would be lost
    press(window.display.view, Qt.Key.Key_Delete)
    assert window.state.zone_names() == ["Filled"]


def test_a_zone_with_text_is_kept_unless_the_user_says_yes(window):
    with_zones(window)
    asked = []
    window.confirm_delete_zone = lambda name: asked.append(name) or False
    window.state.select("Filled")
    press(window.display.view, Qt.Key.Key_Delete)
    assert asked == ["Filled"] and "Filled" in window.state.zone_names()
    assert window.state.zone("Filled").text == "Jane Example"  # nothing was lost
    window.confirm_delete_zone = lambda name: True
    press(window.display.view, Qt.Key.Key_Delete)
    assert "Filled" not in window.state.zone_names()


def test_the_question_names_the_zone_warns_there_is_no_undo_and_defaults_to_no(window, monkeypatch):
    seen = {}

    def question(parent, title, text, buttons, default):
        seen.update(text=text, default=default, buttons=buttons)
        return QMessageBox.StandardButton.No

    del window.confirm_delete_zone  # this test is about the real method, so drop the fixture's stand-in
    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    assert window.confirm_delete_zone("Filled") is False
    assert "Filled" in seen["text"] and "cannot be undone" in seen["text"]
    assert seen["default"] == QMessageBox.StandardButton.No  # pressing Enter by habit keeps the zone
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a: QMessageBox.StandardButton.Yes))
    assert window.confirm_delete_zone("Filled") is True


def test_deleting_a_zone_that_is_already_gone_is_harmless(window):
    assert window.request_delete_zone("Ghost") is False and window.guard.count == 0


def test_keys_typed_in_the_zone_text_box_never_delete_the_zone(window):
    with_zones(window)
    window.state.select("Filled")
    box = window.editor.zones_tab.text
    window.editor.show_zone_text()
    for key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
        press(box, key)
    assert window.state.zone_names() == ["Empty", "Filled", "Blank"] and window.guard.count == 0


def test_clicking_a_zone_selects_it_and_gives_the_display_the_keyboard(window, wait_until):
    with_zones(window)
    window.state.select(None)
    view = window.display.view
    s = view.px_per_mm
    QTest.mouseClick(view.viewport(), LEFT, NO_MOD, view.mapFromScene(60 * s, 45 * s))
    assert window.state.selected == "Filled"
    asked = []
    window.confirm_delete_zone = lambda name: asked.append(name) or False
    QTest.keyClick(view.viewport(), Qt.Key.Key_Delete)  # a key on the viewport must reach the view's handler
    assert asked == ["Filled"] and "Filled" in window.state.zone_names()
    window.confirm_delete_zone = lambda name: True
    press(view, Qt.Key.Key_Delete)
    assert "Filled" not in window.state.zone_names()


# ----- the whole journey -----


def make_form(path: Path):
    """A fake A4 form (827 x 1169 px): a heading and three printed boxes."""
    image = Image.new("RGB", (827, 1169), "white")
    draw = ImageDraw.Draw(image)
    draw.text((60, 40), "SAMPLE APPLICATION FORM", fill="black")
    for top in (200, 300, 400):
        draw.rectangle((220, top, 760, top + 70), outline="black", width=2)
    image.save(path)


def pdf_printer(path: Path) -> QPrinter:
    info = QPrinterInfo.printerInfo("Microsoft Print to PDF")  # answers at once; the default printer may take a minute
    printer = QPrinter(info, QPrinter.PrinterMode.HighResolution) if not info.isNull() else QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(path))
    return printer


def drag(view, a_mm, b_mm):
    s = view.px_per_mm
    p1, p2 = view.mapFromScene(a_mm[0] * s, a_mm[1] * s), view.mapFromScene(b_mm[0] * s, b_mm[1] * s)
    QTest.mousePress(view.viewport(), LEFT, NO_MOD, p1)
    QTest.mouseMove(view.viewport(), p2)
    QTest.mouseRelease(view.viewport(), LEFT, NO_MOD, p2)


def test_the_whole_journey_from_a_template_to_a_printed_page(window, wait_until, tmp_path):
    w = window
    make_form(tmp_path / "form.png")
    assert w.windowTitle() == "untitled - Handwriting Simulator" and not w.state.dirty

    # 1. start from the template image
    w.choose_template_path = lambda: tmp_path / "form.png"
    w.new_from_template()
    assert (w.state.project.page_width_mm, w.state.project.page_height_mm) == (210.0, 297.0) and w.state.dirty
    w.state.set_dpi(100)  # keep the test quick
    assert wait_until(lambda: w.manager.idle and w.manager.render_count >= 1)
    assert not w.display.view._page.pixmap().isNull() and w.display.banner.isHidden()

    # 2. draw two zones over the printed boxes and type into them
    drag(w.display.view, (57, 50), (193, 66))
    assert w.state.selected == "Zone 1" and w.editor.tabs.currentWidget() is w.editor.zones_tab
    w.editor.zones_tab.text.setPlainText("Jane Example")
    drag(w.display.view, (57, 76), (193, 92))
    w.editor.zones_tab.text.setPlainText("12 Sample Street, Exampleville")
    w.editor.zones_tab.name.setText("Address")
    w.editor.zones_tab.name.editingFinished.emit()
    assert w.state.zone_names() == ["Zone 1", "Address"]

    # 3. choose a font (the real list on this machine, or the built-in one) and a size
    chooser = w.editor.style_tab.form.font_chooser
    real = next((i for i in range(1, chooser.combo.count())), None)
    if real is not None:
        chooser.combo.setCurrentIndex(real)
        chooser.combo.activated.emit(real)
        assert w.state.project.style.font_path == chooser.combo.currentData()
    w.editor.style_tab.form.size.setValue(16)
    assert wait_until(lambda: w.manager.idle)
    assert w.state.project.style.size_pt == 16 and w.guard.count == 0

    # 4. the preview is exactly what an export gives
    w.choose_export_path = lambda: tmp_path / "out"
    assert w.export_png()
    with Image.open(tmp_path / "out.png") as exported:
        assert round(exported.info["dpi"][0]) == 100 and exported.size == (827, 1169)
        shown = w.display.view._page.pixmap().toImage().convertToFormat(pil_to_qimage(exported).format())
        assert shown == pil_to_qimage(exported)  # pixel for pixel, so what you see is what you print

    # 5. save, close, reopen: the same project comes back
    w.choose_save_path = lambda: tmp_path / "my project"  # no ending typed: .json is added
    assert w.save() and (tmp_path / "my project.json").is_file() and not w.state.dirty
    assert json.loads((tmp_path / "my project.json").read_text(encoding="utf-8"))["template"] == "form.png"  # relative
    before = w.state.project.to_dict()
    w.state.open(tmp_path / "my project.json")
    assert w.state.project.to_dict() == before and not w.state.dirty
    assert wait_until(lambda: w.manager.idle)

    # 6. PDF and print
    w.choose_pdf_path = lambda: tmp_path / "out.pdf"
    assert w.export_pdf() and (tmp_path / "out.pdf").read_bytes().startswith(b"%PDF")
    w.make_printer = lambda: pdf_printer(tmp_path / "printed.pdf")
    w.run_print_dialog = lambda printer: True
    assert w.print_page_now() and (tmp_path / "printed.pdf").read_bytes().startswith(b"%PDF")
    assert w.guard.count == 0, "something went wrong silently during the journey"


def test_a_project_saved_in_one_folder_opens_after_the_folder_is_moved(window, wait_until, tmp_path):
    import shutil

    make_form(tmp_path / "form.png")
    save_project(Project(dpi=100, template="form.png", zones=[Zone("A", 10, 10, 50, 10, text="Hi")], base_dir=tmp_path), tmp_path / "p.json")
    moved = tmp_path.parent / (tmp_path.name + "_moved")
    shutil.copytree(tmp_path, moved)
    assert window.state.open(moved / "p.json")
    assert wait_until(lambda: window.manager.idle and window.manager.render_count >= 1)
    assert window.display.banner.isHidden()  # the template was found next to the moved project
