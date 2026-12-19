"""Project description: page, template, style and zones, plus JSON load and save.

No drawing happens here (see ``compose.py``). Everything is checked with clear
error messages, because until the window exists (0.4.0) these files are edited
by hand.
"""

import codecs
import json
import math
import os
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

from PIL import ImageColor

FORMAT_VERSION = 1
VALIGNS = ("top", "middle")
EDGE_TOLERANCE_MM = 0.5  # a zone may poke this far past the page edge (rounding)

# The limits of every value, in one place. The window's input boxes take their ranges from
# these same constants, so a file and the window can never disagree about what is allowed.
DPI_MIN, DPI_MAX = 50, 1200
PAGE_MM_MIN, PAGE_MM_MAX = 20.0, 2000.0
MAX_PAGE_PIXELS = 150_000_000  # A4 at 1200 DPI is 139 million
SIZE_PT_MIN, SIZE_PT_MAX = 1.0, 200.0
LINE_SPACING_MIN, LINE_SPACING_MAX = 0.5, 5.0
JITTER_MAX = 3.0
SEED_MAX = 2**31 - 1
ZONE_MIN_MM = 0.1
MM_PER_INCH = 25.4

_TOP_KEYS = {"version", "page", "template", "seed", "style", "zones"}
_PAGE_KEYS = {"width_mm", "height_mm", "dpi"}
_ZONE_KEYS = {"name", "x_mm", "y_mm", "width_mm", "height_mm", "text", "valign", "style", "seed"}
_ZONE_REQUIRED = {"name", "x_mm", "y_mm", "width_mm", "height_mm"}


@dataclass
class Style:
    """How text looks. ``font_path=None`` means Pillow's built-in font."""

    font_path: str | None = None
    size_pt: float = 14.0
    line_spacing: float = 1.5
    ink: str = "#1b1b3a"
    jitter: float = 1.0


_STYLE_KEYS = {f.name for f in fields(Style)}


@dataclass
class Zone:
    """A named rectangle on the page, in millimetres, with the text to write in it."""

    name: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    text: str = ""
    valign: str = "top"  # "top" or "middle"
    style: dict = field(default_factory=dict)  # only the fields this zone changes
    seed: int | None = None  # None = project seed + position in the list


@dataclass
class Project:
    page_width_mm: float = 210.0
    page_height_mm: float = 297.0
    dpi: int = 300
    template: str | None = None  # image file, relative to the project file or absolute
    seed: int = 0
    style: Style = field(default_factory=Style)
    zones: list[Zone] = field(default_factory=list)
    # Folder of the project file; relative paths are resolved against it. Not saved.
    base_dir: Path | None = field(default=None, repr=False, compare=False)

    def resolve(self, path: str | Path) -> Path:
        """Turn a path from the project into a real path."""
        path = Path(path)
        if path.is_absolute():
            return path
        return (self.base_dir or Path.cwd()) / path

    def style_for(self, zone: Zone) -> Style:
        """The project style with this zone's changes applied."""
        return replace(self.style, **zone.style)

    def seed_for(self, index: int) -> int:
        zone = self.zones[index]
        return zone.seed if zone.seed is not None else self.seed + index

    def validate(self) -> None:
        """Raise ValueError with a clear message if anything is wrong."""
        _in_range(self.page_width_mm, PAGE_MM_MIN, PAGE_MM_MAX, "page width_mm", " mm")
        _in_range(self.page_height_mm, PAGE_MM_MIN, PAGE_MM_MAX, "page height_mm", " mm")
        if not _is_int(self.dpi) or not DPI_MIN <= self.dpi <= DPI_MAX:
            raise ValueError(f"page dpi must be a whole number from {DPI_MIN} to {DPI_MAX}")
        pixels = round(self.page_width_mm / MM_PER_INCH * self.dpi) * round(self.page_height_mm / MM_PER_INCH * self.dpi)
        if pixels > MAX_PAGE_PIXELS:
            raise ValueError(
                f"the page would be {pixels / 1e6:.0f} million pixels at this size and dpi; "
                f"the most allowed is {MAX_PAGE_PIXELS // 1_000_000} million. Lower the dpi or the page size"
            )
        if not _is_int(self.seed) or not 0 <= self.seed <= SEED_MAX:
            raise ValueError(f"seed must be a whole number from 0 to {SEED_MAX}")
        if self.template is not None and not isinstance(self.template, str):
            raise ValueError("template must be a file path (text) or null")
        _check_style(vars(self.style), "style")
        if not isinstance(self.zones, list):
            raise ValueError("zones must be a list")
        seen: set[str] = set()
        for zone in self.zones:
            self._validate_zone(zone, seen)

    def _validate_zone(self, zone: Zone, seen: set[str]) -> None:
        if not isinstance(zone.name, str) or not zone.name.strip():
            raise ValueError("every zone needs a name")
        if zone.name in seen:
            raise ValueError(f"zone name used twice: {zone.name!r}")
        seen.add(zone.name)
        where = f"zone {zone.name!r}"
        for label, value in (("x_mm", zone.x_mm), ("y_mm", zone.y_mm)):
            if not _is_number(value) or value < -EDGE_TOLERANCE_MM:
                raise ValueError(f"{where}: {label} must be a number, 0 or more")
        for label, value in (("width_mm", zone.width_mm), ("height_mm", zone.height_mm)):
            if not _is_number(value) or value < ZONE_MIN_MM:
                raise ValueError(f"{where}: {label} must be a number, at least {ZONE_MIN_MM:g}")
        if zone.x_mm + zone.width_mm > self.page_width_mm + EDGE_TOLERANCE_MM:
            raise ValueError(f"{where} sticks out past the right edge of the page")
        if zone.y_mm + zone.height_mm > self.page_height_mm + EDGE_TOLERANCE_MM:
            raise ValueError(f"{where} sticks out past the bottom edge of the page")
        if not isinstance(zone.text, str):
            raise ValueError(f"{where}: text must be text")
        if zone.valign not in VALIGNS:
            raise ValueError(f"{where}: valign must be one of {', '.join(VALIGNS)}")
        if not isinstance(zone.style, dict):
            raise ValueError(f"{where}: style must be an object")
        _check_style(zone.style, f"{where} style")
        if zone.seed is not None and (not _is_int(zone.seed) or not 0 <= zone.seed <= SEED_MAX):
            raise ValueError(f"{where}: seed must be a whole number from 0 to {SEED_MAX}, or null")

    # ----- JSON -----

    def to_dict(self) -> dict:
        return {
            "version": FORMAT_VERSION,
            "page": {
                "width_mm": self.page_width_mm,
                "height_mm": self.page_height_mm,
                "dpi": self.dpi,
            },
            "template": self.template,
            "seed": self.seed,
            "style": vars(self.style).copy(),
            "zones": [
                {
                    "name": z.name,
                    "x_mm": z.x_mm,
                    "y_mm": z.y_mm,
                    "width_mm": z.width_mm,
                    "height_mm": z.height_mm,
                    "text": z.text,
                    "valign": z.valign,
                    "style": dict(z.style),
                    "seed": z.seed,
                }
                for z in self.zones
            ],
        }

    @classmethod
    def from_dict(cls, data: object, base_dir: Path | None = None) -> "Project":
        if not isinstance(data, dict):
            raise ValueError("a project file must contain a JSON object")
        _keys(data, _TOP_KEYS, set(), "project")
        if "version" not in data:
            raise ValueError("project file has no 'version'")
        if data["version"] != FORMAT_VERSION:
            raise ValueError(
                f"project file version {data['version']!r} is not supported (expected {FORMAT_VERSION})"
            )
        page = data.get("page", {})
        if not isinstance(page, dict):
            raise ValueError("'page' must be an object")
        _keys(page, _PAGE_KEYS, set(), "page")
        style = data.get("style", {})
        if not isinstance(style, dict):
            raise ValueError("'style' must be an object")
        _keys(style, _STYLE_KEYS, set(), "style")
        zones_data = data.get("zones", [])
        if not isinstance(zones_data, list):
            raise ValueError("'zones' must be a list")
        zones = []
        for i, item in enumerate(zones_data):
            if not isinstance(item, dict):
                raise ValueError(f"zone number {i + 1} must be an object")
            _keys(item, _ZONE_KEYS, _ZONE_REQUIRED, f"zone number {i + 1}")
            zones.append(Zone(**item))
        project = cls(
            page_width_mm=page.get("width_mm", 210.0),
            page_height_mm=page.get("height_mm", 297.0),
            dpi=page.get("dpi", 300),
            template=data.get("template"),
            seed=data.get("seed", 0),
            style=Style(**style),
            zones=zones,
            base_dir=base_dir,
        )
        project.validate()
        return project


WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}


def unusable_file_name(name: str, windows: bool | None = None) -> str | None:
    """Why Windows cannot keep a file called ``name`` (``None`` if it can).

    Windows treats CON, NUL, COM1... as devices, with or without an ending, so a "saved" file
    goes nowhere; a name ending in a dot or a space is silently changed. Other systems have no
    such names, so this is only checked on Windows (``windows`` overrides, for tests)."""
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        return None
    if name.rstrip(" .") != name:
        return f"{name!r} ends in a dot or a space, which Windows silently removes; choose another file name"
    if name.split(".")[0].rstrip(" ").upper() in WINDOWS_RESERVED:
        return f"{name!r} is a name Windows reserves; choose another file name"
    return None


def save_project(project: Project, path: str | Path) -> None:
    """Write the project. The old file is never damaged: the new text goes to a temporary file
    next to it, is read back and checked, and only then replaces the old file in one step."""
    project.validate()
    path = Path(path)
    problem = unusable_file_name(path.name)
    if problem:
        raise ValueError(problem)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(project.to_dict(), indent=2, ensure_ascii=False) + "\n"
    temporary = path.with_name(path.name + ".tmp")
    try:
        with open(temporary, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())  # on the disk, not only in the system's memory
        # A write that went wrong (a full disk can cut it short) must not be allowed to replace a good file.
        Project.from_dict(json.loads(temporary.read_text(encoding="utf-8")), base_dir=path.parent)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _decode_json_bytes(raw: bytes, name: str) -> str:
    """Text of a project file: UTF-8 (with or without a BOM) or UTF-16 (what PowerShell's ``>`` writes)."""
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    elif raw.startswith(codecs.BOM_UTF8):
        encoding = "utf-8-sig"
    else:
        encoding = "utf-8"
    try:
        return raw.decode(encoding)
    except UnicodeDecodeError as error:
        raise ValueError(f"{name} is not a text file in UTF-8 (save it as UTF-8): {error.reason}") from error


def _reject_constant(constant: str):
    raise ValueError(f"{constant} is not allowed in a project file (use a normal number)")


def load_project(path: str | Path) -> Project:
    path = Path(path)
    text = _decode_json_bytes(path.read_bytes(), path.name)
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path.name} is not valid JSON: {error}") from error
    except RecursionError:
        raise ValueError(f"{path.name} is nested too deeply to be a project file") from None
    return Project.from_dict(data, base_dir=path.resolve().parent)


# ----- small checks -----


def _is_number(value: object) -> bool:
    """A real, finite number (not NaN, not infinity, not a bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return isinstance(value, int) or math.isfinite(value)


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _in_range(value: object, low: float, high: float, label: str, unit: str = "") -> None:
    if not _is_number(value) or not low <= value <= high:
        raise ValueError(f"{label} must be a number from {low:g} to {high:g}{unit}")


def _keys(data: dict, allowed: set[str], required: set[str], where: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValueError(f"{where}: unknown key(s) {', '.join(map(repr, unknown))}")
    missing = sorted(required - set(data))
    if missing:
        raise ValueError(f"{where}: missing key(s) {', '.join(map(repr, missing))}")


def _check_style(values: dict, where: str) -> None:
    unknown = sorted(set(values) - _STYLE_KEYS)
    if unknown:
        raise ValueError(f"{where}: unknown key(s) {', '.join(map(repr, unknown))}")
    if "font_path" in values and values["font_path"] is not None:
        if not isinstance(values["font_path"], str):
            raise ValueError(f"{where}: font_path must be a file path (text) or null")
    if "size_pt" in values:
        _in_range(values["size_pt"], SIZE_PT_MIN, SIZE_PT_MAX, f"{where}: size_pt", " pt")
    if "line_spacing" in values:
        _in_range(values["line_spacing"], LINE_SPACING_MIN, LINE_SPACING_MAX, f"{where}: line_spacing")
    if "jitter" in values:
        _in_range(values["jitter"], 0, JITTER_MAX, f"{where}: jitter")
    if "ink" in values:
        try:
            if not isinstance(values["ink"], str):
                raise ValueError
            ImageColor.getrgb(values["ink"])
        except ValueError:
            raise ValueError(f"{where}: ink must be a colour such as '#1b1b3a'") from None
