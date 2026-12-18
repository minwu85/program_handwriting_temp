"""Renders the page on a background thread so the window never freezes.

A change calls ``request()``. After a short quiet moment one worker renders the
newest project. If more changes arrive meanwhile, one more render follows. If a
render fails, the last good page stays and ``failed`` carries the message.
"""

from copy import deepcopy

from PIL import Image
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal
from PySide6.QtGui import QImage

from handwriting_sim.core.compose import render_project
from handwriting_sim.core.project import Project


def pil_to_qimage(image: Image.Image) -> QImage:
    """Copy a Pillow image into a QImage that owns its pixels."""
    rgb = image.convert("RGB")
    data = rgb.tobytes()
    return QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888).copy()


class _Signals(QObject):
    done = Signal(object, object, object)  # QImage, overflowing zone names, {zone: characters the font cannot draw}
    failed = Signal(str)


class _Job(QRunnable):
    def __init__(self, project: Project, signals: _Signals):
        super().__init__()
        self.project, self.signals = project, signals

    def run(self) -> None:
        try:
            result = render_project(self.project)
            self.signals.done.emit(pil_to_qimage(result.page), result.overflow, result.missing)
        except (ValueError, OSError) as problem:  # includes FileNotFoundError
            self.signals.failed.emit(str(problem))
        except Exception as problem:  # never let a worker die silently
            self.signals.failed.emit(f"Unexpected error: {problem!r}")


class RenderManager(QObject):
    rendered = Signal(object, object)  # QImage, overflow names
    missing_found = Signal(object)  # {zone: characters its font cannot draw}; sent just before `rendered`
    failed = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self, delay_ms: int = 300):
        super().__init__()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._signals = _Signals()
        self._signals.done.connect(self._on_done)
        self._signals.failed.connect(self._on_failed)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(delay_ms)
        self._timer.timeout.connect(self._start)
        self._latest: Project | None = None
        self._running = False
        self.render_count = 0  # how many renders were started (handy for tests)

    @property
    def idle(self) -> bool:
        return not self._running and not self._timer.isActive()

    def request(self, project: Project) -> None:
        """Ask for a render of ``project`` (a copy is taken) after the quiet moment."""
        self._latest = deepcopy(project)
        self._timer.start()
        self.busy_changed.emit(True)

    def request_now(self, project: Project) -> None:
        self._latest = deepcopy(project)
        self._timer.stop()
        self._start()

    def _start(self) -> None:
        if self._running or self._latest is None:
            return  # a running render will start the next one when it ends
        project, self._latest = self._latest, None
        self._running = True
        self.render_count += 1
        self._pool.start(_Job(project, self._signals))

    def _finish(self) -> None:
        self._running = False
        if self._latest is not None and not self._timer.isActive():
            self._start()
        elif self.idle:
            self.busy_changed.emit(False)

    def _on_done(self, image, overflow, missing) -> None:
        self.missing_found.emit(missing)
        self.rendered.emit(image, overflow)
        self._finish()

    def _on_failed(self, message: str) -> None:
        self.failed.emit(message)
        self._finish()

    def shutdown(self) -> None:
        self._timer.stop()
        self._latest = None
        self._pool.waitForDone(5000)
