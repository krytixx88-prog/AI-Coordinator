"""Read-only inventory and deterministic batching for project audits."""
import subprocess
from dataclasses import dataclass
from pathlib import PurePosixPath

TEXT_SUFFIXES = {'.md', '.rst', '.txt', '.py', '.cpp', '.h', '.hpp', '.cs',
                 '.java', '.kt', '.js', '.ts', '.json', '.toml', '.yaml', '.yml',
                 '.ini', '.xml', '.cmake', '.sql', '.ps1', '.sh', '.uplugin'}

@dataclass(frozen=True)
class Source:
    path: str
    oid: str
    size: int
    category: str
    exclusion: str = ''

def _git(root, *args):
    from local_history import prefix
    return subprocess.run(['git', *prefix(root), *args], capture_output=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                          check=True, timeout=30).stdout

def inventory(root):
    """Pin HEAD; list every tracked entry, including explicitly excluded ones."""
    revision = _git(root, 'rev-parse', '--verify', 'HEAD').decode('ascii').strip()
    entries = []
    for record in _git(root, 'ls-tree', '-r', '-z', '-l', revision).split(b'\0'):
        if not record:
            continue
        meta, raw_path = record.split(b'\t', 1)
        mode, kind, oid, size = meta.decode('ascii').split()
        path = raw_path.decode('utf-8', errors='surrogateescape')
        p = PurePosixPath(path)
        parts = p.parts
        category = ('tests' if 'tests' in parts or p.name.startswith('test_')
                    else 'documentation' if p.suffix.lower() in {'.md', '.rst', '.txt'}
                    else 'code')
        reason = ''
        if mode not in {'100644', '100755'} or kind != 'blob':
            reason = 'non_regular_blob'
        elif p.suffix.lower() not in TEXT_SUFFIXES and p.name not in {'Makefile', 'Dockerfile', 'CMakeLists.txt'}:
            reason = 'unsupported_format'
            category = 'resources'
        elif any(0xDC80 <= ord(c) <= 0xDCFF for c in path):
            reason = 'unsupported_path_encoding'
        entries.append(Source(path, oid, int(size) if size != '-' else 0, category, reason))
    return revision, tuple(entries)

def plan_batches(entries, *, max_bytes=30000):
    """Return bounded batches and explicit exclusions; never silently truncate."""
    if type(max_bytes) is not int or not 1 <= max_bytes <= 30000:
        raise ValueError('Invalid source budget')
    categories = {'documentation': 0, 'code': 1, 'tests': 2, 'resources': 3}
    entries = list(entries)
    for entry in entries:
        # Une taille négative fausserait le budget : le lot dépasserait max_bytes.
        if type(entry.size) is not int or entry.size < 0:
            raise ValueError('Invalid source size')
        if entry.category not in categories:
            raise ValueError(f'Unknown source category: {entry.category}')
    batches, excluded, current = [], [], []
    used = 0
    for entry in sorted(entries, key=lambda e: (categories[e.category], e.path)):
        reason = entry.exclusion or ('oversized' if entry.size > max_bytes else '')
        if reason:
            excluded.append((entry.path, reason))
            continue
        if current and used + entry.size > max_bytes:
            batches.append(tuple(current))
            current, used = [], 0
        current.append(entry)
        used += entry.size
    if current:
        batches.append(tuple(current))
    return tuple(batches), tuple(excluded)
