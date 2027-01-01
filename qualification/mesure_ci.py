"""Mesure temporaire sur les machines gratuites de GitHub : un passage de comparer.py par étape, résultat en annotations.

    python qualification/mesure_ci.py MODE ENCEINTE RANG [--seme] [--essai]

Même commande, même collecte et mêmes preuves que comparer.py ; seule la limite de 1 200 s par commande est levée, ici
seulement, pour connaître la durée réelle du passage en série. Les annotations se lisent sans droit ni stockage."""
import argparse
import base64
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import traceback
import zlib
from contextlib import contextmanager
from pathlib import Path

import comparer

LIMITE_S = 7200.0
MORCEAU = 3400


class Libre:
    """Hors enceinte : copie jetable et dossiers temporaires propres, droits ordinaires, comme la validation GitHub."""

    def __init__(self, clone, maison):
        self.copy, self.own, self.sid, self.mxc = maison / 'projet', maison / 'personnel', None, False
        (self.own / 'temp').mkdir(parents=True)
        comparer.cloner(clone, 'HEAD', self.copy)

    def command(self, argv, plain=False, temp=None):
        temp = str(temp or self.own / 'temp')
        return [str(w) for w in argv], {**dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), temp), 'QT_QPA_PLATFORM': 'offscreen'}


@contextmanager
def libre(clone):
    maison = Path(tempfile.mkdtemp(prefix='libre-'))
    try:
        yield Libre(clone, maison)
    finally:
        shutil.rmtree(maison, ignore_errors=True)


def publier(titre, donnees):
    texte = base64.b85encode(zlib.compress(json.dumps(donnees, ensure_ascii=False).encode(), 9)).decode()
    texte = texte.replace('%', '%25')
    parts, debut = [], 0
    while debut < len(texte):
        fin = min(len(texte), debut + MORCEAU)
        while fin < len(texte) and '%' in texte[fin - 2:fin]:
            fin -= 1
        parts.append(texte[debut:fin])
        debut = fin
    for i, part in enumerate(parts):
        niveau = ('notice', 'warning', 'error')[min(i // 10, 2)]      # dix annotations par niveau et par étape
        print(f'::{niveau} title={titre} {i + 1}/{len(parts)}::{part}', flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('mode', choices=('serie', 'parallele'))
    a.add_argument('enceinte', choices=('libre', 'enceinte'))
    a.add_argument('rang')
    a.add_argument('--commit', required=True)
    a.add_argument('--seme', action='store_true')
    a.add_argument('--essai', action='store_true')
    o = a.parse_args()
    titre = f'S4 {o.enceinte} {o.mode} {o.rang}' + (' essai' if o.essai else '')
    comparer.TEST_TIMEOUT_S = LIMITE_S
    dossier = Path(tempfile.mkdtemp(prefix='mesure-'))
    clone = dossier / 'projet'
    try:
        sha = comparer.cloner(comparer.RACINE, o.commit, clone)
        commandes = [[str(w) for w in c] for c in comparer.detect_commands(clone)]
        if o.essai:
            commandes = [[*commandes[0][:4], comparer.groupes.SAME_ROOT, 'tests/test_audit_priority.py', 'tests/test_groupes.py',
                          'tests/test_catalogue.py', 'tests/test_gui_health.py']]
        seme = ''
        if o.seme:
            assert not comparer.verifier_defauts(clone, comparer.DEFAUTS), comparer.verifier_defauts(clone, comparer.DEFAUTS)
            seme = comparer.semer(clone, comparer.DEFAUTS)
        debut = time.time()
        p = comparer.passage(libre if o.enceinte == 'libre' else comparer.Enclosure, clone, commandes, o.mode,
                             threading.Event(), os.cpu_count())
        individus = p.pop('individus', None)
        fichiers = {}
        detail = [{k: v for k, v in c.items() if k in ('statut', 'raison', 'comptes', 'duree_s', 'incomplet', 'groupes')}
                  for c in p.pop('commandes', None) or []]
        donnees = {**p, 'commit': sha, 'seme': seme, 'coeurs': os.cpu_count(), 'python': sys.version, 'debut': debut, 'detail': detail,
                   'commandes': [' '.join(c) for c in commandes]}
        donnees['sortie'] = (p.get('sortie') or '')[-1200:]
        if individus is not None:
            for nid, etat in individus.items():
                fichiers[nid.split('::')[0]] = fichiers.get(nid.split('::')[0], 0) + 1
            donnees.update(nombre=len(individus), par_fichier=fichiers,
                           ids=hashlib.sha256('\n'.join(sorted(individus)).encode()).hexdigest(),
                           non_reussis={n: e for n, e in sorted(individus.items()) if e != 'passed'})
        donnees['durees_fichiers'] = HISTORIQUE
        publier(titre, donnees)
    except BaseException:
        publier(titre + ' ECHEC', {'trace': traceback.format_exc()[-6000:]})
        raise
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


HISTORIQUE = {}
_lire = comparer.groupes.read_junit


def lire(chemin, *, proof=None):
    """Durée de chaque fichier d'essais, relevée au passage dans les rapports déjà lus."""
    trouve = _lire(chemin, proof=proof)
    for (classe, _), (_, secondes) in (trouve or {}).items():
        morceaux = classe.split('.')
        nom = next((m for m in morceaux if m.startswith('test_')), classe)
        HISTORIQUE[nom] = round(HISTORIQUE.get(nom, 0) + secondes, 2)
    return trouve


comparer.groupes.read_junit = lire

if __name__ == '__main__':
    main()
