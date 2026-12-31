"""Everything an AI may have written runs in here, whoever wrote it.

Windows itself holds the walls (AppContainer): a process and all its children have an identity of their own,
that no file of the user accepts. They reach a throwaway copy of the project, read-only mirrors of the tools
that run it, and no network. Nothing depends on what an AI was told. When the walls cannot be built, nothing
is run: there is no way around.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import shutil
import stat
import subprocess
import threading
import time
import zipfile
from pathlib import Path
from uuid import uuid4

import mxc
from enclosure_start import NODE_START, PYTHON_START
from local_history import SAFE_GIT, prefix

MIRRORS = Path(os.environ.get('AI_COORDINATOR_MIRRORS') or Path.home() / '.ai-coordinator' / 'moteurs')
MAX_MIRROR = 3_000_000_000
EVERY_BOX = '*S-1-15-2-1'      # any application container: read-only, on the mirrors alone
_lock, _known = threading.RLock(), {}


class NoWalls(OSError):
    """The confinement could not be built: the command was not run."""


def remove_tree(path):
    """Delete a private workspace; Git marks its objects read-only on Windows. Links are removed, never followed."""
    def retry(function, target, _):
        os.chmod(target, stat.S_IWRITE)
        function(target)
    for wait in (.2, .5, 1, None):       # a program just stopped, or an antivirus, may hold a file for an instant
        if not Path(path).is_dir():
            return
        try:
            return shutil.rmtree(path, onexc=retry)
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def _quiet(argv, **options):
    return subprocess.run(argv, capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                          **{'timeout': 120, 'stdin': subprocess.DEVNULL, **options})


def _grant(path, who, rights):
    """Only on what this application has just made for itself: a right is never added to the user's own files."""
    if not (Path(path).name.startswith('enceinte-') or Path(path).parent == MIRRORS) or any(Path(path).iterdir()):
        raise NoWalls(f'droits non modifiés : {path} n’est pas un dossier créé pour cela')
    done = _quiet([str(Path(os.environ.get('SYSTEMROOT', r'C:\Windows')) / 'System32' / 'icacls.exe'), str(path),
                   '/grant', f'{who}:(OI)(CI){rights}', '/q'])
    if done.returncode:
        raise NoWalls(f'droits refusés sur {path}')


def _measure(folder, ignore=None):
    """Count, size and latest change of a tool's folder: enough to know that a mirror is out of date."""
    files = size = 0
    latest, waiting = 0.0, [str(folder)]
    while waiting:
        place = waiting.pop()
        with os.scandir(place) as scanned:
            entries = list(scanned) if ignore else scanned
            excluded = set(ignore(place, [e.name for e in entries])) if ignore else set()
            for entry in entries:
                if entry.name in excluded:
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.name != '__pycache__' and not entry.is_junction():
                        waiting.append(entry.path)
                elif not entry.name.endswith('.pyc'):
                    seen = entry.stat(follow_symlinks=False)
                    files, size, latest = files + 1, size + seen.st_size, max(latest, seen.st_mtime)
        if size > MAX_MIRROR:
            raise NoWalls(f'outil trop volumineux pour être isolé : {folder}')
    return f'{files}-{size}-{latest}'


def _open_to_boxes(folder):
    """Windows and its programs can already be read from any container."""
    places = [os.environ.get(k) for k in ('SYSTEMROOT', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMW6432')]
    return any(p and Path(folder).is_relative_to(p) for p in places)


def mirror(folder, finish=None, salt='', *, node_runtime=False):
    """Read-only copy of a tool, made once and again only when the tool changes. The original is not touched."""
    folder = Path(folder).resolve()
    # A Node distribution already in Program Files may have inaccessible npm JS
    # files. Mirror only its executable and bundled npm, not other installed tools
    # or global packages. Never follow links out of that distribution.
    def ignore(directory, names):
        if not node_runtime:
            return [n for n in names if os.path.isjunction(os.path.join(directory, n))]
        relative = Path(directory).relative_to(folder).parts
        allowed = ({'node.exe', 'npm', 'npm.cmd', 'npx', 'npx.cmd', 'node_modules'} if not relative else
                   {'npm'} if relative == ('node_modules',) else None)
        return [n for n in names if (allowed is not None and n.lower() not in allowed)
                or os.path.islink(os.path.join(directory, n)) or os.path.isjunction(os.path.join(directory, n))]
    if node_runtime:
        salt = 'node-runtime-v1:' + salt
    with _lock:
        kept = _known.get((folder, salt))
        if kept and time.monotonic() - kept[0] < 300 and kept[1].is_dir():
            return kept[1]
        name = hashlib.sha256((os.path.normcase(folder) + (':node-runtime' if node_runtime else '')).encode()).hexdigest()[:10]
        measured = _measure(folder, ignore) if node_runtime else _measure(folder)
        state = hashlib.sha256((measured + PYTHON_START + salt).encode()).hexdigest()[:10]
        target = MIRRORS / f'{name}-{state}'
        if not target.is_dir():
            MIRRORS.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(MIRRORS).free < 5_000_000_000:
                raise NoWalls('moins de 5 Go libres pour isoler les outils')
            making = MIRRORS / f'{name}-{uuid4().hex[:8]}.tmp'
            making.mkdir()
            _grant(making, EVERY_BOX, 'RX')
            shutil.copytree(folder, making, dirs_exist_ok=True, ignore=ignore)
            if finish:
                finish(making)
            try:
                making.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
                remove_tree(making)     # another copy of the application was quicker
            for old in MIRRORS.glob(name + '-*'):
                if old != target and not old.name.endswith('.tmp'):
                    try:
                        remove_tree(old)
                    except OSError:
                        pass            # still in use
        origin = MIRRORS / 'origines' / target.name
        if not origin.is_file():
            origin.parent.mkdir(exist_ok=True)
            origin.write_text(str(folder), encoding='utf-8')
        _known[folder, salt] = (time.monotonic(), target)
        return target


def sweep_mirrors():
    """Copies whose tool no longer exists: a project deleted with its packages would keep its space for ever."""
    for mark in (MIRRORS / 'origines').glob('*'):
        try:
            tool, made = Path(mark.read_text(encoding='utf-8')), MIRRORS / mark.name
            if made.is_dir() and (tool.is_dir() or not Path(tool.anchor).exists()):      # a disk unplugged is not a tool deleted
                continue
            if tool.is_absolute():
                remove_tree(made)
                mark.unlink()
        except (OSError, ValueError):
            continue        # still in use


def _node_home(exe):
    """Use the existing read-only mirror for a native Node distribution, including npm."""
    exe = Path(exe)
    if not (exe.parent / 'node.exe').is_file():
        return None  # a standalone npm shim is not a Node distribution
    made = mirror(exe.parent, node_runtime=True)
    if not (made / 'node.exe').is_file():
        raise NoWalls(f'Node absent du miroir : {made}')
    return made


def _start_file(made):
    packages = made / 'Lib' / 'site-packages'
    if packages.is_dir():
        (packages / '_enceinte.py').write_text(PYTHON_START, encoding='utf-8')
        (packages / '_enceinte.pth').write_text('import _enceinte\n', encoding='utf-8')


def _base(exe):
    """The installation a Python, or its environment, comes from."""
    base = _known.get(('base', exe))
    if base is None:
        done = _quiet([str(exe), '-I', '-S', '-c', 'import sys; print(sys.base_prefix)'], cwd=exe.anchor, timeout=30)
        base = Path(done.stdout.decode('utf-8', 'replace').strip())
        if done.returncode or not (base / 'python.exe').is_file():
            raise NoWalls(f'Python illisible : {exe}')
        _known['base', exe] = base
    return base


def _python(exe):
    """The same Python, environment included, from mirrors."""
    base = _base(exe)
    home = mirror(base, _start_file)
    if not (exe.parent.parent / 'pyvenv.cfg').is_file():
        return home / 'python.exe'
    # Libraries borrowed from another environment: looked at each time, or an old copy would be used, or one that is gone.
    borrowed = {}
    for link in sorted((exe.parent.parent / 'Lib' / 'site-packages').glob('*.pth')):
        for line in link.read_text(encoding='utf-8', errors='replace').splitlines():
            if Path(line.strip()).name == 'site-packages' and Path(line.strip()).is_dir():
                borrowed[line] = str(mirror(line.strip()))

    def finish(made):
        config = made / 'pyvenv.cfg'
        text = re.sub(r'(?m)^home\s*=.*$', lambda _: f'home = {home}', config.read_text(encoding='utf-8', errors='replace'))
        config.write_text(re.sub(r'(?m)^(executable|command)\s*=.*\n?', '', text), encoding='utf-8')
        # Python's own launcher obeys ``home``; those of other tools (uv) name the original Python inside their file.
        own = [p for n in ('python.exe', 'venvlauncher.exe') if (p := base / 'Lib/venv/scripts/nt' / n).is_file()]
        if own:
            shutil.copyfile(own[0], made / 'Scripts' / 'python.exe')
        for link in (made / 'Lib' / 'site-packages').glob('*.pth'):
            lines = link.read_text(encoding='utf-8', errors='replace').splitlines()
            link.write_text('\n'.join(borrowed.get(line, line) for line in lines) + '\n', encoding='utf-8')
        _start_file(made)
    return mirror(exe.parent.parent, finish, salt=f'{home} 2' + ''.join(borrowed.values())) / 'Scripts' / 'python.exe'


class Enclosure:
    """One identity and one throwaway copy for the commands of one check. Use as a context manager."""

    def __init__(self, folder, root=None):
        """``root``: the user's own folder, whose installed Node packages are lent read-only."""
        self.root, self.origin, self.sid, self.name = root, Path(folder), None, 'AICoordinator.' + uuid4().hex
        self.mxc = mxc.enabled()      # on trial: the same commands, their own tools, nothing copied but the project
        self.home = mxc.new_home('enceinte') if self.mxc else self.origin.parent / ('enceinte-' + uuid4().hex[:8])
        self.copy, self.own = self.home / 'projet', self.home / 'personnel'

    def __enter__(self):
        if os.name != 'nt':
            raise NoWalls('disponible seulement sous Windows')
        sid, text = ctypes.c_void_p(), ctypes.c_wchar_p()
        if self.mxc:
            return self._enter_mxc()
        self._sweep()
        try:
            self.home.mkdir(parents=True)
            (MIRRORS / 'profils').mkdir(parents=True, exist_ok=True)
            (MIRRORS / 'profils' / self.name).touch()
            words = [ctypes.c_wchar_p(self.name)] * 3
            if ctypes.WinDLL('userenv').CreateAppContainerProfile(*words, None, 0, ctypes.byref(sid)):
                raise NoWalls('identité isolée refusée par Windows')
            self.sid = sid
            ctypes.WinDLL('advapi32').ConvertSidToStringSidW(sid, ctypes.byref(text))
            _grant(self.home, '*' + text.value, 'M')    # before the copy, which inherits it
            # Windows itself sends the temporary files of a container to the second one.
            for path in (self.own / 'temp', self.own / 'Packages' / self.name.lower() / 'AC' / 'Temp', self.own / 'Roaming'):
                path.mkdir(parents=True)
            (self.own / 'node.js').write_text(NODE_START, encoding='utf-8')
            self._copy()
            self._pytest_default()
            self._packages()
        except BaseException as exc:
            self.close()
            if isinstance(exc, (OSError, subprocess.SubprocessError)) and not isinstance(exc, NoWalls):
                raise NoWalls(str(exc)) from None
            raise
        return self

    def _enter_mxc(self):
        mxc.sweep()
        self.lent = {}
        try:
            mxc.engine()
            (self.own / 'temp').mkdir(parents=True)
            self._copy()
            self._pytest_default()
            installed = Path(self.root or self.origin) / 'node_modules'
            if (self.copy / 'package.json').is_file() and installed.is_dir() and not (self.copy / 'node_modules').exists():
                import _winapi
                _winapi.CreateJunction(str(installed), str(self.copy / 'node_modules'))
                self.lent[installed.resolve()] = True
        except BaseException as exc:
            self.close()
            if isinstance(exc, (OSError, subprocess.SubprocessError)) and not isinstance(exc, NoWalls):
                raise NoWalls(str(exc)) from None
            raise
        return self

    def _command_mxc(self, argv, plain=False, temp=None):
        """The user's own tools, read-only; no sign-in, no relay, no network. ``plain``: started by the engine itself."""
        argv, lent, tools, temp = [str(word) for word in argv], dict(self.lent), [], self._temp(temp)

        def lend(path):
            path = Path(path).resolve()
            if not _open_to_boxes(path) and path != Path(path.anchor) and path != Path.home():
                lent[path] = True
            return path
        if Path(argv[0]).is_absolute() or not ('/' in argv[0] or '\\' in argv[0]):   # else: inside the copy
            found = shutil.which(argv[0])
            if not found:
                raise NoWalls(f'outil introuvable : {argv[0]}')
            exe = Path(found)
            if exe.parent.name == 'WindowsApps' and re.fullmatch(r'python[\d.]*', exe.stem.lower()):
                alt = next((Path(p) for p in os.environ.get('PATH', '').split(os.pathsep)
                            if p and 'WindowsApps' not in p and (Path(p) / 'python.exe').is_file()), None)
                if alt is None:
                    local_py = Path(os.environ.get('LOCALAPPDATA', '')) / 'Python'
                    alt = next((d for d in sorted(local_py.glob('pythoncore-*'), reverse=True)
                                if (d / 'python.exe').is_file()), None) if local_py.is_dir() else None
                exe = (alt / 'python.exe') if alt else (_base(exe) / 'python.exe')
            argv[0] = str(exe)
            place = exe.parent.parent if (exe.parent.parent / 'pyvenv.cfg').is_file() else exe.parent
            lend(place)
            tools.append(exe.parent)
            for python in ([exe] if re.fullmatch(r'python[\d.]*', exe.stem.lower()) else
                           [exe.parent / 'python.exe'] if place != exe.parent else []):
                lend(_base(python))
                for link in (place / 'Lib/site-packages').glob('*.pth'):      # libraries borrowed from another environment
                    for line in link.read_text(encoding='utf-8', errors='replace').splitlines():
                        if Path(line.strip()).name == 'site-packages' and Path(line.strip()).is_dir():
                            lend(line.strip())
        if (self.copy / 'package.json').is_file() and (node := shutil.which('node')):
            tools.append(lend(Path(node).parent))
        if git := shutil.which('git'):
            tools.append(lend(Path(git).parent))
        if Path(argv[0]).suffix.lower() in ('.cmd', '.bat'):
            argv[:1] = [os.environ.get('SYSTEMROOT', r'C:\Windows') + r'\System32\cmd.exe', '/d', '/c', argv[0]]
        env = mxc.environment(self.own, tools) | {
            'PYTHONPATH': os.pathsep.join(str(p) for p in (self.copy / 'src', self.copy) if p.is_dir()),
            'PYTHONUNBUFFERED': '1', 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1',
            'npm_config_cache': str(self.own / 'npm'), **dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), str(temp))}
        hidden = Path(os.environ.get('LOCALAPPDATA') or 'C:/').resolve().parent
        if any(p.name == 'node_modules' and p.is_relative_to(hidden) for p in self.lent):
            env['NODE_OPTIONS'] = '--preserve-symlinks --preserve-symlinks-main'      # Node cannot examine that folder's parents
        return mxc.wrap(argv, self.copy, env, read=lent, write=[self.home], temp=None if plain else temp)

    def _copy(self):
        """A repository of its own, never linked to the first: same commit, same history, other files."""
        env = {**os.environ, 'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_TERMINAL_PROMPT': '0'}
        if not (self.origin / '.git').exists():
            shutil.copytree(self.origin, self.copy, symlinks=True)
            return
        sha = _quiet(['git', '-C', str(self.origin), *SAFE_GIT, 'rev-parse', 'HEAD']).stdout.decode().strip()
        for args in (['clone', '--quiet', '--no-hardlinks', '--no-checkout', str(self.origin), str(self.copy)],
                     ['-C', str(self.copy), 'checkout', '--quiet', '--detach', sha]):
            done = _quiet(['git', *SAFE_GIT, '-c', 'core.longpaths=true', *args], env=env, timeout=300)
            if done.returncode:
                raise NoWalls('copie du projet impossible : ' + done.stderr.decode('utf-8', 'replace').strip()[-200:])

    def _packages(self):
        installed = Path(self.root or self.origin) / 'node_modules'
        if (self.copy / 'package.json').is_file() and installed.is_dir() and not (self.copy / 'node_modules').exists():
            import _winapi
            _winapi.CreateJunction(str(mirror(installed)), str(self.copy / 'node_modules'))

    def _temp(self, temp):
        """The temporary folder of one command: by default the enclosure's own; else a folder inside it, never elsewhere."""
        if temp is None:
            return self.own / 'temp'
        temp = Path(temp)
        if not temp.is_absolute() or not os.path.normcase(os.path.abspath(temp)).startswith(
                os.path.normcase(os.path.abspath(self.own / 'temp')) + os.sep):
            raise NoWalls(f'dossier temporaire hors de l’enceinte : {temp}')
        return temp

    def _pytest_default(self):
        # Create before any untrusted command. No project file, permission,
        # project configuration or external directory is changed.
        (self.own / 'pytest-isole.ini').write_text('[pytest]\n', encoding='utf-8')

    def _pytest_boundary(self, argv):
        """For default pytest at the project root, never discover host configuration."""
        argv = [str(word) for word in argv]
        if not argv:
            return argv
        head = (1 if Path(argv[0]).stem.lower() == 'pytest'
                else 3 if re.fullmatch(r'python[\d.]*|py', Path(argv[0]).stem.lower())
                and len(argv) >= 3 and argv[1:3] == ['-m', 'pytest'] else 0)
        if not head:
            return argv
        # Explicit config, root and subdirectory configurations retain their
        # original semantics. The fallback handles the default project with
        # no configuration; it is not a way to bypass its local config.
        flags = argv[head:]
        if any(w.startswith(('-c', '--config-file', '--confcutdir'))
               or w.startswith('--rootdir') and w != '--rootdir=.' for w in flags):
            return argv
        configs = ('pytest.toml', '.pytest.toml', 'pytest.ini', '.pytest.ini',
                   'pyproject.toml', 'tox.ini', 'setup.cfg')
        if any((self.copy / name).exists() or (self.copy / name).is_symlink() for name in configs):
            return argv
        # A supplied file/directory may have its own nearest configuration.
        # Avoid overriding it, even if it is not committed.
        for word in flags:
            if word.startswith('-'):
                continue
            rel = Path(word.split('::', 1)[0])
            if rel.drive or rel.root or '..' in rel.parts:
                continue
            path = self.copy
            for part in rel.parts:
                path = path / part
                if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
                    return argv  # never inspect an external target from the host
            if path.exists():
                parent = path if path.is_dir() else path.parent
                while parent != self.copy:
                    if any((parent / name).exists() or (parent / name).is_symlink() for name in configs):
                        return argv
                    parent = parent.parent
        extra = ['-c', str(self.own / 'pytest-isole.ini'), '--confcutdir=.']
        if '--rootdir=.' not in flags:
            extra.append('--rootdir=.')
        return [*argv[:head], *extra, *flags]

    def command(self, argv, plain=False, temp=None):
        """(the same command with mirrored tools, its environment). ``temp``: a folder of its own under the enclosure's
        temporary folder, for commands that run at the same time in this enclosure."""
        argv = self._pytest_boundary(argv)
        if self.mxc:
            return self._command_mxc(argv, plain, temp)
        windows = os.environ.get('SYSTEMROOT', r'C:\Windows')
        env = {'PYTHONPATH': os.pathsep.join(str(p) for p in (self.copy / 'src', self.copy) if p.is_dir()),
               'PYTHONUNBUFFERED': '1', 'PYTHONDONTWRITEBYTECODE': '1',
               'HOME': str(self.own), 'USERPROFILE': str(self.own), 'HOMEDRIVE': self.own.drive, 'HOMEPATH': str(self.own)[2:],
               'APPDATA': str(self.own / 'Roaming'), 'LOCALAPPDATA': str(self.own),
               **dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), str(self._temp(temp)))}
        tools = []
        native = None
        if Path(argv[0]).is_absolute() or not ('/' in argv[0] or '\\' in argv[0]):   # else: inside the copy
            found = shutil.which(argv[0])
            if not found:
                raise NoWalls(f'outil introuvable : {argv[0]}')
            exe = Path(found)
            if exe.stem.lower() in ('node', 'npm', 'npx') and (native := _node_home(exe)) is not None:
                argv[0] = str(native / exe.name)
                if not Path(argv[0]).is_file():
                    raise NoWalls(f'outil Node absent du miroir : {exe.name}')
            elif re.fullmatch(r'python[\d.]*', exe.stem.lower()):
                argv[0] = str(_python(exe))
            elif (exe.parent.parent / 'pyvenv.cfg').is_file():
                python = _python(exe.parent / 'python.exe')
                argv[0] = str(python.parent / exe.name)
                if zipfile.is_zipfile(exe):      # a launcher naming the original Python: its content is run instead
                    argv.insert(0, str(python))
            elif not _open_to_boxes(exe):
                argv[0] = str(mirror(exe.parent) / exe.name)
            tools.append(str(Path(argv[0]).parent))
        script = Path(argv[0]).parent / f'node_modules/npm/bin/{Path(argv[0]).stem.lower()}-cli.js'
        if Path(argv[0]).suffix.lower() in ('.cmd', '.bat'):
            if native is not None and not script.is_file():
                raise NoWalls(f'CLI Node absent du miroir : {script.name}')
            argv[:1] = [str(Path(argv[0]).parent / 'node.exe'), str(script)] if script.is_file() else [
                windows + r'\System32\cmd.exe', '/d', '/c', argv[0]]
        node = tools[0] if tools and Path(argv[0]).stem.lower() in ('node', 'npm', 'npx') else None
        if node is None and (self.copy / 'package.json').is_file() and (seen := shutil.which('node')):
            node = str(_node_home(Path(seen)) or (Path(seen).parent if _open_to_boxes(seen) else mirror(Path(seen).parent)))
        if node:
            tools.append(node)
            exe = Path(node) / 'node.exe'
            if ('node', exe) not in _known:      # older ones do not know this word: their test runner is not usable here
                _known['node', exe] = not _quiet([str(exe), '--test-isolation=none', '--version'], timeout=30).returncode
            env['NODE_OPTIONS'] = ' '.join(['--preserve-symlinks', '--preserve-symlinks-main',
                                            f'--require="{(self.own / "node.js").as_posix()}"']
                                           + ['--test-isolation=none'] * _known['node', exe])
            env['npm_config_cache'] = str(self.own / 'npm')
        kept = [p for p in os.environ.get('PATH', '').split(os.pathsep) if p and _open_to_boxes(p)]
        env['PATH'] = os.pathsep.join(dict.fromkeys([*tools, windows + r'\System32', windows, *kept]))
        return argv, env

    def close(self):
        if self.sid:
            ctypes.WinDLL('userenv').DeleteAppContainerProfile(ctypes.c_wchar_p(self.name))
            ctypes.WinDLL('advapi32').FreeSid(self.sid)
            self.sid = None
        (MIRRORS / 'profils' / self.name).unlink(missing_ok=True)
        for _ in range(5):     # a file may stay open for an instant after the last process ended
            try:
                return remove_tree(self.home)
            except OSError:
                time.sleep(0.3)

    def __exit__(self, *_):
        self.close()

    @staticmethod
    def _sweep():
        """Identities left by a sudden stop, a day old at least."""
        try:
            for mark in (MIRRORS / 'profils').iterdir():
                if mark.stat().st_mtime < time.time() - 86400:
                    ctypes.WinDLL('userenv').DeleteAppContainerProfile(ctypes.c_wchar_p(mark.name))
                    mark.unlink()
        except OSError:
            pass


# ------------------------------------------------------------------ integrity

def fingerprint(root):
    """What allows a truthful « your files are unchanged »: content of the project's files and Git's own settings.

    Folders Git ignores (dependencies, caches) are left out; ignored files at the root, .env among them, are not.
    """
    root = Path(root)
    done = _quiet(['git', *prefix(root), 'ls-files', '-z', '-co', '--exclude-standard'])
    if done.returncode:
        raise OSError('fichiers du projet illisibles')
    names = {n for n in done.stdout.decode('utf-8', 'replace').split('\0') if n}
    names |= {p.name for p in root.iterdir() if p.is_file()}
    inside = root / '.git'
    if inside.is_dir():
        names |= {'.git/' + n for n in ('HEAD', 'config', 'info/attributes', 'info/exclude')}
        names |= {'.git/hooks/' + p.name for p in (inside / 'hooks').glob('*')}
    seen = {}
    for name in names:
        try:
            with open(root / name, 'rb') as file:
                seen[name] = hashlib.file_digest(file, 'sha256').hexdigest()
        except OSError:
            seen[name] = ''
    return seen


def differences(before, after):
    return sorted(n for n in before.keys() | after.keys() if before.get(n, '') != after.get(n, ''))
