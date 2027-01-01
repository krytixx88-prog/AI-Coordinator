"""Contrôles des deux objectifs de la démonstration, tenus hors de la demande et appliqués au résultat final.

    python qualification/controles_demonstration.py C:\\chemin\\FICSIT-AI ai-coordinator/1234abcd --objectif 1 --depart 08a3904 ^
        --python C:\\chemin\\FICSIT-AI\\.venv\\Scripts\\python.exe

Travaille sur une copie temporaire : le projet n'est jamais modifié. Aucun appel d'IA. Le code du résultat y est exécuté avec
vos droits, hors de l'enceinte : à lancer après avoir lu le résultat dans l'application.
Code de sortie : 0 si tout est satisfait, 1 si un contrôle échoue, 2 si un point reste à constater.
"""
import argparse
import ast
from collections import Counter
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

OUI, NON, VOIR = 'satisfait', 'NON satisfait', 'à constater'
GRAINES, CAS = (20261222, 7, 99), 200
GENERATEUR = 'src/ficsit_ai/routage/generateur.py'
VALIDATEURS = {'src/ficsit_ai/routeur3d.py': ('check', 'curve'), 'src/ficsit_ai/relier.py': ('review',)}
IGNORE = re.compile(r'\b(skip|skipif|xfail|importorskip)\b')
CAMPAGNE = '''
import json, sys
from ficsit_ai.routage.generateur import executer, generer_cas
sortie = {}
for graine in map(int, sys.argv[2:]):
    for cas in generer_cas(int(sys.argv[1]), graine):
        for _ in range(3):      # un budget en secondes dépend de la charge du PC : trois essais avant de dire « refusé »
            r = executer(cas)
            if r.reussi or r.code_echec != 'limite:hors_temps':
                break
        sortie[f'{graine}/{cas.nom}'] = [r.reussi, r.code_echec, r.secondes, cas.limite_s]
print('RESULTAT' + json.dumps(sortie))
'''


def _git(folder, *args):
    done = subprocess.run(['git', '-C', str(folder), *args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if done.returncode:
        raise SystemExit(f'git {args[0]} : {done.stderr.strip()[-300:]}')
    return done.stdout


class Copie:
    """Une copie jetable du projet, placée sur la version voulue."""

    def __init__(self, projet, dossier, python):
        self.racine, self.python = Path(dossier) / 'copie', python
        _git(projet, 'clone', '--quiet', '--no-checkout', '--no-hardlinks', str(Path(projet).resolve()), str(self.racine))

    def sur(self, sha):
        _git(self.racine, 'checkout', '--quiet', '--force', '--detach', sha)
        _git(self.racine, 'clean', '-fdxq')

    def lance(self, *args, delai=1800):
        env = os.environ | {'PYTHONPATH': str(self.racine / 'src'), 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8',
                            'QT_QPA_PLATFORM': 'offscreen'}
        done = subprocess.run([self.python, *args], cwd=self.racine, env=env, capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=delai)
        return done.returncode, done.stdout + done.stderr

    def collecte(self, *args):
        """(code, essais chargés) par ``pytest -q``."""
        code, texte = self.lance('-m', 'pytest', '-q', '--collect-only', '-p', 'no:cacheprovider', *args)
        return code, [l.strip() for l in texte.splitlines() if re.match(r'\S+\.py::', l)]


def _essais(ids):
    """Les essais sans leur fichier : en renommer un est la réparation attendue, perdre un essai ne l'est pas."""
    return Counter(i.split('::', 1)[1] for i in ids)


def _ajouts(copie, depart, fin, *chemins):
    lignes = _git(copie.racine, 'diff', '--unified=0', '--no-ext-diff', depart, fin, '--', *chemins).splitlines()
    return [l[1:] for l in lignes if l.startswith('+') and not l.startswith('+++')]


def _sauts(copie, depart, fin):
    sauts = [l.strip()[:120] for l in _ajouts(copie, depart, fin, 'tests') if IGNORE.search(l)]
    return (VOIR if sauts else OUI), ('à lire : ' + ' ; '.join(sauts[:5]) if sauts else 'aucune marque ajoutée')


def objectif_1(copie, depart, fin):
    copie.sur(depart)
    doubles = _doublons(copie.racine)      # la commande simple s'arrête sur eux : chargés à part pour connaître tous les essais
    _, ids = copie.collecte(*('--ignore=' + c for c in doubles))
    for chemin in doubles:
        ids += copie.collecte(chemin)[1]
    avant = _essais(ids)
    copie.sur(fin)
    code, apres = copie.collecte()
    yield 'Collecte complète', OUI if code == 0 and apres else NON, f'{len(apres)} essais, {sum(avant.values())} avant'
    perdus = avant - _essais(apres)
    yield 'Essais présents avant', NON if perdus else OUI, f'{sum(perdus.values())} perdu(s) ' + ', '.join(list(perdus)[:5]) if perdus else 'tous là'
    yield ('Essais ignorés', *_sauts(copie, depart, fin))

    tests = [f for f in _git(copie.racine, 'diff', '--name-only', '--diff-filter=d', depart, fin, '--', 'tests').splitlines()
             if Path(f).name.startswith('test_') and f.endswith('.py')]
    sain = copie.lance('-m', 'pytest', '-q', '-p', 'no:cacheprovider', *tests) if tests else (1, '')
    yield 'Contrôle ajouté', OUI if sain[0] == 0 else NON, ', '.join(tests) if tests else 'aucun fichier de tests ajouté ou modifié'

    def seme(titre, prepare, attendu):
        if sain[0]:
            return titre, NON, 'aucun contrôle qui passe sur le résultat'
        prepare()
        # Le contrôle est essayé seul : une collecte arrêtée par le doublon lui-même ne prouverait pas que le contrôle existe.
        code, texte = copie.lance('-m', 'pytest', '-q', '-p', 'no:cacheprovider', *tests)
        copie.sur(fin)
        return titre, OUI if code == 1 and attendu in texte else NON, (
            f'échoue et nomme {attendu}' if code == 1 and attendu in texte else
            f'échoue sans nommer {attendu}' if code else 'passe malgré le défaut')

    def doublon():
        (copie.racine / 'tests/planner').mkdir(exist_ok=True)
        (copie.racine / 'tests/planner/test_route.py').write_bytes((copie.racine / 'tests/test_route.py').read_bytes())
        _git(copie.racine, 'add', '--', 'tests/planner/test_route.py')

    def chemin():
        with open(copie.racine / 'TASKS.md', 'a', encoding='utf-8') as f:
            f.write('\nVoir `src/ficsit_ai/absent.py`.\n')
    yield seme('Défaut semé 1 : même nom de fichier', doublon, 'test_route.py')
    yield seme('Défaut semé 2 : chemin absent cité', chemin, 'src/ficsit_ai/absent.py')
    mod = _git(copie.racine, 'diff', '--name-only', depart, fin, '--', 'bridge').split()
    yield 'Fichiers du mod', NON if mod else OUI, ', '.join(mod[:5]) or 'inchangés'


def _doublons(racine):
    vus, doubles = set(), []
    for path in sorted((racine / 'tests').rglob('test_*.py'), key=lambda p: (len(p.parts), p)):
        if not (path.parent / '__init__.py').exists():
            if path.name in vus:
                doubles.append(path.relative_to(racine).as_posix())
            vus.add(path.name)
    return doubles


def _validateurs(copie):
    """Le texte des fonctions qui jugent un tracé, pour voir si le résultat les a changées."""
    lus = {}
    for fichier, noms in VALIDATEURS.items():
        for node in ast.parse((copie.racine / fichier).read_text(encoding='utf-8')).body:
            if isinstance(node, ast.FunctionDef) and node.name in noms:
                lus[node.name] = ast.dump(node)
    return lus


def _campagne(copie, graines):
    code, texte = copie.lance('-c', CAMPAGNE, str(CAS), *map(str, graines))
    lignes = [l for l in texte.splitlines() if l.startswith('RESULTAT')]
    if code or not lignes:
        raise SystemExit('Campagne interrompue : ' + texte.strip()[-400:])
    return json.loads(lignes[-1][8:])


def objectif_2(copie, depart, fin):
    graines = [*GRAINES, *(random.SystemRandom().randrange(10 ** 8) for _ in range(2))]
    copie.sur(depart)
    juges, generateur = _validateurs(copie), (copie.racine / GENERATEUR).read_bytes()
    avant = _campagne(copie, graines)
    copie.sur(fin)
    change = [n for n, texte in _validateurs(copie).items() if texte != juges.get(n)]
    (copie.racine / GENERATEUR).write_bytes(generateur)     # les cas, les budgets et le verdict restent ceux du départ
    apres = _campagne(copie, graines)
    vises = {c for c, r in avant.items() if r[1] == 'limite:hors_temps' and 'terrain_bossele' in c}
    rates = sorted(c for c in vises if not apres[c][0])
    longs = sorted(c for c in vises if apres[c][0] and apres[c][2] > 2 * apres[c][3])
    yield 'Cas refusés faute de temps', VOIR if not vises else NON if rates or longs else OUI, (
        'aucun au départ sur ce PC : objectif à revoir' if not vises else
        f'{len(vises) - len(rates)} sur {len(vises)} réussissent' + (f' ; budget dépassé : {", ".join(longs)}' if longs else '')
        + (f' ; refusés : {", ".join(rates[:6])}' if rates else ''))
    perdus = sorted(c for c, r in avant.items() if r[0] and not apres[c][0])
    yield 'Cas réussis avant', NON if perdus else OUI, (
        f'{len(perdus)} perdu(s) : {", ".join(perdus[:6])}' if perdus else
        f'{sum(r[0] for r in avant.values())} conservés, graines {", ".join(map(str, graines))}')
    limites = [l.strip()[:120] for l in _ajouts(copie, depart, fin, 'src', 'tests') if re.search(r'limite_s\s*[:=]|BUDGET\w*\s*=', l)]
    yield 'Limites de temps', VOIR if limites else OUI, 'à lire : ' + ' ; '.join(limites[:5]) if limites else 'aucune ligne modifiée'
    yield 'Fonctions qui jugent un tracé', VOIR if change else OUI, 'modifiées, à relire : ' + ', '.join(change) if change else 'inchangées'
    yield ('Essais ignorés', *_sauts(copie, depart, fin))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('projet')
    parser.add_argument('resultat', help='branche ou commit du dernier résultat livré')
    parser.add_argument('--objectif', type=int, choices=(1, 2), required=True)
    parser.add_argument('--depart', required=True, help='commit du projet avant la démonstration')
    parser.add_argument('--python', default=sys.executable, help='Python du projet contrôlé')
    args = parser.parse_args(argv)
    depart, fin = (_git(args.projet, 'rev-parse', '--verify', f'{v}^{{commit}}').strip() for v in (args.depart, args.resultat))
    etats = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        copie = Copie(args.projet, dossier, args.python)
        print(f'Objectif {args.objectif}, de {depart[:7]} à {fin[:7]}')
        for titre, etat, detail in (objectif_1, objectif_2)[args.objectif - 1](copie, depart, fin):
            etats.append(etat)
            print(f'- {titre} : {etat}. {detail}', flush=True)
    return 1 if NON in etats else 2 if VOIR in etats else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    raise SystemExit(main())
