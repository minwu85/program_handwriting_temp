# Dev Roadmap: Handwriting Simulator (Python)

Workflow rules live in `docs/restriction.md` (local only, never pushed). They win over this file.
Progress is recorded per version in [dev_log.md](dev_log.md) (English) and [dev_log_CH.md](dev_log_CH.md) (Chinese).

Any change to scope, architecture or dependencies is written here first.

## 1. Goal

Type text, pick any installed or imported font, choose a template (a form or paper image), and get a page that looks handwritten. Preview it, then print it.

Practical scope: a local desktop app. No server, no accounts, no login, no GPU, no ML.

## 2. Two main sections

| Section | Job |
|---|---|
| **Display** | Shows the rendered page (zoom, page flip) and handles Export and Print. Read-only. |
| **Editor** | Where the user changes things: text, font, size, ink colour, jitter, template, text zones. |

Rule: the Editor changes a `Project` object. The Display only renders that object. They never talk to each other directly.

*Assumption: "display" means the preview and print view; "edited" means the settings and content editor.*

## 3. Reference (ideas only, no copied code)

[Handwriting-simulator](https://github.com/bamboostrip/Handwriting-simulator) (Python/PyQt6).

| Idea we take | Our way | Version |
|---|---|---|
| `core/` free of GUI code, plus a command-line mode | Same split, enforced by a test | 0.0.1 |
| Per-character random changes (size, offset, rotation) | Pillow only | 0.2.0 |
| Seed for repeatable output | `random.Random(seed)` | 0.2.0 |
| Boxes drawn on a template, each with its own text | Zones | 0.3.0 |
| Preview beside a controls panel, live re-render | Display and Editor | 0.4.0 |
| Presets saved as JSON | JSON presets | 1.1.0 |
| PDF page as background (pypdfium2) | Same library | 1.2.0 |
| Stroke-level jitter | Optional | 1.3.0 |

Skipped: handright backend, docx and Word table import, typo and strike-out simulation, auto-update, dark mode, mixed printed and handwritten text (see "Later").

## 4. Dependencies and approval

Rule: no new dependency without documenting it here and getting the user's approval.

| Package | Needed for | Version | Status |
|---|---|---|---|
| Python 3.11+ (3.13 used) | everything | 0.0.1 | in use |
| setuptools | building the package (build backend only) | 0.0.1 | approved with the plan below |
| Pillow | drawing, images | 0.0.1 | approved with the plan below |
| pytest | tests | 0.0.1 | approved with the plan below |
| PySide6 | GUI window, zoom view, print dialog | 0.4.0 | **approved by the user on 2026-12-18.** Installed as `PySide6-Essentials` (the same Qt for Python library without the optional extras, so a smaller download), as an optional `gui` extra so `core/` still works without it |
| img2pdf | PDF export | 0.5.0 | **approved by the user on 2026-12-18.** Optional `pdf` extra, imported only when a PDF is made |
| pypdfium2 | PDF page as template | 1.2.0 | **approval needed** |
| numpy, scipy | stroke-level jitter | 1.3.0 | **approval needed** (optional) |
| PyInstaller | Windows package | 2.0.0 | **approval needed** |

"Approved with the plan below" means the user said to start building from this plan. Environment: venv + pip.

## 5. Architecture

```
program_handwriting_temp/
  README.md  LICENSE  pyproject.toml
  docs/
    dev_roadmap.md  dev_log.md  dev_log_CH.md
    restriction.md      # local only, in .gitignore
  src/handwriting_sim/
    core/               # NO GUI imports in here (enforced by a test)
      fonts.py          # load fonts; list fonts on the machine (0.1.0; listing 0.4.0)
      layout.py         # wrap text into lines                (0.1.0)
      render.py         # text -> page images, CLI            (0.1.0)
      jitter.py         # seeded random variation             (0.2.0)
      project.py        # Project, Zone, Style, JSON          (0.3.0)
      compose.py        # Project -> page image, CLI          (0.3.0)
      export.py         # PNG, PDF, print                     (0.5.0)
    ui/                 # PySide6 code                         (0.4.0)
      main_window.py  display_view.py  editor_panel.py  state.py  render_manager.py   (0.4.0)
      print_support.py  # printing at real size, print adjustment dialog   (0.5.0)
      asset_manager.py                                                              (1.1.0)
  assets/fonts/  assets/templates/  assets/presets/
  examples/             # small scripts to try the program     (0.3.0)
  tests/
```

Data flow: Editor -> `Project` -> `core.render` -> page images -> Display, Export, Print.

## 6. Milestone 1.0.0: First usable program

**Objectives**
Type text, choose a font and a template, see a handwritten-looking page, and print it so it lines up with a real form.

**Architecture**
`core/` (fonts, layout, jitter, render, project, export) plus `ui/` (Display and Editor). See section 5.

**Features and versions**

| Version | Stage | Content | Progress |
|---|---|---|---|
| 0.0.1 | Setup | package layout, pyproject, venv, smoke tests | completed |
| 0.1.0 | Core renderer | font loading, word wrap (newlines, long words, CJK), A4 at 300 DPI, pagination, CLI | completed |
| 0.2.0 | Natural look | seeded per-character variation, `--jitter`, `--seed` | completed |
| 0.3.0 | Templates and zones | image template, multiply blend, zones, Project JSON, `compose.py` added to the architecture | completed |
| 0.4.0 | GUI | Display + Editor, drag-a-box zones, live re-render on a background thread; render speed fixed first | completed (a change shows after about 1.1 s on the demo page) |
| 0.5.0 | Export and print | PNG, PDF at 300 DPI, print dialog, calibration page, margin and scale offsets | built and tested; paper test pending (user) |
| 0.6.0 | Stabilisation | no new features: find what breaks (odd input, huge sizes, bad files, window abuse, clean install) and fix it; one set of limits; errors that say what is wrong; a crash log | completed (two probe runs: no crash; 475 tests) |
| 0.7.0 | Release readiness | review each 1.0.0 criterion and the whole user journey; close the gaps in basic use (command-line help, a readable and searchable font list, Delete key with a safety question, README setup note); an end-to-end journey test | completed (every 1.0.0 criterion checked; 509 tests); only the paper test is open |
| 0.8.0 | No silent wrong output, and undo | a warning when the font cannot draw a character (boxes), undo and redo of every edit | completed (574 tests) |
| 0.9.0 | Protect the user's work | a save never destroys the old file (write to a temporary file, then replace), reserved Windows names refused, a recovery copy every 30 s offered after a crash | completed (686 tests) |
| 0.10.0 | Easy to start, easy to diagnose | one-step start script (start.bat), a `handwriting-sim` command, `--check` self-check that says what is wrong | completed (734 tests; a real first start from nothing took 110 s) |

**Dependencies**
Pillow, pytest, PySide6 (approved), img2pdf (approved).

**Progress**
In progress: 10 of 11 stages completed (0.0.1, 0.1.0, 0.2.0, 0.3.0, 0.4.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0). 0.5.0 is built and tested but not complete: the paper test (print the calibration page, then a form, and check on a real printer) has not been done; the user will do it later. When it passes, 1.0.0 can be released.

User direction, 2026-12-18: 1.0.0 means the basic functions work and the program runs without many errors. 2.0.0 is to move on to the UI style, the format and layout, and more features; the contents listed for 1.1.0 to 2.0.0 in section 7 will be revisited when 1.0.0 is reached and are not changed now.

**Completion Criteria**
- A scanned form plus several zones renders with each text inside its box.
- Same seed gives the same page; different seeds look different but believable.
- A printed form's text lands inside the printed boxes, checked on paper.
- All tests pass; docs and logs are up to date; pushed.
- No crash and no uncaught exception when the program is given odd input or used in odd ways (0.6.0 probes); a clean clone installs and passes all tests.

## 7. Milestone 2.0.0: Manage and polish

**Objectives**
Let a new user add their own fonts and templates without touching files, and distribute the program.

**Architecture**
Adds `ui/asset_manager.py`, plus preset and font-fallback code in `core/`.

**Features and versions**

| Version | Content | Progress |
|---|---|---|
| 1.1.0 | Asset manager (add, rename, delete fonts, templates, presets); style presets as JSON | planned |
| 1.2.0 | Font glyph coverage warning and per-character fallback; PDF page as template; multi-page | planned, needs pypdfium2 approval |
| 1.3.0 | Optional: stroke-level jitter, paper texture, undo and redo | planned, needs numpy and scipy approval |
| 2.0.0 | Windows package and short usage guide | planned, needs PyInstaller approval |

**Dependencies**
pypdfium2, numpy, scipy, PyInstaller (all approval needed).

**Progress**
Not started.

**Completion Criteria**
- A new user adds a font and a template from the window and prints.
- The package runs on a machine with no Python installed.

## 8. Testing approach
- `core/` gets unit tests: wrapping, seeded determinism, project JSON round-trip.
- Rendering: compare seeded output with a stored reference image, small tolerance.
- GUI: manual checklist per version.
- Nothing is called "working" until it has been tested.

## 9. Risks and decisions

| Risk | Plan |
|---|---|
| Font licences (many handwriting fonts forbid redistribution) | Ship no third-party fonts. The fonts folder is git-ignored. |
| Cursive fonts join letters; per-character drawing may break the joins | Test in 0.2.0; add a per-word mode if needed. |
| Print scale and alignment | 0.5.0 calibration page and print adjustment are built; not yet checked on a real printer. Asking Windows for a printer can take about 50 s on a slow driver (measured). |
| Fonts missing glyphs (accents, CJK) | Coverage check and fallback in 1.2.0. |
| Slow re-render on big pages | Measured in 0.2.0: about 0.22 s per plain page; in 0.4.0 the demo form (template, four zones) takes about 0.8 to 0.9 s plus a 0.3 s wait. Debounce and a background thread are in place; if it feels slow, add a lower-resolution preview or a faster zone fit. |
| Misuse on legal documents or signatures | Assumed use: personal, ordinary forms. |
| Scope creep | New ideas go to "Later". |

## 10. Open questions
1. Template format priority: image first (assumed), or PDF forms first?
2. Scripts needed: English only, or also accented or CJK text?
3. Windows only (assumed), or also macOS and Linux?

## Later
- Zone padding setting and automatic shrinking of text that does not fit (found in 0.3.0).
- docx and Markdown import, formulas.
- Mixed handwritten and printed text on one page.
- Typo and strike-out simulation.
