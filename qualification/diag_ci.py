"""Temporaire : message de Git dans l'enceinte, appelé par un essai."""
import tempfile, threading
from pathlib import Path
import comparer, mesure_ci
d = Path(tempfile.mkdtemp(prefix='diag-')); c = d / 'projet'
comparer.cloner(comparer.RACINE, 'HEAD', c)
cmd = comparer.detect_commands(c)[0][0]
CODE = '''
import os, shutil, subprocess, tempfile
g = shutil.which("git"); print("git", g, os.getcwd())
t = tempfile.mkdtemp()
def go(nom, argv, **k):
    r = subprocess.run(argv, capture_output=True, text=True, errors="replace", **k)
    print("==", nom, r.returncode, r.stdout[-200:], r.stderr[-700:])
go("version", ["git", "--version"])
go("init", ["git", "-C", t, "init"])
go("init devnull", ["git", "-C", t, "init"], stdin=subprocess.DEVNULL)
base = os.path.dirname(os.path.dirname(g))
for m in ("clangarm64", "mingw64"):
    p = os.path.join(base, m, "bin", "git.exe")
    if os.path.exists(p): go(m, [p, "-C", t, "init"])
go("trace", ["git", "-C", t, "init"], env={**os.environ, "GIT_TRACE": "1", "GIT_TRACE_SETUP": "1"})
'''
res = {}
with comparer.Enclosure(c) as boite:
    r = comparer.run_commands(c, [([cmd, '-c', CODE], None)], threading.Event(), box=boite)[0]
    res['git'] = [r['status'], r['output'][-5000:]]
mesure_ci.publier('S4 diag', res)
