"""Start the window:  python -m handwriting_sim  [project.json]"""

import sys


def run() -> int:
    try:
        from handwriting_sim.ui.main_window import main
    except ImportError as problem:
        if (problem.name or "").startswith(("PySide6", "shiboken6")):
            print(
                "The window needs PySide6. Install it with:  pip install \"PySide6-Essentials\"\n"
                "(or, from the project folder:  pip install -e \".[gui]\")",
                file=sys.stderr,
            )
            return 1
        raise
    return main()


if __name__ == "__main__":
    raise SystemExit(run())
