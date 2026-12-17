import pytest
from PIL import ImageChops

from handwriting_sim.core.fonts import load_font
from handwriting_sim.core.render import PageSpec, main, render_pages, save_pages


def has_ink(page) -> bool:
    """True if the page is not entirely white."""
    return ImageChops.difference(page, page.copy().point(lambda _: 255)).getbbox() is not None


def test_a4_300dpi_size():
    spec = PageSpec()
    assert (spec.width_px, spec.height_px) == (2480, 3508)


def test_short_text_makes_one_page_with_ink():
    pages = render_pages("Hello world")
    assert len(pages) == 1
    assert pages[0].size == (2480, 3508)
    assert has_ink(pages[0])


def test_empty_text_gives_one_blank_page():
    pages = render_pages("")
    assert len(pages) == 1
    assert not has_ink(pages[0])


def test_long_text_goes_to_several_pages():
    assert len(render_pages("line\n" * 200)) > 1


def test_same_input_gives_identical_pages():
    a = render_pages("Same text")[0]
    b = render_pages("Same text")[0]
    assert a.tobytes() == b.tobytes()


def test_text_stays_inside_margins():
    spec = PageSpec()
    page = render_pages("word " * 400)[0]
    left, top, right, bottom = ImageChops.invert(page).getbbox()
    assert left >= spec.margin_px - 5
    assert right <= spec.width_px - spec.margin_px + 5
    assert bottom <= spec.height_px - spec.margin_px + 5


def test_margins_too_big_is_an_error():
    with pytest.raises(ValueError):
        render_pages("x", spec=PageSpec(margin_mm=200))


def test_missing_font_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_font(tmp_path / "nope.ttf", 20)


def test_save_pages_names(tmp_path):
    pages = render_pages("line\n" * 200)
    paths = save_pages(pages, tmp_path / "out" / "p.png", 300)
    assert [p.name for p in paths][:2] == ["p_1.png", "p_2.png"]
    assert all(p.exists() for p in paths)


def test_cli_writes_a_png(tmp_path, capsys):
    out = tmp_path / "hello.png"
    assert main(["Hello", "--out", str(out)]) == 0
    assert out.exists()
    assert str(out) in capsys.readouterr().out


def test_cli_bad_font_exits_with_error(tmp_path):
    with pytest.raises(SystemExit) as info:
        main(["Hello", "--font", str(tmp_path / "nope.ttf"), "--out", str(tmp_path / "x.png")])
    assert info.value.code == 1
