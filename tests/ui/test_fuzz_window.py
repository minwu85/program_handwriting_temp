"""A seeded random user: many odd operations in a random order, on the state API and with the real
widgets. After them (and at checkpoints) the state, the Editor and the Display must still agree, no
exception may have escaped from any Qt handler, and the window must still work and close cleanly.

The seeds are fixed, so a failure is repeatable: run the same seed again to see it."""

import random

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest

from handwriting_sim.core.project import Project, Style, Zone, save_project
from handwriting_sim.ui.crash_guard import CrashGuard
from handwriting_sim.ui.main_window import MainWindow

NAN, INF = float("nan"), float("inf")
WEIRD_NAMES = ["X", "Y", "名前", "  pad ", "", "   ", "A" * 300, "<b>html</b>", "Zone 1", "A", "line\nbreak", "😀"]
WEIRD_TEXT = ["", "Hello", "long " * 300, "多行\n文字\n测试", "\t\x00\x0b", "😀" * 50, "x" * 3000, "a\r\nb\rc", "مرحبا", "e\u0301" * 40]


@pytest.fixture
def window(qapp, tmp_path):
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    w = MainWindow(delay_ms=5, settings=settings)
    w.resize(1200, 800)
    w.show()
    guard = CrashGuard(w, log_path=tmp_path / "guard.log", show_dialog=False)
    guard.install()
    w.guard = guard
    yield w
    w._can_continue = lambda: True
    w.close()
    guard.uninstall()


def demo_file(folder) -> str:
    save_project(
        Project(dpi=100, style=Style(size_pt=12, jitter=1),
                zones=[Zone("Name", 20, 30, 100, 12, text="Jane"), Zone("Notes", 20, 60, 120, 40, text="some notes " * 5)],
                base_dir=folder),
        folder / "demo.json",
    )
    return str(folder / "demo.json")


def disagreements(w) -> list[str]:
    """Everything the three parts of the window must agree on."""
    state, problems = w.state, []
    names = state.zone_names()
    if sorted(names) != sorted(w.display.view._zones):
        problems.append(f"display has {sorted(w.display.view._zones)}, state has {sorted(names)}")
    shown = [w.editor.zones_tab.list.item(i).text() for i in range(w.editor.zones_tab.list.count())]
    if names != shown:
        problems.append(f"editor list {shown} != state {names}")
    if state.selected is not None and state.selected not in names:
        problems.append("the selection points at a zone that does not exist")
    if w.display.view._selected != state.selected:
        problems.append(f"display selection {w.display.view._selected!r} != {state.selected!r}")
    p = state.project
    if w.editor.page_tab.dpi.value() != p.dpi or w.editor.page_tab.seed.value() != p.seed:
        problems.append("the page tab does not show the project's dpi/seed")
    if (w.editor.page_tab.width.value(), w.editor.page_tab.height.value()) != (p.page_width_mm, p.page_height_mm):
        problems.append("the page tab does not show the page size")
    form = w.editor.style_tab.form
    if (form.size.value(), form.jitter.value()) != (p.style.size_pt, p.style.jitter):
        problems.append("the style tab does not show the style")
    try:
        p.validate()
    except ValueError as error:
        problems.append(f"the project in the state is invalid: {error}")
    return problems


class RandomUser:
    def __init__(self, w, rng, tmp_path):
        self.w, self.rng, self.tmp = w, rng, tmp_path
        self.s = w.state

    def pick_zone(self):
        names = self.s.zone_names()
        return self.rng.choice(names) if names else "nothing"

    # Each action calls the state or a real widget; refused values are fine, exceptions are not.
    def add(self): self.s.add_zone(self.rng.uniform(-10, 230), self.rng.uniform(-10, 310), self.rng.uniform(0, 200), self.rng.uniform(0, 80))
    def delete(self): self.s.delete_zone(self.pick_zone())
    def rename(self): self.s.rename_zone(self.pick_zone(), self.rng.choice(WEIRD_NAMES))
    def text(self): self.s.set_zone(self.pick_zone(), text=self.rng.choice(WEIRD_TEXT))
    def valign(self): self.s.set_zone(self.pick_zone(), valign=self.rng.choice(["top", "middle", "bottom", ""]))
    def box(self): self.s.set_zone_box(self.pick_zone(), self.rng.uniform(-5, 250), self.rng.uniform(-5, 320), self.rng.uniform(-1, 300), self.rng.uniform(-1, 300))
    def style(self): self.s.set_style(size_pt=self.rng.choice([0, -1, 0.5, 1, 14, 99, 200, 1e6, NAN, INF]), jitter=self.rng.choice([0, 1, 3, 5, 100, -1, NAN]), ink=self.rng.choice(["red", "bad", "#fff", "", "#12345678"]), line_spacing=self.rng.choice([0, 0.5, 1.5, 5, 9, NAN]))
    def page(self): self.s.set_page_size(self.rng.choice([0, 19, 20, 148, 210, 2000, 1e9, INF, NAN]), self.rng.choice([20, 210, 297, 420, 2000]))
    def dpi(self): self.s.set_dpi(self.rng.choice([0, 1, 50, 100, 300, 600, 1200, 5000, 300.5]))
    def seed(self): self.s.set_seed(self.rng.choice([0, 1, 2**31 - 1, 2**31, 10**30, -4])); self.s.new_seed()
    def select(self): self.s.select(self.rng.choice([None, "A", self.pick_zone()]))
    def zone_style(self): self.s.set_zone_style(self.pick_zone(), self.rng.choice(["size_pt", "ink", "jitter", "font_path"]), self.rng.choice([None, 12, "red", -1, "C:/nope.ttf", NAN, 500]))
    def template(self): self.s.set_template(self.rng.choice([None, "C:/nope.png", str(self.tmp / "none.png"), ""]))
    def undo_nothing(self): self.w.display.view.fit()
    def type_in_editor(self):
        zt = self.w.editor.zones_tab
        if self.s.selected:
            zt.text.setPlainText(self.rng.choice(WEIRD_TEXT))
            zt.x.setValue(self.rng.uniform(0, 100))
    def spin_in_editor(self):
        page = self.w.editor.page_tab
        self.rng.choice([lambda: page.dpi.setValue(self.rng.randint(0, 2000)), lambda: page.width.setValue(self.rng.uniform(0, 3000)),
                         lambda: page.seed.setValue(self.rng.randint(-5, 2**31)), lambda: self.w.editor.style_tab.form.jitter_slider.setValue(self.rng.randint(0, 400)),
                         lambda: self.w.editor.style_tab.form.size.setValue(self.rng.uniform(0, 300))])()
    def mouse_on_display(self):
        v = self.w.display.view
        s = v.px_per_mm
        a = v.mapFromScene(self.rng.uniform(0, 210) * s, self.rng.uniform(0, 297) * s)
        b = v.mapFromScene(self.rng.uniform(0, 210) * s, self.rng.uniform(0, 297) * s)
        QTest.mousePress(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
        QTest.mouseMove(v.viewport(), b)
        QTest.mouseRelease(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
    def zoom(self): self.w.display.view.zoom_by(self.rng.choice([0.2, 0.5, 1.5, 5, 1e-9, 1e9]))

    def actions(self):
        return [self.add, self.add, self.delete, self.rename, self.text, self.text, self.valign, self.box, self.style, self.page,
                self.dpi, self.seed, self.select, self.zone_style, self.template, self.undo_nothing, self.type_in_editor,
                self.spin_in_editor, self.mouse_on_display, self.mouse_on_display, self.zoom]


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_a_random_user_cannot_break_the_window(window, qapp, wait_until, tmp_path, seed):
    window.state.open(demo_file(tmp_path))
    assert wait_until(lambda: window.manager.idle and window.manager.render_count >= 1)
    user = RandomUser(window, random.Random(seed), tmp_path)
    actions = user.actions()
    for step in range(250):
        action = user.rng.choice(actions)
        try:
            action()
        except Exception as error:  # an exception from the state API itself is a bug, whatever the input
            pytest.fail(f"seed {seed}, step {step}: {action.__name__} raised {error!r}")
        if step % 20 == 0:
            qapp.processEvents()
        if step % 50 == 49:
            assert wait_until(lambda: window.manager.idle, 90)
            assert disagreements(window) == [], f"seed {seed}, after step {step}"
    assert wait_until(lambda: window.manager.idle, 90)
    assert disagreements(window) == []
    assert window.guard.count == 0, window.guard.log_path.read_text(encoding="utf-8") if window.guard.log_path.exists() else ""
    # and it still works afterwards
    assert window.state.set_style(size_pt=15, jitter=1, ink="#102030", line_spacing=1.5)
    window.state.set_page_size(210, 297)
    assert wait_until(lambda: window.manager.idle, 90)
    assert disagreements(window) == [] and window.guard.count == 0


def test_closing_while_a_render_is_running_is_clean(window, qapp, tmp_path):
    window.state.open(demo_file(tmp_path))
    window.state.set_dpi(600)
    window.manager.request_now(window.state.project)
    qapp.processEvents()
    window._can_continue = lambda: True
    window.close()  # waits for the worker, then everything shuts down
    qapp.processEvents()
    assert window.guard.count == 0


def test_opening_another_project_while_rendering_ends_up_consistent(window, qapp, wait_until, tmp_path):
    first = demo_file(tmp_path)
    window.state.open(first)
    window.state.set_dpi(600)
    window.manager.request_now(window.state.project)
    other = tmp_path / "other"
    other.mkdir()
    window.state.open(demo_file(other))
    assert wait_until(lambda: window.manager.idle, 90)
    assert disagreements(window) == [] and window.guard.count == 0
    assert window.display.banner.isHidden()


def test_deleting_the_selected_zone_while_it_is_being_dragged_is_safe(window, qapp, wait_until, tmp_path):
    window.state.open(demo_file(tmp_path))
    v = window.display.view
    s = v.px_per_mm
    a, b = v.mapFromScene(60 * s, 36 * s), v.mapFromScene(90 * s, 50 * s)
    QTest.mousePress(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
    QTest.mouseMove(v.viewport(), v.mapFromScene(70 * s, 40 * s))
    window.state.delete_zone("Name")  # the zone under the pointer disappears mid-drag
    QTest.mouseMove(v.viewport(), b)
    QTest.mouseRelease(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
    assert wait_until(lambda: window.manager.idle, 30)
    assert disagreements(window) == [] and window.guard.count == 0
