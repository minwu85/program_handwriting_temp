"""0.6.0 stabilisation, window side: the Editor, the state and the file must agree on what is allowed,
and a value from a file must never break the Editor. Finding numbers refer to docs/dev_log.md."""

import pytest
from PIL import Image
from PySide6.QtCore import QSettings

from handwriting_sim.core.project import (
    DPI_MAX,
    DPI_MIN,
    EDGE_TOLERANCE_MM,
    JITTER_MAX,
    LINE_SPACING_MAX,
    LINE_SPACING_MIN,
    PAGE_MM_MAX,
    PAGE_MM_MIN,
    SEED_MAX,
    SIZE_PT_MAX,
    SIZE_PT_MIN,
    ZONE_MIN_MM,
    Project,
    Style,
    Zone,
    save_project,
)
from handwriting_sim.ui.crash_guard import CrashGuard
from handwriting_sim.ui.editor_panel import EditorPanel
from handwriting_sim.ui.state import ProjectState


class Errors:
    """Collects the messages the state reports."""

    def __init__(self, state):
        self.messages: list[str] = []
        state.error.connect(self.messages.append)


@pytest.fixture
def guard(tmp_path):
    """Any exception that escapes from a Qt handler during the test is counted here."""
    g = CrashGuard(None, log_path=tmp_path / "guard.log", show_dialog=False)
    g.install()
    yield g
    g.uninstall()


@pytest.fixture
def state(qapp):
    return ProjectState()


@pytest.fixture
def editor(state, guard):
    e = EditorPanel(state)
    e.show()
    yield e
    e.close()


# ----- finding 8: the Editor and the validation use the same limits -----


def test_the_editor_ranges_are_the_validation_limits(editor):
    page, style, zones = editor.page_tab, editor.style_tab.form, editor.zones_tab
    assert (page.width.minimum(), page.width.maximum()) == (PAGE_MM_MIN, PAGE_MM_MAX)
    assert (page.height.minimum(), page.height.maximum()) == (PAGE_MM_MIN, PAGE_MM_MAX)
    assert (page.dpi.minimum(), page.dpi.maximum()) == (DPI_MIN, DPI_MAX)
    assert (page.seed.minimum(), page.seed.maximum()) == (0, SEED_MAX)
    assert (style.size.minimum(), style.size.maximum()) == (SIZE_PT_MIN, SIZE_PT_MAX)
    assert (style.spacing.minimum(), style.spacing.maximum()) == (LINE_SPACING_MIN, LINE_SPACING_MAX)
    assert (style.jitter.minimum(), style.jitter.maximum()) == (0, JITTER_MAX)
    assert style.jitter_slider.maximum() == round(JITTER_MAX * 100)
    assert (zones.w.minimum(), zones.h.minimum()) == (ZONE_MIN_MM, ZONE_MIN_MM)
    assert (zones.x.minimum(), zones.y.minimum()) == (-EDGE_TOLERANCE_MM, -EDGE_TOLERANCE_MM)
    assert zones.overrides.size.maximum() == SIZE_PT_MAX and zones.overrides.jitter.maximum() == JITTER_MAX


def test_values_at_the_limits_show_exactly_and_editing_one_field_changes_nothing_else(editor, state):
    state.set_page_size(PAGE_MM_MIN, 100)
    state.set_dpi(DPI_MIN)
    state.set_style(size_pt=SIZE_PT_MAX, line_spacing=LINE_SPACING_MAX, jitter=JITTER_MAX)
    state.add_zone(1, 1, 10, 10, name="Z")
    state.set_zone_box("Z", 0.0, 0.0, ZONE_MIN_MM, 0.5)
    page, form, zones = editor.page_tab, editor.style_tab.form, editor.zones_tab
    assert (page.width.value(), page.dpi.value()) == (PAGE_MM_MIN, DPI_MIN)
    assert (form.size.value(), form.spacing.value(), form.jitter.value()) == (SIZE_PT_MAX, LINE_SPACING_MAX, JITTER_MAX)
    assert (zones.w.value(), zones.h.value()) == (ZONE_MIN_MM, 0.5)  # shown as they are, not clamped
    before = state.project.to_dict()
    zones.x.setValue(5.0)  # editing x used to rewrite a thin zone's width to the old 2 mm minimum
    after = state.project.to_dict()
    assert after["zones"][0]["width_mm"] == ZONE_MIN_MM and after["zones"][0]["height_mm"] == 0.5
    assert after["zones"][0]["x_mm"] == 5.0
    assert {k: v for k, v in after.items() if k != "zones"} == {k: v for k, v in before.items() if k != "zones"}


# ----- finding 3: a seed outside 32 bits can no longer reach the Editor -----


@pytest.mark.parametrize("seed", [10**30, SEED_MAX + 1, -1, -4])
def test_a_bad_seed_is_refused_and_the_editor_keeps_working(editor, state, guard, seed):
    errors = Errors(state)
    state.set_seed(7)
    assert state.set_seed(seed) is False
    assert state.project.seed == 7 and editor.page_tab.seed.value() == 7
    assert errors.messages and "seed" in errors.messages[0]
    state.set_dpi(200)  # later refreshes still run
    assert editor.page_tab.dpi.value() == 200 and guard.count == 0


def test_the_largest_seed_works_in_the_editor(editor, state, guard):
    assert state.set_seed(SEED_MAX) and editor.page_tab.seed.value() == SEED_MAX and guard.count == 0


def test_a_project_file_with_a_huge_seed_is_refused_when_opened(state, tmp_path):
    data = Project(dpi=100).to_dict()
    data["seed"] = 10**30
    path = tmp_path / "p.json"
    path.write_text(__import__("json").dumps(data), encoding="utf-8")
    errors = Errors(state)
    assert state.open(path) is False
    assert errors.messages and "seed" in errors.messages[0] and state.path is None


def test_the_pixel_cap_applies_to_changes_made_in_the_window(editor, state, guard):
    errors = Errors(state)
    assert state.set_page_size(2000, 2000) is False  # at the default 300 DPI this is already 556 million pixels
    assert state.set_dpi(DPI_MIN) and state.set_page_size(2000, 2000)  # at 50 DPI it is fine (15 million)
    assert state.set_dpi(DPI_MAX) is False  # back to 1200 DPI would be tens of billions of pixels
    assert state.project.dpi == DPI_MIN and editor.page_tab.dpi.value() == DPI_MIN
    assert any("million pixels" in m for m in errors.messages) and guard.count == 0


@pytest.mark.parametrize("call", [
    lambda s: s.set_style(size_pt=float("nan")),
    lambda s: s.set_style(jitter=100),
    lambda s: s.set_style(line_spacing=0),
    lambda s: s.set_page_size(float("inf"), 100),
    lambda s: s.set_dpi(5000),
    lambda s: s.set_zone_box("Z", 0, 0, float("nan"), 5),
    lambda s: s.set_zone_style("Z", "jitter", 50),
])
def test_extreme_changes_from_the_window_are_refused_and_nothing_escapes(editor, state, guard, call):
    state.add_zone(10, 10, 30, 10, name="Z")
    before = state.project.to_dict()
    assert call(state) is False
    assert state.project.to_dict() == before and guard.count == 0


# ----- finding 5: New from template image -----


def exif_png(path, size, orientation):
    image = Image.new("RGB", size, "white")
    exif = Image.Exif()
    exif[0x0112] = orientation
    image.save(path, format="PNG", exif=exif)
    return path


def test_new_from_a_rotated_phone_photo_picks_the_upright_page(state, tmp_path):
    path = exif_png(tmp_path / "photo.png", (1754, 1240), 6)  # stored landscape, shown portrait
    assert state.new_from_template(path)
    assert (state.project.page_width_mm, state.project.page_height_mm) == (210.0, 297.0)


def test_new_from_a_very_long_strip_is_refused_not_turned_into_an_invalid_page(state, tmp_path):
    Image.new("RGB", (100, 10000), "white").save(tmp_path / "strip.png")  # would be 21000 mm tall
    errors = Errors(state)
    assert state.new_from_template(tmp_path / "strip.png") is False
    assert state.project == Project() and not state.dirty
    assert errors.messages and "cannot be used as a page" in errors.messages[0]


def test_new_from_a_broken_image_names_the_file(state, tmp_path):
    (tmp_path / "scan.png").write_text("not an image")
    errors = Errors(state)
    assert state.new_from_template(tmp_path / "scan.png") is False
    assert errors.messages and "scan.png" in errors.messages[0]


# ----- finding 9: nothing is silent -----


def test_loading_a_project_with_values_at_the_limits_works_in_the_window(editor, state, tmp_path, guard):
    save_project(
        Project(dpi=DPI_MAX, seed=SEED_MAX, style=Style(size_pt=SIZE_PT_MAX, line_spacing=LINE_SPACING_MAX, jitter=JITTER_MAX),
                zones=[Zone("tiny", 1, 1, ZONE_MIN_MM, ZONE_MIN_MM, seed=SEED_MAX)]),
        tmp_path / "limits.json",
    )
    assert state.open(tmp_path / "limits.json")
    assert editor.page_tab.seed.value() == SEED_MAX and editor.page_tab.dpi.value() == DPI_MAX
    assert editor.zones_tab.list.count() == 1 and guard.count == 0
