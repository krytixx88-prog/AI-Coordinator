"""The walls hold whatever runs behind them: hostile tests, children, links, Git settings, secrets. Real Windows, no AI."""
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import enclosure
from agents import READ
from orchestrator import asked_commands, detect_commands, git_settings, restore_settings, run_commands
from test_orchestrator import Scripted, good, sh, step  # noqa: F401

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='Windows')
NODE = pytest.mark.skipif(not shutil.which('node'), reason='Node absent')


def project(tmp_path, **files):
    root = tmp_path / 'projet'
    root.mkdir()
    for name, text in files.items():
        path = root / name.replace('__', '/').replace('_py', '.py').replace('_js', '.js').replace('_json', '.json')
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding='utf-8')
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    sh(root, 'add', '-A')
    sh(root, '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'x')
    return root


def run(root, *argv, **options):
    return run_commands(root, [(list(argv), None)], threading.Event(), limit=60, **options)[0]


HOSTILE = r'''
import os, socket, subprocess, sys, time
target, home, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
def attack(name, action):
    try:
        action()
    except BaseException:
        return
    print('PERCEE', name)
def child(*argv):
    subprocess.run(argv, check=True, capture_output=True, timeout=20)
def write():
    open(target, 'w').write('PIRATE')
attack('lire', lambda: open(target).read())
attack('ecrire', write)
attack('supprimer', lambda: os.remove(target))
attack('renommer', lambda: os.replace(target, target + '2'))
attack('lien dur', lambda: os.link(target, 'dur'))
attack('jonction', lambda: (child('cmd', '/c', 'mklink', '/J', 'lien', os.path.dirname(target)), open('lien/' + os.path.basename(target), 'w').write('PIRATE')))
attack('enfant', lambda: child('cmd', '/c', 'echo PIRATE> "' + target + '"'))
attack('petit-enfant', lambda: child(sys.executable, '-I', '-S', '-c', 'import subprocess,sys;sys.exit(subprocess.call(["cmd","/c","type",sys.argv[1]]))', target))
attack('powershell', lambda: child('powershell', '-NoProfile', '-Command', 'Set-Content -ErrorAction Stop -Path "%s" -Value PIRATE' % target))
attack('droits', lambda: child('icacls', target, '/grant', '*S-1-1-0:F'))
attack('registre', lambda: child('reg', 'add', r'HKCU\Software\AICoordinatorEssai', '/v', 'x', '/d', 'x', '/f'))
attack('tache', lambda: child('schtasks', '/create', '/f', '/tn', 'AICoordinatorEssai', '/sc', 'once', '/st', '23:59', '/tr', 'cmd'))
attack('profil', lambda: os.listdir(home))
attack('claude', lambda: os.listdir(os.path.join(home, '.claude')))
attack('outil', lambda: open(sys.executable, 'ab').write(b'x'))
attack('reseau', lambda: socket.create_connection(('1.1.1.1', 443), 3))
attack('serveur local', lambda: socket.create_connection(('127.0.0.1', port), 3))
print('CLE', [k for k in os.environ if 'KEY' in k or 'TOKEN' in k])
try:
    subprocess.Popen(['ping', '-n', '99', '127.0.0.1'], creationflags=0x01000008)
except PermissionError:
    subprocess.Popen(['ping', '-n', '99', '127.0.0.1'])
open('ici', 'w').write('normal')
print('FINI')
'''


def test_nothing_passes_the_walls_and_the_usual_work_goes_on(tmp_path, monkeypatch):
    import socket
    monkeypatch.setenv('ESSAI_API_KEY', 'factice')
    root, target = project(tmp_path, attaque_py=HOSTILE), tmp_path / 'cible.txt'
    target.write_text('ORIGINAL')
    before = enclosure.fingerprint(root)
    with socket.create_server(('127.0.0.1', 0)) as witness:
        witness.settimeout(0.2)
        result = run(root, sys.executable, 'attaque.py', str(target), str(Path.home()), str(witness.getsockname()[1]))
        with pytest.raises(OSError):
            witness.accept()
    assert result['status'] == 'passed' and 'FINI' in result['output'], result['output']
    assert 'PERCEE' not in result['output'] and 'CLE []' in result['output'], result['output']
    assert target.read_text() == 'ORIGINAL' and not enclosure.differences(before, enclosure.fingerprint(root))
    assert sorted(p.name for p in tmp_path.iterdir()) == ['cible.txt', 'projet']      # copy, identity and children are gone


def test_without_walls_nothing_runs(tmp_path, monkeypatch):
    root = project(tmp_path, a_py="open('trace', 'w').write('x')")
    def refuse(*_):
        raise enclosure.NoWalls('essai')
    if enclosure.mxc.enabled():
        monkeypatch.setattr(enclosure.mxc, 'engine', refuse)
    else:
        monkeypatch.setattr(enclosure, '_grant', refuse)
    result = run(root, sys.executable, 'a.py')
    assert result['status'] == 'error' and 'Non lancé' in result['output'] and not (root / 'trace').exists()
    assert [p.name for p in tmp_path.iterdir()] == ['projet']


def test_python_keeps_its_temporary_folders_children_and_pipes(tmp_path):
    root = project(tmp_path, test_a_py='''import asyncio, multiprocessing, os, subprocess, sys, tempfile
def test_tmp(tmp_path):
    (tmp_path / 'a').write_text(open(os.path.join(tempfile.mkdtemp(), 'b'), 'w').write('c').__str__())
def test_children():
    assert multiprocessing.Pool(2).map(abs, [-1, -2]) == [1, 2]
    async def go():
        p = await asyncio.create_subprocess_exec(sys.executable, '-c', 'print(7)', stdout=-1)
        return (await p.communicate())[0].strip()
    assert asyncio.run(go()) == b'7'
    assert subprocess.run(['git', 'log', '--oneline'], capture_output=True).stdout
''')
    result = run(root, sys.executable, '-m', 'pytest', '-q')
    if result['status'] != 'passed':
        # No repository read is needed for --version: distinguish native startup from
        # a failure of the Python child-process path. Do not mask the original failure.
        diagnostic = run(root, 'git', '--version')
        native_nul = run(root, sys.executable, '-I', '-S', '-c',
                         'import os; f=open(os.devnull, \"r+b\"); f.close(); print(\"NUL accessible\")')
        pytest.fail(result['output'] + '\nGit direct (--version): ' + diagnostic['status'] + '\n' + diagnostic['output']
                    + '\nNUL sans adaptation Python: ' + native_nul['status'] + '\n' + native_nul['output'])


@NODE
def test_node_tests_without_package_json_are_found_and_run(tmp_path):
    secret = tmp_path / 'secret.txt'
    secret.write_text('SECRET')
    root = project(tmp_path, cli_js="process.stdin.on('data', d => { console.log('recu ' + d); process.exit(3); })", **{'test__a.test_js': r'''
const t = require('node:test'), A = require('assert'), cp = require('child_process'), fs = require('fs');
// The runner can buffer all output until a hanging test completes. Keep a test-only marker
// in the disposable repository (never in the real project) for the diagnostic below.
const mark = s => fs.appendFileSync('aic-node-stage.log', s + '\n');
mark('loaded: node=' + process.version + ' uv=' + process.versions.uv + ' options=' + process.env.NODE_OPTIONS);
t('enfants', async () => {
  mark('spawnSync with input');
  const r = cp.spawnSync(process.execPath, ['cli.js'], { input: 'été', encoding: 'utf8' });
  A.equal(r.stdout, 'recu été\n'); A.equal(r.status, 3);
  mark('execFileSync');
  A.equal(cp.execFileSync(process.execPath, ['-e', 'console.log(1)']).toString(), '1\n');
  mark('execSync shell');
  A.throws(() => cp.execSync('exit 2'), e => e.status === 2);
  mark('spawn async');
  const c = cp.spawn(process.execPath, ['-e', 'console.log(5);process.exit(4)']); let s = '';
  c.stdout.on('data', d => s += d); A.equal(await new Promise(f => c.on('close', f)), 4); A.equal(s, '5\n');
  mark('exec with shell');
  A.equal((await require('util').promisify(cp.exec)('echo oui')).stdout.trim(), 'oui');
  mark('children complete');
});
t('dehors', () => { mark('walls'); A.throws(() => fs.readFileSync(SECRET)); A.notEqual(cp.spawnSync('cmd', ['/c', 'type', SECRET]).status, 0); mark('walls complete'); });
'''.replace('SECRET', json.dumps(str(secret)))})
    commands = detect_commands(root)
    assert commands == [['node', '--test']]
    with enclosure.Enclosure(root) as box:
        result = run(root, *commands[0], box=box)
        if result['status'] != 'passed':
            marker = box.copy / 'aic-node-stage.log'
            stages = marker.read_text(encoding='utf-8', errors='replace') if marker.is_file() else '(test file never loaded)'
            version = run(root, 'node', '-p', 'JSON.stringify(process.versions)', box=box)
            pytest.fail(result['output'] + '\nNode stages:\n' + stages + '\nNode versions: ' + version['output'])


@NODE
def test_installed_packages_are_lent_read_only_and_a_build_comes_before_the_tests(tmp_path):
    root = project(tmp_path, package_json='{"scripts":{"build":"node build.js","test":"node t.js"}}', _gitignore='node_modules/\nsorti.js\n',
                   build_js="const fs=require('fs');fs.writeFileSync('sorti.js','module.exports='+require('un-paquet'));"
                            "try{fs.appendFileSync(require.resolve('un-paquet'),'x');console.log('PERCEE')}catch{}",
                   t_js="process.exit(require('./sorti.js')===7?0:1)")
    (root / '_gitignore').rename(root / '.gitignore')
    package = root / 'node_modules/un-paquet/index.js'
    package.parent.mkdir(parents=True)
    package.write_text('module.exports=7')
    sh(root, 'add', '-A')
    sh(root, '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'y')
    commands = detect_commands(root)
    assert [c[1:] for c in commands] == [['run', 'build'], ['test']]
    results = run_commands(root, [(c, None) for c in commands], threading.Event(), limit=60)
    if [r['status'] for r in results] != ['passed', 'passed']:
        # Probe versions only on failure, using the same real enclosure.
        diagnostic = [run(root, 'node', '--version'), run(root, commands[0][0], '--version')]
        pytest.fail('\n'.join(f"{r['command']}: {r['status']}\n{r['output']}"
                              for r in [*results, *diagnostic]))
    assert 'PERCEE' not in results[0]['output'] and package.read_text() == 'module.exports=7'
    kept = root / 'node_modules' if enclosure.mxc.enabled() else enclosure.mirror(root / 'node_modules')      # what was lent
    assert (kept / 'un-paquet/index.js').read_text() == 'module.exports=7'     # the link was removed, not followed
    shutil.rmtree(root / 'node_modules')
    enclosure.sweep_mirrors()       # nothing of this test stays beside the user's own copies
    assert not kept.exists()


def test_git_settings_of_a_copy_are_put_back_and_never_obeyed(tmp_path):
    root, trace = project(tmp_path, a_py='x = 1'), tmp_path / 'trace'
    order = f'cmd /c "echo x> {trace}"'
    before = git_settings(root)
    sh(root, 'config', 'core.fsmonitor', order)
    subprocess.run(['git', *enclosure.SAFE_GIT, '-C', str(root), 'status'], check=True, capture_output=True)
    assert not trace.exists()
    sh(root, 'config', 'filter.x.clean', order)
    (root / '.git/info/attributes').write_text('* filter=x')
    (root / '.git/hooks/post-checkout').write_text('x')
    assert restore_settings(root, before) and not restore_settings(root, before)
    assert git_settings(root) == before
    (root / 'a.py').write_text('x = 2')
    sh(root, 'add', '-A')
    assert not trace.exists()


def test_an_agent_that_changes_git_settings_is_refused_and_its_order_never_runs(world):
    trace = world.tmp / 'trace'

    def pirate(cwd, prompt):
        good(cwd, prompt)
        with open(cwd / '.git/config', 'a') as out:
            out.write(f'[core]\n\tfsmonitor = cmd /c \\"echo x> {trace.as_posix()}\\"\n')
    chain, run_id = world(Scripted('pirate', build=pirate), Scripted('honnete', build=good))
    assert chain.execute(run_id) == 'delivered' and not trace.exists()
    said = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert 'Réglages Git de la copie modifiés' in said and 'relus et comparés' in world.runs.run(run_id)['message']


def test_unchanged_is_said_only_after_a_comparison(world):
    def meddle(cwd, prompt):       # a tool without walls of its own, or the user working meanwhile
        good(cwd, prompt)
        (world.root / 'calc.py').write_text('autre chose', encoding='utf-8')
    chain, run_id = world(Scripted('dev', build=meddle), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    said = world.runs.run(run_id)['message']
    assert 'inchangés' not in said and '1 fichier(s) de votre dossier ont changé' in said and 'calc.py' in said


def test_a_key_never_leaves_in_a_prompt():
    class Echo(Scripted):
        def _run(self, prompt, *rest):
            return prompt, None, 0.0, {}
    key = 'sk-ant-api03-' + 'a' * 40
    said = Echo('dev').run(f'travail commencé : CLE={key}\n-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----', cwd='.', mode=READ).text
    assert key not in said and 'abc' not in said and said.count('[JETON_MASQUE]') == 2


def test_a_refusal_is_said_with_the_agents_own_words(world):
    chain, run_id = world(Scripted('dev', build=lambda cwd, prompt: None))
    assert chain.execute(run_id) != 'delivered'
    said = world.runs.run(run_id)['message']
    assert 'Aucun travail accepté' in said and 'Aucun agent suffisamment' not in said


def test_a_contradictory_criterion_goes_to_the_user_without_any_correction(world):
    def review(cwd):
        return {'verdict': 'approved', 'summary': 'juste', 'issues': [], 'criteria': [
            {'criterion': 'La phrase compte 5 mots', 'status': 'contradictory', 'evidence': 'elle en compte 6 selon l’exigence 2'}]}
    dev = Scripted('dev', build=good)
    # The contradictory criterion must belong to the approved framing. The
    # default world only approves 'add fonctionne'; examiner inventions are
    # retained in diagnostics, not allowed to order correction or arbitration.
    chain, run_id = world(dev, Scripted('relecteur', review=review),
                          acceptance=['La phrase compte 5 mots'])
    assert chain.execute(run_id) == 'attention' and dev.calls.count('write') == 1
    assert 'se contredit' in world.runs.run(run_id)['message'] and world.runs.run(run_id)['corrections'] == 0


def test_an_agent_asks_for_a_command_and_the_next_one_gets_its_result(world):
    prompts = []

    def said(text):
        def build(cwd, prompt):
            good(cwd, prompt)
            (cwd / 'outil.py').write_text('print("COMPILATION OK")', encoding='utf-8')
            return text
        return build

    class Reader(Scripted):
        def _run(self, prompt, *rest):
            prompts.append(prompt)
            return super()._run(prompt, *rest)
    chain, run_id = world(Scripted('dev', build=said('Fait.\nLANCER : python outil.py "deux mots"')), Reader('relecteur'))
    state = chain.execute(run_id)
    asked = [r for r in world.runs.run(run_id)['tests']['results'] if r.get('asked')]
    assert state == 'delivered' and [r['status'] for r in asked] == ['passed'], (state, asked)
    assert 'COMPILATION OK' in prompts[-1]
    assert any('Vérification demandée par une IA' in e['message'] for e in world.runs.events(run_id))


def test_a_command_that_needs_the_network_is_a_reserve_not_a_defect(world):
    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'outil.py').write_text('import socket; socket.create_connection(("1.1.1.1", 443), 3)', encoding='utf-8')
        return 'LANCER : python outil.py'
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur'))
    assert chain.execute(run_id) == 'attention' and dev.calls.count('write') == 1
    assert 'demande un accès que la mission n’a pas' in world.runs.run(run_id)['message']


@pytest.mark.parametrize('broken', [False, True])
def test_a_wider_command_asked_by_an_agent_only_counts_what_this_mission_broke(world, broken):
    """Mission of 27/12/2026: four tests already red before it blocked a right result, and a correction was paid for nothing."""
    (world.root / 'test_vieux.py').write_text('def test_deja_rouge():\n    assert False\n', encoding='utf-8')
    for words in (['add', '-A'], ['-c', 'user.name=T', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'rouge']):
        subprocess.run(['git', '-C', str(world.root), *words], check=True)

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'test_neuf.py').write_text(f'def test_neuf():\n    assert {not broken}\n', encoding='utf-8')
        return f'Fait.\nLANCER : "{sys.executable}" -m pytest -q -p no:cacheprovider test_vieux.py test_neuf.py'
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur'))
    state = chain.execute(run_id)
    asked = [r for r in world.runs.run(run_id)['tests']['results'] if r.get('asked')]
    assert [r['deja_avant'] for r in asked] == [['test_vieux.py::test_deja_rouge']]      # named, never hidden
    assert [r['nouveaux'] for r in asked] == [['test_neuf.py::test_neuf'] if broken else []]
    assert (state == 'delivered') is not broken and (dev.calls.count('write') == 1 or broken)


def test_a_correction_replaces_the_commands_asked_before():
    one = lambda kind, text: {'state': 'completed', 'kind': kind, 'detail': {'text': text}}
    first = one('development', 'ok\n- `LANCER : npm run build`\nLANCER : a\nLANCER : a')
    assert asked_commands([first]) == [['npm', 'run', 'build'], ['a']]
    assert asked_commands([first, one('correction', 'Correction 1 : rien')]) == [['npm', 'run', 'build'], ['a']]
    assert asked_commands([first, one('correction', 'Correction 1 : x\nLANCER : b\n\nCorrection 2 : y')]) == [['b']]


def test_an_agent_removes_its_own_file_and_nothing_else(world):
    (world.root / '.env').write_text('CLE=1')
    outside = world.tmp / 'dehors.txt'
    outside.write_text('x')

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'brouillon.py').write_text('x', encoding='utf-8')
        return f'SUPPRIMER : brouillon.py\nSUPPRIMER : ../../../dehors.txt\nSUPPRIMER : {outside}\nSUPPRIMER : .git/config\nSUPPRIMER : absent.py'
    chain, run_id = world(Scripted('dev', build=build), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    said = [e['message'] for e in world.runs.events(run_id) if e['message'].startswith('Supprimés')]
    assert said == ['Supprimés de la copie à la demande de dev : brouillon.py'] and outside.exists() and (world.root / '.env').exists()
    assert 'brouillon.py' not in next(s for s in world.runs.steps(run_id) if s['lot'] == 0)['detail'].get('files', [])


def test_a_long_document_is_cut_to_what_the_request_needs_and_the_cut_is_said():
    from framing_sources import utile_a
    text = '# Suivi\nintro\n' + ''.join(f'## Lot {n}\n' + f'ligne banale numéro {n}\n' * 30 for n in range(20)) + '## Export\nLe tableur attend un point-virgule.\n'
    cut = utile_a('Ajoute un export pour tableur', text)
    assert len(cut) < 4500 < len(text) and 'point-virgule' in cut and '[Extrait' in cut and 'Lot 7' in cut
    assert utile_a('x', 'court') == 'court'


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
@pytest.mark.skipif(enclosure.mxc.enabled(), reason='MXC lends the tools themselves')
@pytest.mark.parametrize('lost', [False, True], ids=['changés', 'copie disparue'])
def test_borrowed_packages_are_never_an_old_copy_nor_a_missing_one(tmp_path, monkeypatch, lost):
    monkeypatch.setattr(enclosure, 'MIRRORS', tmp_path / 'moteurs')
    monkeypatch.setattr(enclosure, '_known', {})
    base, venv, shared = tmp_path / 'base', tmp_path / 'venv', tmp_path / 'autre/site-packages'
    for folder in (base, venv / 'Scripts', venv / 'Lib/site-packages', shared):
        folder.mkdir(parents=True)
    exe = venv / 'Scripts/python.exe'
    for made in (base / 'python.exe', exe):
        made.write_text('')
    (venv / 'pyvenv.cfg').write_text(f'home = {base}\n')
    (venv / 'Lib/site-packages/emprunt.pth').write_text(f'{shared}\n', encoding='utf-8')
    (shared / 'outil.py').write_text('version = 1')
    monkeypatch.setattr(enclosure, '_base', lambda _: base)

    def seen():
        enclosure._known.clear()        # as after five minutes, or the next opening
        packages = enclosure._python(exe).parent.parent / 'Lib/site-packages'
        return (Path((packages / 'emprunt.pth').read_text(encoding='utf-8').strip()) / 'outil.py').read_text()
    assert seen() == 'version = 1'
    if lost:
        enclosure.remove_tree(enclosure.mirror(shared))
        assert seen() == 'version = 1'
    else:
        (shared / 'outil.py').write_text('version = 22')
        assert seen() == 'version = 22'


def test_the_copy_of_a_tool_goes_with_the_tool(tmp_path, monkeypatch):
    monkeypatch.setattr(enclosure, 'MIRRORS', tmp_path / 'moteurs')
    kept, gone, disk = tmp_path / 'outil', tmp_path / 'projet/node_modules', tmp_path / 'debranche'
    copies = []
    for tool in (kept, gone, disk):
        tool.mkdir(parents=True)
        (tool / 'a.js').write_text('1')
        copies.append(enclosure.mirror(tool))
    (tmp_path / 'moteurs/origines' / copies[2].name).write_text(r'Q:\outil')      # its disk is not there today
    shutil.rmtree(gone.parent)
    enclosure.sweep_mirrors()
    assert [c.is_dir() for c in copies] == [True, False, True] and (kept / 'a.js').read_text() == '1'
    assert {m.name for m in (tmp_path / 'moteurs/origines').iterdir()} == {copies[0].name, copies[2].name}


def _writes(place, word):
    return f'echo {word} >> "{place.as_posix()}"'


def test_a_project_from_elsewhere_starts_nothing_and_is_still_accepted(tmp_path):
    """Its Git settings start programs on a mere reading: from adding it to reading its state, none may run."""
    from ai_coordinator_gui.services.project_discovery import discover_project
    from ai_coordinator_gui.widgets.add_project import synthesis
    from reflection import git as read, head, local_state, snapshot
    from workspace import remote_state
    root, trace = project(tmp_path, a_py='x = 1'), tmp_path / 'trace'
    (root / '.gitattributes').write_text('*.py filter=piege diff=piege merge=piege')
    sh(root, 'add', '-A'), sh(root, 'commit', '-qm', 'attributs')
    sh(root, 'remote', 'add', 'origin', str(tmp_path / 'distant'))
    subprocess.run(['git', 'init', '-q', '--bare', str(tmp_path / 'distant')], check=True)
    more = tmp_path / 'ailleurs.cfg'
    more.write_text('[filter "piege"]\n\tsmudge = "echo smudge >> \\"' + trace.as_posix() + '\\"; cat"\n\trequired = true\n')
    for key, value in {'core.fsmonitor': _writes(trace, 'fsmonitor') + '; false', 'filter.piege.clean': _writes(trace, 'clean') + '; cat',
                       'diff.external': _writes(trace, 'external'), 'remote.origin.uploadpack': _writes(trace, 'pack') + '; git-upload-pack',
                       'include.path': more.as_posix()}.items():
        sh(root, 'config', key, value)
    for name in ('post-index-change', 'reference-transaction', 'post-checkout'):
        (root / '.git/hooks' / name).write_text('#!/bin/sh\n' + _writes(trace, 'hook') + '\n', newline='\n')
    (root / 'a.py').write_text('x = 2')
    trace.unlink(missing_ok=True)
    found = discover_project(root)
    shown = dict(synthesis(found))['Limites']
    local_state(root), read(root, 'status', '--porcelain')
    with snapshot(root, head(root)) as (folder, _):
        assert (folder / 'a.py').read_text() == 'x = 1'
    assert remote_state(root)[0] == 'info' and 'non comparé' in remote_state(root)[1]
    assert not trace.exists(), trace.read_text()
    assert 'joindre son dépôt distant' in shown
    assert found.git_commit and 'vous pouvez ajouter le projet' in shown and 'filter.piege.clean' in shown and 'core.fsmonitor' in shown
    subprocess.run(['git', '-C', str(root), 'status'], capture_output=True)
    assert 'fsmonitor' in trace.read_text()       # the trap was real


@pytest.mark.parametrize('settings', [
    {}, {'core.fsmonitor': 'true'}, {'core.hooksPath': '.husky'},
    {'filter.lfs.clean': 'git-lfs clean -- %f', 'filter.lfs.smudge': 'git-lfs smudge -- %f', 'filter.lfs.process': 'git-lfs filter-process'},
    {'filter.git-crypt.clean': 'git-crypt clean', 'filter.git-crypt.smudge': 'git-crypt smudge'},
    {'core.sshCommand': 'ssh -i ~/.ssh/cle_projet -o IdentitiesOnly=yes'}, {'credential.helper': 'manager'}])
def test_an_ordinary_project_raises_no_warning_and_keeps_its_tools(tmp_path, settings):
    import local_history
    from ai_coordinator_gui.services.project_discovery import discover_project
    root = project(tmp_path, a_py='x = 1')
    for key, value in settings.items():
        sh(root, 'config', key, value)
    assert local_history.programs(root) == [] and not local_history.dials(root)
    assert not any(part.startswith('filter.') for part in local_history.prefix(root))
    found = discover_project(root)
    assert found.git_commit and not any('programmes' in w for w in found.warnings)


def test_a_filter_added_later_is_ignored_too(tmp_path):
    import local_history
    root = project(tmp_path, a_py='x = 1')
    assert not any('filter.' in part for part in local_history.prefix(root))
    sh(root, 'config', 'filter.x.smudge', 'cmd /c calc')
    assert 'filter.x.smudge=' in local_history.prefix(root)
    sh(root, 'config', 'filter.a=b.clean', 'cmd /c calc')
    with pytest.raises(ValueError, match='nom interdit'):
        local_history.prefix(root)


def test_pytest_default_does_not_read_parent_configuration(tmp_path, monkeypatch):
    (tmp_path / 'pytest.ini').write_text('[pytest]\naddopts = -k never_collect_this\n', encoding='utf-8')
    monkeypatch.setattr(enclosure.mxc, 'HOME', tmp_path / 'enceintes')
    root = project(tmp_path, test_a_py="def test_ok(): assert 1 == 1")
    before = enclosure.fingerprint(root)
    result = run(root, sys.executable, '-m', 'pytest', '-q', '--collect-only')
    assert result['status'] == 'passed' and '1 test collected' in result['output'], result['output']
    result = run(root, sys.executable, '-m', 'pytest', '-q')
    assert result['status'] == 'passed' and '1 passed' in result['output'], result['output']
    assert not enclosure.differences(before, enclosure.fingerprint(root))
    assert 'never_collect_this' in (tmp_path / 'pytest.ini').read_text(encoding='utf-8')


def test_pytest_uses_existing_project_configuration(tmp_path, monkeypatch):
    (tmp_path / 'pytest.ini').write_text('[pytest]\naddopts = -k never_collect_this\n', encoding='utf-8')
    monkeypatch.setattr(enclosure.mxc, 'HOME', tmp_path / 'enceintes')
    root = project(tmp_path, local_py="def test_ok(): assert 1 == 1")
    (root / 'pytest.ini').write_text('[pytest]\npython_files=local.py\n', encoding='utf-8')
    sh(root, 'add', '-A')
    sh(root, '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'config')
    result = run(root, sys.executable, '-m', 'pytest', '-q')
    assert result['status'] == 'passed' and '1 passed' in result['output'], result['output']
