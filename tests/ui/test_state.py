import json
from pathlib import Path

import pytest
from PIL import Image

from handwriting_sim.core.project import Project, Style, Zone, save_project
from handwriting_sim.ui.state import PAGE_PRESETS, ProjectState, preset_for


class Recorder:
    """Counts how often each signal of a ProjectState fired."""

    def __init__(self, state):
        self.counts = {n: 0 for n in ("project_loaded", "page_changed", "zones_changed", "changed", "selection_changed")}
        self.errors: list[str] = []
        for name in self.counts:
            getattr(state, name).connect(lambda *_a, n=name: self.counts.__setitem__(n, self.counts[n] + 1))
        state.error.connect(self.errors.append)


@pytest.fixture
def state(qapp):
    return ProjectState()


def with_zones(state) -> ProjectState:
    state.add_zone(20, 20, 80, 10, name="Name")
    state.add_zone(20, 40, 80, 20, name="Notes")
    return state


def test_a_new_state_is_clean_and_empty(state):
    assert state.project.zones == [] and not state.dirty and state.selected is None and state.path is None


def test_add_zone_names_are_unique_and_the_new_zone_is_selected(state):
    a = state.add_zone(10, 10, 50, 10)
    b = state.add_zone(10, 30, 50, 10)
    assert (a, b) == ("Zone 1", "Zone 2")
    assert state.selected == "Zone 2" and state.dirty
    state.delete_zone("Zone 1")
    assert state.add_zone(10, 50, 50, 10) == "Zone 1"  # the free name is reused


def test_add_zone_is_kept_inside_the_page_and_rounded(state):
    name = state.add_zone(200.04, 290.0, 50.0, 30.0)
    z = state.zone(name)
    assert z.x_mm + z.width_mm <= 210.0 and z.y_mm + z.height_mm <= 297.0
    assert z.x_mm == round(z.x_mm, 1)


def test_a_change_fires_the_right_signals(state):
    r = Recorder(state)
    state.add_zone(10, 10, 50, 10)
    assert r.counts["zones_changed"] == 1 and r.counts["changed"] == 1 and r.counts["selection_changed"] == 1
    state.set_style(size_pt=18)
    assert r.counts["page_changed"] == 1 and r.counts["changed"] == 2 and r.counts["zones_changed"] == 1


def test_an_invalid_change_is_undone_reported_and_does_not_count(state):
    with_zones(state)
    r = Recorder(state)
    before = state.project.to_dict()
    assert state.set_page_size(50, 50) is False  # the zones would stick out
    assert state.project.to_dict() == before
    assert r.errors and "sticks out" in r.errors[0]
    assert r.counts["changed"] == 0 and r.counts["page_changed"] == 0


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.set_style(size_pt=0),
        lambda s: s.set_style(ink="nonsense"),
        lambda s: s.set_style(jitter=-1),
        lambda s: s.set_dpi(0),
        lambda s: s.set_zone_style("Name", "size_pt", -3),
        lambda s: s.set_zone_box("Name", 20, 20, 0, 10),
        lambda s: s.set_zone("Name", valign="bottom"),
        lambda s: s.rename_zone("Name", "Notes"),
        lambda s: s.rename_zone("Name", "   "),
    ],
)
def test_bad_values_are_refused_and_undone(state, call):
    with_zones(state)
    before = state.project.to_dict()
    assert call(state) is False
    assert state.project.to_dict() == before


def test_set_zone_rejects_fields_it_does_not_own(state):
    with_zones(state)
    with pytest.raises(ValueError):
        state.set_zone("Name", x_mm=1)


def test_unknown_zone_is_refused(state):
    with_zones(state)
    assert state.set_zone("Nope", text="x") is False
    assert state.delete_zone("Nope") is False


def test_delete_clears_the_selection(state):
    with_zones(state)
    state.select("Name")
    assert state.delete_zone("Name") and state.selected is None and state.zone_names() == ["Notes"]


def test_rename_keeps_the_selection_on_the_same_zone(state):
    with_zones(state)
    state.select("Name")
    assert state.rename_zone("Name", "  Full name ")
    assert state.selected == "Full name" and "Full name" in state.zone_names()


def test_move_edit_and_override_a_zone(state):
    with_zones(state)
    assert state.set_zone_box("Name", 30.04, 25.06, 70, 12)
    z = state.zone("Name")
    assert (z.x_mm, z.y_mm, z.width_mm, z.height_mm) == (30.0, 25.1, 70.0, 12.0)
    assert state.set_zone("Name", text="Jane", valign="middle")
    z = state.zone("Name")  # a change replaces the project, so look the zone up again
    assert (z.text, z.valign) == ("Jane", "middle")
    assert state.set_zone_style("Name", "size_pt", 20)
    assert state.zone("Name").style == {"size_pt": 20}
    assert state.set_zone_style("Name", "size_pt", None)
    assert state.zone("Name").style == {}


def test_select_ignores_unknown_names(state):
    with_zones(state)
    state.select("Name")
    state.select("Ghost")
    assert state.selected is None


def test_template_and_seed_and_dpi(state):
    assert state.set_template("C:/x/form.png") and state.project.template.endswith("form.png")
    assert state.set_template(None) and state.project.template is None
    state.set_seed(5)
    state.new_seed()
    assert 0 <= state.project.seed < 100_000
    assert state.set_dpi(150) and state.project.dpi == 150


def test_dirty_flag_follows_changes_and_saves(state, tmp_path):
    seen = []
    state.dirty_changed.connect(seen.append)
    state.set_style(size_pt=20)
    assert state.dirty
    assert state.save(tmp_path / "p.json")
    assert not state.dirty and seen == [True, False]


def test_preset_names():
    assert preset_for(210, 297) == "A4" and preset_for(148, 210) == "A5" and preset_for(215.9, 279.4) == "Letter"
    assert preset_for(100, 100) == "Custom"


def make_image(path, size):
    Image.new("RGB", size, "white").save(path)
    return path


@pytest.mark.parametrize(
    "pixels, expected",
    [
        ((1240, 1754), PAGE_PRESETS["A4"]),
        ((1700, 2200), PAGE_PRESETS["Letter"]),
        # A4 and A5 have exactly the same shape, so a scan of an A5 form cannot be told apart
        # from A4 by its pixels: A4 is assumed, and the user can pick A5 on the Page tab.
        ((1748, 2480), PAGE_PRESETS["A4"]),
        ((1240, 1754 * 2), None),  # fits no preset
    ],
)
def test_new_from_template_picks_the_page_size_that_fits(state, tmp_path, pixels, expected):
    path = make_image(tmp_path / "scan.png", pixels)
    r = Recorder(state)
    assert state.new_from_template(path)
    p = state.project
    if expected:
        assert (p.page_width_mm, p.page_height_mm) == expected
    else:  # no preset fits: width 210 and the height that keeps the image's shape
        assert p.page_width_mm == 210.0 and p.page_height_mm == round(210 * pixels[1] / pixels[0], 1)
    assert p.template == str(path) and state.dirty and state.path is None and r.counts["project_loaded"] == 1


def test_new_from_template_with_an_unreadable_image(state, tmp_path):
    (tmp_path / "bad.png").write_text("not an image")
    r = Recorder(state)
    assert state.new_from_template(tmp_path / "bad.png") is False
    assert r.errors and state.project == Project()


def test_open_loads_a_project_clean(state, tmp_path):
    save_project(Project(zones=[Zone("A", 10, 10, 50, 10, text="x")]), tmp_path / "p.json")
    r = Recorder(state)
    assert state.open(tmp_path / "p.json")
    assert state.zone_names() == ["A"] and not state.dirty and state.selected is None
    assert state.path == (tmp_path / "p.json").resolve() and r.counts["project_loaded"] == 1


def test_open_a_bad_file_changes_nothing(state, tmp_path):
    with_zones(state)
    before = state.project.to_dict()
    (tmp_path / "bad.json").write_text("{ nope")
    r = Recorder(state)
    assert state.open(tmp_path / "bad.json") is False and state.open(tmp_path / "missing.json") is False
    assert len(r.errors) == 2 and state.project.to_dict() == before


def test_save_needs_a_file_name_first(state):
    r = Recorder(state)
    assert state.save() is False and r.errors


def test_save_writes_paths_inside_the_project_folder_as_relative(state, tmp_path):
    make_image(tmp_path / "form.png", (100, 141))
    state.set_template(tmp_path / "form.png")
    state.set_style(font_path=str(tmp_path / "fonts" / "pen.ttf"))
    assert state.save(tmp_path / "p.json")
    data = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))
    assert data["template"] == "form.png" and data["style"]["font_path"] == "fonts/pen.ttf"
    assert state.project.base_dir == tmp_path.resolve()


def test_save_keeps_paths_outside_the_folder_absolute(state, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    make_image(outside / "form.png", (100, 141))
    state.set_template(outside / "form.png")
    assert state.save(tmp_path / "proj" / "p.json")
    template = Path(json.loads((tmp_path / "proj" / "p.json").read_text(encoding="utf-8"))["template"])
    assert template.is_absolute() and template.is_file()


def test_save_as_somewhere_else_keeps_relative_paths_working(state, tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    make_image(a / "form.png", (100, 141))
    save_project(Project(template="form.png"), a / "p.json")
    assert state.open(a / "p.json")
    assert state.save(b / "p.json")
    saved = Project.from_dict(json.loads((b / "p.json").read_text(encoding="utf-8")), base_dir=b.resolve())
    assert saved.resolve(saved.template).is_file()  # still finds a/form.png


def test_save_then_open_round_trips(state, tmp_path):
    with_zones(state)
    state.set_style(size_pt=17, ink="#102030")
    state.set_zone("Name", text="Jane")
    assert state.save(tmp_path / "p.json")
    other = ProjectState()
    assert other.open(tmp_path / "p.json")
    assert other.project.to_dict() == state.project.to_dict()
