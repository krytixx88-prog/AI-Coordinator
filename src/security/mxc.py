"""Microsoft's process container (MXC), on trial: off unless the user turned it on in Paramètres (or a test asks for it).

Windows holds the walls, MXC only asks for them: nothing is copied, no right is changed on the user's files. Two
enclosures never meet. The one of an agent lends its sign-in file, read-only, and a relay to its provider alone; the
one of commands and tests has neither. When the container cannot be built, nothing runs.

MXC tells Microsoft that a container started and ended, with its duration and exit code, never its content; this
cannot be switched off in MXC. The user accepted it on 25/12/2026 provided it is said (``NOTICE``) and MXC chosen, not imposed.
"""
from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

_COORD_DIR = str(Path(__file__).resolve().parents[1] / 'coordinator')
if _COORD_DIR not in sys.path:
    sys.path.insert(0, _COORD_DIR)
import relay

VERSION = '1.3.0'
SHA256 = '99d697f3a29b16432ed6e53b339302acb554cf7750526a9815416e4311bc1bb5'
BASE = Path.home() / '.ai-coordinator'
HOME = Path(os.environ.get('AI_COORDINATOR_ENCEINTES') or BASE / 'enceintes')     # never under AppData: see ``relay.unreadable``
CONFIG_MAX = 30_000        # Windows refuses longer variables
BACKSTOP_S = 6 * 3600      # the application's own delays come first
# Its own refusal: one of its codes, alone on the last line. Any other error in this form belongs to the program.
FAILED = re.compile(r'\{"error":\{"code":"(malformed_request|unsupported\w*|backend_\w+|malformed_id|stale_id|not_provisioned|not_started|already_\w+|policy_validation)"'
                    r'[^\n]*?"message":"([^"]{0,300})[^\n]*\}\s*\Z')
# Windows' own ``taskkill`` never returns in a container, and tools built on Node wait for it. What a stopped program
# had itself started ends with the enclosure.
TASKKILL = r"""@echo off
:next
if "%~1"=="" exit /b 1
if /i "%~1"=="/pid" (powershell -NoProfile -Command "Stop-Process -Force -ErrorAction Stop -Id ([int]'%~2')" & exit /b)
shift
goto next
"""
NOTICE = """MXC est un programme de Microsoft. Il isole chaque IA, et chaque commande qu'elle demande, du reste de votre PC.

Ce qui est envoyé à Microsoft
À chaque lancement : la version de MXC, le résultat, un code de fin, la durée, un type d'erreur et des numéros aléatoires. Selon Microsoft, jamais vos fichiers, vos demandes, vos commandes, vos dossiers ni vos comptes. L'envoi passe par le service de diagnostic de Windows. MXC ne permet pas de le couper ; sans MXC, rien de cela n'est envoyé.

Ce qui reste ouvert
Quelques programmes de ce PC restent joignables depuis l'enceinte, dont NVIDIA App si elle est installée. Un projet rangé dans AppData peut être refusé. Antigravity n'est pas utilisé dans ce mode ; Codex ne l'est que dans ce mode.

C'est un essai, pas une protection garantie. Le choix s'applique à la prochaine ouverture d'AI Coordinator et peut être annulé ici à tout moment."""
_checked = {}
_choice = {'on': False}


class Refused(OSError):
    """The container could not be built, or its walls prevent the work: nobody's competence is at stake."""


def enabled():
    return os.name == 'nt' and (os.environ.get('AI_COORDINATOR_ENCEINTE', '').lower() == 'mxc' or _choice['on'])


def follow(choice):
    """The user's recorded choice, read when the application opens: never changed under a running mission.

    An agreement is worth for the version and the text that were shown.
    """
    _choice['on'] = accepted(choice)


def accepted(choice):
    return bool(choice.get('active')) and choice.get('texte') == consent()


def consent():
    return hashlib.sha256((VERSION + NOTICE).encode()).hexdigest()[:16]


def engine():
    """The one executable that was tried, recognised by its content."""
    place = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else BASE      # delivered with the installed version
    path = Path(os.environ.get('AI_COORDINATOR_MXC') or place / 'moteurs' / f'mxc-{VERSION}' / 'wxc-exec.exe')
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


def new_home(kind):
    """Named after the program that uses it, so that what a sudden stop leaves is recognised at once."""
    return HOME / f'{kind}-{os.getpid()}-{uuid4().hex[:12]}'


def _running(pid):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x100000, False, pid)      # SYNCHRONIZE
    if not handle:
        return ctypes.get_last_error() != 87      # 87: no such program; anything else is not a proof
    try:
        return kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) != 0
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def sweep():
    """What a sudden stop left: at once when its program has ended, else after a day. Links are removed, never followed."""
    for path in HOME.glob('*') if os.name == 'nt' and HOME.is_dir() else ():
        try:
            owner = re.fullmatch(r'(?:ia|enceinte)-(\d+)-[0-9a-f]{12}', path.name)
            if path.stat().st_mtime < time.time() - 86400 or owner and not _running(int(owner[1])):
                shutil.rmtree(path, onexc=_retry) if path.is_dir() else path.unlink()
        except OSError:
            continue


def _retry(function, target, _):
    os.chmod(target, stat.S_IWRITE)      # Git marks its files read-only
    function(target)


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


def settled(command, temp):
    """The command line that puts our own temporary folder back before the program starts, or None when it is too long.

    Windows gives each container a folder with an unforeseeable name, and nobody creates it: a program that writes there
    fails for no fault of its own. The arguments travel in a variable read last, so that nothing in them is interpreted;
    the program is named in clear, since cmd cuts a name read from a variable at the first quote it meets.
    """
    program, line = str(command[0]), subprocess.list2cmdline([str(c) for c in command[1:]])
    if len(program) + len(line) > 7000 or '\n' in line or '\r' in line or set(program + str(temp)) & set('%!"\r\n'):
        return None, {}      # cmd stops at 8191 characters and at a line break, and would interpret these signs
    shell = os.environ.get('SYSTEMROOT', r'C:\Windows') + r'\System32\cmd.exe'
    places = '&&'.join(f'set "{name}={temp}"' for name in ('TEMP', 'TMP', 'TMPDIR'))
    return f'{shell} /d /v:on /s /c "{places}&&"{program}"{' !AIC_ARGUMENTS!' if line else ''}"', {'AIC_ARGUMENTS': line} if line else {}


def silent(code, out, err):
    """Did nothing but the shell speak? Then the program may never have started: only the engine itself can tell why."""
    return code in (1, 5, 9009) and not out.strip() and len(err.strip().splitlines()) < 3


def wrap(command, cwd, env, read=(), write=(), temp=None):
    """(command, environment) that run ``command`` in a container: these files, no network, no other window."""
    line, more = settled(command, temp) if temp else (None, {})
    env = {**env, **more}
    order = {
        'version': '1.0.0', 'containment': 'processcontainer',
        'process': {'commandLine': line or subprocess.list2cmdline([str(c) for c in command]), 'cwd': str(cwd), 'timeout': BACKSTOP_S * 1000,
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


def problem(code, err, out=''):
    """Why the walls, not the program, ended this run; '' when they are not to blame. A program that spoke did start."""
    if not code:
        return ''
    if code == relay.UNREADABLE and 'ENCEINTE' in err:
        return err.strip().splitlines()[-1].removeprefix('ENCEINTE ')
    found = None if out.strip() else FAILED.search(err)
    return f'{found[1]} : {found[2]}' if found else ''


def _python():
    """What runs the bridge: this Python without its environment."""
    if getattr(sys, 'frozen', False):      # the installed version has no Python: the same file, made into a program
        folder = Path(sys.executable).resolve().parent
        return [folder / 'pont.exe'], [folder]
    home = Path(sys.base_prefix)
    return [home / 'python.exe', '-I', '-S', '-B', Path(relay.__file__)], [home, Path(relay.__file__)]


class AgentWalls:
    """One call of one agent: its tool, its sign-in, its provider, the folder of the work. Use as a context manager."""

    def __init__(self, agent, argv, cwd, *, write=False, shared=(), extra=None):
        self.agent, self.given, self.cwd, self.write, self.shared, self.extra = agent, list(argv), Path(cwd), write, shared, extra or {}
        self.home, self.relay = new_home('ia'), None

    def __enter__(self):
        # Windows can expose metadata for every ancestor even under AppData.
        # Refuse the workspace before granting access, including junction aliases.
        workspace = self.cwd.resolve()
        roots = [Path.home() / 'AppData']
        roots.extend(Path(os.environ[k]) for k in ('LOCALAPPDATA', 'APPDATA') if os.environ.get(k))
        if any(self.cwd.absolute().is_relative_to(root) or workspace.is_relative_to(root.resolve())
               for root in roots):
            raise Refused('Dossier de travail sous AppData : choisissez un emplacement hors de ce dossier.')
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
