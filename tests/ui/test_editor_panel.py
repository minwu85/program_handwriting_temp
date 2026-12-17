import pytest

from handwriting_sim.ui.editor_panel import BUILT_IN, EditorPanel, FontChooser, StyleForm
from handwriting_sim.ui.state import ProjectState


@pytest.fixture
def state(qapp):
    return ProjectState()


@pytest.fixture
def editor(state):
    e = EditorPanel(state)
    e.show()
    yield e
    e.close()


def test_the_editor_shows_the_project_values(editor, state):
    page = editor.page_tab
    assert page.width.value() == 210 and page.height.value() == 297 and page.dpi.value() == 300
    assert page.preset.currentText() == "A4"
    assert editor.style_tab.form.size.value() == state.project.style.size_pt


def test_page_widgets_change_the_state(editor, state):
    page = editor.page_tab
    page.dpi.setValue(150)
    assert state.project.dpi == 150
    page.seed.setValue(77)
    assert state.project.seed == 77
    page.preset.setCurrentText("A5")
    page._preset_chosen(0)
    assert (state.project.page_width_mm, state.project.page_height_mm) == (148.0, 210.0)
    assert page.width.value() == 148.0 and page.preset.currentText() == "A5"


def test_a_custom_size_switches_the_preset_to_custom(editor, state):
    editor.page_tab.width.setValue(100)
    assert state.project.page_width_mm == 100 and editor.page_tab.preset.currentText() == "Custom"


def test_new_seed_button_changes_the_seed_and_the_box(editor, state):
    state.set_seed(1)
    state.new_seed()
    assert editor.page_tab.seed.value() == state.project.seed


def test_a_refused_page_size_snaps_the_box_back(editor, state):
    state.add_zone(150, 20, 50, 10, name="Z")
    editor.page_tab.width.setValue(100)  # the zone would stick out
    assert state.project.page_width_mm == 210
    assert editor.page_tab.width.value() == 210  # the box shows the real value again, not the refused one


def test_clear_template(editor, state):
    state.set_template("C:/x/form.png")
    assert editor.page_tab.template_path.text().endswith("form.png")
    state.set_template(None)
    assert editor.page_tab.template_path.text() == ""


def test_style_widgets_change_the_state(editor, state):
    form = editor.style_tab.form
    form.size.setValue(22)
    form.spacing.setValue(2.0)
    form.jitter.setValue(0.5)
    assert (state.project.style.size_pt, state.project.style.line_spacing, state.project.style.jitter) == (22, 2.0, 0.5)
    assert form.jitter_slider.value() == 50


def test_jitter_slider_and_box_stay_together(editor, state):
    form = editor.style_tab.form
    form.jitter_slider.setValue(120)
    assert form.jitter.value() == pytest.approx(1.2) and state.project.style.jitter == pytest.approx(1.2)


def test_ink_colour_is_applied_and_shown(editor, state):
    form = editor.style_tab.form
    form.ink.set_colour("#ff0000")
    form.field_changed.emit("ink", form.ink.colour())
    assert state.project.style.ink == "#ff0000"
    state.set_style(ink="#00ff00")
    assert form.ink.colour() == "#00ff00"


def test_the_font_list_has_the_built_in_font_first_and_custom_fonts_are_shown(qapp):
    chooser = FontChooser()
    assert chooser.combo.itemText(0) == BUILT_IN and chooser.font() is None
    chooser.set_font("C:/somewhere/Odd Pen.ttf")
    assert chooser.combo.currentText() == "Custom: Odd Pen.ttf" and chooser.font() == "C:/somewhere/Odd Pen.ttf"
    chooser.set_font(None)
    assert chooser.font() is None and chooser.combo.findText("Custom: Odd Pen.ttf") < 0  # the extra entry is removed


def test_choosing_a_font_changes_the_state(editor, state):
    chooser = editor.style_tab.form.font_chooser
    chooser.set_font("C:/somewhere/pen.ttf")
    chooser.changed.emit(chooser.font())
    assert state.project.style.font_path == "C:/somewhere/pen.ttf"


def test_zones_tab_adds_lists_and_deletes(editor, state):
    zt = editor.zones_tab
    assert not zt.details.isEnabled()
    zt._add()
    zt._add()
    assert [zt.list.item(i).text() for i in range(zt.list.count())] == ["Zone 1", "Zone 2"]
    assert state.selected == "Zone 2" and zt.list.currentItem().text() == "Zone 2" and zt.details.isEnabled()
    assert zt.y.value() > 20  # a new zone does not land exactly on the previous one
    zt._delete()
    assert state.zone_names() == ["Zone 1"] and zt.list.count() == 1 and not zt.details.isEnabled()


def test_choosing_a_zone_in_the_list_selects_it_and_shows_its_values(editor, state):
    state.add_zone(10, 10, 60, 8, name="A")
    state.add_zone(30, 50, 70, 12, name="B")
    state.set_zone("A", text="alpha")
    zt = editor.zones_tab
    zt.list.setCurrentRow(0)
    assert state.selected == "A" and zt.text.toPlainText() == "alpha" and zt.x.value() == 10 and zt.w.value() == 60
    zt.list.setCurrentRow(1)
    assert state.selected == "B" and zt.x.value() == 30 and zt.text.toPlainText() == ""


def test_zone_fields_change_the_state(editor, state):
    state.add_zone(10, 10, 60, 8, name="A")
    zt = editor.zones_tab
    zt.text.setPlainText("hello\nworld")
    assert state.zone("A").text == "hello\nworld"
    zt.x.setValue(25)
    assert state.zone("A").x_mm == 25
    zt.valign.setCurrentText("middle")
    zt.valign.activated.emit(zt.valign.currentIndex())
    assert state.zone("A").valign == "middle"
    zt.name.setText("Renamed")
    zt.name.editingFinished.emit()
    assert state.zone_names() == ["Renamed"] and state.selected == "Renamed" and zt.list.item(0).text() == "Renamed"


def test_a_refused_rename_puts_the_old_name_back(editor, state):
    state.add_zone(10, 10, 60, 8, name="A")
    state.add_zone(10, 30, 60, 8, name="B")
    zt = editor.zones_tab
    zt.name.setText("A")  # taken by the other zone
    zt.name.editingFinished.emit()
    assert state.zone_names() == ["A", "B"] and zt.name.text() == "B"


def test_typing_in_the_text_box_keeps_the_cursor(editor, state):
    state.add_zone(10, 10, 60, 8, name="A")
    zt = editor.zones_tab
    zt.text.setPlainText("abc")
    zt.text.moveCursor(zt.text.textCursor().MoveOperation.Start)
    zt.text.insertPlainText("X")  # a state refresh must not reset the text and move the cursor
    assert zt.text.toPlainText() == "Xabc" and zt.text.textCursor().position() == 1


def test_a_move_made_in_the_display_shows_in_the_boxes(editor, state):
    state.add_zone(10, 10, 60, 8, name="A")
    state.set_zone_box("A", 33, 44, 55, 6)
    zt = editor.zones_tab
    assert (zt.x.value(), zt.y.value(), zt.w.value(), zt.h.value()) == (33, 44, 55, 6)


def test_zone_style_overrides_follow_the_ticks(editor, state):
    state.set_style(size_pt=14)
    state.add_zone(10, 10, 60, 8, name="A")
    zt = editor.zones_tab
    form = zt.overrides
    assert not form._ticks["size_pt"].isChecked() and not form.size.isEnabled() and form.size.value() == 14
    form._ticks["size_pt"].setChecked(True)  # ticking starts from what is shown, so nothing jumps
    assert state.zone("A").style == {"size_pt": 14} and form.size.isEnabled()
    form.size.setValue(30)
    assert state.zone("A").style == {"size_pt": 30}
    form._ticks["size_pt"].setChecked(False)
    assert state.zone("A").style == {} and form.size.value() == 14


def test_project_style_changes_show_in_unticked_zone_rows(editor, state):
    state.add_zone(10, 10, 60, 8, name="A")
    state.set_style(size_pt=19)
    assert editor.zones_tab.overrides.size.value() == 19


def test_opening_a_project_rebuilds_the_editor(editor, state, tmp_path):
    state.add_zone(10, 10, 60, 8, name="A")
    state.set_style(size_pt=21)
    state.save(tmp_path / "p.json")
    other = ProjectState()
    e2 = EditorPanel(other)
    other.open(tmp_path / "p.json")
    assert e2.zones_tab.list.count() == 1 and e2.style_tab.form.size.value() == 21
    e2.close()


def test_style_form_without_overrides_has_no_ticks(qapp):
    form = StyleForm(overridable=False)
    assert form._ticks == {}
    form.set_style({"font_path": None, "size_pt": 12, "line_spacing": 1.5, "ink": "#000000", "jitter": 0.4})
    assert form.value_of("size_pt") == 12 and form.value_of("jitter") == pytest.approx(0.4)
