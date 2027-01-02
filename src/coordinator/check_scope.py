"""Partition automatically added pytest files; no execution or authority granted.

Only explicit, trusted evidence supplied by the coordinator may defer a file.
A CI grouping/prefix alone does not establish that a test requires the host.
"""
import ast
import hashlib
import json
import os
import re
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath


# Resuming stepwise may deselect tests before the cached failure; reset alone does not.
PYTEST_STEPWISE_SELECTIONS = ('--sw', '--stepwise', '--sw-skip', '--stepwise-skip')


@dataclass(frozen=True)
class Complement:
    command: tuple[str, ...]
    deferred: tuple[tuple[str, str], ...]  # (file, reason); not executed, never passed


def context_flags(original: Sequence[str]) -> tuple[str, ...]:
    """Carry proven execution-context flags, not selectors of the original tests.

    Do not copy arbitrary options, plugin loads or paths. The automatic command
    already fixes its root directory. Pytest uses the last import-mode option.
    """
    mode = None
    no_cache = False
    i = 0
    while i < len(original):
        word = original[i]
        if word == '--':
            break
        if word == '--import-mode' and i + 1 < len(original):
            i += 1
            mode = original[i]
        elif word.startswith('--import-mode='):
            mode = word.partition('=')[2]
        elif word == '-p' and i + 1 < len(original):
            i += 1
            no_cache |= original[i] == 'no:cacheprovider'
        elif word == '-pno:cacheprovider':
            no_cache = True
        i += 1
    out = []
    if mode in ('prepend', 'append', 'importlib'):
        out.append('--import-mode=' + mode)
    if no_cache:
        out.extend(('-p', 'no:cacheprovider'))
    return tuple(out)


def _file(value: str) -> str:
    """Canonical project-relative pytest file, not a command-line option."""
    value = value.replace('\\', '/')
    p = PurePosixPath(value)
    if (p.is_absolute() or not p.parts or
            p.parts[0].startswith(('-', '@')) or
            any(part == '..' or ':' in part for part in p.parts)
            or not p.name.startswith('test_') or p.suffix != '.py'):
        raise ValueError('not a project-relative pytest file: ' + value)
    return p.as_posix()


def partition_complement(head: Sequence[str], original: Sequence[str],
                         files: Sequence[str], host_files: Mapping[str, str] | None = None) -> Complement:
    """Build the enclosed complement and explicitly report host-only deferrals.

    host_files is an explicit mapping of exact project-relative paths to
    verifiable capability/qualification reasons, not a filename heuristic.
    The caller must expose deferred files as non-executed / pending proof,
    retain the original user command unchanged, and never execute them
    outside an enclosure based on this classification alone.
    """
    proven = {}
    for name, reason in (host_files or {}).items():
        if isinstance(reason, str) and reason.strip():
            proven[_file(name)] = reason.strip()
    inside, deferred = [], []
    for name in dict.fromkeys(map(_file, files)):
        if name in proven:
            deferred.append((name, proven[name]))
        else:
            inside.append(name)
    command = (*head, '-q', *context_flags(original), '--rootdir=.', *inside) if inside else ()
    return Complement(command, tuple(deferred))


_GIT_INIT_WALL = re.compile(r"cannot lock ref 'HEAD': unable to create directory for [^\r\n]+/\.git/HEAD(?:\r?\n|$)")
_GIT_SETUP_SECTION = re.compile(r'^-+ Git fixture diagnostic \(JSON\) -+\s*$', re.M)
_GIT_PROBE_PREFIX = 'AIC_GIT_INIT_PROBE_JSON '
GIT_INIT_PROBE = """import json,os,subprocess,tempfile
if any(os.path.isfile(name) for name in ('git.exe','git.cmd','git.bat','git.com')):
    raise SystemExit(2)
# Do not discover a project-supplied executable through the current directory.
git=next((os.path.join(d,'git.exe') for d in os.environ.get('PATH','').split(os.pathsep)
          if os.path.isabs(d) and os.path.isfile(os.path.join(d,'git.exe'))),None)
if not git:
    raise SystemExit(2)
with tempfile.TemporaryDirectory(prefix='aic-git-capability-') as directory:
    done=subprocess.run([git,'-C',directory,'init'],capture_output=True,timeout=10)
    print('AIC_GIT_INIT_PROBE_JSON '+json.dumps({'rc':done.returncode,'stderr':done.stderr.decode('utf-8','replace')},ensure_ascii=True))
"""


def _git_init_wall(value):
    return isinstance(value, dict) and type(value.get('rc')) is int and value['rc'] == 1 and isinstance(value.get('stderr'), str) and bool(_GIT_INIT_WALL.search(value['stderr']))


def git_init_setup_failures(output, failed):
    """Candidates only: exact node IDs, setup phase and git init diagnostic.

    This is not a classification until an independent operation on the same
    enclosed process confirms the same capability failure. No test is passed.
    """
    found = {}
    for match in _GIT_SETUP_SECTION.finditer(output or ''):
        row = (output[match.end():].lstrip('\r\n').splitlines() or [''])[0]
        if len(row) > 16000:
            continue
        try:
            value = json.loads(row)
        except (ValueError, TypeError):
            continue
        if not isinstance(value, dict) or not isinstance(value.get('nodeid'), str) or value['nodeid'] not in failed:
            continue
        found.setdefault(value['nodeid'], []).append(value)
    return sorted(node for node, rows in found.items() if len(rows) == 1
                  and rows[0].get('phase') == 'setup' and rows[0].get('operation') == 'init'
                  and _git_init_wall(rows[0]))


def git_init_probe_confirms(output, returncode):
    """The probe itself must finish and explicitly observe the Git lock failure."""
    lines = [line[len(_GIT_PROBE_PREFIX):] for line in (output or '').splitlines() if line.startswith(_GIT_PROBE_PREFIX)]
    if returncode != 0 or len(lines) != 1 or len(lines[0]) > 16000:
        return False
    try:
        return _git_init_wall(json.loads(lines[0]))
    except (ValueError, TypeError):
        return False

# Separate evidence: old product with candidate tests, never an old baseline.
@dataclass(frozen=True)
class GitTreeEntry:
    mode: str
    oid: str
    kind: str = 'blob'


@dataclass(frozen=True)
class OverlayTest:
    path: str
    before: bytes | None
    candidate: bytes
    candidate_oid: str


@dataclass(frozen=True)
class RedGreenPlan:
    base: str
    head: str
    argv: tuple[str, ...]
    fingerprint: tuple
    count: int
    tests: tuple[OverlayTest, ...]


@dataclass(frozen=True)
class OverlayMaterial:
    path: str
    data: bytes
    sha256: str


_REPLAY_UNCERTAIN = ('incomplet', 'enceinte', 'droits', 'non_verifies', 'origine_non_verifiee',
                     'comparaison_non_verifiee', 'git_setup_blocked', 'deferred', 'partial',
                     'conserves', 'reutilise', 'reused', 'groupes', 'tool')
_REPLAY_TOTAL = re.compile(r'^=*\s*((?:\d+ \w+(?:, )?)+) in [\d.]+s(?:\s|$)', re.M)


def _replay_path(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_./-]+', value):
        raise ValueError('ambiguous overlay path')
    path = PurePosixPath(value)
    if (path.as_posix() != value or not path.parts or path.is_absolute()
            or any(p in ('.', '..') or p.startswith(('.', '-', '@')) or p.endswith('.')
                   or PureWindowsPath(p).is_reserved() for p in path.parts)):
        raise ValueError('non-canonical overlay path')
    return path


def _blob_hash(data, oid):
    if not isinstance(data, bytes) or len(data) > 160_000 or not isinstance(oid, str):
        raise ValueError('unbounded or unreadable test blob')
    method = hashlib.sha1 if len(oid) == 40 else hashlib.sha256 if len(oid) == 64 else None
    if method is None or method(b'blob ' + str(len(data)).encode() + b'\0' + data, usedforsecurity=False).hexdigest() != oid:
        raise ValueError('test blob identity mismatch')
    return data


def _replay_command(argv):
    """Ordinary explicit files with known context flags only; retain argv unchanged."""
    if not isinstance(argv, (list, tuple)) or not argv or not all(isinstance(w, str) for w in argv):
        raise ValueError('exact pytest argv unavailable')
    first = PureWindowsPath(argv[0]).stem.lower()
    if first == 'pytest':
        words = iter(argv[1:])
    elif re.fullmatch(r'(?:python(?:[0-9]+(?:\.[0-9]+)?)?|py)', first) and tuple(argv[1:3]) == ('-m', 'pytest'):
        words = iter(argv[3:])
    else:
        raise ValueError('not an ordinary pytest command')
    files, seen = [], set()
    for word in words:
        if word in ('-q', '-v', '--rootdir=.'):
            key = 'verbosity' if word != '--rootdir=.' else 'root'
        elif word == '--import-mode' or word.startswith('--import-mode='):
            value = next(words, None) if word == '--import-mode' else word.partition('=')[2]
            if value not in ('prepend', 'append', 'importlib'):
                raise ValueError('unknown import mode')
            key = 'import'
        elif word == '-p' or word == '-pno:cacheprovider':
            if word == '-p' and next(words, None) != 'no:cacheprovider':
                raise ValueError('unknown plugin')
            key = 'cache'
        else:
            _replay_path(word)
            if _file(word) != word:
                raise ValueError('not a canonical test file')
            files.append(word)
            continue
        if key in seen:
            raise ValueError('ambiguous repeated pytest options')
        seen.add(key)
    if not files or len(files) > 3 or len({p.casefold() for p in files}) != len(files):
        raise ValueError('unbounded or ambiguous test scope')
    return tuple(files)


def stepwise_complement_compatible(argv):
    """Only a plain stepwise command may newly widen the existing complement.

    Reuse the strict command parser without changing the user command or the
    red/green replay policy. Unknown selectors/config/plugin/argfiles keep the
    prior complement behavior; a reset alone is not a partial run.
    """
    if not isinstance(argv, (list, tuple)) or not argv or not all(isinstance(w, str) for w in argv):
        return False
    if not any(w in PYTEST_STEPWISE_SELECTIONS for w in argv[1:]):
        return False
    removable = (*PYTEST_STEPWISE_SELECTIONS, '--sw-reset', '--stepwise-reset', '-x', '--exitfirst', '-rfE')
    plain = [argv[0]]
    for previous, word in zip(argv, argv[1:]):
        if word in removable:
            if previous in ('--import-mode', '-p'):
                return False  # not a flag when used as another option value
            continue
        plain.append(word)
    try:
        _replay_command(plain)
    except ValueError:
        # A regular pathless pytest command may be valid. This inert name is
        # only a parser witness, never a path collected or executed.
        try:
            _replay_command([*plain, 'test___scope__.py'])
        except ValueError:
            return False
    return True

def _replay_counts(output):
    if not isinstance(output, str):
        return None
    totals = _REPLAY_TOTAL.findall(output)
    if len(totals) != 1:
        return None
    counts = {}
    for number, name in re.findall(r'(\d+) (\w+)', totals[0]):
        key = name.rstrip('s')
        if key in counts or key not in ('passed', 'failed', 'warning'):
            return None
        counts[key] = int(number)
    return counts


def _replay_finished(row, status, code, fingerprint):
    return (isinstance(row, dict) and row.get('status') == status and type(row.get('code')) is int
            and row['code'] == code and row.get('empreinte') == list(fingerprint)
            and not any(row.get(k) for k in _REPLAY_UNCERTAIN))


def _test_functions(data):
    try:
        tree = ast.parse(data)
    except (SyntaxError, ValueError, UnicodeError):
        return set()
    return {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')}


def plan_red_green_overlay(*, explicit, base, head, changes, after_commit, after, fingerprint, tree_entry, read_blob):
    """Build a bounded replay from a complete trusted Git diff and green run.

    changes: tuples (status, canonical_path, additions, deletions), no renames.
    tree_entry reads exact commit/path; read_blob retrieves raw Git object bytes.
    Caller must also enforce its protected/sensitive policy. No execution here.
    """
    if (explicit is not True or after_commit != head or base == head
            or not all(isinstance(sha, str) and re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', sha) for sha in (base, head))
            or len(base) != len(head) or not isinstance(fingerprint, (tuple, list))
            or len(fingerprint) != 7 or any(v is None for v in fingerprint)
            or not _replay_finished(after, 'passed', 0, fingerprint) or after.get('asked') or after.get('failed')):
        raise ValueError('exact, explicitly requested before/after replay unavailable')
    argv = after.get('argv')
    selected = _replay_command(argv)
    counts = _replay_counts(after.get('output'))
    if not counts or counts.get('failed') or not 1 <= counts.get('passed', 0) <= 60:
        raise ValueError('complete small green run unavailable')
    if not isinstance(changes, (tuple, list)) or not 2 <= len(changes) <= 4:
        raise ValueError('not a small correction')
    seen, overlay, products, lines = set(), [], 0, 0
    for row in changes:
        if not isinstance(row, (tuple, list)) or len(row) != 4:
            raise ValueError('incomplete diff entry')
        status, name, added, removed = row
        path = _replay_path(name)
        if (status not in ('A', 'M') or name.casefold() in seen or any(type(n) is not int or n < 0 for n in (added, removed))
                or path.suffix != '.py' or any(part.lower() in ('conftest.py', 'setup.py', '__init__.py', 'sitecustomize.py', 'usercustomize.py') for part in path.parts)):
            raise ValueError('configuration, mode or diff outside replay scope')
        seen.add(name.casefold())
        lines += added + removed
        old, new = tree_entry(base, name), tree_entry(head, name)
        if (not isinstance(new, GitTreeEntry) or new.kind != 'blob' or new.mode not in ('100644', '100755')
                or not isinstance(new.oid, str) or not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', new.oid)
                or len(new.oid) != len(head) or (status == 'A' and old is not None)
                or (status == 'M' and (not isinstance(old, GitTreeEntry) or old.kind != 'blob' or old.mode != new.mode
                                      or not isinstance(old.oid, str) or not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', old.oid)
                                      or len(old.oid) != len(base) or old.oid == new.oid))):
            raise ValueError('nonregular or changed Git mode')
        if path.name.startswith('test_'):
            if name not in selected or new.mode != '100644':
                raise ValueError('modified test not exactly covered by green command')
            candidate = _blob_hash(read_blob(new.oid), new.oid)
            before = _blob_hash(read_blob(old.oid), old.oid) if old else None
            if before == candidate or not _test_functions(candidate):
                raise ValueError('unchanged or unrecognized test blob')
            overlay.append(OverlayTest(name, before, candidate, new.oid))
        else:
            if status != 'M' or any(part.lower().startswith('test') or part.lower().endswith('_test.py') for part in path.parts):
                raise ValueError('product addition or unrecognized test change')
            products += 1
    if (not 1 <= products <= 2 or not overlay or set(selected) != {f.path for f in overlay}
            or not 1 <= lines <= 200 or sum(len(f.candidate) for f in overlay) > 160_000):
        raise ValueError('replay diff/scope exceeds the boundary')
    return RedGreenPlan(base, head, tuple(argv), tuple(fingerprint), counts['passed'], tuple(overlay))


def _worktree_bytes(blob, data):
    # core.autocrlf can yield CRLF: permit only exact uniform newline conversion.
    return data == blob or (b'\r' not in blob and data == blob.replace(b'\n', b'\r\n'))


def _copy_root(box):
    origin, home, copy = map(Path, (box.origin, box.home, box.copy))
    if (copy.is_symlink() or home.is_symlink() or getattr(copy, 'is_junction', lambda: False)()
            or getattr(home, 'is_junction', lambda: False)() or copy.name != 'projet'
            or copy.parent != home or not home.name.startswith('enceinte-')
            or copy.resolve(strict=True).parent != home.resolve(strict=True)
            or copy.resolve() == origin.resolve() or (box.sid is None and not box.mxc)):
        raise ValueError('not a live disposable enclosure copy')
    return copy


def _regular_target(root, value, *, absent=False):
    path = root
    for part in _replay_path(value).parts:
        path = path / part
        if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
            raise ValueError('linked overlay path')
    if not path.parent.is_dir() or not path.parent.resolve().is_relative_to(root.resolve()):
        raise ValueError('overlay parent not present in the copy')
    if absent:
        if os.path.lexists(path):
            raise ValueError('new test destination already exists')
    else:
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 320_000:
            raise ValueError('not a bounded regular test file')
    return path


def capture_candidate_tests(plan, box, inspect_copy):
    """Capture real green checkout bytes after a trusted Git HEAD/clean check."""
    root = _copy_root(box)
    if inspect_copy(root) != (plan.head, True):
        raise ValueError('candidate copy identity/cleanliness not established')
    material = []
    for test in plan.tests:
        data = _regular_target(root, test.path).read_bytes()
        if not _worktree_bytes(test.candidate, data):
            raise ValueError('candidate checkout bytes differ from Git test blob')
        material.append(OverlayMaterial(test.path, data, hashlib.sha256(data).hexdigest()))
    return tuple(material)


def _material(plan, material):
    if tuple(item.path for item in material) != tuple(test.path for test in plan.tests):
        raise ValueError('overlay material does not match the plan')
    for test, item in zip(plan.tests, material):
        if not _worktree_bytes(test.candidate, item.data) or hashlib.sha256(item.data).hexdigest() != item.sha256:
            raise ValueError('overlay material identity mismatch')


def apply_candidate_tests(plan, material, box, inspect_copy):
    """Only in the base disposable box; abandon the box on any write failure."""
    from atomic_edit import create_bytes, replace_bytes
    root = _copy_root(box)
    if inspect_copy(root) != (plan.base, True):
        raise ValueError('base copy identity/cleanliness not established')
    _material(plan, material)
    staged = []
    for test, item in zip(plan.tests, material):
        target = _regular_target(root, test.path, absent=test.before is None)
        previous = target.read_bytes() if test.before is not None else None
        if previous is not None and not _worktree_bytes(test.before, previous):
            raise ValueError('base checkout test bytes differ from Git blob')
        staged.append((target, previous, item.data))
    for target, previous, data in staged:
        if previous is None:
            create_bytes(target, data)
        else:
            replace_bytes(target, previous, data)
    if not overlay_bytes_intact(plan, material, box):
        raise ValueError('overlay write not established')


def overlay_bytes_intact(plan, material, box):
    """Verify after both runs; caller separately verifies exact Git status."""
    try:
        _material(plan, material)
        root = _copy_root(box)
        return all(_regular_target(root, item.path).read_bytes() == item.data for item in material)
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def _replay_ids(plan, output):
    from groupes import collected_ids
    ids = collected_ids(output)
    names = {item.path: _test_functions(item.candidate) for item in plan.tests}
    if not ids or len(ids) != plan.count:
        return None
    for node in ids:
        file, sep, function = node.partition('::')
        function = function.partition('[')[0]
        if not sep or file not in names or function not in names[file]:
            return None
    return tuple(ids)


def _assertion_failures(output, failed, report):
    """Match complete summary identities and full JUnit assertion messages."""
    import xml.etree.ElementTree as ET
    from groupes import junit_key
    keys = {junit_key(node): node for node in failed}
    if len(keys) != len(failed):
        return False
    messages = {}
    try:
        # The caller already checked this bounded regular private report.
        for case in ET.parse(report).getroot().iter('testcase'):
            node = keys.get((case.get('classname', ''), case.get('name', '')))
            if node is None:
                continue
            failures = case.findall('failure')
            if node in messages or len(failures) != 1 or case.find('error') is not None or case.find('skipped') is not None:
                return False
            message = failures[0].get('message', '')
            if not re.match(r'(?:assert(?: |$)|AssertionError(?:[: ]|$))', message):
                return False
            messages[node] = message
    except (OSError, ET.ParseError):
        return False
    if set(messages) != failed:
        return False
    seen = set()
    for line in output.splitlines():
        if not line.startswith('FAILED '):
            continue
        rest = line[7:]
        matches = [node for node in failed if rest == node or rest.startswith(node + ' - ')]
        if not matches:
            return False
        node = max(matches, key=len)
        if node in seen:
            return False
        # Narrow terminal summary often truncates just the reason, not the ID.
        # Full JUnit message supplies the reason; explicit contradiction fails.
        reason = rest[len(node) + 3:] if rest != node else ''
        if (reason and not re.match(r'(?:assert(?: |$)|AssertionError(?:[: ]|$))', reason)
                and not (reason.endswith('...') and messages[node].startswith(reason[:-3]))):
            return False
        seen.add(node)
    return seen == failed


def read_overlay_measure(plan, box, material, *, collection, result, report, side, unchanged):
    """Read one report before its box closes, with exact IDs and test body proof.

    The launcher independently verifies the exact Git HEAD/status after running
    (green clean; red changed only by the expected overlay) and passes unchanged.
    """
    from groupes import individual_states, read_junit
    if unchanged is not True or side not in ('green', 'red') or not overlay_bytes_intact(plan, material, box):
        return None
    status, code = ('passed', 0) if side == 'green' else ('failed', 1)
    if (not _replay_finished(collection, 'passed', 0, plan.fingerprint)
            or collection.get('failed') or tuple(collection.get('argv') or ()) != (*plan.argv, '--collect-only')
            or not _replay_finished(result, status, code, plan.fingerprint)
            or tuple(result.get('argv') or ()) != (*plan.argv, '--junitxml=' + str(report))):
        return None
    # The untrusted test may create links in its own box: never let the host
    # open a link or an external destination as a JUnit report.
    try:
        private = Path(box.own) / 'temp'
        if (private.parent != Path(box.home) / 'personnel'
                or any(p.is_symlink() or getattr(p, 'is_junction', lambda: False)()
                       for p in (private, private.parent))
                or not private.resolve(strict=True).is_relative_to(Path(box.home).resolve(strict=True))):
            return None
        relative = Path(report).relative_to(private).as_posix()
        report = _regular_target(private, relative)
    except (OSError, ValueError):
        return None
    ids = _replay_ids(plan, collection.get('output', ''))
    if ids is None:
        return None
    proof = {}
    if read_junit(report, proof=proof) is None:
        return None
    states = individual_states(ids, proof, result.get('output', ''))
    if states is None or set(states.values()) - {'passed', 'failed'}:
        return None
    counts = _replay_counts(result.get('output'))
    failed = {n for n, state in states.items() if state == 'failed'}
    actual = result.get('failed') or []
    if (not counts or counts.get('passed', 0) != len(ids) - len(failed)
            or counts.get('failed', 0) != len(failed) or not isinstance(actual, (tuple, list))
            or not all(isinstance(n, str) for n in actual) or set(actual) != failed or len(actual) != len(failed)
            or (status == 'failed') != bool(failed)
            or failed and not _assertion_failures(result['output'], failed, _regular_target(private, relative))):
        return None
    return {'side': side, 'revision': plan.head if side == 'green' else plan.base,
            'empreinte': list(plan.fingerprint), 'argv': list(plan.argv),
            'overlay_sha256': [item.sha256 for item in material],
            'nodes': list(ids), 'states': states}


def red_green_overlay_evidence(plan, material, *, green, red):
    """Combine the two separately measured boxes, never a delivery verdict."""
    _material(plan, material)
    if not isinstance(green, dict) or not isinstance(red, dict):
        return None
    for side, measured, revision in (('green', green, plan.head), ('red', red, plan.base)):
        if (measured.get('side') != side or measured.get('revision') != revision
                or measured.get('empreinte') != list(plan.fingerprint)
                or measured.get('argv') != list(plan.argv)
                or measured.get('overlay_sha256') != [item.sha256 for item in material]
                or not isinstance(measured.get('nodes'), list) or not isinstance(measured.get('states'), dict)
                or len(measured['nodes']) != plan.count or len(set(measured['nodes'])) != plan.count
                or set(measured['states']) != set(measured['nodes'])
                or set(measured['states'].values()) - ({'passed'} if side == 'green' else {'passed', 'failed'})
                or side == 'red' and 'failed' not in measured['states'].values()):
            return None
    if green['nodes'] != red['nodes']:
        return None
    return {'kind': 'base_with_candidate_tests', 'base': plan.base, 'head': plan.head,
            'argv': list(plan.argv), 'empreinte': list(plan.fingerprint),
            'overlay': [{'path': test.path, 'blob': test.candidate_oid, 'sha256': item.sha256}
                        for test, item in zip(plan.tests, material)],
            'nodes': green['nodes'], 'red': red['states'], 'green': green['states']}

# Before any host Git inspection after an untrusted replay, prove its private
# Git metadata is still the freshly constructed metadata. Bound both IO and
# traversal; on an oversized repository we do not claim this proof.
def overlay_git_metadata_guard(box):
    """Fingerprint a real, unchanged, link-free Git directory, or None."""
    try:
        root = _copy_root(box)
        git = root / '.git'
        if git.is_symlink() or getattr(git, 'is_junction', lambda: False)() or not git.is_dir():
            return None
        # A normal independent clone never needs these references to external
        # metadata or object stores. Do not follow or even read their contents.
        forbidden = {'commondir', 'gitdir', 'config.worktree', 'objects/info/alternates',
                     'objects/info/http-alternates', 'info/grafts'}
        digest = hashlib.sha256()
        entries, total, pending = 0, 0, [git]
        mandatory = {'HEAD', 'config', 'index'}
        found = set()

        def identity(v):
            # On Windows fstat and lstat may expose different creation/change
            # times for the same file. Device, inode, size, mtime and link
            # count establish the handle; the full bytes are hashed below.
            return v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_nlink, v.st_mode
        while pending:
            path = pending.pop()
            rel = path.relative_to(git).as_posix()
            st = path.lstat()
            # Check all reparse kinds, not only symbolic links and junctions.
            if (stat.S_ISLNK(st.st_mode) or getattr(st, 'st_file_attributes', 0) & 0x400
                    or rel.casefold() in forbidden or rel.casefold().endswith('.promisor')):
                return None
            entries += 1
            if entries > 20_000:
                return None
            if stat.S_ISDIR(st.st_mode):
                digest.update(b'D' + rel.encode('utf-8') + b'\0')
                children = []
                with os.scandir(path) as cursor:
                    for e in cursor:
                        children.append(Path(e.path))
                        if entries + len(pending) + len(children) > 20_000:
                            return None
                pending.extend(reversed(sorted(children, key=lambda x: x.name)))
                continue
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                return None
            total += st.st_size
            if total > 128_000_000:
                return None
            content = hashlib.sha256()
            config = b''
            with path.open('rb') as f:
                # A replacement between lstat and open must not be read.
                opened, current = os.fstat(f.fileno()), path.lstat()
                if (identity(opened) != identity(st) or identity(current) != identity(st)
                        or getattr(current, 'st_file_attributes', 0) & 0x400):
                    return None
                for chunk in iter(lambda: f.read(65536), b''):
                    content.update(chunk)
                    if rel == 'config':
                        config += chunk
                        if len(config) > 65536:
                            return None
                if identity(os.fstat(f.fileno())) != identity(st) or identity(path.lstat()) != identity(st):
                    return None
            if rel == 'config' and re.search(
                    rb'(?im)^\s*(?:\[\s*include(?:if)?\b|(?:worktree|fsmonitor|hookspath|attributesfile|excludesfile|partialclone|promisor)\s*=)',
                    config):
                return None
            found.add(rel)
            digest.update(b'F' + rel.encode('utf-8') + b'\0' + content.digest())
        return digest.hexdigest() if mandatory <= found else None
    except (OSError, ValueError, UnicodeError, AttributeError):
        return None
