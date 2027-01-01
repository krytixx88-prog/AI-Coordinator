"""Temporaire : message d'erreur de quelques essais bloqués dans l'enceinte."""
import re, tempfile, threading
from pathlib import Path
import comparer, mesure_ci
d = Path(tempfile.mkdtemp(prefix='diag-')); c = d / 'projet'
comparer.cloner(comparer.RACINE, 'HEAD', c)
cmd = comparer.detect_commands(c)[0][:4]
res = {}
with comparer.Enclosure(c) as boite:
    for f in ('tests/test_accord_retire.py', 'tests/test_s4_relais.py', 'tests/test_gui_coordination.py', 'tests/test_method.py', 'tests/test_audit_runner.py'):
        r = comparer.run_commands(c, [([*cmd, comparer.groupes.SAME_ROOT, f], None)], threading.Event(), box=boite)[0]
        res[f] = [r['status'], sorted(set(re.findall(r'(?m)^E  .*$', r['output'])))[:12], r['output'][-900:]]
mesure_ci.publier('S4 diag', res)
