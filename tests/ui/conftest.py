"""Window tests run on Qt's "offscreen" platform: nothing is shown on screen.

They are skipped automatically if PySide6 is not installed.
"""

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

try:
    import PySide6  # noqa: F401
except ImportError:  # core-only install: do not even collect the window tests
    collect_ignore_glob = ["test_*.py"]


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def wait_until(qapp):
    """wait_until(condition, seconds=10): keep Qt running until the condition is true."""

    def wait(condition, seconds: float = 10.0) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            qapp.processEvents()
            if condition():
                return True
            time.sleep(0.005)
        qapp.processEvents()
        return bool(condition())

    return wait
