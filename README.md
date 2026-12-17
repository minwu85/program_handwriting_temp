# Handwriting Simulator

A small Python program that turns typed text into a page that looks handwritten, so you can fill in a form or letter and print it.

## What it does

1. You type text.
2. You pick any font you have installed or added.
3. You pick a template (a paper or form image).
4. The program writes the text onto the template with small natural differences in every letter.
5. You preview the page, then export or print it.

## Two sections

- **Display**: shows the finished page, and handles export and print.
- **Editor**: where you change the text, font, style and template.

## Status

Version 0.4.0, early development. A window (Display on the left, Editor on the right) lets you open or create a form project, draw boxes (zones) on it with the mouse, type text into each, choose a font and style, and watch the handwritten page update. Command-line tools do the same without the window. Export to PDF and printing come in later versions (0.5.0); for now the window exports a PNG.

Try it (Windows, PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python examples/make_demo.py --font C:\Windows\Fonts\Inkfree.ttf
python -m handwriting_sim output\demo\project.json
```

The window needs PySide6 (installed by `.[dev]`, or by `.[gui]` alone). In it: drag on the page to draw a zone, drag a zone to move it, drag its corner to resize it, Ctrl + mouse wheel to zoom, middle button to pan. A zone drawn in red means its text does not fit. File menu: New from template image, Open, Save, Save As, Export PNG. Pages update about a second after each change.

The command-line tools:

```powershell
python -m handwriting_sim.core.render "Hello" --font C:\Windows\Fonts\segoesc.ttf --seed 7 --out output\hello.png
```

Options: `--file` (read text from a file), `--size` (points), `--line-spacing`, `--margin-mm`, `--dpi`, `--ink`. Long text goes onto extra pages (`hello_1.png`, `hello_2.png`). Run the tests with `pytest`.

Hand-written look: `--jitter` sets how strong it is (0 = perfectly even, 1 = default, 2 = strong). `--seed` repeats a look. Without `--seed` a random one is used and printed, so you can reuse a page you like.

### Fill in a form

A project file (JSON) names a template image and a list of zones: boxes on the page, measured in millimetres, each with its own text. The text is written inside its box and multiplied with the template, so the form's printed lines stay visible. Draw each zone just inside the printed box so the letters do not touch its lines.

```powershell
python examples/make_demo.py --font C:\Windows\Fonts\Inkfree.ttf
python -m handwriting_sim.core.compose output\demo\project.json --out output\demo\filled.png
```

The first command makes a fake form and `output\demo\project.json`; open that file to see the format and change the text or boxes, then run the second command again. If a text does not fit its box, the extra lines are cut and a warning names the zone. Relative paths in a project (template, font) are found next to the project file. The template image must be the same shape as the page (A4 by default).

The plan is in [docs/dev_roadmap.md](docs/dev_roadmap.md). Progress is in [docs/dev_log.md](docs/dev_log.md) (English) and [docs/dev_log_CH.md](docs/dev_log_CH.md) (中文).

## Fonts

No fonts are included. You add your own `.ttf` or `.otf` files, and should check each font's licence first.

## Licence

See [LICENSE](LICENSE).
