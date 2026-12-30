"""S4, lecture seule de GitHub Actions et vérification locale isolée du HEAD."""
import hashlib
import json
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

from audit_checkpoint import canonical, verrou_checkpoint
from orchestrator import Stopped, _print, _targeted, choisir_tests, detect_commands, pytest_head, run_commands
from telemetrie import _open

API = 'https://api.github.com/repos/krytixx88-prog/AI-Coordinator/actions/runs'


def read_run(number):
    if not isinstance(number, int) or number <= 0:
        raise ValueError('Identifiant GitHub invalide')
    return _get(f'{API}/{number}')


def _get(url):
    req = Request(url, headers={'Accept': 'application/vnd.github+json',
                                              'Cache-Control': 'no-cache'})
    with urlopen(req, timeout=8) as response:
        return json.load(response)


def latest(sha):
    runs = _get(f'{API}?head_sha={sha}&per_page=30')['workflow_runs']
    return next((r['id'] for r in runs if r['head_sha'] == sha and
                 r['path'] == '.github/workflows/validation.yml' and r['event'] in ('push', 'pull_request')), None)


def decide(run, sha, now, delay):
    if run.get('head_sha') != sha or run.get('path') != '.github/workflows/validation.yml':
        return 'revision_ou_workflow_incompatible'
    status = run['status']
    if status == 'completed':
        return 'github_' + str(run.get('conclusion') or 'inconnu')
    if status not in ('queued', 'pending'):
        return 'github_' + status
    since = datetime.fromisoformat(run.get('run_started_at') or run['created_at'])
    return 'local' if now - since.timestamp() >= delay else 'attente'


def remote_report(number, attempt):
    jobs = _get(f'{API}/{number}/attempts/{attempt}/jobs?per_page=100')
    rows = jobs['jobs']
    names = {j['name'] for j in rows}
    return (len(rows) == jobs['total_count'] and {'plan', 'report'} <= names
            and any(n.startswith('tests (') for n in names)
            and all(j['conclusion'] == 'success' for j in rows)
            and any(step['name'] == 'Merge JUnit reports and verify exact nodeid coverage'
                    and step['conclusion'] == 'success' for j in rows if j['name'] == 'report'
                    for step in j.get('steps', [])))


def idle(home):
    db = home / 'missions.db'
    if not db.exists():
        return True
    with closing(_open(db)) as conn:
        return not conn.execute("SELECT 1 FROM runs WHERE state='running' LIMIT 1").fetchone()


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def guarded(clone, commands, state, home, interval=60):
    # Only the optional local process receives this stop event.
    done, stop = threading.Event(), threading.Event()
    reason = []

    def watch():
        while not done.wait(interval):
            try:
                decision = state() if idle(home) else 'pc_occupe'
            except (OSError, sqlite3.Error, ValueError, KeyError):
                decision = 'etat_indisponible'
            if decision != 'local':
                reason.append(decision)
                stop.set()
                return

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        results = run_commands(clone, [(c, None) for c in commands], stop)
    except Stopped:
        if not reason:
            raise
        results = []
    finally:
        done.set()
        thread.join()
    return results, reason[0] if reason else None


def relay(engine, number, delay, read=read_run, sleep=time.sleep):
    """One invocation follows one run. Never dispatch, retry, cancel or approve it."""
    root, home = engine.RACINE, engine.SORTIE.parent
    sha = engine.git(root, 'rev-parse', 'HEAD')
    if delay < 0:
        raise ValueError('Délai négatif')
    if number == 0:
        number = latest(sha)
        if not number:
            return dict(commit=sha, etat='aucune_validation_correspondante')
    info = dict(commit=sha, run=number)

    def state():
        run = read(number)
        if run.get('id') != number:
            raise ValueError('Exécution inattendue')
        info['attempt'] = run['run_attempt']
        decision = decide(run, sha, time.time(), delay)
        if decision == 'github_success':
            if run.get('event') not in ('push', 'pull_request') or not remote_report(number, info['attempt']):
                return 'github_rapport_non_confirme'
        return decision

    decision = state()
    while decision == 'attente':
        sleep(min(60, max(1, delay)))
        decision = state()
    if decision != 'local':
        return dict(info, etat=decision)
    dest = engine.SORTIE / 'relais-s4'
    dest.mkdir(parents=True, exist_ok=True)
    with verrou_checkpoint(dest / 'pc'):
        if not idle(home):
            return dict(info, etat='pc_occupe')
        with tempfile.TemporaryDirectory(prefix='s4-') as tmp:
            clone = Path(tmp) / 'projet'
            if engine.cloner(root, sha, clone) != sha:
                raise RuntimeError('Révision locale divergente')
            changed = engine.git(clone, 'diff-tree', '--root', '--no-commit-id', '-r',
                                 '--name-only', '-z', sha).strip(chr(0)).split(chr(0))
            choice = choisir_tests(clone, changed)
            commands = _targeted(clone, detect_commands(clone), choice)
            if not commands or not all(pytest_head(c) for c in commands):
                return dict(info, etat='aucun_pytest_compatible')
            key = hashlib.sha256(canonical([sha, commands, [_print(c) for c in commands]]).encode()).hexdigest()
            path = dest / (key + '.json')
            if path.exists():
                old = json.loads(path.read_text(encoding='utf-8'))
                if old.get('cle') == key and old.get('commit') == sha:
                    return dict(info, etat='deja_mesure', preuve=str(path), resultat=old['etat'])
            # Close the race during cloning, and keep later Windows results authoritative.
            decision = state()
            if decision != 'local':
                return dict(info, etat=decision)
            if engine.git(root, 'rev-parse', 'HEAD') != sha or not idle(home):
                return dict(info, etat='pc_occupe_ou_revision_modifiee')
            start = time.monotonic()
            results, interrupted = guarded(clone, commands, state, home)
            if interrupted:
                return dict(info, etat=interrupted, local_interrompu=True)
            facts = [engine.faits(r) for r in results]
            ok = len(facts) == len(commands) and all(
                f['statut'] == 'passed' and not f.get('incomplet') and (f['comptes'] or {}).get('passed')
                and not r.get('enceinte') and not r.get('failed')
                for r, f in zip(results, facts))
            report = dict(info, cle=key, etat='local_reussi' if ok else 'local_non_valide',
                          portee=choice['portee'], duree_s=round(time.monotonic()-start, 3),
                          mesures=[dict(statut=f['statut'], comptes=f['comptes']) for f in facts])
            if ok or any(f['statut'] == 'failed' for f in facts):
                save(path, report)
                report['preuve'] = str(path)
            return report
