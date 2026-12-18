import pytest
from PIL import Image, ImageChops, ImageDraw

from handwriting_sim.core.compose import main, render_project
from handwriting_sim.core.project import Project, Style, Zone, save_project

DPI = 150  # lower than 300 so the tests run fast
PAGE = (1240, 1754)  # A4 at 150 DPI


def px(mm: float) -> int:
    return round(mm / 25.4 * DPI)


def project(zones, template=None, jitter=0, **kw) -> Project:
    return Project(
        dpi=DPI, template=template, zones=zones, style=Style(size_pt=12, jitter=jitter), **kw
    )


def rect(zone: Zone, grow: int = 0):
    x, y = px(zone.x_mm), px(zone.y_mm)
    return (x - grow, y - grow, x + px(zone.width_mm) + grow, y + px(zone.height_mm) + grow)


def ink_box(image, box):
    """Bounding box of everything that is not white inside ``box`` (or None)."""
    return ImageChops.invert(image.crop(box)).getbbox()


def make_template(path, size=PAGE, line_y=None):
    image = Image.new("RGB", size, "white")
    if line_y is not None:
        ImageDraw.Draw(image).line([(0, line_y), (size[0], line_y)], fill="black", width=5)
    image.save(path)
    return image


def test_no_template_gives_a_white_page_of_the_right_size():
    result = render_project(project([]))
    assert result.page.size == PAGE
    assert ink_box(result.page, (0, 0) + PAGE) is None
    assert result.overflow == []


def test_text_lands_inside_its_zone_and_nowhere_else():
    zones = [
        Zone("Name", 40, 50, 100, 10, text="Jane Example"),
        Zone("Notes", 40, 100, 100, 30, text="Line one\nLine two"),
    ]
    page = render_project(project(zones)).page
    for zone in zones:
        assert ink_box(page, rect(zone)) is not None, zone.name
    blank = page.copy()
    for zone in zones:
        ImageDraw.Draw(blank).rectangle(rect(zone, grow=4), fill="white")
    assert ink_box(blank, (0, 0) + PAGE) is None


def test_template_lines_stay_visible_and_ink_never_lightens_them(tmp_path):
    zone = Zone("Name", 40, 50, 100, 12, text="Jane Example Smith")
    line_y = px(56)  # a black line right through the middle of the text
    template = make_template(tmp_path / "form.png", line_y=line_y)
    page = render_project(project([zone], template=str(tmp_path / "form.png"))).page
    assert ImageChops.lighter(page, template).tobytes() == template.tobytes()  # never lighter
    assert page.getpixel((5, line_y)) == (0, 0, 0)  # the printed line is still black
    assert ink_box(page.crop(rect(zone)), (0, 0, px(100), px(12))) is not None


def test_overflowing_text_is_cut_and_reported():
    zone = Zone("Small", 40, 50, 100, 10, text="one\ntwo\nthree")
    result = render_project(project([zone]))
    assert result.overflow == ["Small"]
    box = ink_box(result.page, (0, 0) + PAGE)
    assert box[3] <= rect(zone)[3] + 2  # nothing drawn below the zone


def test_text_that_fits_is_not_reported():
    zone = Zone("Name", 40, 50, 100, 10, text="Jane")
    assert render_project(project([zone])).overflow == []


def test_trailing_blank_lines_do_not_count():
    zone = Zone("Name", 40, 50, 100, 10, text="Jane\n\n\n")
    assert render_project(project([zone])).overflow == []


def test_empty_zone_text_is_skipped():
    page = render_project(project([Zone("Empty", 40, 50, 100, 10, text="  ")])).page
    assert ink_box(page, (0, 0) + PAGE) is None


def test_middle_alignment_centres_the_text_and_top_aligns_to_the_top():
    size_px = 12 / 72 * DPI
    middle = Zone("M", 40, 100, 100, 40, text="Hi", valign="middle")
    top = Zone("T", 40, 100, 100, 40, text="Hi", valign="top")
    box_m = ink_box(render_project(project([middle])).page, rect(middle))
    box_t = ink_box(render_project(project([top])).page, rect(top))
    zone_height = px(40)
    centre = (box_m[1] + box_m[3]) / 2
    assert abs(centre - zone_height / 2) <= 0.3 * size_px
    assert -2 <= box_t[1] <= 0.4 * size_px


def test_zone_style_override_is_applied():
    small = Zone("S", 40, 50, 100, 30, text="Hello")
    big = Zone("B", 40, 100, 100, 30, text="Hello", style={"size_pt": 24})
    page = render_project(project([small, big])).page
    small_box, big_box = ink_box(page, rect(small)), ink_box(page, rect(big))
    assert (big_box[3] - big_box[1]) > 1.5 * (small_box[3] - small_box[1])


def test_changing_one_zone_does_not_change_another():
    a = Zone("A", 40, 50, 100, 12, text="First text")
    b = Zone("B", 40, 100, 100, 12, text="Second text")
    before = render_project(project([a, b], jitter=1)).page
    a_changed = Zone("A", 40, 50, 100, 12, text="Completely different words here")
    after = render_project(project([a_changed, b], jitter=1)).page
    assert before.crop(rect(b, 6)).tobytes() == after.crop(rect(b, 6)).tobytes()
    assert before.crop(rect(a, 6)).tobytes() != after.crop(rect(a, 6)).tobytes()


def test_same_project_gives_identical_bytes():
    zones = [Zone("Name", 40, 50, 100, 12, text="Jane Example")]
    first = render_project(project(zones, jitter=1, seed=3)).page
    second = render_project(project(zones, jitter=1, seed=3)).page
    other = render_project(project(zones, jitter=1, seed=4)).page
    assert first.tobytes() == second.tobytes()
    assert first.tobytes() != other.tobytes()


def test_template_of_the_same_shape_is_scaled_to_the_page(tmp_path):
    make_template(tmp_path / "small.png", size=(620, 877), line_y=400)
    page = render_project(project([], template=str(tmp_path / "small.png"))).page
    assert page.size == PAGE
    assert page.getpixel((5, 800)) != (255, 255, 255)  # the scaled line (400 * 2) is there


def test_template_of_a_different_shape_is_an_error(tmp_path):
    make_template(tmp_path / "square.png", size=(1000, 1000))
    with pytest.raises(ValueError, match="same shape"):
        render_project(project([], template=str(tmp_path / "square.png")))


def test_missing_template_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="Template image not found"):
        render_project(project([], template=str(tmp_path / "nope.png")))


def test_unreadable_template_is_an_error(tmp_path):
    (tmp_path / "bad.png").write_text("this is not an image")
    with pytest.raises(ValueError, match="Cannot read template"):
        render_project(project([], template=str(tmp_path / "bad.png")))


def test_transparent_template_counts_as_white(tmp_path):
    Image.new("RGBA", PAGE, (0, 0, 0, 0)).save(tmp_path / "clear.png")
    page = render_project(project([], template=str(tmp_path / "clear.png"))).page
    assert ink_box(page, (0, 0) + PAGE) is None


def test_missing_font_file_is_an_error(tmp_path):
    p = project([Zone("Name", 40, 50, 100, 10, text="Jane")])
    p.style.font_path = str(tmp_path / "nope.ttf")
    with pytest.raises(FileNotFoundError, match="Font file not found"):
        render_project(p)


def test_invalid_project_is_rejected_before_drawing():
    with pytest.raises(ValueError):
        render_project(project([Zone("Bad", 40, 50, 0, 10, text="x")]))


# ----- command line -----


def write_project(tmp_path, zones, template=None) -> str:
    p = project(zones, template=template)
    path = tmp_path / "p.json"
    save_project(p, path)
    return str(path)


def test_cli_writes_a_png(tmp_path, capsys):
    path = write_project(tmp_path, [Zone("Name", 40, 50, 100, 10, text="Jane")])
    out = tmp_path / "out" / "page.png"
    assert main([path, "--out", str(out)]) == 0
    assert out.exists()
    with Image.open(out) as saved:  # closed again, so no file is left open
        assert saved.size == PAGE
    assert str(out) in capsys.readouterr().out


def test_cli_relative_template_is_found_next_to_the_project(tmp_path):
    make_template(tmp_path / "form.png", line_y=300)
    path = write_project(tmp_path, [], template="form.png")
    out = tmp_path / "page.png"
    assert main([path, "--out", str(out)]) == 0
    with Image.open(out) as saved:
        assert saved.getpixel((5, 300)) == (0, 0, 0)


def test_cli_warns_about_overflow(tmp_path, capsys):
    path = write_project(tmp_path, [Zone("Small", 40, 50, 100, 10, text="a\nb\nc")])
    assert main([path, "--out", str(tmp_path / "o.png")]) == 0
    assert "'Small'" in capsys.readouterr().err


def test_cli_bad_project_exits_with_error(tmp_path, capsys):
    for bad in (tmp_path / "missing.json", tmp_path / "bad.json"):
        if bad.name == "bad.json":
            bad.write_text("{ nope", encoding="utf-8")
        with pytest.raises(SystemExit) as info:
            main([str(bad), "--out", str(tmp_path / "x.png")])
        assert info.value.code == 1
    assert not (tmp_path / "x.png").exists()
