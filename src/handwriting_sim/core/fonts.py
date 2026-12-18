"""Font loading and finding."""

import os
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from PIL import ImageFont

FONT_EXTENSIONS = {".ttf", ".otf", ".ttc"}
MIN_FONT_PX = 1.0  # FreeType cannot load a font smaller than one pixel


def default_font_dirs() -> list[Path]:
    """Folders where this machine keeps fonts. Windows is tested; macOS and Linux are not."""
    if sys.platform == "win32":
        dirs = []
        windows = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
        if windows:
            dirs.append(Path(windows) / "Fonts")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
        return dirs
    if sys.platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/Library/Fonts"), Path.home() / "Library" / "Fonts"]
    return [
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".fonts",
        Path.home() / ".local" / "share" / "fonts",
    ]


def find_fonts(
    extra_dirs: Iterable[str | Path] = (), system_dirs: Iterable[str | Path] | None = None
) -> list[tuple[str, Path]]:
    """List font files as ``(name, path)``, sorted by name (ignoring case).

    ``extra_dirs`` are searched as well as the system folders (``system_dirs``, which
    default to this machine's). Missing folders are skipped, and a file found twice is
    listed once. The name is the file name without its extension.
    """
    if system_dirs is None:
        system_dirs = default_font_dirs()
    found: dict[Path, str] = {}
    for folder in [*extra_dirs, *system_dirs]:
        for root, _dirs, files in os.walk(folder):  # os.walk skips folders it cannot read
            for file in files:
                path = Path(root) / file
                if path.suffix.lower() in FONT_EXTENSIONS:
                    found.setdefault(path.resolve(), path.stem)
    return sorted(((name, path) for path, name in found.items()), key=lambda item: (item[0].lower(), str(item[1])))


def load_font(path: str | Path | None, size_px: float) -> ImageFont.FreeTypeFont:
    """Load a .ttf/.otf/.ttc font at ``size_px`` pixels.

    ``path=None`` gives Pillow's built-in default font, so the program still
    works before the user has added any font.
    """
    if not size_px >= MIN_FONT_PX:  # also catches NaN; a smaller font cannot be drawn at all
        size_px = MIN_FONT_PX
    if path is None:
        return ImageFont.load_default(size_px)
    font_path = Path(path)
    if not font_path.is_file():
        raise FileNotFoundError(f"Font file not found: {font_path}")
    try:
        return ImageFont.truetype(str(font_path), size_px)
    except OSError as error:
        raise OSError(f"Cannot use the font file {font_path.name}: {error} (is it a real .ttf, .otf or .ttc font?)") from error


def font_label(path: str | Path) -> str:
    """A readable name for a font file: "Family Style" (for example "Arial Bold").

    Uses the names stored inside the font. If the file cannot be read, or has no name, the file
    name without its ending is used, so a font is never left out of a list because of this.
    """
    path = Path(path)
    try:
        family, style = ImageFont.truetype(str(path), 12).getname()
    except (OSError, ValueError):
        return path.stem
    family, style = (family or "").strip(), (style or "").strip()
    if not family:
        return path.stem
    return f"{family} {style}" if style else family


def describe_fonts(fonts: Iterable[tuple[str, Path]]) -> list[tuple[str, Path]]:
    """``find_fonts()`` output with readable names, sorted by name (ignoring case).

    Two fonts with the same name are told apart by adding the file name: "Arial Bold (arialbd.ttf)".
    """
    labelled = [(font_label(path), Path(path)) for _name, path in fonts]
    counts = Counter(label.lower() for label, _path in labelled)
    named = [(f"{label} ({path.name})" if counts[label.lower()] > 1 else label, path) for label, path in labelled]
    return sorted(named, key=lambda item: (item[0].lower(), str(item[1])))


_NO_SUCH_CHARACTER = "\U0010FFFF"  # a code point no font has: it is drawn as the font's "missing" shape


def missing_characters(font, text: str) -> list[str]:
    """The different characters in ``text`` that ``font`` cannot draw, in order of first use.

    Pillow draws a box (the font's "missing glyph") for such a character and says nothing, so a
    page can come out full of boxes without any error. The test: a character the font lacks is drawn
    exactly like a code point that no font has. Spaces and other white space never count. If the
    font draws nothing at all for a missing character, it cannot be told apart, and nothing is
    reported rather than something wrong.
    """
    try:
        missing_shape = bytes(font.getmask(_NO_SUCH_CHARACTER))
    except (OSError, ValueError):
        return []
    if not any(missing_shape):
        return []
    found: list[str] = []
    for char in dict.fromkeys(text):
        if char.isspace() or not char.isprintable():
            continue
        try:
            if bytes(font.getmask(char)) == missing_shape:
                found.append(char)
        except (OSError, ValueError):
            continue
    return found


def describe_missing(zone_name: str | None, chars: list[str], limit: int = 8, codes: bool = False) -> str:
    """One sentence for the user: which characters a font cannot draw.

    ``codes=True`` adds each character's code ("中 U+4E2D"), for a console that may not show it."""
    label = (lambda c: f"{c} U+{ord(c):04X}") if codes else (lambda c: c)
    shown = " ".join(label(c) for c in chars[:limit]) + (f" and {len(chars) - limit} more" if len(chars) > limit else "")
    where = f"zone {zone_name!r}: " if zone_name else ""
    return f"{where}the font cannot draw {shown} (they print as boxes). Choose another font"
