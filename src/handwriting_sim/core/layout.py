"""Line wrapping. Pure logic: it only needs a function that measures text width."""

import re
from collections.abc import Callable

Measure = Callable[[str], float]

# Whitespace run | one CJK character (can break anywhere) | a word.
_CJK = "⺀-鿿豈-﫿＀-￯"
_TOKEN = re.compile(rf"\s+|[{_CJK}]|[^\s{_CJK}]+")


def wrap_text(text: str, max_width: float, measure: Measure) -> list[str]:
    """Split ``text`` into lines no wider than ``max_width``.

    - A newline in the text always starts a new line; blank lines are kept.
    - Words are not split unless one word alone is wider than a line.
    - CJK characters may break between any two characters.
    """
    lines: list[str] = []
    for paragraph in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        lines.extend(_wrap_paragraph(paragraph, max_width, measure))
    return lines


def _wrap_paragraph(paragraph: str, max_width: float, measure: Measure) -> list[str]:
    lines: list[str] = []
    current = ""
    for token in _TOKEN.findall(paragraph):
        if measure(current + token) <= max_width:
            current += token
            continue
        if token.isspace():
            # A space that does not fit ends the line and is dropped.
            lines.append(current.rstrip())
            current = ""
            continue
        if current.strip():
            lines.append(current.rstrip())
        current = ""
        # A single word wider than the line: cut it into pieces that fit.
        while len(token) > 1 and measure(token) > max_width:
            cut = 1
            while cut < len(token) - 1 and measure(token[: cut + 1]) <= max_width:
                cut += 1
            lines.append(token[:cut])
            token = token[cut:]
        current = token
    lines.append(current.rstrip())
    return lines
