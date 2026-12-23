"""Contrôle un référentiel de validation et donne les scores enregistrés. Lecture seule.

Usage : python validation/controler.py validation/ficsit_ai_efe570b.json "<dossier du projet>"
"""
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path


def main(reference, projet):
    data = json.loads(Path(reference).read_text(encoding='utf-8'))
    fichiers, faux, scores = {}, [], defaultdict(lambda: defaultdict(int))
    for e in data['elements']:
        if e['source'] not in fichiers:
            fichiers[e['source']] = subprocess.run(
                ['git', '-C', projet, 'show', f"{data['commit']}:{e['source']}"],
                capture_output=True, check=True).stdout.decode('utf-8').splitlines()
        lignes = fichiers[e['source']]
        if e['ligne'] > len(lignes) or e['extrait'] not in lignes[e['ligne'] - 1]:
            faux.append(e['id'])
        scores[e['categorie']][e['claude']] += 1
    if len({e['id'] for e in data['elements']}) != len(data['elements']):
        faux.append('identifiants en double')
    print(f"{len(data['elements'])} éléments, {len(fichiers)} documents, citations fausses : {faux or 'aucune'}")
    print('catégorie : distincts / distincts ou cités / total')
    for nom, s in scores.items():
        total = sum(s.values())
        print(f"{nom} : {s['oui']} / {s['oui'] + s['cite']} / {total}"
              f" ({100 * s['oui'] / total:.0f} % ; {100 * (s['oui'] + s['cite']) / total:.0f} %)")
    return bool(faux)


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
