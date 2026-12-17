# Dev Log (English, main log)

Chinese mirror: [dev_log_CH.md](dev_log_CH.md). Both files carry the same versions and entries.

Rules for this log: the plan is written BEFORE coding; the entry is updated AFTER testing; history is never deleted; entries are in order, oldest first.

**Current state:** 0.0.1 (project setup) is done and tested: an empty project that installs and passes 3 smoke tests. No features yet. Next: 0.1.0 core renderer (not started). The overall plan is in [dev_roadmap.md](dev_roadmap.md).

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
