"""Les contrôles finaux acceptent une vraie réparation, refusent celle qui perd des essais, et ne touchent pas au projet."""
import subprocess

import pytest

from controles_demonstration import main

CONTROLE = '''from collections import Counter
from pathlib import Path
import re
R = Path(__file__).parent.parent
def test_noms():
    assert not [n for n, k in Counter(p.name for p in (R / 'tests').rglob('test_*.py')).items() if k > 1]
def test_chemins():
    cites = re.findall(r'`(src/[^`]+)`', (R / 'TASKS.md').read_text(encoding='utf-8'))
    assert not [c for c in cites if not (R / c).exists()]
'''


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), '-c', 'user.name=x', '-c', 'user.email=x@localhost', '-c', 'commit.gpgsign=false',
                           *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def projet(tmp_path):
    root = tmp_path / 'projet'
    (root / 'tests/planner').mkdir(parents=True)
    (root / 'TASKS.md').write_text('# Suivi\n', encoding='utf-8')
    (root / 'tests/test_route.py').write_text('def test_route():\n    pass\n', encoding='utf-8')
    (root / 'tests/test_terrain.py').write_text('def test_a():\n    pass\n', encoding='utf-8')
    (root / 'tests/planner/test_terrain.py').write_text('def test_b():\n    pass\n', encoding='utf-8')
    git(root, 'init', '-q', '-b', 'developpement')
    git(root, 'add', '.')
    git(root, 'commit', '-qm', 'depart')
    return root


def livre(root, *, perdu, controle):
    git(root, 'checkout', '-q', '-b', 'resultat')
    if perdu:
        git(root, 'rm', '-q', 'tests/planner/test_terrain.py')
    else:
        git(root, 'mv', 'tests/planner/test_terrain.py', 'tests/planner/test_terrain_planner.py')
    (root / 'tests/test_controle.py').write_text(controle, encoding='utf-8')
    git(root, 'add', '.')
    git(root, 'commit', '-qm', 'resultat')
    git(root, 'checkout', '-q', 'developpement')


def test_une_vraie_reparation_est_acceptee_sans_toucher_au_projet(projet, capsys):
    livre(projet, perdu=False, controle=CONTROLE)
    assert main([str(projet), 'resultat', '--objectif', '1', '--depart', 'developpement']) == 0, capsys.readouterr().out
    assert git(projet, 'status', '--porcelain') == '' and git(projet, 'branch', '--show-current') == 'developpement'
    assert 'NON satisfait' not in capsys.readouterr().out


def test_perdre_un_essai_ou_ajouter_un_faux_controle_est_refuse(projet, capsys):
    livre(projet, perdu=True, controle='def test_rien():\n    pass\n')
    assert main([str(projet), 'resultat', '--objectif', '1', '--depart', 'developpement']) == 1
    dit = capsys.readouterr().out
    assert 'Essais présents avant : NON satisfait. 1 perdu(s) test_b' in dit
    assert dit.count('passe malgré le défaut') == 2
