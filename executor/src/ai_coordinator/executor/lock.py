"""Verrou exclusif multi-plateforme (Windows msvcrt / POSIX fcntl).

Le verrou est relache automatiquement par le systeme d'exploitation si le
processus est tue brutalement, ce qui garantit une reprise sure apres crash.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import IO, Any

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class LockError(RuntimeError):
    """Levee lorsqu'une autre instance detient deja le verrou."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lock_nonblocking(fh: IO[bytes]) -> None:
    if os.name == "nt":
        fh.seek(0)
        # msvcrt.locking exige au moins 1 octet disponible dans le fichier.
        if fh.seek(0, os.SEEK_END) == 0:
            fh.write(b" ")
            fh.flush()
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise LockError("Verrou deja actif.") from exc
    else:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LockError("Verrou deja actif.") from exc


def _unlock(fh: IO[bytes]) -> None:
    if os.name == "nt":
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
    else:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass


class ExecutorLock:
    """Context manager garantissant l'absence d'executions concurrentes."""

    def __init__(self, lock_path: Path) -> None:
        self.lock_path = Path(lock_path)
        self._fh: IO[bytes] | None = None

    def acquire(self) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        # Ouvre sans tronquer pour ne pas ecraser les metadonnees du detenteur courant.
        fh = open(self.lock_path, "a+b")
        try:
            _lock_nonblocking(fh)
        except LockError:
            fh.close()
            raise
        except Exception:
            fh.close()
            raise

        self._fh = fh
        meta = {"pid": os.getpid(), "acquired_at": _utc_now_iso()}
        raw = json.dumps(meta, sort_keys=True).encode("utf-8")
        fh.seek(0)
        fh.truncate(0)
        fh.write(raw)
        fh.flush()
        try:
            os.fsync(fh.fileno())
        except OSError:
            pass

    def release(self) -> None:
        if self._fh is None:
            return
        fh = self._fh
        self._fh = None
        try:
            fh.seek(0)
            fh.truncate(0)
            fh.flush()
        except OSError:
            pass
        try:
            _unlock(fh)
        finally:
            fh.close()

    def __enter__(self) -> ExecutorLock:
        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


def read_lock_info(lock_path: Path) -> dict[str, Any] | None:
    """Lit les metadonnees du verrou sans bloquer ni modifier le fichier."""
    path = Path(lock_path)
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            return None
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def is_locked(lock_path: Path) -> bool:
    """Teste de maniere non destructive si un autre processus detient le verrou."""
    path = Path(lock_path)
    if not path.exists():
        return False
    try:
        fh = open(path, "a+b")
    except OSError:
        return True
    try:
        _lock_nonblocking(fh)
    except LockError:
        return True
    else:
        _unlock(fh)
        return False
    finally:
        fh.close()
