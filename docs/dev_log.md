# Dev Log (English, main log)

Chinese mirror: [dev_log_CH.md](dev_log_CH.md). Both files carry the same versions and entries.

Rules for this log: the plan is written BEFORE coding; the entry is updated AFTER testing; history is never deleted; entries are in order, oldest first.

**Current state:** 0.0.1 (project setup) is done and tested: an empty project that installs and passes 3 smoke tests. No features yet. 0.1.0 core renderer is done and tested: a command-line tool writes text onto an A4 page image in a chosen font (22 tests pass). 0.2.0 is done and tested: pages now look hand-written, adjustable (`--jitter`) and repeatable (`--seed`); 41 tests pass. 0.3.0 is done and tested: a project file (template image plus zones) is rendered to a filled form, from the command line (101 tests pass). 0.4.0 is done and tested: the window (Display and Editor) opens with `python -m handwriting_sim`; 220 tests pass. 0.5.0 is built and tested up to a PDF: PNG and PDF export, printing at real size, a calibration page and a print adjustment. Nothing has been printed on real paper yet; that check is the user's (see 0.5.0 Solutions). 0.6.0 is done and tested: stabilisation (one set of limits, clear errors, EXIF rotation, robust files, no tracebacks, a crash log); two probe runs show no crash. 0.7.0 is done and tested: the 1.0.0 readiness review (every criterion checked; command-line help, readable searchable fonts, a safe Delete key, README setup note, a full-journey test); 509 tests pass. 0.8.0 is done and tested: a warning when a font cannot draw a character (it would print as a box) and undo and redo of every edit; 574 tests pass. 0.9.0 is done and tested: a save never destroys the old file, reserved Windows names are refused, and unsaved work is copied aside every 30 seconds and offered back after a crash; 686 tests pass. 0.10.0 is done and tested: a one-step start (`start.bat`), a `handwriting-sim` command and a `--check` self-check that says what is wrong; a real first start from nothing took 110 s; 734 tests pass. The only 1.0.0 criterion still open is the paper test. The overall plan is in [dev_roadmap.md](dev_roadmap.md).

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

---

## 0.3.0: Templates and zones (2026-12-18)

**Plan**
- Scope: put handwritten text into the boxes of a template (a form or paper image), and save and load that setup as a project file. No window yet (0.4.0): a project is a JSON file edited by hand, and a command-line tool renders it.
- Concepts:
  - **Project**: page size in millimetres (default A4, 210 x 297), DPI (default 300), an optional template image, a seed, a default style, and a list of zones.
  - **Style**: font file (empty = built-in font), size in points, line spacing, ink colour, jitter strength.
  - **Zone**: a named rectangle on the page (x, y, width, height in millimetres) with its text, an optional vertical alignment (`top` or `middle`), an optional style override (only the fields it changes) and an optional seed.
- Rendering rules:
  - The template image is scaled to the page size. If its shape differs from the page by more than 2%, that is an error that says to set the page size to match, because stretching a form would misalign the boxes.
  - Text is drawn on a white layer and then multiplied with the template, so a form's printed lines and boxes stay visible and dark under the ink. With no template the page is plain white.
  - Each zone wraps its text to the zone width. A line is drawn only if it fits inside the zone height (the last line needs only the font size, not the full line spacing). Lines that do not fit are not drawn and the zone's name is reported as overflowing.
  - Each zone has its own random seed (the project seed plus the zone's position in the list, unless the zone sets one), so changing one zone never changes how the others look.
- Project file (JSON, version 1): page, template, seed, style and zones. Relative paths (template, font) are resolved against the folder of the project file, so a project folder can be moved. Unknown keys, wrong types, unknown version, duplicate zone names, zones outside the page, and sizes of zero or less all give a clear error.
- Command line: `python -m handwriting_sim.core.compose project.json --out page.png`. Overflow warnings go to stderr; a bad project gives a message and exit code 1.
- Refactor: the drawing steps in `core/render.py` (line drawing, font cache) become reusable functions. The 0.2.0 output must stay byte-identical. Before changing anything, fingerprints of three existing outputs were saved and will be compared afterwards.
- Files:
  - new: `src/handwriting_sim/core/project.py` (Project, Zone, Style, JSON load and save, checks), `src/handwriting_sim/core/compose.py` (project to page image, command line), `examples/make_demo.py` (draws a fake form and a project file so the feature can be tried), `tests/test_project.py`, `tests/test_compose.py`
  - changed: `src/handwriting_sim/core/render.py` (refactor only), `pyproject.toml` and `src/handwriting_sim/__init__.py` (version 0.3.0), `README.md`, the roadmap and both logs
  - architecture change (documented here and in the roadmap): the plan listed only `project.py`; `compose.py` is added because turning a project into an image is a different job from describing one, and `render.py` should stay about text.
- New dependencies: none.
- Expected outcome: the demo script makes a fake form and a project file; the command line renders them; each text lands inside its box, the form's lines stay visible, and the same project always gives the same page.
- Tests to add: project round trip through JSON; relative paths; every error case above; text lands inside its zone and nowhere else; multiply never makes a pixel lighter than the template; overflow is reported and nothing is drawn below the zone; middle alignment centres a line; changing one zone leaves another zone's pixels unchanged; same project gives identical bytes; shape mismatch and missing template are errors; no template gives a white page of the right size; command line success, warning and error.
- Checks: all 41 existing tests still pass; the three saved fingerprints match; one look by eye at the demo form.

**Problems** (expected, to check)
- Zones are defined in millimetres by hand-editing JSON until the window arrives (0.4.0), which is slow and error-prone. Clear error messages are the mitigation; drawing boxes with the mouse is the real fix.
- No automatic shrinking: text that does not fit is cut, not scaled down.
- Text is left-aligned only (vertical alignment is the only new option).
- Multiplying with a coloured template tints the ink, which is how ink on coloured paper behaves.
- A scan with a different shape from the page cannot be used until the page size is set to match.

**Solutions** (built and tested 2026-12-18)
- Built what the plan lists: new `core/project.py`, `core/compose.py`, `examples/make_demo.py`, `tests/test_project.py`, `tests/test_compose.py`; `core/render.py` refactored. Version is now 0.3.0. No new dependencies.
- Refactor proved safe: the three saved output fingerprints (two jittered, one plain) are identical before and after, and the 41 existing tests still pass.
- 101 tests pass (41 before, 60 new). They cover every case in the plan: 26 kinds of bad project file each give an error, and the error for a zone names the zone; JSON round trip (including Chinese text); relative paths; text lands inside its zone and nowhere else; ink never lightens the template and printed lines stay black; overflow is cut and reported; middle and top alignment; a per-zone style change; changing one zone leaves another untouched; the same project gives identical bytes; shape mismatch, missing, unreadable and transparent templates; a missing font; the command line (success, relative template, warning, bad project).
- The tests were checked to be meaningful: with the multiply step switched off, or the overflow rule switched off, the tests fail as they should. (This was done with a throw-away script; no source file was changed for it.)
- Command line checked end to end with the demo form and Ink Free (a Windows font, used locally only): the command line and the Python call give identical pixels, text sits inside its boxes, and the form's lines stay visible. The A4 page is 2480 x 3508 px at 300 DPI.
- Detail that differs from the plan: the plan said the last line needs only the font size to fit. The code instead estimates the ink as reaching 0.8 of the font size above the baseline and 0.25 below it, and uses that both for what fits and for centring in "middle". This works across fonts better than the raw font size and is the same in spirit.

**Problems found while testing**
- The first demo had two layout flaws of its own, not library bugs: its zones were exactly on the printed box lines, so letters touched the border, and the "Comments" label overlapped its box. Fixed in the demo (zones inset by about 2 mm, label moved above the box) and checked again by eye.
- That shows a real limit: a zone is an exact rectangle with no padding, so a user has to draw it inside the printed box. Documented in the README. A padding setting can be added later if it proves annoying.
- Remaining limits, by design: zones are edited by hand as JSON until the window arrives (0.4.0); no automatic shrinking of text that does not fit; left-aligned text only; the template must match the page shape; the fit estimate is approximate, so a script font with very tall letters may need a slightly larger zone.

**Next Steps**
- 0.4.0: the window (Display and Editor). Needs the user's approval of PySide6 first; ask before starting.
- In 0.4.0, drawing boxes with the mouse replaces hand-editing zones; consider a zone padding setting then.

---

## 0.4.0: The window, Display and Editor (2026-12-18)

**Plan**
- Approval: the user approved the PySide6 dependency on 2026-12-18. It is installed as `PySide6-Essentials`, the same Qt for Python library without the optional extras (smaller download), and declared as an optional `gui` extra, so `core/` and the command-line tools still work without it.
- Scope: a desktop window with the two main sections. **Display** shows the rendered page and lets the user draw, move and resize zone boxes on it. **Editor** is where everything else is changed: page and template, style and font, and each zone's name, box, text and style changes. The window uses the existing core (`render_project`, `Project`) and adds no drawing code of its own. Export and print are 0.5.0; undo and redo are 1.3.0; the asset manager is 1.1.0.
- The rule that keeps the two sections apart: the Editor and the Display never talk to each other. Both talk to one `ProjectState` object. A change goes: widget, state, (checked, then) signal, other widgets and a new render. The state checks every change with `Project.validate()` and puts the old value back if it is invalid.
- Display (what you can do):
  - see the page; zoom with Ctrl + mouse wheel, plus Fit and 100% buttons; scroll with the wheel; pan by dragging with the middle button
  - drag with the left button on an empty place to draw a new zone (at least 2 mm), click a zone to select it, drag it to move it, drag a corner to resize it
  - zone boxes are an overlay and are not part of the page; a "Show zones" switch hides them; a zone whose text does not fit is drawn in red
  - the status bar shows the pointer position in millimetres
- Editor (right side, three tabs):
  - **Page**: template image (browse, clear), page size (A4, A5, Letter or custom width and height in mm), DPI, seed (with a "new seed" button)
  - **Style**: font (a list of fonts found on the machine plus "Browse for a font file…", and "built-in font"), size in points, line spacing, ink colour (colour picker), jitter strength
  - **Zones**: the list of zones (add, delete) and, for the selected one: name, x, y, width, height, vertical alignment, the text (a multi-line box), and an optional override for each style field
- Rendering: a short wait (300 ms) after the last change, then one background worker renders the page; the newest request wins; if the render fails, the last good page stays and the message is shown above the Display. The preview uses the project's own DPI, so it is exactly what an export would give.
- File menu: New from template image, Open, Save, Save As, Export PNG, Quit. Unsaved changes are asked about before they are lost. Template and font paths inside the project's folder are saved as relative paths, so a project folder can be moved. "New from template image" picks the page size (A4, A5 or Letter) that matches the image's shape; if none matches it uses width 210 mm and the height that fits the image, and the user can change it.
- Fonts: new function `find_fonts()` in `core/fonts.py` lists `.ttf`, `.otf` and `.ttc` files from the project's `assets/fonts` folder and the system font folders (Windows first; the common macOS and Linux folders are included but untested). The list shows file names.
- Start: `python -m handwriting_sim` (a friendly message if PySide6 is not installed).
- Files:
  - new: `src/handwriting_sim/__main__.py`; in `src/handwriting_sim/ui/`: `state.py`, `render_manager.py`, `display_view.py`, `editor_panel.py`, `main_window.py`; tests `tests/test_fonts.py` and `tests/ui/` (`conftest.py`, `test_state.py`, `test_render_manager.py`, `test_display_view.py`, `test_editor_panel.py`, `test_main_window.py`)
  - changed: `src/handwriting_sim/core/fonts.py` (add `find_fonts`), `pyproject.toml` (version 0.4.0, `gui` extra, PySide6 in the `dev` extra), `src/handwriting_sim/__init__.py` (version), `README.md`, the roadmap and both logs
- New dependencies: PySide6 only (approved). No `pytest-qt`: the window is tested with Qt's own `QTest` helpers, using Qt's "offscreen" platform so no window is shown. The window tests are skipped automatically if PySide6 is not installed, and `core/` must still not import any GUI code (the existing test checks this).
- Expected outcome: `python -m handwriting_sim` opens the window. The user can open the demo project (or start from a template image), draw zones with the mouse, type text, pick a font, change the style, watch the page update, save the project and export a PNG.
- Tests to add: font listing (extensions, sorting, missing folders, no duplicates); the state (every change is checked and an invalid one is undone and reported; add, delete, rename and move zones; unique names; select; new from template picks the right page size; save and load round trip with relative paths; unsaved-change flag); the render manager (a render finishes with the right image size, a burst of changes gives one render of the newest state, a failing render keeps the last image and reports the error); the Display (zone boxes appear in the right place for the page size; simulated mouse drag draws a zone in millimetres; moving and resizing report the new box; clicking selects; red for overflow; zooming); the Editor (it shows the selected zone's values; editing a field changes the state; a value the state rejects snaps back; the font list works); the main window (opens a project, shows the page, a typed text appears in the next render, save and export write files, closing with unsaved changes asks).
- Checks by eye and by running: save screenshots of the window (the offscreen window can be captured) with the demo project and look at them; start the real window once on this machine and confirm it opens and stays up; measure how long a change takes to appear.

**Problems** (expected, to check)
- Mouse interaction (drawing, moving, resizing) is the riskiest part. Simulated mouse events in tests will show most mistakes, but a real person's use cannot be fully tested here; anything found is recorded and fixed.
- Small zones are hard to grab; the grab area of a corner must stay the same size on screen when zoomed.
- Rendering the whole page (about 0.2 to 0.5 s) after each change is fine with a background worker, but long texts on slow machines may feel laggy. A "Rendering…" indicator shows what is happening.
- Tested on Windows only. The offscreen test platform is not a real screen, so a real window is also started once.
- Font names in the list are file names, not font family names.
- No undo and redo yet (1.3.0): a wrong move has to be fixed by hand.
- The PySide6 download is large (hundreds of MB even for the Essentials part).

**Solutions** (built and tested 2026-12-18)
- Built as planned: `ProjectState` (`ui/state.py`), `RenderManager` (`ui/render_manager.py`), the Display (`ui/display_view.py`), the Editor (`ui/editor_panel.py`), the window (`ui/main_window.py`) and `python -m handwriting_sim [project.json]`. `find_fonts()` was added to `core/fonts.py`. 220 tests pass (110 before the window: the 101 from 0.3.0 plus 9 for fonts; 110 new for the window). `core/` still imports no GUI code.
- Checked by running: an offscreen scenario opened the demo project, drew a zone with simulated mouse events, typed text into it and re-rendered. The window was also started for real once (`python -m handwriting_sim output/demo/project.json`): it stayed up for 6 seconds and was then stopped by its process id.
- Checked by eye: offscreen screenshots of the window with the demo project (Display on the left, Editor on the right, selected zone in orange, text boxes and style rows filled in correctly).
- Speed (measured, demo page: A4, 300 DPI, template, four zones, jitter 1): a style or text change is on screen after about 1.1 to 1.2 s. That is the 0.3 s wait plus about 0.8 to 0.9 s to render and convert the page. This is slower than the 0.22 s per page measured in 0.2.0 on a plain page, because the template and zone fitting add work. The window stays responsive and shows "Rendering…". If it feels slow in real use, the fix is a lower-resolution preview or a faster zone fit; neither is done.
- Decisions made while building:
  - Zone names are drawn above their box (not inside it): the first screenshot showed the names overlapping the handwritten text. Fixed and looked at again.
  - A4 and A5 have exactly the same shape, so a scanned A5 form cannot be told from A4 by its pixels. "New from template image" assumes A4 in that case; the Page tab lets the user pick A5. Recorded in a test.
  - "Show zones" is Ctrl+L, because Ctrl+Z is kept free for undo (1.3.0).
- Problems found and fixed while testing:
  - When the state refused a change (for example a page size that would push a zone off the page), the box kept the refused number while the project kept the old one. The Page tab now shows the real value again after a refusal. Found by writing the test with the correct expectation.
  - A test that pretended PySide6 was missing started the real window and hung, because already-loaded PySide6 submodules were still importable. Fixed by blocking every PySide6 module in that test. The hung process was stopped by its task id.
  - The first offscreen screenshot showed boxes instead of letters. That is the offscreen test platform having no fonts, not a program fault; a screenshot with a font set looked right.
- Not verified: use by a real person with a real mouse (only simulated events were tested); macOS and Linux; high-DPI screens; font names in the list are file names, not family names; very long texts were not timed.

**Next Steps**
- 0.5.0: export and print (PNG, PDF at 300 DPI, print dialog, calibration page, margin and scale offsets). Needs the user's approval of `img2pdf` for PDF export; ask before starting.

## 0.5.0: Export and print (2026-12-18)

**Plan**
- Approval: the user approved the `img2pdf` dependency on 2026-12-18. It is declared as an optional extra (`pdf`, also inside `gui` and `dev`) and imported only when a PDF is made, so `core/` still works without it and gives a clear message if it is missing. No other new dependency: printing uses Qt's `QtPrintSupport`, which is already part of the installed PySide6.
- Scope: get the page out of the program onto paper or into a file, and make it line up with a real printed form. Not in scope: several pages per project (a project is still one page), print preview beyond the Display itself, printer-specific colour handling.
- `core/export.py` (no GUI code; the existing test enforces this):
  - `save_png(page, path, dpi)`: PNG with the DPI stored in the file.
  - `save_pdf(pages, path, dpi)`: PDF at the real page size in millimetres (A4 stays 210 x 297 mm), pages embedded without lossy compression. Uses `img2pdf`.
  - `apply_print_adjust(page, dx_mm, dy_mm, scale_percent, dpi)`: returns a page of the same size with the content shifted and scaled about the page centre, white where the shift leaves empty space. This is how a printer that prints slightly off or slightly small is corrected.
  - `calibration_page(width_mm, height_mm, dpi)`: a test sheet with corner crosses 10 mm from each edge, a 100 mm scale bar, a 10 mm grid of tick marks along the edges and a label. The user prints it at 100% (no "fit to page"), measures it with a ruler, and enters what they measure.
  - `scale_from_measured(measured_mm, expected_mm=100)`: the scale percent that fixes a measured bar length.
  - a small command line: `python -m handwriting_sim.core.export project.json --png a.png --pdf a.pdf [--dx --dy --scale] [--calibration c.png]`.
- Print adjustments (dx, dy, scale) belong to the printer, not to the form, so they are not saved in the project file (no change to the project format). The window keeps them per machine in Qt's `QSettings`. They apply to Print only; Export PNG and Export PDF are always exact, so a file can be printed elsewhere or checked unchanged.
- Window (`ui/print_support.py`, `main_window.py`): File menu gets Export PDF, Print (Ctrl+P, the system print dialog), Print calibration page, and Print adjustment (a dialog: shift x and y in mm, scale in percent, and a "measured length of the 100 mm bar" box that fills in the scale). Printing draws the rendered page onto the printer's full page at exactly the project's size in millimetres with no margins added by Qt. The page is rendered fresh at the project DPI for printing.
- Files:
  - new: `src/handwriting_sim/core/export.py`, `src/handwriting_sim/ui/print_support.py`, `tests/test_export.py`, `tests/ui/test_print_support.py`
  - changed: `main_window.py`, `pyproject.toml` (version 0.5.0, `pdf` extra, img2pdf in `gui` and `dev`), `__init__.py`, `README.md`, roadmap, both logs
- Expected outcome: from the window the user can export PNG and PDF at 300 DPI, print the calibration page, enter the measured size, and print the form so its boxes land on the real form.
- Tests to add: PNG keeps size and DPI; PDF is valid, has the right page size in mm and the right page count, and the pixels survive (render the PDF back is not possible without a new dependency, so the embedded image is read back from the PDF bytes and compared); missing img2pdf gives a clear error; the adjustment (zero adjustment is byte-identical, a shift moves a known mark by the right number of pixels, scale about the centre keeps the centre fixed, size never changes); the calibration page (size, marks at the right pixel positions for the DPI, the 100 mm bar is 100 mm long); `scale_from_measured`; the command line; printing to Qt's PDF printer (page size in mm correct, the image fills the page, adjustment applied); the dialog values and the saved settings; the menu actions exist and cancelled dialogs change nothing.
- Checks by eye and by running: look at the calibration page and at a PDF-printed page; confirm the PDF opens (read it back, and check its page size); run the real window once. A real paper test needs a printer: I cannot do it, so the completion criterion "text lands inside the printed boxes, checked on paper" stays with the user.

**Problems** (expected, to check)
- Printers add their own unprintable margins and often scale silently ("fit to page"). Qt's full-page mode and the calibration page are the mitigation; behaviour differs per driver and cannot be tested here without a printer.
- The scale and shift are applied to the picture, so a very large shift cuts content at the edge. The dialog limits the values to a small range (plus or minus 20 mm, 90 to 110 percent).
- Resampling for a scale other than 100% slightly softens the ink. At exactly 100% the page is used unchanged.
- Adjustments do not follow a PDF printed from another program (decision above).
- One page per project, so the PDF has one page for now; `save_pdf` already accepts a list for later.

**Solutions** (built and tested 2026-12-18)
- Built as planned: `core/export.py` (`save_png`, `save_pdf`, `apply_print_adjust`, `scale_from_measured`, `calibration_page`, command line), `ui/print_support.py` (printing at real size, saved adjustment, adjustment dialog) and four new File-menu items (Export PDF, Print, Print calibration page, Print adjustment). `img2pdf` 0.6.3 is installed. 281 tests pass (220 before; 61 new: 29 for the export core, 32 for printing and the window). `core/` still imports no GUI code.
- Proven by tests: the PDF has the real page size (A4 comes out 210 x 297 mm, within 0.3 mm) and the embedded picture is read back out of the PDF and is pixel-for-pixel the page (not JPEG); the shift moves a mark by exactly the right number of pixels; scaling keeps the page centre fixed and never changes the page size; the calibration bar is 100 mm (within 0.2 mm at 300 DPI) and the crosses are 10 mm from the edges; a printer that shrinks the page by 2% is corrected back to a 100 mm bar by the computed scale; printing into Qt's PDF printer gives sheets of the right size in A4, A5, Letter, landscape and a custom size, using the whole sheet with no margins; print uses the saved adjustment, the calibration page and the exports do not.
- Checked by eye: the calibration page (crosses, 100 mm bar, ticks, text) and the adjustment dialog. The real window was started once and stayed up.
- Problems found while building:
  - Measured: Qt takes about 50 s the first time it creates a printer object on this machine. The cause is the default printer (the Canon G3090 series): creating a printer for it takes 50.5 s, for the Brother 0.8 s and for "Microsoft Print to PDF" 0.7 s, so it is that printer's driver or network, not this program. It cannot be avoided in code (even a null printer still looks up the default one). Mitigation: the window now shows "Contacting the printer…" with a wait cursor before it asks, and a test checks this. The window is still frozen while it waits; moving the lookup to a background thread was not done because Qt's print classes are not safe off the main thread. The tests use the fast PDF printer so they do not wait.
  - While printing to the PDF printer Windows reports a COM error (code 0x80040155, "interface not registered") that Qt handles by itself; pytest's fault handler prints a stack for it, but nothing fails.
  - Several of my own tests were wrong at first (a regex that did not match the PDF's nested image dictionary, a bar measurement that picked up a tick mark on the same row, ignoring that a resize blur widens a "non-white" box, a helper that divided out the very shrink being simulated, a shrink that was correctly refused because a zone stuck out). Each was fixed in the test, not by loosening the code.
- Decisions: the print adjustment is not saved in the project file (it belongs to the printer, kept per machine in `QSettings`); exports are always exact; adjustment limits are 20 mm and 90 to 110 percent; A4, A5 and Letter use the standard Qt sizes so the driver recognises them.
- Not verified: anything on real paper. No sheet was printed (it would use the user's paper and I cannot check it), so it is not known whether the crosses land 10 mm from the edges on a real printer, whether a real driver honours the exact size and full-page mode, or whether the shift and scale fix a real printer's error. The completion criterion "text lands inside the printed boxes, checked on paper" is therefore still open and needs the user: print the calibration page, measure, enter the numbers, print the demo form over a real form. Also not verified: macOS and Linux printing, and Wayland/CUPS behaviour.

**Next Steps**
- The user's real-paper test (steps above); fix what it shows as 0.5.1.
- 1.0.0 readiness review after 0.5.0: the first real-paper test by the user, then fix what it shows.

## 0.6.0: Stabilisation, make the basics reliable (2026-12-18)

**Plan**
- Why: the user decided (2026-12-18) to do the paper test later and to make sure the basic functions work and the program runs without many errors before 1.0.0. After 1.0.0 the user wants 2.0.0 to move on to the UI style, the format and layout, and more features. 0.6.0 therefore adds no features. It finds what breaks and fixes it.
- Method: Inspect first by trying to break the program. Two probe scripts (kept outside the repository, in the scratchpad) fed the core and the window hostile and odd input: about 110 core cases (strange text, fonts, templates, numbers, project files, command lines) and a window run of 600 random operations plus close, open and big-page cases; also a clean clone of the pushed repository installed into a new virtual environment, and the test suite run with warnings turned into errors. Every real problem becomes a regression test.
- Findings before any fix (the evidence for this plan):
  1. `NaN` and `Infinity` pass validation, and a project file containing them loads (`NaN` is valid for Python's JSON reader). They fail later with confusing messages ("cannot convert float NaN to integer"), and infinity raises an uncaught `OverflowError`.
  2. Nothing limits sizes. A DPI of 5000, a 2000 mm page and a 100000 pt font are accepted and fail with cryptic font messages ("invalid ppem value", "invalid pixel size"). A jitter of 100 fails with "font size must be greater than 0, not -0.5". The Editor allows a 2000 mm page at 1200 DPI, which is billions of pixels and would exhaust memory.
  3. A project seed outside 32 bits (valid in the file, for example 10**30) makes the Editor's seed box raise `OverflowError` on every refresh. The exceptions are thrown inside Qt slots and the Editor stops refreshing. A negative seed shows as 0.
  4. Project files: a UTF-8 BOM is rejected, a UTF-16 file (what PowerShell's `>` writes on Windows) fails with a raw decode error, and a deeply nested file raises an uncaught `RecursionError`.
  5. Templates: a phone photo with EXIF rotation is rejected as the wrong shape (and "New from template image" would pick the wrong page size), an image over Pillow's limit raises an uncaught `DecompressionBombError`, and a 100 megapixel template takes 7.4 s.
  6. Command lines: `--file` with a missing file, `--out` pointing at a folder, a huge `--dpi` and `compose` on a folder end in a raw traceback; `--size -5` says "font size must be greater than 0, not -20.8".
  7. Font problems are reported without naming the font ("broken file", "unknown file format").
  8. Suspected, to be confirmed by a test: the Editor boxes have narrower ranges than the validation (zone smaller than 2 mm, font above 200 pt, jitter above 3, spacing above 5, page below 20 mm, DPI below 50), so a valid project shows clamped values and editing one field may silently rewrite another (for example editing x of a 0.5 mm wide zone widening it to 2 mm).
  9. An exception inside the window is invisible: it goes to stderr only, so a user who starts the program from the Start menu sees nothing and has no log.
  10. Closing the window during a render waits for it (4.2 s measured at 600 DPI). Recorded; not changed in this version.
  11. One test leaves a file open (a ResourceWarning shows when warnings are errors).
  12. A Windows reserved name such as `CON.json` is "saved" without writing a file. Recorded; not changed (the file dialog normally prevents it).
- Fixes planned (single source of truth for limits, in `core/project.py`):
  - All numbers must be finite. Limits: DPI 50 to 1200; page 20 to 2000 mm; page pixels at most 150 million (A4 at 1200 DPI is 139 million); font 1 to 200 pt; line spacing 0.5 to 5; jitter 0 to 3; seed 0 to 2147483647 (also zone seeds); zone at least 0.1 mm each way. The Editor boxes take their ranges from these same constants, so the window and the file can never disagree. `load_font` keeps the font at least 1 pixel (a smaller one cannot be drawn) and names the font in its errors.
  - Project files: read UTF-8 with or without BOM and UTF-16; a deeply nested or undecodable file is a clear `ValueError`.
  - Templates: respect EXIF rotation when reading and when guessing the page size; refuse images over 100 megapixels with a clear message; turn `DecompressionBombError` into the same message.
  - Command lines (`render`, `compose`, `export`): no tracebacks for expected problems; one-line `error:` message and a non-zero exit code; check arguments before drawing.
  - Window: a global exception handler writes the error and its traceback to a log file and tells the user in the window (a message, not a stack), at most once every few seconds, so one bug cannot bury the screen. The log is at the application data folder; tests use a temporary file.
  - Tests: a regression test for every finding; a permanent seeded random-operation test of the window (state, Editor and Display must stay consistent and no exception may escape); command-line tests that fail on any traceback; close the leaked file.
- Files:
  - changed: `core/project.py`, `core/fonts.py`, `core/compose.py`, `core/render.py`, `core/export.py`, `ui/editor_panel.py`, `ui/state.py`, `ui/main_window.py`, `tests/test_compose.py` (close the file), `pyproject.toml` and `__init__.py` (0.6.0), README, roadmap, both logs
  - new: `ui/crash_guard.py`, `tests/test_robustness.py`, `tests/ui/test_crash_guard.py`, `tests/ui/test_fuzz_window.py`
- No new dependencies.
- Expected outcome: the two probes report no crash and no uncaught exception; every bad input gives one clear sentence; a clean clone installs and passes all tests; the real window starts and survives the random-operation run.
- Not in scope: new features; the paper test (user's, later); a cancellable render; moving the printer lookup off the main thread; reserved Windows file names.

**Problems** (expected, to check)
- Tighter limits can reject a project that worked before. Limits are chosen to match what the Editor already allowed, so a file made in the window stays valid; a hand-made file outside them now gets a clear message instead of a later crash. Checked by running every existing test and the demo project.
- Reading a template with its EXIF rotation changes what a rotated photo renders as. That is the intended fix, and it is tested.
- Several fixes touch the same files, so a change in one limit can break an existing test that used an extreme value; each such case is recorded.

**Solutions** (built and tested 2026-12-18)
- Result: both probes now report no crash and no uncaught exception. Core probe: 3 crashes before, 0 after (73 / 37 / 3 cases ended OK / clean error / crash before; 67 / 46 / 0 after; every changed result is an intended one). Window probe: every scenario passes, 0 uncaught exceptions (600 random operations, close during a render, open during a render, A4 at 600 and 1200 DPI). A clean clone of the pushed repository installs into a new virtual environment and passes all 281 tests (before this stage's changes); a core-only install (no PySide6, no img2pdf) gives the friendly message for the window and still renders and exports. The real window started, stayed up for 7 s, and wrote no error log. The suite now has 475 tests (194 new: 158 core, 36 window) and passes with warnings turned into errors.
- Fixes, by finding:
  1, 2, 3. `core/project.py` holds every limit (DPI 50 to 1200, page 20 to 2000 mm, at most 150 million pixels, font 1 to 200 pt, line spacing 0.5 to 5, jitter 0 to 3, seed 0 to 2147483647, zone at least 0.1 mm). Numbers must be finite. The check runs on every change in the window and on every file, so a bad value gets one clear sentence ("the page would be 556 million pixels at this size and dpi; the most allowed is 150 million. Lower the dpi or the page size"). `load_font` never goes below 1 pixel, so jitter on tiny text can no longer fail.
  4. Project files: UTF-8 with or without BOM and UTF-16 load; `NaN` and `Infinity` are refused with a message; a file that is not UTF-8 or is nested too deeply is a clear error.
  5. Templates: a phone photo's EXIF rotation is applied, both when rendering and when "New from template image" picks the page size; images over 100 million pixels, and Pillow's decompression-bomb error, give one clear message; "New from template image" validates the page it makes (a very long strip is refused).
  6. Command lines: every argument is checked first with the same limits; missing files, folders given as files, bad colours and fonts give one `error:` line and exit code 1 (2 for a bad argument), never a traceback. Checked with real subprocesses too.
  7. A bad font file is reported by name with a hint ("Cannot use the font file x.ttf: broken file (is it a real .ttf, .otf or .ttc font?)").
  8. Confirmed and fixed: the Editor boxes took narrower ranges than the file allowed, so editing one field of a thin zone widened it. The Editor now takes every range from the same constants; a test proves values at the limits show exactly and that editing x leaves width and height alone.
  9. `ui/crash_guard.py`: an unexpected error in the window is written with its traceback to `%LOCALAPPDATA%\handwriting-sim\error.log`, and the user sees one short message (the error's type and where the log is, no stack), at most once every 10 s. The window keeps running.
  11. The leaked file in `tests/test_compose.py` is closed.
- How the tests were checked: seven deliberate breakages of the core fixes and four of the window fixes (for example removing the EXIF rotation, the NaN check, the font clamp, the seed range, the pixel cap, the Editor limits, the validation in the state) were each caught by a test; the files were restored afterwards. The permanent random-user test (4 fixed seeds, 250 odd operations each, with consistency checks every 50) finds the original seed bug again when the fix is removed.
- Problems found while building, all in my own work: a clean-clone run seemed to fail ("Failed building wheel") because two overlapping runs of mine used the same folder; a clean rerun passed. A test for the pixel cap would have tried to allocate tens of gigabytes if the cap ever broke (found while breaking the code on purpose); it now turns any image allocation into an immediate failure. A test set a 2000 mm page before lowering the DPI and was right to be refused. My first check for "no error log" looked in the wrong folder; redone with the right one. Tests that built a spin-box value from a refused change are now covered by the window checks.
- Decisions: limits equal what the Editor already allowed (plus the pixel cap), so nothing made in the window becomes invalid; a hand-made file outside them is refused with a clear message. The 150 million pixel cap allows A4 at 1200 DPI (3.5 s to render in the window on this machine). A bad value is refused, not silently corrected.
- Known limitations, not fixed (finding 10 and others): closing the window while a page is rendering waits for the render to finish (3.9 s at 600 DPI, longer at 1200 DPI); the first Print can freeze the window for about a minute with a slow printer driver (measured: 50 s for one Wi-Fi printer); a Windows reserved file name such as `CON.json` is accepted by Save and writes nothing; a 100 million pixel template takes several seconds to load; emoji and other glyphs a font lacks are drawn as that font's empty box (the coverage warning is planned for later).
- Not verified: anything on real paper (the user's test, later); macOS and Linux; high-DPI screens; use with a real mouse by a person (simulated events only); the dialog of the crash guard on a real screen (tested with the dialog replaced, because it blocks until closed).

**Next Steps**
- The user's paper test, then 1.0.0 if it passes (fix what it shows as 0.6.1).
- After 1.0.0, 2.0.0: UI style, format and layout, and more features (the roadmap's 1.1.0 to 2.0.0 list will be revisited then).

## 0.7.0: Release readiness review for 1.0.0 (2026-12-18)

**Plan**
- Why: the user again asked to do the paper test later and start the next stage. The next stage on the way to 1.0.0 is a readiness review: check each 1.0.0 completion criterion against the real program, walk the whole user journey, and close the gaps that get in the way of the basic functions. Like 0.6.0 it adds no big feature. It is the last stage before 1.0.0; the only criterion it cannot settle is the paper test.
- Method (done before writing this plan): the complete journey was driven through the real window (offscreen, real widgets and simulated mouse): start, New from template image, draw two zones, type, rename, pick a font, change the size, Save As, close, reopen, Export PNG, Export PDF, Print to a PDF printer. Also: the same seed in three separate processes with three different hash seeds, a different seed, the README's own commands, and the preview compared with the exported file.
- Result of the review before any change:
  - Passes: every step of the journey works; the same seed gives the identical page in separate processes (same hash three times) and seed + 1 differs; the Display preview is pixel-for-pixel the exported PNG (2480 x 3508); every command in the README runs.
  - Gaps found (these are this stage's work):
    - R1. `python -m handwriting_sim --help` (and `--version`) does not print help: it opens the window and treats `--help` as a project file name. A new user's first command can start a program with a window they did not ask for.
    - R2. The font list shows file names (`AGENCYB`, `ANTQUABI`, `arialbd`) in a list of 420 entries with no way to search. Choosing "any font" is the point of the program. Reading the real family and style names of 397 fonts was measured at 0.76 s in total, so showing them is cheap.
    - R3. Pressing Delete with a zone selected in the Display does nothing, and a mistaken deletion cannot be undone (undo is planned for later). A Delete key is expected, and it must ask before throwing away a zone that holds text.
    - R4. The README's setup uses `Activate.ps1`, which Windows PowerShell refuses under its default execution policy; a new user is stuck at step 2 with no hint.
- Fixes planned:
  - R1: the entry point uses `argparse`: an optional project file, `--version`, `--help`. A missing project file is reported in the window's status bar as now, and the window still opens.
  - R2: `core/fonts.py` gets `font_label(path)` and `describe_fonts()`: "Family Style" (for example "Arial Bold") read with Pillow, a file-name fallback when a font cannot be read, duplicates told apart by adding the file name, sorted by name ignoring case. The font box becomes editable with a "contains" completer, so typing "ink" finds "Ink Free"; the tooltip shows the file path. Names are read once, the first time the list is needed, and kept for the session.
  - R3: Delete or Backspace in the Display with a zone selected asks the window to delete it. The window asks "Delete zone X and its text? This cannot be undone." when the zone has text, and deletes at once when it is empty. The question is a small overridable method so tests do not open a dialog.
  - R4: README: a short note ("If PowerShell says running scripts is disabled, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, or skip activation and use `.venv\Scripts\python.exe`").
  - Tests: a permanent end-to-end journey test (the scripted journey above, with the preview equal to the export); the same seed in separate processes with different hash seeds; tests for each fix; the criteria table in the log.
- Files:
  - changed: `src/handwriting_sim/__main__.py`, `ui/main_window.py` (`main`, delete handling), `ui/display_view.py` (Delete key signal), `ui/editor_panel.py` (font box), `core/fonts.py`, `pyproject.toml` and `__init__.py` (0.7.0), README, roadmap, both logs
  - new: `tests/test_journey.py`, `tests/ui/test_journey_window.py`
- No new dependencies.
- Expected outcome: a new user can install, run `python -m handwriting_sim --help`, open the window, find a font by typing part of its name, delete a zone with the keyboard without losing text by accident, and go through the whole journey; the criteria table shows each 1.0.0 criterion as met or as waiting for the paper test.
- Not in scope: the paper test (the user's, later); new features; moving the printer lookup off the main thread; undo.

**Problems** (expected, to check)
- Reading font names touches 400 files; on a slow disk the first opening of the list could be noticeable. Measured 0.76 s here; it is read once and the window already shows. If it is slow on another machine it can move to a background thread later.
- A font whose family name is shared by many files (for example "Arial") becomes "Arial Regular", "Arial Bold" and so on; fonts with identical names are told apart by the file name.
- A key handler in the Display must not fire while the user types in a text box (a different widget has the focus); a test covers it.

**Solutions** (built and tested 2026-12-18)
- Built as planned, 509 tests pass with warnings turned into errors (475 before, 34 new: 12 core and process level, 22 window). The real window started, stayed up, and wrote no error log; started with a project file that does not exist it still opens and says so in the status bar.
- R1: `python -m handwriting_sim` reads its arguments first (`--help`, `--version`, an optional project file), so `--help` and `--version` also work without PySide6; an unknown option is a usage error, not a file name. Tests run the real command in a separate process (before the fix this hung with a window open).
- R2: `core/fonts.py` has `font_label()` and `describe_fonts()`: names like "Ink Free Regular" and "Arial Bold", a file-name fallback for a font that cannot be read, a file name added when two fonts have the same name, sorted ignoring case; 397 fonts took 1.07 s here, read once per session. The font box is editable with a "contains" search (type "free" to find "Ink Free Regular"), shows the file path as a hover tip, reports a font once, and puts the real font's name back if what was typed is not a font.
- R3: Delete or Backspace with a zone selected in the Display asks the window to delete it. A zone with text asks "Delete zone 'X' and its text? This cannot be undone." (default No, so pressing Enter by habit keeps it); an empty or blank zone is deleted at once. Keys typed in the zone's text box never delete the zone. The Zones tab button is unchanged (an explicit click). A test fixture turns any unexpected real dialog into an immediate failure.
- R4: README now has the PowerShell note and the new commands and keys.
- How the tests were checked: seven deliberate breakages (no Delete handler, asking for blank zones, never asking, search only from the start of a name, reporting a font twice, file names instead of font names, `--help` opening the window) were each caught; the files were restored.
- The 1.0.0 criteria, checked against the real program (this is the review's answer):
  - A scanned form plus several zones renders with each text inside its box: met for forms made by the program's own demo and by the tests (printed boxes, overflow turns a zone red, cut text is reported). Not tried on a real camera or scanner image of a real form; the user's paper test will do that.
  - Same seed gives the same page, different seeds look different: met. Three separate processes with three different hash seeds gave the identical page (same hash); seed + 1 gave a different one; checked by eye in 0.2.0 and 0.3.0 that the result looks hand-written.
  - A printed form's text lands inside the printed boxes, checked on paper: waiting for the user's paper test. This is the only open criterion.
  - All tests pass, docs and logs up to date, pushed: met.
  - No crash or uncaught exception with odd input or use, a clean clone installs and passes: met in 0.6.0 and repeated for this version (see below).
  - Also found to hold: the Display preview is pixel for pixel the exported PNG; every README command runs; the whole journey (template, zones, text, font, size, save, reopen, export PNG and PDF, print to a PDF printer) runs through the real widgets as a permanent test.
- Problems found while building, all in my own work: a test that pressed Delete on a zone with text opened a real modal question and hung the test run (stopped by timeout; no stray process remained); fixed by stubbing the question in every Delete test and by a fixture that fails at once on an unexpected dialog. A test called `run()` with no arguments and read pytest's own command line; it now passes an empty list. A first version of one assertion ended with `or True` and tested nothing; removed.
- Known limitations, unchanged and listed in 0.6.0 (waiting render on close, the slow first Print on some printer drivers, reserved Windows file names, a missing-glyph box) plus: no undo (a zone deleted from the Zones tab button is gone at once), one page per project, Windows only, no multi-select.
- Not verified: the paper test; a real person using the search box and the Delete key with a real keyboard and mouse (the key and mouse events were simulated, and offscreen windows may not take real focus); macOS and Linux.

**Next Steps**
- The user's paper test, then 1.0.0 (fix what it shows as 0.7.1). After 1.0.0: 2.0.0 (UI style, format and layout, more features).

## 0.8.0: No silent wrong output, and undo (2026-12-19)

**Plan**
- Why: the user again asked to do the paper test later and start the next stage. After 0.7.0 the only open 1.0.0 criterion is the paper test, which only the user can do, so the next stage closes the two remaining gaps in basic use that earlier stages listed as known limitations. Both are about not losing or silently ruining the user's work. No new feature beyond these; the UI style, layout and extra features stay for 2.0.0 as the user decided.
- Inspect (before this plan): measured on this machine which characters the fonts can draw. Pillow draws a box (the font's "missing glyph") for a character the font lacks, with no error. Ink Free, the font used in the demo, has no Chinese characters, no emoji and no snowman; Segoe Script is the same; the built-in font lacks even "é", "ß" and "€"; Microsoft YaHei has Chinese but no emoji. A project, a README and the dev logs of this project are written partly in Chinese, so a Chinese user will meet this at once: the page comes out with rows of boxes and the program says nothing. A missing glyph is detected reliably by comparing a character's drawing with the drawing of a code point that no font has (U+10FFFF): all fonts tested draw the same "missing" shape for it, and a normal character never matches.
- Gaps (this stage's work):
  - G1. Characters the font cannot draw come out as empty boxes with no warning, in the window, the exported file and the command-line tools. The user finds out on paper.
  - G2. There is no undo. A zone deleted, a text typed over, or a box dragged by mistake cannot be taken back; 0.7.0 added a Delete key, which makes a lost zone easier to cause. Undo was planned for later; with the Delete key it is now a basic safety need.
- Fixes planned:
  - G1: `core/fonts.py` gets `missing_characters(font, text)` (the distinct characters, in order of first use, that the font draws as the missing-glyph shape; whitespace and line breaks never count). `render_project` returns them in `RenderResult.missing` (zone name to characters). The window shows them: the status bar after a render says "Zone X: the font cannot draw 中 文 (shown as boxes). Choose another font."; the zone is outlined with a dashed warning in the Display like an overflow; the render banner area stays for overflow as now. The command-line tools print a `warning:` line. Rendering is not stopped: the page is still produced, because the boxes are what would print and the user should see them. Detection draws each distinct character once per render (cheap; measured below in tests).
  - G2: `ProjectState` keeps a history of project snapshots (up to 100 steps): `undo()`, `redo()`, `can_undo`, `can_redo`, signals so the menu can enable and disable its entries. Quick successive edits of the same thing (typing in one zone's text, dragging a box, moving a spin box or a slider) are one step, not one per keystroke: edits with the same key within 1.5 seconds are merged. Opening or creating a project clears the history. Undo and redo put back the whole project (page, style, zones); the selection is kept if the zone still exists. The "unsaved changes" marker follows the saved state: undoing back to what was saved is clean again; saving marks the current state as saved. Edit menu: Undo (Ctrl+Z) and Redo (Ctrl+Y and Ctrl+Shift+Z). While the cursor is in a text box, Ctrl+Z still belongs to that box's own text undo, so the two do not fight (a test covers it).
  - Tests: core tests for `missing_characters` (ordinary, accented, Chinese, emoji, spaces, empty, with the built-in font and a real font), `RenderResult.missing`, the CLI warning; state tests for undo and redo of each kind of change, merging, the limit of 100, the clean marker, the history cleared on open and new, refused changes leaving no step; window tests for the menu, the shortcuts, the status message, the Delete key then undo bringing the zone and its text back; the journey test extended with a delete-and-undo step and a missing-character warning step; a mutation check of each new behaviour.
- Files:
  - changed: `core/fonts.py`, `core/compose.py`, `ui/state.py`, `ui/main_window.py`, `ui/display_view.py` (warning outline), `ui/render_manager.py` (carry `missing` through), `pyproject.toml` and `__init__.py` (0.8.0), README, roadmap, both logs
  - new: `tests/test_glyphs.py`, `tests/ui/test_undo.py`
- No new dependencies.
- Expected outcome: typing a Chinese name with Ink Free selected is reported at once and by name ("the font cannot draw 中 文"); every edit made in the window can be undone and redone, and a mistaken Delete costs one Ctrl+Z.
- Not in scope: the paper test (the user's, later); choosing a fallback font automatically (a feature; the warning tells the user what to do); a font that is missing only some variants; undo of file operations (opening, saving); the UI style and layout (2.0.0).

**Problems** (expected, to check)
- Some fonts may draw their own "missing" shape that differs from U+10FFFF's, or draw the same shape for a real rare character; tested on the fonts on this machine; where the check is wrong the cost is a warning that does not show or shows without need, never a broken page. Documented as a limit.
- Merging quick edits must not merge two different things or hide a step the user wants (typing in zone A then zone B must stay two steps); the merge key names what is being edited.
- The text boxes have their own undo; the window's Ctrl+Z must not take the text away from the box in the middle of typing.
- Keeping 100 full copies of a project is cheap (a project is a few kilobytes of data; the template is a path, not pixels); checked with a large project in a test.

**Solutions** (built and tested 2026-12-19)
- Built as planned. 574 tests pass with warnings turned into errors (509 before, 65 new: 20 core and command line, 45 window and state). The real window started with the demo project, stayed up, and wrote no error log.
- G1, missing characters: `core/fonts.py` has `missing_characters(font, text)` and `describe_missing()`. A character the font lacks is drawn exactly like U+10FFFF, which no font has; that is how it is recognised. White space and non-printable characters never count; a font that draws nothing for a missing character cannot be checked and reports nothing (never a wrong report). `RenderResult.missing` gives zone name to characters. In the window the status bar says, for example, "zone 'Name': the font cannot draw 中 文 (they print as boxes). Choose another font", the zone is outlined red and dashed (a solid red outline for overflow wins when both apply), the message is shown before the overflow message, and printing says "Printed, but ...". The compose and render commands print a `warning:` line with each character and its code ("中 U+4E2D"), because a console may not show the character; the page is still produced. Measured on this machine: Ink Free and Segoe Script lack Chinese, emoji and symbols; the built-in font lacks even é, ß and €; Microsoft YaHei has Chinese but no emoji; all were detected correctly.
- G2, undo: `ProjectState` keeps up to 100 snapshots (`undo()`, `redo()`, `can_undo`, `can_redo`, `history_changed`). Quick repeated edits of the same thing within 1.5 s are one step (typing in one zone, dragging a box, turning one spin box); a different zone, field or kind of edit is never merged, and a pause or a save starts a new step. A refused change leaves no step. Opening or starting a project clears the history; a failed open keeps it. The title's `*` follows the saved state: undoing back to what is on disk is clean again. Edit menu: Undo (Ctrl+Z), Redo (Ctrl+Y or Ctrl+Shift+Z), enabled only when there is something to do. In a text box Ctrl+Z still undoes that box's own typing (a test checks the zone is not undone from under the cursor). A mistaken Delete costs one Ctrl+Z and brings the zone back with its text and style; the Style tab, the Display and the zone list all show the restored values.
- Checked how the tests can fail: eleven deliberate breakages (undo does nothing, a step per letter, everything merging, redo list kept after a new edit, no history limit, undo never clean, history kept on open, missing characters not reported, every character reported, white space reported, window ignoring the warning) were each caught; the files were restored. Two were first reported as not caught: one was my own mistake (the change hit an identical line in another method, not the one I meant), the other was a real gap (nothing proved that white space is skipped), for which a test was added; both were then caught.
- Problems found while building: the first test run showed the command-line warning printing `\u4e2d` instead of 中 on a console that is not UTF-8, so the warning now also gives the code ("中 U+4E2D"), and the test child process uses UTF-8 explicitly. The shortcut test failed until it waited for the window to become the active window (an offscreen window is not active at once; a real shortcut needs that). A test that prints through the default Windows printer took 49 s, so it uses the fast PDF printer. A hedged assertion in my first glyph test (`... or ...`) was tightened.
- Known limits: undo does not cover opening, saving or the window layout; renaming a zone is one step; the history is lost when a project is opened; the detection depends on the font drawing the same shape for every character it lacks (true for every font tried here; where it is not, the cost is a missing or an extra warning, not a broken page); a character a font draws for some code points through fallback is not detected; no automatic fallback font (a feature for 2.0.0); only simulated key and mouse events were tested; Windows only.
- Not verified: the paper test; a real person pressing Ctrl+Z on a real keyboard.

**Next Steps**
- The user's paper test, then 1.0.0 (fix what it shows as 0.8.1). After 1.0.0: 2.0.0 (UI style, format and layout, more features).

## 0.9.0: Protect the user's work (2026-12-19)

**Plan**
- Why: the user again asked to do the paper test later and start the next stage. With 0.8.0 the program no longer hides wrong output and can undo edits. What is still unprotected is the work itself: the file on disk and the unsaved work in memory. 1.0.0 means the basic functions work reliably, and losing a form that took an hour to set up is the worst failure a basic function can have. This stage is about that and nothing else. No new feature beyond it; UI style, layout and extra features stay for 2.0.0.
- Inspect (before this plan): read `save_project`, the close handling and the start-up code.
  - H1. `save_project` writes with `Path.write_text`, which first truncates the existing file and then writes. If the disk is full, the drive is unplugged, or the program or computer stops in the middle, the old project is already gone and the new one is half written. Saving is the one moment the user trusts the program with the only copy. This is a real data-loss bug that has existed since 0.3.0.
  - H2. A name Windows reserves (`CON.json`, `NUL.json`, `COM1.json`, `LPT1.json`, `PRN`, `AUX`) is accepted: the program says it saved, and nothing is on disk (known since 0.6.0). The same for names that end in a dot or a space, which Windows silently changes.
  - H3. Unsaved work lives only in memory. A power cut, a crash that the crash guard logs but cannot undo, or Windows closing the window at a restart loses everything since the last save. The crash guard of 0.6.0 writes a log, but not the work.
- Fixes planned:
  - H1: `save_project` writes the text to a temporary file in the same folder (name plus `.tmp`), flushes it to disk (`fsync`), then replaces the real file in one step (`os.replace`). The old file stays whole until the new one is complete; if anything fails, the temporary file is removed and the old file is untouched. The saved text is read back and checked to be a valid project before the replace, so a bad write is found before it can replace a good file.
  - H2: `save_project` refuses a reserved or unusable Windows name with a clear message ("'CON.json' is a name Windows reserves; choose another file name"). Checked on Windows only, by a small function that tests can call for both systems.
  - H3: recovery copy. While there are unsaved changes, the window writes a recovery copy every 30 seconds, but only if something changed since the last copy. It goes to the program's own data folder (`%LOCALAPPDATA%\handwriting-sim\recovery`), never next to the user's files, and it uses the same atomic write. The copy is removed when the project is saved, when the user chooses Discard, when a new project is opened or started, and at a normal close. If it is still there at the next start (the program did not close normally), the window asks: "The program did not close normally. Restore the unsaved work from 14:32?" Restore puts the work back as unsaved changes (the name of the file it came from is kept, so Save writes to the right place; if that file is gone, it is untitled); No deletes the copy. An unreadable recovery copy is deleted with a status message, never an error. A new core module `core/recovery.py` holds the file work (no window code); the window only decides when. Opening a project given on the command line is skipped if the user restores.
  - Tests: core tests for atomic saving (an interrupted write leaves the old file whole; a failed replace; a disk-full style error; the temporary file is always cleaned up; read-back check), reserved names (every name, any case, with and without folders, a dot or a space at the end, ordinary names that merely look similar such as `console.json`), recovery write/read/clear (valid, missing, corrupt, wrong type, truncated, empty file, a path that no longer exists); window tests for the timer (only when dirty, only when changed, none after save, none for a clean project), clearing at save/discard/open/close, the start-up question (restore, decline, nothing to restore, corrupt copy, arguments), and the journey test extended with a simulated crash (a recovery copy is left, a new window offers it, restore brings back the zones and the text); a mutation check of each behaviour.
- Files:
  - changed: `core/project.py`, `ui/state.py` (revision number, `restore`), `ui/main_window.py` (timer, question, clearing, `main`), `pyproject.toml` and `__init__.py` (0.9.0), README, roadmap, both logs
  - new: `core/recovery.py`, `tests/test_recovery.py`, `tests/ui/test_recovery_window.py`
- No new dependencies.
- Expected outcome: pulling the power in the middle of a save, or stopping the program with unsaved work, never costs more than 30 seconds of work, and a save never destroys the previous file.
- Not in scope: the paper test (the user's, later); keeping several old versions of a file (backups); recovery for two program windows open at the same time (they would share one recovery copy; the newer wins; documented); saving to a cloud folder; the UI style and layout (2.0.0).

**Problems** (expected, to check)
- `os.replace` can fail on Windows if another program (an antivirus or a sync tool) holds the target open for a moment; the save then reports a clear error and the old file stays whole. A short retry is a possible improvement, not planned now.
- `fsync` on a slow disk or a network drive adds a short pause; project files are a few kilobytes, so it is far below what the user can notice.
- The timer must never write while a modal question is open or a render is running in a way that slows typing: a copy takes about a millisecond (a few kilobytes of JSON); measured in the tests.
- A recovery copy of a project whose template was on a drive that is no longer there: the project is restored as it is and the template error is shown in the usual way.
- Two windows at once share one recovery copy (limit above).

**Solutions** (built and tested 2026-12-19)
- Built as planned. 686 tests pass with warnings turned into errors (574 before, 112 new: 79 core, 33 window). The real window started with the demo project, stayed up, wrote no error log, and left no recovery copy behind for a clean project.
- H1, atomic save: `save_project` writes to `<name>.tmp` next to the file, flushes it to disk (`fsync`), reads it back and checks that it is a valid project, and only then replaces the real file with `os.replace`. Tests: a full disk, a write cut short (reported as success with half the data), a replace that fails because another program has the file open, a keyboard interrupt in the middle, an invalid project, a first save that fails, a stale `.tmp` from an earlier crash: in every case the old file is byte for byte unchanged and no temporary file is left. One side effect: the file now has Unix line endings (`\n`); it loads the same, and a project file written by an older version still opens.
- H2, names: `unusable_file_name()` refuses `CON`, `PRN`, `AUX`, `NUL`, `COM1`-`COM9`, `LPT1`-`LPT9` in any case, with or without an ending (`con.json`, `COM3.project.json`) and names ending in a dot or space, on Windows only, before anything is created (a folder is not created either). Names that only look similar (`console.json`, `COM10.json`, `COM0.json`, `nul2.json`, `icon.json`, `AUXILIARY.json`) are accepted. The message is shown in the status bar like any save problem.
- H3, recovery: `core/recovery.py` (file work only, no window code; a test checks it imports nothing from the window) writes `recovery.json` and a small note (`recovery-note.json`: the file the work came from, and the time) into `%LOCALAPPDATA%\handwriting-sim\recovery`, using the same atomic write. The window copies unsaved work every 30 seconds, only when something changed since the last copy (the state has a revision number that changes with every edit, undo, redo and load); an undo counts as a change. The copy is removed when the project is saved (including by undoing back to the saved state), when another project is opened or started, when the user discards, and at a normal close; cancelling a close keeps it. At the next start `start_up()` finds a leftover copy and asks "The program did not close normally. Restore the unsaved work on mine.json from 14:32 (19 Dec)?" (default Yes). Restore puts the work back as unsaved changes of the same file (untitled if that file is gone), copies it aside again at once so a second crash still loses nothing, and skips opening the project given on the command line; No removes the copy; an unreadable copy is removed with a message and never offered again; a damaged note never loses the work. A copy that cannot be written (read-only or blocked folder) is a status-bar message, never an error. A window made without a recovery folder (the default; only the real program passes one) never writes or deletes anything, so the tests cannot touch the user's real copy; a test checks the real data folder was not created. A copy of a heavy project (30 zones, 2 KB of text each) took well under a quarter of a second including the disk flush, checked in a test.
- How the tests were checked: nineteen deliberate breakages were each caught (save in place again, no read-back check, temporary file left behind, reserved names accepted, trailing dot accepted, a too-wide name rule, a damaged copy raising, a damaged note losing the work, a locked file making clear raise, writing when nothing changed, writing for a clean project, save not clearing, a close leaving the copy, declining keeping the copy, a damaged copy offered forever, restored work not copied again, the command-line project burying lost work, write errors crashing, and a default folder in tests); the files were restored.
- Problems found while building: my first mutation-check script crashed decoding pytest's output on this machine's code page (the script, not the code; the file it had changed was restored and the check rerun with UTF-8, all caught). One window test first asserted something vague about a third window (`in (["Given"], ["Name"])`); removed, because the question it asked is not defined behaviour (see limits). An early version of the recovery design would have cleared the copy at once when restoring, leaving the restored work unprotected for 30 seconds; the restore now writes a new copy immediately and a test covers it.
- Known limits: two windows open at once share one recovery copy and the newer one wins; the interval is 30 seconds, so up to 30 seconds of work can be lost; `os.replace` can still fail if an antivirus or a sync tool holds the file at that moment (the save then says so and the old file stays whole; no retry); no backup of older versions of a file; no recovery of work that was open in an unsaved project when Windows itself loses the data folder; a project on a network drive is only as safe as the drive; only simulated crashes were tested (the copy was left on disk and a second window started), not a real power cut.
- Not verified: the paper test; the real start-up question dialog on screen (its wording and default are tested with a replaced dialog call); a real crash of the real program.

**Next Steps**
- The user's paper test, then 1.0.0 (fix what it shows as 0.9.1). After 1.0.0: 2.0.0 (UI style, format and layout, more features).

## 0.10.0: Easy to start, easy to diagnose (2026-12-19)

**Plan**
- Why: the user again asked to do the paper test later and start the next stage. 1.0.0 means "the program can be run successfully". Every stage so far was tested from a clean clone by me, with commands a developer knows. A person who just downloaded the project faces five commands (create a virtual environment, activate it, which may be blocked by PowerShell, install with the right extra, make a demo, start), and if something is wrong (old Python, a missing package, a window that will not open) there is no way to tell what. This stage makes starting a one-step action and gives a command that says what is wrong. No new feature in the program itself; UI style, layout and extra features stay for 2.0.0.
- Inspect (before this plan): `pyproject.toml` has no command to start the program; the README start-up is five lines and one of them is often blocked (execution policy, 0.7.0 note); the printer list is quick (0.01 s on this machine, so a check can include it); nothing reports which part is missing when the window does not start except a one-line message about PySide6.
- Gaps (this stage's work):
  - E1. No one-step start. A new user must know about virtual environments and pip.
  - E2. No command named after the program (`handwriting-sim`).
  - E3. No self-check: when "it does not run", nobody can tell whether the cause is the Python version, a missing package, Qt unable to start, no fonts, a data folder that cannot be written, or the core drawing code.
- Fixes planned (no new dependency; everything uses what is already approved):
  - E1: `start.ps1` and a double-clickable `start.bat`. The script: finds Python 3.11 or newer (`py -3`, then `python`; it says so if none), creates `.venv` if missing, installs the program with its window parts (`pip install -e ".[gui]"`) if anything is missing, then starts the window, passing the arguments on (`start.bat my.json`). On later starts it only checks that the packages import, which takes well under a second. If installing fails (no internet) it says what failed and waits for a key so the window does not vanish. The `.bat` runs the script with `-ExecutionPolicy Bypass` for that one process only (it changes no setting on the computer and runs only this project's script); the README says this in one sentence.
  - E2: a `handwriting-sim` command (console script entry point), so after `pip install -e .` the program starts with `handwriting-sim project.json`.
  - E3: `python -m handwriting_sim --check` (also `start.bat --check`). It prints one line per item, `OK`, `WARN` or `FAIL`, each with the reason and, for a problem, what to do: Python version (3.11 or newer), Pillow, the program's version, PySide6, Qt starting (headless, no window shown), img2pdf (WARN: PDF export would be missing), fonts found (WARN if none: only the built-in font), the built-in font drawing (a small test page is rendered with the program's own code and its size checked), PDF export (a test PDF is written and checked), printers found (WARN if none), the data folder writable (a test file is written and removed), and a leftover recovery copy (WARN: tells the user it will be offered at the next start). Exit code 0 if nothing FAILed, 1 otherwise; WARN does not fail. Each check never raises: a check that itself crashes becomes a FAIL line with the error.
  - Tests: unit tests for each check (healthy, missing package simulated by blocking the import, a failing font, an unwritable folder, no printers, a crashing check), the report format, the exit code and `--check` through the real command in a separate process; a test that runs `start.ps1 --version` in the project folder (fast path with the existing environment; skipped if there is no PowerShell or no `.venv`), a test that the PowerShell script has no syntax errors (the PowerShell parser), and one that the `.bat` calls the script with the arguments passed on; a check that the `handwriting-sim` entry point is declared and points to a function that exists; then a real first-run trial of `start.ps1` in a fresh copy of the project (new virtual environment, installing from the internet), the real thing a new user does, timed and recorded in the log.
- Files:
  - changed: `pyproject.toml` (entry point, version 0.10.0), `src/handwriting_sim/__main__.py` (`--check`), `__init__.py`, README, roadmap, both logs
  - new: `start.ps1`, `start.bat`, `src/handwriting_sim/check.py`, `tests/test_check.py`, `tests/test_start.py`
- No new dependencies.
- Expected outcome: on a machine with only Python installed, double-clicking `start.bat` ends with the window open; `python -m handwriting_sim --check` answers "what is wrong" in a few seconds.
- Not in scope: the paper test (the user's, later); a packaged .exe or installer (PyInstaller is not approved; asked again when 2.0.0 is planned); macOS and Linux start scripts; automatic updates; the UI style and layout (2.0.0).

**Problems** (expected, to check)
- The first start installs PySide6 (about 70 MB for the Essentials package) from the internet; on a slow line it takes minutes, so the script says what it is doing. Offline first starts cannot work and the script says so.
- If the project folder is on a path with spaces or non-ASCII characters, or on a network drive, the script must still work; tested with a path that has a space.
- `start.bat` must not close the window before the user can read a failure; it pauses only on failure.
- The self-check must not open a window or print anything on a headless machine; Qt is started with its offscreen platform inside the check only.
- The check creates the program's data folder if it does not exist (to test writing); harmless, and it is the same folder the program uses.

**Solutions** (built and tested 2026-12-19)
- Built as planned. 734 tests pass with warnings turned into errors (686 before, 48 new). The real window started through the new `handwriting-sim` command, stayed up, wrote no error log and left no recovery copy.
- The real first start, as a new user would do it: a fresh copy of the project (no `.venv`) in a folder with a space in its name (`hw first run`), then `start.bat --check`. It created the environment, installed Pillow, PySide6-Essentials and img2pdf from the internet, and printed all twelve check lines as OK, in 110 seconds in total (about 100 MB downloaded on this connection). A second start (`start.bat --version`) took 3.8 seconds: most of that is two Python starts and the import of the window library, so the plan's "well under a second" was too optimistic. This is the measured figure.
- E1, one-step start: `start.ps1` finds Python 3.11 or newer (`py -3`, then `python`), creates `.venv`, installs `".[gui]"` only when something cannot be imported, and starts the window with the arguments passed on; its exit code is the program's. `start.bat` runs it with `-NoProfile -ExecutionPolicy Bypass` for that one process and pauses only when the program failed to start. The script never changes a setting, never deletes anything (a broken `.venv`, for example one copied from another place, is reported with the instruction to delete it, and left alone) and installs only into its own `.venv`. No Python: a clear message with the download address and no `.venv` created (tested by starting PowerShell with a PATH that has no Python).
- E2: a `handwriting-sim` command (`[project.scripts]`); after `pip install -e .` it starts the program like `python -m handwriting_sim` (checked with the real executable). The `--version` text still says `python -m handwriting_sim`, a small untidiness left as it is.
- E3: `python -m handwriting_sim --check` (or `start.bat --check`): Python version, program version, Pillow, PySide6, Qt starting headlessly, img2pdf, fonts found, a test page drawn with the program's own code (its size and that it is not blank are checked), a test PDF written, printers found, the data folder written to, and a leftover recovery copy. FAIL (exit code 1) only when the program cannot work properly; WARN (exit code 0) for what is missing but not essential (img2pdf, fonts, printers, a waiting recovery copy). A check that itself crashes becomes a FAIL line and the report stays complete. With the window library blocked the real command printed a full report with `FAIL  PySide6` and exit code 1, still testing Pillow, drawing and the rest.
- How the tests were checked: seventeen deliberate breakages were each caught (old Python accepted, a missing required package only warning, a missing optional one failing, a crashing check killing the report, a blank page accepted, a wrong size accepted, a non-PDF accepted, no fonts reported as fine, an unwritable folder accepted, WARN counting as failure, `--check` ignored, the script not passing arguments, losing the exit code, installing without the window extra, deleting a broken `.venv`, the batch file dropping the arguments, and always pausing); the files were restored.
- Problems found while building (the tests found three real faults in my own work): (1) the check counted dark pixels with `Image.getdata()`, which Pillow 13 already marks deprecated and Pillow 14 removes; replaced by `histogram()`. (2) In `start.ps1` a broken `.venv` made PowerShell print its own red error ("not a valid application") instead of the sentence for the user, because PowerShell turns a program that cannot even start into a terminating error; the Python calls now go through a small `Test-Python` function that catches it. (3) The first tests that needed Qt used a fixture that exists only for window tests, so they moved to `tests/ui/test_check_qt.py`. Also: one of my first batch-file assertions ended with `or ...` and could not fail; rewritten. The first mutation list found no misses this time.
- Known limits: Windows only (no macOS or Linux start script); the first start needs the internet and about two minutes; if a corporate computer blocks PowerShell scripts completely, `start.bat` cannot help and the README's manual steps remain; the `.bat` pauses only on failure, so a window that opens and then crashes is reported by the crash guard, not by the script; no packaged .exe or installer (PyInstaller is not approved); the check creates the data folder if it does not exist; the printer list is only counted, not tried (the slow first Print on some drivers is unchanged).
- Not verified: the paper test; a double-click on `start.bat` from Explorer (it was run from a console with `cmd /c`); a computer without the `py` launcher and with Python only from the Microsoft Store.

**Next Steps**
- The user's paper test, then 1.0.0 (fix what it shows as 0.10.1). After 1.0.0: 2.0.0 (UI style, format and layout, more features).
