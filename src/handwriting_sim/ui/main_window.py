"""The main window: Display on the left, Editor on the right, one ProjectState between them."""

import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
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
from handwriting_sim.core.fonts import describe_missing
from handwriting_sim.core.recovery import clear_recovery, has_recovery, read_recovery, write_recovery
from handwriting_sim.core.export import apply_print_adjust, calibration_page, save_pdf, save_png
from handwriting_sim.ui.crash_guard import CrashGuard
from handwriting_sim.ui.display_view import DisplayPanel
from handwriting_sim.ui.editor_panel import IMAGE_FILTER, EditorPanel
from handwriting_sim.ui.print_support import (
    PrintAdjust,
    PrintAdjustDialog,
    load_adjust,
    new_settings,
    print_page,
    save_adjust,
)
from handwriting_sim.ui.render_manager import RenderManager
from handwriting_sim.ui.state import ProjectState

PROJECT_FILTER = "Handwriting projects (*.json)"
TITLE = "Handwriting Simulator"
RECOVERY_SECONDS = 30  # how often unsaved work is copied aside


class MainWindow(QMainWindow):
    def __init__(
        self,
        delay_ms: int = 300,
        settings: QSettings | None = None,
        recovery_dir: Path | str | None = None,
        recovery_ms: int = RECOVERY_SECONDS * 1000,
    ):
        """``recovery_dir`` is where the recovery copy of unsaved work goes. ``None`` (the default)
        turns recovery off, so a window made for a test never touches the user's real copy."""
        super().__init__()
        self.settings = settings if settings is not None else new_settings()
        self.recovery_dir = Path(recovery_dir) if recovery_dir is not None else None
        self.state = ProjectState()
        self.manager = RenderManager(delay_ms)
        self.display = DisplayPanel()
        self.editor = EditorPanel(self.state)
        self._render_started = time.perf_counter()
        self._missing: dict[str, list[str]] = {}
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
        self._last_recovery_revision: int | None = None
        self._recovery_timer = QTimer(self)
        self._recovery_timer.setInterval(recovery_ms)
        self._recovery_timer.timeout.connect(self.write_recovery_copy)
        if self.recovery_dir is not None:
            self._recovery_timer.start()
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
        s.dirty_changed.connect(self._dirty_changed)
        s.project_loaded.connect(self.clear_recovery_copy)
        s.error.connect(lambda message: self.statusBar().showMessage(message, 10000))
        d.view.zone_drawn.connect(self._zone_drawn)
        d.view.zone_clicked.connect(s.select)
        d.view.zone_delete_requested.connect(self.request_delete_zone)
        d.view.zone_changed.connect(s.set_zone_box)
        d.view.cursor_moved.connect(lambda x, y: self.cursor_label.setText(f"{x:.1f} mm, {y:.1f} mm"))
        m.missing_found.connect(self._missing_found)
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
        self.action_export_pdf = add(file_menu, "Export PDF…", self.export_pdf, "Ctrl+Shift+E")
        file_menu.addSeparator()
        self.action_print = add(file_menu, "Print…", self.print_page_now, "Ctrl+P")
        self.action_print_calibration = add(file_menu, "Print calibration page…", self.print_calibration)
        self.action_print_adjust = add(file_menu, "Print adjustment…", self.edit_print_adjustment)
        file_menu.addSeparator()
        add(file_menu, "Quit", self.close, "Ctrl+Q")
        edit_menu = self.menuBar().addMenu("&Edit")
        # While the cursor is in a text box, Ctrl+Z belongs to that box (Qt gives it the key first).
        self.action_undo = add(edit_menu, "Undo", self.undo, "Ctrl+Z")
        self.action_redo = add(edit_menu, "Redo", self.redo)
        self.action_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.state.history_changed.connect(self._update_history_actions)
        self._update_history_actions()
        view_menu = self.menuBar().addMenu("&View")
        zones = add(view_menu, "Show zones", self.display.zones_box.setChecked, "Ctrl+L", checkable=True)
        zones.setChecked(True)
        self.display.zones_box.toggled.connect(zones.setChecked)
        add(view_menu, "Fit page", self.display.view.fit, "Ctrl+0")
        add(view_menu, "Actual size", self.display.view.zoom_100, "Ctrl+1")
        add(view_menu, "Zoom in", lambda: self.display.view.zoom_by(1.25), "Ctrl+=")
        add(view_menu, "Zoom out", lambda: self.display.view.zoom_by(1 / 1.25), "Ctrl+-")

    # ----- recovery of unsaved work -----

    def _dirty_changed(self, dirty: bool) -> None:
        if not dirty:  # saved, or a project was opened: nothing is at risk any more
            self.clear_recovery_copy()

    def write_recovery_copy(self) -> bool:
        """Copy the unsaved work aside, if there is any and it changed since the last copy."""
        if self.recovery_dir is None or not self.state.dirty or self.state.revision == self._last_recovery_revision:
            return False
        revision = self.state.revision
        try:
            copy = self.state.copy_with_paths_relative_to(self.recovery_dir)
            write_recovery(copy, self.state.path, self.recovery_dir)
        except (OSError, ValueError) as problem:  # never let the safety net itself cause trouble
            self.statusBar().showMessage(f"Could not write the recovery copy: {problem}", 10000)
            return False
        self._last_recovery_revision = revision
        return True

    def clear_recovery_copy(self) -> None:
        self._last_recovery_revision = None
        if self.recovery_dir is not None:
            clear_recovery(self.recovery_dir)

    def ask_restore(self, saved_at: datetime, original: Path | None) -> bool:
        """Offer to bring back the work of a session that did not end normally."""
        what = f"the unsaved work on {original.name}" if original else "the unsaved work"
        answer = QMessageBox.question(
            self,
            TITLE,
            f"The program did not close normally.\nRestore {what} from {saved_at:%H:%M} ({saved_at:%d %b})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        return answer == QMessageBox.StandardButton.Yes

    def offer_recovery(self) -> bool:
        """At start-up: if a recovery copy was left behind, offer it. True if the work was restored."""
        if self.recovery_dir is None or not has_recovery(self.recovery_dir):
            return False
        found = read_recovery(self.recovery_dir)
        if found is None:  # not readable: it cannot help, and must not be offered again and again
            clear_recovery(self.recovery_dir)
            self.statusBar().showMessage("An unreadable recovery copy was removed.", 10000)
            return False
        if not self.ask_restore(found.saved_at, found.original):
            clear_recovery(self.recovery_dir)
            return False
        original = found.original if found.original is not None and found.original.is_file() else None
        found.project.base_dir = original.parent if original else None
        self.state.restore(found.project, original)
        self.write_recovery_copy()  # the restored work is in memory only: copy it aside again at once
        self.statusBar().showMessage("Restored the unsaved work. Save it to keep it.", 10000)
        return True

    def _update_history_actions(self) -> None:
        self.action_undo.setEnabled(self.state.can_undo)
        self.action_redo.setEnabled(self.state.can_redo)

    def undo(self) -> None:
        if not self.state.undo():
            self.statusBar().showMessage("Nothing to undo.", 3000)

    def redo(self) -> None:
        if not self.state.redo():
            self.statusBar().showMessage("Nothing to redo.", 3000)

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
        self.display.view.set_missing([])
        self._missing = {}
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

    def _missing_found(self, missing) -> None:
        self._missing = dict(missing)
        self.display.view.set_missing(self._missing)

    def _missing_message(self) -> str:
        return "; ".join(describe_missing(name, chars) for name, chars in self._missing.items())

    def _rendered(self, image, overflow) -> None:
        self.display.view.set_image(image)
        self.display.view.set_overflow(overflow)
        self.display.set_error(None)
        took = time.perf_counter() - self._render_started
        if self._missing:  # a page that prints boxes is worse than one that is cut, so say it first
            self.statusBar().showMessage(self._missing_message(), 15000)
        elif overflow:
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

    def confirm_delete_zone(self, name: str) -> bool:
        """Ask before throwing away a zone that holds text (there is no undo yet)."""
        answer = QMessageBox.question(
            self,
            TITLE,
            f"Delete zone {name!r} and its text?\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def request_delete_zone(self, name: str) -> bool:
        """Delete a zone on the user's request (the Delete key): ask first if it has text."""
        zone = self.state.zone(name)
        if zone is None:
            return False
        if zone.text.strip() and not self.confirm_delete_zone(name):
            return False
        return self.state.delete_zone(name)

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
            save_png(result.page, path, self.state.project.dpi)
        except (ValueError, OSError) as problem:
            self.statusBar().showMessage(f"Could not export: {problem}", 10000)
            return False
        self.statusBar().showMessage(f"Exported {path.name}", 4000)
        return True

    def choose_pdf_path(self) -> Path | None:
        path, _filter = QFileDialog.getSaveFileName(self, "Export PDF", "", "PDF document (*.pdf)")
        return Path(path) if path else None

    def export_pdf(self) -> bool:
        """Write the page as a PDF of the real page size. Never uses the print adjustment."""
        path = self.choose_pdf_path()
        if not path:
            return False
        if path.suffix.lower() != ".pdf":
            path = path.with_suffix(".pdf")
        try:
            result = render_project(self.state.project)
            save_pdf([result.page], path, self.state.project.dpi)
        except (ValueError, OSError, ImportError) as problem:
            self.statusBar().showMessage(f"Could not export: {problem}", 10000)
            return False
        self.statusBar().showMessage(f"Exported {path.name}", 4000)
        return True

    # ----- printing -----

    def make_printer(self) -> QPrinter:
        return QPrinter(QPrinter.PrinterMode.HighResolution)

    def run_print_dialog(self, printer: QPrinter) -> bool:
        """Show the system print dialog. True if the user pressed Print."""
        return QPrintDialog(printer, self).exec() == QPrintDialog.DialogCode.Accepted

    def run_adjust_dialog(self, current: PrintAdjust) -> PrintAdjust | None:
        dialog = PrintAdjustDialog(current, self)
        return dialog.values() if dialog.exec() == PrintAdjustDialog.DialogCode.Accepted else None

    def print_adjust(self) -> PrintAdjust:
        return load_adjust(self.settings)

    def edit_print_adjustment(self) -> bool:
        chosen = self.run_adjust_dialog(self.print_adjust())
        if chosen is None:
            return False
        save_adjust(self.settings, chosen)
        self.statusBar().showMessage("Print adjustment saved (applies to printing only)", 4000)
        return True

    def _send_to_printer(self, page, what: str) -> bool:
        project = self.state.project
        # Asking Windows for the default printer can be slow (measured: about 50 s for one Wi-Fi
        # printer's driver, under a second for others), so say what is happening first.
        self.statusBar().showMessage("Contacting the printer… this can take a while with some printers.")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        QApplication.processEvents()
        try:
            printer = self.make_printer()
        finally:
            QApplication.restoreOverrideCursor()
        if not self.run_print_dialog(printer):
            self.statusBar().clearMessage()
            return False
        if not print_page(printer, page, project.page_width_mm, project.page_height_mm):
            self.statusBar().showMessage(f"Could not print {what}: the printer did not accept the job", 10000)
            return False
        self.statusBar().showMessage(f"Sent {what} to the printer. Print at 100%, not 'fit to page'.", 8000)
        return True

    def print_page_now(self) -> bool:
        """Print the form with the saved print adjustment. The page is drawn fresh at the project's DPI."""
        project = self.state.project
        try:
            result = render_project(project)
            adjust = self.print_adjust()
            page = apply_print_adjust(result.page, adjust.dx_mm, adjust.dy_mm, adjust.scale_percent, project.dpi)
        except (ValueError, OSError) as problem:
            self.statusBar().showMessage(f"Could not print: {problem}", 10000)
            return False
        sent = self._send_to_printer(page, "the page")
        if sent and result.missing:
            problem = "; ".join(describe_missing(name, chars) for name, chars in result.missing.items())
            self.statusBar().showMessage(f"Printed, but {problem}", 15000)
        elif sent and result.overflow:
            self.statusBar().showMessage(f"Printed, but the text does not all fit in: {', '.join(result.overflow)}", 10000)
        return sent

    def print_calibration(self) -> bool:
        """Print the test sheet. The print adjustment is NOT applied: it shows the printer as it is."""
        project = self.state.project
        try:
            sheet = calibration_page(project.page_width_mm, project.page_height_mm, project.dpi)
        except ValueError as problem:
            self.statusBar().showMessage(f"Could not print the calibration page: {problem}", 10000)
            return False
        return self._send_to_printer(sheet, "the calibration page")

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._can_continue():
            self._recovery_timer.stop()
            self.clear_recovery_copy()  # a normal close: nothing is left to recover
            self.manager.shutdown()
            event.accept()
        else:
            event.ignore()


def start_up(window: MainWindow, project: str | None) -> None:
    """What happens once the window is open: offer to restore lost work, else open the given project."""
    restored = window.offer_recovery()
    if project and not restored:
        window.state.open(project)  # a problem is shown in the status bar; the window still opens


def main(project: str | None = None) -> int:
    """Run the window. ``project`` is an optional project file to open at the start."""
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("handwriting-sim")  # fixed: it names the data folder (settings, error log)
    app.setApplicationVersion(handwriting_sim.__version__)
    data = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    window = MainWindow(recovery_dir=Path(data) / "recovery" if data else None)
    guard = CrashGuard(window)  # unexpected errors are logged and shown, not silent
    guard.install()
    window.show()
    start_up(window, project)
    try:
        return app.exec()
    finally:
        guard.uninstall()
