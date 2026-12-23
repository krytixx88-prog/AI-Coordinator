"""Read project evidence from committed Git objects, never execute project code."""
import subprocess
from pathlib import PurePosixPath

from local_history import prefix

DEFAULT_PATHS = ('AGENTS.md', 'docs/CAHIER_DES_CHARGES.md', 'docs/ROADMAP.md',
                 'docs/ARCHITECTURE.md', 'TASKS.md')

def collect_sources(root, paths=DEFAULT_PATHS, *, max_chars=30000):
    """Return (sources, missing) for one immutable local HEAD snapshot.
    Caller selects the project checkout and any additional relevant code/tests.
    """
    if not isinstance(max_chars, int) or not 1 <= max_chars <= 30000:
        raise ValueError('Invalid source budget')
    def git(*args):
        return subprocess.run(['git', *prefix(root), *args], capture_output=True,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                              timeout=10, check=True)
    revision = git('rev-parse', '--verify', 'HEAD').stdout.decode('ascii').strip()
    sources, missing = {}, []
    remaining = max_chars
    for path in dict.fromkeys(paths):
        if not isinstance(path, str) or not path or '\\' in path or ':' in path:
            raise ValueError('Invalid source path')
        p = PurePosixPath(path)
        if p.is_absolute() or '..' in p.parts or str(p) != path:
            raise ValueError('Invalid source path')
        ref = revision + ':' + path
        try:
            kind = git('cat-file', '-t', ref).stdout.strip()
            if kind != b'blob':
                missing.append(path + ': not a file')
                continue
            size = int(git('cat-file', '-s', ref).stdout)
            if size > remaining:
                missing.append(path + ': source budget exceeded')
                continue
            content = git('cat-file', 'blob', ref).stdout.decode('utf-8')
        except subprocess.CalledProcessError:
            missing.append(path + ': unavailable in snapshot')
            continue
        except UnicodeDecodeError:
            missing.append(path + ': not UTF-8 text')
            continue
        if not content.strip() or '\x00' in content:
            missing.append(path + ': empty or binary')
            continue
        sources[ref] = content
        remaining -= len(content)
    return sources, missing
