"""Make a fake form and a project file for it, then fill the form in.

    python examples/make_demo.py
    python examples/make_demo.py --font C:\\Windows\\Fonts\\segoesc.ttf

Everything is written to output/demo/ (which git ignores).
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from handwriting_sim.core.compose import render_project
from handwriting_sim.core.project import Project, Style, Zone, save_project

DPI = 300
MM = DPI / 25.4  # pixels per millimetre

# name, x, y, width, height (millimetres), text, vertical alignment
FIELDS = [
    ("Name", 55, 60, 120, 10, "Jane Example", "middle"),
    ("Date of birth", 55, 78, 60, 10, "14 March 1990", "middle"),
    ("Address", 55, 96, 120, 28, "12 Sample Street\nExampleville\nEX1 2MP", "top"),
    (
        "Comments",
        20,
        140,
        170,
        60,
        "Thank you for processing this form. Please contact me by email if anything "
        "else is needed. I am happy to send further documents on request.",
        "top",
    ),
]


def draw_form(path: Path) -> None:
    """A fake A4 form: a title, labels and black boxes."""
    page = Image.new("RGB", (round(210 * MM), round(297 * MM)), "white")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(round(4.5 * MM))
    draw.text((20 * MM, 25 * MM), "SAMPLE APPLICATION FORM", fill="black", font=font)
    label_font = ImageFont.load_default(round(3 * MM))
    for name, x, y, w, h, _text, _align in FIELDS:
        draw.rectangle([x * MM, y * MM, (x + w) * MM, (y + h) * MM], outline="black", width=4)
        # Label to the left of a narrow box, above a box that starts near the left edge.
        label_at = (20 * MM, (y + 1) * MM) if x > 30 else (x * MM, (y - 6) * MM)
        draw.text(label_at, name, fill="black", font=label_font)
    page.save(path, dpi=(DPI, DPI))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--font", help="A handwriting-style .ttf/.otf font (default: built-in font).")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    folder = Path("output/demo")
    folder.mkdir(parents=True, exist_ok=True)
    draw_form(folder / "form.png")

    project = Project(
        template="form.png",
        seed=args.seed,
        style=Style(font_path=args.font, size_pt=16),
        # A zone is drawn just INSIDE the printed box so the letters do not touch its lines.
        zones=[
            Zone(name, x + 2, y + 1, w - 4, h - 2, text=text, valign=align)
            for name, x, y, w, h, text, align in FIELDS
        ],
    )
    save_project(project, folder / "project.json")
    result = render_project(Project.from_dict(project.to_dict(), base_dir=folder.resolve()))
    result.page.save(folder / "filled.png", dpi=(DPI, DPI))
    print(f"form:    {folder / 'form.png'}")
    print(f"project: {folder / 'project.json'}   (edit it, then run the compose command)")
    print(f"filled:  {folder / 'filled.png'}")
    if result.overflow:
        print("some text did not fit in:", ", ".join(result.overflow))


if __name__ == "__main__":
    main()
