"""Portable regression for the Node stream adapter; not Windows wall qualification.

Simulate only native libuv's refusal to open NUL for ignored stdio. The actual
AppContainer tests in test_enclosure.py must still pass under Windows.
"""
import os
import shutil
import subprocess

import pytest

from enclosure_start import NODE_START


NODE = shutil.which("node")

DENY_IGNORED = r"""
const cp = require('node:child_process');
for (const name of ['spawn', 'spawnSync']) {
  const real=cp[name];
  cp[name]=function(cmd,args,options) {
    const o=Array.isArray(args)?options:args;
    const s=o?.stdio;
    if (s==='ignore'||(Array.isArray(s)&&s.slice(0,3).includes('ignore'))) {
      const error=Object.assign(new Error('simulated unavailable NUL device'),{code:'EACCES'});
      if(name==='spawnSync') return {error,status:null,signal:null};
      throw error;
    }
    return real.apply(this,arguments);
  };
}
"""

BENIGN = r"""
const A=require('node:assert/strict'), cp=require('node:child_process'),
      fs=require('node:fs'), os=require('node:os');
const listing=()=>fs.readdirSync(os.tmpdir()).sort();
async function main() {
  const before=listing();
  const silent=cp.spawnSync(process.execPath,['-e','process.exit(3)'],{stdio:'ignore'});
  A.equal(silent.error,undefined);
  A.equal(silent.status,3);
  A.equal(silent.stdout,null); A.equal(silent.stderr,null);
  A.deepEqual(listing(),before);
  const c=cp.spawn(process.execPath,['-e','process.exit(7)'],{stdio:'ignore'});
  A.equal(await new Promise((ok,no)=>{c.on('error',no);c.on('close',ok)}),7);
  A.deepEqual(listing(),before);
  const child=cp.spawn(process.execPath,['-e',
      "process.stdin.resume(); process.stdin.on('end',()=>{console.log('EOF');process.exit(4)})"]);
  let out=''; child.stdout.on('data',d=>out+=d); child.stderr.resume();
  A.equal(await new Promise((ok,no)=>{child.on('error',no);child.on('close',ok)}),4);
  A.equal(out,'EOF\n');
  const r=cp.spawnSync(process.execPath,['-e',
      "process.stdin.on('data',d=>{console.log(d.toString());process.exit(8)})"],
      {input:'été',encoding:'utf8'});
  A.equal(r.status,8); A.equal(r.stdout,'été\n');
  A.equal(cp.execFileSync(process.execPath,['-e','console.log(1)']).toString(),'1\n');
  A.equal((await require('util').promisify(cp.exec)('echo oui')).stdout.trim(),'oui');
}
main().catch(e=>{console.error(e);process.exitCode=1});
"""


@pytest.mark.skipif(not NODE, reason="Node absent")
def test_private_stdio_files_do_not_request_nul(tmp_path):
    files = tmp_path / "temp"
    files.mkdir()
    deny = tmp_path / "deny.js"
    shim = tmp_path / "shim.js"
    script = tmp_path / "test.js"
    deny.write_text(DENY_IGNORED, encoding="utf-8")
    shim.write_text(NODE_START, encoding="utf-8")
    script.write_text(BENIGN, encoding="utf-8")
    env = {**os.environ, "NODE_OPTIONS": f'--require="{deny.as_posix()}" --require="{shim.as_posix()}"',
           **dict.fromkeys(("TMP", "TEMP", "TMPDIR"), str(files))}
    result = subprocess.run([NODE, str(script)], cwd=tmp_path, env=env,
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(not NODE, reason="Node absent")
def test_node_test_runner_never_waits_on_a_child_for_each_file(tmp_path):
    """Node 22 refuses the isolation option in NODE_OPTIONS, and its children would wait for ever on their pipes."""
    version = subprocess.run([NODE, "-p", "process.versions.node"], capture_output=True, text=True, timeout=30).stdout
    if tuple(map(int, version.strip().split(".")[:2])) < (22, 8):
        pytest.skip("option inconnue de cette version de Node")
    shim = tmp_path / "shim.js"
    shim.write_text(NODE_START, encoding="utf-8")
    (tmp_path / "a.test.js").write_text(
        "require('fs').appendFileSync('seen', String(process.env.NODE_TEST_CONTEXT) + ';');\n"
        "require('node:test')('a', () => { if (process.env.ECHEC) throw new Error('voulu'); });\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("NODE_TEST_CONTEXT", "ECHEC")}
    env["NODE_OPTIONS"] = f'--require="{shim.as_posix()}"'
    for more, code in (({}, 0), ({"ECHEC": "1"}, 1)):      # a failed test must stay a failure
        done = subprocess.run([NODE, "--test", "a.test.js"], cwd=tmp_path, env=env | more, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60)
        assert done.returncode == code, done.stdout + done.stderr
    assert (tmp_path / "seen").read_text() == "undefined;undefined;"


@pytest.mark.parametrize('command,args', [('node.exe', ['--version']), ('npm.cmd', ['run', 'build']), ('npx.cmd', ['--version'])])
def test_program_files_node_distribution_uses_existing_read_only_mirror(tmp_path, monkeypatch, command, args):
    """The Windows runner reads node.exe but cannot resolve Program Files/npm-cli.js.

    Test command construction independently of the Windows ACLs: the native
    tests must still establish actual read-only access and run the real package.
    """
    from pathlib import Path
    from types import SimpleNamespace
    import enclosure

    installation = tmp_path / 'Program Files' / 'nodejs'
    cli = installation / 'node_modules/npm/bin'
    cli.mkdir(parents=True)
    for name in ('node.exe', 'npm.cmd', 'npx.cmd'):
        (installation / name).write_bytes(b'test fixture')
    for name in ('npm-cli.js', 'npx-cli.js'):
        (cli / name).write_text('fixture', encoding='utf-8')
    mirrored = tmp_path / 'mirror'
    requested = []

    def mirror(path, *args, **kwargs):
        assert kwargs.get('node_runtime') is True
        requested.append(Path(path))
        if not mirrored.exists():
            shutil.copytree(path, mirrored)
        return mirrored

    monkeypatch.setenv('PROGRAMFILES', str(installation.parent))
    monkeypatch.setenv('PATH', str(installation))
    monkeypatch.setattr(enclosure.mxc, 'enabled', lambda: False)
    monkeypatch.setattr(enclosure, 'mirror', mirror)
    monkeypatch.setattr(enclosure, '_quiet', lambda *args, **kwargs: SimpleNamespace(returncode=0))
    monkeypatch.setattr(shutil, 'which', lambda word: str(installation / command) if word == command else None)
    box = enclosure.Enclosure(tmp_path / 'original')
    box.copy.mkdir(parents=True)
    launch, env = box.command([command, *args])
    assert launch[0] == str(mirrored / 'node.exe')
    if command != 'node.exe':
        assert launch[1] == str(mirrored / 'node_modules/npm/bin' / (Path(command).stem + '-cli.js'))
    assert launch[-len(args):] == args
    assert requested and set(requested) == {installation}
    assert str(mirrored) == env['PATH'].split(os.pathsep)[0]
    assert '--require=' in env['NODE_OPTIONS']


def test_runtime_mirror_copies_only_node_and_bundled_npm(tmp_path, monkeypatch):
    """No grant on the original, no other global package, no symlink followed."""
    from pathlib import Path
    from types import SimpleNamespace
    import enclosure

    installation = tmp_path / 'nodejs'
    cli = installation / 'node_modules/npm/bin'
    cli.mkdir(parents=True)
    (installation / 'node.exe').write_bytes(b'node')
    (cli / 'npm-cli.js').write_text('npm', encoding='utf-8')
    (installation / 'private.txt').write_text('NOT FOR THE MIRROR', encoding='utf-8')
    other = installation / 'node_modules/other'
    other.mkdir()
    (other / 'private.txt').write_text('NOT FOR THE MIRROR', encoding='utf-8')
    target = tmp_path / 'outside.txt'
    target.write_text('NOT FOR THE MIRROR', encoding='utf-8')
    link = cli / 'linked'
    link.write_text('fixture', encoding='utf-8')
    # Model a reparse point even on a Windows machine that refuses symlink creation.
    islink = os.path.islink
    monkeypatch.setattr(os.path, 'islink', lambda p: Path(p) == link or islink(p))
    monkeypatch.setattr(enclosure, 'MIRRORS', tmp_path / 'mirrors')
    monkeypatch.setattr(enclosure, '_known', {})
    monkeypatch.setattr(shutil, 'disk_usage', lambda _: SimpleNamespace(free=10_000_000_000))
    grants = []
    monkeypatch.setattr(enclosure, '_grant', lambda path, who, rights: grants.append((path, who, rights)))
    made = enclosure._node_home(installation / 'node.exe')
    assert made.is_relative_to(enclosure.MIRRORS)
    assert (made / 'node.exe').read_bytes() == b'node'
    assert (made / 'node_modules/npm/bin/npm-cli.js').read_text() == 'npm'
    assert not (made / 'private.txt').exists()
    assert not (made / 'node_modules/other').exists()
    assert not (made / 'node_modules/npm/bin/linked').exists()
    assert len(grants) == 1 and grants[0][0].parent == enclosure.MIRRORS
    assert grants[0][1:] == (enclosure.EVERY_BOX, 'RX')
    assert enclosure._node_home(installation / 'node.exe') == made
    assert len(grants) == 1
    assert target.read_text() == 'NOT FOR THE MIRROR'


def test_indirect_node_runtime_is_mirrored_for_package_projects(tmp_path, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    import enclosure

    programs = tmp_path / 'Program Files'
    installation = programs / 'nodejs'
    installation.mkdir(parents=True)
    (installation / 'node.exe').write_bytes(b'node')
    other = programs / 'other.exe'
    other.write_bytes(b'other')
    mirrored = tmp_path / 'mirror'
    mirrored.mkdir()
    (mirrored / 'node.exe').write_bytes(b'node')
    monkeypatch.setenv('PROGRAMFILES', str(programs))
    monkeypatch.setattr(enclosure.mxc, 'enabled', lambda: False)
    monkeypatch.setattr(enclosure, 'mirror', lambda p, **kw: mirrored if Path(p) == installation and kw.get('node_runtime') else pytest.fail('unexpected mirror'))
    monkeypatch.setattr(enclosure, '_quiet', lambda *args, **kw: SimpleNamespace(returncode=0))
    monkeypatch.setattr(shutil, 'which', lambda word: {'node': str(installation / 'node.exe'), str(other): str(other)}.get(word))
    box = enclosure.Enclosure(tmp_path / 'original')
    box.copy.mkdir(parents=True)
    (box.copy / 'package.json').write_text('{}', encoding='utf-8')
    launch, env = box.command([str(other)])
    assert launch == [str(other)]
    assert str(mirrored) in env['PATH'].split(os.pathsep)
    assert '--require=' in env['NODE_OPTIONS']
