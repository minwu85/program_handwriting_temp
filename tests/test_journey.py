"""0.7.0 release readiness: command-line entry point, readable font names, and the promises of 1.0.0
that can be checked without a window (same seed, same page; every quick-start command runs)."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import ImageFont

import handwriting_sim
from handwriting_sim.core import fonts
from handwriting_sim.core.compose import render_project
from handwriting_sim.core.fonts import describe_fonts, find_fonts, font_label
from handwriting_sim.core.project import Project, Style, Zone, save_project


def run_python(*args, env=None, timeout=90, code=None):
    command = [sys.executable, *(["-c", code] if code else ["-m", *args])]
    if code:
        command += list(args)
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})})


# ----- R1: the entry point reads its arguments before it opens anything -----


def test_help_prints_usage_and_exits_without_opening_a_window():
    done = run_python("handwriting_sim", "--help", timeout=60)  # before 0.7.0 this opened the window and hung
    assert done.returncode == 0 and "usage: python -m handwriting_sim" in done.stdout
    assert "project" in done.stdout and "--version" in done.stdout


def test_version_prints_the_version():
    done = run_python("handwriting_sim", "--version", timeout=60)
    assert done.returncode == 0 and handwriting_sim.__version__ in done.stdout


def test_an_unknown_option_is_a_usage_error_not_a_project_file_name():
    done = run_python("handwriting_sim", "--frobnicate", timeout=60)
    assert done.returncode == 2 and "unrecognized arguments" in done.stderr and "Traceback" not in done.stderr


def test_help_and_version_work_even_without_pyside6():
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"
        "from handwriting_sim.__main__ import run\n"
        "raise SystemExit(run(sys.argv[1:]))\n"
    )
    for flag, expected in (("--help", "usage:"), ("--version", handwriting_sim.__version__)):
        done = run_python(flag, code=code, timeout=60)
        assert done.returncode == 0 and expected in done.stdout, (flag, done.stderr)
    done = run_python(code=code, timeout=60)  # no arguments: it would need the window
    assert done.returncode == 1 and "pip install" in done.stderr


# ----- R2: readable font names -----


class FakeFont:
    def __init__(self, names):
        self._names = names

    def getname(self):
        return self._names


def fake_truetype(table):
    def truetype(path, size):
        entry = table[Path(path).name]
        if isinstance(entry, Exception):
            raise entry
        return FakeFont(entry)

    return truetype


def test_a_font_is_named_by_family_and_style(monkeypatch):
    monkeypatch.setattr(ImageFont, "truetype", fake_truetype({
        "a.ttf": ("Arial", "Bold"), "b.ttf": ("Ink Free", "Regular"), "c.ttf": ("  Spaced  ", " Italic "),
        "d.ttf": ("Only Family", None), "e.ttf": ("Only Family", ""),
    }))
    assert font_label("x/a.ttf") == "Arial Bold"
    assert font_label("x/b.ttf") == "Ink Free Regular"
    assert font_label("x/c.ttf") == "Spaced Italic"
    assert font_label("x/d.ttf") == "Only Family" and font_label("x/e.ttf") == "Only Family"


def test_a_font_without_a_name_or_that_cannot_be_read_falls_back_to_its_file_name(monkeypatch):
    monkeypatch.setattr(ImageFont, "truetype", fake_truetype({
        "noname.ttf": (None, None), "blank.ttf": ("   ", "Bold"), "broken.ttf": OSError("broken file"), "odd.ttf": ValueError("x"),
    }))
    assert [font_label(f"x/{n}") for n in ("noname.ttf", "blank.ttf", "broken.ttf", "odd.ttf")] == ["noname", "blank", "broken", "odd"]


def test_described_fonts_are_sorted_ignoring_case_and_never_lose_a_font(monkeypatch, tmp_path):
    monkeypatch.setattr(ImageFont, "truetype", fake_truetype({
        "z.ttf": ("zebra", "Regular"), "a.ttf": ("Apple", "Regular"), "m.ttf": ("mango", "Bold"), "bad.ttf": OSError("no"),
    }))
    listed = [(n, tmp_path / n) for n in ("z.ttf", "a.ttf", "m.ttf", "bad.ttf")]
    described = describe_fonts(listed)
    assert [label for label, _ in described] == ["Apple Regular", "bad", "mango Bold", "zebra Regular"]
    assert {path for _, path in described} == {path for _, path in listed}


def test_fonts_with_the_same_name_are_told_apart_by_file_name(monkeypatch, tmp_path):
    monkeypatch.setattr(ImageFont, "truetype", fake_truetype({
        "one.ttf": ("Same", "Regular"), "two.otf": ("same", "regular"), "other.ttf": ("Other", "Bold"),
    }))
    labels = [label for label, _ in describe_fonts([(n, tmp_path / n) for n in ("one.ttf", "two.otf", "other.ttf")])]
    assert labels == ["Other Bold", "Same Regular (one.ttf)", "same regular (two.otf)"]


@pytest.mark.skipif(not find_fonts(), reason="no fonts installed on this machine")
def test_real_fonts_on_this_machine_get_readable_unique_names():
    found = find_fonts()
    described = describe_fonts(found)
    assert len(described) == len(found)
    labels = [label for label, _ in described]
    assert all(label.strip() for label in labels) and len(set(label.lower() for label in labels)) == len(labels)
    assert [l.lower() for l in labels] == sorted(l.lower() for l in labels)


# ----- 1.0.0 criterion: the same seed gives the same page, in any process -----


def page_hash_code() -> str:
    return (
        "import hashlib, sys\n"
        "from handwriting_sim.core.project import load_project\n"
        "from handwriting_sim.core.compose import render_project\n"
        "page = render_project(load_project(sys.argv[1])).page\n"
        "print(hashlib.sha256(page.tobytes()).hexdigest())\n"
    )


def journey_project(tmp_path, seed=5) -> str:
    save_project(
        Project(dpi=100, seed=seed, style=Style(size_pt=14, jitter=1.5),
                zones=[Zone("Name", 20, 30, 100, 12, text="Jane Example"), Zone("Notes", 20, 60, 120, 40, text="some notes here " * 6)],
                base_dir=tmp_path),
        tmp_path / "p.json",
    )
    return str(tmp_path / "p.json")


def test_the_same_seed_gives_the_identical_page_in_separate_processes(tmp_path):
    path = journey_project(tmp_path)
    hashes = {run_python(path, code=page_hash_code(), env={"PYTHONHASHSEED": hs}).stdout.strip() for hs in ("0", "1", "424242")}
    assert len(hashes) == 1 and len(next(iter(hashes))) == 64
    in_process = hashlib.sha256(render_project(Project.from_dict(__import__("json").loads(Path(path).read_text()), tmp_path)).page.tobytes()).hexdigest()
    assert hashes == {in_process}


def test_a_different_seed_gives_a_different_page(tmp_path):
    a = run_python(journey_project(tmp_path, seed=5), code=page_hash_code()).stdout.strip()
    b = run_python(journey_project(tmp_path, seed=6), code=page_hash_code()).stdout.strip()
    assert a and b and a != b


def test_every_quick_start_command_runs(tmp_path):
    """The commands from the README, with the built-in font so they work on any machine."""
    project = journey_project(tmp_path)
    steps = [
        ("handwriting_sim.core.render", ["Hello", "--seed", "7", "--out", str(tmp_path / "hello.png")]),
        ("handwriting_sim.core.compose", [project, "--out", str(tmp_path / "filled.png")]),
        ("handwriting_sim.core.export", [project, "--png", str(tmp_path / "e.png"), "--pdf", str(tmp_path / "e.pdf"), "--calibration", str(tmp_path / "c.png")]),
    ]
    for module, args in steps:
        done = run_python(module, *args)
        assert done.returncode == 0, (module, done.stderr)
        assert "Traceback" not in done.stderr
    assert all((tmp_path / n).is_file() for n in ("hello.png", "filled.png", "e.png", "e.pdf", "c.png"))
    assert (tmp_path / "e.pdf").read_bytes().startswith(b"%PDF")
