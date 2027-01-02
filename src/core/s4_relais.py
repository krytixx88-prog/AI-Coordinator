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
from orchestrator import Stopped, _named_test_files, _print, _proofs, _targeted, choisir_tests, detect_commands, pytest_head, run_commands
from telemetrie import _open

API = 'https://api.github.com/repos/krytixx88-prog/AI-Coordinator/actions/runs'
PLAN_WATCH_S = 300  # validation.yml: five-minute planning job limit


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
    if run.get('event') not in ('push', 'pull_request'):
        return 'validation_non_relayable'
    status = run['status']
    if status == 'completed':
        return 'github_' + str(run.get('conclusion') or 'inconnu')
    if status not in ('queued', 'pending'):
        return 'github_' + status
    since = datetime.fromisoformat(run.get('run_started_at') or run['created_at'])
    return 'local' if now - since.timestamp() >= delay else 'attente'


def _remote_jobs(number, attempt, sha=None, *, terminal=True):
    """Reconcile the job list for precisely this run and attempt."""
    if type(number) is not int or number <= 0 or type(attempt) is not int or attempt <= 0:
        return 'incomplet', []
    try:
        data = _get(f'{API}/{number}/attempts/{attempt}/jobs?per_page=100')
    except (OSError, ValueError, TypeError, KeyError):
        return 'indisponible', []
    if not isinstance(data, dict):
        return 'incomplet', []
    rows, total = data.get('jobs'), data.get('total_count')
    if not isinstance(rows, list) or type(total) is not int or total <= 0 or len(rows) != total:
        return 'incomplet', []
    ids = set()
    conclusions = ('success', 'failure', 'cancelled', 'skipped', 'timed_out', 'neutral',
                   'action_required', 'startup_failure', 'stale')
    for job in rows:
        if not isinstance(job, dict):
            return 'incomplet', []
        jid, name, conclusion = job.get('id'), job.get('name'), job.get('conclusion')
        if (type(jid) is not int or jid <= 0 or jid in ids or not isinstance(name, str) or not name
                or job.get('run_id', number) != number or job.get('run_attempt', attempt) != attempt
                or (sha is not None and job.get('head_sha', sha) != sha)
                or (not terminal and job.get('run_id') != number)):
            return 'incomplet', []
        state = job.get('status', 'completed' if terminal else None)
        if state == 'completed':
            if conclusion not in conclusions:
                return 'incomplet', []
        elif (terminal or state not in ('queued', 'pending', 'waiting', 'requested', 'in_progress')
              or conclusion is not None):
            return 'incomplet', []
        ids.add(jid)
        steps = job.get('steps', [])
        if not isinstance(steps, list) or any(
                not isinstance(step, dict) or not isinstance(step.get('name'), str) for step in steps):
            return 'incomplet', []
    return 'complet', rows


def _queue_state(number, attempt, sha):
    """A complete live list distinguishes planning from a waiting Windows matrix."""
    status, rows = _remote_jobs(number, attempt, sha, terminal=False)
    if status != 'complet':
        return None
    jobs = {j['name']: j for j in rows}
    plan = jobs.get('plan')
    if len(jobs) != len(rows) or not plan:
        return None
    if len(jobs) == 1 and (plan['status'] in ('queued', 'pending', 'in_progress')
                           or (plan['status'] == 'completed' and plan['conclusion'] == 'success')):
        return ('plan', attempt, plan['id'])
    if plan['status'] != 'completed' or plan['conclusion'] != 'success':
        return None

    def queued(job):
        return (job['status'] in ('queued', 'pending') and job.get('conclusion') is None
                and all(step.get('status') in ('queued', 'pending') and step.get('conclusion') is None
                        for step in job.get('steps', [])))

    workers = [j for n, j in jobs.items() if n.startswith('tests (')]
    if (not workers or any(n not in ('plan', 'report') and not n.startswith('tests (') for n in jobs)
            or not all(queued(j) for j in workers)
            or ('report' in jobs and not queued(jobs['report']))):
        return None
    return ('workers', attempt, tuple(sorted(j['id'] for j in workers)))


def remote_report(number, attempt, sha=None):
    status, rows = _remote_jobs(number, attempt, sha)
    if status != 'complet':
        return False
    names = {j['name'] for j in rows}
    if (len(names) != len(rows) or not {'plan', 'report'} <= names
            or not any(n.startswith('tests (') for n in names)
            or any(j['conclusion'] != 'success' for j in rows)):
        return False
    def stage(job, name):
        matches = [step for step in job.get('steps', []) if step['name'] == name]
        if len(matches) == 1 and matches[0].get('status') == 'completed':
            return matches[0].get('conclusion')
        return None

    jobs = {j['name']: j for j in rows}
    if (stage(jobs['plan'], 'Plan deterministic test groups (4 total runners by default)') != 'success'
            or stage(jobs['plan'], 'Upload plan manifest') != 'success'
            or stage(jobs['report'], 'Merge JUnit reports and verify exact nodeid coverage') != 'success'
            or stage(jobs['report'], 'Upload consolidated report') != 'success'):
        return False

    # A green job alone does not attest execution: every matrix group must have
    # its own exact completed test and report, with exactly one reference collector.
    groups, collectors = set(), 0
    for name, job in jobs.items():
        if not name.startswith('tests ('):
            continue
        group = name[len('tests ('):].split(',', 1)[0].removesuffix(')').strip()
        tests = [step for step in job.get('steps', []) if step['name'].startswith('Tests (')]
        collected = stage(job, 'Reference full collection (nodeid baseline)')
        if (not group or group in groups or len(tests) != 1
                or stage(job, f'Tests ({group})') != 'success'
                or stage(job, 'Upload group report') != 'success'
                or collected not in ('success', 'skipped')):
            return False
        groups.add(group)
        collectors += collected == 'success'
    return bool(groups) and collectors == 1


def remote_failure(number, attempt, sha=None):
    """Describe verified failed CI stages, never infer a code defect from a job."""
    status, rows = _remote_jobs(number, attempt, sha)
    result = dict(etat='incomplet' if status == 'complet' else status, correction_automatique=False, groupes=[])
    if status != 'complet':
        return result
    groups = {}
    for job in rows:
        jid, name, conclusion = job['id'], job['name'], job['conclusion']
        if conclusion in ('success', 'skipped', 'neutral'):
            continue
        steps = job.get('steps', [])
        failed = [step for step in steps if step.get('conclusion') == 'failure']
        if conclusion != 'failure' or not failed:
            failed = [dict(name=None, conclusion=conclusion)]
        for step in failed:
            label = step['name']
            cause = 'non_etabli'
            if conclusion != 'failure':
                cause = 'infrastructure_ou_preparation'
            elif name == 'plan' and label == 'Plan deterministic test groups (4 total runners by default)':
                cause = 'planification'
            elif name.startswith('tests (') and label:
                if label in ('Dependencies', 'Windows diagnostic', 'Source launcher smoke (no user data)',
                             'Configure Git for temporary test repositories'):
                    cause = 'preparation'
                elif label == 'Reference full collection (nodeid baseline)':
                    cause = 'collecte'
                elif label.startswith('Tests ('):
                    cause = 'tests_a_diagnostiquer'
            elif name == 'report' and label == 'Merge JUnit reports and verify exact nodeid coverage':
                cause = 'preuve_de_couverture'
            groups.setdefault(cause, []).append(dict(job_id=jid, job=name, etape=label,
                                                      conclusion=step['conclusion']))
    if groups:
        return dict(result, etat='partiel', groupes=[dict(cause=cause, points=points)
                                                    for cause, points in groups.items()])
    return result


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


def _proof_kind(fact, command):
    """A measured command with complete executed counts and its own file proof, not a remote verdict."""
    if not isinstance(fact, dict) or fact.get('commande') != list(command):
        return None
    counts = fact.get('comptes')
    if (not isinstance(counts, dict) or not counts or any(type(n) is not int or n < 0 for n in counts.values())
            or any(n for k, n in counts.items() if k not in ('passed', 'failed'))):
        return None
    failures = counts.get('failed', 0)
    named = fact.get('echecs')
    if fact.get('statut') == 'passed' and counts.get('passed', 0) and not failures and named == []:
        kind = 'passed'
    elif (fact.get('statut') == 'failed' and failures and isinstance(named, list)
          and all(isinstance(n, str) and '::' in n for n in named) and len(named) == len(set(named)) == failures):
        kind = 'failed'
    else:
        return None
    files, states = _named_test_files(command), fact.get('fichiers')
    if files:
        if (not isinstance(states, dict) or set(states) != set(files)
                or any(state not in ('reussi', 'echec') for state in states.values())
                or {f for f, state in states.items() if state == 'echec'} != {n.split('::')[0] for n in named}):
            return None
    return kind


def _cache_valid(report, key, sha, commands):
    if not isinstance(report, dict) or report.get('cle') != key or report.get('commit') != sha:
        return False
    measures = report.get('mesures')
    if not isinstance(measures, list) or len(measures) != len(commands):
        return False
    kinds = [_proof_kind(f, command) for f, command in zip(measures, commands)]
    if not kinds or None in kinds:
        return False
    return report.get('etat') == ('local_reussi' if all(k == 'passed' for k in kinds) else 'local_non_valide')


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
    queue_key, queue_since = None, None

    def state():
        nonlocal queue_key, queue_since
        run = read(number)
        if run.get('id') != number:
            raise ValueError('Exécution inattendue')
        info['attempt'] = run['run_attempt']
        if run.get('event') == 'pull_request':
            info['portee_github'] = 'fusion_pr'
        decision = decide(run, sha, time.time(), delay)
        # GitHub marks a workflow in progress as soon as its planning job starts.
        # Watch only a fully identified queue of not-yet-started Windows workers.
        if decision == 'github_in_progress':
            waiting = _queue_state(number, info['attempt'], sha)
            if waiting is not None:
                now = time.monotonic()
                if waiting != queue_key:
                    queue_key, queue_since = waiting, now
                elapsed = now - queue_since
                if waiting[0] == 'plan':
                    # Planning is not Windows queue time. Keep a bounded watch,
                    # never start a local test merely because the plan is slow.
                    return 'attente_plan' if elapsed < PLAN_WATCH_S else decision
                return 'local' if elapsed >= delay else 'attente'
        queue_key, queue_since = None, None
        if decision == 'github_success':
            if run.get('event') not in ('push', 'pull_request') or not remote_report(number, info['attempt'], sha):
                return 'github_rapport_non_confirme'
            # The workflow uses checkout with its default ref. On a pull request,
            # this tests GitHub's merge revision, not necessarily the local head.
            # The read-only job API does not expose the new artifact's checkout trace.
            if run['event'] == 'pull_request':
                info.update(resultat_github='success', raison='revision_fusion_pr_non_attestee')
                return 'github_rapport_non_confirme'
        return decision

    def outcome(decision, details=None, **extra):
        result = dict(details if details is not None else info, etat=decision, **extra)
        if 'portee_github' in info:
            result['portee_github'] = info['portee_github']
        if decision == 'github_rapport_non_confirme' and info.get('resultat_github') == 'success':
            result.update(resultat_github='success', raison_github=info['raison'])
            result.setdefault('raison', info['raison'])
        if decision == 'github_failure':
            result['diagnostic_distant'] = remote_failure(number, info['attempt'], sha)
        return result

    decision = state()
    while decision in ('attente', 'attente_plan'):
        sleep(60 if decision == 'attente_plan' else min(60, max(1, delay)))
        decision = state()
    if decision != 'local':
        return outcome(decision)
    dest = engine.SORTIE / 'relais-s4'
    dest.mkdir(parents=True, exist_ok=True)
    with verrou_checkpoint(dest / 'pc'):
        if not idle(home):
            return dict(info, etat='pc_occupe')
        with tempfile.TemporaryDirectory(prefix='s4-') as tmp:
            clone = Path(tmp) / 'projet'
            if engine.cloner(root, sha, clone) != sha:
                raise RuntimeError('Révision locale divergente')
            # For a merge, the last change means its difference from the first
            # parent; diff-tree on the merge alone lists nothing by default.
            ancestry = engine.git(clone, 'rev-list', '--parents', '-n', '1', sha).split()
            if not ancestry or ancestry[0] != sha:
                raise RuntimeError('Filiation Git illisible')
            revisions = [ancestry[1], sha] if len(ancestry) > 1 else ['--root', sha]
            changed = [p for p in engine.git(clone, 'diff-tree', '--no-commit-id', '-r',
                                             '--name-only', '-z', *revisions).split(chr(0)) if p]
            choice = choisir_tests(clone, changed)
            if choice['portee'] == 'entiere':
                decision = state()
                return outcome(decision) if decision != 'local' else dict(info, etat='jalon_requis', raison=choice['raison'])
            commands = _targeted(clone, detect_commands(clone), choice)
            if not commands or not all(pytest_head(c) for c in commands):
                return dict(info, etat='aucun_pytest_compatible')
            fingerprints = [_print(c) for c in commands]
            key = hashlib.sha256(canonical(['s4-relais-v3', sha, commands, fingerprints]).encode()).hexdigest()
            path = dest / (key + '.json')
            # Close the race during cloning BEFORE returning cached evidence, too.
            decision = state()
            if decision != 'local':
                return outcome(decision)
            if engine.git(root, 'rev-parse', 'HEAD') != sha or not idle(home):
                return dict(info, etat='pc_occupe_ou_revision_modifiee')
            if path.exists():
                try:
                    old = json.loads(path.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    old = None
                if _cache_valid(old, key, sha, commands):
                    return dict(info, etat='deja_mesure', preuve=str(path), resultat=old['etat'])
            start = time.monotonic()
            results, interrupted = guarded(clone, commands, state, home)
            if interrupted:
                return outcome(interrupted, local_interrompu=True)
            facts = [engine.faits(r) for r in results]
            measures, kinds = [], []
            for r, f, command in zip(results, facts, commands):
                proof = _proofs(r, sha)
                measure = dict(commande=r.get('argv'), statut=f['statut'], comptes=f['comptes'], echecs=f['echecs'],
                               fichiers={name: state[0] for name, state in proof.items()})
                measures.append(measure)
                status, code = r.get('status'), r.get('code')
                complete = (not f.get('incomplet') and not r.get('enceinte') and not r.get('droits')
                            and status in ('passed', 'failed') and code == (0 if status == 'passed' else 1)
                            and (status != 'passed' or not r.get('failed')))
                kinds.append(_proof_kind(measure, command) if complete else None)
            reusable = len(results) == len(commands) == len(kinds) and bool(kinds) and None not in kinds
            ok = reusable and all(k == 'passed' for k in kinds)
            report = dict(info, cle=key, etat='local_reussi' if ok else 'local_non_valide',
                          portee=choice['portee'], duree_s=round(time.monotonic()-start, 3), mesures=measures)
            if not reusable:
                report['raison'] = 'preuve_incomplete_ou_contradictoire'
            stable = all(f is not None for f in fingerprints) and fingerprints == [_print(c) for c in commands]
            if not stable:
                report.update(etat='local_non_valide', raison='environnement_modifie')
            elif reusable:
                save(path, report)
                report['preuve'] = str(path)
            # The local command can finish before the next watcher tick. Preserve
            # its isolated proof, but never let it supersede a later remote outcome.
            try:
                decision = state() if idle(home) else 'pc_occupe'
            except (OSError, sqlite3.Error, ValueError, KeyError):
                decision = 'etat_indisponible'
            if decision != 'local':
                return outcome(decision, report, resultat_local=report['etat'], local_termine=True,
                               attempt=info['attempt'])
            if engine.git(root, 'rev-parse', 'HEAD') != sha:
                return dict(report, etat='pc_occupe_ou_revision_modifiee', resultat_local=report['etat'],
                            local_termine=True)
            return report
