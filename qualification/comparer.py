"""Comparaison série et parallèle de la commande pytest de l'application, sur la même version et les mêmes essais.

    python qualification/comparer.py [sortie] [--projet DOSSIER] [--commit REF]

Sur un clone jetable du commit donné, chaque passage ouvre sa propre enceinte, comme une vérification de l'application
(mode selon AI_COORDINATOR_ENCEINTE). Trois passages série (run_commands, la commande d'aujourd'hui) alternent avec trois
passages en groupes parallèles (groupes.run_groups). Chacun doit donner les mêmes comptes et les mêmes échecs nommés ; un
essai dont le résultat change d'un passage à l'autre est noté instable. Vient ensuite un passage de chaque mode avec des
défauts semés dans le clone seul (3 au moins, dans 3 fichiers distincts) : chacun doit faire échouer les essais qui le
couvrent, dans les deux modes. Le résumé JSON est écrit après chaque passage dans un dossier de sortie neuf, hors du
projet. Le projet n'est que lu (rev-parse, clone). Outil de développement, absent de l'application.

Toutes les commandes détectées sont vérifiées dans chaque passage ; les fichiers de test séparés à cause de noms
identiques restent séquentiels dans les deux modes. Le lanceur est celui de ce dossier ; le code essayé est celui du commit.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
from ai_coordinator_paths import activate  # noqa: E402
activate(RACINE)
import groupes  # noqa: E402
import mxc  # noqa: E402
from enclosure import Enclosure, remove_tree  # noqa: E402
from local_history import SAFE_GIT  # noqa: E402
from orchestrator import TEST_TIMEOUT_S, TOTAL, Stopped, _app_pytest, detect_commands, pytest_head, run_commands  # noqa: E402

SORTIE = Path.home() / '.ai-coordinator/qualification'
OBJECTIF_S = 300            # 5 minutes, durée murale de chaque passage parallèle
PASSAGES = 3
ESSAIS = ('passed', 'failed', 'skipped', 'xfailed', 'xpassed')     # ce qui compte un essai exécuté une fois
SORTIE_MAX = 1500           # fin de sortie gardée par passage dans le résumé

# Défauts semés dans le clone de ce dépôt : un remplacement unique chacun, et les essais connus qui doivent échouer.
DEFAUTS = (
    {'nom': 'nom JUnit d’un essai', 'fichier': 'src/security/groupes.py',
     'avant': "names[0].replace('/', '.')", 'apres': "names[0].replace('/', '_')",
     'essais': ['tests/test_groupes.py::test_the_junit_name_of_a_test_follows_pytest']},
    {'nom': 'dossier temporaire de l’enceinte', 'fichier': 'src/security/enclosure.py',
     'avant': "os.path.normcase(os.path.abspath(self.own / 'temp')) + os.sep)",
     'apres': "os.path.normcase(os.path.abspath(self.own / 'temp')))",
     'essais': ['tests/test_groupes.py::test_a_command_temp_folder_stays_inside_the_enclosure']},
    # Couvert par tests/ : la commande de l'application ne lance pas les essais de qualification/.
    {'nom': 'rôle d’un document de référence', 'fichier': 'src/audit/audit_priority.py',
     'avant': "'governance', 'candidate project reference'", 'apres': "'documentation', 'candidate project reference'",
     'essais': ['tests/test_audit_priority.py::PriorityTests::test_windows_paths_and_case']},
)


def git(racine, *args):
    fait = subprocess.run(['git', *SAFE_GIT, '-c', 'core.longpaths=true', '-c', 'user.name=Comparer',
                           '-c', 'user.email=comparer@example.invalid', '-C', str(racine), *args],
                          capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300,
                          env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_LFS_SKIP_SMUDGE': '1'})
    if fait.returncode:
        raise RuntimeError(f'git {args[0]} : {fait.stderr.strip()[-300:]}')
    return fait.stdout.strip()


def cloner(projet, commit, clone):
    """Le commit résolu, extrait seul dans ``clone`` ; le projet n'est que lu."""
    sha = git(projet, 'rev-parse', '--verify', '--quiet', f'{commit}^{{commit}}')
    git(clone.parent, 'clone', '--quiet', '--no-hardlinks', '--no-checkout', '--', str(projet), str(clone))
    git(clone, 'checkout', '--quiet', '--detach', sha)
    return sha


def verifier_defauts(clone, defauts):
    """Le premier problème qui empêche de semer ces défauts, ou '' : rien n'est jamais semé à moitié."""
    if len(defauts) < 3 or len({d['fichier'] for d in defauts}) < 3:
        return 'il faut au moins 3 défauts dans 3 fichiers distincts'
    for d in defauts:
        try:
            texte = (clone / d['fichier']).read_bytes().decode('utf-8')
        except (OSError, UnicodeDecodeError) as exc:
            return f'défaut « {d["nom"]} » : {d["fichier"]} illisible ({exc})'
        if d['avant'] == d['apres'] or not d.get('essais'):
            return f'défaut « {d["nom"]} » : aucun changement ou aucun essai attendu'
        if texte.count(d['avant']) != 1:
            return f'défaut « {d["nom"]} » : le texte à remplacer apparaît {texte.count(d["avant"])} fois dans {d["fichier"]}'
    return ''


def semer(clone, defauts):
    """Les défauts appliqués et validés dans le clone (l'enceinte copie le commit, pas les fichiers modifiés)."""
    for d in defauts:
        chemin = clone / d['fichier']
        chemin.write_bytes(chemin.read_bytes().decode('utf-8').replace(d['avant'], d['apres'], 1).encode('utf-8'))
    git(clone, 'add', '--', *sorted({d['fichier'] for d in defauts}))
    git(clone, 'commit', '--quiet', '--no-verify', '-m', 'Défauts semés pour la comparaison')
    return git(clone, 'rev-parse', 'HEAD')


def faits(resultat, raison=''):
    """Ce qui se compare d'un passage : statut, comptes de la dernière ligne de pytest, essais, échecs nommés."""
    if resultat is None:
        return {'statut': 'non_groupe', 'raison': raison, 'comptes': None, 'essais': None, 'echecs': None}
    sortie = resultat.get('output') or ''
    total = TOTAL.findall(sortie)
    comptes = {}
    for n, mot in re.findall(r'(\d+) ((?:subtests? )?\w+)', total[-1]) if total else []:
        mot = mot[:-1] if mot in ('errors', 'warnings') else mot
        if mot != 'warning':        # avertissements dédoublonnés par processus : ils diffèrent d'un mode à l'autre
            comptes[mot] = comptes.get(mot, 0) + int(n)
    statut = resultat.get('status')
    individus = resultat.get('preuve_individuelle')
    if statut == 'failed' and isinstance(individus, dict):
        # Independent of the bounded display output, including teardown errors.
        echecs = sorted(nid for nid, state in individus.items() if state in ('failed', 'error')) or None
    else:
        echecs = sorted(resultat.get('failed') or []) if statut == 'failed' else [] if statut == 'passed' else None
        if statut == 'failed' and not resultat.get('failed'):
            echecs = None
    grouped = resultat.get('groupes') or {}
    return {'statut': statut, 'raison': raison or ('vérification incomplète' if resultat.get('incomplet') else ''),
            'comptes': comptes or None, 'essais': sum(comptes.get(m, 0) for m in ESSAIS) if comptes else None,
            'echecs': echecs, 'duree_s': round(float(resultat.get('duration_s') or 0), 3),
            **({'groupes': grouped.get('nombre'), 'durees_groupes': grouped.get('durees_groupes')} if grouped else {}),
            **({'incomplet': resultat['incomplet']} if resultat.get('incomplet') else {}),
            'individus': individus,
            'sortie': sortie[-SORTIE_MAX:]}


def _passage_commande(boite, clone, argv, mode, arret, coeurs, historique):
    """Un résultat par commande, dans l'enceinte du passage."""
    debut = time.monotonic()
    if mode == 'serie':
        # The same collector and JUnit mapping as the parallel path, with no second test execution.
        # Jamais mkdtemp ici : depuis Python 3.12.4, son dossier est réservé au compte Windows et l'enceinte n'y écrit pas.
        place = Path(boite.own) / 'temp' / f'serie-{uuid4().hex[:8]}'
        place.mkdir(parents=True)
        try:
            collecte = groupes._collect(boite, argv, place, arret, TEST_TIMEOUT_S, None)
            ids = (groupes.collected_ids(groupes._text(collecte))
                   if not isinstance(collecte, str) and collecte.status == 'passed' else None)
            if not isinstance(collecte, str) and collecte.status == 'interrupted':
                raise Stopped
            left = TEST_TIMEOUT_S - (time.monotonic() - debut)
            if not ids or left <= 0:
                resultat, raison = None, 'collecte série incomplète'
            else:
                report = place / 'rapport.xml'
                words = [*argv, *([] if groupes.SAME_ROOT in argv else [groupes.SAME_ROOT]),
                         '-rfEX', f'--junitxml={report}']
                resultat, raison = run_commands(clone, [(words, None)], arret, limit=left, box=boite)[0], ''
                detail = {}
                groupes.read_junit(report, proof=detail)
                resultat['preuve_individuelle'] = groupes.individual_states(ids, detail, resultat.get('output', ''))
        finally:
            groupes._clean(place)
    else:
        resultat, raison, _ = groupes.run_groups(boite, argv, arret, TEST_TIMEOUT_S, cores=coeurs,
                                                 history=dict(historique), proof=True)
        if resultat is not None and resultat.get('status') == 'interrupted':
            raise Stopped
        durees = ((resultat or {}).get('groupes') or {}).get('durees')
        if isinstance(durees, dict) and durees:
            historique.clear()
            historique.update(durees)
    return {'mode': mode, 'commande': ' '.join(argv), **faits(resultat, raison),
            'duree_murale_s': round(time.monotonic() - debut, 3)}


def _reunir_commandes(faits_commandes, mode):
    """Réunir toutes les preuves sans additionner deux fois un même identifiant."""
    if len(faits_commandes) == 1:
        return {**faits_commandes[0], 'mode': mode}
    invalides = [p for p in faits_commandes if p['statut'] not in ('passed', 'failed')]
    statut = invalides[0]['statut'] if invalides else (
        'failed' if any(p['statut'] == 'failed' for p in faits_commandes) else 'passed')
    comptes, individus, doublons = {}, {}, set()
    for p in faits_commandes:
        for k, n in (p['comptes'] or {}).items():
            comptes[k] = comptes.get(k, 0) + n
        details = p.get('individus') or {}
        doublons.update(individus.keys() & details.keys())
        individus.update(details)
    incomplet = bool(invalides or doublons or any(
        p.get('incomplet') or p.get('individus') is None or p.get('comptes') is None
        or p.get('echecs') is None for p in faits_commandes))
    raisons = [p['raison'] for p in faits_commandes if p.get('raison')]
    if doublons:
        raisons.append('identifiants présents dans plusieurs commandes')
    groupes_executes = [p for p in faits_commandes if p.get('groupes')]
    return {'mode': mode, 'statut': statut, 'raison': '; '.join(raisons),
            'comptes': None if any(p['comptes'] is None for p in faits_commandes) else comptes,
            'essais': None if any(p['essais'] is None for p in faits_commandes)
            else sum(p['essais'] for p in faits_commandes),
            'echecs': None if any(p['echecs'] is None for p in faits_commandes)
            else sorted({e for p in faits_commandes for e in p['echecs']}),
            'individus': None if incomplet else individus,
            'duree_s': round(sum(p.get('duree_s', 0) for p in faits_commandes), 3),
            'sortie': '\n'.join(p.get('sortie', '') for p in faits_commandes)[-SORTIE_MAX:],
            'commandes': faits_commandes,
            **({'incomplet': True} if incomplet else {}),
            **({'groupes': sum(p['groupes'] for p in groupes_executes),
                'durees_groupes': [d for p in groupes_executes for d in (p.get('durees_groupes') or [])]}
               if groupes_executes else {})}


def passage(ouvrir, clone, argv, mode, arret, coeurs, historique=None):
    """Un passage dans sa propre enceinte, toutes les commandes du plan incluses.

    Le premier pytest peut être réparti ; les suivants, séparés intentionnellement
    par detect_commands pour un conflit de noms, restent séquentiels dans les deux
    modes. Leur durée et leur preuve sont comprises dans le résultat total.
    """
    historique = {} if historique is None else historique
    commandes = argv if argv and isinstance(argv[0], (list, tuple)) else [argv]
    lancement = time.monotonic()
    with ouvrir(clone) as boite:
        debut = time.monotonic()
        resultats = [_passage_commande(boite, clone, cmd, mode if i == 0 else 'serie',
                                       arret, coeurs, historique)
                     for i, cmd in enumerate(commandes)]
        murale = time.monotonic() - debut
    return {**_reunir_commandes(resultats, mode), 'duree_murale_s': round(murale, 3),
            'duree_totale_s': round(time.monotonic() - lancement, 3)}


def analyser(propres):
    """(différences, instables) des passages sans défaut, comparés au premier passage exploitable."""
    bons = [p for p in propres if p['statut'] in ('passed', 'failed') and p['comptes'] is not None]
    ref, differences, exploitables = (bons[0] if bons else None), [], {id(p) for p in bons}
    for p in propres:
        nom = f'{p["mode"]} {p["rang"]}'
        if p.get('incomplet'):
            differences.append(f'{nom} : vérification incomplète')
            continue
        if id(p) not in exploitables:
            manque = ', dernière ligne de pytest absente' if p['statut'] in ('passed', 'failed') else ''
            differences.append(f'{nom} : {p["statut"]}' + (f' ({p["raison"]})' if p.get('raison') else '') + manque)
            continue
        if p['echecs'] is None:
            differences.append(f'{nom} : échecs non nommés')
        if p.get('individus') is None:
            differences.append(f'{nom} : preuve individuelle absente ou incomplète')
        elif ref.get('individus') is not None and p['individus'] != ref['individus'] and p['comptes'] == ref['comptes'] and p['echecs'] == ref['echecs']:
            changed = sorted(k for k in set(p['individus']) | set(ref['individus'])
                             if p['individus'].get(k) != ref['individus'].get(k))
            differences.append(f'{nom} : {len(changed)} identifiant(s) ou état(s) différent(s) : ' + ', '.join(changed[:5]))
        if p['comptes'] != ref['comptes']:
            differences.append(f'{nom} : {p["comptes"]} au lieu de {ref["comptes"]}')
        elif p['echecs'] is not None and ref['echecs'] is not None and p['echecs'] != ref['echecs']:
            differences.append(f'{nom} : échecs différents du passage {ref["mode"]} {ref["rang"]}')
    nommes = [p for p in bons if p['echecs'] is not None]
    tous = set().union(*(p['echecs'] for p in nommes)) if nommes else set()
    communs = set.intersection(*(set(p['echecs']) for p in nommes)) if nommes else set()
    instables = {e: [f'{p["mode"]} {p["rang"]}' for p in nommes if e in p['echecs']] for e in sorted(tous - communs)}
    return differences, instables


def detecter(defauts, serie, parallele, propres):
    """Chaque témoin doit réussir sur toutes les références propres de son mode,
    puis échouer sur le même identifiant après mutation. Un échec préexistant,
    un témoin ignoré ou absent ne prouve aucune détection.
    """
    def vu(p, d, mode):
        reference = [r for r in propres if r['mode'] == mode]
        cases = set(d['essais'])
        if not (p and not p.get('incomplet') and isinstance(p.get('individus'), dict)
                and cases and p['statut'] == 'failed' and p['echecs'] is not None
                and cases <= set(p['echecs']) and reference):
            return False
        return (all(p['individus'].get(nid) in ('failed', 'error') for nid in cases)
                and all(not r.get('incomplet') and r['statut'] in ('passed', 'failed')
                        and isinstance(r.get('individus'), dict)
                        and all(r['individus'].get(nid) == 'passed' for nid in cases)
                        for r in reference))
    return {d['nom']: {'serie': vu(serie, d, 'serie'), 'parallele': vu(parallele, d, 'parallele')}
            for d in defauts}


def identifiants_semes(propres, vus):
    """La mutation ne doit ni supprimer, ni remplacer, ni ajouter des identifiants."""
    differences = []
    for mode, passage_seme in vus.items():
        individus = passage_seme.get('individus')
        if not isinstance(individus, dict):
            continue  # analyser() signale déjà la preuve manquante
        for reference in propres:
            if reference['mode'] != mode or not isinstance(reference.get('individus'), dict):
                continue
            avant, apres = set(reference['individus']), set(individus)
            if avant != apres:
                differences.append(f"{mode} défauts : identifiants différents de la référence "
                                   f"{reference['rang']} ({len(avant - apres)} manquants, "
                                   f"{len(apres - avant)} nouveaux)")
    return differences


def objectif(paralleles, fiable, passages=PASSAGES):
    """« atteint » seulement avec tous les passages parallèles mesurés, chacun sous 5 minutes, et la fiabilité intacte."""
    durees = [p.get('duree_totale_s', p['duree_murale_s']) for p in paralleles if not p.get('incomplet') and p['statut'] in ('passed', 'failed')]
    if len(durees) < passages:
        return 'non mesuré'
    return 'atteint' if fiable and max(durees) <= OBJECTIF_S else 'non atteint'


def ecrire(sortie, resume):
    provisoire = sortie / 'resume.json.tmp'
    provisoire.write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(provisoire, sortie / 'resume.json')       # jamais un résumé à moitié écrit après une coupure


def comparer(projet, sortie, commit='HEAD', defauts=DEFAUTS, argv=None, ouvrir=Enclosure, coeurs=None,
             passages=PASSAGES, travail=None, suivre=print):
    """Le résumé, écrit aussi dans ``sortie``/resume.json, dossier neuf hors du projet. Rien n'est jamais pris pour réussi :
    une étape impossible est dite dans « erreur » et le reste n'est pas mesuré."""
    projet, sortie = Path(projet).resolve(), Path(sortie).resolve()
    if sortie.is_relative_to(projet):
        raise ValueError(f'le dossier de sortie doit être hors du projet : {sortie}')
    sortie.mkdir(parents=True, exist_ok=False)
    coeurs = (os.cpu_count() or 1) if coeurs is None else coeurs
    resume = {'date': datetime.now().isoformat(timespec='seconds'), 'projet': str(projet), 'commit': None,
              'enceinte': 'mxc' if mxc.enabled() else 'appcontainer', 'coeurs': coeurs,
              'groupes_max': min(coeurs, groupes.MAX_GROUPS), 'limite_s': TEST_TIMEOUT_S, 'commande': None,
              'non_comparees': [], 'passages': [], 'propres': None, 'defauts': None,
              'durees': {'serie': [], 'parallele': []}, 'durees_totales': {'serie': [], 'parallele': []}, 'objectif_5_min': 'non mesuré', 'termine': False, 'erreur': None}
    arret = threading.Event()
    dossier = Path(tempfile.mkdtemp(prefix='comparer-', dir=travail))
    clone = dossier / 'projet'
    try:
        resume['commit'] = cloner(projet, commit, clone)
        commandes = [argv] if argv else detect_commands(clone)
        if not commandes or not _app_pytest(commandes[0]):
            raise ValueError('aucune commande pytest de la forme proposée par l’application pour ce commit')
        commandes = [[str(w) for w in c] for c in commandes]
        if len(commandes) > 1:
            # detect_commands places each conflicting name in a separate command.
            # Accept exactly that plan, not an arbitrary unverified trailing command.
            prefix = [*pytest_head(commandes[0]), '-q']
            apart = [c[-1] for c in commandes[1:] if c]
            if (len(apart) != len(commandes) - 1 or len(set(apart)) != len(apart)
                    or commandes[0] != [*prefix, *('--ignore=' + f for f in apart)]
                    or any(c != [*prefix, f] or not f.endswith('.py') or f.startswith('-')
                           for c, f in zip(commandes[1:], apart))):
                raise ValueError('plan de commandes pytest séparées non comparable')
        argv = commandes[0] if len(commandes) == 1 else commandes
        resume['commande'] = ' '.join(commandes[0])
        resume['commandes'] = [' '.join(c) for c in commandes]
        pourquoi = verifier_defauts(clone, defauts)
        if pourquoi:
            raise ValueError(pourquoi)
        ecrire(sortie, resume)
        propres, historique = [], {}
        for rang in range(1, passages + 1):
            for mode in ('serie', 'parallele'):
                suivre(f'Passage {mode} {rang} sur {passages}…')
                p = {'rang': rang, **passage(ouvrir, clone, argv, mode, arret, coeurs, historique)}
                propres.append(p)
                resume['passages'].append(p)
                resume['durees'][mode].append(p['duree_murale_s'])
                resume['durees_totales'][mode].append(p.get('duree_totale_s', p['duree_murale_s']))
                ecrire(sortie, resume)
                suivre(f'  {p["statut"]}, {p["essais"]} essais, {p["duree_murale_s"]:.1f} s')
        differences, instables = analyser(propres)
        resume['propres'] = {'identiques': not differences, 'differences': differences, 'instables': instables,
                             'essais': sorted({p['essais'] for p in propres if p['essais'] is not None})}
        resume['defauts'] = {'liste': [{k: d[k] for k in ('nom', 'fichier', 'essais')} for d in defauts],
                             'commit': semer(clone, defauts)}
        ecrire(sortie, resume)
        vus = {}
        for mode in ('serie', 'parallele'):
            suivre(f'Passage {mode} avec {len(defauts)} défauts semés…')
            vus[mode] = {'rang': 'défauts', **passage(ouvrir, clone, argv, mode, arret, coeurs, dict(historique))}
            resume['passages'].append(vus[mode])
            ecrire(sortie, resume)
        detail = detecter(defauts, vus['serie'], vus['parallele'], propres)
        comptes = vus['serie']['comptes']
        resume['defauts'].update(detectes=detail, tous_detectes=all(all(v.values()) for v in detail.values()),
                                 memes_comptes=comptes is not None and comptes == vus['parallele']['comptes'])
        differences_semees, _ = analyser(list(vus.values()))
        differences_semees.extend(identifiants_semes(propres, vus))
        resume['defauts']['differences'] = differences_semees
        fiable = (resume['propres']['identiques'] and resume['defauts']['tous_detectes']
                  and resume['defauts']['memes_comptes'] and not differences_semees)
        resume['fiabilite_intacte'] = fiable
        resume['objectif_5_min'] = objectif([p for p in propres if p['mode'] == 'parallele'], fiable, passages)
        resume['termine'] = True
    except Stopped:
        resume['erreur'] = 'arrêt demandé'
    except KeyboardInterrupt:
        arret.set()
        resume['erreur'] = 'arrêt demandé'
        raise
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:      # NoWalls est un OSError
        resume['erreur'] = f'{type(exc).__name__} : {exc}'
    finally:
        try:
            remove_tree(dossier)
        except OSError as exc:
            resume['nettoyage'] = f'dossier jetable non supprimé : {dossier} ({exc})'
        ecrire(sortie, resume)
    return resume


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('sortie', type=Path, nargs='?', help='dossier neuf, hors du projet')
    parser.add_argument('--projet', type=Path, default=RACINE)
    parser.add_argument('--commit', default='HEAD')
    parser.add_argument('--relais-s4', nargs='?', const=0, type=int, help='Suivre une validation GitHub du HEAD de ce dépôt')
    parser.add_argument('--attente-s', type=int, default=int(OBJECTIF_S), help='Délai de file avant relais')
    a = parser.parse_args()
    if a.relais_s4 is not None:
        import sqlite3
        from s4_relais import relay
        if a.sortie or a.projet != RACINE or a.commit != 'HEAD':
            parser.error('Le relais utilise le HEAD local et son dossier de preuves dédié.')
        try:
            result = relay(sys.modules[__name__], a.relais_s4, a.attente_s)
        except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError, KeyError) as exc:
            print(f'Relais indisponible ({type(exc).__name__}). Aucun succès déduit.')
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get('resultat', result['etat']) in ('local_reussi', 'github_success') else 2
    sortie = a.sortie or SORTIE / f'comparaison-{datetime.now():%Y%m%d-%H%M%S}'
    try:
        resume = comparer(a.projet, sortie, a.commit)
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    print(json.dumps({k: resume.get(k) for k in ('commit', 'enceinte', 'coeurs', 'durees', 'durees_totales', 'objectif_5_min',
                                                 'fiabilite_intacte', 'erreur')}, ensure_ascii=False))
    print(f'Résumé : {Path(sortie).resolve() / "resume.json"}')
    return 0 if resume['termine'] and resume.get('fiabilite_intacte') else 1


if __name__ == '__main__':
    sys.exit(main())
