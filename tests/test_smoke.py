import ast
from pathlib import Path

from PIL import Image

import handwriting_sim

SRC = Path(handwriting_sim.__file__).parent


def test_package_has_version():
    assert handwriting_sim.__version__


def test_pillow_can_make_a_page():
    page = Image.new("RGB", (100, 100), "white")
    assert page.size == (100, 100)


def test_core_never_imports_ui():
    """core/ must stay GUI-free so it can be tested without a window."""
    for path in (SRC / "core").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for name in names:
                assert "handwriting_sim.ui" not in name, f"{path} imports {name}"
                assert not name.startswith(("PySide6", "PyQt6", "tkinter")), f"{path} imports {name}"
