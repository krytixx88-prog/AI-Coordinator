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
pytestmark = pytest.mark.skipif(not NODE, reason="Node absent")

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
