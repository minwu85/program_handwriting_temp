"""Start the window:  python -m handwriting_sim [project.json]"""

import argparse
import sys

import handwriting_sim


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m handwriting_sim",
        description="Handwriting Simulator: fill in forms with handwriting-style text, then print them.",
    )
    parser.add_argument("project", nargs="?", help="a project .json file to open (optional)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {handwriting_sim.__version__}")
    parser.add_argument("--check", action="store_true", help="test that everything needed works, say what is wrong, and exit")
    return parser


def run(argv: list[str] | None = None) -> int:
    # Arguments are read first, so --help and --version work even without PySide6.
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    if args.check:
        from handwriting_sim.check import main as check_main

        return check_main()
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
    return main(args.project)


if __name__ == "__main__":
    raise SystemExit(run())
