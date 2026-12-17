from handwriting_sim.core.fonts import FONT_EXTENSIONS, default_font_dirs, find_fonts


def touch(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b"x")


def test_finds_only_font_files_and_ignores_case_of_extension(tmp_path):
    touch(tmp_path, "a.ttf", "b.OTF", "c.ttc", "d.txt", "e.png", "noext")
    names = [name for name, _ in find_fonts([tmp_path], system_dirs=[])]
    assert names == ["a", "b", "c"]


def test_sorted_by_name_ignoring_case(tmp_path):
    touch(tmp_path, "banana.ttf", "Apple.ttf", "cherry.ttf")
    assert [n for n, _ in find_fonts([tmp_path], system_dirs=[])] == ["Apple", "banana", "cherry"]


def test_searches_sub_folders(tmp_path):
    touch(tmp_path / "deep" / "deeper", "nested.ttf")
    assert [n for n, _ in find_fonts([tmp_path], system_dirs=[])] == ["nested"]


def test_missing_folders_are_skipped(tmp_path):
    touch(tmp_path, "a.ttf")
    result = find_fonts([tmp_path / "nope", tmp_path], system_dirs=[tmp_path / "also-nope"])
    assert [n for n, _ in result] == ["a"]


def test_a_file_found_twice_is_listed_once(tmp_path):
    touch(tmp_path, "a.ttf")
    result = find_fonts([tmp_path, tmp_path], system_dirs=[tmp_path])
    assert len(result) == 1


def test_extra_and_system_folders_are_both_searched(tmp_path):
    touch(tmp_path / "mine", "mine.ttf")
    touch(tmp_path / "system", "system.ttf")
    result = find_fonts([tmp_path / "mine"], system_dirs=[tmp_path / "system"])
    assert [n for n, _ in result] == ["mine", "system"]


def test_returned_paths_exist(tmp_path):
    touch(tmp_path, "a.ttf")
    assert all(path.is_file() for _, path in find_fonts([tmp_path], system_dirs=[]))


def test_default_folders_are_real_paths_and_the_search_does_not_crash():
    assert all(hasattr(p, "exists") for p in default_font_dirs())
    assert isinstance(find_fonts(), list)  # on this machine; may be empty elsewhere


def test_extension_set_is_what_the_plan_says():
    assert FONT_EXTENSIONS == {".ttf", ".otf", ".ttc"}
