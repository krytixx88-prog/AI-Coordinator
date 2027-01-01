"""Parallel groups for the application's own pytest command: the same tests, the same verdict, less waiting.

Only for a pytest command the application proposed itself (forms of detect_commands and _targeted, checked by the
orchestrator). The exact list of tests is first collected on this version, the test files are dealt into groups, the
groups run at the same time in the same enclosure, each with its own temporary folders, and the JUnit report of each
group proves which tests ran. A collected test missing from the reports makes the verification incomplete, never passed.
Whatever cannot be grouped is said, and the command then runs as before, in one process.

run_allowlisted_command shares nothing between calls (its own Job Object, reading threads, buffers and Awake for each
call) and only checks the executable, never its arguments: concurrent groups with --basetemp, --junitxml and -p are
accepted as they are (executor runner.py and config.py, read on 28/12/2026).
"""
from __future__ import annotations

import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET  # nosec B405 - only reports written by pytest in our own enclosure, size bounded
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from uuid import uuid4

from ai_coordinator.executor.config import CommandSpec
from ai_coordinator.executor.report import redact_secrets
from ai_coordinator.executor.runner import CommandResult, run_allowlisted_command

from enclosure import remove_tree

MAX_GROUPS = 8              # as qualification/suite.py
MAX_LINE = 32_000           # Windows refuses a command line beyond 32 767 characters
MAX_OUTPUT = 12_000         # what run_commands keeps of a command's output
MAX_REPORT = 64_000_000     # bytes: beyond, a report is not read and its tests count as not run
SAME_ROOT = '--rootdir=.'   # as orchestrator.SAME_ROOT: given files, pytest could take a subfolder as its root
COLLECTED = re.compile(r'(\d+)(?:/\d+)? tests? collected')
RANK = {'skipped': 0, 'passed': 1, 'failed': 2}


def junit_key(nodeid):
    """(classname, name) pytest writes in its JUnit report for this test (junitxml.mangle_test_address)."""
    path, bracket, params = nodeid.partition('[')
    names = path.split('::')
    names[0] = re.sub(r'\.py$', '', names[0].replace('/', '.'))
    names[-1] += bracket + params
    return '.'.join(names[:-1]), names[-1]


def read_junit(path, *, proof=None):
    """{(classname, name): (state, seconds)}, state 'passed', 'failed' or 'skipped'; None when absent, too large or unreadable.

    The same test may appear more than once (subtests, an error at teardown): its worst state counts."""
    try:
        if Path(path).stat().st_size > MAX_REPORT:
            return None
        # Python's expat refuses external entities and bounds expansions; the file comes from pytest, in the enclosure.
        root = ET.parse(path).getroot()  # nosec B314
    except (OSError, ET.ParseError):
        return None
    found = {}
    detailed_rank = {'passed': 0, 'skipped': 1, 'xfailed': 1, 'failed': 2, 'error': 3}
    for case in root.iter('testcase'):
        key = (case.get('classname') or '', case.get('name') or '')
        tags = {child.tag for child in case}
        state = 'failed' if tags & {'failure', 'error'} else 'skipped' if 'skipped' in tags else 'passed'
        if proof is not None:
            exact = ('error' if 'error' in tags else 'failed' if 'failure' in tags else
                     'xfailed' if any(c.tag == 'skipped' and c.get('type') == 'pytest.xfail' for c in case)
                     else state)
            # Multiple reports for the same item (including teardown): retain worst outcome.
            if key not in proof or detailed_rank[exact] > detailed_rank[proof[key]]:
                proof[key] = exact
        try:
            seconds = max(0.0, float(case.get('time') or 0))
        except ValueError:
            seconds = 0.0
        if key in found:
            before, took = found[key]
            state, seconds = max(state, before, key=RANK.get), seconds + took
        found[key] = (state, seconds)
    return found


def individual_states(ids, proof, output):
    """Exact JUnit-to-pytest mapping. XPASS names come from pytest's summary.

    Refuse incomplete or ambiguous evidence, including truncated XPASS summaries.
    The existing grouped verdict is unchanged; this is additional qualification evidence.
    """
    from orchestrator import TOTAL
    keys = {junit_key(nid): nid for nid in ids}
    if not ids or len(keys) != len(ids) or set(proof) != set(keys):
        return None
    states = {keys[key]: value for key, value in proof.items()}
    totals = TOTAL.findall(output)
    if not totals:
        return None
    xp = re.search(r'(\d+) xpassed\b', totals[-1])
    expected = int(xp.group(1)) if xp else 0
    xpasses = set()
    for line in output.splitlines():
        if line.startswith('XPASS '):
            rest = line[6:]
            matches = [nid for nid in states if rest == nid or rest.startswith(nid + ' ')]
            if not matches:
                return None
            nid = max(matches, key=len)
            if states[nid] != 'passed':
                return None
            xpasses.add(nid)
    if len(xpasses) != expected:
        return None
    for nid in xpasses:
        states[nid] = 'xpassed'
    return states


def collected_ids(output):
    """Test ids printed by « pytest -q --collect-only », or None when they do not match pytest's own count."""
    ids = list(dict.fromkeys(line.rstrip() for line in output.splitlines()
                             if line[:1].strip() and '::' in line and line.split('::')[0].endswith('.py')))
    count = COLLECTED.findall(output)
    return ids if count and int(count[-1]) == len(ids) else None


def balance(files, n, counts, history=None):
    """Files dealt into at most ``n`` groups of similar weight, always the same way for the same facts.

    Weight of a file: its duration at the last grouped run of the project, else its number of collected tests, converted
    to seconds at the rate seen on the files whose duration is known."""
    history = history or {}
    known = {f: float(history[f]) for f in files
             if isinstance(history.get(f), (int, float)) and not isinstance(history.get(f), bool) and history[f] >= 0}
    tests = sum(counts.get(f, 1) for f in known)
    rate = sum(known.values()) / tests if known and tests else 1.0

    def weight(name):
        return known[name] if name in known else counts.get(name, 1) * rate
    loads, groups = [0.0] * max(1, n), [[] for _ in range(max(1, n))]
    for name in sorted(files, key=lambda f: (-weight(f), f)):
        index = loads.index(min(loads))
        groups[index].append(name)
        loads[index] += max(weight(name), 1e-3)
    return [sorted(group) for group in groups if group]


def _launch(box, real, env, name, stop_event, timeout, size=400_000):
    try:
        return run_allowlisted_command(
            CommandSpec(id=name, argv=tuple(real), timeout_s=timeout, env_extra=tuple(env.items())),
            repo_path=Path(box.copy), stop_event=stop_event, max_output_bytes=size, container=box.sid)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:     # never a silent loss: a launch error
        return CommandResult(id=name, argv=tuple(real), cwd='.', returncode=None, duration_s=0.0, status='error',
                             timed_out=False, stdout_tail='', stderr_tail='', error=f'Lancement impossible : {exc}')


def _text(done):
    return '\n'.join(filter(None, (done.stdout_tail, done.stderr_tail))) or done.error or ''


def _clean(place):
    try:
        remove_tree(place)
    except OSError:
        pass        # a file still held: the whole enclosure goes when it closes


def _total(outputs, wall):
    """pytest's last line for all the groups together, or None when one of them ended without it."""
    from orchestrator import TOTAL      # imported here: the orchestrator imports this module
    summed = {}
    for output in outputs:
        found = TOTAL.findall(output)
        if not found:
            return None
        for n, word in re.findall(r'(\d+) ((?:subtests? )?\w+)', found[-1]):
            summed[word] = summed.get(word, 0) + int(n)
    return '=' * 8 + ' ' + ', '.join(f'{n} {word}' for word, n in summed.items()) + f' in {wall:.2f}s ' + '=' * 8


def _output(head, rows, tail):
    """At most MAX_OUTPUT characters: the groups in failure first, each with the end of its output; of the others, their last line."""
    good = [f'--- {title} ---\n' + ((text.strip().splitlines() or [''])[-1]) for failed, title, text in rows if not failed]
    bad = [(title, text) for failed, title, text in rows if failed]
    room = MAX_OUTPUT - len(head) - len(tail) - sum(len(g) + 1 for g in good) - 64 * len(bad)
    share = max(500, room // max(1, len(bad)))
    parts = [head, *(f'--- {title} ---\n' + text[-share:] for title, text in bad), *good, tail]
    return redact_secrets('\n'.join(filter(None, parts)))[-MAX_OUTPUT:]


def run_groups(box, argv, stop_event, limit, watch=None, cores=None, history=None, *, proof=False):
    """(merged result or None, why the groups were not used, seconds spent).

    ``argv`` is the application's own pytest command, ``box`` an enclosure open on the checkout, ``limit`` covers
    everything, collection included. The result has the form of run_commands; status 'interrupted' when a stop was asked.
    None: the command is to be run as it is, in one process, with what is left of ``limit``."""
    from orchestrator import WALL, failed_tests      # imported here: the orchestrator imports this module
    start = time.monotonic()

    def spent():
        return time.monotonic() - start
    cores = (os.cpu_count() or 1) if cores is None else cores
    if cores < 2:
        return None, 'moins de 2 cœurs', 0.0
    argv = [str(word) for word in argv]
    head = argv[:argv.index('-q')]
    place = Path(box.own) / 'temp' / f'groupes-{uuid4().hex[:8]}'
    try:
        found = _collect(box, argv, place, stop_event, limit, watch)
        if isinstance(found, str):
            return None, found, spent()
        if found.status in ('interrupted', 'timeout'):
            return _alone(argv, found, spent()), '', spent()
        ids = collected_ids(_text(found)) if found.status == 'passed' else None
        if not ids:
            return None, ('collecte en échec' if found.status != 'passed' else 'liste des essais collectés illisible'), spent()
        keys = {junit_key(i): i for i in ids}
        files = list(dict.fromkeys(i.split('::')[0] for i in ids))
        if len(files) < 2:
            return None, 'un seul fichier d’essais', spent()
        if len(keys) != len(ids):
            return None, 'identifiants d’essais ambigus dans les rapports', spent()
        counts = {f: sum(i.split('::')[0] == f for i in ids) for f in files}
        groups = balance(files, min(cores, MAX_GROUPS, len(files)), counts, history)
        planned = []
        for index, names in enumerate(groups):
            own = place / f'groupe-{index + 1}'
            (own / 'temp').mkdir(parents=True, exist_ok=True)
            words = [*head, '-q', SAME_ROOT, '-p', 'no:cacheprovider', f'--basetemp={own / "base"}',
                     f'--junitxml={own / "rapport.xml"}', *(['-rfEX'] if proof else []), *names]
            try:
                real, env = box.command(words, temp=own / 'temp')
            except OSError as exc:      # NoWalls among them: the plain command will meet the same walls, and say it
                return None, f'commande non enfermée ({exc})', spent()
            if len(subprocess.list2cmdline([str(w) for w in real])) > MAX_LINE:
                return None, 'ligne de commande trop longue pour Windows', spent()
            planned.append((real, env, own / 'rapport.xml'))
        left = limit - spent()
        if left <= 0:
            return _alone(argv, found, spent(), timeout=True), '', spent()
        if watch:
            watch(f'Lance pytest en {len(groups)} groupes parallèles ({len(files)} fichiers)')
        with ThreadPoolExecutor(max_workers=len(planned), thread_name_prefix='groupe') as pool:
            futures = [pool.submit(_launch, box, real, env, f'verification-groupe-{i + 1}', stop_event, left)
                       for i, (real, env, _) in enumerate(planned)]
            pending = set(futures)
            while pending:      # only this thread reports progress: the observer is not shared between threads
                finished, pending = wait(pending, timeout=1.0)
                if watch and finished:
                    watch(f'Tests en {len(groups)} groupes parallèles : {len(groups) - len(pending)} terminés sur {len(groups)}')
            done = [future.result() for future in futures]
        if any(d.status == 'interrupted' for d in done):
            return {'command': ' '.join(argv), 'argv': argv, 'status': 'interrupted'}, '', spent()
        details = [{} for _ in planned] if proof else None
        reports = [read_junit(p, proof=details[i]) if proof else read_junit(p)
                   for i, (_, _, p) in enumerate(planned)]
        result = _merge(argv, ids, keys, groups, done, reports, spent(), WALL, failed_tests)
        if proof:
            states = {}
            for members, detail, command in zip(groups, details, done):
                members_set = set(members)
                exact = individual_states([nid for nid in ids if nid.split('::')[0] in members_set],
                                          detail, _text(command))
                if exact is None or set(exact) & set(states):
                    states = None
                    break
                states.update(exact)
            result['preuve_individuelle'] = states
        return result, '', spent()
    finally:
        _clean(place)


def _collect(box, argv, place, stop_event, limit, watch):
    """The exact list of tests of this version, without running any. A text: why it could not be asked."""
    words = [*argv, *([] if SAME_ROOT in argv else [SAME_ROOT]), '-p', 'no:cacheprovider', '--collect-only']
    (place / 'collecte').mkdir(parents=True, exist_ok=True)
    try:
        real, env = box.command(words, temp=place / 'collecte')
    except OSError as exc:
        return f'commande non enfermée ({exc})'
    if watch:
        watch('Collecte des tests avant les groupes parallèles')
    return _launch(box, real, env, 'verification-collecte', stop_event, limit, size=8_000_000)


def _alone(argv, done, took, timeout=False):
    """Stopped before any group started: said as the command itself would be."""
    status = 'timeout' if timeout else done.status
    return {'command': ' '.join(argv), 'argv': argv, 'status': status, 'code': done.returncode, 'duration_s': took,
            'output': redact_secrets('Collecte des tests arrêtée avant les groupes.\n' + _text(done))[-MAX_OUTPUT:]}


def _merge(argv, ids, keys, groups, done, reports, wall, wall_signs, failed_tests):
    """One result of the form of run_commands, from every group and its report."""
    outputs = [_text(d) for d in done]
    ran, strangers, times, states = {}, [], {}, {}
    for members, report in zip(groups, reports):
        for key, (state, seconds) in (report or {}).items():
            nodeid = keys.get(key)
            if nodeid is None or nodeid.split('::')[0] not in members:
                strangers.append('::'.join(key))
                continue
            ran[nodeid] = max(state, ran.get(nodeid, 'skipped'), key=RANK.get)
            name = nodeid.split('::')[0]
            times[name] = times.get(name, 0.0) + seconds
    for nodeid, state in ran.items():
        count = states.setdefault(nodeid.split('::')[0], {})
        count[state] = count.get(state, 0) + 1
    missing = [i for i in ids if i not in ran]
    statuses = [d.status for d in done]
    codes = [d.returncode for d in done]
    if any(d.status == 'error' and d.returncode is None for d in done):
        status, code = 'error', None
    elif 'timeout' in statuses:
        status, code = 'timeout', next((c for c in codes if c), None)
    elif missing or strangers:
        status, code = 'error', next((c for c in codes if c), 0)     # never passed: some tests did not run, or not here
    elif 'failed' in statuses or 'failed' in ran.values():
        status, code = 'failed', next((c for c in codes if c), 1)
    else:
        status, code = 'passed', 0
    names = None
    if status == 'failed':
        lists = [failed_tests(o) for d, o in zip(done, outputs) if d.status == 'failed']
        names = sorted({n for found in lists for n in found}) if lists and all(lists) else None     # never a partial list
    incomplete = status == 'error' and code is not None
    head = (f'Tests en {len(groups)} groupes parallèles : {len(ids)} essais collectés dans {sum(map(len, groups))} fichiers, '
            f'durée murale {wall:.1f} s.')
    if incomplete:
        head += (f'\nVérification incomplète : {len(missing)} essai(s) collecté(s) sans résultat'
                 + (f', {len(strangers)} résultat(s) inattendu(s)' if strangers else '') + '. Exemples : '
                 + ', '.join((missing + strangers)[:5]))
    rows = [(d.status != 'passed', f'Groupe {i + 1} ({len(members)} fichiers) : {d.status}', o)
            for i, (d, o, members) in enumerate(zip(done, outputs, groups))]
    rows.sort(key=lambda row: not row[0])
    total = _total(outputs, wall) or ''
    output = _output(head, rows, total)
    return {'command': ' '.join(argv), 'argv': argv, 'status': status, 'code': code, 'duration_s': wall, 'output': output,
            **({'failed': names} if names else {}),
            **({'droits': True} if status != 'passed' and any(wall_signs.search(o) for o in outputs) else {}),
            **({'incomplet': {'manquants': len(missing), 'etrangers': len(strangers),
                              'exemples': (missing + strangers)[:20]}} if incomplete else {}),
            'groupes': {'nombre': len(groups), 'fichiers': groups, 'essais': len(ids), 'duree_murale': round(wall, 3),
                        'durees': {f: round(s, 3) for f, s in sorted(times.items())},
                        'durees_groupes': [round(d.duration_s, 3) for d in done], 'etats': states}}
