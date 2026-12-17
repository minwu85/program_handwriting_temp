"""Get a rendered page out of the program: PNG, PDF, and helpers for printing.

No GUI code here. Sizes on paper are in millimetres; ``dpi`` turns them into pixels.

Command line:
    python -m handwriting_sim.core.export project.json --png page.png --pdf page.pdf
    python -m handwriting_sim.core.export project.json --calibration calibration.png
"""

import argparse
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from handwriting_sim.core.render import MM_PER_INCH

MAX_SHIFT_MM = 20.0
MIN_SCALE, MAX_SCALE = 90.0, 110.0
CALIBRATION_BAR_MM = 100.0
CROSS_INSET_MM = 10.0


def mm_to_px(mm: float, dpi: int) -> int:
    return round(mm * dpi / MM_PER_INCH)


def save_png(page: Image.Image, path: str | Path, dpi: int) -> Path:
    """Write ``page`` as a PNG that remembers its DPI. Missing folders are created."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path, dpi=(dpi, dpi))
    return path


def save_pdf(pages: list[Image.Image], path: str | Path, dpi: int) -> Path:
    """Write one PDF page per image, each at its real size (pixels / dpi), without lossy compression."""
    try:
        import img2pdf
    except ImportError as problem:
        raise ImportError("PDF export needs img2pdf. Install it with:  pip install img2pdf") from problem
    if not pages:
        raise ValueError("there are no pages to write")
    if dpi <= 0:
        raise ValueError("dpi must be above 0")
    blobs = []
    for page in pages:
        buffer = io.BytesIO()
        page.convert("RGB").save(buffer, format="PNG", dpi=(dpi, dpi))
        blobs.append(buffer.getvalue())
    pdf = img2pdf.convert(blobs, layout_fun=img2pdf.get_fixed_dpi_layout_fun((dpi, dpi)))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf)
    return path


def check_adjust(dx_mm: float, dy_mm: float, scale_percent: float) -> None:
    if abs(dx_mm) > MAX_SHIFT_MM or abs(dy_mm) > MAX_SHIFT_MM:
        raise ValueError(f"the shift must be within {MAX_SHIFT_MM:g} mm")
    if not MIN_SCALE <= scale_percent <= MAX_SCALE:
        raise ValueError(f"the scale must be between {MIN_SCALE:g} and {MAX_SCALE:g} percent")


def apply_print_adjust(
    page: Image.Image, dx_mm: float = 0.0, dy_mm: float = 0.0, scale_percent: float = 100.0, dpi: int = 300
) -> Image.Image:
    """The page shifted (right, down for positive values) and scaled about its centre.

    The result has the same size as ``page``; places the content no longer covers are white and
    anything pushed past the edge is cut off. With no adjustment the page is returned unchanged.
    """
    check_adjust(dx_mm, dy_mm, scale_percent)
    if dx_mm == 0 and dy_mm == 0 and scale_percent == 100:
        return page.copy()
    width, height = page.size
    factor = scale_percent / 100.0
    scaled = page if factor == 1 else page.resize((round(width * factor), round(height * factor)), Image.LANCZOS)
    left = round(width / 2 + mm_to_px(dx_mm, dpi) - scaled.width / 2)
    top = round(height / 2 + mm_to_px(dy_mm, dpi) - scaled.height / 2)
    canvas = Image.new("RGB", page.size, "white")
    canvas.paste(scaled.convert("RGB"), (left, top))
    return canvas


def scale_from_measured(measured_mm: float, expected_mm: float = CALIBRATION_BAR_MM) -> float:
    """The scale percent that makes a bar that printed ``measured_mm`` long come out ``expected_mm`` long."""
    if measured_mm <= 0 or expected_mm <= 0:
        raise ValueError("lengths must be above 0")
    return round(expected_mm / measured_mm * 100.0, 2)


def calibration_page(width_mm: float, height_mm: float, dpi: int = 300) -> Image.Image:
    """A test sheet: crosses 10 mm inside each corner, a 100 mm bar, and 10 mm ticks along two edges.

    Print it at 100% ("actual size", not "fit to page"), measure the bar and the distances
    between the crosses with a ruler, and use the numbers to set the print adjustment.
    """
    if width_mm < 130 or height_mm < 80:
        raise ValueError("the calibration page needs a page of at least 130 x 80 mm")
    px = lambda mm: mm_to_px(mm, dpi)  # noqa: E731
    line = max(1, px(0.25))
    page = Image.new("RGB", (px(width_mm), px(height_mm)), "white")
    draw = ImageDraw.Draw(page)

    arm = px(5)
    for cx_mm in (CROSS_INSET_MM, width_mm - CROSS_INSET_MM):
        for cy_mm in (CROSS_INSET_MM, height_mm - CROSS_INSET_MM):
            cx, cy = px(cx_mm), px(cy_mm)
            draw.line([(cx - arm, cy), (cx + arm, cy)], fill="black", width=line)
            draw.line([(cx, cy - arm), (cx, cy + arm)], fill="black", width=line)

    # Ticks every 10 mm along the top and left edges, longer every 50 mm.
    for i in range(1, int(max(width_mm, height_mm) // 10) + 1):
        length = px(5 if i % 5 == 0 else 3)
        if i * 10 <= width_mm:
            draw.line([(px(i * 10), 0), (px(i * 10), length)], fill="black", width=line)
        if i * 10 <= height_mm:
            draw.line([(0, px(i * 10)), (length, px(i * 10))], fill="black", width=line)

    bar_left = px((width_mm - CALIBRATION_BAR_MM) / 2)
    bar_right = bar_left + px(CALIBRATION_BAR_MM)
    bar_y = px(40)
    tick = px(4)
    draw.line([(bar_left, bar_y), (bar_right, bar_y)], fill="black", width=line)
    for x in (bar_left, bar_right):
        draw.line([(x, bar_y - tick), (x, bar_y + tick)], fill="black", width=line)

    font = ImageFont.load_default(px(3.5))
    lines = [
        "Calibration page. Print at 100% (actual size, no 'fit to page').",
        f"The bar is {CALIBRATION_BAR_MM:g} mm long. The crosses are {CROSS_INSET_MM:g} mm from the page edges.",
        "Measure the bar and enter it in the print adjustment.",
    ]
    for n, text in enumerate(lines):
        draw.text((px(15), px(52 + n * 6)), text, fill="black", font=font)
    return page


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export a project page as PNG or PDF, or make a calibration page.")
    parser.add_argument("project", nargs="?", help="project .json file")
    parser.add_argument("--png", help="write the page as a PNG")
    parser.add_argument("--pdf", help="write the page as a PDF (needs img2pdf)")
    parser.add_argument("--calibration", help="write a calibration page PNG (the project's page size, or A4)")
    parser.add_argument("--dx", type=float, default=0.0, help="shift right in mm (printer correction)")
    parser.add_argument("--dy", type=float, default=0.0, help="shift down in mm (printer correction)")
    parser.add_argument("--scale", type=float, default=100.0, help="scale in percent (printer correction)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not (args.png or args.pdf or args.calibration):
        parser.error("choose at least one of --png, --pdf, --calibration")
    if (args.png or args.pdf) and not args.project:
        parser.error("--png and --pdf need a project file")
    from handwriting_sim.core.compose import render_project
    from handwriting_sim.core.project import Project, load_project

    try:
        project = load_project(args.project) if args.project else Project()
        if args.png or args.pdf:
            result = render_project(project)
            if result.overflow:
                print(f"warning: the text does not fit in: {', '.join(result.overflow)}", file=sys.stderr)
            page = apply_print_adjust(result.page, args.dx, args.dy, args.scale, project.dpi)
            if args.png:
                print(f"wrote {save_png(page, args.png, project.dpi)}")
            if args.pdf:
                print(f"wrote {save_pdf([page], args.pdf, project.dpi)}")
        if args.calibration:
            sheet = calibration_page(project.page_width_mm, project.page_height_mm, project.dpi)
            print(f"wrote {save_png(sheet, args.calibration, project.dpi)}")
    except (ValueError, OSError, ImportError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
