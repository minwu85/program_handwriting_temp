import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from handwriting_sim.ui.display_view import NORMAL, OVERFLOW, SELECTED, ZOOM_MAX, ZOOM_MIN, DisplayPanel, DisplayView
from handwriting_sim.ui.state import MIN_ZONE_MM

LEFT, MIDDLE, NO_MOD = Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier
ZONE = ("Name", 40.0, 50.0, 100.0, 20.0)  # x, y, width, height in mm


@pytest.fixture
def view(qapp):
    v = DisplayView()
    v.resize(900, 700)
    v.show()
    v.set_page(210, 297, 100)
    v.fit()
    qapp.processEvents()
    yield v
    v.close()


class Seen:
    """Records every signal of the view."""

    def __init__(self, view):
        self.drawn, self.clicked, self.changed, self.cursor = [], [], [], []
        view.zone_drawn.connect(lambda *a: self.drawn.append(a))
        view.zone_clicked.connect(self.clicked.append)
        view.zone_changed.connect(lambda *a: self.changed.append(a))
        view.cursor_moved.connect(lambda *a: self.cursor.append(a))


def at(view, x_mm, y_mm) -> QPoint:
    """The screen position (in the view) of a spot on the page, given in mm."""
    s = view.px_per_mm
    return view.mapFromScene(x_mm * s, y_mm * s)


def drag(view, start, end, button=LEFT):
    p1, p2 = at(view, *start), at(view, *end)
    QTest.mousePress(view.viewport(), button, NO_MOD, p1)
    QTest.mouseMove(view.viewport(), p2)
    QTest.mouseRelease(view.viewport(), button, NO_MOD, p2)


def close(a, b, tol=0.6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_page_size_sets_the_scene(view):
    rect = view.sceneRect()
    assert rect.width() == pytest.approx(210 / 25.4 * 100) and rect.height() == pytest.approx(297 / 25.4 * 100)
    assert view.px_per_mm == pytest.approx(100 / 25.4)


def test_zones_are_kept_in_mm(view):
    view.set_zones([ZONE])
    assert view.zone_rect_mm("Name") == pytest.approx(ZONE[1:])
    assert view.zone_rect_mm("Ghost") is None


def test_set_zones_updates_in_place_and_removes_missing(view):
    view.set_zones([ZONE, ("B", 10, 10, 20, 20)])
    first = view._zones["Name"]
    view.set_zones([("Name", 41.0, 51.0, 90.0, 18.0)])
    assert view._zones["Name"] is first  # the same box object, so it is safe during a drag
    assert view.zone_rect_mm("Name") == pytest.approx((41.0, 51.0, 90.0, 18.0))
    assert list(view._zones) == ["Name"]


def test_changing_the_dpi_keeps_boxes_where_they_are_in_mm(view):
    view.set_zones([ZONE])
    view.set_page(210, 297, 200)
    assert view.zone_rect_mm("Name") == pytest.approx(ZONE[1:])
    assert view.sceneRect().width() == pytest.approx(210 / 25.4 * 200)


def test_an_image_is_scaled_to_the_page(view):
    view.set_image(QImage(100, 141, QImage.Format.Format_RGB888))
    assert view._page.scale() * 100 == pytest.approx(view.sceneRect().width())


def test_dragging_on_empty_space_draws_a_zone(view):
    seen = Seen(view)
    drag(view, (30, 100), (90, 120))
    assert len(seen.drawn) == 1 and close(seen.drawn[0], (30, 100, 60, 20))
    assert view.scene().items() and not [i for i in view.scene().items() if i.zValue() == 3]  # the rubber band is gone


def test_dragging_backwards_still_draws_a_proper_zone(view):
    seen = Seen(view)
    drag(view, (90, 120), (30, 100))
    assert close(seen.drawn[0], (30, 100, 60, 20))


def test_a_tiny_drag_is_just_a_click(view):
    seen = Seen(view)
    drag(view, (30, 100), (30.3, 100.3))
    assert seen.drawn == [] and seen.clicked == [None]


def test_a_drag_that_leaves_the_page_is_cut_at_the_edge(view):
    seen = Seen(view)
    drag(view, (180, 270), (260, 340))
    x, y, w, h = seen.drawn[0]
    assert x + w <= 210.01 and y + h <= 297.01 and w > MIN_ZONE_MM


def test_clicking_a_zone_selects_it(view):
    view.set_zones([ZONE])
    seen = Seen(view)
    p = at(view, 90, 60)
    QTest.mouseClick(view.viewport(), LEFT, NO_MOD, p)
    assert seen.clicked == ["Name"] and seen.drawn == []


def test_dragging_inside_a_zone_moves_it(view):
    view.set_zones([ZONE])
    seen = Seen(view)
    drag(view, (90, 60), (100, 65))
    assert len(seen.changed) == 1
    name, x, y, w, h = seen.changed[0]
    assert name == "Name" and close((x, y, w, h), (50, 55, 100, 20)) and seen.drawn == []


def test_a_zone_cannot_be_moved_off_the_page(view):
    view.set_zones([ZONE])
    seen = Seen(view)
    drag(view, (90, 60), (400, 400))
    _name, x, y, w, h = seen.changed[0]
    assert x + w <= 210.01 and y + h <= 297.01 and (w, h) == pytest.approx((100, 20), abs=0.1)
    drag(view, (x + 10, y + 5), (-300, -300))  # and not off the top-left either
    assert seen.changed[-1][1] >= -0.01 and seen.changed[-1][2] >= -0.01


def test_dragging_a_corner_resizes(view):
    view.set_zones([ZONE])
    seen = Seen(view)
    drag(view, (140, 70), (150, 75))  # bottom-right corner
    assert close(seen.changed[-1][1:], (40, 50, 110, 25))
    drag(view, (40, 50), (45, 55))  # top-left corner: the box shrinks from there
    assert close(seen.changed[-1][1:], (45, 55, 105, 20))


def test_resizing_cannot_go_below_the_minimum(view):
    view.set_zones([ZONE])
    seen = Seen(view)
    drag(view, (140, 70), (0, 0))  # drag the corner past the opposite one
    _n, x, y, w, h = seen.changed[-1]
    assert w == pytest.approx(MIN_ZONE_MM, abs=0.05) and h == pytest.approx(MIN_ZONE_MM, abs=0.05)


def test_hidden_zones_do_not_catch_the_mouse(view):
    view.set_zones([ZONE])
    view.set_zones_visible(False)
    seen = Seen(view)
    drag(view, (60, 55), (100, 65))
    assert len(seen.drawn) == 1 and seen.changed == []
    view.set_zones_visible(True)
    assert view._zones["Name"].isVisible()


def test_selected_and_overflowing_zones_look_different(view):
    view.set_zones([ZONE, ("B", 10, 10, 20, 20)])
    colour = lambda name: view._zones[name].pen().color()  # noqa: E731
    assert colour("Name") == NORMAL
    view.set_selected("Name")
    assert colour("Name") == SELECTED and colour("B") == NORMAL
    view.set_overflow(["Name"])
    assert colour("Name") == OVERFLOW  # red wins, even when selected
    view.set_overflow([])
    assert colour("Name") == SELECTED
    assert view._zones["Name"].zValue() > view._zones["B"].zValue()  # the selected one is on top


def test_zoom_limits(view):
    view.zoom_100()
    assert view.zoom == pytest.approx(1.0)
    view.zoom_by(2)
    assert view.zoom == pytest.approx(2.0)
    view.zoom_by(1000)
    assert view.zoom == pytest.approx(ZOOM_MAX)
    view.zoom_by(1e-9)
    assert view.zoom == pytest.approx(ZOOM_MIN)
    view.fit()
    assert ZOOM_MIN < view.zoom < ZOOM_MAX


def test_the_fit_follows_the_window_size_until_the_user_zooms(view, qapp):
    before = view.zoom
    view.resize(500, 400)
    qapp.processEvents()
    assert view.zoom < before
    view.zoom_by(1.5)
    zoomed = view.zoom
    view.resize(800, 600)
    qapp.processEvents()
    assert view.zoom == pytest.approx(zoomed)  # no longer refits


def test_a_corner_grab_area_keeps_its_screen_size_when_zoomed(view):
    view.set_zones([ZONE])
    item = view._zones["Name"]
    view.zoom_100()
    at_100 = item._handle()
    view.zoom_by(2)
    assert item._handle() == pytest.approx(at_100 / 2)  # half as many page pixels, same on screen


def test_dragging_with_the_middle_button_pans(view, qapp):
    view.zoom_100()
    qapp.processEvents()
    bar = view.verticalScrollBar()
    assert bar.maximum() > 0
    start = bar.value()
    p1 = QPoint(300, 400)
    QTest.mousePress(view.viewport(), MIDDLE, NO_MOD, p1)
    QTest.mouseMove(view.viewport(), QPoint(300, 300))
    QTest.mouseRelease(view.viewport(), MIDDLE, NO_MOD, QPoint(300, 300))
    assert bar.value() == start + 100


def test_the_pointer_position_is_reported_in_mm(view):
    seen = Seen(view)
    QTest.mouseMove(view.viewport(), at(view, 100, 150))
    assert seen.cursor and close(seen.cursor[-1], (100, 150), tol=0.5)


def test_panel_banner_busy_label_and_buttons(qapp):
    panel = DisplayPanel()
    panel.resize(900, 700)
    panel.show()
    assert panel.banner.isHidden() and panel.busy_label.text() == ""
    panel.set_error("Template image not found")
    assert not panel.banner.isHidden() and "not found" in panel.banner.text()
    panel.set_error(None)
    assert panel.banner.isHidden()
    panel.set_busy(True)
    assert "Rendering" in panel.busy_label.text()
    panel.set_busy(False)
    assert panel.busy_label.text() == ""
    panel.actual_button.click()
    assert panel.view.zoom == pytest.approx(1.0)
    panel.in_button.click()
    assert panel.view.zoom == pytest.approx(1.25)
    panel.out_button.click()
    assert panel.view.zoom == pytest.approx(1.0)
    panel.view.set_zones([ZONE])
    panel.zones_box.setChecked(False)
    assert not panel.view._zones["Name"].isVisible()
    panel.close()
