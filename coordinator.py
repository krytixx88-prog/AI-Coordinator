import sqlite3
from contextlib import contextmanager
from uuid import uuid4

class Store:
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, name TEXT NOT NULL, repository TEXT NOT NULL, branch TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), title TEXT NOT NULL, state TEXT NOT NULL DEFAULT \'pending\')')
    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA journal_mode=WAL')
            with db:
                yield db
        finally:
            db.close()
    def add_project(self, name, repository, branch='developpement'):
        if not all(isinstance(v,str) and v.strip() for v in (name,repository,branch)):
            raise ValueError('Project fields required')
        key = str(uuid4())
        with self.transaction() as db:
            db.execute('INSERT INTO projects VALUES(?,?,?,?)',(key,name,repository,branch))
        return key
    def add_mission(self, project_id, title):
        if not isinstance(title,str) or not title.strip():
            raise ValueError('Title required')
        key = str(uuid4())
        with self.transaction() as db:
            db.execute('INSERT INTO missions(id,project_id,title) VALUES(?,?,?)',(key,project_id,title))
        return key
    def missions(self, project_id):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute('SELECT * FROM missions WHERE project_id=? ORDER BY rowid',(project_id,))]

    TRANSITIONS = {
        'pending': {'assigned', 'cancelled'},
        'assigned': {'running', 'suspended', 'cancelled'},
        'running': {'review', 'blocked', 'suspended', 'cancelled'},
        'review': {'integration', 'correction', 'rejected', 'suspended'},
        'integration': {'completed', 'blocked', 'correction', 'suspended'},
        'correction': {'assigned', 'cancelled'},
        'blocked': {'assigned', 'cancelled'},
        'suspended': {'assigned', 'cancelled'},
        'completed': set(), 'cancelled': set(), 'rejected': set(),
    }

    def transition(self, mission_id, expected, target):
        if target not in self.TRANSITIONS.get(expected, set()):
            raise ValueError('Invalid transition')
        with self.transaction() as db:
            changed = db.execute(
                'UPDATE missions SET state=? WHERE id=? AND state=?',
                (target, mission_id, expected)).rowcount
            if changed != 1:
                raise ValueError('Mission missing or state changed')

    def recover_interrupted(self):
        """Call only after confirming previous workers have stopped."""
        with self.transaction() as db:
            return db.execute(
                "UPDATE missions SET state='suspended' WHERE state IN ('assigned','running','review','integration')"
            ).rowcount
