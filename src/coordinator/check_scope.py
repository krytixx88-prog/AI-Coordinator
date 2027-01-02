"""Partition automatically added pytest files; no execution or authority granted.

Only explicit, trusted evidence supplied by the coordinator may defer a file.
A CI grouping/prefix alone does not establish that a test requires the host.
"""
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath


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
