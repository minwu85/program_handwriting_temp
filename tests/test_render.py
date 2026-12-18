import pytest
from PIL import Image, ImageChops, ImageDraw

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


@pytest.mark.parametrize("jitter, allowed", [(0, 0.0), (1.0, 0.10), (2.0, 0.20)])
def test_text_stays_inside_margins(jitter, allowed):
    """Characters move a little, so allow 10% (20% at jitter 2) of the font size plus 5 px."""
    spec = PageSpec()
    size_px = 14 / 72 * spec.dpi
    slack = allowed * size_px + 5
    page = render_pages("word " * 400, jitter=jitter)[0]
    left, top, right, bottom = ImageChops.invert(page).getbbox()
    assert left >= spec.margin_px - slack
    assert right <= spec.width_px - spec.margin_px + slack
    assert bottom <= spec.height_px - spec.margin_px + slack


def test_jitter_zero_is_exactly_the_plain_drawing():
    spec = PageSpec()
    size_px = 14 / 72 * spec.dpi
    expected = Image.new("RGB", (spec.width_px, spec.height_px), "white")
    ImageDraw.Draw(expected).text(
        (spec.margin_px, spec.margin_px), "Plain", font=load_font(None, size_px), fill="#1b1b3a"
    )
    assert render_pages("Plain", jitter=0)[0].tobytes() == expected.tobytes()


def test_jitter_makes_the_page_different_from_plain():
    plain = render_pages("Hello there", jitter=0)[0].tobytes()
    assert render_pages("Hello there", jitter=1)[0].tobytes() != plain


def test_same_seed_same_page_different_seed_different_page():
    a = render_pages("Hello there", seed=1)[0].tobytes()
    assert a == render_pages("Hello there", seed=1)[0].tobytes()
    assert a != render_pages("Hello there", seed=2)[0].tobytes()


def test_negative_jitter_is_an_error():
    with pytest.raises(ValueError):
        render_pages("x", jitter=-1)


def test_cli_prints_seed_and_repeats_with_it(tmp_path, capsys):
    first, second = tmp_path / "a.png", tmp_path / "b.png"
    assert main(["Hello", "--seed", "5", "--out", str(first)]) == 0
    assert "seed: 5" in capsys.readouterr().err
    assert main(["Hello", "--seed", "5", "--out", str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()


def test_cli_random_seed_is_printed(tmp_path, capsys):
    main(["Hello", "--out", str(tmp_path / "r.png")])
    assert "seed: " in capsys.readouterr().err


def test_cli_negative_jitter_exits_with_error(tmp_path, capsys):
    with pytest.raises(SystemExit) as info:
        main(["Hello", "--jitter", "-1", "--out", str(tmp_path / "x.png")])
    assert info.value.code == 2  # a bad argument is reported before anything is drawn
    assert "--jitter must be a number from 0 to 3" in capsys.readouterr().err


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
