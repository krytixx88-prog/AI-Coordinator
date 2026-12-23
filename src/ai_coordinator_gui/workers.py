"""Execution asynchrone en arriere-plan pour ne jamais bloquer le thread UI Qt."""

from __future__ import annotations

import threading
from typing import Callable, Any

from PySide6.QtCore import QObject, Signal, Slot


class TaskWorker(QObject):
    """Execute une fonction metier bloquante dans un QThread dedie."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[[], Any]) -> None:
        super().__init__()
        self._fn = fn

    @Slot()
    def run(self) -> None:
        try:
            result = self._fn()
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.finished.emit(result)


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
