import re
import sys
import zlib

import pytest
from PIL import Image, ImageChops

from handwriting_sim.core import export
from handwriting_sim.core.export import (
    apply_print_adjust,
    calibration_page,
    mm_to_px,
    save_pdf,
    save_png,
    scale_from_measured,
)
from handwriting_sim.core.project import Project, Style, Zone, save_project

img2pdf = pytest.importorskip("img2pdf")


def marked_page(size=(600, 800), at=(100, 200)) -> Image.Image:
    """A white page with one black 10 x 10 square at ``at``."""
    page = Image.new("RGB", size, "white")
    page.paste((0, 0, 0), (at[0], at[1], at[0] + 10, at[1] + 10))
    return page


def black_box(page: Image.Image, threshold: int = 255):
    """Bounding box of the pixels darker than ``threshold`` (default: anything not pure white)."""
    return page.convert("L").point(lambda v: 255 if v < threshold else 0).getbbox()


# ----- PNG -----


def test_save_png_keeps_pixels_and_dpi_and_makes_folders(tmp_path):
    page = marked_page()
    path = save_png(page, tmp_path / "new" / "folder" / "p.png", 200)
    with Image.open(path) as saved:
        assert saved.size == page.size and round(saved.info["dpi"][0]) == 200
        assert ImageChops.difference(saved.convert("RGB"), page).getbbox() is None


# ----- PDF -----


def read_pdf(data: bytes):
    """(page width pt, page height pt, image width, image height, raw RGB bytes) of a one-page PDF."""
    box = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]", data)
    assert box, "no MediaBox"
    width_pt, height_pt = float(box.group(3)) - float(box.group(1)), float(box.group(4)) - float(box.group(2))
    marker = data.find(b"/Subtype /Image")
    assert marker >= 0, "no embedded image"
    begin = data.rfind(b" obj", 0, marker)
    stream_at = re.compile(rb"stream\r?\n").search(data, marker)
    header = data[begin : stream_at.start()]  # the whole image dictionary, nested parts included
    w, h = (int(re.search(rb"/" + k + rb"\s+(\d+)", header).group(1)) for k in (b"Width", b"Height"))
    assert b"DCTDecode" not in header, "the image must not be lossy (JPEG)"
    start = stream_at.end()
    raw = zlib.decompress(data[start : data.index(b"endstream", start)].rstrip(b"\r\n"))
    predictor = re.search(rb"/Predictor\s+(\d+)", header)
    colors = int(re.search(rb"/Colors\s+(\d+)", header).group(1)) if predictor else 3
    if predictor and int(predictor.group(1)) >= 10:  # PNG row filters: undo them
        stride, bpp, rows, prev = w * colors, colors, [], bytearray(w * colors)
        for y in range(h):
            kind, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if kind == 1:
                    line[i] = (line[i] + a) & 255
                elif kind == 2:
                    line[i] = (line[i] + b) & 255
                elif kind == 3:
                    line[i] = (line[i] + (a + b) // 2) & 255
                elif kind == 4:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
            rows.append(bytes(line))
            prev = line
        raw = b"".join(rows)
    return width_pt, height_pt, w, h, raw


def test_pdf_has_the_real_page_size_and_the_exact_pixels(tmp_path):
    page = marked_page((827, 1169), (300, 400))  # A4 at 100 dpi
    path = save_pdf([page], tmp_path / "p.pdf", 100)
    data = path.read_bytes()
    assert data.startswith(b"%PDF")
    width_pt, height_pt, w, h, raw = read_pdf(data)
    assert (w, h) == (827, 1169)
    assert width_pt / 72 * 25.4 == pytest.approx(210, abs=0.2) and height_pt / 72 * 25.4 == pytest.approx(297, abs=0.2)
    assert Image.frombytes("RGB", (w, h), raw).tobytes() == page.tobytes()  # nothing lost


def test_pdf_page_count_and_folder(tmp_path):
    path = save_pdf([marked_page(), marked_page()], tmp_path / "a" / "b" / "two.pdf", 100)
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", path.read_bytes())) == 2


def test_pdf_accepts_non_rgb_pages(tmp_path):
    assert save_pdf([Image.new("L", (100, 100), 200)], tmp_path / "g.pdf", 100).stat().st_size > 0


@pytest.mark.parametrize("pages, dpi", [([], 300), ([marked_page()], 0)])
def test_pdf_rejects_bad_input(tmp_path, pages, dpi):
    with pytest.raises(ValueError):
        save_pdf(pages, tmp_path / "x.pdf", dpi)
    assert not (tmp_path / "x.pdf").exists()


def test_a_missing_img2pdf_gives_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "img2pdf", None)
    with pytest.raises(ImportError, match="pip install img2pdf"):
        save_pdf([marked_page()], tmp_path / "x.pdf", 100)


# ----- print adjustment -----


def test_no_adjustment_returns_an_identical_copy():
    page = marked_page()
    out = apply_print_adjust(page)
    assert out is not page and out.tobytes() == page.tobytes()


def test_a_shift_moves_the_mark_by_the_right_distance():
    dpi = 254  # 10 px per mm
    out = apply_print_adjust(marked_page(), dx_mm=3, dy_mm=-2, dpi=dpi)
    assert out.size == (600, 800) and black_box(out) == (130, 180, 140, 190)


def test_shift_leaves_white_and_cuts_what_goes_past_the_edge():
    out = apply_print_adjust(marked_page(at=(595, 100)), dx_mm=2, dpi=254)
    assert black_box(out) is None  # pushed completely off the right edge
    assert out.getpixel((0, 0)) == (255, 255, 255)


def test_scaling_keeps_the_page_centre_fixed_and_the_size_unchanged():
    page = marked_page(at=(295, 395))  # a mark right at the centre (10 px wide, centred at 300, 400)
    big = apply_print_adjust(page, scale_percent=110)
    assert big.size == page.size
    left, top, right, bottom = black_box(big, 128)  # ignore the faint blur at the edges
    assert (left + right) / 2 == pytest.approx(300, abs=1) and (top + bottom) / 2 == pytest.approx(400, abs=1)
    assert right - left == pytest.approx(11, abs=1)


def test_scaling_moves_marks_away_from_the_centre():
    page = marked_page(at=(500, 700))
    assert black_box(apply_print_adjust(page, scale_percent=102))[0] > 500
    assert black_box(apply_print_adjust(page, scale_percent=98))[0] < 500


@pytest.mark.parametrize("kwargs", [{"dx_mm": 21}, {"dy_mm": -21}, {"scale_percent": 89}, {"scale_percent": 111}])
def test_adjustment_limits(kwargs):
    with pytest.raises(ValueError):
        apply_print_adjust(marked_page(), **kwargs)


def test_scale_from_measured():
    assert scale_from_measured(100) == 100
    assert scale_from_measured(98) == pytest.approx(102.04)
    assert scale_from_measured(102) == pytest.approx(98.04)
    assert scale_from_measured(50, 50) == 100
    for bad in (0, -5):
        with pytest.raises(ValueError):
            scale_from_measured(bad)


def test_the_measured_scale_really_corrects_the_bar():
    dpi = 254  # 10 px per mm
    sheet = calibration_page(210, 297, dpi)

    def bar_mm(page) -> float:
        # A shrunk printout has fewer pixels at the same physical pixel size (0.1 mm), so the
        # bar's length on paper is simply its pixel count / 10.
        y = round(400 * page.height / sheet.height)
        xs = [x for x in range(int(200 * page.width / sheet.width), page.width) if dark(page, x, y)]
        return (xs[-1] - xs[0]) / 10

    def printer_shrinks_2_percent(page):
        return page.resize((round(page.width * 0.98), round(page.height * 0.98)), Image.LANCZOS)

    assert bar_mm(printer_shrinks_2_percent(sheet)) == pytest.approx(98, abs=0.3)  # the problem
    corrected = apply_print_adjust(sheet, scale_percent=scale_from_measured(98.0), dpi=dpi)
    assert corrected.size == sheet.size
    # the ink was enlarged by about 2%, so the shrinking printer now gives 100 mm again
    assert bar_mm(printer_shrinks_2_percent(corrected)) * 1.0 == pytest.approx(100, abs=0.5)


# ----- calibration page -----


def dark(page, x, y) -> bool:
    return page.getpixel((x, y))[0] < 128


def test_calibration_page_size_and_marks_in_the_right_place():
    dpi = 254  # 10 px per mm, easy to read
    page = calibration_page(210, 297, dpi)
    assert page.size == (2100, 2970)
    for x_mm, y_mm in ((10, 10), (200, 10), (10, 287), (200, 287)):  # centre of each cross
        assert dark(page, x_mm * 10, y_mm * 10)
        assert dark(page, x_mm * 10 + 40, y_mm * 10) and dark(page, x_mm * 10, y_mm * 10 + 40)  # arms are 5 mm
        assert not dark(page, x_mm * 10 + 40, y_mm * 10 + 40)


def test_calibration_bar_is_exactly_100_mm():
    dpi = 254
    page = calibration_page(210, 297, dpi)
    y = 400
    xs = [x for x in range(200, page.width) if dark(page, x, y)]  # skip the edge ticks on the left
    assert xs[-1] - xs[0] == pytest.approx(1000, abs=3)
    assert (xs[0] + xs[-1]) / 2 == pytest.approx(1050, abs=3)  # centred on the page


def test_calibration_bar_length_holds_at_300_dpi():
    page = calibration_page(210, 297, 300)
    y = mm_to_px(40, 300)
    xs = [x for x in range(mm_to_px(20, 300), page.width) if dark(page, x, y)]  # skip the edge ticks
    assert (xs[-1] - xs[0]) / 300 * 25.4 == pytest.approx(100, abs=0.2)


def test_calibration_page_works_on_other_sizes_and_rejects_tiny_ones():
    assert calibration_page(148, 210, 100).size == (mm_to_px(148, 100), mm_to_px(210, 100))
    with pytest.raises(ValueError):
        calibration_page(100, 60, 100)


# ----- command line -----


@pytest.fixture
def project_file(tmp_path):
    save_project(
        Project(dpi=100, style=Style(size_pt=12, jitter=0), zones=[Zone("A", 20, 20, 100, 12, text="Hello")], base_dir=tmp_path),
        tmp_path / "p.json",
    )
    return tmp_path / "p.json"


def test_cli_writes_png_pdf_and_calibration(project_file, tmp_path, capsys):
    out = tmp_path / "out"
    code = export.main([str(project_file), "--png", str(out / "a.png"), "--pdf", str(out / "a.pdf"), "--calibration", str(out / "c.png")])
    assert code == 0 and all((out / n).is_file() for n in ("a.png", "a.pdf", "c.png"))
    with Image.open(out / "a.png") as a, Image.open(out / "c.png") as c:
        assert a.size == c.size == (827, 1169)


def test_cli_png_matches_the_api_and_the_adjustment_is_applied(project_file, tmp_path):
    from handwriting_sim.core.compose import render_project
    from handwriting_sim.core.project import load_project

    project = load_project(project_file)
    exact = render_project(project).page
    assert export.main([str(project_file), "--png", str(tmp_path / "a.png")]) == 0
    assert export.main([str(project_file), "--png", str(tmp_path / "b.png"), "--dx", "5"]) == 0
    with Image.open(tmp_path / "a.png") as a, Image.open(tmp_path / "b.png") as b:
        assert a.convert("RGB").tobytes() == exact.tobytes()
        assert black_box(b.convert("RGB"))[0] == black_box(a.convert("RGB"))[0] + mm_to_px(5, 100)


def test_cli_calibration_alone_needs_no_project(tmp_path):
    assert export.main(["--calibration", str(tmp_path / "c.png")]) == 0
    with Image.open(tmp_path / "c.png") as c:
        assert c.size == (2480, 3508)


@pytest.mark.parametrize("argv", [[], ["--png", "x.png"], ["p.json"]])
def test_cli_asks_for_what_is_missing(argv):
    with pytest.raises(SystemExit) as stop:
        export.main(argv)
    assert stop.value.code == 2


def test_cli_reports_problems_without_a_traceback(project_file, tmp_path, capsys):
    assert export.main([str(tmp_path / "missing.json"), "--png", str(tmp_path / "a.png")]) == 1
    assert export.main([str(project_file), "--png", str(tmp_path / "a.png"), "--scale", "50"]) == 1
    assert "error:" in capsys.readouterr().err and not (tmp_path / "a.png").exists()
