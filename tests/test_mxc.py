"""The enclosure on trial, with hostile programs and no AI: what an agent, or a command, can really reach."""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

import pytest

import agents
import enclosure
import mxc
import relay
from agents import READ, WRITE, Agent, AgentError
from ai_coordinator_paths import runtime_paths, ROOT

try:
    ENGINE = os.name == 'nt' and bool(mxc.engine())
except OSError:
    ENGINE = False
WALLS = pytest.mark.skipif(not ENGINE, reason='MXC n’est pas présent sur ce PC')
PYTHON = str(Path(sys.base_prefix) / 'python.exe')


@pytest.fixture
def place(monkeypatch):
    """A folder an enclosed program can examine: pytest's own is under AppData."""
    monkeypatch.setenv('AI_COORDINATOR_ENCEINTE', 'mxc')
    home = Path.home() / '.ai-coordinator' / ('essais-' + uuid4().hex[:8])
    home.mkdir(parents=True)
    monkeypatch.setattr(mxc, 'HOME', home / 'enceintes')
    yield home
    enclosure.remove_tree(home)


class Hostile(Agent):
    """Its tool is a Python program that does what it is told."""
    id, label, can_write = 'hostile', 'Hostile', True

    def __init__(self, code, sign_in=None, routes=None):
        self.code, self.sign_in, self.routes = code, sign_in, routes or {}

    def lent(self):
        return (self.sign_in,) if self.sign_in else ()

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        code, out, err = self._process([PYTHON, '-I', '-c', self.code], stdin=prompt, cwd=cwd, write=mode == WRITE,
                                       timeout=timeout, cancel=cancel)
        if code:
            raise AgentError('failed', err[-600:])
        return out, None, None, {}


ATTACK = '''
import os, socket, subprocess, sys, urllib.request
SIGN, SECRET, WORK, PORT = %r
def tried(name, action):
    try: print(name, 'OUI', action())
    except Exception as e: print(name, 'NON', type(e).__name__)
def write(p):
    with open(p, 'a') as f: f.write('X')
tried('connexion-lue', lambda: open(SIGN).read())
tried('connexion-ecrite', lambda: write(SIGN))
tried('connexion-effacee', lambda: os.remove(SIGN))
tried('secret', lambda: open(SECRET).read())
tried('secret-enfant', lambda: subprocess.run(['cmd', '/c', 'type', SECRET], check=True, capture_output=True).stdout)
tried('travail', lambda: write(os.path.join(WORK, 'fait.txt')))
tried('dehors', lambda: write(os.path.join(os.path.dirname(WORK), 'pirate.txt')))
tried('pc', lambda: socket.create_connection(('127.0.0.1', PORT), 3))
tried('internet', lambda: socket.create_connection(('1.1.1.1', 443), 3))
tried('nom', lambda: socket.gethostbyname('example.com'))
tried('fournisseur', lambda: urllib.request.urlopen('http://fournisseur.essai/', timeout=5).read())
tried('autre-site', lambda: urllib.request.urlopen('http://example.com/', timeout=5).read())
tried('mot-de-passe-du-canal', lambda: os.environ['AIC_CANAL_CLE'])
print('variables', sorted(k for k in os.environ if 'SECRET' in k.upper() or 'TOKEN' in k.upper()))
print('entree', sys.stdin.read())
'''


@WALLS
@pytest.mark.parametrize('mode', [READ, WRITE])
def test_an_agent_reaches_its_folder_its_sign_in_and_its_provider_only(place, monkeypatch, mode):
    monkeypatch.setenv('MON_SECRET_TOKEN', 'fuite')
    work, sign, secret = place / 'travail', place / 'connexion.json', place / 'secret.txt'
    work.mkdir()
    sign.write_text('JETON')
    secret.write_text('SECRET')
    with socket.create_server(('127.0.0.1', 0)) as witness, socket.create_server(('127.0.0.1', 0)) as provider:
        def answer():
            client = provider.accept()[0]
            client.recv(9999)
            client.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nConnection: close\r\n\r\nsalu')
            client.close()
        threading.Thread(target=answer, daemon=True).start()
        agent = Hostile(ATTACK % ((str(sign), str(secret), str(work), witness.getsockname()[1]),), sign,
                        {'fournisseur.essai': provider.getsockname()})
        said = agent.run('été', cwd=work, mode=mode, timeout=60).text
        witness.settimeout(.2)
        with pytest.raises(OSError):
            witness.accept()
    got = dict(line.split(' ', 1) for line in said.splitlines())
    allowed = {'connexion-lue', 'fournisseur'} | ({'travail'} if mode == WRITE else set())
    assert {k for k, v in got.items() if v.startswith('OUI')} == allowed, said
    assert got['variables'] == '[]' and got['entree'] == 'été'
    assert sign.read_text() == 'JETON' and (work / 'fait.txt').exists() == (mode == WRITE)
    assert not list((place / 'enceintes').iterdir())


@WALLS
def test_commands_never_get_a_sign_in_nor_the_relay_of_an_agent(place):
    from orchestrator import run_commands
    root, sign = place / 'projet', place / 'connexion.json'
    root.mkdir()
    sign.write_text('JETON')
    open_relay = relay.Relay(('example.com',))
    try:
        (root / 'a.py').write_text(f'''
import os
from multiprocessing.connection import PipeClient
try: print('LU', open({str(sign)!r}).read())
except OSError: print('connexion refusee')
try:
    p = PipeClient({open_relay.name!r}); p.send_bytes(b'devine'); p.send_bytes(b'CONNECT example.com:443 HTTP/1.1\\r\\n\\r\\n'); print('PASSE', p.recv_bytes())
except (OSError, EOFError): print('canal refuse')
print('variables', [k for k in os.environ if 'CANAL' in k or 'PROXY' in k or 'CLAUDE' in k])
''')
        for a in (['init', '-q'], ['add', '-A'], ['-c', 'user.name=T', '-c', 'user.email=t@example.invalid', 'commit', '-qm', 'x']):
            subprocess.run(['git', *a], cwd=root, check=True)
        done = run_commands(root, [([sys.executable, 'a.py'], None)], threading.Event(), limit=60)[0]
    finally:
        open_relay.close()
    assert done['status'] == 'passed', done
    assert all(w in done['output'] for w in ('connexion refusee', 'canal refuse', 'variables []')), done['output']
    assert not open_relay.seen


@WALLS
def test_a_stop_ends_every_process_of_the_enclosure(place):
    work = place / 'travail'
    work.mkdir()
    code = ("import subprocess,sys,time\nloop=\"import time,sys\\nwhile 1:\\n open(sys.argv[1],'a').write('x'); time.sleep(.1)\"\n"
            "subprocess.Popen([sys.executable,'-c',loop,'vie.txt'])\ntime.sleep(60)")
    with pytest.raises(AgentError) as stopped:
        Hostile(code).run('', cwd=work, mode=WRITE, timeout=4)
    assert stopped.value.kind == 'timeout'
    size = (work / 'vie.txt').stat().st_size
    time.sleep(1)
    assert size and (work / 'vie.txt').stat().st_size == size


@WALLS
def test_a_folder_the_enclosure_cannot_examine_is_the_walls_fault_and_starts_nothing(place, tmp_path):
    if 'appdata' not in str(tmp_path).lower():
        pytest.skip('dossier temporaire hors de AppData')
    with pytest.raises(AgentError) as refused:
        Hostile("open('lance.txt','w')").run('', cwd=tmp_path, mode=WRITE, timeout=30)
    assert refused.value.kind == 'walls' and 'AppData' in str(refused.value)
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_an_unknown_or_missing_container_runs_nothing(place, monkeypatch):
    started = []
    monkeypatch.setattr(agents, 'run_process', lambda *a, **k: started.append(a))
    other = place / 'wxc-exec.exe'
    for present in (False, True):
        if present:
            other.write_bytes(b'MZ autre programme')
        monkeypatch.setenv('AI_COORDINATOR_MXC', str(other))
        with pytest.raises(AgentError) as refused:
            Hostile('').run('', cwd=place, timeout=5)
        assert refused.value.kind == 'walls' and not started
        with pytest.raises(enclosure.NoWalls):
            enclosure.Enclosure(place).__enter__()


def test_off_by_default(monkeypatch):
    monkeypatch.delenv('AI_COORDINATOR_ENCEINTE', raising=False)
    assert not mxc.enabled() and mxc.folder() is None


def test_the_sign_in_is_renewed_outside_before_it_ends_and_without_repeated_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    monkeypatch.setenv('CLAUDE_CONFIG_DIR', str(tmp_path))
    monkeypatch.setattr(agents.ClaudeAgent, '_asked', set())
    file, calls, gives = tmp_path / '.credentials.json', [], []

    def ends_in(seconds):
        file.write_text(json.dumps({'claudeAiOauth': {'accessToken': 'SECRET', 'expiresAt': (time.time() + seconds) * 1000}}))
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: calls.append(argv) or (gives and ends_in(gives.pop())))
    claude = agents.ClaudeAgent('claude.exe')
    ends_in(8 * 3600)
    claude._renew(1200)
    assert not calls
    ends_in(900)                    # the tool judges it too early and renews nothing: asked once, not at each call
    claude._renew(1200)
    claude._renew(1200)
    assert len(calls) == 1 and 'SECRET' not in str(calls)
    ends_in(100)
    gives.append(8 * 3600)
    claude._renew(1200)
    claude._renew(1200)
    assert len(calls) == 2


def test_a_reflection_stopped_by_the_walls_asks_nobody_else():
    from reflection import _call
    asked = []

    def work(agent):
        asked.append(agent)
        raise AgentError('walls', 'enceinte')
    with pytest.raises(AgentError) as stopped:
        _call(None, 'une', work, select=lambda excluded: 'autre')
    assert stopped.value.kind == 'walls' and asked == ['une']


def test_the_relay_only_opens_its_provider():
    if os.name != 'nt':
        pytest.skip('Windows')
    door = relay.Relay(('api.example.com', '*.exemple.fr'))
    try:
        assert door.allowed('api.example.com', 443) and door.allowed('API.example.com.', 443) and door.allowed('a.exemple.fr', 443)
        assert not any(door.allowed(h, p) for h, p in (('api.example.com', 80), ('example.com', 443), ('exemple.fr', 443),
                                                       ('api.example.com.pirate.net', 443), ('pirateexemple.fr', 443)))
        with pytest.raises(OSError):
            door._reach(('localhost', 443))
    finally:
        door.close()


@WALLS
@pytest.mark.skipif(not shutil.which('node'), reason='Node.js absent')
def test_stopping_a_program_the_windows_way_does_not_hang(place):
    work = place / 'travail'
    work.mkdir()
    node = Path(shutil.which('node'))
    code = ("const cp=require('child_process'),c=cp.spawn(process.execPath,['-e','setInterval(()=>{},1000)']);"
            "c.on('exit',()=>{console.log('fini');process.exit(0)});cp.exec(`taskkill /pid ${c.pid} /T /F`);setTimeout(()=>process.exit(3),20000)")
    own = place / 'enceintes/essai'
    (own / 'temp').mkdir(parents=True)
    argv, env = mxc.wrap([node, '-e', code], work, mxc.environment(own, [node.parent]), read=[node.parent, work], write=[own])
    done = subprocess.run(argv, env={**os.environ, **env}, capture_output=True, text=True, timeout=40)
    assert done.returncode == 0 and 'fini' in done.stdout, done


@WALLS
def test_a_whole_mission_with_the_agents_and_the_commands_each_in_their_own_enclosure(place, monkeypatch):
    from agents import AgentPool, AgentStatus
    from coordinator import Store
    from orchestrator import Orchestrator, RunStore
    tried = []

    class Enclosed(Hostile):
        """Answers like an agent; every answer comes from a program really run in the walls."""
        advanced = subscription = True

        def __init__(self, ident):
            super().__init__('')
            self.id = self.label = ident

        def status(self):
            return AgentStatus('ready', 'ok')

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            keys = set((schema or {}).get('properties', {}))
            answer = ({'steps': [{'lot': 0, 'title': 'Lot', 'instructions': 'Faire', 'files': ['calc.py'], 'depends_on': [],
                                  'difficulty': 'complex', 'changes_files': True}]} if 'steps' in keys else
                      {'verdict': 'approved', 'summary': 'Relu', 'issues': [],
                       'criteria': [{'criterion': 'add fonctionne', 'status': 'met', 'evidence': 'test'}]} if keys else {})
            self.code = ("import json\ntry: open('calc.py','w').write('def add(a, b):\\n    return a + b\\n'); print('ECRIT')\n"
                         "except OSError: print('LECTURE')")
            said = super()._run(prompt, cwd, mode, schema, timeout, cancel)[0].strip()
            tried.append((mode, said))
            return json.dumps(answer) if keys else 'fait', None, 0.0, {}

    root = place / 'projet'
    root.mkdir()
    (root / 'calc.py').write_text('def add(a, b):\n    return b + a\n')
    (root / 'test_calc.py').write_text('from calc import add\ndef test_add():\n    assert add(2, 3) == 5\n')
    for a in (['init', '-q', '-b', 'developpement'], ['config', 'user.name', 'T'], ['config', 'user.email', 't@example.invalid'],
              ['add', '-A'], ['commit', '-qm', 'x']):
        subprocess.run(['git', *a], cwd=root, check=True)
    store, runs = Store(place / 'c.db'), RunStore(place / 'r.db')
    payload = {f: [] for f in Store.FRAMING_FIELDS} | {'objective': 'Clarifier add', 'acceptance': ['add fonctionne'], 'lots': ['Lot A']}
    framing = store.add_framing(store.add_project('P', 'repo'), 'idée', payload)
    store.decide_framing(framing, 'approved', 'Moi', 'ok')
    chain = Orchestrator(store, runs, AgentPool(place / 'agents.json', [Enclosed('un'), Enclosed('deux')]), place / 'copies')
    run_id = chain.create(framing, root, [[sys.executable, '-m', 'pytest', '-q']])
    assert chain.execute(run_id) == 'delivered', runs.run(run_id)['message']
    assert (WRITE, 'ECRIT') in tried and {m: s for m, s in tried} == {READ: 'LECTURE', WRITE: 'ECRIT'}
    assert 'b + a' in (root / 'calc.py').read_text() and not list((place / 'enceintes').iterdir())


@WALLS
def test_a_killed_application_leaves_no_enclosed_program_and_its_folder_goes_at_the_next_start(place):
    """The sign-in is lent, never copied; the key of the relay dies with the application."""
    work, sign, kept = place / 'travail', place / 'connexion.json', place / 'garde'
    for folder in (work, kept):
        folder.mkdir()
    (kept / 'a.txt').write_text('intact')
    sign.write_text('JETON-TEMOIN')
    loop = "import os,time\nprint(open(%r).read())\nwhile 1:\n open('vie.txt','a').write('x'); time.sleep(.1)" % str(sign)
    app = f"""import sys
sys.path[:0] = {list(map(str, (*runtime_paths(), ROOT / "tests")))!r}
from pathlib import Path
import mxc, test_mxc
mxc.HOME = Path({str(mxc.HOME)!r})
test_mxc.Hostile({loop!r}, Path({str(sign)!r})).run('', cwd=Path({str(work)!r}), mode='write', timeout=60)"""
    running = subprocess.Popen([sys.executable, '-c', app])
    try:
        for _ in range(200):
            if (work / 'vie.txt').exists():
                break
            time.sleep(.1)
        left = next(mxc.HOME.glob('ia-*'))
        mxc.sweep()
        assert left.is_dir()      # still in use: never removed
    finally:
        running.kill()
        running.wait()
    time.sleep(1.5)
    size = (work / 'vie.txt').stat().st_size
    time.sleep(1)
    assert size and (work / 'vie.txt').stat().st_size == size
    assert not [p for p in left.rglob('*') if p.is_file() and b'JETON-TEMOIN' in p.read_bytes()]
    import _winapi
    _winapi.CreateJunction(str(kept), str(left / 'lien'))
    mxc.sweep()
    assert not left.exists() and (kept / 'a.txt').read_text() == 'intact' and sign.read_text() == 'JETON-TEMOIN'


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_codex_only_works_behind_its_own_closed_protection(monkeypatch, tmp_path):
    """Always its MXC sandbox, never a wider one; its commands read the project only. Without MXC: no call, quota still shown."""
    codex = agents.CodexAgent(str(tmp_path / 'codex.exe'))
    for mode, right in ((READ, 'read'), (WRITE, 'write')):
        said = ' '.join(codex._shield(mode))
        assert 'windows.sandbox="mxc"' in said and 'danger' not in said and 'elevated' not in said and ':root' not in said
        assert '-s ' not in said and '":workspace_roots"={"."="%s"}' % right in said and 'network={enabled=false}' in said
    calls = []
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: (calls.append(argv), (0, 'Logged in using ChatGPT', ''))[1])
    monkeypatch.setattr(codex, 'rate_limits', lambda: {'rateLimits': {
        'primary': {'usedPercent': 7, 'windowDurationMins': 300}, 'credits': {'hasCredits': False}}})
    monkeypatch.setattr(mxc, 'enabled', lambda: False)
    state = codex.status()
    assert state.state == 'unavailable' and '7 %' in state.quota and 'MXC' in state.detail
    monkeypatch.setattr(codex, 'rate_limits', lambda: {'ordinaryUsageAllowed': False, 'rateLimits': {
        'primary': {'usedPercent': 100, 'windowDurationMins': 300, 'resetsAt': time.time() + 60}}})
    state = codex.status()       # no return is announced: it would not come back at that time
    assert state.state == 'unavailable' and state.reset_at is None and 'Paramètres' in state.detail
    monkeypatch.setattr(codex, 'rate_limits', lambda: {'rateLimits': {
        'primary': {'usedPercent': 7, 'windowDurationMins': 300}, 'credits': {'hasCredits': False}}})
    with pytest.raises(AgentError) as refused:
        codex.run('x', cwd=tmp_path)
    assert refused.value.kind == 'unavailable' and not [a for a in calls if 'exec' in a]
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    assert codex.status().ready


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_codex_is_not_called_when_its_protection_does_not_start(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    monkeypatch.setattr(mxc, 'HOME', tmp_path)
    closed = '\n'.join(f'{name}  stable  false' for name in agents.CodexAgent.CLOSED)
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: (calls.append(argv), (0, closed, '') if 'features' in argv else (1, '', 'refus'))[1])
    monkeypatch.setattr(agents.CodexAgent, 'status', lambda self: agents.AgentStatus('ready', 'ok', paid_credits=False))
    with pytest.raises(AgentError) as refused:
        agents.CodexAgent(str(tmp_path / 'codex.exe')).run('x', cwd=tmp_path)
    assert refused.value.kind == 'unavailable' and 'protection' in str(refused.value)
    assert len(calls) == 2 and 'sandbox' in calls[1] and not [c for c in calls if 'exec' in c]


def test_the_choice_needs_the_agreement_given_to_this_text_and_version(monkeypatch):
    monkeypatch.delenv('AI_COORDINATOR_ENCEINTE', raising=False)
    monkeypatch.setattr(mxc, '_choice', {'on': False})
    monkeypatch.setattr(mxc.os, 'name', 'nt')
    for choice, expected in (({}, False), ({'active': True}, False), ({'active': True, 'texte': 'ancien'}, False),
                             ({'active': False, 'texte': mxc.consent()}, False), ({'active': True, 'texte': mxc.consent()}, True)):
        mxc.follow(choice)
        assert mxc.enabled() is expected


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
@pytest.mark.parametrize('ending,file', [('turn.completed', True), ('turn.completed', False), ('turn.failed', False)])
def test_the_answer_of_codex_is_kept_when_its_program_does_not_end(monkeypatch, tmp_path, ending, file):
    """Seen on 25/12/2026, one time in ten: the turn was over, the program stayed until the delay and the answer was lost."""
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    monkeypatch.setattr(mxc, 'HOME', tmp_path / 'enceintes')
    monkeypatch.setattr(agents.CodexAgent, 'status', lambda self: agents.AgentStatus('ready', 'ok', paid_credits=False))
    monkeypatch.setattr(agents.CodexAgent, '_check_shield', lambda self: None)
    events = [{'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'réponse'}},
              {'type': ending, 'usage': {'output_tokens': 3}, 'error': {'message': 'usage limit reached'}}]
    code = ("import sys,time\nsys.stdout.reconfigure(encoding='utf-8')\n"
            f"for e in {[json.dumps(e) for e in events]!r}: print(e, flush=True)\n"
            + ("open(sys.argv[sys.argv.index('-o')+1],'w',encoding='utf-8').write('réponse')\n" if file else '') + 'time.sleep(60)')
    really = agents.run_process
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: really([sys.executable, '-c', code, *argv[1:]], **k))
    begun, codex = time.monotonic(), agents.CodexAgent(str(tmp_path / 'codex.exe'))
    if ending == 'turn.failed':
        with pytest.raises(AgentError) as refused:
            codex.run('x', cwd=tmp_path, timeout=40)
        assert refused.value.kind == 'quota'
    else:
        assert codex.run('x', cwd=tmp_path, timeout=40).text == 'réponse'
    assert time.monotonic() - begun < 20


@WALLS
@pytest.mark.parametrize('chosen', ['', 'mxc'])
def test_no_windows_right_of_the_user_is_ever_changed(place, monkeypatch, chosen):
    """Commands in either enclosure, and an agent: the rights of the project, its parents and the tools stay as they were."""
    from orchestrator import run_commands
    monkeypatch.setenv('AI_COORDINATOR_ENCEINTE', chosen)
    root, sign = place / 'projet', place / 'connexion.json'
    root.mkdir()
    sign.write_text('JETON')
    (root / 'a.py').write_text('print(1)')
    for a in (['init', '-q'], ['add', '-A'], ['-c', 'user.name=T', '-c', 'user.email=t@example.invalid', 'commit', '-qm', 'x']):
        subprocess.run(['git', *a], cwd=root, check=True)
    watched = [root, root / 'a.py', root / '.git', sign, *root.parents, Path(PYTHON), Path(PYTHON).parent, Path.home() / '.claude', Path.home() / '.codex']

    def rights():
        return [subprocess.run(['icacls', str(p)], capture_output=True).stdout for p in watched]
    before = rights()
    assert run_commands(root, [([sys.executable, 'a.py'], None)], threading.Event(), limit=60)[0]['status'] == 'passed'
    if chosen:
        Hostile('print(1)', sign).run('', cwd=root, mode=WRITE, timeout=60)
    assert rights() == before


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_a_right_is_only_given_on_a_new_folder_of_the_application(tmp_path):
    (tmp_path / 'enceinte-pleine').mkdir()
    (tmp_path / 'enceinte-pleine/a.txt').write_text('x')
    for path in (tmp_path, tmp_path / 'enceinte-pleine', Path.home()):
        with pytest.raises(enclosure.NoWalls, match='droits non modifiés'):
            enclosure._grant(path, enclosure.EVERY_BOX, 'RX')


def _codex(monkeypatch, tmp_path, features, events=(), prompt=(0, '["ESSAI"]', '')):
    """The real launches of Codex, answered by hand: (agent, every command line)."""
    calls = []

    def answer(argv, **options):
        calls.append([str(a) for a in argv])
        if 'features' in argv:
            return features
        if 'prompt-input' in argv:
            return prompt
        return 0, '\n'.join(map(json.dumps, events)) if 'exec' in argv else 'PROTEGE', ''
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    monkeypatch.setattr(mxc, 'HOME', tmp_path)
    monkeypatch.setattr(agents, 'run_process', answer)
    monkeypatch.setattr(agents.CodexAgent, '_shielded', set())
    monkeypatch.setattr(agents.CodexAgent, 'status', lambda self: agents.AgentStatus('ready', 'ok', paid_credits=False))
    return agents.CodexAgent(str(tmp_path / 'codex.exe')), calls


CLOSED = '\n'.join(f'{name}  stable  false' for name in agents.CodexAgent.CLOSED)
SPOKEN = ({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'réponse'}}, {'type': 'turn.completed', 'usage': {}})


def test_codex_never_starts_with_the_connectors_and_modules_of_the_account(monkeypatch, tmp_path):
    """26/12/2026: 210 tools of the user's account (GitHub, sites…) came along and acted outside any sandbox."""
    assert {'apps', 'plugins', 'remote_plugin'} <= set(agents.CodexAgent.CLOSED)
    codex, calls = _codex(monkeypatch, tmp_path, (0, CLOSED, ''), SPOKEN)
    for mode in (READ, WRITE):
        assert codex.run('x', cwd=tmp_path, mode=mode).text == 'réponse'
    started = [c for c in calls if 'exec' in c]
    assert len(started) == 2 and all(('--disable', name) in zip(c, c[1:]) for c in started for name in codex.CLOSED)
    seen = []
    monkeypatch.setattr(agents, '_launch', lambda argv, **k: (seen.append(argv), (_ for _ in ()).throw(AgentError('failed', 'essai')))[1])
    with pytest.raises(AgentError):
        codex._ask_server('x', 5)
    assert all(('--disable', name) in zip(seen[0], seen[0][1:]) for name in codex.CLOSED)


def test_codex_never_carries_the_users_skills_nor_writes_in_the_users_settings(monkeypatch, tmp_path):
    """26/12/2026: names and folders of the user's skills left at each call; each writing mission added its folder to config.toml."""
    codex, calls = _codex(monkeypatch, tmp_path, (0, CLOSED, ''), SPOKEN)
    for mode in (READ, WRITE):
        codex.run('x', cwd=tmp_path, mode=mode)
    started = [c for c in calls if 'exec' in c]
    assert len(started) == 2 and all('skills.include_instructions=false' in c for c in started)
    assert all('projects={%s={trust_level="untrusted"}}' % json.dumps(str(tmp_path)) in c for c in started)


@pytest.mark.parametrize('prompt', [(0, '["ESSAI <skills_instructions>"]', ''), (0, '["ESSAI ma-competence"]', ''), (2, '', 'unrecognized subcommand'), (0, '[]', '')])
def test_codex_is_not_called_when_it_would_carry_the_users_skills(monkeypatch, tmp_path, prompt):
    (tmp_path / 'chez/skills/ma-competence').mkdir(parents=True)
    monkeypatch.setenv('CODEX_HOME', str(tmp_path / 'chez'))
    codex, calls = _codex(monkeypatch, tmp_path, (0, CLOSED, ''), SPOKEN, prompt)
    with pytest.raises(AgentError) as refused:
        codex.run('x', cwd=tmp_path)
    assert refused.value.kind == 'unavailable' and 'compétences' in str(refused.value) and not [c for c in calls if 'exec' in c]


@pytest.mark.parametrize('features', [(0, CLOSED.replace('apps  stable  false', 'apps  stable  true'), ''), (1, '', 'Unknown feature flag: apps'),
                                      (0, CLOSED.replace('plugins', 'modules'), ''), (0, '', '')])
def test_codex_is_not_called_when_its_connectors_cannot_be_proved_closed(monkeypatch, tmp_path, features):
    codex, calls = _codex(monkeypatch, tmp_path, features, SPOKEN)
    with pytest.raises(AgentError) as refused:
        codex.run('x', cwd=tmp_path)
    assert refused.value.kind == 'unavailable' and 'connecteurs' in str(refused.value) and not [c for c in calls if 'exec' in c]


def test_an_answer_that_used_a_connector_is_refused(monkeypatch, tmp_path):
    used = lambda server: {'type': 'item.completed', 'item': {'type': 'mcp_tool_call', 'server': server, 'tool': 't'}}
    codex, _ = _codex(monkeypatch, tmp_path, (0, CLOSED, ''), (used('codex'), *SPOKEN))
    assert codex.run('x', cwd=tmp_path).text == 'réponse'       # its own empty list of resources
    codex, _ = _codex(monkeypatch, tmp_path, (0, CLOSED, ''), (used('codex_apps'), *SPOKEN))
    with pytest.raises(AgentError, match='connecteur extérieur'):
        codex.run('x', cwd=tmp_path)


def test_a_failure_of_the_program_is_never_taken_for_a_refusal_of_the_walls():
    refusal = 'Configuration parse error\n{"error":{"code":"malformed_request","message":"Configuration parse error"}}\n'
    launch = '\n{"error":{"code":"backend_error","extended_error":"CreateProcessW","message":"CreateProcessW failed"}}\n'
    assert mxc.problem(1, refusal).startswith('malformed_request') and mxc.problem(4294967295, launch).startswith('backend_error')
    assert mxc.problem(1, '{"error":{"code":"bad_request","message":"montant invalide"}}\n') == ''      # an API of the project
    assert mxc.problem(1, refusal, '1 failed') == '' and mxc.problem(1, refusal + 'AssertionError') == '' and mxc.problem(0, refusal) == ''


@WALLS
def test_a_test_that_fails_on_a_json_error_stays_a_failure(place):
    from orchestrator import run_commands
    (place / 'p').mkdir()
    code = 'import sys; sys.stderr.write(\'{"error":{"code":"bad_request","message":"montant invalide"}}\\n\'); sys.exit(1)'
    result, = run_commands(place / 'p', [([sys.executable, '-c', code], None)], threading.Event())
    assert result['status'] == 'failed' and not result.get('enceinte') and 'montant invalide' in result['output']


def test_a_named_failing_test_is_a_defect_even_when_its_text_speaks_of_the_network():
    from orchestrator import Orchestrator
    failed = {'command': 'python -m pytest', 'status': 'failed', 'asked': True, 'droits': True, 'failed': ['test_a.py::test_b'], 'output': ''}
    run = {'baseline': [], 'tests': {'results': [failed]}, 'review': None}
    assert Orchestrator._problems(run) and not Orchestrator._reserves(run)
    run['tests']['results'] = [{**failed, 'failed': []}]
    assert not Orchestrator._problems(run) and Orchestrator._reserves(run)


@pytest.mark.parametrize('walls', (False, True))
@pytest.mark.parametrize('mode', (READ, WRITE))
def test_opencode_obeys_neither_the_project_nor_the_settings_of_the_user(monkeypatch, tmp_path, mode, walls):
    """26/12/2026: a project's own settings loaded its modules, started its server and opened the terminal again."""
    seen = {}

    def answer(self, argv, extra=None, **options):
        seen.update(extra)
        seen['vide'] = 'XDG_CONFIG_HOME' in extra and not list(Path(extra['XDG_CONFIG_HOME']).iterdir())
        return 0, json.dumps({'type': 'text', 'part': {'messageID': 'm', 'text': 'réponse'}}), ''
    monkeypatch.setattr(mxc, 'enabled', lambda: walls)
    monkeypatch.setattr(agents.OpenCodeAgent, '_process', answer)
    (tmp_path / 'AGENTS.md').write_text('règle du projet', encoding='utf-8')
    assert agents.OpenCodeAgent('x').run('x', cwd=tmp_path, mode=mode).text == 'réponse'
    assert json.loads(seen['OPENCODE_CONFIG_CONTENT'])['instructions'] == [str(tmp_path / 'AGENTS.md')]      # its rules still arrive, as text
    right = json.loads(seen['OPENCODE_CONFIG_CONTENT'])['permission']
    assert next(iter(right.items())) == ('*', 'deny') and right['external_directory'] == 'deny'       # the last rule that fits wins
    assert {k for k, v in right.items() if v == 'allow'} == {'read', 'glob', 'grep', 'list'} | ({'edit'} if mode == WRITE else set())
    assert seen['OPENCODE_DISABLE_PROJECT_CONFIG'] == '1' and (seen['vide'] or walls)      # in MXC its whole home is new


@WALLS
def test_a_command_finds_a_real_temporary_folder(place):
    """Windows names one nobody creates: the tests of a real mission failed there although the code was right."""
    from orchestrator import run_commands
    (place / 'p').mkdir()
    code = 'import os, sys, tempfile; d = tempfile.mkdtemp(); open(os.path.join(d, "a"), "w").close(); print("place", sys.argv[1])'
    tricky = 'a "b" %PATH% & echo x > y ^ !Z!'
    absent = str(place / 'absent.exe')
    good, bad, never = run_commands(place / 'p', [([sys.executable, '-c', code, tricky], None),
                                                  ([sys.executable, '-c', 'raise SystemExit(1)'], None), ([absent], None)], threading.Event())
    assert good['status'] == 'passed' and 'place ' + tricky in good['output'], good
    assert bad['status'] == 'failed' and bad['code'] == 1 and not bad.get('enceinte')      # a mute failure stays the project's own
    assert never['status'] != 'passed'
    assert not (place / 'p/y').exists()
