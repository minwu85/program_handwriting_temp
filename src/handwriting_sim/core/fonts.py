"""Font loading and finding."""

import os
import sys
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
