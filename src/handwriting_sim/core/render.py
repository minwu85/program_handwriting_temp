"""Text + font -> page images. (No handwriting look yet: that is version 0.2.0.)

Command line:
    python -m handwriting_sim.core.render "Hello" --font path/to/font.ttf
"""

import argparse
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

from handwriting_sim.core.fonts import describe_missing, load_font, missing_characters
from handwriting_sim.core.jitter import Jitter
from handwriting_sim.core.layout import wrap_text
from handwriting_sim.core.project import (
    DPI_MAX,
    DPI_MIN,
    JITTER_MAX,
    LINE_SPACING_MAX,
    LINE_SPACING_MIN,
    PAGE_MM_MAX,
    SEED_MAX,
    SIZE_PT_MAX,
    SIZE_PT_MIN,
)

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


def _paste_char(page, ch, font, x, baseline, angle, opacity, ink_rgb):
    """Draw one character on its own layer, rotate it, and paste it on the page.

    ``x`` and ``baseline`` are where the character's baseline start goes.
    The rotation turns around that point.
    """
    left, top, right, bottom = font.getbbox(ch, anchor="ls")
    margin = math.ceil(0.2 * font.size) + 2  # room so the rotated glyph is not clipped
    width = math.ceil(right - left) + 2 * margin
    height = math.ceil(bottom - top) + 2 * margin
    origin_x, origin_y = margin - left, margin - top  # baseline start inside the layer
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).text((origin_x, origin_y), ch, font=font, fill=255, anchor="ls")
    if angle:
        mask = mask.rotate(angle, resample=Image.Resampling.BICUBIC, center=(origin_x, origin_y))
    if opacity < 1.0:
        mask = mask.point([round(i * opacity) for i in range(256)])
    page.paste(ink_rgb, (round(x - origin_x), round(baseline - origin_y)), mask)


def _draw_line_jittered(page, line, x0, y_top, size_px, font_for, jitter, ink_rgb):
    """Draw a line one character at a time with small random changes."""
    base_font = font_for(size_px)
    baseline = y_top + base_font.getmetrics()[0]
    phase = jitter.new_line_phase()
    for i, ch in enumerate(line):
        change = jitter.char()  # always drawn, even for spaces (keeps later letters stable)
        if ch.isspace():
            continue
        # Width of the text before this character, kerning with the previous letter included.
        before = base_font.getlength(line[: i + 1]) - base_font.getlength(ch)
        x = x0 + before + change.dx * size_px
        y = baseline + change.dy * size_px + jitter.wave(phase, before, size_px)
        _paste_char(
            page, ch, font_for(size_px * change.scale), x, y, change.angle, change.opacity, ink_rgb
        )


class FontCache:
    """Loads each font size once. Sizes within half a pixel share one font."""

    def __init__(self, font_path: str | Path | None):
        self.font_path = font_path
        self._fonts: dict[float, object] = {}

    def __call__(self, px: float):
        key = round(px * 2) / 2
        if key not in self._fonts:
            self._fonts[key] = load_font(self.font_path, key)
        return self._fonts[key]


def draw_lines(page, lines, x0, y0, line_height, size_px, font, font_for, variation, ink, ink_rgb):
    """Draw ``lines`` top to bottom starting at (x0, y0) on ``page``.

    With no variation (strength 0) each line is drawn in one piece, exactly as in
    0.1.0; otherwise one character at a time with small random changes.
    """
    draw = ImageDraw.Draw(page)
    for row, line in enumerate(lines):
        y = y0 + row * line_height
        if variation.strength == 0:
            draw.text((x0, y), line, font=font, fill=ink)
        else:
            _draw_line_jittered(page, line, x0, y, size_px, font_for, variation, ink_rgb)


def render_pages(
    text: str,
    font_path: str | Path | None = None,
    size_pt: float = 14.0,
    spec: PageSpec = PageSpec(),
    line_spacing: float = 1.5,
    ink: str = "#1b1b3a",
    background: str = "white",
    jitter: float = 1.0,
    seed: int = 0,
) -> list[Image.Image]:
    """Draw ``text`` onto one or more pages and return them.

    ``size_pt`` is real point size, so it prints at the size you expect.
    ``line_spacing`` is a multiple of the font size.
    ``jitter`` is how hand-written it looks: 0 = perfectly even (same as 0.1.0),
    1 = default, 2 = strong. ``seed`` makes the result repeatable.
    """
    variation = Jitter(seed, jitter)  # also rejects a negative strength
    size_px = size_pt / PT_PER_INCH * spec.dpi
    font = load_font(font_path, size_px)
    line_height = size_px * line_spacing

    font_for = FontCache(font_path)
    ink_rgb = ImageColor.getrgb(ink)

    box_width = spec.width_px - 2 * spec.margin_px
    box_height = spec.height_px - 2 * spec.margin_px
    if box_width <= 0 or box_height < line_height:
        raise ValueError("Margins are too large for the page, or the font is too big.")

    lines = wrap_text(text, box_width, font.getlength)
    lines_per_page = max(1, math.floor(box_height / line_height))

    pages: list[Image.Image] = []
    for start in range(0, max(len(lines), 1), lines_per_page):
        page = Image.new("RGB", (spec.width_px, spec.height_px), background)
        draw_lines(
            page,
            lines[start : start + lines_per_page],
            spec.margin_px,
            spec.margin_px,
            line_height,
            size_px,
            font,
            font_for,
            variation,
            ink,
            ink_rgb,
        )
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
    parser.add_argument(
        "--jitter", type=float, default=1.0, help="Hand-written look: 0 = even, 1 = default, 2 = strong."
    )
    parser.add_argument("--seed", type=int, help="Repeat a look. Default: random (it is printed).")
    args = parser.parse_args(argv)

    # The same limits as a project file, so a bad value gives a clear sentence, not a crash later.
    for flag, value, low, high in (
        ("--size", args.size, SIZE_PT_MIN, SIZE_PT_MAX),
        ("--line-spacing", args.line_spacing, LINE_SPACING_MIN, LINE_SPACING_MAX),
        ("--margin-mm", args.margin_mm, 0, PAGE_MM_MAX / 2),
        ("--dpi", args.dpi, DPI_MIN, DPI_MAX),
        ("--jitter", args.jitter, 0, JITTER_MAX),
    ):
        if not low <= value <= high:  # also false for NaN
            parser.error(f"{flag} must be a number from {low:g} to {high:g}")
    if args.seed is not None and not 0 <= args.seed <= SEED_MAX:
        parser.error(f"--seed must be a whole number from 0 to {SEED_MAX}")
    if not Path(args.out).suffix:
        parser.error(f"--out must be a file name that ends in .png, not {args.out!r}")

    try:
        if args.file:
            text = Path(args.file).read_text(encoding="utf-8")
        elif args.text is not None:
            text = args.text
        else:
            parser.error("give some text, or --file")
    except (OSError, ValueError) as error:  # a missing or unreadable file, or not UTF-8 text
        parser.exit(1, f"error: cannot read the text file: {error}\n")

    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(SEED_MAX + 1)
    if args.jitter > 0:
        print(f"seed: {seed}", file=sys.stderr)

    try:
        pages = render_pages(
            text,
            font_path=args.font,
            size_pt=args.size,
            spec=PageSpec(dpi=args.dpi, margin_mm=args.margin_mm),
            line_spacing=args.line_spacing,
            ink=args.ink,
            jitter=args.jitter,
            seed=seed,
        )
        paths = save_pages(pages, args.out, args.dpi)
    except (OSError, ValueError) as error:  # includes a missing font and an output that cannot be written
        parser.exit(1, f"error: {error}\n")

    try:
        absent = missing_characters(load_font(args.font, 24), text)
    except (OSError, ValueError):
        absent = []
    if absent:
        print(f"warning: {describe_missing(None, absent, codes=True)}", file=sys.stderr)
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
