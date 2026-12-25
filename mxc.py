"""Microsoft's process container (MXC), on trial: off unless AI_COORDINATOR_ENCEINTE says ``mxc``.

Windows holds the walls, MXC only asks for them: nothing is copied, no right is changed on the user's files. Two
enclosures never meet. The one of an agent lends its sign-in file, read-only, and a relay to its provider alone; the
one of commands and tests has neither. When the container cannot be built, nothing runs.

MXC tells Microsoft that a container started and ended, with its duration and exit code, never its content; this
cannot be switched off in MXC. Hence a trial, until the user decides (docs/VALIDATION_V1.md).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import relay

VERSION = '1.3.0'
SHA256 = '99d697f3a29b16432ed6e53b339302acb554cf7750526a9815416e4311bc1bb5'
BASE = Path.home() / '.ai-coordinator'
HOME = Path(os.environ.get('AI_COORDINATOR_ENCEINTES') or BASE / 'enceintes')     # never under AppData: see ``relay.unreadable``
CONFIG_MAX = 30_000        # Windows refuses longer variables
BACKSTOP_S = 6 * 3600      # the application's own delays come first
FAILED = re.compile(r'"error"\s*:\s*\{\s*"code"\s*:\s*"(\w+)"[^}]*?"message"\s*:\s*"([^"]{0,300})')
# Windows' own ``taskkill`` never returns in a container, and tools built on Node wait for it. What a stopped program
# had itself started ends with the enclosure.
TASKKILL = r"""@echo off
:next
if "%~1"=="" exit /b 1
if /i "%~1"=="/pid" (powershell -NoProfile -Command "Stop-Process -Force -ErrorAction Stop -Id ([int]'%~2')" & exit /b)
shift
goto next
"""
_checked = {}


class Refused(OSError):
    """The container could not be built, or its walls prevent the work: nobody's competence is at stake."""


def enabled():
    return os.name == 'nt' and os.environ.get('AI_COORDINATOR_ENCEINTE', '').lower() == 'mxc'


def engine():
    """The one executable that was tried, recognised by its content."""
    if getattr(sys, 'frozen', False):
        raise Refused('MXC n’est pas encore préparé pour la version installée')
    path = Path(os.environ.get('AI_COORDINATOR_MXC') or BASE / 'moteurs' / f'mxc-{VERSION}' / 'wxc-exec.exe')
    try:
        seen = path.stat()
        state = (str(path), seen.st_size, seen.st_mtime_ns)
        if state not in _checked:
            with open(path, 'rb') as file:
                _checked[state] = hashlib.file_digest(file, 'sha256').hexdigest() == SHA256
    except OSError:
        raise Refused('MXC absent') from None
    if not _checked[state]:
        raise Refused('MXC : fichier différent de celui qui a été éprouvé')
    return path


def folder():
    """Where to make a folder an enclosed program must be able to examine; None: anywhere."""
    if not enabled():
        return None
    HOME.mkdir(parents=True, exist_ok=True)
    return HOME


def sweep():
    """Folders left by a sudden stop. Those of agents may hold a sign-in: gone as soon as no call can still use them."""
    for path in HOME.glob('*') if HOME.is_dir() else ():
        try:
            if path.stat().st_mtime < time.time() - (BACKSTOP_S + 600 if path.name.startswith('ia-') else 86400):
                shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink()
        except OSError:
            continue


def environment(own, tools=()):
    """Nothing of the user's own environment: a list, not a filter."""
    windows = os.environ.get('SYSTEMROOT', r'C:\Windows')
    helpers = Path(own) / 'commandes'
    helpers.mkdir(parents=True, exist_ok=True)
    (helpers / 'taskkill.cmd').write_text(TASKKILL, encoding='ascii', newline='\r\n')
    system = [windows + r'\System32', windows, windows + r'\System32\WindowsPowerShell\v1.0']
    return {'SystemRoot': windows, 'windir': windows, 'SystemDrive': windows[:2], 'ComSpec': windows + r'\System32\cmd.exe',
            'PATHEXT': '.COM;.EXE;.BAT;.CMD', 'PATH': os.pathsep.join([str(helpers), *dict.fromkeys(map(str, tools)), *system]),
            'NUMBER_OF_PROCESSORS': str(os.cpu_count() or 1), 'PROCESSOR_ARCHITECTURE': os.environ.get('PROCESSOR_ARCHITECTURE', 'AMD64'),
            'ProgramFiles': os.environ.get('PROGRAMFILES', r'C:\Program Files'), 'ProgramData': os.environ.get('PROGRAMDATA', r'C:\ProgramData'),
            'HOME': str(own), 'USERPROFILE': str(own), 'APPDATA': str(own), 'LOCALAPPDATA': str(own),
            **dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), str(Path(own) / 'temp'))}


def wrap(command, cwd, env, read=(), write=()):
    """(command, environment) that run ``command`` in a container: these files, no network, no other window."""
    order = {
        'version': '1.0.0', 'containment': 'processcontainer',
        'process': {'commandLine': subprocess.list2cmdline([str(c) for c in command]), 'cwd': str(cwd), 'timeout': BACKSTOP_S * 1000,
                    'env': [f'{k}={v}' for k, v in env.items()], 'inheritDefaultEnv': False},
        'filesystem': {'readonlyPaths': list(dict.fromkeys(str(p) for p in read)),
                       'readwritePaths': list(dict.fromkeys(str(p) for p in write)), 'deniedPaths': []},
        'network': {'egress': {'default': 'deny'}, 'ingress': {'default': 'deny', 'hostLoopback': 'deny'}},
        'ui': {'disable': False, 'clipboard': 'none', 'injection': False}}
    text = json.dumps(order)
    coded = base64.b64encode(text.encode()).decode()
    if len(coded) <= CONFIG_MAX:
        return [str(engine()), '--config-env'], {'MXC_CONFIG_BASE64': coded}
    path = Path(env['TEMP']) / f'demande-{uuid4().hex[:8]}.json'
    path.write_text(text, encoding='utf-8')
    return [str(engine()), '--config', str(path)], {}


def problem(code, err):
    """Why the walls, not the program, ended this run; '' when they are not to blame."""
    if not code:
        return ''
    if code == relay.UNREADABLE and 'ENCEINTE' in err:
        return err.strip().splitlines()[-1].removeprefix('ENCEINTE ')
    found = FAILED.search(err)
    return f'{found[1]} : {found[2]}' if found else ''


def _python():
    """What runs the bridge: this Python without its environment."""
    home = Path(sys.base_prefix)
    return [home / 'python.exe', '-I', '-S', '-B', Path(relay.__file__)], [home, Path(relay.__file__)]


class AgentWalls:
    """One call of one agent: its tool, its sign-in, its provider, the folder of the work. Use as a context manager."""

    def __init__(self, agent, argv, cwd, *, write=False, shared=(), extra=None):
        self.agent, self.given, self.cwd, self.write, self.shared, self.extra = agent, list(argv), Path(cwd), write, shared, extra or {}
        self.home, self.relay = HOME / ('ia-' + uuid4().hex[:12]), None

    def __enter__(self):
        tool = Path(self.given[0]).resolve()
        if tool.suffix.lower() != '.exe':
            raise Refused(f'forme de l’outil non prise en charge : {tool.name}')
        sweep()
        try:
            (self.home / 'temp').mkdir(parents=True)
            git = shutil.which('git')
            git = Path(git).resolve().parent.parent if git else None
            self.relay = relay.Relay(self.agent.hosts, self.agent.routes)
            start, needed = _python()
            lent = [p for p in self.agent.lent() if p.is_file()]
            tools = [p for p in self.agent.tools() if p.is_dir()]
            env = environment(self.home, [*tools, *([git / 'cmd'] if git else ())]) | self.agent.at_home(self.home) | self.extra
            place = [self.cwd]
            self.argv, self.env = wrap(
                [*start, self.relay.name, self.cwd, tool, *self.given[1:]], self.home, env | {relay.KEY: self.relay.key},
                read=[*needed, tool.parent, *tools, *([git] if git else ()), *lent, *(() if self.write else place)],
                write=[self.home, *self.shared, *(place if self.write else ())])
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        if self.relay is not None:
            self.relay.close()
        for _ in range(5):
            shutil.rmtree(self.home, ignore_errors=True)
            if not self.home.exists():
                return
            time.sleep(.2)

    def __exit__(self, *_):
        self.close()
