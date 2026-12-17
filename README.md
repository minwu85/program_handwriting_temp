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

Version 0.2.0, early development. A command-line tool writes text onto an A4 page image (300 DPI) in a font you choose, with small random differences in every letter so it looks hand-written. Templates, the Display/Editor window and printing come in later versions.

Try it (Windows, PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m handwriting_sim.core.render "Hello" --font C:\Windows\Fonts\segoesc.ttf --seed 7 --out output\hello.png
```

Options: `--file` (read text from a file), `--size` (points), `--line-spacing`, `--margin-mm`, `--dpi`, `--ink`. Long text goes onto extra pages (`hello_1.png`, `hello_2.png`). Run the tests with `pytest`.

Hand-written look: `--jitter` sets how strong it is (0 = perfectly even, 1 = default, 2 = strong). `--seed` repeats a look. Without `--seed` a random one is used and printed, so you can reuse a page you like.

The plan is in [docs/dev_roadmap.md](docs/dev_roadmap.md). Progress is in [docs/dev_log.md](docs/dev_log.md) (English) and [docs/dev_log_CH.md](docs/dev_log_CH.md) (中文).

## Fonts

No fonts are included. You add your own `.ttf` or `.otf` files, and should check each font's licence first.

## Licence

See [LICENSE](LICENSE).
