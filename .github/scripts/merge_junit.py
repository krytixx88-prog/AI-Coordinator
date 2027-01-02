"""Merge per-group JUnit XML reports, verify exact pytest nodeid coverage,
detect missing/incomplete/duplicate/unexpected reports, and measure global wall time (S4).

Stdlib only — never modifies business code or test files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from pytest_nodeid_helper import (JUNIT_NODEID_PROPERTY, JUNIT_CI_IDENTITY_PROPERTY, ci_identity_from_env,
                                 encode_ci_identity, matching_ci_identity, valid_ci_identity, valid_environment_record)

MAX_REPORT_BYTES = 64_000_000
JUNIT_NAME_RE = re.compile(r'^junit-(.+)\.xml$')
EXECUTED_NAME_RE = re.compile(r'^executed-(.+)\.json$')
TIMING_NAME_RE = re.compile(r'^timing-(.+)\.json$')


def _nodeid_to_file(nodeid: str) -> str:
    return nodeid.split('::', 1)[0].replace('\\', '/').removeprefix('./')


def _case_outcome(case: ET.Element) -> str:
    tags = {child.tag for child in case}
    if 'error' in tags:
        return 'error'
    if 'failure' in tags:
        return 'failed'
    if 'skipped' in tags:
        return 'skipped'
    return 'passed'


def _diagnostic_fingerprint(case, outcome):
    """Fingerprint only explicit JUnit diagnostics; never disclose the message or infer root cause."""
    tag = 'failure' if outcome == 'failed' else 'error'
    findings = [(child.get('type') or '', child.get('message') or '') for child in case.findall(tag)]
    if not findings or not all(message.strip() for _, message in findings):
        return None
    data = json.dumps([outcome, sorted(findings)], ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def _parse_junit_file(path: Path) -> tuple[list[ET.Element], dict]:
    if path.stat().st_size > MAX_REPORT_BYTES:
        raise ValueError(f'Report too large: {path}')
    root = ET.parse(path).getroot()
    if root.tag not in ('testsuite', 'testsuites'):
        raise ValueError(f'Invalid JUnit root tag: {root.tag}')
    cases = list(root.iter('testcase'))
    counts = {'tests': 0, 'passed': 0, 'failed': 0, 'errors': 0, 'skipped': 0, 'time_s': 0.0}
    for case in cases:
        counts['tests'] += 1
        outcome = _case_outcome(case)
        counts['errors' if outcome == 'error' else outcome] += 1
        try:
            dur = max(0.0, float(case.get('time') or 0.0))
        except ValueError:
            dur = 0.0
        counts['time_s'] += dur
    counts['time_s'] = round(counts['time_s'], 3)
    return cases, counts


def _parse_json_file(path: Path) -> dict:
    if path.stat().st_size > MAX_REPORT_BYTES:
        raise ValueError(f'JSON too large: {path}')
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'Expected JSON object in {path}')
    return data


def _build_merged_xml(group_results: list[tuple[str, list[ET.Element], dict]]) -> ET.Element:
    root = ET.Element('testsuites')
    total_tests = total_fail = total_err = total_skip = 0
    total_time = 0.0
    for group_name, cases, counts in group_results:
        suite = ET.SubElement(root, 'testsuite', {
            'name': f'windows-{group_name}',
            'tests': str(counts['tests']),
            'failures': str(counts['failed']),
            'errors': str(counts['errors']),
            'skipped': str(counts['skipped']),
            'time': f"{counts['time_s']:.3f}",
        })
        for case in cases:
            suite.append(case)
        total_tests += counts['tests']
        total_fail += counts['failed']
        total_err += counts['errors']
        total_skip += counts['skipped']
        total_time += counts['time_s']
    root.set('tests', str(total_tests))
    root.set('failures', str(total_fail))
    root.set('errors', str(total_err))
    root.set('skipped', str(total_skip))
    root.set('time', f'{total_time:.3f}')
    return root


def _index_artifacts(results_dir: Path, pattern: re.Pattern[str]) -> dict[str, list[Path]]:
    indexed: dict[str, list[Path]] = {}
    if not results_dir.exists():
        return indexed
    for path in sorted(results_dir.rglob('*')):
        if not path.is_file():
            continue
        match = pattern.fullmatch(path.name)
        if match:
            indexed.setdefault(match.group(1), []).append(path)
    return indexed


def _load_reference_collection(results_dir: Path, manifest: dict) -> tuple[set[str] | None, list[str], float]:
    issues: list[str] = []
    candidates = sorted(p for p in results_dir.rglob('expected-nodeids.json') if p.is_file()) if results_dir.exists() else []
    if not candidates:
        return None, ['missing_reference_collection'], 0.0
    if len(candidates) > 1:
        issues.append(f'duplicate_reference_collection:{len(candidates)}')
    try:
        ref = _parse_json_file(candidates[0])
    except (OSError, ValueError):
        return None, issues + ['unreadable_reference_collection'], 0.0

    raw_nodeids = ref.get('nodeids')
    if not isinstance(raw_nodeids, list) or not all(isinstance(n, str) for n in raw_nodeids):
        return None, issues + ['invalid_reference_nodeids'], 0.0
    if not matching_ci_identity(ref.get('ci_identity'), manifest.get('ci_identity')):
        issues.append('reference_ci_identity_mismatch')
    if ref.get('mode') != manifest.get('mode') or ref.get('collector_group') != manifest.get('reference_collector_group'):
        issues.append('reference_identity_mismatch')
    if len(set(raw_nodeids)) != len(raw_nodeids):
        issues.append('duplicate_reference_nodeids_in_list')
    unique_count, total_count = ref.get('unique_nodeid_count'), ref.get('nodeid_count')
    if (type(unique_count) is not int or unique_count != len(set(raw_nodeids))
            or type(total_count) is not int or total_count < len(raw_nodeids)
            or (not ref.get('duplicates') and total_count != len(raw_nodeids))):
        issues.append('reference_nodeid_count_mismatch')
    collect_s = float(ref.get('collect_s') or 0.0)
    if type(ref.get('exit_code')) is not int or ref['exit_code'] != 0:
        issues.append(f"reference_collect_exit_code:{ref.get('exit_code')}")
    if ref.get('collection_errors'):
        issues.append(f"reference_collection_errors:{len(ref['collection_errors'])}")
    if ref.get('duplicates'):
        issues.append(f"reference_duplicate_nodeids:{len(ref['duplicates'])}")
    if len(raw_nodeids) == 0:
        issues.append('empty_reference_collection')
    return set(raw_nodeids), issues, round(collect_s, 3)


def merge_reports(
    manifest_path: Path,
    results_dir: Path,
    output_xml: Path,
    summary_json: Path,
    history_out: Path | None = None,
    *,
    report_start_epoch: float | None = None,
    now_epoch: float | None = None,
    expected_identity: dict | None = None,
) -> dict:
    report_end = time.time() if now_epoch is None else now_epoch
    report_start = report_end if report_start_epoch is None else report_start_epoch
    manifest = _parse_json_file(manifest_path)
    identity = manifest.get('ci_identity')
    identity_valid = valid_ci_identity(identity)
    planned_groups = manifest['groups']
    planned_names = {g['name'] for g in planned_groups}
    planned_files = [f for g in planned_groups for f in g['files']]

    junit_by_group = _index_artifacts(results_dir, JUNIT_NAME_RE)
    executed_by_group = _index_artifacts(results_dir, EXECUTED_NAME_RE)
    timing_by_group = _index_artifacts(results_dir, TIMING_NAME_RE)

    unexpected_reports = sorted(
        {f'junit-{name}.xml' for name in junit_by_group if name not in planned_names}
        | {f'executed-{name}.json' for name in executed_by_group if name not in planned_names}
        | {f'timing-{name}.json' for name in timing_by_group if name not in planned_names}
    )

    expected_nodeids, ref_issues, ref_collect_s = _load_reference_collection(results_dir, manifest)
    if identity is not None and not identity_valid:
        ref_issues.append('invalid_plan_ci_identity')
    if expected_identity is not None and not matching_ci_identity(expected_identity, identity):
        ref_issues.append('plan_ci_identity_does_not_match_current_run')

    group_results: list[tuple[str, list[ET.Element], dict]] = []
    missing_reports: list[str] = []
    duplicate_reports: list[str] = []
    unreadable_reports: list[str] = []
    incomplete_reports: list[str] = []
    failed_groups: list[str] = []
    execution_status_issues: list[str] = []
    per_group_stats: list[dict] = []

    observed_nodeids: set[str] = set()
    observed_counts: dict[str, int] = {}
    nodeid_results: dict[str, list[dict]] = {}
    diagnostic_groups: dict[tuple, dict] = {}
    duplicate_nodeids: set[str] = set()
    file_durations: dict[str, float] = {}
    observed_files: set[str] = set()

    sum_runner_s = max_runner_s = 0.0
    sum_prep_s = max_prep_s = 0.0
    sum_pytest_s = max_pytest_s = 0.0
    runner_starts: list[float] = []
    runner_ends: list[float] = []
    total_executed_unique = 0

    for group in planned_groups:
        name = group['name']
        assigned_files = set(group['files'])
        j_paths = junit_by_group.get(name, [])
        e_paths = executed_by_group.get(name, [])
        t_paths = timing_by_group.get(name, [])

        group_issues: list[str] = []
        if len(j_paths) > 1:
            duplicate_reports.append(f'junit-{name}.xml ({len(j_paths)}x)')
        if len(e_paths) > 1:
            duplicate_reports.append(f'executed-{name}.json ({len(e_paths)}x)')
        if len(t_paths) > 1:
            duplicate_reports.append(f'timing-{name}.json ({len(t_paths)}x)')

        if not j_paths:
            missing_reports.append(f'junit-{name}.xml')
        if not e_paths:
            missing_reports.append(f'executed-{name}.json')
        if not t_paths:
            incomplete_reports.append(f'{name}:missing_timing_json')

        timing: dict = {}
        if t_paths:
            try:
                timing = _parse_json_file(t_paths[0])
            except (OSError, ValueError):
                unreadable_reports.append(f'timing-{name}.json')
                group_issues.append('unreadable_timing_json')

        if not j_paths or not e_paths:
            per_group_stats.append({
                'group': name,
                'status': 'missing_report',
                'files': len(assigned_files),
                'timing': timing,
                'issues': group_issues,
            })
            continue

        try:
            cases, junit_counts = _parse_junit_file(j_paths[0])
        except (OSError, ET.ParseError, ValueError):
            unreadable_reports.append(f'junit-{name}.xml')
            per_group_stats.append({'group': name, 'status': 'unreadable_junit', 'files': len(assigned_files), 'timing': timing})
            continue

        try:
            executed = _parse_json_file(e_paths[0])
        except (OSError, ValueError):
            unreadable_reports.append(f'executed-{name}.json')
            per_group_stats.append({'group': name, 'status': 'unreadable_executed', 'files': len(assigned_files), 'timing': timing})
            continue

        group_results.append((name, cases, junit_counts))
        if not matching_ci_identity(executed.get('ci_identity'), identity):
            group_issues.append('execution_ci_identity_mismatch')
        if executed.get('group') != name:
            group_issues.append('execution_group_mismatch')
        if timing.get('group') != name:
            group_issues.append('timing_group_mismatch')
        if type(executed.get('exit_code')) is not int:
            group_issues.append('missing_or_invalid_execution_exit_code')
        if type(timing.get('pytest_exit_code')) is not int:
            group_issues.append('missing_or_invalid_timing_exit_code')

        nodeids_map = executed.get('nodeids')
        if not isinstance(nodeids_map, dict):
            unreadable_reports.append(f'executed-{name}.json')
            incomplete_reports.append(f'{name}:invalid_nodeids_map')
            nodeids_map = {}

        unique_count, total_count = executed.get('unique_nodeid_count'), executed.get('nodeid_count')
        if (type(unique_count) is not int or unique_count != len(nodeids_map)
                or type(total_count) is not int or total_count < len(nodeids_map)
                or (not executed.get('duplicate_nodeids') and total_count != len(nodeids_map))):
            group_issues.append('execution_nodeid_count_mismatch')

        group_files_seen: set[str] = set()
        group_outcomes = dict.fromkeys(('passed', 'failed', 'error', 'skipped'), 0)
        for nid, meta in nodeids_map.items():
            if not isinstance(nid, str) or not isinstance(meta, dict):
                group_issues.append('invalid_nodeid_entry')
                continue
            outcome = meta.get('outcome')
            if not isinstance(outcome, str) or outcome not in group_outcomes:
                group_issues.append('invalid_nodeid_outcome:' + nid)
                outcome = 'unknown'
            else:
                group_outcomes[outcome] += 1
            nodeid_results.setdefault(nid, []).append({'group': name, 'outcome': outcome})
            observed_counts[nid] = observed_counts.get(nid, 0) + 1
            if observed_counts[nid] > 1:
                duplicate_nodeids.add(nid)
            observed_nodeids.add(nid)
            rel_file = _nodeid_to_file(nid)
            observed_files.add(rel_file)
            group_files_seen.add(rel_file)
            if rel_file not in assigned_files:
                group_issues.append('unassigned_test_file:' + rel_file)
            try:
                dur = max(0.0, float(meta.get('duration_s') or 0.0))
            except (TypeError, ValueError):
                dur = 0.0
            file_durations[rel_file] = round(file_durations.get(rel_file, 0.0) + dur, 3)

        for dup in executed.get('duplicate_nodeids') or []:
            if isinstance(dup, str):
                duplicate_nodeids.add(dup)

        junit_ids = {}
        expected_property = [encode_ci_identity(identity)] if identity_valid else []
        for case in cases:
            identity_props = [prop.get('value') for prop in case.findall('properties/property')
                              if prop.get('name') == JUNIT_CI_IDENTITY_PROPERTY]
            if identity_props != expected_property:
                group_issues.append('junit_ci_identity_mismatch')
            props = [prop.get('value') for prop in case.findall('properties/property')
                     if prop.get('name') == JUNIT_NODEID_PROPERTY]
            if len(props) != 1 or not props[0]:
                group_issues.append('missing_or_ambiguous_junit_nodeid')
                continue
            nid = props[0]
            if nid in junit_ids:
                group_issues.append('duplicate_junit_nodeid:' + nid)
                continue
            outcome = _case_outcome(case)
            junit_ids[nid] = outcome
            measured = nodeids_map.get(nid)
            if outcome in ('failed', 'error') and isinstance(measured, dict) and measured.get('outcome') == outcome:
                fingerprint = _diagnostic_fingerprint(case, outcome)
                # A missing diagnostic is its own unclassified test, not a shared cause.
                key = (outcome, fingerprint or nid, fingerprint is not None)
                diagnostic = diagnostic_groups.setdefault(key, {
                    'outcome': outcome, 'fingerprint': fingerprint, 'nodeids': set(),
                    'runner_groups': set(), 'correction_automatique': False,
                })
                diagnostic['nodeids'].add(nid)
                diagnostic['runner_groups'].add(name)
        if set(junit_ids) != set(nodeids_map):
            group_issues.append('junit_nodeid_set_mismatch')
        for nid, outcome in junit_ids.items():
            meta = nodeids_map.get(nid)
            if isinstance(meta, dict) and meta.get('outcome') != outcome:
                group_issues.append('junit_nodeid_outcome_mismatch:' + nid)

        total_executed_unique += len(nodeids_map)
        if junit_counts['tests'] != len(nodeids_map):
            group_issues.append(f"junit_count_mismatch:junit={junit_counts['tests']},executed={len(nodeids_map)}")
        for outcome, junit_key in (('passed', 'passed'), ('failed', 'failed'),
                                   ('error', 'errors'), ('skipped', 'skipped')):
            if group_outcomes[outcome] != junit_counts[junit_key]:
                group_issues.append(f'junit_outcome_mismatch:{outcome}')
        if assigned_files and len(nodeids_map) == 0:
            group_issues.append('empty_group_report')
        incomplete_nodeids = executed.get('incomplete_nodeids', [])
        if not isinstance(incomplete_nodeids, list) or not all(isinstance(n, str) for n in incomplete_nodeids):
            group_issues.append('invalid_incomplete_nodeids')
        elif incomplete_nodeids:
            group_issues.append(f'incomplete_nodeids:{len(incomplete_nodeids)}')
        if executed.get('collection_errors'):
            group_issues.append(f"collection_errors:{len(executed['collection_errors'])}")

        if expected_nodeids is not None:
            expected_group_files = {_nodeid_to_file(n) for n in expected_nodeids} & assigned_files
            missing_group_files = sorted(expected_group_files - group_files_seen)
            if missing_group_files:
                group_issues.append(f"missing_group_files:{','.join(missing_group_files[:5])}")

        if group_issues:
            incomplete_reports.extend(f'{name}:{item}' for item in group_issues)

        exit_code = timing.get('pytest_exit_code')
        exec_exit = executed.get('exit_code')
        effective_exit = exec_exit if exec_exit is not None else exit_code
        expected_exit = int(bool(junit_counts['failed'] or junit_counts['errors']))
        if (type(exec_exit) is not int or type(exit_code) is not int
                or exec_exit != expected_exit or exit_code != expected_exit):
            exec_label = exec_exit if type(exec_exit) is int else 'invalid'
            timing_label = exit_code if type(exit_code) is int else 'invalid'
            execution_status_issues.append(f'{name}:execution={exec_label},timing={timing_label},expected={expected_exit}')
        group_failed = bool(
            junit_counts['failed']
            or junit_counts['errors']
            or (effective_exit not in (None, 0))
            or (exit_code not in (None, 0))
        )
        if group_failed:
            failed_groups.append(name)

        job_s = float(timing.get('job_total_s') or 0.0)
        prep_s = float(timing.get('prep_total_s') or 0.0)
        py_s = float(timing.get('pytest_s') or executed.get('pytest_s') or 0.0)
        sum_runner_s += job_s
        max_runner_s = max(max_runner_s, job_s)
        sum_prep_s += prep_s
        max_prep_s = max(max_prep_s, prep_s)
        sum_pytest_s += py_s
        max_pytest_s = max(max_pytest_s, py_s)
        if isinstance(timing.get('job_start_epoch'), (int, float)):
            runner_starts.append(float(timing['job_start_epoch']))
        if isinstance(timing.get('job_end_epoch'), (int, float)):
            runner_ends.append(float(timing['job_end_epoch']))

        per_group_stats.append({
            'group': name,
            'kind': group['kind'],
            'files': len(assigned_files),
            'counts': junit_counts,
            'executed_unique_nodeids': len(nodeids_map),
            'execution_environment': (executed['execution_environment'] if valid_environment_record(executed.get('execution_environment')) else None),
            'pytest_exit_code': effective_exit,
            'timing': timing,
            'issues': group_issues,
        })

    merged = _build_merged_xml(group_results)
    ET.ElementTree(merged).write(output_xml, encoding='utf-8', xml_declaration=True)
    merged_tests = int(merged.get('tests') or 0)

    missing_nodeids = sorted(expected_nodeids - observed_nodeids) if expected_nodeids is not None else []
    unexpected_nodeids = sorted(observed_nodeids - expected_nodeids) if expected_nodeids is not None else []
    missing_files = sorted(f for f in planned_files if f not in observed_files) if expected_nodeids is None else sorted(
        {_nodeid_to_file(n) for n in expected_nodeids} - observed_files
    )

    junit_count_matches = (
        merged_tests == total_executed_unique
        and (expected_nodeids is None or merged_tests == len(expected_nodeids))
    )

    # Global end-to-end timing: queue -> plan -> runner wait -> prep -> collect -> pytest -> report wait -> consolidation
    plan_start = float(manifest.get('plan_start_epoch') or report_start)
    plan_end = float(manifest.get('plan_end_epoch') or plan_start)
    run_created = manifest.get('run_created_at_epoch')
    timing_source = str(manifest.get('timing_source') or 'plan_start_fallback')
    if isinstance(run_created, (int, float)):
        global_origin = float(run_created)
        queue_before_plan_s = round(max(0.0, plan_start - global_origin), 2)
    else:
        global_origin = plan_start
        queue_before_plan_s = None

    plan_duration_s = round(max(0.0, plan_end - plan_start), 2)
    min_wait_runner_s = round(max(0.0, min(runner_starts) - plan_end), 2) if runner_starts else None
    max_wait_runner_s = round(max(0.0, max(runner_starts) - plan_end), 2) if runner_starts else None
    wait_before_report_s = round(max(0.0, report_start - max(runner_ends)), 2) if runner_ends else None
    consolidation_s = round(max(0.0, report_end - report_start), 2)
    global_wall_clock_s = round(max(0.0, report_end - global_origin), 2)

    complete_coverage = (
        not missing_reports
        and not duplicate_reports
        and not unexpected_reports
        and not unreadable_reports
        and not incomplete_reports
        and not ref_issues
        and expected_nodeids is not None
        and not missing_nodeids
        and not unexpected_nodeids
        and not duplicate_nodeids
        and junit_count_matches
        and merged_tests > 0
    )
    ok = (
        complete_coverage
        and not execution_status_issues
        and not failed_groups
        and int(merged.get('failures') or 0) == 0
        and int(merged.get('errors') or 0) == 0
    )

    failed_nodeids = sorted(
        nid for nid, results in nodeid_results.items()
        if any(result['outcome'] in ('failed', 'error') for result in results)
    )
    failure_groups = {
        result['group'] for results in nodeid_results.values() for result in results
        if result['outcome'] in ('failed', 'error')
    }
    # Candidate files are a diagnostic aid, not a sufficient validation plan.
    # No targeted retry recommendation can be trusted after a coverage failure,
    # an unexplained nonzero exit, or an unexpected file.
    retry_candidates_reliable = complete_coverage and not execution_status_issues and set(failed_groups) == failure_groups
    retry_candidate_files = sorted({_nodeid_to_file(nid) for nid in failed_nodeids}) if retry_candidates_reliable else []
    diagnosed = set().union(*(row['nodeids'] for row in diagnostic_groups.values()))
    diagnostics_verified = retry_candidates_reliable and diagnosed == set(failed_nodeids)
    diagnostics = [{**row, 'nodeids': sorted(row['nodeids']), 'runner_groups': sorted(row['runner_groups'])}
                   for _, row in sorted(diagnostic_groups.items())]

    summary = {
        'ci_identity': identity if identity_valid else None,
        'ci_identity_verified': bool(expected_identity is not None and identity_valid and complete_coverage),
        'nodeid_results': dict(sorted(nodeid_results.items())),
        'failed_nodeids': failed_nodeids,
        'diagnostic_groups': diagnostics,
        'diagnostic_groups_verified': diagnostics_verified,
        'retry_candidates_reliable': retry_candidates_reliable,
        'retry_candidate_files': retry_candidate_files,
        'ok': ok,
        'mode': manifest['mode'],
        'coverage_scope': 'entire_suite' if manifest['mode'] == 'full' else 'selected_files',
        'selection_origin': manifest.get('selection_origin','unknown'),
        'selection_status': manifest.get('selection_status'),
        'selection_reason': manifest.get('selection_reason'),
        'diff_base': manifest.get('diff_base'),
        'diff_head': manifest.get('diff_head'),
        'global_qualification': False,  # execution of a suite cannot prove all operational qualification
        'proof_reuse_performed': False,  # no inherited nodeid is counted as a current execution
        'total_runners_planned': manifest.get('total_runners_planned', len(planned_groups)),
        'reference_collector_group': manifest.get('reference_collector_group'),
        'balance_source': manifest.get('balance_source'),
        'weight_source': manifest.get('weight_source'),
        'complete_coverage': complete_coverage,
        'planned_files': len(planned_files),
        'observed_files': len(observed_files),
        'expected_nodeids_count': len(expected_nodeids) if expected_nodeids is not None else None,
        'observed_nodeids_count': len(observed_nodeids),
        'junit_count_matches': junit_count_matches,
        'reference_collection_issues': ref_issues,
        'missing_reports': missing_reports,
        'duplicate_reports': duplicate_reports,
        'unexpected_reports': unexpected_reports,
        'unreadable_reports': unreadable_reports,
        'incomplete_reports': incomplete_reports,
        'missing_nodeids': missing_nodeids,
        'missing_nodeids_total': len(missing_nodeids),
        'unexpected_nodeids': unexpected_nodeids,
        'unexpected_nodeids_total': len(unexpected_nodeids),
        'duplicate_nodeids': sorted(duplicate_nodeids),
        'duplicate_nodeids_total': len(duplicate_nodeids),
        'missing_files': missing_files,
        'failed_groups': failed_groups,
        'execution_status_issues': execution_status_issues,
        'totals': {
            'tests': merged_tests,
            'failures': int(merged.get('failures') or 0),
            'errors': int(merged.get('errors') or 0),
            'skipped': int(merged.get('skipped') or 0),
            'pytest_sum_s': round(float(merged.get('time') or 0.0), 3),
        },
        'timing_source': timing_source,
        'queue_before_plan_s': queue_before_plan_s,
        'plan_duration_s': plan_duration_s,
        'min_wait_before_runner_s': min_wait_runner_s,
        'max_wait_before_runner_s': max_wait_runner_s,
        'reference_collect_s': ref_collect_s,
        'runner_prep_sum_s': round(sum_prep_s, 2),
        'runner_prep_max_s': round(max_prep_s, 2),
        'runner_pytest_sum_s': round(sum_pytest_s, 2),
        'runner_pytest_max_s': round(max_pytest_s, 2),
        'runner_job_sum_s': round(sum_runner_s, 2),
        'runner_job_max_s': round(max_runner_s, 2),
        'wait_before_report_s': wait_before_report_s,
        'consolidation_s': consolidation_s,
        'global_wall_clock_s': global_wall_clock_s,
        'measurement_note': (
            "Mesuré jusqu'à la fin de merge_junit.py (l'upload final de l'artefact windows-test-results "
            "s'exécute immédiatement après)."
        ),
        'groups': per_group_stats,
        'slowest_files': [
            {'file': f, 'seconds': s}
            for f, s in sorted(file_durations.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
        ],
    }
    summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

    if history_out is not None and manifest['mode'] == 'full' and complete_coverage and not execution_status_issues:
        history_out.parent.mkdir(parents=True, exist_ok=True)
        history_out.write_text(
            json.dumps({
                'version': 2,
                'updated_at_epoch': report_end,
                'source': 'github_actions_nodeid_durations',
                'durations': dict(sorted(file_durations.items())),
            }, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )
    return summary


def format_markdown_summary(summary: dict) -> str:
    t = summary['totals']
    scope = 'suite complète' if summary['mode'] == 'full' else 'sélection ciblée uniquement — suite complète non exécutée'
    lines = [
        f"## Validation Windows S4 consolidée — {'SUCCÈS' if summary['ok'] else 'ÉCHEC'}",
        '',
        f"- **Portée du résultat** : {scope}.",
        f"- **Mode** : `{summary['mode']}` · **{summary['total_runners_planned']} runners Windows** · équilibrage `{summary['balance_source']}` · poids `{summary['weight_source']}`",
        f"- **Tests JUnit** : {t['tests']} total · {t['failures']} échec(s) · {t['errors']} erreur(s) · {t['skipped']} ignoré(s)",
        f"- **Couverture par identifiant pytest** : {summary['observed_nodeids_count']} / {summary['expected_nodeids_count']} (`complete_coverage={summary['complete_coverage']}`, `junit_count_matches={summary['junit_count_matches']}`)",
        f"- **Temps global ({summary['timing_source']})** : **{summary['global_wall_clock_s']:.1f} s**",
        f"  - attente avant `plan` : {summary['queue_before_plan_s']} s · `plan` : {summary['plan_duration_s']:.1f} s",
        f"  - attente avant runners Windows : min {summary['min_wait_before_runner_s']} s / max {summary['max_wait_before_runner_s']} s",
        f"  - préparation runner max : {summary['runner_prep_max_s']:.1f} s (cumulée : {summary['runner_prep_sum_s']:.1f} s) · collecte référence : {summary['reference_collect_s']:.1f} s",
        f"  - pytest max : {summary['runner_pytest_max_s']:.1f} s (cumulé : {summary['runner_pytest_sum_s']:.1f} s) · job runner max : {summary['runner_job_max_s']:.1f} s",
        f"  - attente avant `report` : {summary['wait_before_report_s']} s · consolidation : {summary['consolidation_s']:.1f} s",
    ]
    if summary.get('selection_origin') == 'automatic_s4':
        lines.insert(3, f"- S4 automatique : {summary.get('selection_status')} — {summary.get('selection_reason')}. Qualification globale non établie.")
    if summary.get('ci_identity'):
        ident = summary['ci_identity']
        lines.insert(4, f"- **Trace CI** : run {ident['run_id']} · tentative {ident['attempt']} · révision `{ident['revision']}` · identité {'vérifiée' if summary.get('ci_identity_verified') else 'non vérifiée'}")
    for label, key in (
        ('Anomalies collecte référence', 'reference_collection_issues'),
        ('Rapports manquants', 'missing_reports'),
        ('Rapports dupliqués', 'duplicate_reports'),
        ('Rapports inattendus', 'unexpected_reports'),
        ('Rapports illisibles', 'unreadable_reports'),
        ('Rapports incomplets', 'incomplete_reports'),
        ('Groupes en échec', 'failed_groups'),
        ('Codes de sortie non concordants ou inexpliqués', 'execution_status_issues'),
    ):
        if summary.get(key):
            lines.append(f"- **{label}** : {', '.join(summary[key][:20])}")
    if summary.get('diagnostic_groups'):
        lines.append(f"- **Diagnostics groupés** : {len(summary['diagnostic_groups'])} groupe(s) par signature explicite ; "
                     f"preuves {'reconciliées' if summary.get('diagnostic_groups_verified') else 'partielles'}. "
                     "L'origine et la correction restent à établir.")
    if summary['missing_nodeids_total']:
        lines.append(f"- **Identifiants pytest manquants ({summary['missing_nodeids_total']})** : {', '.join(summary['missing_nodeids'][:10])}")
    if summary['unexpected_nodeids_total']:
        lines.append(f"- **Identifiants pytest inattendus ({summary['unexpected_nodeids_total']})** : {', '.join(summary['unexpected_nodeids'][:10])}")
    if summary['duplicate_nodeids_total']:
        lines.append(f"- **Identifiants pytest dupliqués ({summary['duplicate_nodeids_total']})** : {', '.join(summary['duplicate_nodeids'][:10])}")
    lines.extend([
        '',
        '| Groupe | Fichiers | JUnit | Nodeids uniques | Échecs/Erreurs | Ignorés | Prép. (s) | pytest (s) | Job (s) | Exit |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ])
    for g in summary['groups']:
        tm = g.get('timing') or {}
        c = g.get('counts') or {}
        lines.append(
            f"| `{g['group']}` | {g['files']} | {c.get('tests', '-')} | {g.get('executed_unique_nodeids', '-')} | "
            f"{(c.get('failed', 0) + c.get('errors', 0)) if c else '-'} | {c.get('skipped', '-')} | "
            f"{tm.get('prep_total_s', '-')} | {tm.get('pytest_s', '-')} | {tm.get('job_total_s', '-')} | "
            f"{g.get('pytest_exit_code', '-')} |"
        )
    if summary['slowest_files']:
        lines.extend(['', '### Fichiers les plus lents (mesurés par nodeid)', ''])
        for row in summary['slowest_files'][:10]:
            lines.append(f"- `{row['file']}` : {row['seconds']:.2f} s")
    lines.extend(['', f"_{summary['measurement_note']}_"])
    return '\n'.join(lines) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser(description='Merge JUnit reports and verify exact nodeid coverage.')
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--results-dir', required=True)
    parser.add_argument('--output-xml', default='validation-results.xml')
    parser.add_argument('--summary-json', default='validation-summary.json')
    parser.add_argument('--history-out', default='')
    parser.add_argument('--report-start-epoch', default=os.environ.get('REPORT_START_EPOCH', ''))
    parser.add_argument('--github-summary', default=os.environ.get('GITHUB_STEP_SUMMARY', ''))
    args = parser.parse_args()

    rs_epoch = None
    if str(args.report_start_epoch).strip():
        try:
            rs_epoch = float(str(args.report_start_epoch).strip())
        except ValueError:
            rs_epoch = None

    summary = merge_reports(
        Path(args.manifest),
        Path(args.results_dir),
        Path(args.output_xml),
        Path(args.summary_json),
        Path(args.history_out) if args.history_out else None,
        report_start_epoch=rs_epoch,
        expected_identity=ci_identity_from_env(),
    )
    md = format_markdown_summary(summary)
    print(md)
    if args.github_summary:
        with open(args.github_summary, 'a', encoding='utf-8') as out:
            out.write(md)
    return 0 if summary['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
