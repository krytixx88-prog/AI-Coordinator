"""Execution asynchrone en arriere-plan pour ne jamais bloquer le thread UI Qt."""

from __future__ import annotations

import threading
import time
from typing import Callable, Any

from PySide6.QtCore import QEventLoop, QObject, Qt, QThread, QTimer, Signal, Slot


class TaskWorker(QObject):
    """Execute une fonction metier bloquante dans un QThread dedie."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[[], Any]) -> None:
        super().__init__()
        self._fn, self.over = fn, False

    @Slot()
    def run(self) -> None:
        import telemetrie

        began, name = time.monotonic(), getattr(self._fn, "__qualname__", "").replace(".<locals>", "")
        try:
            result = self._fn()
        except Exception as exc:
            telemetrie.note("action_echouee", action=name, erreur=type(exc).__name__, message=str(exc),
                            duree_s=round(time.monotonic() - began, 1))
            self.over = True   # avant le signal : une fermeture au même instant doit le voir
            self.failed.emit(str(exc) or type(exc).__name__)
            return
        if time.monotonic() - began > 2:
            telemetrie.note("action", action=name, duree_s=round(time.monotonic() - began, 1))
        self.over = True
        self.finished.emit(result)


def apart(fn: Callable[[], Any]) -> Any:
    """Resultat de ``fn``, lue hors du fil de l'ecran : la fenetre reste vivante, clics et touches attendent la fin."""
    done: dict[str, Any] = {}

    def work() -> None:
        try:
            done["result"] = fn()
        except BaseException as exc:  # rendue telle quelle a l'appelant
            done["error"] = exc

    thread, loop, watch = threading.Thread(target=work, daemon=True), QEventLoop(), QTimer()
    watch.timeout.connect(lambda: thread.is_alive() or loop.quit())
    thread.start()
    watch.start(10)
    loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
    watch.stop()
    thread.join()
    if "error" in done:
        raise done["error"]
    return done["result"]


class StoppableTaskController:
    """Conserve un threading.Event pour demander un arret propre de l'executeur."""

    def __init__(self) -> None:
        self._event = threading.Event()

    @property
    def event(self) -> threading.Event:
        return self._event

    def reset(self) -> threading.Event:
        self._event = threading.Event()
        return self._event

    def request_stop(self) -> None:
        self._event.set()


class TaskRunner(QObject):
    """Execute une tache a la fois et rend son resultat dans le thread de l'interface.

    Les fonctions de retour sont appelees par des slots de cet objet, qui vit dans le
    thread UI. Connecter directement une fonction Python au signal du worker la ferait
    executer dans le thread secondaire, ce que Qt interdit pour les widgets.
    """

    busy_changed = Signal(bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: QThread | None = None
        self._worker: TaskWorker | None = None
        self._on_done: Callable[[Any], None] | None = None
        self._on_error: Callable[[str], None] | None = None
        self._outcome: tuple[bool, Any] | None = None

    def busy(self) -> bool:
        return self._thread is not None

    def start(self, fn: Callable[[], Any], on_done: Callable[[Any], None],
              on_error: Callable[[str], None]) -> bool:
        if self.busy():
            return False
        self._on_done, self._on_error, self._outcome = on_done, on_error, None
        self._thread = QThread(self)
        self._worker = TaskWorker(fn)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._store_result)
        self._worker.failed.connect(self._store_error)
        self._thread.finished.connect(self._deliver)
        self._thread.start()
        self.busy_changed.emit(True)
        return True

    @Slot(object)
    def _store_result(self, result: object) -> None:
        self._outcome = (True, result)
        if self._thread is not None:
            self._thread.quit()

    @Slot(str)
    def _store_error(self, message: str) -> None:
        self._outcome = (False, message)
        if self._thread is not None:
            self._thread.quit()

    @Slot()
    def _deliver(self) -> None:
        """Le thread est termine : liberer ses objets avant d'appeler l'interface."""
        thread, self._thread, self._worker = self._thread, None, None
        if thread is not None:
            thread.wait()
            thread.deleteLater()
        self.busy_changed.emit(False)
        outcome, self._outcome = self._outcome, None
        if outcome is None:
            return
        callback = self._on_done if outcome[0] else self._on_error
        if callback is not None:
            callback(outcome[1])

    def shutdown(self, timeout_ms: int = 20000) -> bool:
        """Attendre la fin de la tache sans rappeler une interface en fermeture."""
        self._on_done = self._on_error = None
        thread = self._thread
        if thread is None:
            return True
        # Le resultat ne sera plus traite par la boucle d'evenements : quitter directement.
        if self._worker is not None:
            self._worker.finished.connect(thread.quit, Qt.ConnectionType.DirectConnection)
            self._worker.failed.connect(thread.quit, Qt.ConnectionType.DirectConnection)
        if self._outcome is not None or self._worker is not None and self._worker.over:
            thread.quit()
        return bool(thread.wait(timeout_ms))
