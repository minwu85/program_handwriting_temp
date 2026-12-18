"""Regression tests from the 0.6.0 stabilisation: odd, extreme and broken input must give one clear
error (or work), never a crash, a traceback or a silent wrong result. Numbers like "finding 3" refer
to the list in docs/dev_log.md under 0.6.0."""

import codecs
import json
import math
import subprocess
import sys

import pytest
from PIL import Image, ImageOps

from handwriting_sim.core import compose, export, render
from handwriting_sim.core.compose import read_template_size, render_project
from handwriting_sim.core.fonts import MIN_FONT_PX, load_font
from handwriting_sim.core.jitter import Jitter
from handwriting_sim.core.project import (
    DPI_MAX,
    DPI_MIN,
    JITTER_MAX,
    LINE_SPACING_MAX,
    LINE_SPACING_MIN,
    MAX_PAGE_PIXELS,
    PAGE_MM_MAX,
    PAGE_MM_MIN,
    SEED_MAX,
    SIZE_PT_MAX,
    SIZE_PT_MIN,
    ZONE_MIN_MM,
    Project,
    Style,
    Zone,
    load_project,
    save_project,
)

NAN, INF = float("nan"), float("inf")


def good() -> Project:
    return Project(dpi=100, zones=[Zone("A", 10, 10, 50, 10, text="Hello")])


# ----- findings 1, 2, 3: every number must be finite and inside its limits -----

INVALID = {
    "nan page width": lambda p: setattr(p, "page_width_mm", NAN),
    "inf page width": lambda p: setattr(p, "page_width_mm", INF),
    "-inf page height": lambda p: setattr(p, "page_height_mm", -INF),
    "page too narrow": lambda p: setattr(p, "page_width_mm", PAGE_MM_MIN - 0.1),
    "page too wide": lambda p: setattr(p, "page_width_mm", PAGE_MM_MAX + 0.1),
    "page too tall": lambda p: setattr(p, "page_height_mm", PAGE_MM_MAX + 1),
    "dpi below the minimum": lambda p: setattr(p, "dpi", DPI_MIN - 1),
    "dpi above the maximum": lambda p: setattr(p, "dpi", DPI_MAX + 1),
    "dpi 5000": lambda p: setattr(p, "dpi", 5000),
    "dpi not whole": lambda p: setattr(p, "dpi", 300.5),
    "dpi nan": lambda p: setattr(p, "dpi", NAN),
    "seed negative": lambda p: setattr(p, "seed", -1),
    "seed over 32 bits": lambda p: setattr(p, "seed", SEED_MAX + 1),
    "seed 10**30": lambda p: setattr(p, "seed", 10**30),
    "seed a bool": lambda p: setattr(p, "seed", True),
    "size nan": lambda p: setattr(p, "style", Style(size_pt=NAN)),
    "size inf": lambda p: setattr(p, "style", Style(size_pt=INF)),
    "size too small": lambda p: setattr(p, "style", Style(size_pt=SIZE_PT_MIN - 0.1)),
    "size too big": lambda p: setattr(p, "style", Style(size_pt=SIZE_PT_MAX + 0.1)),
    "size 100000": lambda p: setattr(p, "style", Style(size_pt=100000)),
    "spacing nan": lambda p: setattr(p, "style", Style(line_spacing=NAN)),
    "spacing too small": lambda p: setattr(p, "style", Style(line_spacing=LINE_SPACING_MIN - 0.01)),
    "spacing too big": lambda p: setattr(p, "style", Style(line_spacing=LINE_SPACING_MAX + 0.01)),
    "jitter nan": lambda p: setattr(p, "style", Style(jitter=NAN)),
    "jitter inf": lambda p: setattr(p, "style", Style(jitter=INF)),
    "jitter negative": lambda p: setattr(p, "style", Style(jitter=-0.1)),
    "jitter too strong": lambda p: setattr(p, "style", Style(jitter=JITTER_MAX + 0.1)),
    "jitter 100": lambda p: setattr(p, "style", Style(jitter=100)),
    "zone x nan": lambda p: setattr(p.zones[0], "x_mm", NAN),
    "zone y inf": lambda p: setattr(p.zones[0], "y_mm", INF),
    "zone width nan": lambda p: setattr(p.zones[0], "width_mm", NAN),
    "zone width inf": lambda p: setattr(p.zones[0], "width_mm", INF),
    "zone height nan": lambda p: setattr(p.zones[0], "height_mm", NAN),
    "zone too thin": lambda p: setattr(p.zones[0], "width_mm", ZONE_MIN_MM / 2),
    "zone seed negative": lambda p: setattr(p.zones[0], "seed", -3),
    "zone seed huge": lambda p: setattr(p.zones[0], "seed", 10**30),
    "zone style size nan": lambda p: setattr(p.zones[0], "style", {"size_pt": NAN}),
    "zone style jitter huge": lambda p: setattr(p.zones[0], "style", {"jitter": 50}),
    "zone style size huge": lambda p: setattr(p.zones[0], "style", {"size_pt": 1e6}),
}


@pytest.mark.parametrize("label", INVALID)
def test_extreme_or_non_finite_values_are_refused_with_a_clear_message(label):
    project = good()
    INVALID[label](project)
    with pytest.raises(ValueError) as problem:
        project.validate()
    assert str(problem.value).strip()  # says something


@pytest.mark.parametrize("label", INVALID)
def test_render_never_gets_to_draw_an_invalid_project(label):
    project = good()
    INVALID[label](project)
    with pytest.raises(ValueError):  # a clear error, not OverflowError / OSError from deep inside
        render_project(project)


def test_the_limits_themselves_are_allowed():
    for build in (
        lambda: Project(dpi=DPI_MIN, page_width_mm=PAGE_MM_MIN, page_height_mm=PAGE_MM_MIN, zones=[]),
        lambda: Project(dpi=DPI_MAX, zones=[]),  # A4 at 1200 DPI is just inside the pixel cap
        lambda: Project(page_width_mm=PAGE_MM_MAX, page_height_mm=PAGE_MM_MAX, dpi=DPI_MIN, zones=[]),
        lambda: Project(seed=0, style=Style(size_pt=SIZE_PT_MIN, line_spacing=LINE_SPACING_MIN, jitter=0)),
        lambda: Project(seed=SEED_MAX, style=Style(size_pt=SIZE_PT_MAX, line_spacing=LINE_SPACING_MAX, jitter=JITTER_MAX)),
        lambda: Project(zones=[Zone("A", 0, 0, ZONE_MIN_MM, ZONE_MIN_MM, seed=0), Zone("B", 0, 5, 10, 10, seed=SEED_MAX)]),
    ):
        build().validate()


def test_a_page_with_too_many_pixels_is_refused_with_the_numbers():
    project = Project(page_width_mm=1000, page_height_mm=1000, dpi=1200, zones=[])  # ~ 2.2 billion pixels
    with pytest.raises(ValueError, match="million pixels"):
        project.validate()
    assert MAX_PAGE_PIXELS == 150_000_000


def test_the_pixel_cap_is_checked_before_anything_is_allocated(monkeypatch):
    # Drawing this page would need tens of gigabytes. If the cap ever stopped working, this test must
    # fail at once, so any attempt to create an image is turned into a failure instead of being tried.
    def refuse(*args, **kwargs):
        raise AssertionError("an image was allocated before the size was checked")

    monkeypatch.setattr(Image, "new", refuse)
    with pytest.raises(ValueError, match="million pixels"):
        render_project(Project(page_width_mm=2000, page_height_mm=2000, dpi=1200, zones=[]))


# ----- finding 4: project files -----


def file_with(tmp_path, data: bytes, name="p.json"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def good_json() -> str:
    return json.dumps(good().to_dict(), ensure_ascii=False)


@pytest.mark.parametrize(
    "encoded",
    [
        pytest.param(lambda s: s.encode("utf-8"), id="utf-8"),
        pytest.param(lambda s: codecs.BOM_UTF8 + s.encode("utf-8"), id="utf-8 with BOM (old Notepad)"),
        pytest.param(lambda s: s.encode("utf-16"), id="utf-16 little endian with BOM (PowerShell >)"),
        pytest.param(lambda s: codecs.BOM_UTF16_BE + s.encode("utf-16-be"), id="utf-16 big endian with BOM"),
    ],
)
def test_project_files_in_the_usual_encodings_load(tmp_path, encoded):
    loaded = load_project(file_with(tmp_path, encoded(good_json())))
    assert loaded.to_dict() == good().to_dict()


def test_non_ascii_text_survives_a_bom_file(tmp_path):
    project = Project(dpi=100, zones=[Zone("名前 😀", 5, 5, 50, 10, text="你好 ü")])
    text = json.dumps(project.to_dict(), ensure_ascii=False)
    loaded = load_project(file_with(tmp_path, codecs.BOM_UTF8 + text.encode("utf-8")))
    assert loaded.zones[0].name == "名前 😀" and loaded.zones[0].text == "你好 ü"


def test_a_file_that_is_not_utf8_text_gives_a_clear_error(tmp_path):
    with pytest.raises(ValueError, match="UTF-8"):
        load_project(file_with(tmp_path, b"\x80\x81 not text"))


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_json_non_finite_literals_are_refused_when_loading(tmp_path, literal):
    text = good_json().replace('"width_mm": 210.0', f'"width_mm": {literal}')
    assert literal in text
    with pytest.raises(ValueError, match=literal):
        load_project(file_with(tmp_path, text.encode()))


def test_a_deeply_nested_file_is_a_clear_error_not_a_recursion_crash(tmp_path):
    with pytest.raises(ValueError, match="nested too deeply"):
        load_project(file_with(tmp_path, b"[" * 100_000 + b"]" * 100_000))


@pytest.mark.parametrize("data", [b"", b"   ", b"{", b'{"version": 1,', b"null", b"[]", b"42", b"\x00\x00"])
def test_broken_project_files_are_clear_errors(tmp_path, data):
    with pytest.raises(ValueError):
        load_project(file_with(tmp_path, data))


def test_a_folder_or_missing_path_is_an_os_error_the_window_reports(tmp_path):
    with pytest.raises(OSError):
        load_project(tmp_path)
    with pytest.raises(OSError):
        load_project(tmp_path / "missing.json")


def test_save_and_load_round_trip_at_the_limits(tmp_path):
    project = Project(
        dpi=DPI_MAX, seed=SEED_MAX, style=Style(size_pt=SIZE_PT_MAX, line_spacing=LINE_SPACING_MAX, jitter=JITTER_MAX),
        zones=[Zone("tiny", 1, 1, ZONE_MIN_MM, ZONE_MIN_MM, seed=SEED_MAX)],
    )
    save_project(project, tmp_path / "limits.json")
    assert load_project(tmp_path / "limits.json").to_dict() == project.to_dict()


# ----- findings 2 and 7: fonts and extreme sizes -----


@pytest.mark.parametrize("size", [NAN, 0, -5, 0.2, 0.9999, -INF])
def test_a_font_is_never_smaller_than_one_pixel(size):
    assert load_font(None, size).size >= MIN_FONT_PX


def test_the_smallest_text_at_the_lowest_dpi_still_draws():
    # 1 pt at 50 DPI is 0.69 px: this used to fail with "invalid ppem value".
    project = Project(dpi=DPI_MIN, style=Style(size_pt=SIZE_PT_MIN, jitter=JITTER_MAX), zones=[Zone("A", 2, 2, 30, 10, text="Hi there")])
    assert render_project(project).page.size == (413, 585)


def test_the_strongest_look_on_tiny_text_does_not_fail():
    # Jitter shrinks single letters by up to 12 percent; that must never push a size below 1 px.
    project = Project(dpi=DPI_MIN, style=Style(size_pt=1.5, jitter=JITTER_MAX), zones=[Zone("A", 2, 2, 60, 10, text="abc " * 40)])
    render_project(project)


@pytest.mark.parametrize("bad", [NAN, INF, -1])
def test_jitter_strength_must_be_a_real_number_at_least_zero(bad):
    with pytest.raises(ValueError):
        Jitter(0, bad)


def test_a_bad_font_file_is_reported_by_name(tmp_path):
    fake = tmp_path / "pretend.ttf"
    fake.write_bytes(b"this is not a font")
    with pytest.raises(OSError, match="pretend.ttf"):
        load_font(fake, 12)
    empty = tmp_path / "empty.otf"
    empty.write_bytes(b"")
    with pytest.raises(OSError, match="empty.otf"):
        load_font(empty, 12)


def test_a_font_error_reaches_the_user_as_a_message_not_a_crash(tmp_path):
    fake = tmp_path / "pretend.ttf"
    fake.write_bytes(b"nope")
    project = Project(dpi=100, style=Style(font_path=str(fake)), zones=[Zone("A", 10, 10, 50, 10, text="Hi")])
    with pytest.raises(OSError, match="pretend.ttf"):  # OSError is what the window and command lines catch
        render_project(project)


# ----- finding 5: templates -----


def exif_png(path, size, orientation, marker=(0, 0, 30, 30)):
    image = Image.new("RGB", size, "white")
    image.paste((0, 0, 0), marker)  # a black square at the top-left of the stored pixels
    exif = Image.Exif()
    exif[0x0112] = orientation
    image.save(path, format="PNG", exif=exif)
    return path


@pytest.mark.parametrize("orientation, shows_upright", [(6, (827, 1169)), (8, (827, 1169)), (5, (827, 1169)), (7, (827, 1169))])
def test_a_phone_photo_turned_by_exif_is_used_upright(tmp_path, orientation, shows_upright):
    path = exif_png(tmp_path / "photo.png", (1169, 827), orientation)  # stored sideways
    assert read_template_size(path) == shows_upright
    page = render_project(Project(dpi=100, template=str(path), zones=[])).page
    assert page.size == (827, 1169)
    with Image.open(path) as opened:
        expected = ImageOps.exif_transpose(opened).convert("RGB")
    assert page.tobytes() == expected.tobytes()
    assert page.getpixel((413, 600)) == (255, 255, 255)


def test_an_upside_down_photo_is_turned_the_right_way_up(tmp_path):
    path = exif_png(tmp_path / "upside.png", (827, 1169), 3)  # same size, rotated 180 degrees
    page = render_project(Project(dpi=100, template=str(path), zones=[])).page
    assert page.getpixel((5, 5)) == (255, 255, 255)  # the marker moved from top-left ...
    assert page.getpixel((827 - 5, 1169 - 5)) == (0, 0, 0)  # ... to bottom-right


@pytest.mark.parametrize("orientation", [None, 1, 2, 3, 4])
def test_orientations_that_keep_the_shape_do_not_swap_the_size(tmp_path, orientation):
    path = tmp_path / "a.png"
    if orientation is None:
        Image.new("RGB", (600, 800), "white").save(path)
    else:
        exif_png(path, (600, 800), orientation)
    assert read_template_size(path) == (600, 800)


def test_reading_a_size_that_is_not_an_image_is_a_clear_error(tmp_path):
    (tmp_path / "t.png").write_text("hello")
    with pytest.raises(ValueError, match="Cannot read template image t.png"):
        read_template_size(tmp_path / "t.png")


def test_an_oversized_template_is_refused_clearly(tmp_path, monkeypatch):
    monkeypatch.setattr(compose, "MAX_TEMPLATE_PIXELS", 1000)
    Image.new("RGB", (100, 141), "white").save(tmp_path / "big.png")
    with pytest.raises(ValueError, match="too large"):
        read_template_size(tmp_path / "big.png")
    with pytest.raises(ValueError, match="too large"):
        render_project(Project(dpi=100, template=str(tmp_path / "big.png"), zones=[]))


def test_pillows_decompression_bomb_guard_becomes_a_clear_error(tmp_path, monkeypatch):
    path = tmp_path / "bomb.png"
    Image.new("RGB", (30, 30), "white").save(path)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)  # 900 px is more than twice this: Pillow refuses
    for call in (lambda: read_template_size(path), lambda: render_project(Project(dpi=100, template=str(path), zones=[]))):
        with pytest.raises(ValueError, match="too large"):
            call()


# ----- finding 6: command lines never end in a traceback for expected problems -----


def no_traceback(captured) -> str:
    assert "Traceback" not in captured.err and "Traceback" not in captured.out
    assert "error" in captured.err.lower()
    return captured.err


RENDER_BAD = [
    ["--size", "-5"], ["--size", "nan"], ["--size", "0"], ["--size", "5000"],
    ["--dpi", "0"], ["--dpi", "99999999"], ["--dpi", "49"],
    ["--jitter", "-1"], ["--jitter", "9"], ["--jitter", "nan"], ["--jitter", "inf"],
    ["--seed", "-1"], ["--seed", "99999999999"],
    ["--margin-mm", "-1"], ["--margin-mm", "5000"], ["--margin-mm", "nan"],
    ["--line-spacing", "0"], ["--line-spacing", "100"],
    ["--out", "no_extension"],
    ["--file", "definitely/missing.txt"],
    ["--font", "definitely/missing.ttf"],
    ["--ink", "notacolour"],
]


@pytest.mark.parametrize("extra", RENDER_BAD, ids=[" ".join(e) for e in RENDER_BAD])
def test_render_command_line_bad_arguments(extra, tmp_path, capsys):
    argv = ["Hi", "--out", str(tmp_path / "x.png"), *extra]
    with pytest.raises(SystemExit) as stop:
        render.main(argv)
    assert stop.value.code in (1, 2)
    no_traceback(capsys.readouterr())


def test_render_to_a_folder_is_an_error_not_a_traceback(tmp_path, capsys):
    (tmp_path / "taken.png").mkdir()
    with pytest.raises(SystemExit) as stop:
        render.main(["Hi", "--out", str(tmp_path / "taken.png")])
    assert stop.value.code == 1
    no_traceback(capsys.readouterr())


def test_render_with_a_text_file_that_is_not_utf8(tmp_path, capsys):
    (tmp_path / "t.txt").write_bytes(b"\x80\x81 caf\xe9")
    with pytest.raises(SystemExit) as stop:
        render.main(["--file", str(tmp_path / "t.txt"), "--out", str(tmp_path / "x.png")])
    assert stop.value.code == 1
    no_traceback(capsys.readouterr())


def test_render_the_limits_themselves_work_on_the_command_line(tmp_path):
    for extra in (["--size", "1", "--dpi", "50"], ["--size", "200", "--dpi", "50"], ["--jitter", "3"], ["--seed", "0"]):
        assert render.main(["Hi", "--out", str(tmp_path / "ok.png"), *extra]) == 0


def make_project_file(tmp_path, **kw) -> str:
    project = Project(dpi=100, zones=[Zone("A", 10, 10, 50, 10, text="Hi")], base_dir=tmp_path, **kw)
    save_project(project, tmp_path / "p.json")
    return str(tmp_path / "p.json")


def test_compose_command_line_problems(tmp_path, capsys):
    (tmp_path / "bad.json").write_text("{ nope")
    (tmp_path / "nan.json").write_text(good_json().replace('"width_mm": 210.0', '"width_mm": NaN'))
    folder_out = tmp_path / "taken.png"
    folder_out.mkdir()
    cases = {
        "a folder as the project": [str(tmp_path)],
        "a missing project": [str(tmp_path / "missing.json")],
        "invalid JSON": [str(tmp_path / "bad.json")],
        "NaN in the file": [str(tmp_path / "nan.json")],
        "output is a folder": [make_project_file(tmp_path), "--out", str(folder_out)],
        "output without an extension": [make_project_file(tmp_path), "--out", str(tmp_path / "noext")],
    }
    for label, argv in cases.items():
        with pytest.raises(SystemExit) as stop:
            compose.main(argv)
        assert stop.value.code == 1, label
        captured = capsys.readouterr()
        assert "Traceback" not in captured.err and "error" in captured.err.lower(), label


@pytest.mark.parametrize("flag, value", [("--scale", "nan"), ("--scale", "5"), ("--dx", "inf"), ("--dy", "-99")])
def test_export_command_line_bad_adjustments(tmp_path, capsys, flag, value):
    assert export.main([make_project_file(tmp_path), "--png", str(tmp_path / "x.png"), flag, value]) == 1
    no_traceback(capsys.readouterr())
    assert not (tmp_path / "x.png").exists()


def test_a_real_process_prints_one_line_and_no_traceback():
    for module, args in (
        ("handwriting_sim.core.render", ["Hi", "--size", "-5"]),
        ("handwriting_sim.core.render", ["Hi", "--file", "no/such/file.txt"]),
        ("handwriting_sim.core.compose", ["no/such/project.json"]),
        ("handwriting_sim.core.export", ["no/such/project.json", "--png", "x.png"]),
    ):
        done = subprocess.run([sys.executable, "-m", module, *args], capture_output=True, text=True, timeout=60)
        assert done.returncode in (1, 2), (module, args, done.stderr)
        assert "Traceback" not in done.stderr and "error" in done.stderr.lower(), done.stderr
        assert math.isfinite(done.returncode)
