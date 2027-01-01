import sqlite3
import json
from contextlib import contextmanager
from uuid import uuid4

class Store:
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > 4:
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

            if version < 2:
                db.execute("""CREATE TABLE framings(
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    idea TEXT NOT NULL, payload TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                db.execute('PRAGMA user_version=2')

            if version < 3:
                db.execute("""CREATE TABLE framing_decisions(
                    framing_id TEXT PRIMARY KEY REFERENCES framings(id),
                    decision TEXT NOT NULL CHECK(decision IN ('approved','rejected','correction')),
                    actor TEXT NOT NULL, reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                db.execute("""CREATE TABLE framing_missions(
                    framing_id TEXT NOT NULL REFERENCES framings(id),
                    lot_index INTEGER NOT NULL, mission_id TEXT NOT NULL UNIQUE REFERENCES missions(id),
                    PRIMARY KEY(framing_id,lot_index))""")
                db.execute('PRAGMA user_version=3')

            if version < 4:
                db.execute("""CREATE TABLE framing_revisions(
                    child_id TEXT PRIMARY KEY REFERENCES framings(id),
                    parent_id TEXT NOT NULL UNIQUE REFERENCES framings(id))""")
                db.execute('PRAGMA user_version=4')
            db.execute("""CREATE TABLE IF NOT EXISTS framing_finance(
                framing_id TEXT PRIMARY KEY REFERENCES framings(id),
                gratuit TEXT CHECK(gratuit IN ('','preference','exigence')),
                correction_stricte INTEGER NOT NULL DEFAULT 0)""")

    def decide_framing(self, framing_id, decision, actor, reason, answers=None):
        """Record one explicit decision on an immutable draft.

        ``answers`` ({question number: chosen label}) settles the questions, as long as each one follows
        the recommendation the draft was written for.
        """
        if decision not in ('approved', 'rejected', 'correction'):
            raise ValueError('Invalid decision')
        if any(not isinstance(v, str) or not v.strip() for v in (actor, reason)):
            raise ValueError('Actor and reason required')
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM framings WHERE id=?', (framing_id,)).fetchone()
            if row is None:
                raise ValueError('Unknown framing')
            if db.execute('SELECT 1 FROM framing_decisions WHERE framing_id=?', (framing_id,)).fetchone():
                raise ValueError('Framing already decided')
            payload = json.loads(row[0])
            from decisions import as_text, state
            waiting, revise = state(payload, answers)
            if decision == 'approved' and (waiting or revise or payload['missing_sources']
                                           or not payload['acceptance']):
                raise ValueError('Resolve open questions and missing sources; define acceptance')
            if decision == 'approved' and payload['questions']:
                reason += '\n' + as_text(payload, answers)
            db.execute('INSERT INTO framing_decisions(framing_id,decision,actor,reason) VALUES(?,?,?,?)',
                       (framing_id, decision, actor, reason))

    def amend_correction(self, framing_id, reason):
        """Replace a correction request that has not produced a revision yet."""
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError('Reason required')
        from agents import voeu_gratuit
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT reason FROM framing_decisions WHERE framing_id=?', (framing_id,)).fetchone()
            if old and voeu_gratuit(old[0]) == 'exigence':
                db.execute("""INSERT INTO framing_finance(framing_id,correction_stricte) VALUES(?,1)
                    ON CONFLICT(framing_id) DO UPDATE SET correction_stricte=1""", (framing_id,))
            changed = db.execute("""UPDATE framing_decisions SET reason=? WHERE framing_id=?
                AND decision='correction' AND framing_id NOT IN
                (SELECT parent_id FROM framing_revisions)""", (reason, framing_id)).rowcount
            if changed != 1:
                raise ValueError('Correction missing or already revised')

    def create_framing_missions(self, framing_id):
        """Explicitly create pending missions once, preserving the approved draft."""
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("""SELECT f.project_id,f.payload,d.decision FROM framings f
                LEFT JOIN framing_decisions d ON d.framing_id=f.id WHERE f.id=?""",
                (framing_id,)).fetchone()
            if row is None or row[2] != 'approved':
                raise ValueError('Approved framing required')
            existing = db.execute('SELECT mission_id FROM framing_missions WHERE framing_id=? ORDER BY lot_index',
                                  (framing_id,)).fetchall()
            if existing:
                return [r[0] for r in existing]
            project_id, raw, _ = row
            payload = json.loads(raw)
            titles = payload['lots']
            ids = []
            for index, title in enumerate(titles):
                key = str(uuid4())
                db.execute('INSERT INTO missions(id,project_id,title) VALUES(?,?,?)', (key,project_id,title))
                self._event(db,key,None,'pending','framing_approved')
                db.execute('INSERT INTO framing_missions VALUES(?,?,?)', (framing_id,index,key))
                ids.append(key)
            return ids

    FRAMING_FIELDS = (
        'objective', 'sources', 'requirements', 'assumptions', 'exclusions',
        'risks', 'dependencies', 'questions', 'acceptance', 'lots',
        'missing_sources',
    )
    # Produced by advanced coordinators; absent from older drafts.
    OPTIONAL_FRAMING_FIELDS = ('proposal', 'critique', 'tools', 'method', 'choices', 'etapes')

    def add_framing(self, project_id, idea, payload, *, parent_id=None, gratuit=None):
        """Persist a draft only; never create or assign a mission."""
        if not isinstance(idea, str) or not idea.strip():
            raise ValueError('Idea required')
        if not isinstance(payload, dict) or (
                set(payload) - set(self.OPTIONAL_FRAMING_FIELDS) != set(self.FRAMING_FIELDS)):
            raise ValueError('Invalid framing fields')
        if not isinstance(payload['objective'], str) or not payload['objective'].strip():
            raise ValueError('Objective required')
        optional = tuple(f for f in self.OPTIONAL_FRAMING_FIELDS if f in payload)
        for field in self.FRAMING_FIELDS[1:] + optional:
            values = payload[field]
            if not isinstance(values, list) or any(
                not isinstance(v, str) or not v.strip() for v in values
            ):
                raise ValueError('Invalid framing field: ' + field)
        key = str(uuid4())
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            if parent_id is not None:
                parent = db.execute("""SELECT f.project_id,d.decision FROM framings f
                    LEFT JOIN framing_decisions d ON d.framing_id=f.id WHERE f.id=?""",
                    (parent_id,)).fetchone()
                if parent != (project_id, 'correction'):
                    raise ValueError('Parent must request correction in the same project')
                if db.execute('SELECT 1 FROM framing_revisions WHERE parent_id=?', (parent_id,)).fetchone():
                    raise ValueError('Parent already revised')
            db.execute('INSERT INTO framings(id,project_id,idea,payload) VALUES(?,?,?,?)',
                       (key, project_id, idea, json.dumps(payload, ensure_ascii=False)))
            if gratuit is not None:
                db.execute('INSERT INTO framing_finance(framing_id,gratuit) VALUES(?,?)', (key, gratuit))
            if parent_id is not None:
                db.execute('INSERT INTO framing_revisions VALUES(?,?)', (key,parent_id))
        return key

    def framing_parents(self, project_id):
        """Read only lineage metadata, not request/response bodies, for accounting."""
        with self.transaction() as db:
            return dict(db.execute("""SELECT f.id,r.parent_id FROM framings f
                LEFT JOIN framing_revisions r ON r.child_id=f.id WHERE f.project_id=?""", (project_id,)))

    def framings(self, project_id):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute(
                """SELECT f.*, g.gratuit, g.correction_stricte, r.parent_id, d.decision, d.actor, d.reason,
                    d.created_at AS decided_at FROM framings f
                    LEFT JOIN framing_finance g ON g.framing_id=f.id
                    LEFT JOIN framing_revisions r ON r.child_id=f.id
                    LEFT JOIN framing_decisions d ON d.framing_id=f.id
                    WHERE f.project_id=? ORDER BY f.rowid""", (project_id,))]
            for row in rows:
                row['payload'] = json.loads(row['payload'])
            return rows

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
