"""Local telemetry: what really happened, kept small, read by plain rules and never sent anywhere.

Missions, steps, calls and messages are already recorded in ``missions.db``: they are read from there,
not copied. The journal adds only what no database holds: starts, pages, slow or failed background
actions, frozen interface, agents that change state, unexpected errors. No request, answer, code or
project name is written. A report is made for a mission that shows an anomaly, without any AI.

    python src/core/telemetrie.py <data folder> [mission id]
"""
import difflib
import json
import os
import queue
import re
import sqlite3
import statistics
import sys
import threading
import time
import traceback
from copy import deepcopy
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

# Exécution directe depuis les sources, sans dépendre d'un .pth installé.
if __name__ == '__main__' and not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ai_coordinator_paths import activate
    activate()

from ai_coordinator.executor.report import redact_secrets

FILE_BYTES, FILES, WAITING, REPORTS = 1_000_000, 3, 500, 20
HOME = re.compile(re.escape(str(Path.home())).replace(r'\\', r'[\\/]+'), re.I)
OUTSIDE_S, SILENT_S, FEW = 60, 600, 3
ENOUGH = 10      # calls of one kind before its figures mean something
_journal = None


def clean(value):
    """Short text without secret, address or personal folder."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    text = HOME.sub('~', redact_secrets(str(value)))
    return re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+', '<adresse>', text)[:300]


class Journal:
    """Bounded lines written by one background thread; a full queue drops, it never waits."""

    def __init__(self, folder):
        self.path = Path(folder) / 'journal.jsonl'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lost, self._queue = 0, queue.Queue(WAITING)
        self._thread = threading.Thread(target=self._write, name='telemetrie', daemon=True)
        self._thread.start()

    def note(self, kind, **facts):
        try:
            self._queue.put_nowait({'at': round(time.time(), 2), 'type': kind, **facts})
        except queue.Full:
            self.lost += 1

    def close(self):
        try:
            self._queue.put(None, timeout=1)
            self._thread.join(2)
        except queue.Full:
            pass

    def _write(self):
        while (row := self._queue.get()) is not None:
            try:
                if self.lost:
                    row['perdus'], self.lost = self.lost, 0
                line = json.dumps({k: clean(v) for k, v in row.items()}, ensure_ascii=False)
                if self.path.is_file() and self.path.stat().st_size > FILE_BYTES:
                    for n in range(FILES - 1, 0, -1):
                        old = self.path.with_suffix(f'.{n - 1}.jsonl') if n > 1 else self.path
                        if old.is_file():
                            os.replace(old, self.path.with_suffix(f'.{n}.jsonl'))
                with self.path.open('a', encoding='utf-8') as out:
                    out.write(line + '\n')
            except Exception:
                pass   # telemetry must never disturb the application


def start(folder, version):
    """Begin the journal of this session and record unexpected errors with their place in the code."""
    global _journal
    _journal = Journal(folder)
    note('demarrage', version=version, systeme=sys.platform)
    before, before_thread = sys.excepthook, threading.excepthook

    def crash(kind, value, trace):
        place = traceback.extract_tb(trace)[-1:] if trace else []
        note('erreur', nom=kind.__name__, message=value,
             lieu=' '.join(f'{Path(p.filename).name}:{p.lineno} {p.name}' for p in place))

    def seen(kind, value, trace):
        crash(kind, value, trace)
        before(kind, value, trace)

    def seen_thread(args):
        crash(args.exc_type, args.exc_value, args.exc_traceback)
        before_thread(args)
    sys.excepthook, threading.excepthook = seen, seen_thread


def note(kind, **facts):
    if _journal is not None:
        _journal.note(kind, **facts)


def stop():
    global _journal
    if _journal is not None:
        note('arret')
        _journal.close()
        _journal = None


def journal(folder):
    rows, path = [], Path(folder) / 'journal.jsonl'
    for file in [*(path.with_suffix(f'.{n}.jsonl') for n in range(FILES - 1, 0, -1)), path]:
        try:
            lines = file.read_text(encoding='utf-8').splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue   # line cut by a brutal stop
    return rows


# ------------------------------------------------------------------ reading the missions

def _rows(db, query, *values):
    return [dict(r) for r in db.execute(query, values)]


def _open(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    return db


def _load(db, run_id):
    run = _rows(db, 'SELECT * FROM runs WHERE id=?', run_id)[0]
    return (
        run,
        _rows(db, 'SELECT * FROM steps WHERE run_id=? ORDER BY id', run_id),
        _rows(db, 'SELECT * FROM calls WHERE run_id=? ORDER BY id', run_id),
        _rows(db, 'SELECT * FROM events WHERE run_id=? ORDER BY id', run_id),
    )


def version_at(rows, when):
    return next((r.get('version') for r in reversed(rows) if r['type'] == 'demarrage' and r['at'] <= when), None)


def outside(run, steps, now):
    """Working time that belonged to no step: the user saw a mission without any activity."""
    active = run['active_s'] + (now - run['running_since'] if run['running_since'] else 0)
    known = sum(s['duration_s'] + (now - s['running_since'] if s['running_since'] else 0) for s in steps if s['kind'] != 'framing')
    return max(0.0, active - known)


def anomalies(run, steps, calls, events, usual, session, now=None):
    """[(code, blocking, what is established, how to reproduce or check)] from recorded facts only."""
    now, found = now or time.time(), []
    add = lambda *row: found.append(dict(zip(('code', 'bloquant', 'constat', 'verifier'), row)))
    lost = outside(run, steps, now)
    if lost > OUTSIDE_S:
        add('travail_hors_etape', run['state'] in ('suspended', 'failed'),
            f'{lost:.0f} s de travail n’appartiennent à aucune étape : l’écran n’a montré ni étape active ni activité.',
            'Rejouer la même version du projet et comparer le temps de travail de la mission à la somme de ses étapes.')
    if run['state'] == 'suspended' and not run.get('waiting') and not run['resume_at']:
        add('suspendue_sans_reprise', True, 'Suspendue sans reprise automatique prévue. Message : ' + clean(run['message']),
            'Lire les derniers événements : la cause est-elle dite, et une action est-elle proposée ?')
    if run['state'] == 'running':
        for s in steps:
            quiet = now - (s.get('seen_at') or s['running_since'] or now)
            if s['state'] == 'running' and quiet > SILENT_S:
                add('silence', True, f'Étape {s["kind"]} sans signe de vie depuis {quiet:.0f} s.', 'Vérifier que le programme de l’agent tourne encore.')
    failed = [c for c in calls if c['outcome'] != 'ok']
    if failed:
        kinds = sorted({f'{c["agent"]} : {c["outcome"]}' for c in failed})
        add('appels_echoues', False, f'{len(failed)} appel(s) sur {len(calls)} sans résultat utile ({", ".join(kinds)}), '
            f'{sum(c["duration_s"] for c in failed):.0f} s perdues.', 'Rejouer l’étape avec le même agent et la même taille de contexte.')
    if run['corrections'] >= 2:
        add('corrections_repetees', False, f'{run["corrections"]} corrections pour une mission.', 'Comparer les défauts relevés à chaque contrôle.')
    for s in steps:
        past = usual.get(s['kind'], [])
        if len(past) >= 5 and s['duration_s'] > 120 and s['duration_s'] > 3 * statistics.median(past):
            add('etape_lente', False, f'Étape {s["kind"]} : {s["duration_s"]:.0f} s, contre {statistics.median(past):.0f} s d’habitude.',
                'Mesurer de nouveau sur le même PC et dans le même mode d’alimentation.')
    for kind, code in (('erreur', 'erreur_inattendue'), ('interface_lente', 'interface_figee')):
        rows = [r for r in session if r['type'] == kind]
        if rows:
            last = rows[-1]
            add(code, kind == 'erreur', f'{len(rows)} fois pendant la mission. Dernière : ' + ', '.join(
                f'{k} {v}' for k, v in last.items() if k not in ('at', 'type')), 'Refaire la même action sur le même écran.')
    return found


def costs(steps, calls, framing):
    """[{etape, duree_s, part, appels, jetons_lus, jetons_produits}] : where time and tokens went; None when an agent did not say."""
    kinds, rows, by_id = {}, [], {s['id']: s['kind'] for s in steps}
    for s in steps:
        kinds[s['kind']] = kinds.get(s['kind'], 0.0) + s['duration_s']
    spent = {}
    for c in calls:
        spent.setdefault(by_id.get(c['step_id'], '?'), []).append(c)
    spent['framing'] = framing or spent.get('framing', [])
    total = sum(kinds.values())
    add = lambda values: None if any(v is None for v in values) else sum(values)
    for kind, seconds in kinds.items():
        mine = spent.get(kind, [])
        rows.append({'etape': kind, 'duree_s': round(seconds, 1), 'part': round(100 * seconds / total) if total else 0, 'appels': len(mine),
                     # An older version did not record framing calls: unknown, never zero.
                     **{name: None if kind == 'framing' and not mine else add([c.get(column) for c in mine])
                        for name, column in (('jetons_lus', 'tokens_in'), ('jetons_produits', 'tokens_out'))}})
    return rows


def _framing(db, run):
    try:
        return _rows(db, 'SELECT * FROM framing_calls WHERE framing_id=? ORDER BY id', run['framing_id'])
    except sqlite3.Error:
        return []      # base written by an earlier version


def _spent_steps(db, run_id):
    try:
        return _rows(db, 'SELECT * FROM spent_steps WHERE run_id=? ORDER BY id', run_id)
    except sqlite3.Error:
        return []      # base written by an earlier version: euros by mission only


def _framing_lineage(framing_id, parents):
    """Follow only identifiers belonging to the caller's project, without reading any prompts."""
    lineage, seen, cursor = [], set(), framing_id
    while cursor is not None:
        if cursor in seen or (cursor != framing_id and cursor not in parents):
            raise ValueError('Filiation de cadrage invalide pour la consommation.')
        seen.add(cursor)
        lineage.append(cursor)
        cursor = parents.get(cursor)
    return lineage


def _accepted_framing(db, run, steps, calls, parents, seen):
    """Amounts before run creation are not part of runs.spent. Count each draft once."""
    from run_store import measured_number

    own = run['framing_id']
    frame_steps = [s for s in steps if s['kind'] == 'framing']
    lineage = _framing_lineage(own, parents)
    fresh = [fid for fid in lineage if fid not in seen]
    seen.update(fresh)
    linked_calls = [c for c in calls if c['step_id'] in {s['id'] for s in frame_steps}]
    rows_by_fid = {fid: _framing(db, {'framing_id': fid}) for fid in fresh}
    if not frame_steps and not any(rows_by_fid.values()) and not linked_calls:
        return None
    if not fresh and not linked_calls:
        return None
    known, unknown, seconds, records = 0.0, [], 0.0, []
    incomplete = False
    for fid, rows in rows_by_fid.items():
        records.extend(rows)
        if fid == own and frame_steps:
            seconds += sum(s['duration_s'] for s in frame_steps)
        else:
            try:
                authors = _rows(db, 'SELECT duration_s FROM authors WHERE framing_id=?', fid)
            except sqlite3.Error:
                authors = []
            seconds += authors[0]['duration_s'] if authors else sum(r['duration_s'] for r in rows)
        if not rows:
            # An old or local draft can have no call measurement. Do not infer free use.
            incomplete = True
            if 'Cadrage non mesuré' not in unknown:
                unknown.append('Cadrage non mesuré')
        for row in rows:
            amount = row.get('cost')
            if measured_number(amount):
                known += amount
            else:
                name = row.get('agent') or 'Cadrage non mesuré'
                if name not in unknown:
                    unknown.append(name)
    all_calls = [*records, *linked_calls]
    tokens = lambda key: (None if incomplete or not all_calls or any(c.get(key) is None for c in all_calls)
                          else sum(c[key] for c in all_calls))
    return {'etape': 'framing', 'duree_s': seconds, 'appels': len(all_calls),
            'jetons_lus': tokens('tokens_in'), 'jetons_produits': tokens('tokens_out'),
            'euros': known, 'euros_inconnu': bool(unknown), 'unknown_agents': unknown}


def accepted_costs(database, run_ids, *, framing_parents=None):
    """What the accepted missions consumed, by kind of step: {'missions', 'etapes': [{etape, missions, duree_s, appels,
    jetons_lus, jetons_produits, euros, euros_inconnu}], 'euros', 'euros_inconnus'}.

    Which missions are accepted is the caller's decision (proof and agreements live in the application). Free agents
    count like the others: their calls and tokens are recorded, their spending is 0. Tokens an agent did not give stay
    None, never zero. A step's ``euros`` adds the amounts known for it; ``euros_inconnu`` says some are missing: an
    agent that did not give its cost or a mission recorded before euros were kept by step. The known top total
    includes the pre-mission framing calls, including the correction lineage supplied by the caller, once per draft.
    Unattached attempts and the separate rejection journal are not added. A missing mission is left out and counted.
    """
    wanted, kinds, order = list(dict.fromkeys(run_ids)), {}, []
    seen_framings, parents = set(), framing_parents or {}
    add = lambda a, b: None if a is None or b is None else a + b
    euros, unknown, found = 0.0, [], 0
    if not wanted:
        return {'missions': 0, 'absentes': 0, 'etapes': [], 'euros': 0.0, 'euros_inconnus': []}
    with _closing(_open(database)) as db:
        for run_id in wanted:
            runs = _rows(db, 'SELECT * FROM runs WHERE id=?', run_id)
            if not runs:
                continue
            run, found = runs[0], found + 1
            steps = _rows(db, 'SELECT * FROM steps WHERE run_id=? ORDER BY id', run_id)
            calls = _rows(db, 'SELECT * FROM calls WHERE run_id=? ORDER BY id', run_id)
            euros += run['spent'] or 0.0
            unknown += [n for n in (run['spent_unknown'] or '').split(', ') if n and n not in unknown]
            kind_of, paid, answered = {s['id']: s['kind'] for s in steps}, {}, {}
            for s in _spent_steps(db, run_id):
                paid.setdefault(kind_of.get(s['step_id'], '?'), []).append(s['cost'])
            # Each answered call records its amount with its step (Orchestrator._call): known by step, never by mission.
            for c in calls:
                if c['outcome'] == 'ok':
                    kind = kind_of.get(c['step_id'], '?')
                    answered[kind] = answered.get(kind, 0) + 1
            pre = _accepted_framing(db, run, steps, calls, parents, seen_framings)
            if pre is not None:
                euros += pre['euros']  # these calls preceded the creation of the run
                unknown += [n for n in pre['unknown_agents'] if n not in unknown]
            other_steps = [s for s in steps if s['kind'] != 'framing']
            for c in [*([pre] if pre is not None else []), *costs(other_steps, calls, [])]:
                if c['etape'] not in kinds:
                    order.append(c['etape'])
                    kinds[c['etape']] = {'etape': c['etape'], 'missions': 0, 'duree_s': 0.0, 'appels': 0, 'jetons_lus': 0,
                                         'jetons_produits': 0, 'euros': 0.0, 'euros_inconnu': False}
                row = kinds[c['etape']]
                row['missions'] += 1
                row['duree_s'] = round(row['duree_s'] + c['duree_s'], 1)
                row['appels'] += c['appels']
                for name in ('jetons_lus', 'jetons_produits'):
                    row[name] = add(row[name], c[name])
                amounts = paid.get(c['etape'], [])
                row['euros'] += c.get('euros', 0) + sum(a for a in amounts if a is not None)  # round once
                silent = answered.get(c['etape'], 0) > len(amounts)
                row['euros_inconnu'] = row['euros_inconnu'] or c.get('euros_inconnu', False) or None in amounts or silent
    for row in kinds.values():
        row['euros'] = round(row['euros'], 2)
    return {'missions': found, 'absentes': len(wanted) - found, 'etapes': [kinds[k] for k in order],
            'euros': round(euros, 2), 'euros_inconnus': unknown}


def report(folder, run_id, now=None):
    """Everything a developer needs about one mission, without its request, code or answers."""
    folder, now = Path(folder), now or time.time()
    rows = journal(folder / 'telemetrie')
    with _closing(_open(folder / 'missions.db')) as db:
        run, steps, calls, events = _load(db, run_id)
        framing = _framing(db, run)
        usual = {}
        for r in _rows(db, "SELECT kind,duration_s FROM steps WHERE state='completed' AND duration_s>0 AND run_id<>? "
                           'ORDER BY id DESC LIMIT 400', run_id):
            usual.setdefault(r['kind'], []).append(r['duration_s'])
    end = run['finished_at'] or (events[-1]['at'] if events and run['state'] != 'running' else now)
    session = [r for r in rows if run['created_at'] <= r['at'] <= end]
    zero = run['created_at']
    return {
        'format': 1, 'cree_le': datetime.fromtimestamp(now).isoformat(timespec='seconds'),
        'version': version_at(rows, zero), 'version_fin': version_at(rows, end), 'mission': run_id, 'etat': run['state'], 'debut': datetime.fromtimestamp(zero).isoformat(timespec='seconds'),
        'travail_s': round(run['active_s'], 1), 'hors_etape_s': round(outside(run, steps, now), 1),
        'cout': {'constate_eur': run['spent'], 'non_verifiable': run['spent_unknown']},
        'anomalies': anomalies(run, steps, calls, events, usual, session, now),
        'reproduire': {'version_du_projet': run['base_sha'], 'commandes_de_tests': clean(run['commands']),
                       'etapes_prevues': [s['kind'] for s in steps]},
        'etapes': [{'type': s['kind'], 'etat': s['state'], 'duree_s': round(s['duration_s'], 1), 'essais': s['attempts'],
                    'agent': s['agent'], 'modele': s.get('model'), 'raison': clean(s.get('reason'))} for s in steps],
        'couts': costs(steps, calls, framing),
        'appels': [{'a_s': round(c['at'] - zero), 'agent': c['agent'], 'modele': c['model'], 'duree_s': round(c['duration_s'], 1),
                    'caracteres_envoyes': c['sent_chars'], 'jetons_produits': c['tokens_out'], 'jetons_lus': c.get('tokens_in'), 'resultat': c['outcome']} for c in calls],
        'evenements': [{'a_s': round(e['at'] - zero), 'message': _masked(e['message'], steps)} for e in events][-200:],
        'application': session[-200:]}


def _masked(message, steps):
    """Mission messages name the user's own steps: only their number is useful here."""
    for number, s in enumerate(steps, 1):
        if s['kind'] == 'development' and len(s['title']) > 3:
            message = message.replace(s['title'], f'<étape {number}>')
    return clean(message)


class _closing:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self.db

    def __exit__(self, *_):
        self.db.close()


def compare(folder):
    """{version: medians} of ended missions, with a verdict only when both sides have enough of them."""
    folder, groups = Path(folder), {}
    rows = journal(folder / 'telemetrie')
    with _closing(_open(folder / 'missions.db')) as db:
        for run in _rows(db, "SELECT id,created_at FROM runs WHERE state NOT IN ('running') ORDER BY created_at"):
            data, steps, calls, _ = _load(db, run['id'])
            # Calls and tokens cover the same work, framing included; its calls are unknown in an older version, never zero.
            framing, spent = _framing(db, data), costs(steps, calls, _framing(db, data))
            total = lambda name: None if None in (values := [c[name] for c in spent]) else sum(values)
            groups.setdefault(version_at(rows, run['created_at']) or 'antérieure', []).append({
                'travail_s': data['active_s'], 'hors_etape_s': outside(data, steps, time.time()), 'appels': len(calls) + len(framing) if framing or 'framing' not in {s['kind'] for s in steps} else None,
                'appels_echoues': sum(c['outcome'] != 'ok' for c in calls), 'jetons_lus': total('jetons_lus'), 'jetons_produits': total('jetons_produits'), 'livree': data['state'] == 'delivered'})
    out = {v: {'missions': len(g), 'livrees': sum(r['livree'] for r in g),
               **{k: round(statistics.median(known), 1) if (known := [r[k] for r in g if r[k] is not None]) else None
                  for k in ('travail_s', 'hors_etape_s', 'appels', 'appels_echoues', 'jetons_lus', 'jetons_produits')}}
           for v, g in groups.items()}
    names, verdict = list(out), 'Une seule version mesurée : aucune comparaison possible.'
    if len(names) > 1:
        old, new = out[names[-2]], out[names[-1]]
        verdict = (f'Trop peu de missions pour conclure ({old["missions"]} et {new["missions"]}, il en faut {FEW} de chaque côté).'
                   if min(old['missions'], new['missions']) < FEW else
                   ' ; '.join(f'{k} : {old[k]} → {new[k]}' for k in ('hors_etape_s', 'appels_echoues', 'travail_s', 'appels', 'jetons_lus', 'jetons_produits') if None not in (old[k], new[k]))
                   + '. Le temps de travail dépend aussi de la taille des missions.')
    return {'versions': out, 'conclusion': verdict}


def experience(folder):
    """What finished missions teach, from what is already recorded: work by kind and model, causes of corrections.

    Counts only, never a request, a file name or a description. Nothing is concluded below ``ENOUGH``.
    """
    with _closing(_open(Path(folder) / 'missions.db')) as db:
        runs = {r['id']: r for r in _rows(db, "SELECT id,state,corrections,review,head_sha FROM runs WHERE state<>'running'")}
        steps = [s for s in _rows(db, 'SELECT id,run_id,kind,detail FROM steps') if s['run_id'] in runs]
        calls = _rows(db, 'SELECT * FROM calls')
    kinds, works, causes, proven, fixed = {s['id']: s['kind'] for s in steps}, {}, {}, 0, set()
    seen_causes = set()
    for c in calls:
        if c['step_id'] in kinds:
            works.setdefault((kinds[c['step_id']], c['level'], c['agent'], c['model'] or ''), []).append(c)
    rows = []
    for (kind, level, agent, model), mine in sorted(works.items()):
        good = [c for c in mine if c['outcome'] == 'ok']
        known = [c['tokens_out'] for c in good if c['tokens_out'] is not None]
        refused = {}
        for c in mine:
            if c['outcome'] != 'ok':
                refused[c['outcome']] = refused.get(c['outcome'], 0) + 1
        rows.append({'type': kind, 'niveau': level, 'agent': agent, 'modele': model, 'appels': len(mine), 'aboutis': len(good), 'refus': refused,
                     'duree_mediane_s': round(statistics.median(c['duration_s'] for c in good), 1) if good else None,
                     'jetons_produits_median': statistics.median(known) if known else None, 'concluant': len(mine) >= ENOUGH})
    for s in steps:
        run = runs[s['run_id']]
        found = (json.loads(s['detail'] or 'null') or {}).get('defauts', []) if s['kind'] == 'correction' else []
        if not found:       # none, or a mission of an earlier version that did not keep them
            continue
        if run['id'] not in fixed:
            fixed.add(run['id'])
            proven += _proven(run)
        for cause in {_cause(c) for d in found for c in d['constats']}:
            key = (run['id'], cause)
            if key not in seen_causes:
                seen_causes.add(key)
                causes[cause] = causes.get(cause, 0) + 1  # once per mission, even across correction steps
    return {'travaux': rows, 'corrections': {'missions': len(runs), 'corrigees': len(fixed), 'eprouvees': proven, 'causes': causes}}


def _cause(finding):
    """Origin of a defect, from the fixed words the engine writes it with."""
    if finding.startswith('Critère non atteint'):
        return 'critère'
    if re.search(r' échoue\.', finding):
        return 'tests'
    return 'outil' if ' de plus qu’avant la mission' in finding else 'contrôle'


# ------------------------------------------------------------------ what comes back in the missions of one project

LESSONS_READ, LESSONS_FROM, LESSONS_RECENT, LESSONS_SENT = 30, 2, 10, 8
ENDED = ('delivered', 'cancelled')       # finished, as CoordinationService._restes says
# Orchestrator._failures writes « <commande> échoue. Nouveaux échecs : a, b. » (orchestrator.py:3501), kept through
# clip(…, 500) which may cut after a whole word and add « \n[… N caractères non repris] » (orchestrator.py:768).
NEW_FAILURES = 'Nouveaux échecs : '
CAUSES = {'critère': 'Des critères d’acceptation non atteints ont demandé une correction',
          'tests': 'Des tests en échec ont demandé une correction',
          'outil': 'Un outil de contrôle a signalé plus de points qu’avant la mission',
          'contrôle': 'Le contrôle a relevé des défauts à corriger'}
STATES = ('actif', 'retiré', 'ancien', 'observation')
REMOVED = 'lecons_retirees.json'
_removing = threading.Lock()


def _decoded(value):
    """A JSON column as RunStore gives it (decoded), or still as text."""
    return json.loads(value or 'null') if isinstance(value, (str, bytes)) else value


def _proven(run):
    """Delivered and approved on the delivered commit: the rule of ``experience``. A damaged review proves nothing."""
    try:
        review = _decoded(run.get('review')) or {}
    except ValueError:
        return False
    return isinstance(review, dict) and run.get('state') == 'delivered' and review.get('verdict') == 'approved' \
        and bool(run.get('head_sha')) and review.get('commit') == run['head_sha']


def _ended(project_id, runs):
    """Finished missions of this project only, the latest first."""
    mine = [r for r in runs if r.get('project_id') == project_id and r.get('state') in ENDED]
    return sorted(mine, key=lambda r: r.get('finished_at') or r.get('created_at') or 0, reverse=True)


def lessons_key(project_id, runs):
    """What ``lessons`` depends on, read from the missions alone: unchanged, its result can be kept without reading steps."""
    return tuple((r['id'], r['state'], _proven(r)) for r in _ended(project_id, runs))


def _seen(finding):
    """[(genre, value)] a defect sent to correction says, from the fixed words the engine writes it with."""
    cause, out = _cause(finding), []
    if cause == 'tests' and NEW_FAILURES in finding:
        names = finding.split(NEW_FAILURES, 1)[1].split('\n', 1)[0].strip().removesuffix('.')
        out = [('test', n) for n in _names(names)]
    elif cause in ('contrôle', 'outil'):
        file, sep, _ = finding.partition(' : ')    # same rule as CoordinationService._corriges
        if sep and file.strip() and ' ' not in file.strip():
            out = [('fichier', file.strip().replace('\\', '/'))]
    return [('cause', cause), *((genre, clean(value)) for genre, value in out)]


def _names(listed):
    """Whole test names of « a, b[1, 2], c ». The parameters of a pytest id are free text (« [(] », « [[1], 2] »): they
    are over when as many « ] » as « [ » were read, or when another test starts (« file.py:: »). A name left open by a cut
    list (« b[1, ») is dropped."""
    def closed(name):
        return '[' not in name or name.endswith(']') and name.count('[') == name.count(']')

    names = []
    for piece in listed.split(', '):
        if names and not closed(names[-1]) and not re.match(r'[^\s\[\]]+\.py::', piece):
            names[-1] += f', {piece}'
        else:
            names.append(piece)
    names = [n.strip(' ,') for n in names]
    if names and listed.rstrip().endswith(',') and not closed(names[-1]):
        names.pop()
    return [n for n in names if n and ('[' not in n or n.endswith(']'))]


def _plural(n, word):
    return f'{n} {word}{"s" * (n > 1)}'


def _said(genre, value, n, proven):
    where = f' dans {_plural(n, "mission")} ; correction éprouvée dans {proven}, non dans {n - proven}.'
    if genre == 'test':
        return f'Le test {value} a échoué pendant une correction' + where
    if genre == 'fichier':
        return f'Le fichier {value} était visé par un défaut corrigé' + where
    return CAUSES.get(value, f'Cause « {value} »') + where


def lessons(project_id, runs, steps, removed=()):
    """What comes back in the corrections of the last finished missions of one project. No AI, Git or network.

    ``runs`` : missions as RunStore.runs gives them (those of another project are ignored); ``steps`` : {run id: its steps};
    ``removed`` : keys the user no longer wants sent. Only test names, file names and causes are kept, never a request or a
    description. Seen in one mission it is an « observation »; from two it is « actif », « ancien » when none of its missions
    is among the last ``LESSONS_RECENT``, « retiré » when removed. At most ``LESSONS_SENT`` are active: the others are left out.
    Returns {'lecons', 'missions' read, 'illisibles': correction steps whose defects could not be read}."""
    return lessons_chosen(lesson_findings(project_id, runs, steps), removed)


def lesson_findings(project_id, runs, steps):
    """The whole reading of ``lessons``, before any removal: {'lignes', 'missions', 'illisibles'}. It depends only on the
    finished missions (``lessons_key``) and their steps: a removal or a return does not need it again."""
    ended, damaged, seen = _ended(project_id, runs)[:LESSONS_READ], 0, {}
    recent = {r['id'] for r in ended[:LESSONS_RECENT]}
    for run in ended:                     # the latest first: the first occurrence is the last one
        found = set()
        for step in steps.get(run['id']) or []:
            if step.get('kind') != 'correction':
                continue
            try:
                detail = _decoded(step.get('detail')) or {}
                given = [d['constats'] for d in detail.get('defauts') or []]   # none in an earlier version
                said = [c for some in given if isinstance(some, list) for c in some]
                if not all(isinstance(some, list) for some in given) or not all(isinstance(c, str) for c in said):
                    raise TypeError
            except (ValueError, TypeError, KeyError, AttributeError):
                damaged += 1      # told, never taken for « nothing came back »
                continue
            found.update(pair for c in said for pair in _seen(c))
        for pair in found:
            mine = seen.setdefault(pair, {'runs': [], 'derniere': run.get('finished_at') or run.get('created_at'), 'eprouvees': 0})
            mine['runs'].append(run['id'])
            mine['eprouvees'] += _proven(run)
    rows = []
    for (genre, value), mine in seen.items():
        key, n = f'{genre}:{value}', len(mine['runs'])
        state = 'observation' if n < LESSONS_FROM else 'actif' if recent & set(mine['runs']) else 'ancien'
        when = mine['derniere']
        rows.append({'cle': key, 'genre': genre, 'valeur': value, 'texte': _said(genre, value, n, mine['eprouvees']),
                     'missions': n, 'provenance': [i[:8] for i in mine['runs']], 'derniere': when,
                     'derniere_le': datetime.fromtimestamp(when).date().isoformat() if when else None,
                     'eprouvees': mine['eprouvees'], 'non_eprouvees': n - mine['eprouvees'], 'etat': state})
    return {'lignes': rows, 'missions': len(ended), 'illisibles': damaged}


def lessons_chosen(found, removed=()):
    """The removals applied to what ``lesson_findings`` read, without reading anything again: « retiré » when removed, at
    most ``LESSONS_SENT`` active. ``found`` is never modified, so it can be kept while the missions do not change."""
    removed = set(removed)
    rows = [dict(r, etat='retiré') if r['etat'] != 'observation' and r['cle'] in removed else dict(r)
            for r in found['lignes']]
    rows.sort(key=lambda r: (STATES.index(r['etat']), -r['missions'], -(r['derniere'] or 0), r['cle']))
    kept, active = [], 0
    for r in rows:
        active += r['etat'] == 'actif'
        if r['etat'] != 'actif' or active <= LESSONS_SENT:
            kept.append(r)
    return {'lecons': kept, 'missions': found['missions'], 'illisibles': found['illisibles']}


# ------------------------------------------------------------------ gaps in one mission

def _words(value):
    return ' '.join(value.split()) if isinstance(value, str) else ''


def _gap_id(genre, value):
    # Display text may be shortened or redacted. Never merge two different findings in the same file.
    shown = clean(value)
    if shown != value or genre in ('fichier', 'constat'):
        shown = f'{shown.split(" : ", 1)[0] if genre == "fichier" else ""}#{sha256(value.encode()).hexdigest()[:20]}'
    return f'{genre}:{shown}'


def gaps_key(run, steps, events=()):
    """Only inputs to the register. No raw test output, elapsed times or unrelated journal entries."""
    from orchestrator import check_facts, tool_cause

    damaged = 0

    def read(value, default):
        nonlocal damaged
        try:
            data = _decoded(value)
            if isinstance(data, type(default)):
                return data
            if data is not None:
                damaged += 1
        except ValueError:
            damaged += 1
        return default

    corrections, checks, stop = [], [], ''
    for step in steps:
        if not isinstance(step, dict):
            damaged += 1
        elif step.get('kind') == 'correction':
            detail = read(step.get('detail'), {})
            corrections.extend(read(detail.get('defauts'), []))
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get('message'), str):
            damaged += 1
            continue
        message = event.get('message')
        if message.startswith('Arrêt des corrections : '):
            stop = clean(message)
    tests = read(run.get('tests'), {})
    tool_run = None
    if tests and 'results' not in tests:
        damaged += 1
    for result in read(tests.get('results'), []):
        try:
            if not _words(result.get('command')) or not _words(result.get('status')) or (
                    'argv' in result and (not isinstance(result['argv'], list) or not all(_words(w) for w in result['argv']))):
                raise ValueError
            if (result.get('tool') and result['status'] == 'failed' and result.get('nature') in (None, '', 'a_etablir')
                    and 'nouveaux' not in result and 'deja_avant' not in result):
                if tool_run is None:
                    tool_run = {'baseline': read(run.get('baseline'), []), 'tools': read(run.get('tools'), {})}
                result = dict(result, nature=tool_cause(tool_run, result)[0])
            checks.append(check_facts(result))
        except (AttributeError, KeyError, TypeError, ValueError):
            damaged += 1
    review = read(run.get('review'), {})
    data = {'id': run.get('id'), 'head': _words(run.get('head_sha')), 'controls': read(run.get('controls'), []),
            'review': {k: review[k] for k in ('verdict', 'commit', 'issues', 'criteria') if k in review},
            'tests': checks, 'commit': _words(tests.get('commit')),
            'corrections': corrections, 'stop': stop, 'damaged': damaged}
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


def requirement_gaps(project_id, covered, items, runs, inconsistencies):
    """Project part of the register, replayed from the approved attachments and the current proof reader.

    One owner per statement, even with several objectives. An omission belongs to the project's takeover,
    never to whichever mission happened to run last. Only a proved trace can mark a requirement corrected.
    """
    import method

    rows = {}
    damaged = int(covered is None) + int(inconsistencies is None)
    by_id = {i['id']: i for i in items}
    missions = {r['framing_id']: r['id'] for r in runs if r.get('project_id') == project_id}

    def record(genre, key, value, cause, action, criteria, links=(), state='ouvert', reason='', proof=None):
        ident = genre + ':' + sha256(json.dumps([project_id, key], ensure_ascii=False).encode()).hexdigest()[:24]
        elements = list(dict.fromkeys(link['element'] for link in links))
        owners = [link for link in links if link.get('cadrage') in missions and link.get('engagement')]
        owner = min(owners, key=lambda link: link.get('conformite') == 'conforme', default=None)
        priorities, seen = [], set()
        for element in elements:
            item = by_id.get(element)
            while item and item['id'] not in seen and item.get('priority') is None and not item.get('priority_text'):
                seen.add(item['id'])
                item = by_id.get(item.get('parent'))
            if item and item.get('priority') is not None:
                priorities.append(item['priority'])
        priority = min(priorities, default=None)
        dependencies = [d for link in links for d in link.get('dependances', ())]
        if genre == 'exigence':
            if priority is None:
                priority = method.priorite_de(value)
            dependencies.extend(method.dependances_de(value))
        rows[ident] = {'id': ident, 'genre': genre, 'valeur': clean(value), 'cause': cause, 'etat': state,
                       'raison': clean(reason), 'preuve': proof, 'prise_en_charge': action,
                       'mission': missions[owner['cadrage']] if owner else None, 'elements': elements,
                       'objectifs': list(dict.fromkeys(link['objectif'] for link in links if link.get('objectif'))),
                       'priorite': priority, 'dependances': list(dict.fromkeys(dependencies)),
                       'criteres': list(dict.fromkeys(clean(c) for c in criteria))}
        return rows[ident]

    traces, missing = {}, set()
    for phase in (covered or {}).values():
        traces.update(phase['traces'])
        missing.update(phase.get('sources_indisponibles', ()))
    # A missing document cannot erase an approved statement, even on the first reading after a restart.
    for item in items:
        for d in item.get('enonces', ()):
            if d['cle'] not in traces:
                traces[d['cle']] = d | {'document': 'indisponible', 'restants': [d['texte']]}
    disputed = {issue['element'] for issue in inconsistencies or ()}
    for key, trace in traces.items():
        document, links = trace['document'], trace.get('liens', [])
        if document == 'exclue' and not trace.get('contradiction'):
            continue
        reason = next((link['raison'] for link in links if link.get('raison')), '')
        criteria = trace['restants'] or [trace['texte']]
        state, proof = 'ouvert', None
        if document == 'indisponible':
            cause, action, state = 'source indisponible', 'documentation', 'inconnu'
            criteria = ['Retrouver la source ou justifier son évolution par une décision validée.']
        elif trace.get('contradiction'):
            cause, action = 'décision à vérifier', 'reprise'
            criteria = ['Rapprocher les versions et confirmer la décision applicable.']
        elif trace.get('decision', {}).get('attente'):
            cause, action, state = 'exigence différée', 'reprise', 'inconnu'
            reason = trace['decision']['attente']
        elif not links or any(link['element'] not in by_id or link.get('etat') == 'retiré' for link in links):
            cause, action = 'rattachement manquant', 'reprise'
            criteria = ['Valider le rattachement ou une exclusion motivée.']
        elif any(link['element'] in disputed for link in links):
            cause, action, state = 'référentiel incohérent', 'vérification', 'inconnu'
        elif trace['conformite'] == 'conforme' and not trace['restants'] and inconsistencies is not None and all(
                link.get('conformite') == 'conforme' and link.get('preuves') and (link.get('verifications') or link.get('ecarts_leves'))
                for link in links):
            cause, action, state = 'exigence vérifiée', 'vérification', 'corrigé'
            criteria = [c for link in links for c in link['criteres']]
            proof = {'commit': links[0].get('rapprochement') or links[0]['revision'],
                     'source': 'rapprochement' if links[0].get('rapprochement') else 'vérification et contrôle',
                     'resultat': 'passed', 'provenance': [p for link in links for c in link['preuves'] for p in c['provenance']]}
        elif trace['conformite'] == 'non conforme':
            cause, action = 'critère non satisfait', 'correction'
        else:
            cause, action, state = 'preuve insuffisante', 'vérification', 'inconnu'
        row = record('exigence', key, trace['texte'], cause, action, criteria, links, state, reason, proof)
        row['cle'] = key
        row['source'] = clean(trace['source'])
        row['criteres_mission'] = list(dict.fromkeys(
            c for link in links if link.get('mission') == row['mission'] and link.get('engagement')
            for c in link.get('criteres', ()) if not link.get('partage') or key in c or c.casefold() == trace['texte'].casefold()
        )) if action in ('correction', 'vérification') else []
    for source in sorted(missing):
        # A diagnostic may start with the changing revision of an unreadable document.
        key = re.sub(r'^[0-9a-f]{40,64}:', '', source)
        record('source', key, source, 'source indisponible', 'documentation',
               ['Rétablir la lecture de la source et vérifier ses exigences.'], state='inconnu')
    for issue in inconsistencies or ():
        element = issue['element']
        links = [method.rattachement(by_id[element], by_id)] if element in by_id else []
        key = [element, issue['type'], issue['detail']]
        if issue['type'] in ('source_absente', 'source_en_attente'):
            key = [element, 'source', issue['detail'].partition(' »')[0]]
        record('référentiel', key, issue['detail'], issue['type'], issue['action'],
               ['Vérifier la cohérence du référentiel avec le dépôt et les livraisons.'], links)
    return {'ecarts': list(rows.values()), 'illisibles': damaged}


def gaps(run, steps, events=(), *, stalled=None, requirements=None):
    """One RunStore mission. A control proves a report, never a successful execution. No external action.

    The historical stop and the current advice of Orchestrator.stalled are separate: only the journal proves a stop.
    """
    key = gaps_key(run, steps, events)
    found = deepcopy(_gaps(key))
    attempts = found.pop('tentatives')
    controls, verdict = found.pop('controles'), found.pop('verdict')
    if stalled and controls:
        found['stagnation_controle'] = stalled({'controls': controls, 'review': {'verdict': verdict}})
    if requirements is not None:
        found['illisibles'] += requirements['illisibles']
        points = {p['id']: p for p in found['ecarts'] if p['genre'] == 'critère'}
        for row in requirements['ecarts']:
            if not row['mission'] or row['mission'] != run.get('id'):
                continue
            row = deepcopy(row)
            if row['id'] in attempts:
                row['corrections'] = attempts[row['id']]
            # Only the existing chain of real corrections can establish stagnation, never repeated readings.
            for criterion in row.get('criteres_mission', ()):
                point = points.get(_gap_id('critère', _words(criterion).casefold()))
                if point and point['etat'] == 'stagnant' and row['etat'] != 'corrigé' and (
                        [a['avant'] for a in row.get('corrections', [])[-2:]] == point['versions'][:-1]):
                    row.update(etat='stagnant', versions=point['versions'], cause='critère non satisfait',
                               prise_en_charge='correction')
                    break
            if found['illisibles'] and row['etat'] == 'corrigé':
                row.update(etat='inconnu', preuve=None, cause='preuve insuffisante', raison='Lecture incomplète.')
            found['ecarts'].append(row)
        if requirements['illisibles']:
            # While a register is locked, keep at least the links already saved with this mission.
            known = {row['id'] for row in requirements['ecarts']}
            for ident, fixes in attempts.items():
                if ident not in known:
                    found['ecarts'].append({'id': ident, 'genre': 'exigence', 'valeur': ident, 'mission': run['id'],
                                            'etat': 'inconnu', 'cause': 'registre indisponible', 'preuve': None,
                                            'raison': 'Rattachement à relire.', 'prise_en_charge': 'reprise',
                                            'priorite': None, 'dependances': [], 'corrections': fixes,
                                            'criteres': ['Relire le registre et les preuves.'], 'criteres_mission': []})
    return found


def _check_points(result):
    """One cause per named failure, even in a command mixing old and new failures."""
    from orchestrator import nature

    command, status, kind = result['command'], result['status'], result['nature']
    if not _words(command) or not _words(status) or kind not in (
            'reussi', 'non_execute', 'code', 'environnement', 'anterieur', 'a_etablir'):
        raise ValueError
    for field in ('failed', 'nouveaux', 'deja_avant', 'instables', 'non_verifies', 'origine_non_verifiee', 'passes'):
        names = result.get(field, [])
        if not isinstance(names, list) or not all(_words(n) for n in names):
            raise ValueError
    if status == 'passed' and any(result.get(k) for k in ('failed', 'nouveaux', 'deja_avant', 'instables', 'non_verifies', 'origine_non_verifiee')):
        raise ValueError
    if kind == 'non_execute':
        yield 'commande', command, kind, 'inconnu'
    elif status == 'passed' and kind == 'reussi':
        yield 'commande', command, kind, 'corrigé'
        for name in result.get('passes', []):
            yield 'test', name.replace('\\', '/'), kind, 'corrigé'
    elif status == 'failed' and kind != 'reussi':
        groups = {k: set(result.get(k, [])) for k in ('nouveaux', 'deja_avant', 'instables', 'non_verifies', 'origine_non_verifiee')}
        names = set(result.get('failed', [])).union(*groups.values())
        if not names or result.get('tool'):
            yield 'commande', command, kind, 'ouvert'
            return
        for name in sorted(names):
            one = {k: [name] if name in group else [] for k, group in groups.items()}
            cause = nature({**result, **one, 'failed': [name]})
            yield 'test', name.replace('\\', '/'), cause, 'ouvert'
    else:
        raise ValueError


@lru_cache(maxsize=8)
def _gaps(key):
    data = json.loads(key)
    head, review, damaged = data['head'], data['review'], data['damaged']
    history, controls, corrections, links = {}, {}, {}, {}
    remarks, control_remarks = {}, {}

    def record(commit, genre, value, cause, state, source, reason='', diagnostic=''):
        ident = _gap_id(genre, value)
        if not commit:
            if state == 'corrigé':
                return
            state, reason = 'inconnu', 'Version non enregistrée.'
        outcome = ('passed' if state == 'corrigé' else 'failed') if genre in ('commande', 'test') else 'signalé'
        proof = {'commit': commit, 'source': clean(source), 'resultat': outcome} if commit and state != 'inconnu' else None
        if proof and diagnostic:
            proof['empreinte'] = diagnostic
        item = {'id': ident, 'genre': genre, 'valeur': clean(value), 'cause': cause, 'etat': state,
                'preuve': proof, 'raison': reason}
        points = history.setdefault(ident, {})
        previous = points.get(commit)
        if previous and previous['etat'] == 'ouvert' and state != 'ouvert' and genre in ('commande', 'test'):
            return      # a passing or incomplete retry cannot erase a failure of the same version
        points[commit] = item

    def finding(commit, text, file='', origin=''):
        if not _words(text):
            raise ValueError
        if not file and ' échoue.' in text and ' : ' not in text.partition(' échoue.')[0]:
            # Earlier corrections retain only a clipped request. Never infer a pass from the next list.
            names = [name for genre, name in _seen(text) if genre == 'test']
            for name in names or [text.partition(' échoue.')[0]]:
                record(commit, 'test' if names else 'commande', name.replace('\\', '/') if names else name,
                       'tests', 'inconnu', '', 'Résultat détaillé absent.')
            return
        text = _words(text)
        if file:
            text = f'{file} : {text}'
        if text.startswith('Critère non atteint : '):
            record(commit, 'critère', text.split(' : ', 1)[1].casefold(), 'critère', 'ouvert', 'contrôle')
        else:
            path, sep, description = text.partition(' : ')
            value = path.replace('\\', '/') + sep + description
            cause = origin or ('contrôle' if sep else _cause(text))
            genre = 'fichier' if sep else 'constat'
            record(commit, genre, value, clean(cause), 'ouvert', 'contrôle')
            if origin or cause not in ('outil', 'tests'):
                ident = _gap_id(genre, value)
                remarks[ident] = (genre, value)
                return ident

    def checks(commit, results):
        nonlocal damaged
        if not isinstance(results, list):
            damaged += 1
            return
        for result in results:
            try:
                errors = result.get('empreintes', {})
                if not isinstance(errors, dict) or not all(isinstance(s, str) for s in errors.values()):
                    raise ValueError
                for genre, value, cause, state in _check_points(result):
                    record(commit, genre, value, cause, state, result['command'],
                           'Vérification non exécutée ou incomplète.' if state == 'inconnu' else '', errors.get(value))
            except (AttributeError, KeyError, TypeError, ValueError):
                damaged += 1

    for correction in data['corrections']:
        try:
            number = correction['correction']
            if type(number) is not int or number < 1 or not isinstance(correction['constats'], list):
                raise ValueError
            if number in corrections and corrections[number] != correction:
                corrections[number] = None
                raise ValueError
            corrections[number] = correction
        except (KeyError, TypeError, ValueError):
            damaged += 1
    for number, correction in sorted(corrections.items()):
        if not correction:
            continue
        before, after = _words(correction.get('avant')), _words(correction.get('apres'))
        files = correction.get('fichiers', [])
        if before and after and before != after and isinstance(files, list) and all(_words(f) for f in files):
            links[after] = (before, number, set(files))
        elif 'avant' in correction or 'apres' in correction:
            damaged += 1
        for text in correction['constats']:
            try:
                finding(before, text)
            except ValueError:
                damaged += 1
        checks(before, correction.get('resultats', []))

    for control in data['controls']:
        if not isinstance(control, dict) or not isinstance(control.get('constats'), list):
            damaged += 1
            continue
        commit, valid = _words(control.get('commit')), True
        current_remarks = []
        for item in control['constats']:
            if not isinstance(item, dict) or not _words(item.get('description')):
                damaged += 1
                valid = False
                continue
            ident = finding(commit, item['description'], _words(item.get('file')), _words(item.get('nature')))
            if ident:
                current_remarks.append(ident)
            valid = valid and bool(_words(item.get('severity')))
        if commit and valid:
            controls[commit] = dict(control, agent=control.get('agent', ''))
            control_remarks[commit] = current_remarks
    commit = _words(review.get('commit'))
    for field in ('issues', 'criteria'):
        items = review.get(field, [])
        if not isinstance(items, list):
            damaged += 1
            continue
        for item in items:
            try:
                if field == 'issues':
                    finding(commit, item['description'], _words(item.get('file')), _words(item.get('nature')))
                    continue
                value = _words(item['criterion']).casefold()
                if not value:
                    raise ValueError
                if item['status'] == 'unmet':
                    finding(commit, 'Critère non atteint : ' + value)
                elif item['status'] != 'met' or not _words(item.get('evidence')) or _gap_id('critère', value) in history:
                    cause = 'environnement' if item.get('hors_enceinte') else 'critère'
                    reason = 'À vérifier hors de l’enceinte.' if item.get('hors_enceinte') else 'Aucune preuve d’exécution pour ce critère.'
                    record(commit, 'critère', value, cause, 'inconnu', '', reason)
            except (AttributeError, KeyError, TypeError, ValueError):
                damaged += 1
    checks(data['commit'], data['tests'])

    rows, returned, reversed_points = [], [], []
    # Follow real corrections back from the current revision, never the number of repeated reviews or retries.
    chain = [head]
    while chain[-1] in links:
        before, number, _ = links[chain[-1]]
        if before in chain or len(chain) > 1 and number + 1 != links[chain[-2]][1]:
            break
        chain.append(before)
    latest = chain[:3][::-1]
    attempts = {}
    for after in reversed(chain[:-1]):
        before, number, _ = links[after]
        ids = corrections[number].get('exigences', [])
        if not isinstance(ids, list) or not all(isinstance(i, str) and re.fullmatch(r'exigence:[a-f0-9]{24}', i) for i in ids):
            damaged += 1
            continue
        for ident in dict.fromkeys(ids):
            attempts.setdefault(ident, []).append({'correction': number, 'avant': before, 'apres': after})
    for ident, points in sorted(history.items()):
        defects = [p for p in points.values() if p['etat'] != 'corrigé']
        if not defects:
            continue
        row = dict(points.get(head) or defects[-1])
        rows.append(row)
        if head not in points:
            row.update(etat='inconnu', preuve=None, raison='Aucune vérification sur la version courante.')
            if head in controls and ident in remarks and any(points):
                genre, value = remarks[ident]
                path, description = value.split(' : ', 1) if genre == 'fichier' else ('', value)
                for other in control_remarks[head]:
                    other_genre, other_value = remarks[other]
                    if other_genre != genre:
                        continue
                    other_path, other_description = other_value.split(' : ', 1) if genre == 'fichier' else ('', other_value)
                    if path == other_path and difflib.SequenceMatcher(None, other_description, description).ratio() > .8:
                        row.update(etat='ouvert', preuve=history[other][head]['preuve'], raison='Remarque proche reprise par le contrôle courant.')
                        break
                else:
                    row.update(etat='levé', raison=f'Remarque non reprise par le contrôle de la version {head}.')
            continue
        if row['etat'] == 'corrigé':
            row['cause'] = defects[-1]['cause']
        states = [points.get(c, {}).get('etat') for c in latest]
        if row['etat'] == 'ouvert' and row['cause'] == 'code':
            if states == ['ouvert', 'corrigé', 'ouvert'] and points[latest[0]]['cause'] == 'code':
                returned.append(ident)
            fixed = None
            for version in chain[1:]:
                point = points.get(version, {})
                if point.get('etat') == 'corrigé':
                    fixed = version
                elif fixed and point.get('cause') == 'code' and point.get('etat') == 'ouvert':
                    row.update(etat='revenu', versions=[version, fixed, head])
                    break
        if states == ['corrigé', 'ouvert', 'corrigé'] and points[latest[1]]['cause'] == 'code':
            reversed_points.append(ident)
        if states == ['ouvert'] * 3 and (row['cause'] == 'code' or row['genre'] in ('critère', 'fichier', 'constat')):
            if len({(points[c]['cause'], points[c]['preuve']['source'], points[c]['preuve'].get('empreinte')) for c in latest}) == 1:
                row.update(etat='stagnant', versions=latest)
    contradictions = []
    if returned and reversed_points:
        _, previous, earlier = links[latest[1]]
        _, last, files = links[head]
        if files & earlier:
            contradictions.append({'corrections': [previous, last], 'fichiers': sorted(map(clean, files & earlier)),
                                   'revenus': returned, 'corriges': reversed_points})
    return {'ecarts': rows, 'contradictions': contradictions, 'illisibles': damaged, 'arret': data['stop'], 'tentatives': attempts,
            'controles': list(controls.values()) if commit == head and head in controls else [],
            'verdict': review.get('verdict'), 'stagnation_controle': ''}


# ------------------------------------------------------------------ the work of a pending mission already in the project

PROOFS = {'baseline': 'tests avant modification', 'tests': 'vérification', 'controle': 'contrôle'}
VALID, STALE, UNVERIFIABLE = 'valable', 'périmée', 'non vérifiable'
CONTRADICTORY = 'Preuves contradictoires.'
SETTLED = ('corrigé', 'levé')       # proven, or set apart by the current control: nothing to reconcile
# Options that take a value, and selections that run only a part of what is named, as orchestrator._uncovered reads them.
OPTION_VALUES = ('-k', '-m', '-p', '-c', '-n', '-o', '-W', '--deselect', '--ignore')
SELECTIONS = ('-k', '-m', '--lf', '--last-failed', '--deselect', '--collect-only', '--co', '--collectonly')
SHORT_VALUES = 'pcnoWr'     # short pytest options whose value may be attached to them in the same word
TEST_FILE = re.compile(r'(?<![\w./-])(?:[\w.-]+/)*(?:test_[\w.-]*|[\w.-]*_test)\.py\b')


def preuves(mission, runs):
    """What AI Coordinator recorded in the other missions of the same project, as ``reconcile`` reads it. No Git or base.

    ``runs`` : missions as RunStore gives them (JSON decoded or not). A baseline is measured on ``base_sha``
    (orchestrator.py, _readiness checks out base_sha); a merge (« réunion ») changes base_sha without measuring again and
    leaves ``avant_reunion`` in the review: that baseline is then refused, never read at another version."""
    project = mission.get('project_id')
    if not project:
        return []
    return [p for run in runs if isinstance(run, dict) and run.get('id') != mission.get('id')
            and run.get('project_id') == project for p in _proofs_of(run)]


def _proofs_of(run):
    mission, found = run.get('id') or '', []

    def read(value, kind):
        try:
            data = _decoded(value)
        except ValueError:
            return None, 'Enregistrement illisible.'
        return (data, '') if data is None or isinstance(data, kind) else (None, 'Enregistrement illisible.')

    review, damaged = read(run.get('review'), dict)
    review = review or {}
    baseline, refused = read(run.get('baseline'), list)
    if baseline or refused:
        if not refused and damaged:
            refused = 'Contrôle illisible : la version de la mesure avant modification n’est pas sûre.'
        elif not refused and 'avant_reunion' in review:
            refused = 'Mesure avant modification prise avant une réunion : elle ne correspond plus à base_sha.'
        found.append({'mission': mission, 'type': 'baseline', 'version': _words(run.get('base_sha')),
                      'resultats': baseline or [], 'refus': refused})
    tests, refused = read(run.get('tests'), dict)
    if tests or refused:
        results = (tests or {}).get('results', [])
        if not isinstance(results, list):
            results, refused = [], 'Enregistrement illisible.'
        found.append({'mission': mission, 'type': 'tests', 'version': _words((tests or {}).get('commit')),
                      'resultats': results, 'refus': refused})
    criteria = review.get('criteria', [])
    if criteria or damaged:
        if not isinstance(criteria, list):
            criteria, damaged = [], 'Enregistrement illisible.'
        # A merge (« réunion ») copies the review under the merged commit and keeps in avant_reunion the version the
        # control really read: its criteria prove that version, never the merge. Lost, it is an empty version, refused.
        found.append({'mission': mission, 'type': 'controle',
                      'version': _words(review.get('avant_reunion' if 'avant_reunion' in review else 'commit')),
                      'criteres': criteria, 'refus': damaged})
    return found


def _whole_files(result):
    """Test files a pytest command names whole: never a suite, a selection or a part of a file."""
    from orchestrator import pytest_head

    argv = result.get('argv') or str(result.get('command') or '').split()
    start = pytest_head(argv)
    if start is None:
        return set()
    words = [str(w).replace('\\', '/') for w in argv[len(start):]]
    if any(_selects(w) for w in words):
        return set()
    return {w.removeprefix('./').casefold() for before, w in zip(['', *words], words)
            if not w.startswith('-') and before not in OPTION_VALUES and '::' not in w and w.endswith('.py')}


def _selects(word):
    """A pytest word that runs only a part of what is named: « -k x », « -k=x », and the short forms with their value
    attached or grouped with other flags (« -ksmoke », « -mfast », « -qk »)."""
    from check_scope import PYTEST_STEPWISE_SELECTIONS

    if word.split('=')[0] in (*SELECTIONS, *PYTEST_STEPWISE_SELECTIONS):
        return True
    if word.startswith('-') and not word.startswith('--'):
        for letter in word[1:]:
            if letter in 'km':
                return True
            if letter in SHORT_VALUES:      # what follows is that option's value, not other flags
                return False
    return False


def _same_file(target, name):
    """A file a command ran is the one a criterion names: the same path when the criterion gives a folder, the same name
    in any folder only when it gives none."""
    return target == name or ('/' not in name and target.endswith('/' + name))


def _validity(valable, version, seen):
    if version not in seen:
        try:
            answer = valable(version)
        except (OSError, RuntimeError, ValueError) as exc:
            answer = (UNVERIFIABLE, f'Validité non vérifiable : {clean(str(exc))}')
        if not isinstance(answer, tuple):
            answer = (answer, '')
        state, reason = answer if len(answer) == 2 else (None, '')
        if state not in (VALID, STALE, UNVERIFIABLE) or not isinstance(reason, str):
            state, reason = UNVERIFIABLE, 'Réponse de validité inconnue.'
        seen[version] = state, clean(reason or ('Preuve périmée.' if state == STALE else
                                                'Validité non vérifiable : Git illisible.' if state == UNVERIFIABLE else ''))
    return seen[version]


def reconcile(found, proofs, valable, inacheves=()):
    """Compare the gaps still open in one mission with the proofs of the other missions of its project. Pure: no Git, base,
    AI or command; ``found`` (the result of ``gaps``) and ``proofs`` (``preuves``) are never modified.

    ``inacheves``: titles of the mission's development steps not finished. The register only knows what was verified: a
    part never built is no gap it can hold, so each one stays, and the mission is never resolved while one is left.

    ``valable(version)`` is given by the caller: 'valable', 'périmée' or 'non vérifiable', or (that, reason). An empty
    version is never asked and never valid. A test is lifted by an individual pass (check_facts' ``passes``), a command by
    its executed success, a criterion naming test files by an executed success targeting each of them whole, any other
    criterion by the same criterion met with written evidence by a control. A success and a failure for the same gap are
    both refused. Returns {'resolue', 'leves' (with 'provenance'), 'restants' (with 'raison'), 'refusees', 'illisibles'}."""
    from orchestrator import asks_tests_to_pass, check_facts

    refused, seen, passed, failed, files = [], {}, {}, {}, []

    def refuse(where, state, reason, gap=''):
        entry = dict(where, etat=state, raison=reason, **({'ecart': gap} if gap else {}))
        if entry not in refused:
            refused.append(entry)

    for proof in proofs:
        kind = proof.get('type') if isinstance(proof, dict) else None
        if kind not in PROOFS:
            refuse({'mission': '', 'type': '', 'version': ''}, 'illisible', 'Preuve illisible.')
            continue
        where = {'mission': proof.get('mission') or '', 'type': PROOFS[kind], 'version': _words(proof.get('version'))}
        if proof.get('refus'):
            refuse(where, 'illisible' if 'illisible' in proof['refus'] else STALE, clean(proof['refus']))
            continue
        if not where['version']:
            refuse(where, STALE, 'Identifiant de version vide.')
            continue
        state, reason = _validity(valable, where['version'], seen)
        if state != VALID:
            refuse(where, state, reason)
            continue
        listed = proof.get('criteres' if kind == 'controle' else 'resultats') or []
        if not isinstance(listed, list):
            refuse(where, 'illisible', 'Enregistrement illisible.')
            continue
        if kind == 'controle':
            for item in listed:
                try:
                    value, status = _words(item['criterion']).casefold(), item['status']
                    if not value:
                        raise ValueError
                except (KeyError, TypeError, ValueError):
                    refuse(where, 'illisible', 'Critère illisible.')
                    continue
                if status == 'met' and _words(item.get('evidence')):
                    passed.setdefault(_gap_id('critère', value), []).append(where)
                elif status == 'unmet':
                    failed.setdefault(_gap_id('critère', value), []).append(where)
            continue
        for result in listed:
            try:
                facts = check_facts(result)
                points = list(_check_points(facts))
                targets = _whole_files(result)
            except (AttributeError, KeyError, TypeError, ValueError):
                refuse(where, 'illisible', 'Résultat illisible.')
                continue
            ran = facts['status'] == 'passed' and facts['nature'] == 'reussi'
            broke = facts['status'] == 'failed' and facts['nature'] != 'non_execute'
            for genre, value, _, outcome in points:
                if outcome != 'inconnu':
                    (passed if outcome == 'corrigé' else failed).setdefault(_gap_id(genre, value), []).append(where)
            if broke and not any(genre == 'commande' for genre, *_ in points):
                failed.setdefault(_gap_id('commande', facts['command']), []).append(where)
            if broke:
                # A failure counts against the file its test is in, whatever the command ran: a single test or a selection
                # fails a file it can never prove. Only when it names no failure does it count against the files it targets.
                names = {n.replace('\\', '/').split('::')[0].removeprefix('./').casefold()
                         for k in ('failed', 'nouveaux', 'deja_avant', 'instables') for n in facts.get(k, [])}
                targets = names or targets
            if ran or broke:
                files.extend((target, ran, where) for target in sorted(targets))

    def unique(wheres):
        return [w for i, w in enumerate(wheres) if w not in wheres[:i]]

    lifted, left = [], []
    for row in found.get('ecarts') or []:
        if row.get('etat') in SETTLED:
            continue
        ident, genre, ok, ko, reason = row['id'], row['genre'], [], [], ''
        # Only a criterion asking tests to pass is proven by commands; one that names a test for another purpose (to add
        # it, to change it) needs the same criterion met by a control, like any other criterion.
        named = sorted(set(TEST_FILE.findall(row['valeur'].replace('\\', '/').casefold()))) if (
            genre == 'critère' and asks_tests_to_pass(row['valeur'])) else []
        if named:
            missing = []
            for name in named:
                mine = [(good, w) for target, good, w in files if _same_file(target, name)]
                ok += [w for good, w in mine if good]
                ko += [w for good, w in mine if not good]
                if not any(good for good, _ in mine):
                    missing.append(name)
            ko += failed.get(ident, [])     # a valid control noting this very criterion unmet is a failure too
            reason = 'Fichiers de test sans commande réussie sur une version valable : ' + ', '.join(missing) + '.' if missing else ''
        elif genre in ('test', 'commande', 'critère'):
            ok, ko = passed.get(ident, []), failed.get(ident, [])
            if not ok:
                reason = {'test': 'Aucun succès individuel de ce test prouvé sur une version valable.',
                          'commande': 'Aucune exécution réussie de cette commande sur une version valable.',
                          'critère': 'Aucun contrôle d’une version valable ne note ce critère tenu avec une preuve écrite.'}[genre]
        else:
            reason = 'Remarque de contrôle : aucune preuve locale ne la lève.'
        ok, ko = unique(ok), unique(ko)
        if ok and ko:
            for where in ok + ko:
                refuse(where, 'contradictoire', CONTRADICTORY, ident)
            reason = CONTRADICTORY
        elif ko:
            reason += ' Échec constaté sur une version valable.'
        if reason:
            left.append(dict(deepcopy(row), raison=reason, raison_registre=row.get('raison', ''), echecs=deepcopy(ko)))
        else:
            lifted.append(dict(deepcopy(row), provenance=deepcopy(ok)))
    for n, title in enumerate(inacheves):
        left.append({'id': f'étape:{n}', 'genre': 'étape', 'valeur': clean(str(title)) or 'Étape de réalisation',
                     'etat': 'ouvert', 'cause': 'inachevé', 'preuve': None, 'raison_registre': '', 'echecs': [],
                     'raison': 'Étape de réalisation inachevée : le travail présent dans le projet n’est que partiel.'})
    damaged = found.get('illisibles') or 0
    return {'resolue': not left and not damaged, 'leves': lifted, 'restants': left, 'refusees': refused,
            'illisibles': damaged}


def _read_removed(path):
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict) or not all(isinstance(v, list) and all(isinstance(k, str) for k in v) for v in data.values()):
        # Never taken for « nothing removed »: a removed lesson would be sent again without anyone knowing.
        raise ValueError(f'{path.name} est illisible : les constats retirés ne sont pas connus et rien n’a été modifié.')
    return data


def removed_lessons(folder, project_id):
    """Keys of the lessons the user no longer wants sent for this project. Raises OSError or ValueError when unreadable."""
    return set(_read_removed(Path(folder) / 'telemetrie' / REMOVED).get(project_id, []))


def set_lesson_removed(folder, project_id, key, removed=True):
    """Remove a lesson (``removed``) or send it again; kept apart from missions.db, which is never written. Returns the
    keys removed for this project. Repeating the same action changes nothing."""
    if not isinstance(project_id, str) or not project_id or not isinstance(key, str) or ':' not in key:
        raise ValueError('Constat inconnu : rien n’a été enregistré.')
    path = Path(folder) / 'telemetrie' / REMOVED
    with _removing:
        data = _read_removed(path)       # unreadable: refused, the other projects' choices are not overwritten
        keys = set(data.get(project_id, []))
        wanted = keys | {key} if removed else keys - {key}
        if wanted != keys:
            if wanted:
                data[project_id] = sorted(wanted)
            else:
                data.pop(project_id, None)
            _replace(path, json.dumps(data, ensure_ascii=False, indent=1))
        return wanted


def _replace(path, text, tries=5):
    """Whole file or nothing, even if the PC stops while writing; a file briefly held by another program is waited for."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
    try:
        with temporary.open('w', encoding='utf-8') as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        for attempt in range(tries):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                if attempt == tries - 1:
                    raise
                time.sleep(0.1)
    finally:
        temporary.unlink(missing_ok=True)


def markdown(data, versions):
    lines = [f'# Diagnostic de la mission {data["mission"][:8]}', '',
             f'Créé le {data["cree_le"]} par AI Coordinator {data["version"] or "(version non enregistrée)"}. État : {data["etat"]}. '
             'Faits enregistrés sur ce PC, analysés sans IA et jamais transmis.', '', '## Anomalies']
    lines += [f'- **{a["code"]}**{" (bloquant)" if a["bloquant"] else ""} : {a["constat"]}\n  - À vérifier : {a["verifier"]}'
              for a in data['anomalies']] or ['- Aucune.']
    lines += ['', '## Reproduire', *(f'- {k} : {v}' for k, v in data['reproduire'].items()), '', '## Étapes']
    lines += [f'- {s["type"]} : {s["etat"]}, {s["duree_s"]} s' + (f', {s["agent"]} {s["modele"] or ""}' if s['agent'] else '') for s in data['etapes']]
    said = lambda n: 'non communiqué' if n is None else f'{n}'
    lines += ['', '## Temps et jetons par étape', '| Étape | Durée | Part | Appels | Jetons lus | Jetons produits |', '|---|---|---|---|---|---|']
    lines += [f'| {c["etape"]} | {c["duree_s"]} s | {c["part"]} % | {c["appels"]} | {said(c["jetons_lus"])} | {said(c["jetons_produits"])} |' for c in data['couts']]
    lines += ['', '## Événements', *(f'- +{e["a_s"]} s : {e["message"]}' for e in data['evenements'])]
    return '\n'.join([*lines, '', '## Entre versions', versions['conclusion'], '', 'Détail complet dans le fichier JSON du même nom.', ''])


def write(folder, run_id, now=None):
    """Write the two files of a report and keep only the latest ones."""
    data, place = report(folder, run_id, now), Path(folder) / 'telemetrie' / 'rapports'
    place.mkdir(parents=True, exist_ok=True)
    data['versions'], data['experience'] = compare(folder), experience(folder)
    path = place / f'mission-{run_id[:8]}.md'
    path.with_suffix('.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    path.write_text(markdown(data, data['versions']), encoding='utf-8')
    for old in sorted(place.glob('mission-*.md'), key=lambda p: p.stat().st_mtime, reverse=True)[REPORTS:]:
        old.with_suffix('.json').unlink(missing_ok=True)
        old.unlink()
    return path


def review(folder):
    """Reports for missions that stopped with an anomaly since the last look. Cheap: only their state is read."""
    folder = Path(folder)
    memory = folder / 'telemetrie' / 'vues.json'
    try:
        seen = json.loads(memory.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        seen = {}
    with _closing(_open(folder / 'missions.db')) as db:
        now = {r['id']: f'{r["state"]} {r["resumes"]} {r["active_s"]:.0f}' for r in _rows(
            db, "SELECT id,state,resumes,active_s FROM runs WHERE state<>'running' ORDER BY created_at DESC LIMIT 30")}
    written = []
    for run_id in (i for i, state in now.items() if seen.get(i) != state):
        if report(folder, run_id)['anomalies']:
            written.append(write(folder, run_id))
    if now != seen:
        memory.parent.mkdir(parents=True, exist_ok=True)
        memory.write_text(json.dumps(now), encoding='utf-8')
    return written


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 2:
        with _closing(_open(Path(sys.argv[1]) / 'missions.db')) as base:
            ident = _rows(base, 'SELECT id FROM runs WHERE id LIKE ?', sys.argv[2] + '%')[0]['id']
        print(json.dumps(report(sys.argv[1], ident), ensure_ascii=False, indent=1))
    else:
        print(json.dumps({**compare(sys.argv[1]), 'experience': experience(sys.argv[1])}, ensure_ascii=False, indent=1))
