import pytest
from PIL import Image
from PySide6.QtGui import QImage

from handwriting_sim.core.compose import render_project
from handwriting_sim.core.project import Project, Style, Zone
from handwriting_sim.ui.render_manager import RenderManager, pil_to_qimage


def small_project(text="Hello", **kw) -> Project:
    return Project(
        dpi=100,
        style=Style(size_pt=12, jitter=0),
        zones=[Zone("A", 20, 20, 100, 12, text=text)],
        **kw,
    )


@pytest.fixture
def manager(qapp):
    m = RenderManager(delay_ms=10)
    yield m
    m.shutdown()


class Collector:
    def __init__(self, manager):
        self.images, self.overflow, self.errors, self.busy = [], [], [], []
        manager.rendered.connect(lambda image, over: (self.images.append(image), self.overflow.append(over)))
        manager.failed.connect(self.errors.append)
        manager.busy_changed.connect(self.busy.append)


def test_pil_to_qimage_keeps_size_and_colour():
    image = Image.new("RGB", (30, 20), (10, 200, 30))
    q = pil_to_qimage(image)
    assert (q.width(), q.height()) == (30, 20)
    assert q.pixelColor(5, 5).getRgb()[:3] == (10, 200, 30)


def test_a_render_finishes_with_the_page_size(manager, wait_until):
    got = Collector(manager)
    manager.request(small_project())
    assert wait_until(lambda: got.images and manager.idle)
    assert (got.images[0].width(), got.images[0].height()) == (827, 1169)  # A4 at 100 DPI
    assert got.overflow[0] == [] and got.busy[0] is True and got.busy[-1] is False


def test_overflowing_zones_are_reported(manager, wait_until):
    got = Collector(manager)
    manager.request(small_project(text="one\ntwo\nthree\nfour"))
    assert wait_until(lambda: got.images and manager.idle)
    assert got.overflow[0] == ["A"]


def test_a_burst_of_changes_gives_few_renders_and_the_newest_state(manager, wait_until):
    got = Collector(manager)
    for i in range(8):
        manager.request(small_project(text=f"version {i}"))
    assert wait_until(lambda: got.images and manager.idle)
    assert manager.render_count <= 2
    newest = pil_to_qimage(render_project(small_project(text="version 7")).page)
    assert got.images[-1] == newest


def test_a_change_during_a_render_gets_its_own_render(manager, wait_until):
    got = Collector(manager)
    manager.request_now(small_project(text="first"))
    manager.request(small_project(text="second"))  # arrives while the first one runs
    assert wait_until(lambda: len(got.images) == 2 and manager.idle)
    assert got.images[-1] == pil_to_qimage(render_project(small_project(text="second")).page)


def test_a_failed_render_reports_and_the_next_one_still_works(manager, wait_until):
    got = Collector(manager)
    manager.request(small_project(template="C:/definitely/missing/form.png"))
    assert wait_until(lambda: got.errors and manager.idle)
    assert "Template image not found" in got.errors[0] and got.images == []
    manager.request(small_project())
    assert wait_until(lambda: got.images and manager.idle)


def test_the_manager_works_on_a_copy(manager, wait_until):
    got = Collector(manager)
    p = small_project(text="before")
    manager.request(p)
    p.zones[0].text = "changed afterwards"
    assert wait_until(lambda: got.images and manager.idle)
    assert got.images[0] == pil_to_qimage(render_project(small_project(text="before")).page)


def test_idle_before_any_request_and_shutdown_is_safe(qapp):
    m = RenderManager(delay_ms=10)
    assert m.idle
    m.shutdown()
    m.shutdown()
