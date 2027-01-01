"""Partition automatically added pytest files; no execution or authority granted.

Only explicit, trusted evidence supplied by the coordinator may defer a file.
A CI grouping/prefix alone does not establish that a test requires the host.
"""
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
