# Dev Log (English, main log)

Chinese mirror: [dev_log_CH.md](dev_log_CH.md). Both files carry the same versions and entries.

Rules for this log: the plan is written BEFORE coding; the entry is updated AFTER testing; history is never deleted; entries are in order, oldest first.

**Current state:** 0.0.1 (project setup) is done and tested: an empty project that installs and passes 3 smoke tests. No features yet. 0.1.0 core renderer is done and tested: a command-line tool writes text onto an A4 page image in a chosen font (22 tests pass). 0.2.0 is done and tested: pages now look hand-written, adjustable (`--jitter`) and repeatable (`--seed`); 41 tests pass. Next: 0.3.0 templates and zones (not started). The overall plan is in [dev_roadmap.md](dev_roadmap.md).

Workflow for every version: Inspect, Document, Plan, Implement, Test, Update docs, Review, Commit (Conventional Commits, user's own git identity), Push.

---

## 0.0.1: Project setup (2026-12-18)

**Plan**
- Scope: an empty but working Python project that installs, runs tests, and keeps GUI code out of `core/`. No features yet.
- Files to create:
  - `pyproject.toml`: package `handwriting-sim` 0.0.1, source layout, Python 3.11 or newer, dependency Pillow, development extra pytest.
  - `src/handwriting_sim/__init__.py` (version), `src/handwriting_sim/core/__init__.py`, `src/handwriting_sim/ui/__init__.py`.
  - `assets/fonts`, `assets/templates`, `assets/presets` (each with a `.gitkeep`).
  - `tests/test_smoke.py`: the package imports and has a version; Pillow can make a page; nothing in `core/` imports the GUI.
  - `.gitignore` (already in place): keeps `docs/restriction.md`, the virtual environment, caches, output and font files out of git.
  - `LICENSE` (MIT, already the user's) is committed as is.
- Environment: reuse the existing `.venv` (Python 3.13), then `pip install -e ".[dev]"`.
- Dependencies: Pillow, pytest, setuptools. Nothing else.
- Expected outcome: `pytest` reports 3 passed, and `git status` never shows `docs/restriction.md`.
- Git: the plan is committed and pushed first, then the code in its own commit.

**Problems**
- Known before starting: an earlier draft of this project exists on disk. It has been moved to `_old_draft/` (git-ignored, not deleted) and is not used as the source of truth. Code is rebuilt version by version under the workflow above.

**Solutions** (built and tested 2026-12-18)
- Created every file listed in the plan, with no extras.
- `pip install -e ".[dev]"` works. The package imports from the new `src/` folder and reports version 0.0.1.
- 3 tests pass: version present, Pillow can make a page, and `core/` imports no GUI code.
- The new commits use the user's own git identity (author and committer). The plan was pushed in its own commit before any code.
- Limit: the guard test for `core/` only checks imports written as `import` statements. It will not catch a GUI import done dynamically. That is acceptable for now.

**Next Steps**
- 0.1.0: core renderer (font loading, word wrap, A4 pages at 300 DPI, command line). Its plan is written here before any code.

---

## 0.1.0: Core renderer (2026-12-18)

**Plan**
- Scope: turn text plus a font into page images. No handwriting look yet (0.2.0), no templates (0.3.0), no window (0.4.0). The output is a PNG per page, made by a command-line tool.
- Behaviour:
  - Page: A4 (210 x 297 mm) at 300 DPI, which is 2480 x 3508 pixels, with 20 mm margins and a white background. These live in a `PageSpec`.
  - Font size is in real points (pixels = points / 72 x DPI), so it prints at the expected size. Line spacing is a multiple of the font size (default 1.5).
  - Word wrap: a newline starts a new line; blank lines are kept; Windows line endings work; a space that does not fit is dropped at the wrap; a word wider than a whole line is cut; Chinese, Japanese and Korean text may break between any two characters.
  - Pagination: lines fill a page, then a new page starts. Empty text gives one blank page.
  - Font: the path to a `.ttf`, `.otf` or `.ttc` file, or Pillow's built-in font when none is given. A missing file gives a clear error.
  - Errors: margins too big, or a font too large for the page, give a clear message (exit code 1 on the command line).
- Files:
  - new: `src/handwriting_sim/core/fonts.py`, `layout.py`, `render.py`
  - new tests: `tests/test_layout.py`, `tests/test_render.py`
  - changed: `pyproject.toml` and `src/handwriting_sim/__init__.py` (version 0.1.0), `README.md` (how to try it), the roadmap and both logs
- Command line: `python -m handwriting_sim.core.render "text" --font FILE --size POINTS --out FILE`, plus `--file`, `--line-spacing`, `--margin-mm`, `--dpi`, `--ink`. Several pages are saved as `name_1.png`, `name_2.png` and the paths are printed.
- Design: the wrapping code only needs a function that measures text width, so it can be tested without any font. `core/` must not import GUI code (the existing test checks this).
- New dependencies: none.
- Expected outcome: the command writes an A4 PNG with the text wrapped inside the margins, and the same input always gives the same file.
- Tests to add: wrapping (short text, between words, newlines, blank lines, Windows line endings, long word, CJK, space dropped at a wrap, empty text); page size; blank page; pagination; repeatable output; margins respected; bad margins error; missing font error; file naming; command line success and error.
- Visual check: once, by eye, with a real handwriting-style font that ships with Windows. Fonts are used only locally and are never committed.

**Problems** (expected, to check)
- Tests can only check "has ink", size and margins, not how the page looks. The look gets one by-eye check, recorded here.
- Limits by design: text is plain left-aligned; no hyphenation (a very long word is cut at any character); no paragraph indent.
- The built-in Pillow font is only a fallback and does not look like handwriting.

**Solutions** (built and tested 2026-12-18)
- Built exactly the files in the plan: `core/fonts.py`, `core/layout.py`, `core/render.py`, `tests/test_layout.py`, `tests/test_render.py`. Version is now 0.1.0. No new dependencies.
- 22 tests pass (3 from 0.0.1, 19 new). They cover every case listed in the plan.
- Command line checked by running it: it wrote a 2480 x 3508 PNG at 300 DPI. A missing font and oversized margins both print a clear message and exit with code 1.
- Visual check, once, by eye with Segoe Script (a Windows font, used locally only): the font loads, lines wrap inside the margins and the text sits at the expected size. As expected, it looks even and typed, not hand-written yet.
- Identity: the plan was pushed first in its own commit; every commit is under the user's own git identity.

**Remaining limits** (by design, carried forward)
- Plain left-aligned text; no hyphenation (a very long word is cut at any character); no paragraph indent.
- Tests check ink, size and margins, not appearance.

**Next Steps**
- 0.2.0: natural handwriting look (seeded random variation per character). Plan it in this log and push the plan before coding.
- Measure render speed during 0.2.0, since live preview in 0.4.0 depends on it.

---

## 0.2.0: Natural handwriting look (2026-12-18)

**Plan**
- Scope: make the text look hand-written by adding small, seeded, random differences to each character. No templates (0.3.0), no window (0.4.0). Stroke-level distortion is a separate, optional feature (1.3.0) and is not part of this version.
- Effects (all small, all adjustable by one strength setting):
  - character size: plus or minus 4%
  - sideways move: plus or minus 3% of the font size
  - up/down move: plus or minus 1.2% of the font size
  - rotation: plus or minus 2 degrees
  - ink opacity: from 100% down to 88%
  - a slow up/down wave along each line: plus or minus 2% of the font size, about 25 font sizes long, with a random start on each line
  - Numbers are bell-shaped and cut off at these limits. These are the limits at strength 1 and grow in a straight line with the strength (0 = none, 2 = double).
- Method: each character is drawn on its own transparent layer, rotated around the start of its baseline, and pasted onto the page. A character's position comes from the width of the text before it, so kerning (spacing between letter pairs) is kept. Positions are rounded to whole pixels.
- Repeatability: `render_pages(..., jitter=1.0, seed=0)`. The same text, font, settings and seed always give identical pixels; a different seed gives a different page. Random numbers are drawn for every character, spaces included, so changing one letter does not change the look of the letters after it.
- Command line: new `--jitter` (0 = even, 1 = default, 2 = strong) and `--seed`. With no `--seed` a random one is chosen and printed, so a page you like can be reproduced. A negative jitter is an error.
- `jitter=0` takes the old whole-line drawing path, so its output is byte-identical to 0.1.0.
- Files:
  - new: `src/handwriting_sim/core/jitter.py` (random numbers only, no drawing), `tests/test_jitter.py`
  - changed: `src/handwriting_sim/core/render.py` (use the variation; new options), `tests/test_render.py`, `pyproject.toml` and `src/handwriting_sim/__init__.py` (version 0.2.0), `README.md`, the roadmap and both logs
- New dependencies: none (Pillow and the standard library only).
- Expected outcome: `python -m handwriting_sim.core.render "Hello" --font FILE --seed 7` writes a page that looks hand-written and can be reproduced.
- Tests to add: same seed gives the same values and pages; different seeds differ; every value stays inside its limit at strength 0.5, 1 and 2; strength 0 changes nothing; `jitter=0` is byte-identical to plain drawing; text stays inside the margins within a tolerance (10% of the font size plus 5 px at strength 1, 20% plus 5 px at strength 2, because characters move); the command line repeats a page with the same seed and prints the seed; negative jitter is an error.
- Checks by eye and by clock: look at jitter 0, 1 and 2 with two handwriting-style Windows fonts (used locally only), and measure the time for a short page and a full page.

**Problems** (expected, to check)
- Cursive fonts join letters. Drawing one character at a time could break the joins. If it looks bad, add a per-word mode and document it; if it looks fine, do not add it.
- Rotating a small layer can blur its edges. Plan: leave spare room around each character and rotate with smooth resampling, then check by eye.
- Speed is unknown. Per-character drawing is slower than per-line drawing. Measure it and record the numbers. If it is too slow for live preview, it must be fixed before 0.4.0.
- At strong settings neighbouring letters may touch.

**Solutions** (built and tested 2026-12-18)
- Built what the plan lists: new `core/jitter.py` and `tests/test_jitter.py`; changed `core/render.py` and `tests/test_render.py`. Version is now 0.2.0. No new dependencies.
- 41 tests pass (22 before, 19 new). They check: same seed gives the same values and pages; different seeds differ; every value stays inside its limit at strength 0.5, 1 and 2; strength 0 changes nothing; `jitter=0` is byte-identical to plain drawing; text stays inside the margin tolerance at jitter 0, 1 and 2; the command line repeats a page with the same seed and prints the seed; negative jitter is an error.
- Cursive joins: checked by eye with Segoe Script and Ink Free (Windows fonts, used locally only). The letters did not come apart, so the per-word mode was not added, as the plan decided.
- Blurry edges: each character gets spare room and is rotated with smooth (bicubic) resampling. The edges look clean at 300 DPI by eye. This was not measured with numbers.
- The look: the default (1) is a subtle wobble; 2 is clearly visible. At 2, neighbouring letters sometimes touch (seen in "and" and "a second").
- Speed (measured): a short two-line page takes about 0.04 s. A 3-page test of about 3000 characters took 0.66 s at jitter 1 (about 0.22 s per page, about 1000 characters per page), against 0.14 s at jitter 0. That should be fast enough for live preview with a background thread in 0.4.0. If the window feels slow, speed it up then.
- Not done, by design: positions are rounded to whole pixels; no stroke-level variation (1.3.0, needs numpy and scipy approval); no ink pooling or paper effects.

**Next Steps**
- 0.3.0: templates and zones (needs no new dependency). Plan it in this log and push the plan before coding.
- Before 0.4.0: ask the user to approve PySide6.
