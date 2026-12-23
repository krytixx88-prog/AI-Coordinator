import sqlite3
from contextlib import contextmanager
from uuid import uuid4

class Store:
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > 1:
                raise ValueError('Unsupported database schema version')
            db.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, name TEXT NOT NULL, repository TEXT NOT NULL, branch TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), title TEXT NOT NULL, state TEXT NOT NULL DEFAULT \'pending\')')
            if version == 0:
                db.execute("""CREATE TABLE IF NOT EXISTS mission_events(
                    id INTEGER PRIMARY KEY, mission_id TEXT NOT NULL REFERENCES missions(id),
                    previous_state TEXT, new_state TEXT NOT NULL, reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                db.execute("""INSERT INTO mission_events(mission_id,previous_state,new_state,reason)
                    SELECT id,NULL,state,'migration_baseline' FROM missions""")
                db.execute('PRAGMA user_version=1')

    @staticmethod
    def _event(db, mission_id, previous, target, reason):
        db.execute('INSERT INTO mission_events(mission_id,previous_state,new_state,reason) VALUES(?,?,?,?)',
                   (mission_id, previous, target, reason))

    def mission_events(self, mission_id):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(
                'SELECT * FROM mission_events WHERE mission_id=? ORDER BY id', (mission_id,))]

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
            self._event(db, key, None, 'pending', 'created')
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
            self._event(db, mission_id, expected, target, 'transition')

    def recover_interrupted(self, *, workers_stopped=False):
        """Caller must explicitly confirm all previous workers have stopped."""
        if workers_stopped is not True:
            raise ValueError('Confirm previous workers have stopped')
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            rows = db.execute(
                "SELECT id,state FROM missions WHERE state IN ('assigned','running','review','integration')"
            ).fetchall()
            for mission_id, state in rows:
                db.execute("UPDATE missions SET state='suspended' WHERE id=?", (mission_id,))
                self._event(db, mission_id, state, 'suspended', 'interrupted')
            return len(rows)
