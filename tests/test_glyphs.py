"""0.8.0: characters a font cannot draw are reported instead of silently printed as boxes."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import ImageFont

from handwriting_sim.core.compose import render_project
from handwriting_sim.core.fonts import describe_missing, load_font, missing_characters
from handwriting_sim.core.project import Project, Style, Zone, save_project

WINDOWS_FONTS = Path("C:/Windows/Fonts")
INK_FREE = WINDOWS_FONTS / "Inkfree.ttf"  # no Chinese, no emoji
YAHEI = WINDOWS_FONTS / "msyh.ttc"  # has Chinese, no emoji
needs_ink_free = pytest.mark.skipif(not INK_FREE.is_file(), reason="Ink Free is not installed here")
needs_yahei = pytest.mark.skipif(not YAHEI.is_file(), reason="Microsoft YaHei is not installed here")


@pytest.fixture(scope="module")
def builtin():
    return load_font(None, 30)


# ----- the check -----


def test_plain_text_is_fine_with_the_built_in_font(builtin):
    assert missing_characters(builtin, "Hello, World! 0123456789 .,;:?-()") == []


def test_an_empty_text_and_only_white_space_report_nothing(builtin):
    assert missing_characters(builtin, "") == []
    assert missing_characters(builtin, " \t\n\r\n  \u00a0\u3000") == []


def test_characters_the_built_in_font_lacks_are_reported_once_in_order_of_first_use(builtin):
    assert missing_characters(builtin, "a é b 中 é ß 中 😀 €") == ["é", "中", "ß", "😀", "€"]


def test_a_character_with_ink_is_never_reported_by_mistake(builtin):
    # Every printable ASCII character is in the built-in font and must not look "missing".
    ascii_text = "".join(chr(code) for code in range(33, 127))
    assert missing_characters(builtin, ascii_text) == []


@needs_ink_free
def test_ink_free_cannot_draw_chinese_or_emoji_but_draws_accents_and_the_euro_sign():
    font = load_font(INK_FREE, 40)
    assert missing_characters(font, "Jane é ß € Zoë") == []
    assert missing_characters(font, "Jane 中文 😀") == ["中", "文", "😀"]


@needs_yahei
def test_a_font_with_chinese_reports_only_what_it_lacks():
    font = load_font(YAHEI, 40)
    assert missing_characters(font, "姓名 Jane 地址") == []
    assert missing_characters(font, "姓名 😀") == ["😀"]


def test_the_check_does_not_depend_on_the_size_of_the_font():
    for size in (8, 40, 120):
        assert missing_characters(load_font(None, size), "é中") == ["é", "中"]


def test_control_characters_are_not_blamed_on_the_font_and_odd_ones_never_raise(builtin):
    assert missing_characters(builtin, "a\x00b\x07c\x1bd") == []  # not printable: nothing to draw
    assert isinstance(missing_characters(builtin, "\u200b\u0301\ufeff\ue000"), list)  # zero-width, combining, private use


def test_a_font_that_draws_nothing_for_a_missing_character_cannot_be_checked_so_nothing_is_reported():
    class BlankFont:  # every character, even the one no font has, comes out empty
        def getmask(self, text):
            return b"\x00\x00\x00"

    assert missing_characters(BlankFont(), "中é") == []


def test_white_space_is_never_reported_even_if_a_font_draws_it_like_a_missing_character():
    class AllBoxes:  # a font that draws the same shape for every character
        def getmask(self, text):
            return b"\x01\x02\x03"

    assert missing_characters(AllBoxes(), "a b\tc\nd\u3000e") == ["a", "b", "c", "d", "e"]


def test_a_font_that_fails_on_a_character_never_breaks_the_check():
    class FailingFont:
        def getmask(self, text):
            if text == "\U0010ffff":
                return b"\x01\x02"
            raise OSError("cannot draw this")

    assert missing_characters(FailingFont(), "ab") == []

    class NoMissingShape:
        def getmask(self, text):
            raise ValueError("nothing")

    assert missing_characters(NoMissingShape(), "ab") == []


def test_describe_missing_names_the_zone_and_the_characters_and_shortens_long_lists():
    sentence = describe_missing("Name", ["中", "文"])
    assert "'Name'" in sentence and "中 文" in sentence and "Choose another font" in sentence and "boxes" in sentence
    assert "zone" not in describe_missing(None, ["中"])
    assert "中 U+4E2D" in describe_missing(None, ["中"], codes=True) and "U+" not in sentence
    long = describe_missing("Z", [chr(0x4E00 + i) for i in range(20)])
    assert "and 12 more" in long and long.count("\u4e00") == 1 and chr(0x4E00 + 8) not in long


# ----- the render result -----


def project_with(font, *zones) -> Project:
    return Project(dpi=60, style=Style(size_pt=14, font_path=str(font) if font else None), zones=list(zones))


def test_the_render_result_lists_missing_characters_per_zone():
    result = render_project(project_with(None, Zone("Name", 10, 10, 120, 15, text="Jane é"), Zone("Plain", 10, 40, 120, 15, text="Jane")))
    assert result.missing == {"Name": ["é"]} and result.overflow == []


def test_a_clean_project_has_no_missing_characters():
    result = render_project(project_with(None, Zone("A", 10, 10, 120, 15, text="Hello world")))
    assert result.missing == {}


def test_a_zone_with_no_text_is_not_checked_and_a_page_is_still_produced():
    result = render_project(project_with(None, Zone("Empty", 10, 10, 50, 10), Zone("Boxes", 10, 40, 50, 10, text="中中")))
    assert result.missing == {"Boxes": ["中"]} and result.page.size[0] > 0


def test_text_that_does_not_fit_still_reports_its_missing_characters():
    result = render_project(project_with(None, Zone("Tiny", 10, 10, 20, 4, text="中文 and more text that will not fit at all")))
    assert result.overflow == ["Tiny"] and result.missing == {"Tiny": ["中", "文"]}


def test_a_zone_style_font_is_the_one_that_is_checked():
    fonts = [f for f in (INK_FREE, YAHEI) if f.is_file()]
    if len(fonts) < 2:
        pytest.skip("needs both Ink Free and Microsoft YaHei")
    zone = Zone("Own font", 10, 10, 120, 15, text="姓名")
    zone.style["font_path"] = str(YAHEI)
    result = render_project(project_with(INK_FREE, zone))
    assert result.missing == {}  # the zone uses YaHei, which has these characters


# ----- the command-line tools say it too -----


def run(*args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}  # the console of the test machine may not be UTF-8
    return subprocess.run([sys.executable, "-m", *args], capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)


def test_the_compose_command_warns_about_missing_characters(tmp_path):
    save_project(Project(dpi=60, zones=[Zone("Name", 10, 10, 120, 15, text="Jane 中")], base_dir=tmp_path), tmp_path / "p.json")
    done = run("handwriting_sim.core.compose", str(tmp_path / "p.json"), "--out", str(tmp_path / "o.png"))
    assert done.returncode == 0 and (tmp_path / "o.png").is_file()  # the page is still made
    assert "warning:" in done.stderr and "'Name'" in done.stderr and "中 U+4E2D" in done.stderr


def test_the_render_command_warns_about_missing_characters(tmp_path):
    done = run("handwriting_sim.core.render", "Hello é", "--seed", "1", "--dpi", "60", "--out", str(tmp_path / "o.png"))
    assert done.returncode == 0 and "warning:" in done.stderr and "é U+00E9" in done.stderr


def test_the_render_command_is_quiet_when_every_character_can_be_drawn(tmp_path):
    done = run("handwriting_sim.core.render", "Hello", "--seed", "1", "--dpi", "60", "--out", str(tmp_path / "o.png"))
    assert done.returncode == 0 and "warning" not in done.stderr
