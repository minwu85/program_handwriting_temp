# Dev Log (English, main log)

Chinese mirror: [dev_log_CH.md](dev_log_CH.md). Both files carry the same versions and entries.

Rules for this log: the plan is written BEFORE coding; the entry is updated AFTER testing; history is never deleted; entries are in order, oldest first.

**Current state:** 0.0.1 (project setup) is done and tested: an empty project that installs and passes 3 smoke tests. No features yet. 0.1.0 core renderer is done and tested: a command-line tool writes text onto an A4 page image in a chosen font (22 tests pass). Next: 0.2.0 natural look (not started). The overall plan is in [dev_roadmap.md](dev_roadmap.md).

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
