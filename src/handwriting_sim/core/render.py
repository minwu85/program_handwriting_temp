"""Text + font -> page images. (No handwriting look yet: that is version 0.2.0.)

Command line:
    python -m handwriting_sim.core.render "Hello" --font path/to/font.ttf
"""

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from handwriting_sim.core.fonts import load_font
from handwriting_sim.core.layout import wrap_text

MM_PER_INCH = 25.4
PT_PER_INCH = 72.0


@dataclass(frozen=True)
class PageSpec:
    """Paper size and margins. Defaults: A4 at 300 DPI with 20 mm margins."""

    width_mm: float = 210.0
    height_mm: float = 297.0
    dpi: int = 300
    margin_mm: float = 20.0

    def mm_to_px(self, mm: float) -> int:
        return round(mm / MM_PER_INCH * self.dpi)

    @property
    def width_px(self) -> int:
        return self.mm_to_px(self.width_mm)

    @property
    def height_px(self) -> int:
        return self.mm_to_px(self.height_mm)

    @property
    def margin_px(self) -> int:
        return self.mm_to_px(self.margin_mm)


def render_pages(
    text: str,
    font_path: str | Path | None = None,
    size_pt: float = 14.0,
    spec: PageSpec = PageSpec(),
    line_spacing: float = 1.5,
    ink: str = "#1b1b3a",
    background: str = "white",
) -> list[Image.Image]:
    """Draw ``text`` onto one or more pages and return them.

    ``size_pt`` is real point size, so it prints at the size you expect.
    ``line_spacing`` is a multiple of the font size.
    """
    size_px = size_pt / PT_PER_INCH * spec.dpi
    font = load_font(font_path, size_px)
    line_height = size_px * line_spacing

    box_width = spec.width_px - 2 * spec.margin_px
    box_height = spec.height_px - 2 * spec.margin_px
    if box_width <= 0 or box_height < line_height:
        raise ValueError("Margins are too large for the page, or the font is too big.")

    lines = wrap_text(text, box_width, font.getlength)
    lines_per_page = max(1, math.floor(box_height / line_height))

    pages: list[Image.Image] = []
    for start in range(0, max(len(lines), 1), lines_per_page):
        page = Image.new("RGB", (spec.width_px, spec.height_px), background)
        draw = ImageDraw.Draw(page)
        for row, line in enumerate(lines[start : start + lines_per_page]):
            y = spec.margin_px + row * line_height
            draw.text((spec.margin_px, y), line, font=font, fill=ink)
        pages.append(page)
    return pages


def save_pages(pages: list[Image.Image], out: str | Path, dpi: int) -> list[Path]:
    """Save one page as ``out``; several pages as ``name_1.png``, ``name_2.png``..."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if len(pages) == 1:
        targets = [out]
    else:
        targets = [out.with_name(f"{out.stem}_{i}{out.suffix}") for i in range(1, len(pages) + 1)]
    for page, target in zip(pages, targets):
        page.save(target, dpi=(dpi, dpi))
    return targets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render text onto a page image.")
    parser.add_argument("text", nargs="?", help="Text to render (or use --file).")
    parser.add_argument("--file", help="Read the text from a UTF-8 file.")
    parser.add_argument("--font", help="Path to a .ttf/.otf font (default: built-in font).")
    parser.add_argument("--size", type=float, default=14.0, help="Font size in points.")
    parser.add_argument("--line-spacing", type=float, default=1.5)
    parser.add_argument("--margin-mm", type=float, default=20.0)
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--ink", default="#1b1b3a", help="Text colour, e.g. #1b1b3a.")
    parser.add_argument("--out", default="output/page.png")
    args = parser.parse_args(argv)

    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    elif args.text is not None:
        text = args.text
    else:
        parser.error("give some text, or --file")

    try:
        pages = render_pages(
            text,
            font_path=args.font,
            size_pt=args.size,
            spec=PageSpec(dpi=args.dpi, margin_mm=args.margin_mm),
            line_spacing=args.line_spacing,
            ink=args.ink,
        )
    except (FileNotFoundError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")

    for path in save_pages(pages, args.out, args.dpi):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
