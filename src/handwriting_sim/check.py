"""``python -m handwriting_sim --check``: say what works and what does not, in plain words.

Each check returns one line: OK, WARN (the program runs, something is missing) or FAIL (it will
not run properly). A check never raises: if it crashes itself, that becomes a FAIL line.
"""

import importlib
import os
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import handwriting_sim

MIN_PYTHON = (3, 11)
APP_NAME = "handwriting-sim"


@dataclass
class Result:
    status: str  # "OK", "WARN" or "FAIL"
    name: str
    detail: str


def ok(name: str, detail: str) -> Result:
    return Result("OK", name, detail)


def warn(name: str, detail: str) -> Result:
    return Result("WARN", name, detail)


def fail(name: str, detail: str) -> Result:
    return Result("FAIL", name, detail)


# ----- the checks -----


def check_python() -> Result:
    found = ".".join(str(part) for part in sys.version_info[:3])
    if tuple(sys.version_info[:2]) < MIN_PYTHON:
        return fail("Python", f"{found} is too old; this program needs {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer (python.org)")
    return ok("Python", found)


def _version_of(module) -> str:
    return str(getattr(module, "__version__", None) or getattr(module, "VERSION", None) or "version unknown")


def check_package(import_name: str, label: str, required: bool, hint: str) -> Result:
    try:
        module = importlib.import_module(import_name)
    except ImportError:
        make = fail if required else warn
        return make(label, f"not installed. {hint}")
    return ok(label, _version_of(module))


def check_pillow() -> Result:
    return check_package("PIL", "Pillow", True, "Install it with:  pip install Pillow")


def check_pyside() -> Result:
    return check_package("PySide6", "PySide6 (the window)", True, 'Install it with:  pip install "PySide6-Essentials"  (or run start.bat)')


def check_img2pdf() -> Result:
    return check_package("img2pdf", "img2pdf (PDF export)", False, "PDF export will not work. Install it with:  pip install img2pdf")


def check_version() -> Result:
    return ok("Handwriting Simulator", handwriting_sim.__version__)


def check_qt_starts() -> Result:
    """Start Qt without showing anything (its offscreen platform), as a headless test of the window system."""
    name = "Qt can start"
    try:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # only inside this check, never for the real window
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return fail(name, "PySide6 is not installed (see above)")
    try:
        app = QApplication.instance() or QApplication([sys.argv[0]])
        app.processEvents()
    except Exception as problem:  # noqa: BLE001 - a broken Qt can fail in many ways
        return fail(name, f"{problem}. Try:  pip install --force-reinstall PySide6-Essentials")
    return ok(name, "yes")


def check_fonts() -> Result:
    from handwriting_sim.core.fonts import find_fonts

    count = len(find_fonts())
    if count == 0:
        return warn("Fonts", "none found on this computer; only the built-in font can be used. Use Browse… in the Style tab for a font file")
    return ok("Fonts", f"{count} font files found")


def check_drawing() -> Result:
    """Render a tiny page with the program's own code, as a real test of the core."""
    from handwriting_sim.core.compose import render_project
    from handwriting_sim.core.project import Project, Zone

    project = Project(dpi=50, zones=[Zone("Test", 10, 10, 100, 15, text="Hello")])
    page = render_project(project).page
    expected = (round(project.page_width_mm / 25.4 * 50), round(project.page_height_mm / 25.4 * 50))
    if page.size != expected:
        return fail("Drawing", f"a test page came out {page.size}, expected {expected}")
    ink = sum(page.convert("L").histogram()[:128])  # dark pixels; there must be some, or the page is blank
    if ink == 0:
        return fail("Drawing", "a test page came out blank")
    return ok("Drawing", "a test page was drawn")


def check_pdf() -> Result:
    name = "PDF export"
    try:
        importlib.import_module("img2pdf")
    except ImportError:
        return warn(name, "skipped: img2pdf is not installed")
    from PIL import Image

    from handwriting_sim.core.export import save_pdf

    with tempfile.TemporaryDirectory() as folder:
        out = save_pdf([Image.new("RGB", (100, 140), "white")], Path(folder) / "test.pdf", 100)
        if not out.read_bytes().startswith(b"%PDF"):
            return fail(name, "the test file is not a PDF")
    return ok(name, "a test PDF was written")


def check_printers() -> Result:
    name = "Printers"
    try:
        from PySide6.QtPrintSupport import QPrinterInfo
    except ImportError:
        return warn(name, "skipped: PySide6 is not installed")
    names = QPrinterInfo.availablePrinterNames()
    if not names:
        return warn(name, "none found. You can still export PNG and PDF files")
    return ok(name, f"{len(names)} found (default: {QPrinterInfo.defaultPrinterName() or 'none'})")


def data_folder() -> Path | None:
    """The folder the program keeps its error log and recovery copy in (same as the window uses)."""
    try:
        from PySide6.QtCore import QCoreApplication, QStandardPaths
    except ImportError:
        base = os.environ.get("LOCALAPPDATA")
        return Path(base) / APP_NAME if base else None
    if QCoreApplication.applicationName() != APP_NAME:
        QCoreApplication.setApplicationName(APP_NAME)
    where = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return Path(where) if where else None


def check_data_folder() -> Result:
    name = "Data folder"
    folder = data_folder()
    if folder is None:
        return warn(name, "could not find where to keep the error log and recovery copies")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, prefix="check-", delete=True) as probe:
            probe.write(b"test")
    except OSError as problem:
        return fail(name, f"{folder} cannot be written ({problem}); saving the error log and recovery copies will not work")
    return ok(name, f"{folder} can be written")


def check_leftover_recovery() -> Result:
    from handwriting_sim.core.recovery import has_recovery

    folder = data_folder()
    if folder is not None and has_recovery(folder / "recovery"):
        return warn("Recovery copy", "unsaved work from an earlier session is waiting; the window will offer to restore it at the next start")
    return ok("Recovery copy", "nothing is waiting")


CHECKS: list[Callable[[], Result]] = [
    check_python,
    check_version,
    check_pillow,
    check_pyside,
    check_qt_starts,
    check_img2pdf,
    check_fonts,
    check_drawing,
    check_pdf,
    check_printers,
    check_data_folder,
    check_leftover_recovery,
]


def run_checks(checks: list[Callable[[], Result]] | None = None) -> list[Result]:
    results = []
    for check in CHECKS if checks is None else checks:
        try:
            results.append(check())
        except Exception as problem:  # noqa: BLE001 - the report must always be complete
            label = check.__name__.removeprefix("check_").replace("_", " ")
            results.append(fail(label, f"the check itself failed: {type(problem).__name__}: {problem}"))
    return results


def format_report(results: list[Result]) -> str:
    width = max((len(r.name) for r in results), default=0)
    lines = [f"{r.status:<4}  {r.name:<{width}}  {r.detail}" for r in results]
    failed = sum(r.status == "FAIL" for r in results)
    warned = sum(r.status == "WARN" for r in results)
    if failed:
        lines.append(f"\n{failed} problem(s) will stop the program from working properly. Fix the FAIL lines above.")
    elif warned:
        lines.append(f"\nThe program works. {warned} thing(s) are missing or worth knowing (WARN).")
    else:
        lines.append("\nEverything works.")
    return "\n".join(lines)


def main(checks: list[Callable[[], Result]] | None = None) -> int:
    results = run_checks(checks)
    print(format_report(results))
    return 1 if any(r.status == "FAIL" for r in results) else 0
