"""Persistent SQLite storage for runs, steps, events, calls and opinions (extracted from orchestrator.py)."""
from contextlib import contextmanager
import json
import math
import re
import sqlite3
import time
from uuid import uuid4

from audit_checkpoint import CheckpointLock
from ai_coordinator.executor.report import redact_secrets

INTEGRATED = ('R?sultat ajout?', 'Int?gr? dans')
MEASURED = {'implementation': 'lot'}
RECOVERED_CLOSED_MESSAGE = "L'application s'est interrompue pendant la mission."


CLOSED = "L'application a été fermée pendant la mission."     # the whole message: recover and resume_due compare it


def tokens_read(usage):
    """Tokens the model read, files and cache included, or None when the agent does not say."""
    parts = [usage.get(k) for k in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'input')]
    return sum(p for p in parts if p) if any(p is not None for p in parts) else None


def measured_number(value):
    """Only a real, nonnegative measurement. Missing is not zero."""
    return (type(value) is int and value >= 0 or
            type(value) is float and math.isfinite(value) and value >= 0)


def framing_level(value):
    """The level chosen at the time, never an inferred catalogue level."""
    return value if type(value) is int and value in (1, 2, 3) else None


def framing_model(value):
    """Reported model identifier, not the configured alias or an instruction."""
    return value if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/@+\-]{0,199}', value) else None


def _framing_values(m):
    usage = m.get('usage')
    usage = usage if isinstance(usage, dict) else {}
    inputs = ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'input')
    invalid_input = any(usage.get(k) is not None and not measured_number(usage[k]) for k in inputs)
    output = usage.get('output_tokens', usage.get('output'))
    return (time.time(), m['agent'], framing_model(m.get('model')) or '', m['duration_s'], m['sent_chars'],
            None if invalid_input else tokens_read(usage), output if measured_number(output) else None,
            m.get('cost') if measured_number(m.get('cost')) else None, framing_level(m.get('level')))


class FramingCallLog(list):
    """A list of measures whose append is recorded before another model call.

    No prompts or responses are stored here. The attempt owns its rows until a
    real framing identifier exists; interruptions leave the rows queryable.
    """
    def __init__(self, store, project_id):
        super().__init__()
        self.store, self.project_id = store, project_id
        self.attempt_id = uuid4().hex
        self._rows_by_identity, self._attached = {}, None

    def append(self, measure):
        if self._attached is not None:
            raise ValueError('Le cadrage est déjà rattaché à ses appels.')
        with self.store.transaction() as db:
            row = db.execute('INSERT INTO framing_calls(framing_id,project_id,attempt_id,at,agent,model,duration_s,'
                             'sent_chars,tokens_in,tokens_out,cost,level) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                             ('', self.project_id, self.attempt_id, *_framing_values(measure))).lastrowid
        super().append(measure)
        self._rows_by_identity[id(measure)] = row

    def mark_rejected(self, measure):
        row = self._rows_by_identity.get(id(measure))
        if row is not None:
            with self.store.transaction() as db:
                db.execute('UPDATE framing_calls SET rejected=1 WHERE id=? AND attempt_id=?', (row, self.attempt_id))

    def attach(self, framing_id):
        if not framing_id or self._attached not in (None, framing_id):
            raise ValueError('Rattachement de cadrage incohérent.')
        with self.store.transaction() as db:
            db.execute("UPDATE framing_calls SET framing_id=? WHERE project_id=? AND attempt_id=? AND framing_id=''",
                       (framing_id, self.project_id, self.attempt_id))
        self._attached = framing_id


class RunStore:

    """Persistent runs, steps, events and opinions, next to the framing store."""



    JSON = ('plan', 'commands', 'baseline', 'tests', 'review', 'detail', 'content', 'tools', 'waiting', 'partial', 'actions', 'controls', 'accepted')



    def __init__(self, path):

        self.path = str(path)

        self.proof_changes = {}     # changes to results, including the output omitted by runs()

        with self.transaction() as db:

            db.execute('BEGIN IMMEDIATE')

            version = db.execute('PRAGMA user_version').fetchone()[0]

            if version > 5:

                raise ValueError('Unsupported run database version')

            db.execute("""CREATE TABLE IF NOT EXISTS runs(

                id TEXT PRIMARY KEY, project_id TEXT NOT NULL, framing_id TEXT NOT NULL UNIQUE,

                title TEXT NOT NULL, root TEXT NOT NULL, state TEXT NOT NULL, message TEXT NOT NULL,

                base_branch TEXT NOT NULL, base_sha TEXT NOT NULL, head_sha TEXT NOT NULL,

                branch TEXT NOT NULL, commands TEXT NOT NULL, plan TEXT, baseline TEXT, tests TEXT,

                review TEXT, corrections INTEGER NOT NULL DEFAULT 0, active_s REAL NOT NULL DEFAULT 0,

                running_since REAL, created_at REAL NOT NULL, finished_at REAL, report TEXT,

                spent REAL NOT NULL DEFAULT 0, spent_unknown TEXT NOT NULL DEFAULT '')""")

            db.execute("""CREATE TABLE IF NOT EXISTS steps(

                id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),

                position INTEGER NOT NULL, kind TEXT NOT NULL, lot INTEGER, title TEXT NOT NULL,

                state TEXT NOT NULL DEFAULT 'pending', agent TEXT NOT NULL DEFAULT '',

                duration_s REAL NOT NULL DEFAULT 0, running_since REAL,

                attempts INTEGER NOT NULL DEFAULT 0, detail TEXT)""")

            db.execute("""CREATE TABLE IF NOT EXISTS events(

                id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),

                at REAL NOT NULL, message TEXT NOT NULL)""")

            db.execute("""CREATE TABLE IF NOT EXISTS opinions(

                id INTEGER PRIMARY KEY, framing_id TEXT NOT NULL, agent TEXT NOT NULL,

                at REAL NOT NULL, content TEXT NOT NULL)""")

            db.execute("""CREATE TABLE IF NOT EXISTS authors(

                framing_id TEXT PRIMARY KEY, agent TEXT NOT NULL, duration_s REAL NOT NULL)""")

            # Older releases insert authors positionally. Keep that table
            # intact so a rollback can still record framing authorship.
            db.execute("""CREATE TABLE IF NOT EXISTS author_metadata(
                framing_id TEXT PRIMARY KEY, agent TEXT NOT NULL, duration_s REAL NOT NULL,
                model TEXT, level INTEGER)""")
            # Even an old binary's identical REPLACE must not retain newer
            # metadata for another acceptance of the same framing id.
            for event in ('INSERT', 'UPDATE'):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS author_metadata_after_{event.lower()}
                    AFTER {event} ON authors BEGIN
                    DELETE FROM author_metadata WHERE framing_id=NEW.framing_id;
                    END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS author_metadata_after_delete
                AFTER DELETE ON authors BEGIN
                DELETE FROM author_metadata WHERE framing_id=OLD.framing_id;
                END""")

            # Added without a new version number: an earlier release simply ignores it.

            db.execute("""CREATE TABLE IF NOT EXISTS framing_calls(

                id INTEGER PRIMARY KEY, framing_id TEXT NOT NULL, at REAL NOT NULL, agent TEXT NOT NULL, model TEXT NOT NULL,

                duration_s REAL NOT NULL, sent_chars INTEGER NOT NULL, tokens_in INTEGER, tokens_out INTEGER)""")

            # Backward-compatible columns on the same ledger. A blank framing_id
            # means that the actual call is saved but the draft is not attached yet.
            framing_columns = {r['name'] for r in db.execute('PRAGMA table_info(framing_calls)')}
            for name, kind in (('project_id', 'TEXT'), ('attempt_id', 'TEXT'), ('cost', 'REAL'),
                               ('rejected', 'INTEGER NOT NULL DEFAULT 0'), ('level', 'INTEGER')):
                if name not in framing_columns:
                    db.execute(f'ALTER TABLE framing_calls ADD COLUMN {name} {kind}')
            db.execute('CREATE INDEX IF NOT EXISTS framing_calls_project ON framing_calls(project_id,framing_id)')

            # Euros of each call, by step: cost NULL when the agent did not give it. runs.spent stays the mission's total.

            db.execute("""CREATE TABLE IF NOT EXISTS spent_steps(

                id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, step_id INTEGER NOT NULL, agent TEXT NOT NULL, cost REAL)""")

            if 'actions' not in {r['name'] for r in db.execute('PRAGMA table_info(steps)')}:

                db.execute('ALTER TABLE steps ADD COLUMN actions TEXT')

            known = {r['name'] for r in db.execute('PRAGMA table_info(runs)')}

            for column in ('controls', 'accepted'):      # every control so far; the reserves the user accepted

                if column not in known:

                    db.execute(f'ALTER TABLE runs ADD COLUMN {column} TEXT')

            if version < 2:

                for column in ("tools TEXT", "resume_at REAL", "auto_resume INTEGER NOT NULL DEFAULT 1",

                               "resumes INTEGER NOT NULL DEFAULT 0", "resumed_at REAL"):

                    db.execute('ALTER TABLE runs ADD COLUMN ' + column)

            if version < 3:

                db.execute('ALTER TABLE runs ADD COLUMN waiting TEXT')

                for column in ("model TEXT NOT NULL DEFAULT ''", "level INTEGER NOT NULL DEFAULT 0",

                               "reason TEXT NOT NULL DEFAULT ''", "partial TEXT"):

                    db.execute('ALTER TABLE steps ADD COLUMN ' + column)

                db.execute("""CREATE TABLE calls(

                    id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),

                    step_id INTEGER NOT NULL, at REAL NOT NULL, agent TEXT NOT NULL, model TEXT NOT NULL,

                    level INTEGER NOT NULL, duration_s REAL NOT NULL, sent_chars INTEGER NOT NULL,

                    tokens_out INTEGER, outcome TEXT NOT NULL)""")

            if version < 4:

                # What the running step is really doing, and when it last gave a sign of life.

                for column in ("activity TEXT NOT NULL DEFAULT ''", 'seen_at REAL'):

                    db.execute('ALTER TABLE steps ADD COLUMN ' + column)

            if version < 5:

                db.execute('ALTER TABLE calls ADD COLUMN tokens_in INTEGER')

                db.execute('PRAGMA user_version=5')

            for table in ('steps', 'events', 'calls'):      # an earlier release simply ignores them

                db.execute(f'CREATE INDEX IF NOT EXISTS {table}_of_run ON {table}(run_id)')

            self._listed = ','.join(self.LISTED.get(r['name'], r['name']) for r in db.execute('PRAGMA table_info(runs)'))



    @contextmanager

    def transaction(self):

        db = sqlite3.connect(self.path, timeout=15)

        db.row_factory = sqlite3.Row

        try:

            db.execute('PRAGMA foreign_keys=ON')

            db.execute('PRAGMA journal_mode=WAL')

            with db:

                yield db

        finally:

            db.close()



    def _rows(self, query, args=()):

        with self.transaction() as db:

            rows = [dict(r) for r in db.execute(query, args)]

        for row in rows:

            for key in self.JSON:

                if row.get(key) is not None:

                    row[key] = json.loads(row[key])

        return rows



    def _update(self, table, key, values, correction=None, outils=None):

        values = {k: json.dumps(v, ensure_ascii=False) if k in self.JSON and v is not None else v

                  for k, v in values.items()}

        with self.transaction() as db:

            if outils is not None:      # read and written in one piece: the interface and the engine both write there

                db.execute('BEGIN IMMEDIATE')

                known = db.execute('SELECT tools FROM runs WHERE id=?', (key,)).fetchone()

                values['tools'] = json.dumps(outils(json.loads(known['tools'] or '{}') if known else {}), ensure_ascii=False)

            db.execute(f"UPDATE {table} SET {','.join(k + '=?' for k in values)} WHERE id=?",

                       (*values.values(), key))

            if correction is not None:

                # Never advance past a correction without its before/after evidence, even after a power cut.

                step_id, detail = correction

                saved = db.execute("UPDATE steps SET detail=? WHERE id=? AND run_id=? AND kind='correction'",

                                   (json.dumps(detail, ensure_ascii=False), step_id, key))

                if saved.rowcount != 1:

                    raise ValueError('Étape de correction introuvable.')



    def run(self, run_id):

        rows = self._rows('SELECT * FROM runs WHERE id=?', (run_id,))

        if not rows:

            raise ValueError('Mission inconnue')

        return rows[0]



    # In a list, a test result keeps its command, status and counts; SQLite leaves its raw text on the disk.

    LISTED = {'baseline': "CASE WHEN baseline IS NOT NULL THEN (SELECT json_group_array(json(json_remove(value,'$.output',"

                          "'$.incident'))) FROM json_each(baseline)) END AS baseline",

              'tests': "json_replace(tests,'$.results',json((SELECT json_group_array(json(json_remove(value,'$.output',"

                       "'$.incident'))) FROM json_each(tests,'$.results')))) AS tests"}



    def runs(self, project_id=None, states=()):

        """Runs, the latest first, without the raw output of their tests: ``run`` reads one of them whole."""

        where, args = [], []

        if project_id is not None:

            where, args = ['project_id=?'], [project_id]

        if states:

            where, args = [*where, f"state IN ({','.join('?' * len(states))})"], [*args, *states]

        return self._rows(f"SELECT {self._listed} FROM runs{' WHERE ' * bool(where)}{' AND '.join(where)} "

                          'ORDER BY created_at DESC', args)



    def joined(self):

        """Identifiers of the runs whose result was joined to its project."""

        said = ' OR '.join(['message GLOB ?'] * len(INTEGRATED))

        return {r['run_id'] for r in self._rows(f'SELECT DISTINCT run_id FROM events WHERE {said}', [s + '*' for s in INTEGRATED])}



    def run_for_framing(self, framing_id):

        rows = self._rows('SELECT * FROM runs WHERE framing_id=?', (framing_id,))

        return rows[0] if rows else None



    def steps(self, run_id):

        return self._rows('SELECT * FROM steps WHERE run_id=? ORDER BY position,id', (run_id,))



    def step(self, step_id):

        return self._rows('SELECT * FROM steps WHERE id=?', (step_id,))[0]



    def events(self, run_id):

        return self._rows('SELECT * FROM events WHERE run_id=? ORDER BY id', (run_id,))



    def event(self, run_id, message):

        with self.transaction() as db:

            db.execute('INSERT INTO events(run_id,at,message) VALUES(?,?,?)',

                       (run_id, time.time(), redact_secrets(str(message))[:2000]))



    def add_call(self, run_id, step_id, agent, model, level, duration_s, sent_chars, tokens_out, outcome, tokens_in=None):

        with self.transaction() as db:

            call = db.execute('INSERT INTO calls(run_id,step_id,at,agent,model,level,duration_s,sent_chars,tokens_out,'

                       'outcome,tokens_in) VALUES(?,?,?,?,?,?,?,?,?,?,?)',

                       (run_id, step_id, time.time(), agent, model, level, duration_s, sent_chars, tokens_out, outcome,

                        tokens_in))

            return call.lastrowid



    def update_run(self, run_id, *, correction=None, outils=None, **values):

        """``outils``: function from the tools recorded now to the new ones. An older copy written back whole would erase
        what somebody else recorded meanwhile, such as an agreement the user just withdrew."""

        self._update('runs', run_id, values, correction, outils)

        if {'tests', 'baseline', 'review', 'controls'} & values.keys():

            self.proof_changes[run_id] = time.monotonic()



    def update_step(self, step_id, **values):

        self._update('steps', step_id, values)



    def create(self, run, steps):

        with self.transaction() as db:

            db.execute('BEGIN IMMEDIATE')

            existing = db.execute('SELECT id FROM runs WHERE framing_id=?', (run['framing_id'],)).fetchone()

            if existing:

                return existing['id']

            if run['state'] == 'queued':

                prior = db.execute("""SELECT id,title FROM runs WHERE project_id=? AND

                    state IN ('running','queued')

                    ORDER BY rowid DESC LIMIT 1""", (run['project_id'],)).fetchone()

                if prior:

                    tools = json.loads(run.get('tools') or '{}')

                    run = {**run, 'tools': json.dumps({**tools, 'apres': prior['id']}, ensure_ascii=False),

                           'message': f'En file : démarrera seule après « {prior["title"]} ».'}

            db.execute(f"INSERT INTO runs({','.join(run)}) VALUES({','.join('?' * len(run))})",

                       tuple(run.values()))

            self._insert_steps(db, run['id'], steps)

        return run['id']



    @staticmethod

    def _insert_steps(db, run_id, steps):

        for step in steps:

            row = {'run_id': run_id, **step}

            db.execute(f"INSERT INTO steps({','.join(row)}) VALUES({','.join('?' * len(row))})",

                       tuple(row.values()))



    def save_plan(self, run_id, plan):

        """Store the plan and refine the development steps, atomically."""

        with self.transaction() as db:

            db.execute('UPDATE runs SET plan=? WHERE id=?',

                       (json.dumps(plan, ensure_ascii=False), run_id))

            for step in plan:

                db.execute("UPDATE steps SET title=?,kind=? WHERE run_id=? AND lot=?",

                           (step['title'], 'development' if step['changes_files'] else 'analysis',

                            run_id, step['lot']))



    def add_spent(self, run_id, agent, cost, step_id=None):

        """``cost`` None: not given by the agent, said by name, never zero. ``step_id``: the step it was spent on."""

        with self.transaction() as db:

            if step_id is not None:

                db.execute('INSERT INTO spent_steps(run_id,step_id,agent,cost) VALUES(?,?,?,?)', (run_id, step_id, agent, cost))

            if cost is not None:

                db.execute('UPDATE runs SET spent=spent+? WHERE id=?', (cost, run_id))

                return

            known = db.execute('SELECT spent_unknown FROM runs WHERE id=?', (run_id,)).fetchone()[0]

            names = [n for n in known.split(', ') if n]

            if agent not in names:

                db.execute('UPDATE runs SET spent_unknown=? WHERE id=?',

                           (', '.join(names + [agent]), run_id))



    def set_author(self, framing_id, agent, duration_s, *, model=None, level=None, metadata_recorded=False):

        with self.transaction() as db:

            db.execute('INSERT OR REPLACE INTO authors(framing_id,agent,duration_s) VALUES(?,?,?)',
                       (framing_id, agent, duration_s))
            if metadata_recorded or model is not None or level is not None:
                db.execute('INSERT INTO author_metadata(framing_id,agent,duration_s,model,level) VALUES(?,?,?,?,?)',
                           (framing_id, agent, duration_s, framing_model(model), framing_level(level)))



    def add_framing_calls(self, framing_id, measures):

        with self.transaction() as db:

            db.executemany('INSERT INTO framing_calls(framing_id,at,agent,model,duration_s,sent_chars,tokens_in,tokens_out,cost,level) '
                           'VALUES(?,?,?,?,?,?,?,?,?,?)', [(framing_id, *_framing_values(m)) for m in measures])

    def begin_framing_calls(self, project_id):
        return FramingCallLog(self, project_id)

    def pending_framing_calls(self, project_id):
        return self._rows("SELECT * FROM framing_calls WHERE project_id=? AND framing_id='' ORDER BY id", (project_id,))

    def pending_framing_costs(self, project_id):
        rows = self.pending_framing_calls(project_id)
        keys = ('duration_s', 'tokens_in', 'tokens_out', 'cost')
        known, unknown = {k: 0 for k in keys}, {k: 0 for k in keys}
        for row in rows:
            for k in keys:
                value = row.get(k)
                if measured_number(value):
                    known[k] += value
                else:
                    unknown[k] += 1
        return {'appels': len(rows), 'rejetes': sum(bool(r['rejected']) for r in rows),
                'connus': known, 'inconnus': unknown}



    def framing_calls(self, framing_id):

        return self._rows('SELECT * FROM framing_calls WHERE framing_id=? ORDER BY id', (framing_id,))



    def author(self, framing_id):

        rows = self._rows('SELECT * FROM authors WHERE framing_id=?', (framing_id,))

        return rows[0] if rows else None



    def framing_authorship(self, framing_id):
        """Read-only projection of final authorship and actual framing calls.

        An old author has no stored model/level. The sole reported model of
        that author's non-rejected calls can be shown as historical evidence,
        never a guessed level or the alias configured today. A new explicit
        unknown is not subsequently filled by an unrelated call.
        """
        with self.transaction() as db:
            author = db.execute('SELECT a.*, m.model, m.level, m.framing_id AS metadata_recorded '
                                'FROM authors a LEFT JOIN author_metadata m ON a.framing_id=m.framing_id '
                                'AND a.agent=m.agent AND a.duration_s=m.duration_s WHERE a.framing_id=?',
                                (framing_id,)).fetchone()
            calls = [dict(row) for row in db.execute('SELECT agent,model,level,rejected FROM framing_calls '
                                                    'WHERE framing_id=? ORDER BY id', (framing_id,))]
        final = None
        if author is not None:
            model = framing_model(author['model'])
            source = 'reported' if model else None
            if not model and not author['metadata_recorded']:
                own = [framing_model(c['model']) for c in calls if c['agent'] == author['agent'] and not c['rejected']]
                if own and None not in own and len(set(own)) == 1:
                    model, source = own[0], 'historical_unique'
            final = {'agent': author['agent'], 'model': model, 'level': framing_level(author['level']),
                     'duration_s': author['duration_s'], 'model_source': source}
        grouped = {}
        for call in calls:
            key = (call['agent'], framing_model(call['model']), framing_level(call['level']))
            item = grouped.setdefault(key, dict(zip(('agent', 'model', 'level'), key)) | {'calls': 0, 'rejected': 0})
            item['calls'] += 1
            item['rejected'] += int(bool(call['rejected']))
        return {'final': final, 'participants': list(grouped.values())}

    def add_opinion(self, framing_id, agent, content):

        with self.transaction() as db:

            db.execute('INSERT INTO opinions(framing_id,agent,at,content) VALUES(?,?,?,?)',

                       (framing_id, agent, time.time(), json.dumps(content, ensure_ascii=False)))



    def opinions(self, framing_id):

        return self._rows('SELECT * FROM opinions WHERE framing_id=? ORDER BY id', (framing_id,))



    def calls(self, run_id):

        return self._rows('SELECT * FROM calls WHERE run_id=? ORDER BY id', (run_id,))



    def durations(self, project_id):

        """Observed durations of this project's completed steps, by kind: another project says nothing about them."""

        result = {}

        for row in self._rows("SELECT s.kind,s.duration_s FROM steps s JOIN runs r ON r.id=s.run_id "

                              "WHERE r.project_id=? AND s.state='completed' AND s.duration_s>0 "

                              "ORDER BY s.id DESC LIMIT 400", (project_id,)):

            result.setdefault(MEASURED.get(row['kind'], row['kind']), []).append(row['duration_s'])

        return result



    def reading(self):

        """{kind of step: tokens read by each useful call}, for the calls whose agent said it, on this PC."""

        found = {}

        for row in self._rows("SELECT s.kind,c.tokens_in FROM calls c JOIN steps s ON s.id=c.step_id "

                              "WHERE c.outcome='ok' AND c.tokens_in IS NOT NULL ORDER BY c.id DESC LIMIT 200"):

            found.setdefault(row['kind'], []).append(row['tokens_in'])

        return found



    def lock(self, run_id):

        return CheckpointLock(f'{self.path}.{run_id[:8]}')



    def recover(self):

        """Suspend runs whose process disappeared; the OS lock proves it is gone."""

        recovered = []

        closed = RECOVERED_CLOSED_MESSAGE

        for run in self.runs():

            state = run['state']

            if state == 'delivered' and not any(s['state'] == 'running' for s in self.steps(run['id'])):

                continue

            if state == 'suspended' and run['message'] not in (closed, CLOSED):

                continue

            if state not in ('running', 'delivered', 'suspended'):  # queued work has not started

                continue

            try:

                with self.lock(run['id']):

                    run = self.run(run['id'])

                    if run['state'] != state:

                        continue

                    if state == 'delivered':

                        self.close_steps(run['id'], 'completed')

                        continue

                    waits = (run.get('tools') or {}).get('apres')

                    if state == 'suspended':

                        if waits and run['message'] in (closed, CLOSED) and not run['active_s'] and not run['resumes']:

                            self.update_run(run['id'], state='queued', message='En file : démarrera seule à son tour.')

                            self.event(run['id'], 'Mission remise dans la file.')

                        continue

                    self.close_steps(run['id'], 'pending')

                    self.update_run(run['id'], state='suspended', running_since=None, message=closed)

                    self.event(run['id'], 'Mission interrompue, prête à reprendre.')

                    recovered.append(run['id'])

            except RuntimeError:

                continue

        return recovered



    def close_steps(self, run_id, state):

        for step in self.steps(run_id):

            if step['state'] == 'running':

                spent = time.time() - (step['running_since'] or time.time())

                self.update_step(step['id'], state=state, running_since=None,

                                 duration_s=step['duration_s'] + spent)
