"""Font loading."""

from pathlib import Path

from PIL import ImageFont


def load_font(path: str | Path | None, size_px: float) -> ImageFont.FreeTypeFont:
    """Load a .ttf/.otf/.ttc font at ``size_px`` pixels.

    ``path=None`` gives Pillow's built-in default font, so the program still
    works before the user has added any font.
    """
    if path is None:
        return ImageFont.load_default(size_px)
    font_path = Path(path)
    if not font_path.is_file():
        raise FileNotFoundError(f"Font file not found: {font_path}")
    return ImageFont.truetype(str(font_path), size_px)
