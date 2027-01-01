"""Relevé Q-A à Q-I d'un objectif enchaîné, lu dans les bases de l'application sans rien y écrire ni appeler d'IA.

    python qualification/demonstration.py "%LOCALAPPDATA%\\AI-Coordinator-GUI"

Chaque critère est « prouvé », « non prouvé » ou « à constater » quand les bases ne suffisent pas. Rien n'est déduit d'une absence.
"""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

AVANCEES = {'claude', 'codex'}
CONNUES = AVANCEES | {'antigravity', 'opencode', 'ollama'}      # les adaptateurs réels de l'application
PROUVE, NON, VOIR = 'prouvé', 'non prouvé', 'à constater'
INCIDENT = re.compile(r'interrompue|Application rouverte|Relais de|Reprise par|reprise automatique|reprise en \d+ parties|Découpage', re.I)
# Le début des messages : un titre de mission peut contenir « intégrer », et « pas encore ajouté au projet » n'est pas un geste.
GESTE = re.compile(r'par l’utilisateur|^À votre demande|^Vous avez|^Intégré dans|^Résultat ajouté', re.I)


def _lire(path, query, args=()):
    db = sqlite3.connect(f'file:{Path(path).resolve().as_posix()}?mode=ro', uri=True, timeout=10)
    try:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute(query, args)]
    finally:
        db.close()


def _json(value):
    return json.loads(value) if value else {}


def accords(folder):
    """{accord: missions dans l'ordre}, le plus récent en dernier."""
    found = {}
    for run in _lire(Path(folder) / 'missions.db', 'SELECT * FROM runs ORDER BY created_at'):
        objectif = _json(run['tools']).get('objectif')
        if objectif:
            found.setdefault(objectif['accord'], []).append(run | {'objectif': objectif})
    return found


def _inacheve(result):
    """A blocked, uncertain or collection-only result proves no successful check."""
    return (any(result.get(k) for k in ('incomplet', 'nouveaux', 'instables', 'non_verifies',
               'origine_non_verifiee', 'comparaison_non_verifiee', 'droits', 'enceinte'))
            or result.get('nature') == 'non_execute'
            or '--collect-only' in (result.get('argv') or ())
            or '--collect-only' in (result.get('command') or ''))


def _noms(result, key='failed'):
    values = result.get(key) or []
    return set(values) if isinstance(values, list) and all(isinstance(n, str) and n for n in values) else set()


def _anciens(result, run):
    """Return verified, pre-existing failures; None if evidence is missing."""
    if _inacheve(result):
        return None
    if result.get('status') == 'passed':
        return [] if result.get('code') in (0, None) and not result.get('failed') else None
    failed = _noms(result)
    if (result.get('status') != 'failed' or result.get('code') != 1 or not failed
            or failed != _noms(result, 'deja_avant') or not run.get('base_sha')):
        return None
    # S4's actual original-version comparison is tied to the exact starting
    # commit, command, environment and named failures. Merely labelling an
    # error "deja_avant" is not the proof.
    origin = result.get('origine_tests') or {}
    if (origin.get('base') == run['base_sha'] and origin.get('status') == 'failed'
            and origin.get('words') and origin.get('cadre') and not _inacheve(origin)
            and failed <= _noms(origin)):
        return sorted(failed)
    # A fully executed baseline for the same command can also prove this;
    # collection ('ready') or a command with lost identity cannot.
    for old in _json(run.get('baseline')) or []:
        if not isinstance(old, dict):
            continue
        same = (old.get('argv') == result.get('argv') if result.get('argv') else
                bool(result.get('command')) and old.get('command') == result.get('command') and not old.get('argv'))
        if (same and old.get('status') == 'failed' and old.get('code') == 1
                and failed <= _noms(old) and not _inacheve(old)):
            return sorted(failed)
    return None


def _controle(run):
    """Ce qui manque à une mission pour être dite vérifiée, ou ''."""
    tests, review = _json(run['tests']), _json(run['review'])
    results = [r for r in tests.get('results', []) if not r.get('tool')]
    if not results or any(_anciens(r, run) is None for r in results):
        return 'tests absents, incomplets ou en échec'
    if not review:
        return 'contrôle final absent'
    if tests.get('commit') != run['head_sha'] or review.get('commit') != run['head_sha']:
        return 'preuves d’une autre version'
    if review.get('verdict') != 'approved' or any(c['status'] != 'met' for c in review.get('criteria', [])):
        return 'contrôle non approuvé ou critère non validé'
    return '' if review.get('independent') else 'contrôle par l’IA qui a écrit'


def releve(folder, accord=None):
    folder = Path(folder)
    tous = accords(folder)
    if not tous:
        raise ValueError('Aucun objectif enchaîné dans ces données.')
    accord = accord or list(tous)[-1]
    if accord not in tous:
        raise ValueError('Accord inconnu.')
    runs = tous[accord]
    ids = [r['id'] for r in runs]
    marks = ','.join('?' * len(ids))
    base = folder / 'missions.db'
    calls = _lire(base, f'SELECT * FROM calls WHERE run_id IN ({marks}) ORDER BY id', ids)
    events = _lire(base, f'SELECT * FROM events WHERE run_id IN ({marks}) ORDER BY id', ids)
    steps = _lire(base, f"SELECT * FROM steps WHERE run_id IN ({marks}) AND kind='development' ORDER BY id", ids)
    cadrages = [r['framing_id'] for r in runs]
    marks = ','.join('?' * len(cadrages))
    payes = _lire(base, f'SELECT * FROM framing_calls WHERE framing_id IN ({marks}) ORDER BY id', cadrages)
    decisions = {d['framing_id']: d['reason'] for d in _lire(
        folder / 'coordinator.db', f'SELECT framing_id,reason FROM framing_decisions WHERE framing_id IN ({marks})', cadrages)}
    agents = {c['agent'] for c in calls + payes}
    livrees = [r for r in runs if r['state'] == 'delivered']
    deja = list(dict.fromkeys(p for r in runs for p in r['objectif'].get('deja', ())))      # jugées faites au cadrage, jamais lancées
    complet = len(livrees) == len(runs) == runs[0]['objectif']['total'] - len(deja)
    seules = [r for r in runs[1:] if decisions.get(r['framing_id'], '').startswith('Couvert par votre accord')]
    rouvertes = [e for e in events if e['message'].startswith('Application rouverte')]
    criteres = {}

    def dire(cle, etat, preuve):
        criteres[cle] = (etat, preuve)
    dire('Q-A', (VOIR if deja else PROUVE) if complet and len(seules) == len(runs) - 1 else NON,
         f'{len(runs) - len(seules)} confirmation(s) pour {len(runs)} mission(s) sur {runs[0]["objectif"]["total"]} prévues' +
         (f' ; jugé déjà réalisé au cadrage, à relire : {", ".join(deja)}' if deja else ''))
    rangs = [r['objectif']['rang'] for r in runs]
    dire('Q-B', PROUVE if len(runs) > 1 and rangs[0] == 1 and rangs == sorted(set(rangs)) else NON,
         ' ; '.join(f'{n}. {r["title"]} ({sum(s["run_id"] == r["id"] for s in steps)} étape(s))' for n, r in zip(rangs, runs)))
    dire('Q-C', PROUVE if seules and rouvertes else NON,
         f'{len(seules)} départ(s) sans geste, {len(rouvertes)} reprise(s) après réouverture')
    relais = []
    for step in dict.fromkeys(c['step_id'] for c in calls):
        suite = [c for c in calls if c['step_id'] == step]
        relais += [f'{a["agent"]} ({a["outcome"]}) puis {b["agent"]}' for a, b in zip(suite, suite[1:])
                   if a['outcome'] != 'ok' and b['agent'] != a['agent'] and b['outcome'] == 'ok']
    dire('Q-D', PROUVE if relais else NON, ' ; '.join(relais) or 'aucun relais après un échec, un quota ou une panne')
    sans = []
    for r in livrees:
        travail = [c for c in calls if c['run_id'] == r['id']]
        cadre = [c for c in payes if c['framing_id'] == r['framing_id']]
        # A manually supplied initial frame, or an absent call log, cannot
        # prove that a later mission was framed and executed without them.
        if (r['objectif']['rang'] > 1 and any(not c.get('rejected') for c in cadre)
                and any(c['outcome'] == 'ok' for c in travail)
                and not AVANCEES & {c['agent'] for c in travail + cadre}):
            sans.append(r['title'])
    dire('Q-E', PROUVE if sans else NON, 'Suite sans Claude ni Codex, cadrage IA enregistré compris : '
         + (' ; '.join(sans) or 'aucune suite livrée avec ces preuves'))
    incidents = [e for e in events if INCIDENT.search(e['message'])]
    corriges = sum(r['corrections'] or 0 for r in livrees)
    touchees = {e['run_id'] for e in incidents} & {r['id'] for r in livrees}
    dire('Q-F', PROUVE if touchees or corriges else NON, f'{len(incidents)} incident(s) au journal, {corriges} correction(s), '
         f'{len(touchees)} mission(s) touchée(s) puis livrée(s)')
    manques = [f'{r["title"]} : {m}' for r in runs if (m := _controle(r))]
    anciens = sorted({n for r in runs for t in _json(r['tests']).get('results', [])
                      if not t.get('tool') for n in _anciens(t, r) or ()})
    preuve_g = ('parties non lancées, sans preuve de contrôle : ' + ', '.join(deja)
                if deja else 'tests et contrôle indépendant réussis sur chaque version livrée')
    if anciens:
        preuve_g += f', sauf {len(anciens)} essai(s) déjà en échec avant la mission : {", ".join(anciens[:5])} ; non déclarés réussis'
    dire('Q-G', NON if manques else VOIR if deja else PROUVE, ' ; '.join(manques) or preuve_g)
    gestes = [e for e in events if GESTE.search(e['message'])]
    dire('Q-H', VOIR, f'{len(gestes)} geste(s) au journal. Les autres gestes se notent à la main, avec leur raison')
    depense = sum(r['spent'] or 0 for r in runs) + sum(c.get('cost') or 0 for c in payes)
    inconnus = sorted({n for r in runs for n in (r['spent_unknown'] or '').split(', ') if n}
                      | {c['agent'] for c in payes if c.get('cost') is None})
    dire('Q-I', NON if depense else VOIR if inconnus else PROUVE,
         f'{depense:.2f} € relevé' + (f', inconnu pour {", ".join(inconnus)}' if inconnus else ''))
    # IDs identify adapter names, not whether the caller used a simulated
    # implementation. Even every recognized name needs external attestation.
    return {'accord': accord, 'demande': runs[0]['objectif']['demande'],
            'reel': None if agents and agents <= CONNUES else False,
            'agents': sorted(agents), 'criteres': criteres, 'missions': runs, 'gestes': gestes, 'incidents': incidents,
            'duree_s': sum(r['active_s'] or 0 for r in runs),
            'jetons': {'lus': sum(c['tokens_in'] or 0 for c in calls + payes), 'produits': sum(c['tokens_out'] or 0 for c in calls + payes),
                       'appels': len(calls) + len(payes), 'sans_mesure': sum(c['tokens_in'] is None for c in calls + payes)}}


def texte(r):
    heure = lambda at: time.strftime('%d/%m/%Y %H:%M:%S', time.localtime(at))
    cellule = lambda s: ' '.join(str(s).split()).replace('|', '/')
    lignes = [f'# Démonstration {r["accord"][:8]}', '',
              ('Adaptateurs identifiés, exécution réelle ou simulée à confirmer : ' if r['reel'] is None else
               'SIMULATION ou IA inconnue, ne vaut pas preuve réelle : ') + ', '.join(r['agents']),
              '', '> ' + r['demande'].replace('\n', '\n> '), '', '| Critère | État | Relevé |', '|---|---|---|']
    lignes += [f'| {c} | {etat} | {cellule(preuve)} |' for c, (etat, preuve) in r['criteres'].items()]
    lignes += ['', '| Mission | Créée | État | Travail |', '|---|---|---|---|']
    lignes += [f'| {cellule(m["title"])} | {heure(m["created_at"])} | {m["state"]} | {m["active_s"] / 60:.1f} min |' for m in r['missions']]
    j = r['jetons']
    lignes += ['', f'Travail : {r["duree_s"] / 60:.1f} min. Appels : {j["appels"]}, dont {j["sans_mesure"]} sans mesure de jetons. '
               f'Jetons : {j["lus"]} lus, {j["produits"]} produits.']
    for titre, rows in (('Incidents', r['incidents']), ('Gestes au journal', r['gestes'])):
        lignes += ['', f'## {titre}', ''] + ([f'- {heure(e["at"])} : {cellule(e["message"])[:300]}' for e in rows] or ['- aucun relevé'])
    return '\n'.join(lignes) + '\n'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')      # redirigée, la console Windows refuse « € » ou « → »
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('donnees', type=Path, help='dossier de données de l’application')
    parser.add_argument('--accord', help='cadrage qui a donné l’accord ; le plus récent sinon')
    parser.add_argument('--sortie', type=Path)
    a = parser.parse_args()
    rendu = texte(releve(a.donnees, a.accord))
    if a.sortie:
        a.sortie.write_text(rendu, encoding='utf-8')
    else:
        print(rendu)
