"""Make an unexpected error visible instead of silent.

Inside a window, an exception in a button or signal handler normally goes to the console only, and
a program started from the Start menu has no console. Here every unexpected error is written,
with its traceback, to a log file, and the user is told in the window with one short message.
The window keeps running: one bug in one handler must not end the session or lose the project.
"""

import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QMessageBox, QWidget

MIN_SECONDS_BETWEEN_DIALOGS = 10.0  # one bug in a repeating handler must not bury the screen


def default_log_path() -> Path:
    """``error.log`` in the application's data folder."""
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return Path(folder or Path.home() / ".handwriting-sim") / "error.log"


class CrashGuard:
    """Install with ``install()``; remove with ``uninstall()`` (tests do)."""

    def __init__(self, parent: QWidget | None, log_path: Path | None = None, show_dialog: bool = True):
        self.parent = parent
        self.log_path = log_path or default_log_path()
        self.show_dialog = show_dialog
        self.count = 0
        self.last_dialog = float("-inf")
        self._previous = None

    def install(self) -> None:
        self._previous = sys.excepthook
        sys.excepthook = self.handle

    def uninstall(self) -> None:
        if sys.excepthook == self.handle and self._previous is not None:
            sys.excepthook = self._previous

    def handle(self, kind, error, trace) -> None:
        """The exception hook. Never raises: a failure here would hide the original error."""
        self.count += 1
        text = "".join(traceback.format_exception(kind, error, trace))
        try:
            print(text, file=sys.stderr)
        except Exception:  # no console (started without one)
            pass
        logged = self._write_log(text)
        if self.show_dialog and time.monotonic() - self.last_dialog >= MIN_SECONDS_BETWEEN_DIALOGS:
            self.last_dialog = time.monotonic()
            self._tell_user(error, logged)

    def _write_log(self, text: str) -> bool:
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as log:
                log.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}\n")
            return True
        except OSError:
            return False

    def _tell_user(self, error: BaseException, logged: bool) -> None:
        where = f"Details were saved in:\n{self.log_path}" if logged else "(The details could not be saved to a file.)"
        try:
            box = QMessageBox(self.parent)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("Something went wrong")
            box.setText(f"An unexpected error happened: {type(error).__name__}.\nThe program is still running. "
                        "Save your project, and restart if anything looks wrong.")
            box.setInformativeText(where)
            box.setStandardButtons(QMessageBox.StandardButton.Ok)
            box.exec()
        except Exception:
            pass
