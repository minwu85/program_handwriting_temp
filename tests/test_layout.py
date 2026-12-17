from handwriting_sim.core.layout import wrap_text


def width(s: str) -> float:
    """Fake measure: every character is 1 unit wide."""
    return len(s)


def test_short_text_stays_on_one_line():
    assert wrap_text("hello world", 20, width) == ["hello world"]


def test_wraps_between_words():
    assert wrap_text("aaa bbb ccc", 7, width) == ["aaa bbb", "ccc"]


def test_newlines_and_blank_lines_are_kept():
    assert wrap_text("a\n\nb", 10, width) == ["a", "", "b"]


def test_windows_line_endings():
    assert wrap_text("a\r\nb", 10, width) == ["a", "b"]


def test_long_word_is_cut_to_fit():
    lines = wrap_text("abcdefghij", 4, width)
    assert lines == ["abcd", "efgh", "ij"]
    assert all(width(line) <= 4 for line in lines)


def test_cjk_breaks_between_characters():
    assert wrap_text("你好世界你好", 4, width) == ["你好世界", "你好"]


def test_spaces_dropped_at_wrap_point():
    assert wrap_text("aaaa bbbb", 4, width) == ["aaaa", "bbbb"]


def test_empty_text_gives_one_empty_line():
    assert wrap_text("", 10, width) == [""]
