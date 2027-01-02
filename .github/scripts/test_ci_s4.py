"""Unit tests for the consolidated S4 GitHub Actions CI tooling (stdlib only)."""
from __future__ import annotations

import io
import json
import sys
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import merge_junit  # noqa: E402
import plan_ci_groups  # noqa: E402
import pytest_nodeid_helper  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent.parent
WORKFLOW_PATH = REPO_ROOT / '.github' / 'workflows' / 'validation.yml'


def _write_junit(path: Path, cases: list[tuple[str, str, str]]) -> None:
    """cases: list of (classname, name, status) where status in passed/failed/error/skipped."""
    suite = ET.Element('testsuite', {'name': 'pytest', 'tests': str(len(cases))})
    for classname, name, status in cases:
        tc = ET.SubElement(suite, 'testcase', {'classname': classname, 'name': name, 'time': '0.1'})
        props = ET.SubElement(tc, 'properties')
        ET.SubElement(props, 'property', {'name': 'ai_coordinator_nodeid',
                                         'value': classname.replace('.', '/') + '.py::' + name})
        if status == 'failed':
            ET.SubElement(tc, 'failure', {'message': 'boom'}).text = 'assert False'
        elif status == 'error':
            ET.SubElement(tc, 'error', {'message': 'err'}).text = 'RuntimeError'
        elif status == 'skipped':
            ET.SubElement(tc, 'skipped', {'message': 'skip'})
    ET.ElementTree(suite).write(path, encoding='utf-8', xml_declaration=True)


def _write_executed(
    path: Path,
    group: str,
    nodeids: dict[str, dict],
    *,
    exit_code: int = 0,
    duplicate_nodeids: list[str] | None = None,
    collection_errors: list[str] | None = None,
) -> None:
    path.write_text(json.dumps({
        'schema_version': 1,
        'group': group,
        'nodeid_count': len(nodeids) + len(duplicate_nodeids or []),
        'unique_nodeid_count': len(nodeids),
        'outcomes': {'passed': len(nodeids), 'failed': 0, 'errors': 0, 'skipped': 0},
        'nodeids': nodeids,
        'duplicate_nodeids': duplicate_nodeids or [],
        'collection_errors': collection_errors or [],
        'exit_code': exit_code,
        'pytest_s': 1.2,
    }), encoding='utf-8')


def _write_timing(
    path: Path,
    group: str,
    *,
    job_start: float = 120.0,
    job_end: float = 160.0,
    prep_s: float = 10.0,
    collect_s: float = 0.0,
    pytest_s: float = 30.0,
    exit_code: int = 0,
) -> None:
    path.write_text(json.dumps({
        'group': group,
        'file_count': 1,
        'job_start_epoch': job_start,
        'job_end_epoch': job_end,
        'prep_total_s': prep_s,
        'deps_s': 8.0,
        'diagnostic_s': 0.5,
        'collect_s': collect_s,
        'pytest_s': pytest_s,
        'job_total_s': round(job_end - job_start, 3),
        'pytest_exit_code': exit_code,
    }), encoding='utf-8')


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class PlanTests(unittest.TestCase):
    def test_auto_diff_checks_exact_git_head_and_ancestor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(root), '-c', 'user.name=T',
                         '-c', 'user.email=t@example.invalid', *args], stderr=subprocess.STDOUT).decode().strip()
            git('init')
            (root / 'src.py').write_text('v = 1', encoding='utf-8')
            git('add', '--', 'src.py')
            git('commit','-m','base')
            base = git('rev-parse','HEAD')
            (root / 'src.py').write_text('v = 2', encoding='utf-8')
            git('add','--','src.py')
            git('commit','-m','next')
            head = git('rev-parse','HEAD')
            self.assertEqual(plan_ci_groups.changed_paths(root, base, head), ['src.py'])
            self.assertIsNone(plan_ci_groups.changed_paths(root, base, '0' * 40))
            self.assertIsNone(plan_ci_groups.changed_paths(root, 'a' * 40, head))

    def test_automatic_split_cannot_receive_every_file_even_if_called_directly(self):
        all_files = plan_ci_groups.discover_test_files(REPO_ROOT)
        with self.assertRaises(ValueError):
            plan_ci_groups.build_plan(REPO_ROOT, test_files_raw=' '.join(all_files), split_targeted=True)

    def test_real_S4_selector_without_site_packages(self):
        # A fresh isolated interpreter reproduces the Linux planner's dependency boundary.
        # No GUI, AI agents, MXC or executor may be needed just to analyse impact.
        script = '''
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]) / '.github' / 'scripts'))
import plan_ci_groups
choice = plan_ci_groups.select_automatic(Path(sys.argv[1]), ['tests/test_groupes.py'])
print(json.dumps(choice))
assert not {'orchestrator', 'agents', 'mxc', 'PySide6'} & set(sys.modules)
'''
        done = subprocess.run([sys.executable, '-I', '-S', '-c', script, str(REPO_ROOT)],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        choice = json.loads(done.stdout)
        self.assertIn('tests/test_groupes.py', choice['files'])
        self.assertNotEqual(choice['status'], 'non_qualifie')
        self.assertLess(len(choice['files']), choice['available_count'])

    def test_automatic_import_failure_reports_only_safe_module_name(self):
        def absent(*args):
            raise ImportError('secret not for public logs', name='selection_s4')
        choice = plan_ci_groups.select_automatic(REPO_ROOT, ['tests/test_groupes.py'], selector=absent)
        self.assertEqual(choice['status'], 'non_qualifie')
        self.assertEqual(choice['files'], [])
        self.assertIn('selection_s4', choice['reason'])
        self.assertNotIn('secret', choice['reason'])

    def test_automatic_selection_uses_one_S4_decision_and_only_impacted_files(self):
        seen = []
        selected = ['tests/test_framing.py', 'tests/test_mxc.py', 'tests/test_gui_v0_3.py']
        result = plan_ci_groups.select_automatic(REPO_ROOT, ['src/core/x.py'],
                    selector=lambda root, changed: seen.append(changed) or {'portee': 'elargie', 'tests': selected, 'raison': 'S4'})
        self.assertEqual(seen, [['src/core/x.py']])
        self.assertEqual(result['files'], sorted(selected))
        plan = plan_ci_groups.build_plan(REPO_ROOT, test_files_raw=' '.join(selected), split_targeted=True)
        self.assertEqual(plan['mode'], 'targeted')
        self.assertEqual({g['name'] for g in plan['groups']}, {'gui','isolated','shard-1'})
        self.assertEqual(sorted(f for g in plan['groups'] for f in g['files']), sorted(selected))
        self.assertEqual(sum(g['collect_reference'] for g in plan['groups']), 1)

    def test_auto_unknown_or_full_never_falls_through_to_full(self):
        full = plan_ci_groups.discover_test_files(REPO_ROOT)
        with_unknown = plan_ci_groups.select_automatic(REPO_ROOT, None, selector=lambda *_: self.fail('unexpected'))
        self.assertEqual(with_unknown['files'], [])
        critical = plan_ci_groups.select_automatic(REPO_ROOT, ['src/coordinator/x.py','tests/test_groupes.py'],
                    selector=lambda *_: {'portee': 'entiere','tests': full,'raison': 'risque'})
        self.assertEqual(critical['files'], ['tests/test_groupes.py'])
        self.assertEqual(critical['status'], 'jalon_requis')
        excessive = plan_ci_groups.select_automatic(REPO_ROOT, ['src/coordinator/x.py'],
                    selector=lambda *_: {'portee': 'liees','tests': full,'raison': 'tous'})
        self.assertEqual(excessive['files'], [])
        with self.assertRaises(ValueError):
            plan_ci_groups.build_plan(REPO_ROOT, split_targeted=True)

    def test_auto_missing_ancestor_produces_no_runner(self):
        plan = plan_ci_groups.automatic_plan(REPO_ROOT, '0' * 40, '1' * 40)
        self.assertEqual(plan['mode'], 'targeted')
        self.assertEqual(plan['groups'], [])
        self.assertEqual(plan['total_runners_planned'], 0)
        self.assertFalse(plan['global_qualification'])

    def test_automatic_entire_scope_never_runs_everything(self):
        full = plan_ci_groups.discover_test_files(REPO_ROOT)
        result = plan_ci_groups.select_automatic(REPO_ROOT, ['src/coordinator/orchestrator.py'],
                    selector=lambda root, changed: {'portee': 'entiere', 'tests': full, 'raison': 'critique'})
        self.assertEqual(result['files'], [])
        self.assertEqual(result['status'], 'jalon_requis')

    def test_non_manual_full_scope_is_rejected(self):
        for event in ('push', 'pull_request', 'schedule', 'repository_dispatch', ''):
            for files in ('', ' ', chr(10)):
                with self.subTest(event=event, files=files):
                    with self.assertRaises(ValueError):
                        plan_ci_groups.authorize_ci_scope(files, True, event)
        plan_ci_groups.authorize_ci_scope('', True, 'workflow_dispatch')
        plan_ci_groups.authorize_ci_scope('tests/test_groupes.py', True, 'push')
        plan_ci_groups.authorize_ci_scope('', False, '')

    def test_targeted_isolation_uses_supported_host_and_does_not_expand_scope(self):
        for selected, needs_isolation in (
            ('tests/test_groupes.py', False),
            ('tests/test_enclosure.py', True),
            ('tests/test_groupes.py tests/test_mxc.py', True),
        ):
            plan = plan_ci_groups.build_plan(REPO_ROOT, test_files_raw=selected)
            self.assertEqual(plan['mode'], 'targeted')
            self.assertEqual(plan['total_runners_planned'], 1)
            group, = plan['groups']
            self.assertEqual(group['files'], sorted(selected.split()))
            self.assertEqual(plan_ci_groups.group_requires_isolated_host(group), needs_isolation)

    def test_default_is_four_total_runners_including_specialists(self):
        plan = plan_ci_groups.build_plan(REPO_ROOT, plan_start_epoch=100.0, plan_end_epoch=103.0)
        self.assertEqual(plan['mode'], 'full')
        self.assertEqual(plan['total_runners_requested'], 4)
        self.assertEqual(plan['total_runners_planned'], 4)
        names = [g['name'] for g in plan['groups']]
        self.assertEqual(names, ['gui', 'isolated', 'shard-1', 'shard-2'])
        self.assertEqual(plan['parallel_shards_planned'], 2)
        self.assertEqual(sum(len(g['files']) for g in plan['groups']), plan['total_files'])
        self.assertEqual(plan['total_files'], len(plan_ci_groups.discover_test_files(REPO_ROOT)))
        self.assertGreater(plan['total_files'], 0)
        collectors = [g['name'] for g in plan['groups'] if g['collect_reference']]
        self.assertEqual(len(collectors), 1)
        self.assertEqual(collectors[0], 'isolated')
        isolated = next(g for g in plan['groups'] if g['name'] == 'isolated')
        self.assertEqual(set(isolated['files']), set(plan_ci_groups.ISOLATED_FILES))
        self.assertIn('qualification/test_ressources.py', plan_ci_groups.discover_test_files(REPO_ROOT))
        self.assertIn('tests/test_ressources.py', plan_ci_groups.discover_test_files(REPO_ROOT))

    def test_rejects_runner_count_breaking_isolation(self):
        for bad in (1, 2):
            with self.assertRaises(ValueError):
                plan_ci_groups.build_plan(REPO_ROOT, total_runners=bad)
        for raw in ('0', '9', '-1', 'abc'):
            with self.assertRaises(ValueError):
                plan_ci_groups.parse_runners(raw)

    def test_targeted_mode_uses_single_runner_and_rejects_invalid_inputs(self):
        plan = plan_ci_groups.build_plan(REPO_ROOT, test_files_raw='tests/test_groupes.py tests/test_framing.py')
        self.assertEqual(plan['mode'], 'targeted')
        self.assertEqual(plan['total_runners_planned'], 1)
        self.assertTrue(plan['groups'][0]['collect_reference'])
        self.assertEqual(plan['groups'][0]['files'], ['tests/test_groupes.py', 'tests/test_framing.py'])
        for bad in ('../secret.py', 'test_a.py;whoami', r'tests\test_gui_v0_3.py', 'test_missing_xyz.py', 'agents.py'):
            with self.assertRaises(ValueError, msg=bad):
                plan_ci_groups.validate_targeted_files(bad, REPO_ROOT)

    def test_lpt_balancing_uses_measured_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            hist = Path(tmp) / 'ci-durations.json'
            files = plan_ci_groups.discover_test_files(REPO_ROOT)
            parallel = [
                f for f in files
                if not f.startswith(plan_ci_groups.GUI_PREFIX)
                and f not in set(plan_ci_groups.ISOLATED_FILES)
            ]
            durations = {f: float((i % 4) + 1) * 10.0 for i, f in enumerate(parallel)}
            hist.write_text(json.dumps({'durations': durations}), encoding='utf-8')
            plan = plan_ci_groups.build_plan(REPO_ROOT, total_runners=4, history_path=hist)
            self.assertEqual(plan['weight_source'], 'junit_measured')
            shard_ests = [g['estimated_measured_s'] for g in plan['groups'] if g['kind'] == 'parallel_shard']
            self.assertEqual(len(shard_ests), 2)
            self.assertLessEqual(abs(shard_ests[0] - shard_ests[1]), 10.0)

    def test_fetch_run_timestamps_and_fallback(self):
        def ok_opener(req, timeout=5.0):
            return _FakeResp(json.dumps({
                'created_at': '2026-12-29T14:00:00Z',
                'run_started_at': '2026-12-29T14:00:12Z',
            }).encode('utf-8'))

        ts = plan_ci_groups.fetch_run_timestamps('krytixx88-prog/AI-Coordinator', '12345', opener=ok_opener)
        self.assertEqual(ts['timing_source'], 'github_api_created_at')
        self.assertAlmostEqual(ts['run_started_at_epoch'] - ts['run_created_at_epoch'], 12.0)

        def fail_opener(req, timeout=5.0):
            raise TimeoutError('offline')

        fb = plan_ci_groups.fetch_run_timestamps('krytixx88-prog/AI-Coordinator', '12345', opener=fail_opener)
        self.assertEqual(fb['timing_source'], 'plan_start_fallback')
        self.assertIsNone(fb['run_created_at_epoch'])

        bad = plan_ci_groups.fetch_run_timestamps('invalid/repo/extra', 'abc', opener=ok_opener)
        self.assertEqual(bad['timing_source'], 'plan_start_fallback')


class NodeidHelperTests(unittest.TestCase):
    def test_environment_stamp_does_not_assert_reuse_and_detects_changes(self):
        before_facts = {'python': '3.12.10', 'packages': [['pytest','9.2.0']]}
        after_facts = {'python': '3.12.11', 'packages': [['pytest','9.2.0']]}
        before = {'facts': before_facts, 'fingerprint': pytest_nodeid_helper.environment_fingerprint(before_facts)}
        after = {'facts': after_facts, 'fingerprint': pytest_nodeid_helper.environment_fingerprint(after_facts)}
        same = pytest_nodeid_helper.execution_environment(before, before)
        moved = pytest_nodeid_helper.execution_environment(before, after)
        self.assertTrue(pytest_nodeid_helper.valid_environment_record(same))
        self.assertTrue(same['stable_observation'])
        self.assertFalse(same['reuse_attested'])
        self.assertTrue(pytest_nodeid_helper.valid_environment_record(moved))
        self.assertFalse(moved['stable_observation'])
        self.assertFalse(pytest_nodeid_helper.valid_environment_record(dict(moved, reuse_attested=True)))
        self.assertFalse(pytest_nodeid_helper.valid_environment_record(dict(moved, stable_observation=True)))
        self.assertFalse(pytest_nodeid_helper.valid_environment_record(dict(moved, after=dict(after, fingerprint='x'))))

    def test_collect_recorder_detects_duplicates_and_errors(self):
        rec = pytest_nodeid_helper.CollectRecorder()
        rec.record_collected([r'tests\test_a.py::test_1[p.1]', './tests/test_a.py::test_1[p.1]', 'test_b.py::test_2'])
        rec.record_collection_error('test_bad.py')
        payload = rec.build_payload(mode='full', collector_group='isolated', exit_code=2, collect_s=1.5)
        self.assertEqual(payload['nodeid_count'], 3)
        self.assertEqual(payload['unique_nodeid_count'], 2)
        self.assertEqual(payload['duplicates'], ['tests/test_a.py::test_1[p.1]'])
        self.assertEqual(payload['collection_errors'], ['test_bad.py'])

    def test_reference_full_collection_covers_all_three_test_roots(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        captured = []
        fake = SimpleNamespace(main=lambda args, plugins: captured.append(args) or 0)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {'pytest': fake}):
            for mode, files in [('full', []), ('targeted', ['tests/test_one.py'])]:
                args = SimpleNamespace(mode=mode, collector_group='isolated', files=files,
                                       output=str(Path(tmp) / 'reference.json'))
                self.assertEqual(pytest_nodeid_helper._run_collect(args), 0)
        self.assertEqual(captured[0][-3:], ['tests', 'executor/tests', 'qualification'])
        self.assertEqual(captured[1][-1:], ['tests/test_one.py'])
        self.assertNotIn('executor/tests', captured[1])

    def test_run_recorder_preserves_failure_and_detects_teardown_error_and_duplicates(self):
        rec = pytest_nodeid_helper.RunRecorder()
        # Normal pass
        rec.record_start('test_a.py::test_ok')
        rec.record_report('test_a.py::test_ok', 'setup', 'passed', 0.1)
        rec.record_report('test_a.py::test_ok', 'call', 'passed', 0.4)
        rec.record_report('test_a.py::test_ok', 'teardown', 'passed', 0.1)
        # Teardown error upgrades passed -> error
        rec.record_start('test_a.py::test_td')
        rec.record_report('test_a.py::test_td', 'setup', 'passed', 0.1)
        rec.record_report('test_a.py::test_td', 'call', 'passed', 0.2)
        rec.record_report('test_a.py::test_td', 'teardown', 'failed', 0.1)
        # Setup skip
        rec.record_start('test_a.py::test_skip')
        rec.record_report('test_a.py::test_skip', 'setup', 'skipped', 0.05)
        # A second execution of the same item, not a subtest.
        rec.record_start('test_a.py::test_ok')
        rec.record_report('test_a.py::test_ok', 'call', 'passed', 0.2)

        payload = rec.build_payload(group='shard-1', exit_code=1, pytest_s=2.0)
        self.assertEqual(payload['nodeids']['test_a.py::test_ok']['outcome'], 'passed')
        self.assertAlmostEqual(payload['nodeids']['test_a.py::test_ok']['duration_s'], 0.8)
        self.assertEqual(payload['nodeids']['test_a.py::test_td']['outcome'], 'error')
        self.assertEqual(payload['nodeids']['test_a.py::test_skip']['outcome'], 'skipped')
        self.assertEqual(payload['duplicate_nodeids'], ['test_a.py::test_ok'])
        self.assertEqual(payload['outcomes'], {'passed': 1, 'failed': 0, 'errors': 1, 'skipped': 1})


    def test_subtest_reports_do_not_count_as_duplicate_execution(self):
        rec = pytest_nodeid_helper.RunRecorder()
        nid = 'test_a.py::TestCases::test_subtests'
        rec.record_start(nid)
        rec.record_report(nid, 'setup', 'passed', 0.1)
        for outcome in ('passed', 'failed', 'passed'):
            rec.record_report(nid, 'call', outcome, 0.1)
        rec.record_report(nid, 'teardown', 'passed', 0.1)
        payload = rec.build_payload(group='shard-1', exit_code=1, pytest_s=1.0)
        self.assertEqual(payload['unique_nodeid_count'], 1)
        self.assertEqual(payload['nodeid_count'], 1)
        self.assertEqual(payload['duplicate_nodeids'], [])
        self.assertEqual(payload['nodeids'][nid]['outcome'], 'failed')

    def test_duplicate_setup_skip_is_detected(self):
        rec = pytest_nodeid_helper.RunRecorder()
        nid = 'test_a.py::test_skip'
        for _ in range(2):
            rec.record_start(nid)
            rec.record_report(nid, 'setup', 'skipped', 0.1)
        payload = rec.build_payload(group='shard-1', exit_code=0, pytest_s=1.0)
        self.assertEqual(payload['duplicate_nodeids'], [nid])
        self.assertEqual(payload['nodeid_count'], 2)


    def _partial_recorder(self, phases, *, started=True, expected='unknown'):
        rec = pytest_nodeid_helper.RunRecorder()
        nid = 'test_a.py::test_partial'
        if started:
            rec.record_start(nid)
        for when, outcome in phases:
            rec.record_report(nid, when, outcome, 0.1)
        payload = rec.build_payload(group='shard-1', exit_code=0, pytest_s=1.0)
        self.assertIn(nid, payload['incomplete_nodeids'])
        self.assertEqual(payload['nodeids'][nid]['outcome'], expected)
        self.assertEqual(payload['outcomes']['passed'], 0)

    def test_setup_only_is_not_a_passing_test(self):
        self._partial_recorder([('setup', 'passed')])

    def test_started_without_reports_is_not_lost(self):
        self._partial_recorder([])

    def test_teardown_only_is_not_a_passing_test(self):
        self._partial_recorder([('teardown', 'passed')])

    def test_call_pass_without_teardown_is_not_a_passing_test(self):
        self._partial_recorder([('setup', 'passed'), ('call', 'passed')])

    def test_call_without_start_is_not_a_passing_test(self):
        self._partial_recorder([('setup', 'passed'), ('call', 'passed'), ('teardown', 'passed')], started=False)

    def test_unrecognized_call_outcome_is_not_a_passing_test(self):
        self._partial_recorder([('setup', 'passed'), ('call', 'unexpected'), ('teardown', 'passed')])

    def test_known_failure_survives_partial_execution(self):
        self._partial_recorder([('setup', 'passed'), ('call', 'failed')], expected='failed')


class MergeJunitTests(unittest.TestCase):
    def test_targeted_green_is_explicitly_not_full_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, g1, _ = self._build_fixture(p)
            for path in (mpath, g1 / 'expected-nodeids.json'):
                data = json.loads(path.read_text(encoding='utf-8'))
                data['mode'] = 'targeted'
                path.write_text(json.dumps(data), encoding='utf-8')
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertTrue(summary['ok'])
            self.assertTrue(summary['complete_coverage'])
            self.assertEqual(summary['coverage_scope'], 'selected_files')
            self.assertIn('suite complète non exécutée', merge_junit.format_markdown_summary(summary))

    def _build_fixture(self, tmp: Path, *, timing_source: str = 'github_api_created_at'):
        manifest = {
            'schema_version': 2,
            'mode': 'full',
            'plan_start_epoch': 100.0,
            'plan_end_epoch': 105.0,
            'run_created_at_epoch': 90.0 if timing_source == 'github_api_created_at' else None,
            'run_started_at_epoch': 95.0 if timing_source == 'github_api_created_at' else None,
            'timing_source': timing_source,
            'balance_source': 'groupes.balance',
            'weight_source': 'junit_measured',
            'total_runners_planned': 2,
            'reference_collector_group': 'isolated',
            'groups': [
                {'name': 'isolated', 'kind': 'process_isolated', 'files': ['test_iso.py']},
                {'name': 'shard-1', 'kind': 'parallel_shard', 'files': ['tests/test_s1.py']},
            ],
        }
        mpath = tmp / 'plan-manifest.json'
        mpath.write_text(json.dumps(manifest), encoding='utf-8')
        res = tmp / 'results'
        g1 = res / 'windows-junit-isolated'
        g2 = res / 'windows-junit-shard-1'
        g1.mkdir(parents=True)
        g2.mkdir(parents=True)

        expected = ['test_iso.py::test_i1', 'tests/test_s1.py::test_a[1.2]', 'tests/test_s1.py::test_b']
        (g1 / 'expected-nodeids.json').write_text(json.dumps({
            'schema_version': 1,
            'mode': 'full',
            'collector_group': 'isolated',
            'nodeid_count': len(expected),
            'unique_nodeid_count': len(expected),
            'nodeids': expected,
            'duplicates': [],
            'collection_errors': [],
            'exit_code': 0,
            'collect_s': 2.5,
        }), encoding='utf-8')

        _write_junit(g1 / 'junit-isolated.xml', [('test_iso', 'test_i1', 'passed')])
        _write_executed(g1 / 'executed-isolated.json', 'isolated', {
            'test_iso.py::test_i1': {'outcome': 'passed', 'duration_s': 1.5},
        })
        _write_timing(g1 / 'timing-isolated.json', 'isolated', job_start=115.0, job_end=150.0, prep_s=10.0, collect_s=2.5, pytest_s=22.5)

        _write_junit(g2 / 'junit-shard-1.xml', [
            ('tests.test_s1', 'test_a[1.2]', 'passed'),
            ('tests.test_s1', 'test_b', 'passed'),
        ])
        _write_executed(g2 / 'executed-shard-1.json', 'shard-1', {
            'tests/test_s1.py::test_a[1.2]': {'outcome': 'passed', 'duration_s': 2.0},
            'tests/test_s1.py::test_b': {'outcome': 'passed', 'duration_s': 3.0},
        })
        _write_timing(g2 / 'timing-shard-1.json', 'shard-1', job_start=120.0, job_end=170.0, prep_s=12.0, pytest_s=38.0)
        return mpath, res, g1, g2

    def _identity_fixture(self, tmp):
        mpath, res, g1, g2 = self._build_fixture(tmp)
        ident = {'repository': 'owner/project', 'run_id': 9, 'attempt': 2, 'revision': 'a' * 40}
        for path in (mpath, g1 / 'expected-nodeids.json', g1 / 'executed-isolated.json', g2 / 'executed-shard-1.json'):
            data = json.loads(path.read_text())
            data['ci_identity'] = ident
            path.write_text(json.dumps(data))
        encoded = json.dumps(ident, sort_keys=True, separators=(',', ':'))
        for path in (g1 / 'junit-isolated.xml', g2 / 'junit-shard-1.xml'):
            tree = ET.parse(path)
            for case in tree.iter('testcase'):
                ET.SubElement(case.find('properties'), 'property', {'name': 'ai_coordinator_ci_identity', 'value': encoded})
            tree.write(path, encoding='utf-8')
        return mpath, res, g1, g2, ident

    def _check_ci_identity(self, bad):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, g1, g2, ident = self._identity_fixture(p)
            if bad in ('reference_attempt', 'execution_revision', 'missing_execution', 'other_repository', 'invalid_number'):
                artifact = g1 / 'expected-nodeids.json' if bad == 'reference_attempt' else g2 / 'executed-shard-1.json'
                data = json.loads(artifact.read_text())
                if bad == 'reference_attempt':
                    data['ci_identity']['attempt'] = 1
                elif bad == 'execution_revision':
                    data['ci_identity']['revision'] = 'b' * 40
                elif bad == 'other_repository':
                    data['ci_identity']['repository'] = 'other/project'
                elif bad == 'invalid_number':
                    data['ci_identity']['attempt'] = 2.0
                else:
                    del data['ci_identity']
                artifact.write_text(json.dumps(data))
            elif bad in ('junit_revision', 'missing_junit', 'duplicate_junit'):
                path = g2 / 'junit-shard-1.xml'
                tree = ET.parse(path)
                props = next(tree.iter('testcase')).find('properties')
                prop = next(x for x in props if x.get('name') == 'ai_coordinator_ci_identity')
                if bad == 'junit_revision':
                    prop.set('value', json.dumps(dict(ident, revision='b' * 40), sort_keys=True, separators=(',', ':')))
                elif bad == 'missing_junit':
                    props.remove(prop)
                else:
                    ET.SubElement(props, 'property', dict(prop.attrib))
                tree.write(path, encoding='utf-8')
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertTrue(any('ci_identity' in x for x in summary['reference_collection_issues'] + summary['incomplete_reports']))

    def test_ci_identity_rejects_reference_from_other_attempt(self):
        self._check_ci_identity('reference_attempt')

    def test_ci_identity_rejects_execution_from_other_revision(self):
        self._check_ci_identity('execution_revision')

    def test_ci_identity_rejects_execution_without_identity(self):
        self._check_ci_identity('missing_execution')

    def test_ci_identity_rejects_execution_from_other_repository(self):
        self._check_ci_identity('other_repository')

    def test_ci_identity_rejects_numerically_equal_but_invalid_attempt(self):
        self._check_ci_identity('invalid_number')

    def test_ci_identity_rejects_junit_from_other_revision(self):
        self._check_ci_identity('junit_revision')

    def test_ci_identity_rejects_junit_without_identity(self):
        self._check_ci_identity('missing_junit')

    def test_ci_identity_rejects_duplicate_junit_identity(self):
        self._check_ci_identity('duplicate_junit')

    def test_ci_identity_accepts_consistent_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, _, ident = self._identity_fixture(p)
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertTrue(summary['ok'])
            self.assertTrue(summary['complete_coverage'])

    def test_ci_identity_cannot_certify_artifacts_against_another_current_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, _, ident = self._identity_fixture(p)
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json',
                                                 expected_identity=dict(ident, attempt=3))
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['ci_identity_verified'])
            self.assertFalse(summary['retry_candidates_reliable'])

    def test_ci_identity_current_run_verifies_consistent_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, _, ident = self._identity_fixture(p)
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json',
                                                 expected_identity=ident)
            self.assertTrue(summary['ok'])
            self.assertTrue(summary['ci_identity_verified'])
            self.assertEqual(summary['ci_identity'], ident)

    def test_ci_identity_current_run_rejects_legacy_unbound_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, _ = self._build_fixture(p)
            ident = {'repository': 'owner/project', 'run_id': 9, 'attempt': 2, 'revision': 'a' * 40}
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json',
                                                 expected_identity=ident)
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['ci_identity_verified'])

    def test_clean_pass_verifies_exact_nodeids_and_global_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, _ = self._build_fixture(p)
            hist = p / 'ci-durations.json'
            summary = merge_junit.merge_reports(
                mpath, res, p / 'merged.xml', p / 'summary.json', hist,
                report_start_epoch=178.0, now_epoch=183.0,
            )
            self.assertTrue(summary['ok'])
            self.assertTrue(summary['complete_coverage'])
            self.assertTrue(summary['junit_count_matches'])
            self.assertEqual(summary['expected_nodeids_count'], 3)
            self.assertEqual(summary['observed_nodeids_count'], 3)
            self.assertEqual(summary['queue_before_plan_s'], 10.0)
            self.assertEqual(summary['plan_duration_s'], 5.0)
            self.assertEqual(summary['min_wait_before_runner_s'], 10.0)
            self.assertEqual(summary['max_wait_before_runner_s'], 15.0)
            self.assertEqual(summary['reference_collect_s'], 2.5)
            self.assertEqual(summary['wait_before_report_s'], 8.0)
            self.assertEqual(summary['consolidation_s'], 5.0)
            self.assertEqual(summary['global_wall_clock_s'], 93.0)
            self.assertTrue(hist.is_file())
            self.assertEqual(json.loads(hist.read_text(encoding='utf-8'))['durations'], {
                'test_iso.py': 1.5,
                'tests/test_s1.py': 5.0,
            })

    def test_explicit_partial_execution_invalidates_matching_junit(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            artifact = g2 / 'executed-shard-1.json'
            data = json.loads(artifact.read_text())
            data['incomplete_nodeids'] = ['tests/test_s1.py::test_b']
            artifact.write_text(json.dumps(data))
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertTrue(any('incomplete_nodeids' in issue for issue in summary['incomplete_reports']))

    def test_detects_missing_report_and_missing_nodeid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            (g2 / 'junit-shard-1.xml').unlink()
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', now_epoch=183.0)
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['complete_coverage'])
            self.assertIn('junit-shard-1.xml', summary['missing_reports'])
            self.assertEqual(summary['missing_nodeids_total'], 2)

    def test_detects_duplicate_and_unexpected_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            dup = res / 'windows-junit-shard-1-copy'
            dup.mkdir()
            (dup / 'junit-shard-1.xml').write_bytes((g2 / 'junit-shard-1.xml').read_bytes())
            extra = res / 'windows-junit-ghost'
            extra.mkdir()
            _write_junit(extra / 'junit-ghost.xml', [('t', 'test_g', 'passed')])
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', now_epoch=183.0)
            self.assertFalse(summary['ok'])
            self.assertTrue(any('junit-shard-1.xml' in d for d in summary['duplicate_reports']))
            self.assertIn('junit-ghost.xml', summary['unexpected_reports'])

    def test_detects_duplicate_nodeid_across_runners(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            _write_junit(g2 / 'junit-shard-1.xml', [
                ('test_iso', 'test_i1', 'passed'),
                ('tests.test_s1', 'test_a[1.2]', 'passed'),
                ('tests.test_s1', 'test_b', 'passed'),
            ])
            _write_executed(g2 / 'executed-shard-1.json', 'shard-1', {
                'test_iso.py::test_i1': {'outcome': 'passed', 'duration_s': 0.5},
                'tests/test_s1.py::test_a[1.2]': {'outcome': 'passed', 'duration_s': 2.0},
                'tests/test_s1.py::test_b': {'outcome': 'passed', 'duration_s': 3.0},
            })
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', now_epoch=183.0)
            self.assertFalse(summary['ok'])
            self.assertEqual(summary['duplicate_nodeids'], ['test_iso.py::test_i1'])
            self.assertFalse(summary['junit_count_matches'])

    def test_detects_incomplete_junit_mismatch_and_missing_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, g1, g2 = self._build_fixture(p)
            (g1 / 'expected-nodeids.json').unlink()
            _write_junit(g2 / 'junit-shard-1.xml', [('tests.test_s1', 'test_a[1.2]', 'passed')])
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', now_epoch=183.0)
            self.assertFalse(summary['ok'])
            self.assertIn('missing_reference_collection', summary['reference_collection_issues'])
            self.assertTrue(any('junit_count_mismatch' in item for item in summary['incomplete_reports']))

    def test_detects_unexpected_nodeid_and_failure_keeps_complete_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            # Test failure with exact coverage -> ok=False, complete_coverage=True, history written
            _write_junit(g2 / 'junit-shard-1.xml', [
                ('tests.test_s1', 'test_a[1.2]', 'failed'),
                ('tests.test_s1', 'test_b', 'passed'),
            ])
            _write_executed(g2 / 'executed-shard-1.json', 'shard-1', {
                'tests/test_s1.py::test_a[1.2]': {'outcome': 'failed', 'duration_s': 2.0},
                'tests/test_s1.py::test_b': {'outcome': 'passed', 'duration_s': 3.0},
            }, exit_code=1)
            _write_timing(g2 / 'timing-shard-1.json', 'shard-1', exit_code=1)
            hist = p / 'hist.json'
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', hist, now_epoch=183.0)
            self.assertFalse(summary['ok'])
            self.assertTrue(summary['complete_coverage'])
            self.assertIn('shard-1', summary['failed_groups'])
            self.assertTrue(hist.is_file())
            self.assertEqual(summary['failed_nodeids'], ['tests/test_s1.py::test_a[1.2]'])
            self.assertTrue(summary['retry_candidates_reliable'])
            self.assertEqual(summary['retry_candidate_files'], ['tests/test_s1.py'])
            self.assertEqual(summary['nodeid_results']['tests/test_s1.py::test_b'],
                             [{'group': 'shard-1', 'outcome': 'passed'}])

    def _contradictory_exit_with_known_failure(self, executed_code, timing_code):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            _write_junit(g2 / 'junit-shard-1.xml', [
                ('tests.test_s1', 'test_a[1.2]', 'failed'),
                ('tests.test_s1', 'test_b', 'passed'),
            ])
            _write_executed(g2 / 'executed-shard-1.json', 'shard-1', {
                'tests/test_s1.py::test_a[1.2]': {'outcome': 'failed', 'duration_s': 2.0},
                'tests/test_s1.py::test_b': {'outcome': 'passed', 'duration_s': 3.0},
            }, exit_code=executed_code)
            _write_timing(g2 / 'timing-shard-1.json', 'shard-1', exit_code=timing_code)
            hist = p / 'hist.json'
            hist.write_text('{"existing":true}')
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', hist)
            self.assertFalse(summary['ok'])
            self.assertTrue(summary['complete_coverage'])  # identity evidence is still useful
            self.assertEqual(summary['failed_nodeids'], ['tests/test_s1.py::test_a[1.2]'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertEqual(summary['retry_candidate_files'], [])
            self.assertTrue(summary['execution_status_issues'])
            self.assertEqual(json.loads(hist.read_text()), {'existing': True})
            self.assertIn('Codes de sortie', merge_junit.format_markdown_summary(summary))

    def test_interruption_with_known_failure_is_not_a_valid_retry(self):
        self._contradictory_exit_with_known_failure(2, 2)

    def test_internal_error_with_known_failure_is_not_a_valid_retry(self):
        self._contradictory_exit_with_known_failure(3, 3)

    def test_failed_test_with_successful_exit_is_not_a_valid_retry(self):
        self._contradictory_exit_with_known_failure(0, 0)

    def test_conflicting_execution_and_timing_exit_is_not_a_valid_retry(self):
        self._contradictory_exit_with_known_failure(1, 0)

    def test_conflicting_timing_and_execution_exit_is_not_a_valid_retry(self):
        self._contradictory_exit_with_known_failure(0, 1)

    def _diagnostic_summary(self, modes, *, incomplete=False, mismatch=False, missing_message=False, different_message=False):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, g1, g2 = self._build_fixture(p)
            a, b = 'tests/test_s1.py::test_a[1.2]', 'tests/test_s1.py::test_b'
            _write_junit(g2 / 'junit-shard-1.xml', [
                ('tests.test_s1', 'test_a[1.2]', modes[0]),
                ('tests.test_s1', 'test_b', modes[1]),
            ])
            path = g2 / 'junit-shard-1.xml'
            tree = ET.parse(path)
            for index, case in enumerate(tree.iter('testcase')):
                for finding in list(case):
                    if finding.tag in ('failure', 'error'):
                        finding.set('message', '' if missing_message else 'Exact diagnostic with confidential value' + (str(index) if different_message else ''))
                        finding.set('type', 'ExampleError')
            tree.write(path, encoding='utf-8')
            _write_executed(g2 / 'executed-shard-1.json', 'shard-1', {
                a: {'outcome': modes[0], 'duration_s': 2.0},
                b: {'outcome': 'passed' if mismatch else modes[1], 'duration_s': 3.0},
            }, exit_code=1)
            _write_timing(g2 / 'timing-shard-1.json', 'shard-1', exit_code=1)
            if incomplete:
                (g1 / 'expected-nodeids.json').unlink()
            return merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')

    def test_ci_identical_failure_diagnostics_are_grouped_without_raw_text(self):
        summary = self._diagnostic_summary(('failed', 'failed'))
        self.assertTrue(summary['diagnostic_groups_verified'])
        groups = summary['diagnostic_groups']
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]['nodeids'], ['tests/test_s1.py::test_a[1.2]', 'tests/test_s1.py::test_b'])
        self.assertEqual(groups[0]['outcome'], 'failed')
        self.assertNotIn('confidential value', json.dumps(groups))
        self.assertFalse(groups[0]['correction_automatique'])

    def test_ci_same_text_different_outcome_is_not_same_diagnostic_group(self):
        summary = self._diagnostic_summary(('failed', 'error'))
        self.assertTrue(summary['diagnostic_groups_verified'])
        self.assertEqual({group['outcome'] for group in summary['diagnostic_groups']}, {'failed', 'error'})

    def test_ci_missing_diagnostic_never_groups_unrelated_failures(self):
        summary = self._diagnostic_summary(('failed', 'failed'), missing_message=True)
        self.assertEqual(len(summary['diagnostic_groups']), 2)
        self.assertTrue(all(group['fingerprint'] is None for group in summary['diagnostic_groups']))

    def test_ci_different_diagnostic_text_does_not_group_failures(self):
        summary = self._diagnostic_summary(('failed', 'failed'), different_message=True)
        self.assertEqual(len(summary['diagnostic_groups']), 2)

    def test_ci_partial_report_diagnostics_are_indications_not_verified_causes(self):
        summary = self._diagnostic_summary(('failed', 'failed'), incomplete=True)
        self.assertFalse(summary['diagnostic_groups_verified'])
        self.assertTrue(summary['diagnostic_groups'])
        self.assertTrue(all(not group['correction_automatique'] for group in summary['diagnostic_groups']))

    def test_ci_contradictory_execution_does_not_invent_diagnostic(self):
        summary = self._diagnostic_summary(('failed', 'failed'), mismatch=True)
        self.assertFalse(summary['diagnostic_groups_verified'])
        self.assertEqual([n for group in summary['diagnostic_groups'] for n in group['nodeids']], ['tests/test_s1.py::test_a[1.2]'])

    def test_inconsistent_outcomes_are_not_accepted_for_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            _write_junit(g2 / 'junit-shard-1.xml', [
                ('tests.test_s1', 'test_a[1.2]', 'failed'),
                ('tests.test_s1', 'test_b', 'passed'),
            ])
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertEqual(summary['retry_candidate_files'], [])
            self.assertTrue(any('junit_outcome_mismatch' in issue for issue in summary['incomplete_reports']))

    def test_unexplained_nonzero_exit_is_not_a_test_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            _write_timing(g2 / 'timing-shard-1.json', 'shard-1', exit_code=2)
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertFalse(summary['ok'])
            self.assertTrue(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertEqual(summary['retry_candidate_files'], [])

    def _contradictory_artifact(self, filename, changes):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, g1, g2 = self._build_fixture(p)
            artifact = (g1 if filename == 'expected-nodeids.json' else g2) / filename
            data = json.loads(artifact.read_text(encoding='utf-8'))
            for key, value in changes.items():
                if value is None:
                    data.pop(key, None)
                elif value == 'duplicate_first':
                    data[key].append(data[key][0])
                else:
                    data[key] = value
            artifact.write_text(json.dumps(data), encoding='utf-8')
            history = p / 'hist.json'
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json', history)
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertEqual(summary['retry_candidate_files'], [])
            self.assertFalse(history.exists())

    def test_reference_cannot_silently_deduplicate_the_actual_list(self):
        self._contradictory_artifact('expected-nodeids.json', {'nodeids': 'duplicate_first'})

    def test_reference_count_must_match_nodeids(self):
        self._contradictory_artifact('expected-nodeids.json', {'unique_nodeid_count': 99})

    def test_reference_must_belong_to_planned_mode_and_group(self):
        self._contradictory_artifact('expected-nodeids.json', {'mode': 'targeted', 'collector_group': 'other'})

    def test_executed_report_must_belong_to_its_group(self):
        self._contradictory_artifact('executed-shard-1.json', {'group': 'isolated'})

    def test_timing_report_must_belong_to_its_group(self):
        self._contradictory_artifact('timing-shard-1.json', {'group': 'isolated'})

    def test_executed_count_must_match_nodeids(self):
        self._contradictory_artifact('executed-shard-1.json', {'unique_nodeid_count': 99})

    def test_missing_execution_verdict_is_not_a_success(self):
        self._contradictory_artifact('executed-shard-1.json', {'exit_code': None})

    def test_missing_timing_verdict_is_not_a_success(self):
        self._contradictory_artifact('timing-shard-1.json', {'pytest_exit_code': None})

    def test_junit_failure_must_match_exact_execution_nodeid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            _write_junit(g2 / 'junit-shard-1.xml', [
                ('tests.test_s1', 'test_a[1.2]', 'passed'),
                ('tests.test_s1', 'test_b', 'failed'),
            ])
            _write_executed(g2 / 'executed-shard-1.json', 'shard-1', {
                'tests/test_s1.py::test_a[1.2]': {'outcome': 'failed', 'duration_s': 2.0},
                'tests/test_s1.py::test_b': {'outcome': 'passed', 'duration_s': 3.0},
            }, exit_code=1)
            _write_timing(g2 / 'timing-shard-1.json', 'shard-1', exit_code=1)
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertFalse(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])
            self.assertEqual(summary['retry_candidate_files'], [])

    def _invalid_xml_nodeid(self, mode):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            mpath, res, _, g2 = self._build_fixture(p)
            xml_path = g2 / 'junit-shard-1.xml'
            tree = ET.parse(xml_path)
            cases = list(tree.iter('testcase'))
            prop = cases[1].find('properties/property')
            if mode == 'missing':
                cases[1].remove(cases[1].find('properties'))
            elif mode == 'duplicate':
                prop.set('value', cases[0].find('properties/property').get('value'))
            elif mode == 'unexpected':
                prop.set('value', 'tests/test_s1.py::test_other')
            elif mode == 'multiple':
                ET.SubElement(cases[1].find('properties'), 'property',
                              {'name': 'ai_coordinator_nodeid', 'value': 'tests/test_s1.py::test_other'})
            tree.write(xml_path, encoding='utf-8')
            summary = merge_junit.merge_reports(mpath, res, p / 'merged.xml', p / 'summary.json')
            self.assertFalse(summary['ok'])
            self.assertFalse(summary['complete_coverage'])
            self.assertFalse(summary['retry_candidates_reliable'])

    def test_missing_junit_identity_does_not_confirm_coverage(self):
        self._invalid_xml_nodeid('missing')

    def test_duplicate_junit_identity_does_not_confirm_coverage(self):
        self._invalid_xml_nodeid('duplicate')

    def test_unexpected_junit_identity_does_not_confirm_coverage(self):
        self._invalid_xml_nodeid('unexpected')

    def test_multiple_junit_identity_properties_do_not_confirm_coverage(self):
        self._invalid_xml_nodeid('multiple')


class WorkflowInvariantsTests(unittest.TestCase):
    def test_global_validation_is_manual_only(self):
        text = WORKFLOW_PATH.read_text(encoding='utf-8')
        triggers = text.split('permissions:', 1)[0].split('on:', 1)[1]
        self.assertIn('  workflow_dispatch:', triggers)
        self.assertNotIn('\n  push:', triggers)
        self.assertNotIn('\n  pull_request:', triggers)
        self.assertIn("github.event_name == 'workflow_dispatch'", text)

    def test_workflow_protections_and_s4_constraints(self):
        text = WORKFLOW_PATH.read_text(encoding='utf-8')
        self.assertIn('timeout-minutes: 45', text)
        self.assertIn("default: '4'", text)
        self.assertNotIn("- 'ci/s4-*'", text)
        self.assertIn('permissions:\n  contents: read', text)
        self.assertIn('cancel-in-progress: false', text)
        self.assertIn('QT_QPA_PLATFORM: offscreen', text)
        self.assertNotIn('PYTHONPATH:', text)
        self.assertIn('Verify S4 CI tools', text)
        self.assertIn('python -m ai_coordinator_gui --help', text)
        self.assertIn("runs-on: ${{ matrix.isolated_host == 'true' && 'windows-11-arm' || inputs.windows_image || 'windows-2022' }}", text)
        self.assertIn("ci-durations-${{ inputs.windows_image || 'windows-2022' }}-py312-", text)
        self.assertIn("cache: 'pip'", text)
        self.assertIn('DEVNULL', text)
        self.assertIn('actions/cache/restore@v4', text)
        self.assertIn("github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/developpement' && needs.plan.outputs.mode == 'full'", text)
        self.assertEqual(text.count('github.event.repository.private == false'), 3)
        self.assertIn("needs.plan.outputs.run_tests == 'true'", text)
        self.assertIn("steps.plan.outputs.run_tests == 'false'", text)
        self.assertIn('REFERENCE_FILES', text)
        caller = (WORKFLOW_PATH.parent / 'validation-ciblee.yml').read_text(encoding='utf-8')
        self.assertIn('uses: ./.github/workflows/validation.yml', caller)
        self.assertIn('automatic_scope: true', caller)
        self.assertIn('  push:', caller)
        self.assertIn('  pull_request:', caller)
        self.assertEqual(text.count('persist-credentials: false'), 3)
        # Ensure PowerShell regex has no embedded newline and is anchored with $
        self.assertNotIn("test_[A-Za-z0-9_]+\\.py\n", text)
        self.assertIn(r"^(?:[A-Za-z0-9_-]+/)*test_[A-Za-z0-9_]+\.py$", text)
        # Ensure no double-escaped backslashes leaked into YAML
        self.assertNotIn(r'\\s+', text)
        self.assertNotIn(r'\\.py$', text)


if __name__ == '__main__':
    unittest.main()
