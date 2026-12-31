"""Atomic byte replacement for edits in an already isolated working directory."""
import json
import os
import stat
import tempfile
from pathlib import Path


def edit_object(text):
    """JSON edit proposals must not silently overwrite a duplicate key."""
    def unique(pairs):
        found = {}
        for key, value in pairs:
            if key in found:
                raise ValueError(f'Clé JSON dupliquée : {key}')
            found[key] = value
        return found

    def invalid_constant(value):
        raise ValueError(f'Constante JSON invalide : {value}')

    raw = text.strip()
    if raw.lower().startswith('```json'):
        lines = raw.splitlines()
        if len(lines) < 3 or lines[0].strip().lower() != '```json' or lines[-1].strip() != '```':
            raise ValueError('Bloc JSON incomplet')
        raw = '\n'.join(lines[1:-1])
    data = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)
    if not isinstance(data, dict):
        raise ValueError('Objet JSON requis')
    return data


def edit_value(data, *aliases, default=None):
    """Accept historical labels but never silently choose between different values."""
    values = [data[k] for k in aliases if k in data]
    if not values:
        return default
    if any(type(v) is not type(values[0]) or v != values[0] for v in values[1:]):
        raise ValueError(f'Champs contradictoires : {", ".join(aliases)}')
    return values[0]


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



def create_bytes(path, data):
    """Publish an entirely staged new file without ever replacing an existing target.

    A hard link is an atomic, exclusive creation on the same filesystem; an unsupported
    filesystem fails closed. The caller owns an isolated workspace.
    """
    path = Path(path)
    if os.path.lexists(path):
        raise TargetChanged("Le fichier à créer existe déjà")
    fd, name = tempfile.mkstemp(prefix=".aic-create-", suffix=".tmp", dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        if temporary.write_bytes(data) != len(data):
            raise OSError("Écriture partielle de la création")
        with temporary.open("r+b") as out:
            os.fsync(out.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError as exc:
            raise TargetChanged("Le fichier à créer existe déjà") from exc
    finally:
        temporary.unlink(missing_ok=True)
