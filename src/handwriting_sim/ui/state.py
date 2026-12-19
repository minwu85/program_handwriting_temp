"""The one place the window keeps the project.

The Editor and the Display never talk to each other. Both talk to this object:
a change goes widget -> ProjectState (checked) -> signal -> other widgets and a
new render. Every change is checked with ``Project.validate()`` and put back
if it is invalid.
"""

import itertools
import os
import random
import time
from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from handwriting_sim.core.compose import read_template_size
from handwriting_sim.core.project import Project, Zone, load_project, save_project

PAGE_PRESETS = {"A4": (210.0, 297.0), "A5": (148.0, 210.0), "Letter": (215.9, 279.4)}
MIN_ZONE_MM = 2.0
HISTORY_LIMIT = 100  # steps that can be undone
MERGE_SECONDS = 1.5  # quick edits of the same thing count as one step
SHAPE_TOLERANCE = 0.02


def preset_for(width_mm: float, height_mm: float) -> str:
    """Name of the preset with this size, or ``"Custom"``."""
    for name, (w, h) in PAGE_PRESETS.items():
        if abs(width_mm - w) < 0.05 and abs(height_mm - h) < 0.05:
            return name
    return "Custom"


class ProjectState(QObject):
    project_loaded = Signal()  # a whole new project is loaded: rebuild everything
    page_changed = Signal()  # page, template, seed or style changed
    zones_changed = Signal()  # the zone list, or a zone, changed
    selection_changed = Signal(object)  # selected zone name, or None
    changed = Signal()  # anything that changes the rendered page
    dirty_changed = Signal(bool)
    error = Signal(str)  # a change was refused (and undone)
    history_changed = Signal()  # what can be undone or redone changed

    def __init__(self, project: Project | None = None):
        super().__init__()
        self.project = project or Project()
        self.path: Path | None = None
        self.selected: str | None = None
        self._dirty = False
        # History: snapshots of the whole project (a few kilobytes; a template is a path, not pixels).
        self._undo: list[tuple[int, Project]] = []
        self._redo: list[tuple[int, Project]] = []
        self._ids = itertools.count(1)
        self._state_id = next(self._ids)  # names the current state; a state saved to disk is "clean"
        self._saved_id: int | None = self._state_id
        self._last_key: tuple | None = None
        self._last_time = 0.0

    # ----- bookkeeping -----

    @property
    def dirty(self) -> bool:
        return self._dirty

    def _set_dirty(self, value: bool) -> None:
        if value != self._dirty:
            self._dirty = value
            self.dirty_changed.emit(value)

    def zone_names(self) -> list[str]:
        return [z.name for z in self.project.zones]

    def zone(self, name: str) -> Zone | None:
        return next((z for z in self.project.zones if z.name == name), None)

    @property
    def revision(self) -> int:
        """A number that is different after every change, undo, redo or load (for "did anything change?")."""
        return self._state_id

    def copy_with_paths_relative_to(self, folder: Path) -> Project:
        """A copy of the project for writing to ``folder`` (paths outside it become absolute)."""
        return self._with_relative_paths(Path(folder))

    def restore(self, project: Project, path: Path | None) -> None:
        """Put recovered work back as unsaved changes of the file it came from (or untitled)."""
        self._replace_project(project, path, dirty=True)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def _reset_history(self, clean: bool) -> None:
        self._undo.clear()
        self._redo.clear()
        self._state_id = next(self._ids)
        self._saved_id = self._state_id if clean else None
        self._last_key = None
        self.history_changed.emit()

    def _remember(self, before: Project, key: tuple | None) -> None:
        """Put the project as it was before a change on the undo list. Quick repeated edits of the
        same thing (typing in one zone, dragging a box, turning a spin box) share one step."""
        now = time.monotonic()
        merge = key is not None and key == self._last_key and now - self._last_time <= MERGE_SECONDS and self._undo
        self._last_key, self._last_time = key, now
        if not merge:
            self._undo.append((self._state_id, before))
            del self._undo[:-HISTORY_LIMIT]
        self._redo.clear()
        self._state_id = next(self._ids)
        self.history_changed.emit()

    def undo(self) -> bool:
        return self._travel(self._undo, self._redo)

    def redo(self) -> bool:
        return self._travel(self._redo, self._undo)

    def _travel(self, source: list, other: list) -> bool:
        """Move one step along the history: put the project of the last step in ``source`` back."""
        if not source:
            return False
        state_id, project = source.pop()
        other.append((self._state_id, self.project))
        self.project, self._state_id, self._last_key = project, state_id, None
        self._set_dirty(self._state_id != self._saved_id)
        self.history_changed.emit()
        self.page_changed.emit()
        self.zones_changed.emit()
        self.select(self.selected)  # drops the selection if that zone no longer exists
        self.changed.emit()
        return True

    def _apply(
        self, change: Callable[[Project], None], *, page: bool = False, zones: bool = False, key: tuple | None = None
    ) -> bool:
        """Run ``change`` on the project; keep it if valid, otherwise undo it and report."""
        backup = deepcopy(self.project)
        try:
            change(self.project)
            self.project.validate()
        except (ValueError, TypeError, KeyError) as problem:
            self.project = backup
            self.error.emit(str(problem))
            return False
        self._remember(backup, key)
        self._set_dirty(True)
        if page:
            self.page_changed.emit()
        if zones:
            self.zones_changed.emit()
        self.changed.emit()
        return True

    # ----- page, template, style -----

    def set_template(self, path: str | Path | None) -> bool:
        value = None if path is None else str(Path(path))
        return self._apply(lambda p: setattr(p, "template", value), page=True)

    def set_page_size(self, width_mm: float, height_mm: float) -> bool:
        def change(p: Project) -> None:
            p.page_width_mm, p.page_height_mm = float(width_mm), float(height_mm)

        return self._apply(change, page=True, key=("page size",))

    def set_dpi(self, dpi: int) -> bool:
        return self._apply(lambda p: setattr(p, "dpi", int(dpi)), page=True, key=("dpi",))

    def set_seed(self, seed: int) -> bool:
        return self._apply(lambda p: setattr(p, "seed", int(seed)), page=True, key=("seed",))

    def new_seed(self) -> bool:
        return self.set_seed(random.randrange(100_000))

    def set_style(self, **fields) -> bool:
        return self._apply(lambda p: setattr(p, "style", replace(p.style, **fields)), page=True, key=("style", *sorted(fields)))

    # ----- zones -----

    def _unique_name(self) -> str:
        taken = set(self.zone_names())
        n = 1
        while f"Zone {n}" in taken:
            n += 1
        return f"Zone {n}"

    def add_zone(self, x_mm: float, y_mm: float, width_mm: float, height_mm: float, name: str | None = None) -> str | None:
        """Add a zone (kept inside the page) and select it. Returns its name, or None if refused."""
        page_w, page_h = self.project.page_width_mm, self.project.page_height_mm
        width = min(max(width_mm, MIN_ZONE_MM), page_w)
        height = min(max(height_mm, MIN_ZONE_MM), page_h)
        zone = Zone(
            name or self._unique_name(),
            round(min(max(x_mm, 0.0), page_w - width), 1),
            round(min(max(y_mm, 0.0), page_h - height), 1),
            round(width, 1),
            round(height, 1),
        )
        if not self._apply(lambda p: p.zones.append(zone), zones=True):
            return None
        self.select(zone.name)
        return zone.name

    def delete_zone(self, name: str) -> bool:
        if self.zone(name) is None:
            return False
        ok = self._apply(lambda p: setattr(p, "zones", [z for z in p.zones if z.name != name]), zones=True)
        if ok and self.selected == name:
            self.select(None)
        return ok

    def _change_zone(self, name: str, change: Callable[[Zone], None], key: tuple | None = None) -> bool:
        def run(p: Project) -> None:
            zone = next((z for z in p.zones if z.name == name), None)
            if zone is None:
                raise ValueError(f"there is no zone named {name!r}")
            change(zone)

        return self._apply(run, zones=True, key=key)

    def rename_zone(self, old: str, new: str) -> bool:
        ok = self._change_zone(old, lambda z: setattr(z, "name", new.strip()))
        if ok and self.selected == old:
            self.selected = new.strip()
            self.selection_changed.emit(self.selected)
        return ok

    def set_zone_box(self, name: str, x_mm: float, y_mm: float, width_mm: float, height_mm: float) -> bool:
        def change(z: Zone) -> None:
            z.x_mm, z.y_mm = round(float(x_mm), 1), round(float(y_mm), 1)
            z.width_mm, z.height_mm = round(float(width_mm), 1), round(float(height_mm), 1)

        return self._change_zone(name, change, key=("box", name))

    def set_zone(self, name: str, **fields) -> bool:
        """Change ``text``, ``valign`` or ``seed`` of a zone."""
        allowed = {"text", "valign", "seed"}
        if not set(fields) <= allowed:
            raise ValueError(f"set_zone can only change {sorted(allowed)}")
        return self._change_zone(name, lambda z: [setattr(z, k, v) for k, v in fields.items()], key=("zone", name, *sorted(fields)))

    def set_zone_style(self, name: str, key: str, value) -> bool:
        """Give a zone its own value for one style field, or ``None`` to use the project's."""

        def change(z: Zone) -> None:
            if value is None:
                z.style.pop(key, None)
            else:
                z.style[key] = value

        return self._change_zone(name, change, key=("zone style", name, key))

    def select(self, name: str | None) -> None:
        if name is not None and self.zone(name) is None:
            name = None
        if name != self.selected:
            self.selected = name
            self.selection_changed.emit(name)

    # ----- files -----

    def _replace_project(self, project: Project, path: Path | None, dirty: bool) -> None:
        self.project, self.path, self.selected = project, path, None
        self._dirty = dirty
        self._reset_history(clean=not dirty)  # a new project starts with nothing to undo
        self.dirty_changed.emit(dirty)
        self.project_loaded.emit()
        self.selection_changed.emit(None)
        self.changed.emit()

    def new_from_template(self, image_path: str | Path) -> bool:
        """Start a project from a template image, picking the page size that fits its shape."""
        try:
            width, height = read_template_size(image_path)  # the size as used, EXIF rotation included
        except (ValueError, OSError) as problem:
            self.error.emit(str(problem))
            return False
        shape = width / height
        size = next(
            ((w, h) for w, h in PAGE_PRESETS.values() if abs(shape / (w / h) - 1) <= SHAPE_TOLERANCE),
            (210.0, round(210.0 * height / width, 1)),
        )
        project = Project(page_width_mm=size[0], page_height_mm=size[1], template=str(Path(image_path)))
        try:
            project.validate()  # an extreme shape (a very long strip) cannot be a page
        except ValueError as problem:
            self.error.emit(f"This image cannot be used as a page: {problem}")
            return False
        self._replace_project(project, None, dirty=True)
        return True

    def open(self, path: str | Path) -> bool:
        try:
            project = load_project(path)
        except (ValueError, OSError) as problem:
            self.error.emit(f"Cannot open {Path(path).name}: {problem}")
            return False
        self._replace_project(project, Path(path).resolve(), dirty=False)
        return True

    def save(self, path: str | Path | None = None) -> bool:
        """Save to ``path`` (or the current file). Paths inside the project folder are saved relative."""
        target = Path(path) if path is not None else self.path
        if target is None:
            self.error.emit("There is no file name yet: use Save As.")
            return False
        folder = target.resolve().parent
        to_save = self._with_relative_paths(folder)
        try:
            save_project(to_save, target)
        except (ValueError, OSError) as problem:
            self.error.emit(f"Cannot save {target.name}: {problem}")
            return False
        self.project, self.path = to_save, target.resolve()
        self._saved_id, self._last_key = self._state_id, None  # the next edit starts a new step
        self._set_dirty(False)
        self.page_changed.emit()
        self.zones_changed.emit()
        return True

    def _with_relative_paths(self, folder: Path) -> Project:
        """A copy whose file paths are relative to ``folder`` where they are inside it."""
        copy = deepcopy(self.project)

        def fix(value: str | None) -> str | None:
            if not value:
                return value
            full = self.project.resolve(value)
            try:
                return Path(os.path.relpath(full, folder)).as_posix() if full.resolve().is_relative_to(folder) else str(full)
            except (ValueError, OSError):
                return str(full)

        copy.template = fix(copy.template)
        copy.style.font_path = fix(copy.style.font_path)
        for zone in copy.zones:
            if zone.style.get("font_path"):
                zone.style["font_path"] = fix(zone.style["font_path"])
        copy.base_dir = folder
        return copy
