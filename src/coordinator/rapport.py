"""Le début du rapport de mission : résumé et anomalies dits en clair, à partir des faits enregistrés, sans IA.

Les preuves complètes restent dans les volets dépliables que ``orchestrator.report`` écrit ensuite.
Rien n'est retiré ici sans être compté : un point laissé aux volets est annoncé."""
from __future__ import annotations

import re

import fiabilite
from method import plural

NON_ATTEINT = 'Critère non atteint : '
# Points de fiabilité sur la tenue des comptes : utiles au diagnostic, sans effet sur le résultat lui-même.
COMPTES = ('Des appels à une IA manquent', 'La consommation annoncée', 'Une partie du temps de travail')


def neutre(texte):
    """Le texte d'une IA ne peut ni fermer un volet du rapport, ni avaler la suite par un bloc de code resté ouvert."""
    texte = re.sub(r'<(?=/?(?:details|summary)\b)', '&lt;', str(texte), flags=re.I)
    return texte + '\n```' if len(re.findall(r'(?m)^\s*```', texte)) % 2 else texte


def volet(titre, lignes, *, ouvert=False):
    return ['', '<details open>' if ouvert else '<details>', f'<summary>{_ligne(titre)}</summary>', '',
            *neutre('\n'.join(lignes)).split('\n'), '', '</details>']


def _ligne(texte):
    """Une puce tient sur une ligne, quel que soit le texte reçu."""
    return ' '.join(neutre(texte).split())


def _puce(dit, preuve=''):
    dit, preuve = _ligne(dit), _ligne(preuve)
    return f'- {dit}' + (f'\n  - Détail : {preuve}' if preuve and preuve != dit else '')


def anomalies(run, points, *, imprevus=(), commandes=None):
    """{'regler', 'acceptees', 'savoir', 'remarques'} : [(ce que cela change, preuve)], et ``comptes``, le nombre laissé aux volets.

    ``commandes`` : commande enregistrée -> la même sans les dossiers de ce PC."""
    review = run['review'] or {}
    constats = review.get('issues', [])
    effets = {f'{i["file"]} : {i["description"]}': (i.get('consequence') or '').strip() for i in constats}
    rendu = {'regler': [], 'acceptees': [], 'savoir': [], 'remarques': [], 'comptes': 0}
    vus = set()

    def propre(texte):
        for brute, lisible in (commandes or {}).items():
            texte = texte.replace(brute, lisible)
        return texte

    def reproche(texte):
        if texte.startswith(NON_ATTEINT):
            critere = texte[len(NON_ATTEINT):]
            preuve = next((c.get('evidence') for c in review.get('criteria', []) if c['criterion'] == critere), '')
            return f'Demande non remplie : {critere}', preuve or ''
        if neufs := re.search(r' échoue\. Nouveaux échecs : (.+?)\.?$', texte, re.S):
            return f'Des tests échouent depuis ce travail : {neufs.group(1)}.', propre(texte)
        return effets.get(texte) or propre(texte), texte if effets.get(texte) else ''

    for p in points:
        if p['niveau'] == fiabilite.CONFIRMED:
            continue
        constat, preuve = p['constat'], p['preuve']
        if constat in ('Défaut non résolu.', fiabilite.INCOMPLETE) or constat.startswith('Réserve du contrôle'):
            if preuve in vus:
                continue
            vus.add(preuve)
            rendu['regler' if p['niveau'] == fiabilite.CRITICAL else 'acceptees'].append(reproche(preuve))
        elif p['niveau'] == fiabilite.CRITICAL:
            rendu['regler'].append((constat, propre(preuve)))
        elif constat.startswith(COMPTES):
            rendu['comptes'] += 1
        elif constat == 'Critère non vérifié.':
            vus.add(preuve)
            rendu['savoir'].append((f'À vérifier à l’usage : {preuve}', ''))
        else:
            rendu['savoir'].append((constat, propre(preuve)))

    # Sans fichier modifié, aucun point de fiabilité n'est établi : le contrôle parle alors seul.
    for texte, _ in ((t, e) for t, e in effets.items() if t not in vus):
        issue = next(i for i in constats if f'{i["file"]} : {i["description"]}' == texte)
        rendu['regler' if issue['severity'] == 'blocking' else 'remarques'].append(reproche(texte))
    for c in review.get('criteria', []):
        if c['status'] == 'unmet' and NON_ATTEINT + c['criterion'] not in vus:
            rendu['regler'].append(reproche(NON_ATTEINT + c['criterion']))
        elif c['status'] in ('unverified', 'contradictory') and c['criterion'] not in vus:
            rendu['savoir'].append((f'À vérifier à l’usage : {c["criterion"]}', c.get('evidence') or ''))
    if imprevus:
        rendu['savoir'].append((f'{plural(len(imprevus), "fichier")} hors du plan annoncé.', ', '.join(imprevus)))
    return rendu


def _conclusion(run, points, trouve, forced):
    modifie = run['head_sha'] != run['base_sha']
    if forced:
        reste = len(trouve['regler'])
        return 'Livré avec réserves, sur décision de l’utilisateur.' + (
            f' {plural(reste, "problème")} {"reste" if reste == 1 else "restent"} à régler.' if reste else '')
    if trouve['regler']:
        attendent = len(fiabilite.to_accept(points))
        if attendent and not fiabilite.locked(points):
            return f'Travail livré, mais {plural(attendent, "réserve")} du contrôle {"attend" if attendent == 1 else "attendent"} votre accord avant l’intégration.'
        return f'Travail livré, mais {plural(len(trouve["regler"]), "problème")} {"reste" if len(trouve["regler"]) == 1 else "restent"} à régler.'
    debut = 'Travail livré' if modifie else 'Mission terminée sans modifier de fichier'
    acceptees, savoir = len(trouve['acceptees']), len(trouve['savoir'])
    dits = ([f'{plural(acceptees, "réserve")} que vous avez {"acceptée" if acceptees == 1 else "acceptées"}'] if acceptees else []) + (
        [f'{plural(savoir, "point")} à connaître'] if savoir else [])
    return f'{debut}, avec {" et ".join(dits)}.' if dits else f'{debut}, sans anomalie relevée.'


def bilan(review):
    """Un résumé favorable n'est pas repris tant que des critères restent ouverts : il dirait plus que les preuves."""
    restants = sum(c['status'] != 'met' for c in review.get('criteria', []))
    return f'{restants} critère(s) sans validation.' if restants else _ligne(review.get('summary', ''))


def avis(review):
    """Dans le volet, le texte du contrôleur est conservé, mais après ce que les critères établissent."""
    dit, resume = bilan(review), neutre(review.get('summary', ''))
    return dit if dit == _ligne(resume) or not resume else f'{dit}\n\nAvis rendu par le contrôleur : {resume}'


def entete(run, steps, points, files, *, essais, imprevus=(), commandes=None, forced=False, provisional=''):
    """Les lignes « En bref » puis les anomalies, des plus graves aux plus légères. ``essais`` : ce que disent les tests."""
    review = run['review'] or {}
    trouve = anomalies(run, points, imprevus=imprevus, commandes=commandes)
    fait = [s['title'] for s in steps if s['kind'] in ('development', 'analysis') and s.get('state', 'completed') == 'completed']
    criteres = review.get('criteria', [])
    dit = f"{sum(c['status'] == 'met' for c in criteres)}/{len(criteres)} critères validés." if criteres else ''
    controle = ('Contrôle indépendant.' if review.get('independent') else
                'Contrôle par un autre modèle du même fournisseur : **pas indépendant**.' if review.get('other_model') else
                'Contrôle **non indépendant** : même agent que la réalisation, ou aucun changement.' if review else
                'Aucun contrôle enregistré.')
    conclusion = ('Rapport provisoire - résultat non livré, contrôle final en attente.' if provisional
                  else _conclusion(run, points, trouve, forced))
    lignes = ['## En bref', '', f'**{conclusion}**', '']
    if provisional:
        from agents import LEVELS
        lignes += ['Travail conservé sur une copie, non intégré au projet.', '']
        waiting = run.get('waiting') or {}
        if waiting.get('write') is False and waiting.get('level') in LEVELS:
            gratuit = ', IA gratuite exigée' if waiting.get('gratuit') == 'exigence' else ''
            lignes += [f"Contrôle attendu : niveau {LEVELS[waiting['level']]}{gratuit}.", '']
    elif files:
        lignes += ['Livraison sur une branche séparée ; elle ne vaut pas intégration au projet.', '']
    if fait:
        lignes.append(f'- Réalisé : {" ; ".join(_ligne(t).rstrip(".") for t in fait)}.')
    lignes += [f'- Fichiers : {plural(len(files), "fichier modifié")}.' if files else '- Fichiers : aucun modifié.',
               f'- Relecture : {controle}' + (f' {dit}' if dit else ''), f'- Tests : {essais}']
    if run['corrections']:
        lignes.append(f'- Corrections faites pendant la mission : {run["corrections"]}.')
    if run['spent']:
        lignes.append(f'- Dépense supplémentaire constatée : {run["spent"]:.2f} €')
    if run['spent_unknown']:
        lignes.append(f'- Dépense non vérifiable pour : {run["spent_unknown"]}. Vérifiez sur le compte concerné.')
    for cle, titre in (('regler', 'À régler'), ('acceptees', 'Réserves que vous avez acceptées'),
                       ('savoir', 'À savoir avant d’intégrer'), ('remarques', 'Remarques sans gravité')):
        if trouve[cle]:
            lignes += ['', f'## {titre}', '', *(_puce(dit, preuve) for dit, preuve in trouve[cle])]
    if not provisional and not any(trouve[cle] for cle in ('regler', 'acceptees', 'savoir', 'remarques')):
        lignes += ['', '## Anomalies', '', 'Aucune anomalie relevée par les contrôles enregistrés.']
    if trouve['comptes']:
        lignes += ['', f'{plural(trouve["comptes"], "point")} sur la tenue des comptes, sans effet sur le résultat : voir « Fiabilité de ce rapport ».']
    return lignes
