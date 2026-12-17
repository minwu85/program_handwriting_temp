"""Project -> page image: template + handwritten text in zones.

Command line:
    python -m handwriting_sim.core.compose project.json --out page.png
"""

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, UnidentifiedImageError

from handwriting_sim.core.fonts import load_font
from handwriting_sim.core.jitter import Jitter
from handwriting_sim.core.layout import wrap_text
from handwriting_sim.core.project import Project, Zone, Style, load_project
from handwriting_sim.core.render import MM_PER_INCH, PT_PER_INCH, FontCache, draw_lines

# How far ink reaches above and below the baseline, as a fraction of the font size.
# An estimate that works for most fonts; it decides what fits in a zone and where
# "middle" puts the text.
ASCENT_EM = 0.8
DESCENT_EM = 0.25
SHAPE_TOLERANCE = 0.02  # template and page may differ in shape by 2 percent


@dataclass
class RenderResult:
    page: Image.Image
    overflow: list[str]  # names of zones whose text did not all fit


def _px(mm: float, dpi: int) -> int:
    return round(mm / MM_PER_INCH * dpi)


def render_project(project: Project) -> RenderResult:
    """Draw every zone's text on a white layer, then multiply it with the template."""
    project.validate()
    size = (_px(project.page_width_mm, project.dpi), _px(project.page_height_mm, project.dpi))
    template = _load_template(project, size) if project.template else None

    layer = Image.new("RGB", size, "white")
    overflow: list[str] = []
    for index, zone in enumerate(project.zones):
        if not zone.text.strip():
            continue
        style = project.style_for(zone)
        variation = Jitter(project.seed_for(index), style.jitter)
        if _draw_zone(project, layer, zone, style, variation):
            overflow.append(zone.name)

    # Multiply keeps the template's printed lines visible and never lightens anything.
    page = ImageChops.multiply(template, layer) if template is not None else layer
    return RenderResult(page, overflow)


def _draw_zone(project: Project, layer, zone: Zone, style: Style, variation: Jitter) -> bool:
    """Draw one zone. Returns True if some of its text did not fit."""
    dpi = project.dpi
    x, y = _px(zone.x_mm, dpi), _px(zone.y_mm, dpi)
    width, height = _px(zone.width_mm, dpi), _px(zone.height_mm, dpi)
    size_px = style.size_pt / PT_PER_INCH * dpi
    line_height = size_px * style.line_spacing
    font_path = project.resolve(style.font_path) if style.font_path else None
    font = load_font(font_path, size_px)

    lines = wrap_text(zone.text, width, font.getlength)
    while lines and not lines[-1].strip():
        lines.pop()  # trailing blank lines do not count

    def block_height(count: int) -> float:
        return (count - 1) * line_height + (ASCENT_EM + DESCENT_EM) * size_px

    fit = 0 if height < block_height(1) else math.floor((height - block_height(1)) / line_height) + 1
    shown = lines[:fit]
    if shown:
        top = y + ((height - block_height(len(shown))) / 2 if zone.valign == "middle" else 0)
        first_baseline = top + ASCENT_EM * size_px
        draw_lines(
            layer,
            shown,
            x,
            first_baseline - font.getmetrics()[0],  # draw_lines wants the top of the text
            line_height,
            size_px,
            font,
            FontCache(font_path),
            variation,
            style.ink,
            ImageColor.getrgb(style.ink),
        )
    return len(lines) > fit


def _load_template(project: Project, size: tuple[int, int]) -> Image.Image:
    path = project.resolve(project.template)
    if not path.is_file():
        raise FileNotFoundError(f"Template image not found: {path}")
    try:
        with Image.open(path) as opened:
            image = opened.convert("RGBA")
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError(f"Cannot read template image {path.name}: {error}") from error

    image_shape = image.width / image.height
    page_shape = size[0] / size[1]
    if abs(image_shape / page_shape - 1) > SHAPE_TOLERANCE:
        raise ValueError(
            f"Template image {path.name} is {image.width} x {image.height} px, which is not the "
            f"same shape as the page ({project.page_width_mm:g} x {project.page_height_mm:g} mm). "
            "Set the page size in the project to match the template."
        )
    white = Image.new("RGBA", image.size, "white")
    image = Image.alpha_composite(white, image).convert("RGB")  # transparent areas become white
    if image.size != size:
        image = image.resize(size, Image.Resampling.LANCZOS)
    return image


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a project file to a page image.")
    parser.add_argument("project", help="Path to a project .json file.")
    parser.add_argument("--out", default="output/page.png", help="Where to write the PNG.")
    args = parser.parse_args(argv)

    try:
        project = load_project(args.project)
        result = render_project(project)
    except (FileNotFoundError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    result.page.save(out, dpi=(project.dpi, project.dpi))
    for name in result.overflow:
        print(f"warning: the text for zone {name!r} does not all fit and was cut", file=sys.stderr)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
