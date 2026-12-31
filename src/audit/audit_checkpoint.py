"""Durable audit checkpoints. No automatic execution or retry."""
import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

if os.name == 'nt':
    import msvcrt
else:
    import fcntl


class CheckpointLock:
    """Exclusive inter-process lock for one checkpoint.

    A sidecar ``<checkpoint>.lock`` file is locked with ``msvcrt.locking`` on
    Windows and ``flock`` elsewhere. The operating system releases the lock
    when the process ends, even after an interruption or a brutal kill, so a
    stale lock file never blocks the next runner.
    """

    def __init__(self, path):
        self.path = Path(str(path) + '.lock')
        self._file = None

    def __enter__(self):
        self._file = open(self.path, 'a+b')
        try:
            if self._file.seek(0, 2) == 0:
                self._file.write(b'\0')
                self._file.flush()
            self._file.seek(0)
            if os.name == 'nt':
                msvcrt.locking(self._file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._file.close()
            self._file = None
            raise RuntimeError('Checkpoint is used by another runner') from None
        return self

    def __exit__(self, *exc):
        if self._file is not None:
            try:
                self._file.seek(0)
                if os.name == 'nt':
                    msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
            finally:
                self._file.close()
                self._file = None
        return False


def verrou_checkpoint(path):
    """Context manager protecting one checkpoint against a second runner."""
    return CheckpointLock(path)

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False)

def batch_id(batch):
    return hashlib.sha256(canonical([
        [s.path, s.oid, s.start, s.end, s.digest] for s in batch
    ]).encode('utf-8')).hexdigest()

class AuditCheckpoint:
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS audit_runs (
                id TEXT PRIMARY KEY, manifest TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS audit_results (
                run_id TEXT NOT NULL REFERENCES audit_runs(id),
                batch_id TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(run_id, batch_id))""")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            with db:
                yield db
        finally:
            db.close()

    def register(self, *, revision, project, policy, batch_ids):
        ids = list(batch_ids)
        if len(set(ids)) != len(ids):
            raise ValueError('Duplicate batch identifiers')
        manifest = canonical(dict(revision=revision, project=project,
                                  policy=policy, batches=ids))
        run_id = hashlib.sha256(manifest.encode('utf-8')).hexdigest()
        with self.transaction() as db:
            db.execute('INSERT OR IGNORE INTO audit_runs VALUES (?,?)',
                       (run_id, manifest))
        return run_id

    def _manifest(self, db, run_id):
        row = db.execute('SELECT manifest FROM audit_runs WHERE id=?',
                         (run_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown audit run')
        return json.loads(row[0])

    def save(self, run_id, identifier, result):
        try:
            payload = canonical(result)
        except TypeError:
            raise ValueError('Result is not JSON-serializable') from None
        if len(payload.encode('utf-8')) > 100000:
            raise ValueError('Result exceeds checkpoint budget')
        with self.transaction() as db:
            manifest = self._manifest(db, run_id)
            if identifier not in manifest['batches']:
                raise ValueError('Unknown batch')
            row = db.execute('SELECT payload FROM audit_results WHERE run_id=? AND batch_id=?',
                             (run_id, identifier)).fetchone()
            if row is not None:
                if row[0] != payload:
                    raise ValueError('Completed result is immutable')
                return
            db.execute('INSERT INTO audit_results VALUES (?,?,?)',
                       (run_id, identifier, payload))

    def completed_for(self, *, revision, project, focus, roles):
        """Résultat complet de la même révision et du même périmètre, indépendant de la disponibilité de son IA.
        Aucun lot partiel, révision antérieure ou analyse d'un autre outil ne vaut preuve ici."""
        with self.transaction() as db:
            for run_id, raw in db.execute("SELECT id,manifest FROM audit_runs ORDER BY rowid DESC"):
                manifest = json.loads(raw)
                policy = manifest["policy"]
                if (manifest["revision"] != revision or manifest["project"] != project
                        or policy.get("focus") != focus or policy.get("roles") != sorted(set(roles))):
                    continue
                rows = {key: json.loads(value) for key, value in db.execute(
                    "SELECT batch_id,payload FROM audit_results WHERE run_id=?", (run_id,))}
                if set(rows) == set(manifest["batches"]) and manifest["batches"]:
                    return run_id, manifest, rows
        return None

    def resume(self, run_id):
        with self.transaction() as db:
            manifest = self._manifest(db, run_id)
            results = {key: json.loads(value) for key,value in db.execute(
                'SELECT batch_id,payload FROM audit_results WHERE run_id=?', (run_id,))}
        return manifest, results, tuple(key for key in manifest['batches'] if key not in results)
