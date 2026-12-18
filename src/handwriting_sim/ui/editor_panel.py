"""The Editor section: everything that is changed by typing or choosing.

The Editor never touches the Display. It reads from and writes to ``ProjectState``
only, and it refreshes itself when the state says something changed.
"""

from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QCompleter,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from handwriting_sim.core.fonts import describe_fonts, find_fonts
from handwriting_sim.core.project import (
    DPI_MAX,
    DPI_MIN,
    EDGE_TOLERANCE_MM,
    JITTER_MAX,
    LINE_SPACING_MAX,
    LINE_SPACING_MIN,
    PAGE_MM_MAX,
    PAGE_MM_MIN,
    SEED_MAX,
    SIZE_PT_MAX,
    SIZE_PT_MIN,
    VALIGNS,
    ZONE_MIN_MM,
)
from handwriting_sim.ui.state import PAGE_PRESETS, ProjectState, preset_for

BUILT_IN = "(built-in font)"
FONT_FILTER = "Fonts (*.ttf *.otf *.ttc)"
IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)"
STYLE_KEYS = ("font_path", "size_pt", "line_spacing", "ink", "jitter")


@contextmanager
def blocked(*widgets):
    """Stop widgets from sending signals while the program sets their values."""
    old = [w.blockSignals(True) for w in widgets]
    try:
        yield
    finally:
        for w, was in zip(widgets, old):
            w.blockSignals(was)


@lru_cache(maxsize=1)
def available_fonts() -> tuple[tuple[str, str], ...]:
    """(readable name, path) of the fonts on this machine plus the project's assets/fonts folder.

    Reading the names of about 400 fonts takes about a second, so it is done once, the first time
    the list is needed, and kept for the session."""
    return tuple((name, str(path)) for name, path in describe_fonts(find_fonts([Path("assets") / "fonts"])))


def _spin(low: float, high: float, step: float = 0.1, decimals: int = 1, suffix: str = "") -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    box.setSuffix(suffix)
    box.setKeyboardTracking(False)  # change only when the user finishes typing
    return box


class FontChooser(QWidget):
    """The fonts on this machine by name, searchable (type part of a name), plus a button to pick any font file."""

    changed = Signal(object)  # font file path (text) or None for the built-in font

    def __init__(self):
        super().__init__()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(150)
        self.combo.setEditable(True)  # type to search; the list shows names that contain what was typed
        self.combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo.addItem(BUILT_IN, None)
        for name, path in available_fonts():
            self.combo.addItem(name, path)
            self.combo.setItemData(self.combo.count() - 1, path, Qt.ItemDataRole.ToolTipRole)
        completer = self.combo.completer()
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.combo.lineEdit().setPlaceholderText("Type to search the fonts")
        self.browse = QPushButton("Browse…")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.combo, 1)
        layout.addWidget(self.browse)
        self._current: str | None = None  # the font path last shown or reported
        self._custom_index: int | None = None
        self.combo.activated.connect(self._picked)
        self.combo.lineEdit().editingFinished.connect(self._typed)
        self.browse.clicked.connect(self._browse)

    def _picked(self, _index: int) -> None:
        """The user chose an entry from the list or from the search suggestions."""
        path = self.combo.currentData()
        if path != self._current:
            self._current = path
            self.changed.emit(path)

    def _typed(self) -> None:
        """The user finished typing: an exact name selects that font, anything else is put back."""
        index = self.combo.findText(self.combo.currentText().strip(), Qt.MatchFlag.MatchFixedString)
        if index >= 0:
            self.combo.setCurrentIndex(index)
            self._picked(index)
        else:
            self.combo.setEditText(self.combo.itemText(self.combo.currentIndex()))  # keep showing the real font

    def _browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Choose a font file", "", FONT_FILTER)
        if path:
            self.set_font(path)
            self._current = path
            self.changed.emit(path)

    def set_font(self, path: str | None) -> None:
        """Show ``path`` as the current font (no signal)."""
        with blocked(self.combo):
            if self._custom_index is not None:
                self.combo.removeItem(self._custom_index)
                self._custom_index = None
            index = self.combo.findData(path) if path else 0
            if index < 0:  # a font that is not in the list: show it as a custom entry
                self.combo.insertItem(1, f"Custom: {Path(path).name}", path)
                self._custom_index, index = 1, 1
            self.combo.setCurrentIndex(index)
        self._current = path

    def font(self) -> str | None:
        return self.combo.currentData()


class ColorButton(QPushButton):
    """A button that shows a colour and opens the colour picker."""

    changed = Signal(str)  # "#rrggbb"

    def __init__(self):
        super().__init__()
        self._colour = QColor("#1b1b3a")
        self.clicked.connect(self._pick)
        self.set_colour("#1b1b3a")

    def set_colour(self, value: str) -> None:
        self._colour = QColor(value)
        text = "white" if self._colour.lightness() < 128 else "black"
        self.setText(self._colour.name())
        self.setStyleSheet(f"background-color: {self._colour.name()}; color: {text};")

    def colour(self) -> str:
        return self._colour.name()

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(self._colour, self, "Ink colour")
        if chosen.isValid():
            self.set_colour(chosen.name())
            self.changed.emit(chosen.name())


class StyleForm(QWidget):
    """The five style fields. With ``overridable`` each row has a tick box, so a zone can
    choose which fields to change and which to take from the project."""

    field_changed = Signal(str, object)  # key, new value
    override_changed = Signal(str, bool)  # key, ticked (only when overridable)

    def __init__(self, overridable: bool = False):
        super().__init__()
        self.overridable = overridable
        self.font_chooser = FontChooser()
        self.size = _spin(SIZE_PT_MIN, SIZE_PT_MAX, 0.5, 1, " pt")
        self.spacing = _spin(LINE_SPACING_MIN, LINE_SPACING_MAX, 0.1, 2)
        self.ink = ColorButton()
        self.jitter = _spin(0, JITTER_MAX, 0.1, 2)
        self.jitter_slider = QSlider(Qt.Orientation.Horizontal)
        self.jitter_slider.setRange(0, round(JITTER_MAX * 100))
        jitter_row = QWidget()
        row_layout = QHBoxLayout(jitter_row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addWidget(self.jitter_slider, 1)
        row_layout.addWidget(self.jitter)
        self._controls = {
            "font_path": self.font_chooser,
            "size_pt": self.size,
            "line_spacing": self.spacing,
            "ink": self.ink,
            "jitter": jitter_row,
        }
        labels = {
            "font_path": "Font",
            "size_pt": "Size",
            "line_spacing": "Line spacing",
            "ink": "Ink colour",
            "jitter": "Hand-written look",
        }
        form = QFormLayout(self)
        self._ticks: dict[str, QCheckBox] = {}
        for key in STYLE_KEYS:
            control = self._controls[key]
            if overridable:
                tick = QCheckBox(labels[key])
                tick.toggled.connect(lambda on, k=key: self._ticked(k, on))
                self._ticks[key] = tick
                form.addRow(tick, control)
                control.setEnabled(False)
            else:
                form.addRow(labels[key], control)
        self.font_chooser.changed.connect(lambda v: self.field_changed.emit("font_path", v))
        self.size.valueChanged.connect(lambda v: self.field_changed.emit("size_pt", v))
        self.spacing.valueChanged.connect(lambda v: self.field_changed.emit("line_spacing", v))
        self.ink.changed.connect(lambda v: self.field_changed.emit("ink", v))
        self.jitter.valueChanged.connect(self._jitter_spin_changed)
        self.jitter_slider.valueChanged.connect(self._jitter_slider_changed)

    def _ticked(self, key: str, on: bool) -> None:
        self._controls[key].setEnabled(on)
        self.override_changed.emit(key, on)

    def _jitter_spin_changed(self, value: float) -> None:
        with blocked(self.jitter_slider):
            self.jitter_slider.setValue(round(value * 100))
        self.field_changed.emit("jitter", value)

    def _jitter_slider_changed(self, value: int) -> None:
        with blocked(self.jitter):
            self.jitter.setValue(value / 100)
        self.field_changed.emit("jitter", value / 100)

    def value_of(self, key: str):
        return {
            "font_path": self.font_chooser.font,
            "size_pt": self.size.value,
            "line_spacing": self.spacing.value,
            "ink": self.ink.colour,
            "jitter": self.jitter.value,
        }[key]()

    def set_style(self, style: dict, overridden: set[str] | None = None) -> None:
        """Show ``style`` (all five fields). For a zone form, ``overridden`` lists the ticked rows."""
        with blocked(self.size, self.spacing, self.jitter, self.jitter_slider, *self._ticks.values()):
            self.font_chooser.set_font(style["font_path"])
            self.size.setValue(style["size_pt"])
            self.spacing.setValue(style["line_spacing"])
            self.ink.set_colour(style["ink"])
            self.jitter.setValue(style["jitter"])
            self.jitter_slider.setValue(round(style["jitter"] * 100))
            if self.overridable:
                for key, tick in self._ticks.items():
                    on = key in (overridden or set())
                    tick.setChecked(on)
                    self._controls[key].setEnabled(on)


class PageTab(QWidget):
    def __init__(self, state: ProjectState):
        super().__init__()
        self.state = state
        self.template_path = QLineEdit()
        self.template_path.setReadOnly(True)
        self.template_path.setPlaceholderText("(no template: plain white page)")
        browse, clear = QPushButton("Browse…"), QPushButton("Clear")
        template_row = QWidget()
        row = QHBoxLayout(template_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.template_path, 1)
        row.addWidget(browse)
        row.addWidget(clear)
        self.preset = QComboBox()
        self.preset.addItems([*PAGE_PRESETS, "Custom"])
        self.width = _spin(PAGE_MM_MIN, PAGE_MM_MAX, 0.1, 1, " mm")
        self.height = _spin(PAGE_MM_MIN, PAGE_MM_MAX, 0.1, 1, " mm")
        self.dpi = QSpinBox()
        self.dpi.setRange(DPI_MIN, DPI_MAX)
        self.dpi.setKeyboardTracking(False)
        self.seed = QSpinBox()
        self.seed.setRange(0, SEED_MAX)
        self.seed.setKeyboardTracking(False)
        new_seed = QPushButton("New seed")
        seed_row = QWidget()
        seed_layout = QHBoxLayout(seed_row)
        seed_layout.setContentsMargins(0, 0, 0, 0)
        seed_layout.addWidget(self.seed, 1)
        seed_layout.addWidget(new_seed)
        form = QFormLayout(self)
        form.addRow("Template image", template_row)
        form.addRow("Page size", self.preset)
        form.addRow("Width", self.width)
        form.addRow("Height", self.height)
        form.addRow("Resolution", self.dpi)
        form.addRow("Seed", seed_row)
        hint = QLabel("The seed fixes the random look. The same seed gives the same page.")
        hint.setWordWrap(True)
        form.addRow(hint)
        browse.clicked.connect(self._browse)
        clear.clicked.connect(lambda: state.set_template(None))
        self.preset.activated.connect(self._preset_chosen)
        self.width.valueChanged.connect(self._size_edited)
        self.height.valueChanged.connect(self._size_edited)
        self.dpi.valueChanged.connect(self._dpi_edited)
        self.seed.valueChanged.connect(self._seed_edited)
        new_seed.clicked.connect(state.new_seed)

    def _browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Choose a template image", "", IMAGE_FILTER)
        if path:
            self.state.set_template(path)

    def _refused(self, accepted: bool) -> None:
        """A change the state refused is undone there, so show the real values again."""
        if not accepted:
            self.refresh()

    def _preset_chosen(self, _index: int) -> None:
        name = self.preset.currentText()
        if name in PAGE_PRESETS:
            self._refused(self.state.set_page_size(*PAGE_PRESETS[name]))
        else:
            self.refresh()  # "Custom" is not a size: go back to showing the real one

    def _size_edited(self, _value: float) -> None:
        self._refused(self.state.set_page_size(self.width.value(), self.height.value()))

    def _dpi_edited(self, value: int) -> None:
        self._refused(self.state.set_dpi(value))

    def _seed_edited(self, value: int) -> None:
        self._refused(self.state.set_seed(value))

    def refresh(self) -> None:
        p = self.state.project
        with blocked(self.width, self.height, self.dpi, self.seed, self.preset):
            self.template_path.setText(p.template or "")
            self.width.setValue(p.page_width_mm)
            self.height.setValue(p.page_height_mm)
            self.preset.setCurrentText(preset_for(p.page_width_mm, p.page_height_mm))
            self.dpi.setValue(p.dpi)
            self.seed.setValue(p.seed)


class StyleTab(QWidget):
    def __init__(self, state: ProjectState):
        super().__init__()
        self.state = state
        self.form = StyleForm(overridable=False)
        layout = QVBoxLayout(self)
        layout.addWidget(self.form)
        layout.addWidget(QLabel("These settings apply to every zone, unless a zone has its own (Zones tab)."))
        layout.addStretch(1)
        self.form.field_changed.connect(lambda key, value: state.set_style(**{key: value}))

    def refresh(self) -> None:
        self.form.set_style(vars(self.state.project.style))


class ZonesTab(QWidget):
    def __init__(self, state: ProjectState):
        super().__init__()
        self.state = state
        self.list = QListWidget()
        self.list.setMaximumHeight(130)
        add, delete = QPushButton("Add zone"), QPushButton("Delete zone")
        buttons = QHBoxLayout()
        buttons.addWidget(add)
        buttons.addWidget(delete)

        self.details = QGroupBox("Selected zone")
        self.name = QLineEdit()
        self.x = _spin(-EDGE_TOLERANCE_MM, PAGE_MM_MAX, 0.1, 1, " mm")
        self.y = _spin(-EDGE_TOLERANCE_MM, PAGE_MM_MAX, 0.1, 1, " mm")
        self.w = _spin(ZONE_MIN_MM, PAGE_MM_MAX, 0.1, 1, " mm")
        self.h = _spin(ZONE_MIN_MM, PAGE_MM_MAX, 0.1, 1, " mm")
        self.valign = QComboBox()
        self.valign.addItems(VALIGNS)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Type the text for this zone")
        self.text.setMinimumHeight(90)
        self.overrides = StyleForm(overridable=True)
        form = QFormLayout()
        form.addRow("Name", self.name)
        for label, box in (("x", self.x), ("y", self.y), ("Width", self.w), ("Height", self.h)):
            form.addRow(label, box)
        form.addRow("Vertical alignment", self.valign)
        details = QVBoxLayout(self.details)
        details.addLayout(form)
        details.addWidget(QLabel("Text"))
        details.addWidget(self.text, 1)
        details.addWidget(QLabel("Style for this zone only (tick to change):"))
        details.addWidget(self.overrides)

        layout = QVBoxLayout(self)
        layout.addWidget(self.list)
        layout.addLayout(buttons)
        layout.addWidget(self.details, 1)

        add.clicked.connect(self._add)
        delete.clicked.connect(self._delete)
        self.list.currentTextChanged.connect(self._row_chosen)
        self.name.editingFinished.connect(self._rename)
        for box in (self.x, self.y, self.w, self.h):
            box.valueChanged.connect(self._box_edited)
        self.valign.activated.connect(lambda _i: self._with_zone(lambda n: state.set_zone(n, valign=self.valign.currentText())))
        self.text.textChanged.connect(lambda: self._with_zone(lambda n: state.set_zone(n, text=self.text.toPlainText())))
        self.overrides.field_changed.connect(lambda k, v: self._with_zone(lambda n: state.set_zone_style(n, k, v)))
        self.overrides.override_changed.connect(self._override_ticked)

    # ----- actions from the user -----

    def _with_zone(self, action) -> None:
        if self.state.selected is not None:
            action(self.state.selected)

    def _add(self) -> None:
        count = len(self.state.project.zones)
        self.state.add_zone(20.0, 20.0 + 12.0 * count, 80.0, 10.0)

    def _delete(self) -> None:
        self._with_zone(self.state.delete_zone)

    def _row_chosen(self, name: str) -> None:
        self.state.select(name or None)

    def _rename(self) -> None:
        self._with_zone(lambda n: self.state.rename_zone(n, self.name.text()))
        self.refresh_selection()  # snaps back if the new name was refused

    def _box_edited(self, _value: float) -> None:
        self._with_zone(lambda n: self.state.set_zone_box(n, self.x.value(), self.y.value(), self.w.value(), self.h.value()))

    def _override_ticked(self, key: str, on: bool) -> None:
        def action(name: str) -> None:
            if on:  # start from what the zone shows now, so nothing jumps
                self.state.set_zone_style(name, key, self.overrides.value_of(key))
            else:
                self.state.set_zone_style(name, key, None)

        self._with_zone(action)

    # ----- showing the state -----

    def refresh_list(self) -> None:
        names = self.state.zone_names()
        current = [self.list.item(i).text() for i in range(self.list.count())]
        if names != current:
            with blocked(self.list):
                self.list.clear()
                self.list.addItems(names)
        self.refresh_selection()

    def refresh_selection(self) -> None:
        name = self.state.selected
        zone = self.state.zone(name) if name else None
        with blocked(self.list):
            if name and zone:
                items = self.list.findItems(name, Qt.MatchFlag.MatchExactly)
                if items:
                    self.list.setCurrentItem(items[0])
            else:
                self.list.setCurrentRow(-1)
        self.details.setEnabled(zone is not None)
        if zone is None:
            return
        with blocked(self.name, self.x, self.y, self.w, self.h, self.valign, self.text):
            if self.name.text() != zone.name:
                self.name.setText(zone.name)
            self.x.setValue(zone.x_mm)
            self.y.setValue(zone.y_mm)
            self.w.setValue(zone.width_mm)
            self.h.setValue(zone.height_mm)
            self.valign.setCurrentText(zone.valign)
            if self.text.toPlainText() != zone.text:  # do not move the cursor while typing
                self.text.setPlainText(zone.text)
        effective = {**vars(self.state.project.style), **zone.style}
        self.overrides.set_style(effective, set(zone.style))


class EditorPanel(QWidget):
    """The Editor section: Page, Style and Zones tabs."""

    def __init__(self, state: ProjectState):
        super().__init__()
        self.state = state
        self.page_tab, self.style_tab, self.zones_tab = PageTab(state), StyleTab(state), ZonesTab(state)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.page_tab, "Page")
        self.tabs.addTab(self.style_tab, "Style")
        self.tabs.addTab(self.zones_tab, "Zones")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.tabs)
        state.project_loaded.connect(self.refresh_all)
        state.page_changed.connect(self._page_changed)
        state.zones_changed.connect(self.zones_tab.refresh_list)
        state.selection_changed.connect(lambda _name: self.zones_tab.refresh_list())
        self.refresh_all()

    def _page_changed(self) -> None:
        self.page_tab.refresh()
        self.style_tab.refresh()
        self.zones_tab.refresh_selection()  # zone rows show the project style they inherit

    def refresh_all(self) -> None:
        self.page_tab.refresh()
        self.style_tab.refresh()
        self.zones_tab.refresh_list()

    def show_zone_text(self) -> None:
        """Switch to the Zones tab and put the cursor in the text box."""
        self.tabs.setCurrentWidget(self.zones_tab)
        self.zones_tab.text.setFocus()
