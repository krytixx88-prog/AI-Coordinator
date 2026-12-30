"""Atomic byte replacement for edits in an already isolated working directory."""
import os
import stat
import tempfile
from pathlib import Path


class TargetChanged(OSError):
    """The expected bytes are no longer present; never overwrite another edit."""


def replace_bytes(path, expected, data):
    """Stage in the same directory; a failed write cannot truncate the target.

    Recheck the expected bytes immediately before replacing. The caller owns an
    isolated checkout; this is not a cross-process compare-and-swap primitive.
    """
    path = Path(path)
    if path.read_bytes() != expected:
        raise TargetChanged("Fichier modifié pendant la correction")
    mode = stat.S_IMODE(path.stat().st_mode)
    fd, name = tempfile.mkstemp(prefix=".aic-edit-", suffix=".tmp", dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        if temporary.write_bytes(data) != len(data):
            raise OSError("Écriture partielle de la correction")
        with temporary.open("r+b") as out:
            os.fsync(out.fileno())
        os.chmod(temporary, mode)
        if path.read_bytes() != expected:
            raise TargetChanged("Fichier modifié pendant la correction")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
