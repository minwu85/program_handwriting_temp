"""0.9.0: a save never destroys the old file, reserved Windows names are refused, and unsaved work
can be copied aside and read back."""

import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from handwriting_sim.core import project as project_module
from handwriting_sim.core.project import Project, Style, Zone, load_project, save_project, unusable_file_name
from handwriting_sim.core.recovery import (
    NOTE_NAME,
    PROJECT_NAME,
    clear_recovery,
    has_recovery,
    read_recovery,
    write_recovery,
)


def sample(text="Jane Example", seed=3) -> Project:
    return Project(dpi=100, seed=seed, style=Style(size_pt=14), zones=[Zone("Name", 10, 10, 80, 12, text=text)])


def files(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


# ----- H1: saving never damages the old file -----


def test_a_save_writes_a_project_that_loads_back_and_leaves_no_temporary_file(tmp_path):
    save_project(sample(), tmp_path / "p.json")
    assert files(tmp_path) == ["p.json"]
    assert load_project(tmp_path / "p.json").to_dict() == sample().to_dict()


def test_a_save_over_an_existing_file_replaces_it_completely(tmp_path):
    save_project(sample("first"), tmp_path / "p.json")
    save_project(sample("second"), tmp_path / "p.json")
    assert load_project(tmp_path / "p.json").zones[0].text == "second" and files(tmp_path) == ["p.json"]


def test_non_ascii_text_survives_a_save(tmp_path):
    save_project(sample("姓名 Zoë ß €"), tmp_path / "p.json")
    assert load_project(tmp_path / "p.json").zones[0].text == "姓名 Zoë ß €"


def test_the_folder_is_created_if_it_does_not_exist(tmp_path):
    save_project(sample(), tmp_path / "new" / "deeper" / "p.json")
    assert (tmp_path / "new" / "deeper" / "p.json").is_file()


def test_a_full_disk_while_writing_leaves_the_old_file_whole(tmp_path, monkeypatch):
    save_project(sample("precious"), tmp_path / "p.json")
    before = (tmp_path / "p.json").read_bytes()

    def disk_full(fd):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(project_module.os, "fsync", disk_full)
    with pytest.raises(OSError, match="No space"):
        save_project(sample("new text that never arrives"), tmp_path / "p.json")
    assert (tmp_path / "p.json").read_bytes() == before and files(tmp_path) == ["p.json"]


def test_a_write_that_was_cut_short_is_caught_before_it_replaces_the_good_file(tmp_path, monkeypatch):
    save_project(sample("precious"), tmp_path / "p.json")
    before = (tmp_path / "p.json").read_bytes()
    real_fsync = os.fsync

    def cut_short(fd):  # what a failing disk can do: report success with half the data
        real_fsync(fd)
        temporary = tmp_path / "p.json.tmp"
        temporary.write_bytes(temporary.read_bytes()[:40])

    monkeypatch.setattr(project_module.os, "fsync", cut_short)
    with pytest.raises(ValueError):
        save_project(sample("new"), tmp_path / "p.json")
    assert (tmp_path / "p.json").read_bytes() == before and files(tmp_path) == ["p.json"]


def test_a_replace_that_fails_leaves_the_old_file_and_no_temporary_file(tmp_path, monkeypatch):
    save_project(sample("precious"), tmp_path / "p.json")
    before = (tmp_path / "p.json").read_bytes()

    def locked(source, target):
        raise PermissionError("another program has the file open")

    monkeypatch.setattr(project_module.os, "replace", locked)
    with pytest.raises(PermissionError):
        save_project(sample("new"), tmp_path / "p.json")
    assert (tmp_path / "p.json").read_bytes() == before and files(tmp_path) == ["p.json"]


def test_even_a_keyboard_interrupt_in_the_middle_cleans_up(tmp_path, monkeypatch):
    save_project(sample("precious"), tmp_path / "p.json")

    def interrupted(fd):
        raise KeyboardInterrupt

    monkeypatch.setattr(project_module.os, "fsync", interrupted)
    with pytest.raises(KeyboardInterrupt):
        save_project(sample("new"), tmp_path / "p.json")
    assert files(tmp_path) == ["p.json"] and load_project(tmp_path / "p.json").zones[0].text == "precious"


def test_an_invalid_project_touches_nothing(tmp_path):
    save_project(sample("precious"), tmp_path / "p.json")
    before = (tmp_path / "p.json").read_bytes()
    bad = sample()
    bad.dpi = 5  # outside the allowed range
    with pytest.raises(ValueError):
        save_project(bad, tmp_path / "p.json")
    assert (tmp_path / "p.json").read_bytes() == before and files(tmp_path) == ["p.json"]


def test_a_failed_first_save_leaves_nothing_behind(tmp_path, monkeypatch):
    monkeypatch.setattr(project_module.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("disk error")))
    with pytest.raises(OSError):
        save_project(sample(), tmp_path / "p.json")
    assert files(tmp_path) == []


def test_a_stale_temporary_file_from_an_earlier_crash_is_overwritten(tmp_path):
    (tmp_path / "p.json.tmp").write_text("half a file {", encoding="utf-8")
    save_project(sample(), tmp_path / "p.json")
    assert files(tmp_path) == ["p.json"] and load_project(tmp_path / "p.json").zones[0].text == "Jane Example"


# ----- H2: names Windows cannot keep -----


@pytest.mark.parametrize("name", [
    "CON", "con", "Nul", "PRN", "AUX", "COM1", "com9", "LPT1", "lpt9",
    "CON.json", "con.JSON", "nul.txt", "COM3.project.json", "aux.json", "CON .json",
])
def test_reserved_windows_names_are_refused_on_windows(name):
    message = unusable_file_name(name, windows=True)
    assert message and "reserves" in message and name in message


@pytest.mark.parametrize("name", ["a.json.", "a.json ", "project.", "x "])
def test_names_ending_in_a_dot_or_a_space_are_refused_on_windows(name):
    assert "dot or a space" in unusable_file_name(name, windows=True)


@pytest.mark.parametrize("name", [
    "console.json", "COM10.json", "COM0.json", "LPT0.json", "communicate.json", "nul2.json", "CONN.json",
    "my project.json", "form (1).json", ".json", "a.b.c.json", "姓名.json", "AUXILIARY.json", "icon.json",
])
def test_ordinary_names_that_only_look_similar_are_fine(name):
    assert unusable_file_name(name, windows=True) is None


@pytest.mark.parametrize("name", ["CON.json", "NUL", "a.json.", "COM1.txt"])
def test_other_systems_have_no_such_names(name):
    assert unusable_file_name(name, windows=False) is None


@pytest.mark.skipif(os.name != "nt", reason="reserved names are a Windows matter")
@pytest.mark.parametrize("name", ["CON.json", "NUL.json", "COM1.json", "LPT1.json", "PRN.json", "AUX.json"])
def test_saving_to_a_reserved_name_raises_a_clear_error_and_writes_nothing(tmp_path, name):
    with pytest.raises(ValueError, match="reserves"):
        save_project(sample(), tmp_path / name)
    assert files(tmp_path) == []


@pytest.mark.skipif(os.name != "nt", reason="reserved names are a Windows matter")
def test_a_reserved_name_in_a_folder_is_caught_too(tmp_path):
    with pytest.raises(ValueError, match="reserves"):
        save_project(sample(), tmp_path / "forms" / "con.json")
    assert not (tmp_path / "forms").exists()  # refused before anything was created


# ----- H3: the recovery copy -----


def test_a_recovery_copy_round_trips_with_its_origin_and_time(tmp_path):
    folder = tmp_path / "rec"
    assert not has_recovery(folder) and read_recovery(folder) is None
    write_recovery(sample("unsaved"), tmp_path / "forms" / "mine.json", folder)
    assert has_recovery(folder)
    found = read_recovery(folder)
    assert found.project.zones[0].text == "unsaved" and found.original == tmp_path / "forms" / "mine.json"
    assert abs((datetime.now() - found.saved_at).total_seconds()) < 60


def test_a_never_saved_project_has_no_origin(tmp_path):
    write_recovery(sample(), None, tmp_path)
    assert read_recovery(tmp_path).original is None


def test_writing_again_replaces_the_copy(tmp_path):
    write_recovery(sample("one"), None, tmp_path)
    write_recovery(sample("two"), tmp_path / "x.json", tmp_path)
    found = read_recovery(tmp_path)
    assert found.project.zones[0].text == "two" and found.original == tmp_path / "x.json"
    assert files(tmp_path) == sorted([PROJECT_NAME, NOTE_NAME])


@pytest.mark.parametrize("content", [b"", b"{", b'{"half": ', b"[]", b"null", b"42", b"\xff\xfe\x00garbage", b"not json at all"])
def test_an_unreadable_recovery_copy_gives_none_never_an_error(tmp_path, content):
    (tmp_path / PROJECT_NAME).write_bytes(content)
    assert has_recovery(tmp_path) and read_recovery(tmp_path) is None


def test_a_copy_cut_short_in_the_middle_gives_none(tmp_path):
    write_recovery(sample(), None, tmp_path)
    data = (tmp_path / PROJECT_NAME).read_bytes()
    (tmp_path / PROJECT_NAME).write_bytes(data[: len(data) // 2])
    assert read_recovery(tmp_path) is None


@pytest.mark.parametrize("note", [b"", b"{", b"[]", b'{"original": 5, "saved_at": 7}', b'{"original": "", "saved_at": "yesterday"}', b"\xff"])
def test_a_missing_or_damaged_note_does_not_lose_the_work(tmp_path, note):
    write_recovery(sample("keep me"), tmp_path / "x.json", tmp_path)
    (tmp_path / NOTE_NAME).write_bytes(note)
    found = read_recovery(tmp_path)
    assert found is not None and found.project.zones[0].text == "keep me" and found.original is None
    assert isinstance(found.saved_at, datetime)


def test_a_missing_note_file_does_not_lose_the_work(tmp_path):
    write_recovery(sample("keep me"), tmp_path / "x.json", tmp_path)
    (tmp_path / NOTE_NAME).unlink()
    assert read_recovery(tmp_path).project.zones[0].text == "keep me"


def test_clearing_removes_everything_including_leftovers_of_an_interrupted_write(tmp_path):
    write_recovery(sample(), None, tmp_path)
    (tmp_path / (PROJECT_NAME + ".tmp")).write_text("x")
    (tmp_path / (NOTE_NAME + ".tmp")).write_text("x")
    (tmp_path / "other.txt").write_text("not ours")
    clear_recovery(tmp_path)
    assert files(tmp_path) == ["other.txt"] and not has_recovery(tmp_path)


def test_clearing_when_there_is_nothing_or_no_folder_is_fine(tmp_path):
    clear_recovery(tmp_path)
    clear_recovery(tmp_path / "does" / "not" / "exist")


def test_clearing_never_raises_even_if_a_file_cannot_be_removed(tmp_path, monkeypatch):
    write_recovery(sample(), None, tmp_path)

    def refuse(self, missing_ok=False):
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "unlink", refuse)
    clear_recovery(tmp_path)  # must not raise


def test_the_recovery_copy_is_a_normal_project_file(tmp_path):
    write_recovery(sample("plain"), None, tmp_path)
    assert json.loads((tmp_path / PROJECT_NAME).read_text(encoding="utf-8"))["zones"][0]["text"] == "plain"


def test_recovery_imports_no_window_code():
    import ast

    tree = ast.parse(Path(project_module.__file__).with_name("recovery.py").read_text(encoding="utf-8"))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not any(name and name.startswith(("PySide6", "handwriting_sim.ui")) for name in imported)
