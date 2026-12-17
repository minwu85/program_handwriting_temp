import json

import pytest

from handwriting_sim.core.project import (
    Project,
    Style,
    Zone,
    load_project,
    save_project,
)


def sample() -> Project:
    return Project(
        template="form.png",
        seed=7,
        style=Style(size_pt=12, ink="#000080"),
        zones=[
            Zone("Name", 40, 50, 100, 10, text="Jane", valign="middle"),
            Zone("Notes", 20, 100, 170, 60, text="Some\nnotes", style={"size_pt": 10}, seed=99),
        ],
    )


def test_defaults_are_a4_300dpi():
    p = Project()
    assert (p.page_width_mm, p.page_height_mm, p.dpi) == (210.0, 297.0, 300)
    assert p.zones == [] and p.template is None


def test_dict_round_trip():
    p = sample()
    assert Project.from_dict(p.to_dict()) == p


def test_file_round_trip_and_unicode(tmp_path):
    p = sample()
    p.zones[0].text = "你好 café"
    save_project(p, tmp_path / "sub" / "p.json")
    loaded = load_project(tmp_path / "sub" / "p.json")
    assert loaded == p
    assert "你好" in (tmp_path / "sub" / "p.json").read_text(encoding="utf-8")


def test_relative_paths_resolve_against_the_project_folder(tmp_path):
    save_project(sample(), tmp_path / "p.json")
    loaded = load_project(tmp_path / "p.json")
    assert loaded.resolve("form.png") == tmp_path.resolve() / "form.png"
    assert loaded.resolve(tmp_path / "abs.png") == tmp_path / "abs.png"


def test_style_for_applies_only_the_zone_changes():
    p = sample()
    assert p.style_for(p.zones[0]) == p.style
    merged = p.style_for(p.zones[1])
    assert merged.size_pt == 10 and merged.ink == "#000080"


def test_seed_for_uses_position_unless_zone_sets_one():
    p = sample()
    assert p.seed_for(0) == 7 + 0
    assert p.seed_for(1) == 99


def mutate(change):
    data = sample().to_dict()
    change(data)
    return data


BAD_PROJECTS = {
    "missing version": lambda d: d.pop("version"),
    "wrong version": lambda d: d.update(version=2),
    "unknown top key": lambda d: d.update(colour="red"),
    "unknown page key": lambda d: d["page"].update(depth=1),
    "unknown zone key": lambda d: d["zones"][0].update(bold=True),
    "unknown style key": lambda d: d["style"].update(weight=3),
    "zone missing key": lambda d: d["zones"][0].pop("width_mm"),
    "duplicate zone name": lambda d: d["zones"][1].update(name="Name"),
    "empty zone name": lambda d: d["zones"][0].update(name="  "),
    "zone past right edge": lambda d: d["zones"][0].update(x_mm=200),
    "zone past bottom edge": lambda d: d["zones"][0].update(y_mm=295),
    "zero width": lambda d: d["zones"][0].update(width_mm=0),
    "negative height": lambda d: d["zones"][0].update(height_mm=-5),
    "text instead of number": lambda d: d["zones"][0].update(x_mm="40"),
    "bool instead of number": lambda d: d["zones"][0].update(x_mm=True),
    "bad valign": lambda d: d["zones"][0].update(valign="bottom"),
    "zero font size": lambda d: d["style"].update(size_pt=0),
    "bad ink": lambda d: d["style"].update(ink="not a colour"),
    "negative jitter": lambda d: d["style"].update(jitter=-1),
    "bad zone style": lambda d: d["zones"][1]["style"].update(size_pt=-2),
    "bad dpi": lambda d: d["page"].update(dpi=0),
    "float dpi": lambda d: d["page"].update(dpi=300.5),
    "zones not a list": lambda d: d.update(zones={}),
    "zone not an object": lambda d: d.update(zones=["x"]),
    "bad seed": lambda d: d.update(seed="7"),
    "zone seed text": lambda d: d["zones"][0].update(seed="a"),
}


@pytest.mark.parametrize("name", list(BAD_PROJECTS))
def test_bad_projects_give_a_clear_error(name):
    with pytest.raises(ValueError):
        Project.from_dict(mutate(BAD_PROJECTS[name]))


def test_error_message_names_the_zone():
    with pytest.raises(ValueError, match="'Name'"):
        Project.from_dict(mutate(lambda d: d["zones"][0].update(width_mm=0)))


def test_root_must_be_an_object():
    with pytest.raises(ValueError):
        Project.from_dict([1, 2])


def test_file_that_is_not_json(tmp_path):
    (tmp_path / "bad.json").write_text("{ not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_project(tmp_path / "bad.json")


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_project(tmp_path / "nope.json")


def test_save_rejects_an_invalid_project(tmp_path):
    p = sample()
    p.zones[0].width_mm = 0
    with pytest.raises(ValueError):
        save_project(p, tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()


def test_saved_file_is_plain_readable_json(tmp_path):
    save_project(sample(), tmp_path / "p.json")
    data = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))
    assert data["version"] == 1 and data["zones"][0]["name"] == "Name"
