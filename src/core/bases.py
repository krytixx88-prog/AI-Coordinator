"""The application's databases: can they be opened, and their daily copies.

Nothing is ever deleted except copies made here. A damaged file is set aside, never overwritten.
"""
from __future__ import annotations

import os
import re
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path

NEWEST = {'coordinator.db': 4, 'missions.db': 5, 'catalogue.db': 3}      # structures this version knows
DAYS, WEEKS = 7, 4          # copies kept: the seven latest days, then one for each of four older weeks
DAMAGED, NEWER, BUSY, REFUSED = 'abimee', 'recente', 'occupee', 'inaccessible'


def folder(data_dir):
    return Path(data_dir) / 'sauvegardes'


def copies(data_dir, name):
    """[(day, path)] of the copies of one database, latest first."""
    stem = re.compile(re.escape(Path(name).stem) + r'-(\d{4}-\d\d-\d\d)\.db')
    try:
        found = [(m[1], path) for path in folder(data_dir).iterdir() if (m := stem.fullmatch(path.name))]
    except OSError:
        return []
    return sorted(found, reverse=True)


def sound(path):
    """Full check, on a connection that changes nothing."""
    with closing(sqlite3.connect(f'{Path(path).resolve().as_uri()}?mode=ro', uri=True, timeout=5)) as db:
        return db.execute('PRAGMA quick_check(1)').fetchone()[0] == 'ok'


def problem(path, data_dir, *, role=None):
    """(kind, technical cause) of what keeps this database from being used, or None."""
    path = Path(path)
    known = NEWEST.get(role or path.name)
    if known is None:
        return REFUSED, "type de base non reconnu"
    try:
        if not path.exists() or not path.stat().st_size:
            return (DAMAGED, 'fichier vide ou absent') if copies(data_dir, path.name) else None     # None: first start
        with closing(sqlite3.connect(f'{path.resolve().as_uri()}?mode=rw', uri=True, timeout=5)) as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > known:
                return NEWER, f'structure {version}, connue jusqu’à {known}'
            said = db.execute('PRAGMA quick_check(1)').fetchone()[0]
            return None if said == 'ok' else (DAMAGED, said)
    except sqlite3.OperationalError as exc:
        if 'locked' in str(exc) or 'busy' in str(exc):
            return BUSY, str(exc)
        return (REFUSED, str(exc)) if 'unable to open' in str(exc) or 'disk' in str(exc) else (DAMAGED, str(exc))
    except sqlite3.DatabaseError as exc:
        return DAMAGED, str(exc)
    except OSError as exc:
        return REFUSED, str(exc)


def set_aside(path):
    """Move a damaged database and its working files out of the way; returns where. OSError: nothing was moved."""
    path = Path(path)
    aside = path.with_name(f'{path.name}.abime-{time.strftime("%Y%m%d-%H%M%S")}')
    moved = []
    try:
        for end in ('', '-wal', '-shm'):      # left behind, they would be applied to the copy put in its place
            source = path.with_name(path.name + end)
            if source.exists():
                os.replace(source, aside.with_name(aside.name + end))
                moved.append(end)
    except OSError:
        for end in moved:
            os.replace(aside.with_name(aside.name + end), path.with_name(path.name + end))
        raise
    return aside


def restore(path, copy):
    """Put a copy in place of a damaged database, which is kept beside it."""
    if not sound(copy):
        raise ValueError('Cette sauvegarde est elle-même illisible. Rien n’a été modifié.')
    path = Path(path)
    tmp = path.with_name(path.name + '.reprise.tmp')
    try:
        shutil.copyfile(copy, tmp)
        aside = set_aside(path)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return aside


def _surplus(found):
    """Copies beyond what is kept."""
    week = lambda day: time.strftime('%G-%V', time.strptime(day, '%Y-%m-%d'))
    older = {}
    for day, path in found[DAYS:]:
        older.setdefault(week(day), path)
    kept = {path for _, path in found[:DAYS]} | set(list(older.values())[:WEEKS])
    return [path for _, path in found if path not in kept]


def save(paths, data_dir, day=None):
    """One checked copy a day of each database that changed. An older copy goes only once a new one is proved good."""
    day, place = day or time.strftime('%Y-%m-%d'), folder(data_dir)
    failed = None
    for path in map(Path, paths):
        found = copies(data_dir, path.name)
        if day in dict(found) or not path.is_file() or not path.stat().st_size:
            continue
        tmp = place / f'{path.stem}-{day}.{os.getpid()}.tmp'
        try:
            place.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(place).free < 200_000_000 + 3 * path.stat().st_size:
                raise OSError('pas assez de place sur le disque')
            with closing(sqlite3.connect(f'{path.resolve().as_uri()}?mode=ro', uri=True, timeout=5)) as source, \
                    closing(sqlite3.connect(tmp)) as target:
                source.backup(target)
                target.execute('PRAGMA journal_mode=DELETE')
            if not sound(tmp):
                raise ValueError(f'{path.name} est abîmée')
            if found and tmp.read_bytes() == found[0][1].read_bytes():
                continue            # nothing new: the copies already there are worth more
            os.replace(tmp, place / f'{path.stem}-{day}.db')
            for old in _surplus(copies(data_dir, path.name)):
                old.unlink(missing_ok=True)
        except (OSError, ValueError, sqlite3.Error) as exc:
            failed = failed or f'Sauvegarde automatique de l’historique impossible : {exc}. L’historique en place n’a pas été modifié.'
        finally:
            tmp.unlink(missing_ok=True)
    if failed:
        raise ValueError(failed)
