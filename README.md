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

Version 0.10.0, early development. A window (Display on the left, Editor on the right) lets you open or create a form project, draw boxes (zones) on it with the mouse, type text into each, choose a font and style, and watch the handwritten page update. Command-line tools do the same without the window. You can export a PNG or a PDF (real page size, 300 DPI), print, and print a calibration page to correct a printer that prints slightly off or small. Printing has been tested up to a PDF; it has **not** yet been checked on paper.

Quick start (Windows): install Python 3.11 or newer from python.org, then double-click `start.bat` in the project folder. The first start creates a private environment (`.venv`) and downloads what the program needs (about 100 MB, a couple of minutes); after that it opens the window in a few seconds. `start.bat my-project.json` opens a project, and `start.bat --check` tests that everything works and says what is wrong if not (Python version, missing packages, Qt, fonts, drawing, PDF, printers, the data folder). `start.bat` runs `start.ps1` with PowerShell's script policy relaxed for that one run only; it changes no setting on the computer, deletes nothing and installs only into `.venv`. After `pip install -e .` there is also a `handwriting-sim` command.

Or by hand (Windows, PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python examples/make_demo.py --font C:\Windows\Fonts\Inkfree.ttf
python -m handwriting_sim output\demo\project.json
```

If PowerShell says that running scripts is disabled, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first (it lasts only for that window), or skip the activation line and start Python as `.venv\Scripts\python.exe` instead of `python`. `python -m handwriting_sim --help` shows the options and `--version` the version.

The window needs PySide6 (installed by `.[dev]`, or by `.[gui]` alone). In it: drag on the page to draw a zone, drag a zone to move it, drag its corner to resize it, Ctrl + mouse wheel to zoom, middle button to pan. A zone drawn in red means its text does not fit. Select a zone and press Delete to remove it (you are asked first if it has text). Edit → Undo (Ctrl+Z) and Redo (Ctrl+Y) take back and restore any change, up to 100 steps. If the font cannot draw a character (for example Chinese in Ink Free), the status bar names it, the zone is outlined with a red dashed line, and the command-line tools print a warning: such characters would print as empty boxes, so choose a font that has them. Saving never damages the old file (the new one is written beside it and swapped in only when complete). While you have unsaved changes the program copies them aside every 30 seconds; if it did not close normally (a crash, a power cut), it offers to restore them the next time it starts. The copy is kept in `%LOCALAPPDATA%\handwriting-sim\recovery`. In the Style tab, click the font box and type part of a font's name (for example "free") to search the fonts installed on this computer. File menu: New from template image, Open, Save, Save As, Export PNG, Export PDF, Print, Print calibration page, Print adjustment. Pages update about a second after each change.

### Limits, errors and the error log

Values are checked everywhere (in the window, in project files and on the command line) against the same limits: resolution 50 to 1200 DPI, page 20 to 2000 mm and at most 150 million pixels (A4 at 1200 DPI just fits), font 1 to 200 pt, line spacing 0.5 to 5, hand-written look (jitter) 0 to 3, seed 0 to 2147483647, zones at least 0.1 mm. A value outside them is refused with a sentence that says what to change; the window keeps the old value. Project files may be UTF-8 (with or without BOM) or UTF-16. A template photo from a phone is turned upright using its EXIF rotation; templates over 100 million pixels are refused.

If something unexpected goes wrong inside the window, you see a short message and the details are written to `%LOCALAPPDATA%\handwriting-sim\error.log` (`C:\Users\<you>\AppData\Local\handwriting-sim\error.log`). The window keeps running, so save your project and send the log if you report a bug.

### Printing so it lines up with a real form

1. File, Print calibration page. Choose your printer and print at 100% (actual size, not "fit to page").
2. Measure the 100 mm bar with a ruler, and check that the crosses are 10 mm from the paper edges.
3. File, Print adjustment: type the length you measured and press "Use this to set the scale"; set the shift if the crosses are off. These numbers are kept on this computer and apply to Print only (exported files are always exact).
4. Print the form. The first Print can take a while with some printers (the window says "Contacting the printer…").

The command-line tools:

```powershell
python -m handwriting_sim.core.render "Hello" --font C:\Windows\Fonts\segoesc.ttf --seed 7 --out output\hello.png
```

Options: `--file` (read text from a file), `--size` (points), `--line-spacing`, `--margin-mm`, `--dpi`, `--ink`. Long text goes onto extra pages (`hello_1.png`, `hello_2.png`). Run the tests with `pytest`. Export and calibration also work without the window: `python -m handwriting_sim.core.export output\demo\project.json --pdf output\demo\page.pdf --calibration output\demo\calibration.png` (needs `img2pdf` for the PDF: `pip install img2pdf`).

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
