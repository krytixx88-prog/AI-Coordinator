"""Deterministic CI test planner for AI Coordinator (S4 consolidated).

Stdlib only — no business code modified, no pip install needed on the planner job.
Default total Windows runners: 4 (including specialized gui and isolated groups).
Reuses groupes.balance when importable, with an identical LPT fallback otherwise.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from pytest_nodeid_helper import ci_identity_from_env

VALID_TEST_FILE = re.compile(r'^(?:[A-Za-z0-9_-]+/)*test_[A-Za-z0-9_]+\.py$')
VALID_REPO_SLUG = re.compile(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
EXCLUDED_DIRS = {'.git', '.github', '__pycache__', 'node_modules', 'dist', 'build', '.venv', 'venv', 'quarantaine'}

# Specialist groups isolated onto dedicated sequential Windows runners:
# - gui: Qt QApplication singleton / GUI tests
# - isolated: Windows Job Objects, MXC/enclosure walls, global state, loopback server
GUI_PREFIX = 'tests/test_gui_'
ISOLATED_FILES = (
    'executor/tests/test_executor.py',
    'tests/test_agents.py',
    'tests/test_enclosure.py',
    'tests/test_mxc.py',
    'tests/test_quota_failover.py',
    'tests/test_ressources_universelles.py',
)

DEFAULT_TOTAL_RUNNERS = 4
MIN_TOTAL_RUNNERS = 1
MAX_TOTAL_RUNNERS = 8
API_TIMEOUT_S = 5.0


def _lpt_balance(files: list[str], n: int, counts: dict[str, int], history: dict[str, float] | None = None) -> list[list[str]]:
    """Identical deterministic LPT balancing to groupes.balance()."""
    history = history or {}
    known = {
        f: float(history[f])
        for f in files
        if isinstance(history.get(f), (int, float))
        and not isinstance(history.get(f), bool)
        and history[f] >= 0
    }
    tests = sum(counts.get(f, 1) for f in known)
    rate = sum(known.values()) / tests if known and tests else 1.0

    def weight(name: str) -> float:
        return known[name] if name in known else counts.get(name, 1) * rate

    slot_count = max(1, n)
    loads = [0.0] * slot_count
    groups: list[list[str]] = [[] for _ in range(slot_count)]
    for name in sorted(files, key=lambda f: (-weight(f), f)):
        index = loads.index(min(loads))
        groups[index].append(name)
        loads[index] += max(weight(name), 1e-3)
    return [sorted(group) for group in groups if group]


def _load_balance_fn(repo_root: Path):
    """Reuse groupes.balance directly when importable without Windows-only deps."""
    root_str = str(repo_root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    try:
        from groupes import balance as groupes_balance  # type: ignore
        return groupes_balance, 'groupes.balance'
    except Exception:
        return _lpt_balance, 'local_lpt_fallback'


def _parse_iso_epoch(value: object) -> float | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith('Z'):
        text = text[:-1] + '+00:00'
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return round(dt.timestamp(), 3)


def fetch_run_timestamps(
    repo_slug: str,
    run_id: str,
    *,
    opener=urllib.request.urlopen,
    timeout_s: float = API_TIMEOUT_S,
) -> dict[str, float | str | None]:
    """Best-effort fetch of GitHub Actions run created_at/run_started_at on public repos.

    Requires zero extra workflow permissions (falls back cleanly when unreachable).
    """
    empty: dict[str, float | str | None] = {
        'run_created_at_epoch': None,
        'run_started_at_epoch': None,
        'timing_source': 'plan_start_fallback',
    }
    if not VALID_REPO_SLUG.fullmatch((repo_slug or '').strip()):
        return empty
    if not (run_id or '').strip().isdigit():
        return empty
    url = f'https://api.github.com/repos/{repo_slug.strip()}/actions/runs/{run_id.strip()}'
    req = urllib.request.Request(
        url,
        headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'ai-coordinator-ci-s4'},
    )
    try:
        with opener(req, timeout=timeout_s) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
    except (OSError, ValueError, urllib.error.URLError, TimeoutError):
        return empty
    if not isinstance(payload, dict):
        return empty
    created = _parse_iso_epoch(payload.get('created_at'))
    started = _parse_iso_epoch(payload.get('run_started_at'))
    if created is None:
        return empty
    return {
        'run_created_at_epoch': created,
        'run_started_at_epoch': started,
        'timing_source': 'github_api_created_at',
    }


def discover_test_files(repo_root: Path) -> list[str]:
    """Find every test_*.py file deterministically outside excluded directories."""
    found: list[str] = []
    for current, dirs, names in os.walk(repo_root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith('.pytest'))
        rel_dir = Path(current).relative_to(repo_root).as_posix()
        for name in sorted(names):
            if not (name.startswith('test_') and name.endswith('.py')):
                continue
            rel = name if rel_dir == '.' else f'{rel_dir}/{name}'
            if VALID_TEST_FILE.fullmatch(rel):
                found.append(rel)
    return sorted(dict.fromkeys(found))


def validate_targeted_files(raw: str, repo_root: Path) -> list[str]:
    """Validate workflow_dispatch test_files strictly (no traversal, no injection)."""
    tokens = [tok for tok in raw.strip().split() if tok]
    resolved_root = repo_root.resolve()
    result: list[str] = []
    for tok in tokens:
        if '..' in tok or '\\' in tok or not VALID_TEST_FILE.fullmatch(tok):
            raise ValueError(f'Invalid test file: {tok}')
        candidate = (resolved_root / tok).resolve()
        if not candidate.is_relative_to(resolved_root) or not candidate.is_file():
            raise ValueError(f'Test file not found: {tok}')
        if tok not in result:
            result.append(tok)
    if not result:
        raise ValueError('No valid test files specified')
    return result


def count_tests_ast(path: Path) -> int:
    """Static count of test_* functions/methods (zero dependency fallback)."""
    try:
        tree = ast.parse(path.read_text(encoding='utf-8', errors='replace'))
    except SyntaxError:
        return 1
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_'):
            count += 1
    return max(1, count)


def load_duration_history(history_path: Path | None) -> dict[str, float]:
    if not history_path or not history_path.is_file():
        return {}
    try:
        raw = json.loads(history_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    durations = raw.get('durations') if isinstance(raw, dict) else None
    if not isinstance(durations, dict):
        return {}
    clean: dict[str, float] = {}
    for key, value in durations.items():
        if (
            isinstance(key, str)
            and VALID_TEST_FILE.fullmatch(key)
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value >= 0
        ):
            clean[key] = float(value)
    return clean


def parse_runners(raw: str | None) -> int:
    if raw is None or not str(raw).strip():
        return DEFAULT_TOTAL_RUNNERS
    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise ValueError(f'Invalid runners value: {raw!r}') from exc
    if not MIN_TOTAL_RUNNERS <= value <= MAX_TOTAL_RUNNERS:
        raise ValueError(f'runners must be between {MIN_TOTAL_RUNNERS} and {MAX_TOTAL_RUNNERS}, got {value}')
    return value


def build_plan(
    repo_root: Path,
    *,
    test_files_raw: str = '',
    split_targeted: bool = False,
    total_runners: int = DEFAULT_TOTAL_RUNNERS,
    history_path: Path | None = None,
    plan_start_epoch: float | None = None,
    plan_end_epoch: float | None = None,
    run_timestamps: dict[str, float | str | None] | None = None,
) -> dict:
    plan_start = time.time() if plan_start_epoch is None else plan_start_epoch
    all_files = discover_test_files(repo_root)
    history = load_duration_history(history_path)
    balance_fn, balance_source = _load_balance_fn(repo_root)
    ts = run_timestamps or {
        'run_created_at_epoch': None,
        'run_started_at_epoch': None,
        'timing_source': 'plan_start_fallback',
    }

    targeted = bool(test_files_raw.strip())
    if split_targeted and not targeted:
        raise ValueError('Automatic mode requires a nonempty targeted selection')
    if targeted:
        selected = validate_targeted_files(test_files_raw, repo_root)
    if targeted and not split_targeted:
        groups = [{
            'name': 'targeted',
            'kind': 'targeted',
            'files': selected,
            'collect_reference': True,
        }]
        plan_end = time.time() if plan_end_epoch is None else plan_end_epoch
        return {
            'schema_version': 2,
            'mode': 'targeted',
            'plan_start_epoch': round(plan_start, 3),
            'plan_end_epoch': round(plan_end, 3),
            'run_created_at_epoch': ts.get('run_created_at_epoch'),
            'run_started_at_epoch': ts.get('run_started_at_epoch'),
            'timing_source': ts.get('timing_source', 'plan_start_fallback'),
            'balance_source': balance_source,
            'weight_source': 'targeted_single_runner',
            'history_hits': sum(1 for f in selected if f in history),
            'history_total': len(selected),
            'total_files': len(selected),
            'total_runners_requested': 1,
            'total_runners_planned': 1,
            'parallel_shards_planned': 0,
            'reference_collector_group': 'targeted',
            'groups': groups,
        }

    if split_targeted:
        if set(selected) >= set(all_files):
            raise ValueError('Automatic mode cannot run the entire suite')
        # Reuse the specialist grouping, only on the affected subset. No extra shard per class.
        all_files = sorted(selected)
    gui_files = [f for f in all_files if f.startswith(GUI_PREFIX)]
    isolated_set = set(ISOLATED_FILES)
    isolated_files = [f for f in all_files if f in isolated_set and f not in gui_files]
    parallel_files = [f for f in all_files if f not in gui_files and f not in isolated_set]

    specialist_count = int(bool(gui_files)) + int(bool(isolated_files))
    min_required = specialist_count + (1 if parallel_files else 0)
    if min_required == 0:
        raise ValueError('No test files discovered')
    if split_targeted:
        total_runners = min_required
    if total_runners < min_required:
        raise ValueError(
            f'runners={total_runners} is insufficient: minimum {min_required} required '
            f'to keep specialist groups isolated ({specialist_count} specialist + '
            f'{1 if parallel_files else 0} compatible group).'
        )

    counts = {f: count_tests_ast(repo_root / f) for f in parallel_files}
    hits = sum(1 for f in parallel_files if f in history)
    if hits == 0:
        weight_source = 'ast_test_count'
    elif hits == len(parallel_files):
        weight_source = 'junit_measured'
    else:
        weight_source = 'junit_measured_partial_with_ast_fallback'

    groups: list[dict] = []
    if gui_files:
        groups.append({
            'name': 'gui',
            'kind': 'gui_isolated',
            'files': sorted(gui_files),
            'collect_reference': False,
        })
    if isolated_files:
        groups.append({
            'name': 'isolated',
            'kind': 'process_isolated',
            'files': sorted(isolated_files),
            'collect_reference': False,
        })

    parallel_shards = 0
    if parallel_files:
        shard_budget = total_runners - specialist_count
        parallel_shards = min(shard_budget, len(parallel_files))
        balanced = balance_fn(parallel_files, parallel_shards, counts, history)
        for idx, members in enumerate(balanced, 1):
            est_seconds = sum(history[m] for m in members if m in history)
            groups.append({
                'name': f'shard-{idx}',
                'kind': 'parallel_shard',
                'files': members,
                'collect_reference': False,
                'estimated_measured_s': round(est_seconds, 3) if hits else None,
                'ast_test_count': sum(counts[m] for m in members),
            })

    # Host the full reference pytest --collect-only on one existing runner (zero extra runner cost).
    # Prefer the specialist runner with the fewest files (usually `isolated` or `gui`).
    collector = min(groups, key=lambda g: (0 if g['kind'] != 'parallel_shard' else 1, len(g['files']), g['name']))
    collector['collect_reference'] = True

    assigned = [f for g in groups for f in g['files']]
    if sorted(assigned) != all_files or len(assigned) != len(set(assigned)):
        raise RuntimeError('Internal planning error: coverage mismatch across groups')
    if sum(1 for g in groups if g['collect_reference']) != 1:
        raise RuntimeError('Internal planning error: exactly one reference collector required')

    plan_end = time.time() if plan_end_epoch is None else plan_end_epoch
    return {
        'schema_version': 2,
        'mode': 'targeted' if split_targeted else 'full',
        'plan_start_epoch': round(plan_start, 3),
        'plan_end_epoch': round(plan_end, 3),
        'run_created_at_epoch': ts.get('run_created_at_epoch'),
        'run_started_at_epoch': ts.get('run_started_at_epoch'),
        'timing_source': ts.get('timing_source', 'plan_start_fallback'),
        'balance_source': balance_source,
        'weight_source': weight_source,
        'history_hits': hits,
        'history_total': len(parallel_files),
        'total_files': len(all_files),
        'total_runners_requested': total_runners,
        'total_runners_planned': len(groups),
        'parallel_shards_planned': parallel_shards,
        'reference_collector_group': collector['name'],
        'groups': groups,
    }


def authorize_ci_scope(test_files_raw: str, github_actions: bool, event: str) -> None:
    """An empty selection means full: only an explicit manual workflow may request it in CI."""
    if github_actions and not test_files_raw.strip() and event != 'workflow_dispatch':
        raise ValueError('Full Windows validation requires explicit workflow_dispatch; non-manual empty scope refused.')


def group_requires_isolated_host(group: dict) -> bool:
    """Preserve Win11 ARM / Node isolation environment for manually targeted isolated files too."""
    return group.get('kind') == 'process_isolated' or bool(set(group.get('files', ())) & set(ISOLATED_FILES))


SHA = re.compile(r'^[0-9a-f]{40}$')


def changed_paths(repo_root: Path, base: str, head: str) -> list[str] | None:
    """Only a verified ancestor and exact checkout may name an automatic scope."""
    if not SHA.fullmatch(base or '') or not SHA.fullmatch(head or '') or base == '0' * 40:
        return None
    def git(*args):
        return subprocess.check_output(['git', '-C', str(repo_root), *args], timeout=15)
    try:
        if git('rev-parse', 'HEAD').decode('ascii').strip() != head:
            return None
        git('merge-base', '--is-ancestor', base, head)
        raw = git('diff', '--name-only', '-z', '--no-renames', base, head, '--')
        paths = raw.decode('utf-8', 'strict').split(chr(0))
        if paths.pop() != '' or len(paths) != len(set(paths)):
            return None
        if any(not p or p.startswith('/') or '\\' in p or '..' in p.split('/') or ' -> ' in p
               or any(ord(c) < 32 for c in p) for p in paths):
            return None
        return paths
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError, IndexError):
        return None


def _s4_selector(root, changed):
    # Shared plain-stdlib selector; no coordinator, AI agents, UI or Windows runtime imports.
    path = str(Path(root).resolve() / 'src' / 'coordinator')
    sys.path.insert(0, path)
    try:
        from selection_s4 import choisir_tests
        return choisir_tests(root, changed)
    finally:
        sys.path.remove(path)


def select_automatic(repo_root, changed, selector=None):
    """Bound the existing S4 selection: a missing/entire scope is never an automatic full run."""
    available = set(discover_test_files(repo_root))
    def result(files, status, reason, **extra):
        return {'files': sorted(files), 'status': status, 'reason': reason,
                'available_count': len(available), **extra}
    if not changed:
        return result([], 'non_qualifie', 'Difference Git absente ou non attestee; aucun test suppose valide.')
    directly_changed_tests = set(changed) & available
    try:
        verdict = (selector or _s4_selector)(repo_root, changed)
    except (OSError, RuntimeError, TypeError, ValueError, ImportError, AttributeError) as exc:
        # Even if the selector cannot load, never fall back to a global plan.
        module = getattr(exc, 'name', None) if isinstance(exc, ImportError) else None
        # The module identifier is diagnostic evidence; arbitrary messages/paths may contain secrets.
        detail = ' (' + module + ')' if isinstance(module, str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]{0,100}', module) else ''
        return result([], 'non_qualifie', 'Selection S4 indisponible: ' + type(exc).__name__ + detail)
    if (not isinstance(verdict, dict) or verdict.get('portee') not in ('liees','elargie','entiere')
            or not isinstance(verdict.get('tests'), list) or not all(isinstance(t, str) for t in verdict['tests'])
            or len(verdict['tests']) != len(set(verdict['tests'])) or not isinstance(verdict.get('raison'), str)):
        return result([], 'non_qualifie', 'Selection S4 illisible; aucun test suppose valide.')
    requested = set(verdict['tests'])
    reason = verdict['raison']
    if verdict['portee'] == 'entiere' or requested >= available:
        # At most test files explicitly changed in this revision; leave the risk visible.
        selected = directly_changed_tests if directly_changed_tests < available else set()
        return result(selected, 'jalon_requis', reason, s4_scope=verdict['portee'])
    if requested - available:
        return result(requested & available, 'jalon_requis',
                      reason + ' Fichiers hors du perimetre CI: ' + ', '.join(sorted(requested - available)),
                      s4_scope=verdict['portee'])
    return result(requested, 'cible' if requested else 'non_qualifie', reason,
                  s4_scope=verdict['portee'])


def automatic_plan(repo_root, base, head, *, history_path=None, plan_start_epoch=None, run_timestamps=None):
    start = time.time() if plan_start_epoch is None else plan_start_epoch
    choice = select_automatic(repo_root, changed_paths(repo_root, base, head))
    # A targeted plan always uses a strict proper subset and the existing grouping function.
    if choice['files']:
        plan = build_plan(repo_root, test_files_raw=' '.join(choice['files']), split_targeted=True,
                          history_path=history_path, plan_start_epoch=start, run_timestamps=run_timestamps)
    else:
        ts = run_timestamps or {}
        # Deliberately do not call build_plan with an empty list: its manual empty scope means full.
        plan = {'schema_version': 2, 'mode': 'targeted', 'groups': [], 'total_files': 0,
                'total_runners_planned': 0, 'reference_collector_group': '',
                'plan_start_epoch': round(start, 3), 'plan_end_epoch': round(time.time(), 3),
                'timing_source': ts.get('timing_source','plan_start_fallback'),
                'weight_source': 'none', 'balance_source': 'none'}
    plan.update(selection_origin='automatic_s4', selected_files=choice['files'],
                selection_status=choice['status'], selection_reason=choice['reason'],
                diff_base=base, diff_head=head, available_count=choice['available_count'],
                global_qualification=False, s4_scope=choice.get('s4_scope','unknown'))
    return plan


def main() -> int:
    plan_start = time.time()
    parser = argparse.ArgumentParser(description='Plan deterministic CI test groups.')
    parser.add_argument('--root', default='.', help='Repository root path')
    parser.add_argument('--test-files', default=os.environ.get('TEST_FILES', ''), help='Optional targeted test files')
    parser.add_argument(
        '--runners',
        default=os.environ.get('TOTAL_RUNNERS', ''),
        help='Total Windows runners including gui and isolated groups (default 4, max 8)',
    )
    parser.add_argument('--history', default='', help='Optional path to cached ci-durations.json')
    parser.add_argument('--manifest', default='plan-manifest.json', help='Output manifest path')
    parser.add_argument('--github-output', default=os.environ.get('GITHUB_OUTPUT', ''), help='GITHUB_OUTPUT file path')
    parser.add_argument('--skip-github-api', action='store_true', help='Skip fetching run created_at from GitHub API')
    args = parser.parse_args()
    automatic = os.environ.get('CI_AUTOMATIC_SCOPE') == 'true'
    github = os.environ.get('GITHUB_ACTIONS') == 'true'
    event = os.environ.get('GITHUB_EVENT_NAME', '')
    if automatic:
        if not github or event not in ('push', 'pull_request') or args.test_files.strip():
            raise ValueError('Automatic CI requires a push/PR and may not receive manual test input')
    else:
        authorize_ci_scope(args.test_files, github, event)
        if github and event != 'workflow_dispatch':
            raise ValueError('CI push/PR requires automatic S4 scope, not manual test input')

    total_runners = parse_runners(args.runners)
    run_ts = None
    if not args.skip_github_api:
        run_ts = fetch_run_timestamps(
            os.environ.get('GITHUB_REPOSITORY', ''),
            os.environ.get('GITHUB_RUN_ID', ''),
        )
    history = Path(args.history) if args.history else None
    if automatic:
        plan = automatic_plan(Path(args.root), os.environ.get('CI_DIFF_BASE', ''),
                              os.environ.get('GITHUB_SHA', ''), history_path=history,
                              plan_start_epoch=plan_start, run_timestamps=run_ts)
    else:
        plan = build_plan(Path(args.root), test_files_raw=args.test_files, total_runners=total_runners,
                          history_path=history, plan_start_epoch=plan_start, run_timestamps=run_ts)
        plan['selection_origin'] = 'manual'
    identity = ci_identity_from_env(Path(args.root))
    if identity is not None:
        plan['ci_identity'] = identity
    Path(args.manifest).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')

    matrix_include = [
        {
            'group': g['name'],
            'kind': g['kind'],
            'files': ' '.join(g['files']),
            'file_count': len(g['files']),
            'collect_reference': 'true' if g['collect_reference'] else 'false',
            'isolated_host': 'true' if group_requires_isolated_host(g) else 'false',
        }
        for g in plan['groups']
    ]
    if args.github_output:
        with open(args.github_output, 'a', encoding='utf-8') as out:
            out.write(f'matrix={json.dumps({"include": matrix_include}, ensure_ascii=False)}\n')
            out.write(f'mode={plan["mode"]}\n')
            out.write(f'run_tests={"true" if plan["groups"] else "false"}\n')
            reference_files = sorted({f for g in plan['groups'] for f in g['files']}) if plan['mode'] == 'targeted' else []
            out.write(f'reference_files={" ".join(reference_files)}\n')
            out.write(f'total_files={plan["total_files"]}\n')
            out.write(f'group_count={len(plan["groups"])}\n')
            out.write(f'reference_collector_group={plan["reference_collector_group"]}\n')
            out.write(f'plan_start_epoch={plan["plan_start_epoch"]:.3f}\n')
            out.write(f'plan_end_epoch={plan["plan_end_epoch"]:.3f}\n')
            out.write(f'timing_source={plan["timing_source"]}\n')
    if automatic:
        # This is a scope result, not a verdict on tests not run.
        message = (f"### Validation ciblee S4 : {plan['selection_status']}\n\n"
                   f"{plan['total_files']}/{plan['available_count']} fichiers selectionnes.\n\n"
                   f"{plan['selection_reason']}\n\nSuite complete non executee; qualification globale non etablie.\n")
        if summary_path := os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(summary_path, 'a', encoding='utf-8') as out:
                out.write(message)
        print(message)
    print(json.dumps({
        'mode': plan['mode'],
        'total_runners_planned': plan['total_runners_planned'],
        'reference_collector_group': plan['reference_collector_group'],
        'groups': [(g['name'], len(g['files']), g['collect_reference']) for g in plan['groups']],
        'total_files': plan['total_files'],
        'weight_source': plan['weight_source'],
        'balance_source': plan['balance_source'],
        'timing_source': plan['timing_source'],
    }, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
