"""The main window: Display on the left, Editor on the right, one ProjectState between them."""

import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSplitter,
)

import handwriting_sim
from handwriting_sim.core.compose import render_project
from handwriting_sim.ui.display_view import DisplayPanel
from handwriting_sim.ui.editor_panel import IMAGE_FILTER, EditorPanel
from handwriting_sim.ui.render_manager import RenderManager
from handwriting_sim.ui.state import ProjectState

PROJECT_FILTER = "Handwriting projects (*.json)"
TITLE = "Handwriting Simulator"


class MainWindow(QMainWindow):
    def __init__(self, delay_ms: int = 300):
        super().__init__()
        self.state = ProjectState()
        self.manager = RenderManager(delay_ms)
        self.display = DisplayPanel()
        self.editor = EditorPanel(self.state)
        self._render_started = time.perf_counter()
        self.resize(1400, 900)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.display)
        splitter.addWidget(self.editor)
        splitter.setStretchFactor(0, 1)
        splitter.setSizes([950, 430])
        self.setCentralWidget(splitter)
        self.cursor_label = QLabel("")
        self.statusBar().addPermanentWidget(self.cursor_label)
        self._build_menus()
        self._connect()
        self._show_project()
        self.statusBar().showMessage("Open a project, or start from a template image (File menu).")

    # ----- wiring -----

    def _connect(self) -> None:
        s, d, m = self.state, self.display, self.manager
        s.project_loaded.connect(self._show_project)
        s.page_changed.connect(self._show_page)
        s.zones_changed.connect(self._show_zones)
        s.selection_changed.connect(d.view.set_selected)
        s.changed.connect(self._request_render)
        s.dirty_changed.connect(lambda _dirty: self._update_title())
        s.error.connect(lambda message: self.statusBar().showMessage(message, 10000))
        d.view.zone_drawn.connect(self._zone_drawn)
        d.view.zone_clicked.connect(s.select)
        d.view.zone_changed.connect(s.set_zone_box)
        d.view.cursor_moved.connect(lambda x, y: self.cursor_label.setText(f"{x:.1f} mm, {y:.1f} mm"))
        m.rendered.connect(self._rendered)
        m.failed.connect(self._render_failed)
        m.busy_changed.connect(d.set_busy)

    def _build_menus(self) -> None:
        def add(menu, text, slot, shortcut=None, checkable=False):
            action = QAction(text, self)
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))
            action.setCheckable(checkable)
            action.triggered.connect(slot)
            menu.addAction(action)
            return action

        file_menu = self.menuBar().addMenu("&File")
        self.action_new = add(file_menu, "New from template image…", self.new_from_template, "Ctrl+N")
        self.action_open = add(file_menu, "Open…", self.open_project, "Ctrl+O")
        self.action_save = add(file_menu, "Save", self.save, "Ctrl+S")
        self.action_save_as = add(file_menu, "Save As…", self.save_as, "Ctrl+Shift+S")
        file_menu.addSeparator()
        self.action_export = add(file_menu, "Export PNG…", self.export_png, "Ctrl+E")
        file_menu.addSeparator()
        add(file_menu, "Quit", self.close, "Ctrl+Q")
        view_menu = self.menuBar().addMenu("&View")
        zones = add(view_menu, "Show zones", self.display.zones_box.setChecked, "Ctrl+L", checkable=True)
        zones.setChecked(True)
        self.display.zones_box.toggled.connect(zones.setChecked)
        add(view_menu, "Fit page", self.display.view.fit, "Ctrl+0")
        add(view_menu, "Actual size", self.display.view.zoom_100, "Ctrl+1")
        add(view_menu, "Zoom in", lambda: self.display.view.zoom_by(1.25), "Ctrl+=")
        add(view_menu, "Zoom out", lambda: self.display.view.zoom_by(1 / 1.25), "Ctrl+-")

    # ----- showing the state -----

    def _show_page(self) -> None:
        p = self.state.project
        self.display.view.set_page(p.page_width_mm, p.page_height_mm, p.dpi)

    def _show_zones(self) -> None:
        zones = [(z.name, z.x_mm, z.y_mm, z.width_mm, z.height_mm) for z in self.state.project.zones]
        self.display.view.set_zones(zones)

    def _show_project(self) -> None:
        self._show_page()
        self._show_zones()
        self.display.view.set_selected(self.state.selected)
        self.display.view.set_overflow([])
        self.display.set_error(None)
        self.display.view.fit()
        self._update_title()

    def _update_title(self) -> None:
        name = self.state.path.name if self.state.path else "untitled"
        self.setWindowTitle(f"{name}{'*' if self.state.dirty else ''} - {TITLE}")

    # ----- rendering -----

    def _request_render(self) -> None:
        self._render_started = time.perf_counter()
        self.manager.request(self.state.project)

    def _rendered(self, image, overflow) -> None:
        self.display.view.set_image(image)
        self.display.view.set_overflow(overflow)
        self.display.set_error(None)
        took = time.perf_counter() - self._render_started
        if overflow:
            self.statusBar().showMessage(f"The text does not all fit in: {', '.join(overflow)}", 10000)
        else:
            self.statusBar().showMessage(f"Page updated ({took:.2f} s)", 4000)

    def _render_failed(self, message: str) -> None:
        self.display.set_error(message)

    # ----- user actions -----

    def _zone_drawn(self, x: float, y: float, w: float, h: float) -> None:
        if self.state.add_zone(x, y, w, h):
            self.editor.show_zone_text()

    # Small overridable methods: tests replace them so no real dialog opens.

    def choose_open_path(self) -> Path | None:
        path, _filter = QFileDialog.getOpenFileName(self, "Open project", "", PROJECT_FILTER)
        return Path(path) if path else None

    def choose_save_path(self) -> Path | None:
        path, _filter = QFileDialog.getSaveFileName(self, "Save project", "", PROJECT_FILTER)
        return Path(path) if path else None

    def choose_template_path(self) -> Path | None:
        path, _filter = QFileDialog.getOpenFileName(self, "Choose a template image", "", IMAGE_FILTER)
        return Path(path) if path else None

    def choose_export_path(self) -> Path | None:
        path, _filter = QFileDialog.getSaveFileName(self, "Export PNG", "", "PNG image (*.png)")
        return Path(path) if path else None

    def ask_discard(self) -> str:
        """Called when unsaved changes would be lost. Returns 'save', 'discard' or 'cancel'."""
        box = QMessageBox.question(
            self,
            TITLE,
            "This project has unsaved changes.",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        return {
            QMessageBox.StandardButton.Save: "save",
            QMessageBox.StandardButton.Discard: "discard",
        }.get(box, "cancel")

    def _can_continue(self) -> bool:
        """True if it is fine to replace or close the current project."""
        if not self.state.dirty:
            return True
        answer = self.ask_discard()
        if answer == "save":
            return self.save()
        return answer == "discard"

    def new_from_template(self) -> None:
        if not self._can_continue():
            return
        path = self.choose_template_path()
        if path:
            self.state.new_from_template(path)

    def open_project(self) -> None:
        if not self._can_continue():
            return
        path = self.choose_open_path()
        if path:
            self.state.open(path)

    def save(self) -> bool:
        if self.state.path is None:
            return self.save_as()
        ok = self.state.save()
        if ok:
            self.statusBar().showMessage(f"Saved {self.state.path.name}", 4000)
        return ok

    def save_as(self) -> bool:
        path = self.choose_save_path()
        if not path:
            return False
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")
        ok = self.state.save(path)
        if ok:
            self._update_title()
            self.statusBar().showMessage(f"Saved {path.name}", 4000)
        return ok

    def export_png(self) -> bool:
        path = self.choose_export_path()
        if not path:
            return False
        if path.suffix.lower() != ".png":
            path = path.with_suffix(".png")
        try:
            result = render_project(self.state.project)
            path.parent.mkdir(parents=True, exist_ok=True)
            result.page.save(path, dpi=(self.state.project.dpi, self.state.project.dpi))
        except (ValueError, OSError) as problem:
            self.statusBar().showMessage(f"Could not export: {problem}", 10000)
            return False
        self.statusBar().showMessage(f"Exported {path.name}", 4000)
        return True

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._can_continue():
            self.manager.shutdown()
            event.accept()
        else:
            event.ignore()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(f"{TITLE} {handwriting_sim.__version__}")
    window = MainWindow()
    if len(argv) > 1:
        window.state.open(argv[1])
    window.show()
    return app.exec()
