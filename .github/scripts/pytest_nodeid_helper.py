"""Collect and record canonical pytest nodeids alongside JUnit XML reports (S4).

Runs only from GitHub Actions without modifying any business code or existing tests.
"""
from __future__ import annotations

import argparse
import hashlib
import platform
import shutil
from importlib import metadata
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

JUNIT_NODEID_PROPERTY = 'ai_coordinator_nodeid'
JUNIT_CI_IDENTITY_PROPERTY = 'ai_coordinator_ci_identity'


def environment_fingerprint(facts: dict) -> str:
    return hashlib.sha256(json.dumps(facts, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


def observed_environment(pytest_args: list[str]) -> dict:
    """Record comparison inputs only. Unlocked binaries are not attested by versions alone."""
    def version(tool):
        if not (exe := shutil.which(tool)):
            return None
        try:
            return subprocess.check_output([exe, '--version'], text=True, timeout=5).strip()[:200]
        except (OSError, UnicodeError, subprocess.SubprocessError):
            return None
    try:
        packages = sorted((str(d.metadata.get('Name') or ''), str(d.version)) for d in metadata.distributions())
    except (OSError, ValueError, TypeError):
        packages = None
    facts = {'runner_os': os.environ.get('RUNNER_OS'), 'runner_arch': os.environ.get('RUNNER_ARCH'),
             'image_os': os.environ.get('ImageOS'), 'image_version': os.environ.get('ImageVersion'),
             'platform': platform.platform(), 'machine': platform.machine(),
             'python': sys.version, 'git': version('git'), 'node': version('node'),
             'packages': packages, 'pytest_args': [a for a in pytest_args if not a.startswith('--junitxml=')]}
    return {'facts': facts, 'fingerprint': environment_fingerprint(facts)}


def execution_environment(before: dict, after: dict) -> dict:
    # Preserve both observations when they differ; versions alone do not prove identical installed binaries.
    return {'before': before, 'after': after, 'stable_observation': before == after, 'reuse_attested': False}


def valid_environment_record(record) -> bool:
    if (not isinstance(record, dict) or set(record) != {'before','after','stable_observation','reuse_attested'}
            or record['reuse_attested'] is not False or type(record['stable_observation']) is not bool):
        return False
    for value in (record['before'], record['after']):
        if (not isinstance(value, dict) or set(value) != {'facts','fingerprint'} or not isinstance(value['facts'], dict)
                or value['fingerprint'] != environment_fingerprint(value['facts'])):
            return False
    return record['stable_observation'] == (record['before'] == record['after'])


def valid_ci_identity(value):
    return (isinstance(value, dict) and set(value) == {'repository', 'run_id', 'attempt', 'revision'}
            and isinstance(value['repository'], str)
            and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', value['repository']) is not None
            and type(value['run_id']) is int and value['run_id'] > 0
            and type(value['attempt']) is int and value['attempt'] > 0
            and isinstance(value['revision'], str) and re.fullmatch(r'[0-9a-f]{40}', value['revision']) is not None)


def matching_ci_identity(value, expected):
    return ((value is None and expected is None)
            or (valid_ci_identity(value) and valid_ci_identity(expected) and value == expected))


def ci_identity_from_env(root=None):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return None
    try:
        identity = dict(repository=os.environ['GITHUB_REPOSITORY'], run_id=int(os.environ['GITHUB_RUN_ID']),
                        attempt=int(os.environ['GITHUB_RUN_ATTEMPT']), revision=os.environ['GITHUB_SHA'])
        checkout = subprocess.check_output(['git', '-C', str(root or Path.cwd()), 'rev-parse', 'HEAD'],
                                           text=True, timeout=10).strip()
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError('GitHub CI identity or checkout unavailable') from exc
    if not valid_ci_identity(identity) or checkout != identity['revision']:
        raise ValueError('GitHub CI identity or checkout inconsistent')
    return identity


def encode_ci_identity(identity):
    return json.dumps(identity, sort_keys=True, separators=(',', ':'))


OUTCOME_PRIORITY = {
    'passed': 1,
    'skipped': 2,
    'failed': 3,
    'error': 4,
}


def normalize_nodeid(nodeid: str) -> str:
    """Canonicalize path separators while preserving pytest parametrization verbatim."""
    if '::' in nodeid:
        path_part, rest = nodeid.split('::', 1)
        clean_path = path_part.replace('\\', '/').removeprefix('./')
        return f'{clean_path}::{rest}'
    return nodeid.replace('\\', '/').removeprefix('./')


def nodeid_to_file(nodeid: str) -> str:
    return normalize_nodeid(nodeid).split('::', 1)[0]


def merge_outcome(previous: str | None, current: str) -> str:
    """Never downgrade a failure/error to passed/skipped during teardown."""
    if previous is None:
        return current
    return current if OUTCOME_PRIORITY.get(current, 0) >= OUTCOME_PRIORITY.get(previous, 0) else previous


class CollectRecorder:
    """Pure-Python collector state (unit-testable without pytest installed)."""

    def __init__(self) -> None:
        self.nodeids: list[str] = []
        self.seen: set[str] = set()
        self.duplicates: list[str] = []
        self.collection_errors: list[str] = []

    def record_collected(self, raw_nodeids: list[str]) -> None:
        for raw in raw_nodeids:
            nid = normalize_nodeid(raw)
            if nid in self.seen:
                self.duplicates.append(nid)
            else:
                self.seen.add(nid)
            self.nodeids.append(nid)

    def record_collection_error(self, nodeid: str) -> None:
        self.collection_errors.append(normalize_nodeid(nodeid))

    def build_payload(self, *, mode: str, collector_group: str, exit_code: int, collect_s: float) -> dict:
        return {
            'schema_version': 1,
            'mode': mode,
            'collector_group': collector_group,
            'nodeid_count': len(self.nodeids),
            'unique_nodeid_count': len(self.seen),
            'nodeids': sorted(self.seen),
            'duplicates': sorted(set(self.duplicates)),
            'collection_errors': sorted(set(self.collection_errors)),
            'exit_code': int(exit_code),
            'collect_s': round(max(0.0, collect_s), 3),
        }


class RunRecorder:
    """Pure-Python execution recorder (unit-testable without pytest installed)."""

    def __init__(self) -> None:
        self.entries: dict[str, dict] = {}
        self.start_counts: dict[str, int] = {}
        self.duplicate_nodeids: list[str] = []
        self.collection_errors: list[str] = []
        self.invalid_reports: set[str] = set()

    def record_start(self, raw_nodeid: str) -> None:
        # A collected item starts once; subtests can emit multiple call reports
        # with the same nodeid without executing that item a second time.
        nid = normalize_nodeid(raw_nodeid)
        count = self.start_counts.get(nid, 0) + 1
        self.start_counts[nid] = count
        if count > 1:
            self.duplicate_nodeids.append(nid)

    def record_report(self, raw_nodeid: str, when: str, outcome: str, duration_s: float) -> None:
        nid = normalize_nodeid(raw_nodeid)
        entry = self.entries.setdefault(nid, {'outcome': None, 'duration_s': 0.0, 'phases': set()})
        if when not in ('setup', 'call', 'teardown') or outcome not in ('passed', 'failed', 'skipped'):
            self.invalid_reports.add(nid)
            return
        entry['phases'].add(when)
        entry['duration_s'] = round(entry['duration_s'] + max(0.0, float(duration_s or 0.0)), 6)

        if when == 'setup':
            if outcome == 'failed':
                entry['outcome'] = merge_outcome(entry['outcome'], 'error')
            elif outcome == 'skipped':
                entry['outcome'] = merge_outcome(entry['outcome'], 'skipped')
        elif when == 'call':
            mapped = 'failed' if outcome == 'failed' else ('skipped' if outcome == 'skipped' else 'passed')
            entry['outcome'] = merge_outcome(entry['outcome'], mapped)
        elif when == 'teardown':
            if outcome == 'failed':
                entry['outcome'] = merge_outcome(entry['outcome'], 'error')
            elif outcome == 'skipped' and entry['outcome'] is None:
                entry['outcome'] = 'skipped'

    def record_collection_error(self, nodeid: str) -> None:
        self.collection_errors.append(normalize_nodeid(nodeid))

    def build_payload(self, *, group: str, exit_code: int, pytest_s: float) -> dict:
        outcomes = {'passed': 0, 'failed': 0, 'errors': 0, 'skipped': 0}
        clean_entries: dict[str, dict] = {}
        incomplete: list[str] = []
        for nid in sorted(set(self.entries) | set(self.start_counts)):
            entry = self.entries.get(nid, {})
            raw = entry.get('outcome')
            phases = entry.get('phases', set())
            complete = (nid in self.start_counts and nid not in self.invalid_reports
                        and raw is not None and 'setup' in phases and 'teardown' in phases
                        and (raw != 'passed' or 'call' in phases))
            if not complete:
                incomplete.append(nid)
            # Known failure, error or skip survives interrupted execution.
            # Success, however, requires an actual completed test.
            raw_outcome = raw if raw in ('failed', 'error', 'skipped') or complete else 'unknown'
            if raw_outcome == 'error':
                outcomes['errors'] += 1
            elif raw_outcome in outcomes:
                outcomes[raw_outcome] += 1
            clean_entries[nid] = {
                'outcome': raw_outcome,
                'duration_s': round(entry.get('duration_s', 0.0), 6),
            }
        total = len(clean_entries)
        return {
            'schema_version': 1,
            'group': group,
            'nodeid_count': total + len(self.duplicate_nodeids),
            'unique_nodeid_count': total,
            'outcomes': outcomes,
            'nodeids': clean_entries,
            'duplicate_nodeids': sorted(set(self.duplicate_nodeids)),
            'incomplete_nodeids': incomplete,
            'collection_errors': sorted(set(self.collection_errors)),
            'exit_code': int(exit_code),
            'pytest_s': round(max(0.0, pytest_s), 3),
        }


def _run_collect(args: argparse.Namespace) -> int:
    import pytest  # imported only on CI runners

    recorder = CollectRecorder()
    identity = ci_identity_from_env()

    class _Plugin:
        def pytest_collection_finish(self, session) -> None:
            recorder.record_collected([item.nodeid for item in session.items])

        def pytest_collectreport(self, report) -> None:
            if report.failed:
                recorder.record_collection_error(report.nodeid)

    # pytest.ini limits implicit discovery to tests/. The full qualification
    # also exercises the executor and the qualification tools.
    files = args.files or ['tests', 'executor/tests', 'qualification']
    pytest_args = ['--rootdir=.', '--import-mode=importlib', '--collect-only', '-q', *files]
    t0 = time.monotonic()
    exit_code = int(pytest.main(pytest_args, plugins=[_Plugin()]))
    collect_s = time.monotonic() - t0
    payload = recorder.build_payload(
        mode=args.mode,
        collector_group=args.collector_group,
        exit_code=exit_code,
        collect_s=collect_s,
    )
    if identity is not None:
        payload['ci_identity'] = identity
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"[collect] mode={args.mode} nodeids={payload['unique_nodeid_count']} duplicates={len(payload['duplicates'])} errors={len(payload['collection_errors'])} exit={exit_code} time={payload['collect_s']}s")
    return exit_code


def _run_tests(args: argparse.Namespace) -> int:
    import pytest  # imported only on CI runners

    recorder = RunRecorder()
    identity = ci_identity_from_env()

    class _Plugin:
        def pytest_collection_modifyitems(self, items) -> None:
            for item in items:
                item.user_properties.append((JUNIT_NODEID_PROPERTY, normalize_nodeid(item.nodeid)))
                if identity is not None:
                    item.user_properties.append((JUNIT_CI_IDENTITY_PROPERTY, encode_ci_identity(identity)))

        def pytest_runtest_logstart(self, nodeid, location) -> None:
            recorder.record_start(nodeid)

        def pytest_runtest_logreport(self, report) -> None:
            recorder.record_report(report.nodeid, report.when, report.outcome, getattr(report, 'duration', 0.0))

        def pytest_collectreport(self, report) -> None:
            if report.failed:
                recorder.record_collection_error(report.nodeid)

    pytest_args = [
        '--rootdir=.',
        '--import-mode=importlib',
        '-q',
        '--tb=short',
        '--durations=25',
        f'--junitxml={args.junitxml}',
        *args.files,
    ]
    before_env = observed_environment(pytest_args) if identity is not None else None
    t0 = time.monotonic()
    exit_code = int(pytest.main(pytest_args, plugins=[_Plugin()]))
    pytest_s = time.monotonic() - t0
    payload = recorder.build_payload(group=args.group, exit_code=exit_code, pytest_s=pytest_s)
    if identity is not None:
        payload['ci_identity'] = identity
        payload['execution_environment'] = execution_environment(before_env, observed_environment(pytest_args))
    out_path = Path(args.executed_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"[run] group={args.group} nodeids={payload['unique_nodeid_count']} duplicates={len(payload['duplicate_nodeids'])} errors={len(payload['collection_errors'])} exit={exit_code} time={payload['pytest_s']}s")
    return exit_code


def main() -> int:
    # Match python -m pytest: repository modules must precede qualification aliases.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    parser = argparse.ArgumentParser(description='Pytest nodeid collection and execution helper.')
    sub = parser.add_subparsers(dest='command', required=True)

    p_collect = sub.add_parser('collect', help='Run reference --collect-only and save canonical nodeids.')
    p_collect.add_argument('--output', required=True)
    p_collect.add_argument('--mode', default='full')
    p_collect.add_argument('--collector-group', required=True)
    p_collect.add_argument('files', nargs='*')
    p_collect.set_defaults(func=_run_collect)

    p_run = sub.add_parser('run', help='Run pytest with JUnit XML and canonical nodeid recording.')
    p_run.add_argument('--group', required=True)
    p_run.add_argument('--junitxml', required=True)
    p_run.add_argument('--executed-json', required=True)
    p_run.add_argument('files', nargs='*')
    p_run.set_defaults(func=_run_tests)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == '__main__':
    raise SystemExit(main())
