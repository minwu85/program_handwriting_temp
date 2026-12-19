"""A recovery copy of unsaved work, so a crash or a power cut costs seconds, not hours.

Only file work lives here (no window code). The window decides when to write, offer or clear.
The copy is kept in the program's own data folder, never next to the user's files.
"""

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from handwriting_sim.core.project import Project, load_project, save_project

PROJECT_NAME = "recovery.json"
NOTE_NAME = "recovery-note.json"


@dataclass
class Recovered:
    project: Project
    original: Path | None  # the file the work came from; None if it was never saved
    saved_at: datetime


def write_recovery(project: Project, original: str | Path | None, folder: str | Path) -> None:
    """Write (or replace) the recovery copy. ``project`` should have absolute file paths."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    save_project(project, folder / PROJECT_NAME)  # atomic, like any save
    note = {"original": str(original) if original else None, "saved_at": datetime.now().isoformat(timespec="seconds")}
    temporary = folder / (NOTE_NAME + ".tmp")
    try:
        temporary.write_text(json.dumps(note), encoding="utf-8")
        os.replace(temporary, folder / NOTE_NAME)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def has_recovery(folder: str | Path) -> bool:
    return (Path(folder) / PROJECT_NAME).exists()


def read_recovery(folder: str | Path) -> Recovered | None:
    """The recovery copy, or ``None`` if there is none or it cannot be read (it is then useless)."""
    folder = Path(folder)
    try:
        project = load_project(folder / PROJECT_NAME)
    except (OSError, ValueError):
        return None
    original: Path | None = None
    saved_at = datetime.fromtimestamp((folder / PROJECT_NAME).stat().st_mtime)
    try:
        note = json.loads((folder / NOTE_NAME).read_text(encoding="utf-8"))
        if isinstance(note, dict):
            if isinstance(note.get("original"), str) and note["original"]:
                original = Path(note["original"])
            if isinstance(note.get("saved_at"), str):
                saved_at = datetime.fromisoformat(note["saved_at"])
    except (OSError, ValueError, TypeError):
        pass  # the work is what matters; the note only says where it came from
    return Recovered(project, original, saved_at)


def clear_recovery(folder: str | Path) -> None:
    """Remove the recovery copy and anything left over from an interrupted write. Never raises."""
    folder = Path(folder)
    for name in (PROJECT_NAME, NOTE_NAME, PROJECT_NAME + ".tmp", NOTE_NAME + ".tmp"):
        try:
            (folder / name).unlink(missing_ok=True)
        except OSError:
            pass
