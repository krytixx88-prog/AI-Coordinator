"""One method for every project: seven phases, one reference that evolves by approval only.

The reference is not stored apart: it is replayed from the framings the user approved, so
each element keeps its origin, its date and its reason. An element is finished only when a
delivered and controlled mission proves it.
"""
from __future__ import annotations

import re

PHASES = (('vision', 'Vision'), ('exigences', 'Cahier des charges'), ('architecture', 'Architecture'),
          ('route', 'Feuille de route'), ('developpement', 'Développement'), ('qualite', 'Contrôle qualité'),
          ('livraison', 'Livraison'))
WRITABLE = ('vision', 'exigences', 'architecture', 'route', 'qualite', 'livraison')
ACTIONS = ('ajouter', 'modifier', 'retirer', 'terminer')
LABELS = dict(PHASES)
MAX_CHANGES = 40
ENONCES_MAX = 6000          # the documents' own words given with one element pursued
MAX_TAKEOVER = 240         # a takeover lists what the documents hold, it does not summarise it
HERE = 'ici'               # added and delivered by the same mission
PAST = 'acquis'            # already done before the project was imported, a document says so

# Priorité et dépendances vivent dans le texte des éléments : rétrocompatible,
# rejouable, et jamais perdu lors d'une nouvelle analyse.
PRIORITE = re.compile(r'priorit[eé]\s*(?:n[°o]\s*)?(\d+)', re.I)
DEPEND_DE = re.compile(r'dépend\w*\s+de\s+([^\n;\[\]]*)', re.I)
DEPEND_ID = re.compile(r'\bM\d+\b')


def priorite_de(texte):
    """Priorité explicite déclarée par une source, sinon None."""
    trouve = PRIORITE.search(texte or '')
    return int(trouve.group(1)) if trouve else None


def dependances_de(texte):
    """Éléments cités comme prérequis réels, sans doublon, dans l'ordre d'écriture."""
    ids: list[str] = []
    for trouve in DEPEND_DE.finditer(texte or ''):
        ids += DEPEND_ID.findall(trouve.group(1))
    return tuple(dict.fromkeys(ids))


# Reprise d'un projet existant : la cible décrit l'élément tel que ses documents le donnent.
# « @k3 ; dans @k ; après @k2 ; à tester ; preuve validé hors jeu ; priorité avant F1 »
ETATS = {'à réaliser': 'ouvert', 'en cours': 'en cours', 'à tester': 'à tester', 'à vérifier': 'à tester',
         'bloqué': 'bloqué', 'suspendu': 'suspendu', PAST: PAST, 'non précisé': 'non précisé'}
INCONNU = 'non précisé'     # nobody said where this stands: neither to do nor done
PLUS_TARD = 'plus tard'     # the documents place it after the version being finished
REPERE = re.compile(r'@[\w.-]+')
FAIT = (PAST, 'terminé')
# Delivered, but Git could not say whether the project holds it: neither in nor out, never a proof.
NON_VERIFIABLE = 'présence non vérifiable'
PRESENCE_NON_VERIFIABLE = 'presence_non_verifiable'     # explicit mark on a run: distinct from an absent 'dans_projet'
OUVERTS = ('ouvert', 'en cours', 'à tester', 'à vérifier', 'à intégrer', NON_VERIFIABLE)
# In the project, reserves accepted by the user for this exact version: no longer to do, never a proof.
ACCEPTE = 'réserves acceptées'
ACCEPTE_SUITE = ('Aucune action requise : les réserves ont été acceptées pour cette version. '
                 'Seule une nouvelle mission testée et contrôlée sans réserve la rendra prouvée.')
# The project does not hold this work yet: words that describe it as done would be false there.
ATTENDU = {'prévu': 'pas encore livrée', 'à intégrer': 'en attente d’intégration, pas encore dans le projet',
           'à relire': 'en attente d’intégration, avec des réserves, pas encore dans le projet',
           NON_VERIFIABLE: 'présence dans le projet non vérifiable'}


def cible(target):
    """What the third field of a line says; ``inconnu`` keeps what was not understood."""
    lu = {'id': None, 'repere': None, 'ici': False, 'dans': None, 'apres': None, 'etat': None,
          'preuve': '', 'priorite': '', 'plus_tard': False, 'inconnu': [], 'releve': [],
          # Un rattachement, une priorité ou une dépendance seuls restent des
          # métadonnées structurées, même sans point-virgule ni repère local.
          'simple': ';' not in target and '@' not in target and not re.match(
              r'\s*(?:R\d|dans\b|apr[èe]s\b|preuve\b|priorit[eé]\b|plus tard\b)', target, re.I)}
    for part in filter(None, (p.strip() for p in target.split(';'))):
        mot, _, reste = part.partition(' ')
        mot, bas = mot.lower().rstrip(':'), part.lower()
        reste = reste.strip().lstrip(':').strip()
        refs = [r.lower() if r[0] == '@' else r.upper()
                for r in re.findall(r'@[\w.-]+|\bM\d+\b', reste, re.I)]
        if bas == '-':
            continue
        if bas == HERE:
            lu['ici'] = True
        elif bas == PLUS_TARD:
            lu['plus_tard'] = True
        elif bas in ETATS:
            lu['etat'] = ETATS[bas]
        elif re.fullmatch(r'm\d+', bas):
            lu['id'] = part.upper()
        elif re.fullmatch(r'(?:r\d+(?:\s*[-–]\s*r?\d+)?[\s,]*)+', bas):
            lu['releve'] += _releves(part)
        elif REPERE.fullmatch(part):
            lu['repere'] = bas
        elif mot == 'dans' and refs:
            lu['dans'] = refs[0]
        elif mot in ('après', 'apres') and (refs or reste == '-'):
            lu['apres'] = refs
        elif mot == 'preuve' and reste:
            lu['preuve'] = reste
        elif mot in ('priorité', 'priorite') and reste:
            lu['priorite'] = reste
        else:
            lu['inconnu'].append(part)
    return lu


def ecrire_cible(lu):
    noms = {v: k for k, v in reversed(ETATS.items())}
    return ' ; '.join(filter(None, (
        lu['id'], lu['repere'], HERE if lu['ici'] else '', lu['dans'] and 'dans ' + lu['dans'],
        None if lu['apres'] is None else 'après ' + (', '.join(lu['apres']) or '-'),
        noms.get(lu['etat']), PLUS_TARD if lu['plus_tard'] else '', lu['preuve'] and 'preuve ' + lu['preuve'],
        lu['priorite'] and 'priorité ' + lu['priorite']))) or '-'


def rang(texte):
    """Rank stated by a source (« priorité 2 », « objectif n°1 »), else None."""
    trouve = re.search(r'(?:^|n[°o]\s*|priorit[eé]\s*)(\d+)\b', texte or '', re.I)
    return int(trouve.group(1)) if trouve else None


RELISIBLES = ('ouvert', 'en cours', 'à tester', 'bloqué', 'suspendu', PAST, INCONNU)     # states that come from documents


def actualiser(items, relus):
    """States the documents state today, on the elements that cite them. Never a proof by a mission."""
    for item in items:
        relu = relus.get(item['id'])
        if relu and item['state'] in RELISIBLES:
            item['relu'] = relu
            if relu['etat']:
                item['state'], item['proof'] = relu['etat'], relu['dit']


def plus_tard(items):
    """Ids the documents explicitly place after the current version, with everything inside them."""
    par_id, trouves = {i['id']: i for i in items}, set()
    for item in items:
        haut, vus = item, set()
        while haut is not None and haut['id'] not in vus:
            if haut.get('plus_tard'):
                trouves.add(item['id'])
                break
            vus.add(haut['id'])
            haut = par_id.get(haut.get('parent'))
    return trouves


def next_step(items):
    """Prochaine étape utile : priorité déclarée d'abord, sinon l'ordre du référentiel.

    Seules les feuilles de la feuille de route comptent : un parent dont un
    sous-chantier reste ouvert n'est pas « la » prochaine étape.
    """
    route, tard = [i for i in items if i['phase'] == 'route' and i['state'] in OUVERTS], plus_tard(items)
    current = [i for i in route if i['id'] not in tard]
    historical_checks = [i for i in items if i['phase'] == 'route' and i['id'] not in tard and sans_essai_reel(i)]
    # If current declared work is done only in simulation, verifying it is
    # more useful than silently going to a later version.
    route = current or historical_checks or route
    parents = {i.get('parent') for i in items if i.get('parent')}
    connus = {i['id']: i for i in items}
    feuilles = [(rang, i) for rang, i in enumerate(route) if i['id'] not in parents]
    # Un travail qui attend un autre travail inachevé n'est pas encore faisable.
    faisables = [(rang, i) for rang, i in feuilles
                 if all(connus[d]['state'] in (*FAIT, 'retiré', ACCEPTE) for d in i.get('depends', ()) if d in connus and d != i['id'])]
    feuilles = faisables or feuilles
    if not feuilles:
        return None

    def ordre(paire):
        # Un travail sans priorité propre porte celle du chantier qui le contient.
        item = paire[1]
        while item.get('priority') is None and not item.get('priority_text') and item.get('parent') in connus:
            item = connus[item['parent']]
        return (0 if item.get('priority') is not None else 1 if item.get('priority_text') else 2,
                item.get('priority') or 0, paire[1]['state'] != 'en cours', paire[0])
    return min(feuilles, key=ordre)[1]


RULES = """
project_method is the project's lasting reference: seven phases (vision, exigences, architecture,
route = roadmap, developpement, qualite = quality rules, livraison = delivery criteria). Active
elements were approved by the user: respect them. If the request contradicts one, say so and
propose the change, never drop it silently.
method: the changes this request makes to that reference, one line each, exactly
"phase | action | target | text". phase: vision, exigences, architecture, route, qualite or
livraison. action: ajouter (target "-", or "ici" when the lots of this framing fully deliver it, or
"acquis" for a route step or delivery criterion that a project document or test already shows done;
end its text with that source in brackets), modifier or retirer (target = element id such as M4,
text = new wording or reason), terminer (target = id, text = the proof this mission will give).
Give the reason inside the text of every decision. Use terminer only for what the lots of this
framing really complete; the application confirms it after a controlled delivery.
In route, write one line per step. A step or criterion that this mission does not deliver stays "-".
Be proportionate: a small correction changes nothing, return an empty list; a small project needs
about 5 to 10 short elements in total, a complex one at most 25 (a takeover is the exception, below). Refer to an existing document
instead of copying it. If the reference is empty, establish it in this framing: for an existing
project, from the documents and code you actually read, without inventing intentions; for a new
or empty project, propose the vision, the requirements, an architecture (folders, technologies,
tooling, each with its reason), the roadmap steps, the quality rules and the delivery criteria.
Choose what fits this project and the user's computer, prefer simple and free solutions, and do
not impose Git, GitHub, a framework or a document the project does not need. In a new project the
first lot creates only the minimal structure and something that runs, with its automatic tests;
in Python use the standard unittest module unless another tool is already in place.
When the request is to take over an existing project (« Reprendre l'existant »), only establish the
reference: lots is an empty list, and acceptance says how the user can check the reference against
the documents. End every text with its source file in brackets. There is no limit of 25 here: in route,
write one line per chantier, one per sub-chantier, and one per remaining task or next step that the
documents list separately; never merge several of them into one line. For these lines the target
is a list separated by " ; " in which only what the documents state appears:
"@k3" a short marker you choose, unique in this answer; "dans @k" the parent (marker, or id of an
active element); "après @k2, @k4" the elements that must come first; always one state among à réaliser, en
cours, à tester, bloqué, suspendu, acquis, non précisé (what the documents do not say, never « à réaliser » by
default); "plus tard" when they place it after the version being finished; "preuve ..." the level of evidence or status in the
project's own few words (annoncé, testé hors ligne, validé par l'utilisateur...); "priorité ..." the
priority in the project's own words, with its number if it has one. Example:
"route | ajouter | @k3 ; dans @k ; après @k2 ; à tester ; preuve testé hors ligne | K3 : Import des
données. Reste l'essai réel [docs/PLAN.md]". Names such as M3 found in the project's documents are its
own names, never ids. Order the lines as the project orders its next steps. For an element already in the
reference whose state changed, use modifier with the target "M4 ; en cours ; preuve ...". Use acquis only
when a project document or test already shows it done; never use terminer for work done before the import.
Historical achievements are not AI Coordinator missions: keep the two apart. Never mark as acquis
something only planned, or announced without evidence: write non précisé and say why. Put real absences
in critique."""


TAKEOVER = """
releve is the application's own survey of the project's documents: headings, table rows, steps and
bullets, each with an id such as R12, in document order; the title rows (#) give the section. The survey
already did the searching: answer from it directly, without opening files, except one that settles a
contradiction. releve_incomplet names documents with unread rows, which may contain essential
requirements. The application tells the user. Never infer complete coverage of these documents;
consult the available source if necessary, or mark the missing evidence explicitly. Account for every R line:
- taken: in the target of the method line that carries it, add its ids: "@k3 ; dans @k ; à tester ; R12, R40".
  The same chantier described in several places is one method line carrying all its ids. The application
  adds the exact source itself: write no source in brackets for these lines;
- set aside: one line "route | écarter | R50-R75, R80 | reason", grouping ids that share the same reason
  (history already closed, technical detail of a chantier already taken, explanation, not work).
Work through the survey in order and write the lines as you go, without drafting them first.
Be economical: one method line per piece of work, never one per explanation. A rule, limit, measure or
technical detail joins the line it concerns by its id, or is set aside with its neighbours in one range.
Outside route, at most 12 lines in all: vision, requirements, architecture, quality, delivery.
Never set aside an open, blocked, suspended or remaining item, a priority, a prerequisite, or a result
validated in real use. Such results are lines of their own (acquis, with "preuve ..." saying how they were
validated); something placed, coded or announced but not validated is never acquis. A chantier that lists numbered lots
or cases gets one line per lot or case, « dans » that chantier. What the documents rank as next steps carries
"priorité 1", "priorité 2"... in that order, and a rule such as "A before B" is written on both lines: priorité on A, après on B.
Steps said to be cumulative or in order each come « après » the previous one. What is blocked is bloqué, on
a line of its own when only one case of a lot is blocked, with the cause.
Keep each text under 18 words: name first, then what remains, blocks or must come first. When the reference is not
empty, releve holds only new or edited lines: change the elements concerned with modifier, add the
new ones, set aside what is already there. Keep proposal, critique and the other fields short."""


def _releves(texte):
    """['R12', 'R13'...] for « R12-R13, R20 »."""
    ids = []
    for debut, fin in re.findall(r'\bR(\d+)(?:\s*[-–àa]\s*R?(\d+))?', texte, re.I):
        ids += [f'R{n}' for n in range(int(debut), min(int(fin or debut), int(debut) + 999) + 1)]
    return ids


def _bilan_releve(lines, releve):
    """Distinguish structurally attributed rows, exclusions and conflicting claims."""
    repris, ecartes, motifs = [], [], {}
    for line in lines:
        parts = [p.strip() for p in line.split('|', 3)]
        if len(parts) != 4 or parts[0].lower() not in WRITABLE or not parts[3]:
            continue
        action = parts[1].lower()
        ids = _releves(parts[2])
        if not ids or any(i not in releve for i in ids):
            continue
        if action in ('écarter', 'ecarter'):
            ecartes.append((ids, parts[3]))
            for i in ids:
                motifs.setdefault(i, set()).add(parts[3])
        elif action in ('ajouter', 'modifier'):
            repris += ids
    conflits = (set(repris) & set(motifs)) | {i for i, raisons in motifs.items() if len(raisons) > 1}
    repris = [i for i in dict.fromkeys(repris) if i not in conflits]
    exclusions, deja_ecartes = [], set()
    for ids, raison in ecartes:
        uniques = [i for i in dict.fromkeys(ids) if i not in conflits and i not in deja_ecartes]
        if uniques:
            exclusions.append((uniques, raison))
            deja_ecartes.update(uniques)
    ecartes = exclusions
    vus = {*repris, *deja_ecartes}
    return repris, ecartes, [i for i, e in releve.items() if i not in vus and e.get('genre') != 'titre'], sorted(conflits)


def bilan(lines, releve):
    """(taken, [(ids, reason)], left out) of a survey."""
    return _bilan_releve(lines, releve)[:3]


def notes_releve(lines, releve, incomplets=()):
    """What the survey became, in words the user can check."""
    if not releve:
        return ['Relevé incomplet, documents trop longs : ' + ', '.join(incomplets)] if incomplets else []
    repris, ecartes, oublis, conflits = _bilan_releve(lines, releve)
    ou = lambda i: f"{releve[i].get('source') or releve[i].get('chemin') or 'document'} ligne {releve[i].get('ligne', 0)}"
    notes = [f"Relevé des documents : {plural(len(releve), 'ligne lue')}, {plural(len(repris), 'reprise')}, "
             f"{plural(sum(len(ids) for ids, _ in ecartes), 'écartée')} avec raison, "
             f"{plural(len(oublis), 'oubliée')}."]
    if conflits:
        notes.append('Relevé contradictoire, à vérifier : ' + ', '.join(conflits))
    notes += [f"Écarté du relevé ({plural(len(ids), 'ligne')}, dont {ou(ids[0])}) : {raison}"
              for ids, raison in ecartes if ids]
    notes += [f"Oublié par l'analyse, à vérifier : {ou(i)}, « {short(releve[i]['texte'], 90)} »" for i in oublis[:20]]
    if len(oublis) > 20:
        notes.append(f"Oublié par l'analyse : et {len(oublis) - 20} autres lignes.")
    if incomplets:
        notes.append('Relevé incomplet, documents trop longs : ' + ', '.join(incomplets))
    return notes


def _state(result, before='ouvert'):
    return {'prouvé': 'terminé', 'à vérifier': 'à vérifier', 'à relire': 'à vérifier', 'à intégrer': 'à intégrer',
            ACCEPTE: ACCEPTE, NON_VERIFIABLE: NON_VERIFIABLE}.get(result, before)


def _preciser(item, lu):
    """Priority and evidence stated by the documents, kept in their own words."""
    if lu['priorite'] or 'priority' not in item:
        item['priority_text'] = lu['priorite']
        item['priority'] = rang(lu['priorite']) if lu['priorite'] else priorite_de(item['text'])
    if lu['preuve'] or lu['etat'] or 'proof' not in item:
        item['proof'] = lu['preuve']


def reference(framings, outcome=lambda framing_id: None):
    """Replay approved framings. ``outcome`` of one framing: 'prouvé', 'à vérifier', ACCEPTE, a key of ATTENDU, 'abandonné', or None without a mission.

    A step of the roadmap keeps its words until the mission that rewrites them has really joined the project."""
    items = {}
    approved = [f for f in framings if f['decision'] == 'approved']
    for framing in sorted(approved, key=lambda f: f['decided_at']):
        reperes, a_relier, suite = {}, [], outcome(framing['id'])
        attendu = suite in ATTENDU or suite == 'abandonné'
        # A takeover describes what exists: a step it gives no state to is unknown, never « to do ».
        muet = INCONNU if (framing.get('idea') or '').strip().startswith(REPRISE) else 'ouvert'
        for line in framing['payload'].get('method', []):
            phase, action, target, text = (p.strip() for p in line.split('|', 3))
            trace = {'action': action, 'text': text, 'framing': framing['id'], 'at': framing['decided_at'],
                     'claims': action == 'terminer' or target == HERE}
            lu = None if action == 'ajouter' or ';' not in target else cible(target)
            item = items.get(lu['id'] if lu else target)
            if action == 'ajouter' or item is None:
                if action in ('ajouter', 'modifier'):
                    key = f'M{len(items) + 1}'
                    lu = cible(target) if action == 'ajouter' else cible('-')
                    if not lu['simple']:
                        items[key] = {'id': key, 'phase': phase, 'text': text, 'history': [trace],
                                      'parent': None, 'depends': (),
                                      'state': 'ouvert' if attendu and phase == 'route' else lu['etat'] or (muet if phase == 'route' else 'ouvert'),
                                      'plus_tard': lu['plus_tard']}
                        trace['claims'] = trace['claims'] or lu['ici']
                        if lu['ici']:
                            items[key]['state'] = _state(suite)
                        reperes[lu['repere']] = key
                        items[key]['repere'] = lu['repere']
                        _preciser(items[key], lu)
                        a_relier.append((items[key], lu))
                        continue
                    parent = target if (action == 'ajouter' and target in items) else None
                    items[key] = {'id': key, 'phase': phase, 'text': text, 'history': [trace],
                                  'parent': parent,
                                  'priority': priorite_de(text), 'depends': dependances_de(text),
                                  'state': _state(suite) if target == HERE else
                                  PAST if target == PAST else muet if phase == 'route' else 'ouvert'}
                continue
            if item['state'] == 'retiré':
                continue  # a removed element comes back only by being added again
            item['history'].append(trace)
            if action == 'modifier' and attendu and item['phase'] == 'route':
                if suite == 'abandonné':
                    trace['sans_suite'] = True
                else:
                    trace['claims'], item['prevu'] = True, {'text': text, 'ou': ATTENDU[suite], 'framing': framing['id']}
                continue
            if action == 'modifier':
                item.pop('prevu', None)
            if action == 'modifier' and lu:
                item.update(text=text, state=lu['etat'] or item['state'], plus_tard=lu['plus_tard'])
                _preciser(item, lu)
                a_relier.append((item, lu))
            elif action == 'modifier':
                # New words for the same work: its progress, rank and prerequisites stay, unless they are what changed.
                item.update(text=text, state='ouvert' if item['state'] in (*FAIT, 'à vérifier', 'à intégrer', NON_VERIFIABLE, ACCEPTE) else item['state'],
                            priority=priorite_de(text) if priorite_de(text) is not None else item['priority'],
                            depends=dependances_de(text) or item['depends'])
            elif action == 'retirer':
                item['state'] = 'retiré'
            else:
                item['state'] = _state(suite, item['state'])
        for item, lu in a_relier:       # parents and prerequisites may be written further down
            trouver = lambda ref: reperes.get(ref) if ref.startswith('@') else ref if ref in items else None
            if lu['dans'] and trouver(lu['dans']) not in (None, item['id']):
                item['parent'] = trouver(lu['dans'])
            if lu['apres'] is not None:
                item['depends'] = tuple(d for d in map(trouver, lu['apres']) if d and d != item['id'])
    for item in items.values():         # a loop would hide its elements from the tree
        vus, suivant = {item['id']}, item['parent']
        while suivant:
            if suivant in vus:
                item['parent'] = None
                break
            vus.add(suivant)
            suivant = items[suivant]['parent']
    return list(items.values())


def settle(lines, items, limit=MAX_CHANGES, releve=None, preuves_releve=None):
    """Keep only changes that mean something here; the others are returned to be said."""
    marked = any(len(p) == 4 and not cible(p[2])['simple'] for p in (line.split('|', 3) for line in lines))
    if marked:
        limit = MAX_TAKEOVER
    known = {i['id']: i for i in items if i['state'] != 'retiré'}
    kept, refused, used, reperes = [], [], set(), set()
    preuves, exclusions = {}, []
    for line in lines:
        parts = [' '.join(p.split()) for p in line.split('|', 3)]
        if len(parts) == 4:
            parts[1] = parts[1].lower()
            parts[0] = parts[0].lower()
            phase, action, target, text = parts
            lu = cible(target)
            ids = lu['releve']
            exacte = bool(ids) and not lu['inconnu'] and all(i in (releve or {}) for i in ids)
            if releve and action in ('écarter', 'ecarter'):
                if phase in WRITABLE and text and exacte:
                    exclusions.append(line)
                else:
                    refused.append(line)
                continue            # said to the user by notes_releve
            valid = phase in WRITABLE and action in ACTIONS and text and len(kept) < limit
            if releve and ids and not all(i in releve for i in ids):
                refused.append(f"{text[:80]} (identifiant de relevé inconnu)")
            sources = list(dict.fromkeys(f"{releve[i]['source']}:{releve[i]['ligne']}"
                                         for i in lu['releve'] if i in (releve or {})))
            if sources and action in ('ajouter', 'modifier'):
                text = re.sub(r'\s*\[[^\[\]]*\]\.?$', '', text) + f" [{', '.join(sources[:4])}]"
            if valid and action == 'ajouter' and (not lu['simple'] or lu['etat'] not in (None, PAST)):
                if lu['inconnu']:
                    refused.append(f"{text[:80]} (précision non comprise : {', '.join(lu['inconnu'])})")
                if lu['repere'] in reperes:
                    refused.append(f"{text[:80]} (repère {lu['repere']} déjà pris)")
                    exacte = False
                    lu['repere'] = None
                elif lu['repere']:
                    reperes.add(lu['repere'])
                if lu['id'] in known and not lu['dans']:
                    lu['dans'] = lu['id']
                lu['id'] = None
                if phase not in OPEN_STATES:
                    lu['etat'] = None
                if lu['apres'] is None and dependances_de(text):
                    lu['apres'] = []        # the project's own « M3 » is not an id of this reference
                if exacte:
                    preuves[len(kept)] = line
                kept.append((phase, action, lu, text))
                continue
            if valid and action == 'modifier' and not lu['simple'] and lu['id'] in known and lu['id'] not in used:
                used.add(lu['id'])
                if known[lu['id']]['phase'] not in OPEN_STATES:
                    lu['etat'] = None
                if exacte:
                    preuves[len(kept)] = line
                kept.append((known[lu['id']]['phase'], action, lu, text))
                continue
            if valid and action == 'ajouter':
                # Cible existante = parent réel (sous-chantier), pas un simple préfixe.
                if target.upper() in known:
                    target = target.upper()
                else:
                    target = target.lower()
                    if target != HERE and not (target == PAST and phase in OPEN_STATES):
                        target = '-'
                kept.append(f'{phase} | ajouter | {target} | {text}')
                continue
            if valid and target in known and target not in used:
                used.add(target)
                kept.append(f'{known[target]["phase"]} | {action} | {target} | {text}')
                continue
        refused.append(line)
    connu = lambda ref: ref in reperes or ref in known
    for n, line in enumerate(kept):
        if isinstance(line, str):
            continue
        phase, action, lu, text = line
        perdus = [r for r in (lu['dans'], *(lu['apres'] or ())) if r and not connu(r)]
        if perdus:
            preuves.pop(n, None)
            refused.append(f"{text[:80]} (lien inconnu : {', '.join(perdus)})")
        lu['dans'] = lu['dans'] if lu['dans'] and connu(lu['dans']) else None
        lu['apres'] = None if lu['apres'] is None else [r for r in lu['apres'] if connu(r)]
        kept[n] = f'{phase} | {action} | {ecrire_cible(lu)} | {text}'
    if preuves_releve is not None:
        preuves_releve.extend([*preuves.values(), *exclusions])
    return kept, refused


def describe(lines, items):
    """The same changes in plain words, with what they replace."""
    known = {i['id']: i for i in items}
    names = {key: short(i['text']) for key, i in known.items()}
    for line in lines:
        _, _, target, text = (p.strip() for p in line.split('|', 3))
        names[cible(target)['repere']] = short(text)
    words = []
    for line in lines:
        phase, action, target, text = (p.strip() for p in line.split('|', 3))
        lu = cible(target)
        old = known.get(lu['id'] or target, {}).get('text', '')
        if not lu['simple']:
            facts = '. '.join(filter(None, (
                lu['dans'] and 'Dans : ' + names.get(lu['dans'], lu['dans']),
                lu['apres'] and 'Après : ' + ', '.join(names.get(r, r) for r in lu['apres']),
                lu['etat'] and 'État : ' + SOURCE_STATES.get(lu['etat'], ('À réaliser',))[0],
                lu['plus_tard'] and 'Prévu après la version en cours',
                lu['preuve'] and 'Selon vos documents : ' + lu['preuve'],
                lu['priorite'] and 'Priorité : ' + lu['priorite'])))
            text += f' ({facts})' if facts else ''
            target = HERE if lu['ici'] else '-'
        words.append({'ajouter': f'{LABELS[phase]} : {text}' + (
                          ' (réalisé par cette mission, si le contrôle le prouve)' if target == HERE else
                          ' (déjà réalisé, selon vos documents)' if target == PAST else ''),
                      'modifier': f'{LABELS[phase]}, modifié : {text} (avant : {old})',
                      'retirer': f'{LABELS[phase]}, retiré : {old} (raison : {text})',
                      'terminer': f'{LABELS[phase]}, terminé si la mission le prouve : {old}'}[action])
    return words


SOURCES = re.compile(r'\s*\[([^\[\]]*\.\w+(?::\d+)?[^\[\]]*)\]\.?\s*$')
REPRISE = "Reprendre l'existant"


def sources_de(texte):
    """(text alone, ['docs/ROADMAP.md:20', 'docs/DECISIONS.md Cadrage directeur']) as the element cites them."""
    trouve = SOURCES.search(texte)
    if not trouve:
        return texte, []
    return texte[:trouve.start()].strip(), [s.strip() for s in re.split(r'\s*[;,]\s+(?=[\w./-]+\.\w)', trouve.group(1)) if s.strip()]


def importes(items, framings):
    """Elements whose present wording comes from a takeover: read in documents, never written by the user."""
    reprises = {f['id'] for f in framings if f['idea'].strip().startswith(REPRISE)}
    dernier = lambda i: next((t for t in reversed(i['history']) if t['action'] in ('ajouter', 'modifier')), i['history'][0])
    return {i['id'] for i in items if dernier(i)['framing'] in reprises}


def liens(items):
    """(elements by identifier, children by parent), built once for a whole tree."""
    enfants = {}
    for i in items:
        if i.get('parent') and i['state'] != 'retiré':
            enfants.setdefault(i['parent'], []).append(i)
    return {i['id']: i for i in items}, enfants


def rattachement(item, par_id):
    """Only the current wording can claim a mission. A document's own proof stays separate."""
    ident = item['id']
    objectif, vus = item, set()
    while objectif.get('parent') in par_id and objectif['id'] not in vus:
        vus.add(objectif['id'])
        objectif = par_id[objectif['parent']]
    derniere = next((t for t in reversed(item['history']) if not t.get('sans_suite')), {})
    return {'element': ident, 'etat': item['state'], 'texte': item['text'],
            'objectif': objectif['id'], 'intitule': sources_de(objectif['text'])[0],
            'parent': item.get('parent'), 'dependances': item.get('depends', ()), 'priorite': item.get('priority'),
            'sources': sources_de(item['text'])[1], 'preuve_origine': item.get('proof', ''),
            'cadrage': derniere.get('framing'), 'date': derniere.get('at'),
            'engagement': bool(derniere.get('claims') and item['state'] != 'retiré')}


def contexte(item, items, runs=(), index=None):
    """What pursuing this element must rest on: goal, prerequisites, work done and left. Facts of the reference only."""
    par_id, fils = index or liens(items)
    nom = lambda i: f"{i['id']} {short(sources_de(i['text'])[0], 90)} ({i['state']})"
    enfants = fils.get(item['id'], [])
    faits, reste = [i for i in enfants if i['state'] in FAIT], [i for i in enfants if i['state'] not in FAIT]
    texte, sources = sources_de(item['text'])
    lignes = [f"Élément {item['id']} : {texte}", f"État : {item['state']}" + (f", preuve : {item['proof']}" if item.get('proof') else '')]
    if item.get('parent') in par_id:
        lignes.append('Dans : ' + nom(par_id[item['parent']]))
    if item.get('enonces'):
        from exigences import verbatim
        lignes += ['Exigences écrites dans les documents, à respecter mot pour mot :',
                   *verbatim({item['id']: item['enonces']}, item['text'], ENONCES_MAX)]
    attend = [par_id[d] for d in item.get('depends', ()) if d in par_id]
    for titre, liste in (('Prérequis', attend), ('Déjà réalisé, à ne pas refaire', faits), ('Reste à faire', reste)):
        if liste:
            lignes.append(f'{titre} : ' + ' ; '.join(nom(i) for i in liste[:12]) + (f' ; et {len(liste) - 12} autres' if len(liste) > 12 else ''))
    liees = {t['framing'] for t in item['history'] if t['claims']}
    lignes += [f"Mission déjà menée : {short(r['title'], 90)} ({r['state']})" for r in runs if r['framing_id'] in liees]
    if sources:
        lignes.append('Sources : ' + ', '.join(sources))
    return '\n'.join(lignes)


def phases(items, runs, proven, repris=frozenset()):
    """[(label, state, proof)] measured from the reference and the missions, never declared."""
    live = [i for i in items if i['state'] != 'retiré']
    of = lambda phase: [i for i in live if i['phase'] == phase]
    delivered = [r for r in runs if r['state'] == 'delivered']
    rows = []
    for key in ('vision', 'exigences', 'architecture', 'route'):
        found = of(key)
        lus = sum(i['id'] in repris for i in found)
        rows.append((LABELS[key], 'renseignée' if found else 'à établir', ', dont '.join(filter(None, (
            plural(len(found), 'élément'), f"{plural(lus, 'repris')[:-1] if lus > 1 else '1 repris'} de vos documents" if lus else '')))
                     if found else ''))
    # Leaves only, as everywhere else: a parent and its children are never counted twice.
    parents = {i.get('parent') for i in of('route')}
    steps = [i for i in of('route') if i['id'] not in parents]
    done, past = (sum(i['state'] == s for i in steps) for s in ('terminé', PAST))
    complete = bool(steps) and done + past == len(steps)
    rows.append((LABELS['developpement'], 'terminée' if complete else 'en cours' if delivered or done or past else 'à établir',
                 f"{plural(done, 'étape terminée')} sur {len(steps) - past}, {plural(len(delivered), 'mission livrée')}"
                 + (f", {plural(past, 'étape')} déjà réalisée{'s' * (past > 1)} avant l'import" if past else '')
                 if steps or delivered else ''))
    last = max(delivered, key=lambda r: r['created_at'], default=None)
    quality = last is not None and proven(last) == 'prouvé'
    rows.append((LABELS['qualite'], 'vérifiée' if quality else 'en cours' if last else 'à établir',
                 '' if last is None else 'Dernière livraison testée et contrôlée' if quality
                 else 'Dernière livraison à vérifier'))
    criteria = of('livraison')
    met = sum(i['state'] in ('terminé', PAST) for i in criteria)
    ready = bool(criteria) and met == len(criteria) and complete and quality
    rows.append((LABELS['livraison'], 'atteinte' if ready else 'en cours' if criteria else 'à établir',
                 f"{plural(met, 'critère atteint')} sur {len(criteria)}" if criteria else ''))
    return rows


# An approved decision, a finished step and a proof are three different things.
# Tones are meanings, drawn by the interface (theme.TONS): grey for an origin that asks nothing,
# green for a confirmed success, yellow for what waits for a decision, never blue without real activity.
ITEM_STATES = {'terminé': ('Prouvé par une mission', 'ok'), 'à vérifier': ('À vérifier', 'wait'),
               'à intégrer': ('En attente d’intégration', 'wait'), 'retiré': ('Retiré', 'none'), PAST: ('Déjà réalisé', 'none'),
               NON_VERIFIABLE: ('Présence non vérifiable', 'none'),
               ACCEPTE: ('Intégré, réserves acceptées', 'wait'),
               'en cours': ('En cours', 'none'), 'à tester': ('À tester', 'wait'),
               'bloqué': ('Bloqué', 'blocked'), 'suspendu': ('Suspendu', 'hold'),
               INCONNU: ('État non précisé', 'none')}
SOURCE_STATES = ITEM_STATES
OPEN_STATES = {'route': ('À réaliser', 'none'), 'livraison': ('À prouver', 'none')}
PHASE_TONES = {'renseignée': 'none', 'terminée': 'ok', 'vérifiée': 'ok', 'atteinte': 'ok', 'en cours': 'none', 'à établir': 'none'}
# Phases whose content is settled: counted by their state, never by their colour.
RENSEIGNEES = ('Renseignée', 'Terminée', 'Vérifiée', 'Atteinte')


# The meaning decided once by the interface (theme.sens_situation), written as an outline tone.
TON_DU_SENS = {'actif': 'info', 'vigilance': 'wait', 'bloque': 'blocked', 'reussi': 'ok', 'neutre': 'none'}


def etat_actif(run):
    """(state, tone) of the mission in hand, words and tone decided on its facts, never on its recorded state:
    run['etat'] and run['sens'] from CoordinationService.etat_situation, the same rule as the two other screens.
    With only the meaning, the same words are found from it; without it, nothing is claimed: grey, never « En cours »."""
    sens = run.get('sens')
    if sens not in TON_DU_SENS:
        return 'Situation non vérifiable', 'none'
    if run.get('etat'):
        return run['etat'], TON_DU_SENS[sens]
    if sens == 'actif':
        state = 'En cours'
    elif sens == 'bloque':
        state = 'Bloquée'
    elif sens == 'vigilance' and run['state'] == 'suspended':
        state = 'Suspendue'
    elif sens == 'vigilance' and run['state'] == 'attention':
        state = 'Votre décision est attendue'
    else:
        state = 'En attente'
    return state, TON_DU_SENS[sens]
ACTIVE = ('queued', 'running', 'suspended', 'attention')
VERBS = {'ajouter': 'Ajouté', 'modifier': 'Modifié', 'retirer': 'Retiré', 'terminer': 'Annoncé terminé'}
NEXT = {'à établir': 'À établir dans un cadrage que vous confirmez.',
        'détecté': 'Une analyse reprend ces éléments, puis vous les confirmez.',
        'à confirmer': 'Votre accord sur la proposition en attente.',
        'absent': 'À compléter seulement si le projet en a besoin.',
        'règles validées': 'Une mission livrée, testée et contrôlée.',
        'en cours': 'Se complète avec les missions livrées, testées et contrôlées.'}


# What a document itself says was not proven in real conditions, or only closed.
SANS_ESSAI_REEL = re.compile(r'\bsimul|\bhors[ -](jeu|production|situation|réel)|\brejeu|\bmaquette|\bclôtur|\bnon (testé|validé|vérifié)'
                             r'|\bà (relancer|tester|valider|vérifier)', re.IGNORECASE)


def sans_essai_reel(item):
    """Announced done, with an origin proof that is simulated, replayed or administrative: done is not validated."""
    return item['state'] == PAST and bool(SANS_ESSAI_REEL.search(item.get('proof') or ''))


def pilotage_etat(item):
    """The effective presentation state, without rewriting the approved history."""
    return 'à vérifier' if sans_essai_reel(item) else item['state']


def sous_etapes(ident, items, index=None, tard=None):
    """What an objective (a roadmap element with children) rests on: its last sub-steps only, with the project's rules.
    Only a mission's proof counts as done; work done before the import, accepted reserves, steps to check and
    unknown states are said apart, never counted; a sub-step placed after the current version is out of the total."""
    fils = (index or liens(items))[1]
    tard = plus_tard(items) if tard is None else tard
    feuilles, vus, pile = [], {ident}, [i for i in fils.get(ident, ()) if i['phase'] == 'route']
    while pile:
        item = pile.pop()
        if item['id'] in vus:       # a loop is counted once, never forever
            continue
        vus.add(item['id'])
        sous = [i for i in fils.get(item['id'], ()) if i['phase'] == 'route']
        if sous:
            pile += sous
        else:
            feuilles.append(item)
    comptees = [i for i in feuilles if i['id'] not in tard]
    compte = lambda *etats: sum(i['state'] in etats for i in comptees)     # noqa: E731
    total, prouvees = len(comptees), compte('terminé')
    return {'total': total, 'prouvees': prouvees, 'historiques': compte(PAST),
            'sans_essai_reel': sum(map(sans_essai_reel, comptees)), 'acceptees': compte(ACCEPTE),
            'a_verifier': compte('à tester', 'à vérifier', 'à intégrer', NON_VERIFIABLE), 'inconnues': compte(INCONNU),
            'plus_tard': len(feuilles) - total, 'pct': round(100 * prouvees / total) if total else None}


def perimetre(c):
    """« 2 sur 5 sous-étapes prouvées » : what an objective's percentage is measured on."""
    return f"{c['prouvees']} sur {plural(c['total'], 'sous-étape prouvée')}" if c['total'] else 'Aucune sous-étape dans la version en cours'


def dire_sous_etapes(c):
    """The objective's count, each part said even when it does not count."""
    lignes = [perimetre(c) + (f" par une mission, soit {c['pct']} %." if c['total'] else '.')]
    lignes += [f'{texte} : {n}' for texte, n in (
        ('Déjà réalisées avant l’import, d’après vos documents, comptées à part', c['historiques']),
        ('dont avec une preuve simulée ou hors conditions réelles', c['sans_essai_reel']),
        ('Intégrées avec réserves acceptées, non comptées', c['acceptees']),
        ('À tester, à vérifier, en attente d’intégration ou de présence non vérifiable, non comptées', c['a_verifier']),
        ('État non précisé, non comptées', c['inconnues']),
        ('Prévues après la version en cours, hors total', c['plus_tard'])) if n]
    return '\n'.join(lignes)


# Une extension doit finir le nom : .pytest_cache ne cite pas un fichier .py.
# Conserver les citations suivies d'un numéro de ligne, d'une ancre ou de ponctuation.
CHEMIN_CITE = re.compile(r'[\w./-]+\.(?:md|rst|txt|py|json|toml|ya?ml)(?![\w/-]|\.[\w/-])', re.IGNORECASE)


def _fins(chemins):
    """Every ending of these paths: a document often names a file without its folder."""
    propres = {str(p).replace('\\', '/') for p in chemins}
    return {'/'.join(p.split('/')[n:]) for p in propres for n in range(p.count('/') + 1)}


def incoherences(items, runs, tracked=None, local_propre=None, cree=lambda nom: False, attente=()):
    """Écarts démontrables entre le référentiel, les missions et l'état du dépôt.

    ``tracked`` : chemins suivis du projet (inventaire Git) ; ``local_propre`` :
    None si inconnu, sinon l'absence de modifications locales. Chaque écart porte
    sa preuve, son élément et l'action existante qui peut le consolider.
    ``cree`` dit si le code nomme lui-même ce fichier : écrit en marche, il n'a pas à être dans le dépôt.
    ``attente`` : chemins présents dans une livraison pas encore ajoutée au projet.
    """
    suivis = {str(p).replace('\\', '/') for p in (tracked or ())}
    # A document often names a file without its folder: any tracked file ending that way is the one.
    fins, en_attente = _fins(suivis), _fins(attente or ())
    par_cadrage = {r.get('framing_id'): r for r in runs or ()}
    trouves = []
    for item in items:
        if item['state'] == 'retiré':
            continue
        for texte in [item['text'], *(trace['text'] for trace in item['history'])]:
            for chemin in CHEMIN_CITE.findall(texte):
                if chemin.startswith(('http', 'www')):
                    continue
                nom = chemin.removeprefix('./')
                if nom in fins:
                    continue
                # Waiting in a delivery is known even when no file is tracked yet, and even if the code names it.
                if nom in en_attente:
                    trouves.append({'type': 'source_en_attente', 'element': item['id'],
                                    'detail': f"« {chemin} » cité, en attente : présent dans une livraison "
                                              'pas encore ajoutée au projet',
                                    'action': 'documentation'})
                elif suivis and not cree(chemin):
                    trouves.append({'type': 'source_absente', 'element': item['id'],
                                    'detail': f"« {chemin} » cité mais absent du dépôt",
                                    'action': 'documentation'})
        if item['state'] == 'terminé':
            lies = [par_cadrage[t['framing']] for t in item['history']
                    if t.get('claims') and t['framing'] in par_cadrage]
            if lies and all(run.get('state') != 'delivered' for run in lies):
                trouves.append({'type': 'termine_sans_livraison', 'element': item['id'],
                                'detail': 'Étape terminée sans mission livrée',
                                'action': 'reprise'})
    if local_propre is False:
        trouves.append({'type': 'modifications_locales', 'element': None,
                        'detail': 'Modifications locales non enregistrées',
                        'action': 'depot'})
    vus, uniques = set(), []
    for entree in trouves:
        cle = (entree['type'], entree['element'], entree['detail'])
        if cle not in vus:
            vus.add(cle)
            uniques.append(entree)
    return tuple(uniques)


def plural(count, words):
    """« 1 étape prouvée », « 3 étapes prouvées »."""
    return f"{count} {words if count < 2 else ' '.join(w + 's' for w in words.split())}"


def short(text, limit=80):
    """Name of an element: what precedes the colon when it says something, else its first words."""
    # Sources stay in the detail: a title only names the element.
    text = re.sub(r'\s*\[[^\[\]]*\.\w+(?::\d+)?[^\[\]]*\]\.?$', '', text.split(' Raison : ', 1)[0].strip()).strip() or text
    head = text.split(' : ', 1)[0].strip()
    if len(head) <= 48 and head != text and not any(c.isdigit() for c in head[-3:]):
        return head
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0].rstrip(',;.') + '…'


def separer(text):
    """(l'énoncé, sa justification) : « … Raison : x » ou « … (raison : x) », sans les sources citées."""
    said = sources_de(text)[0].strip()
    lu = re.search(r'\s*(?:\braison : |\(raison : )(.+)$', said, re.I | re.S)
    if lu is None or not said[:lu.start()].strip():
        return said, ''
    closing = said[lu.start():].lstrip().startswith('(')
    return said[:lu.start()].strip(), re.sub(r'\)\.?$', '', lu[1].strip()) if closing else lu[1].strip()


def nommer(text, limit=64):
    """Titre d'un élément dans Structure : son début, coupé à une articulation ; l'énoncé entier et sa raison sont dans le détail."""
    said = short(separer(text)[0], 400).rstrip('.')
    if len(said) <= limit:
        return said
    cuts = [m.start() for m in re.finditer(r'(?: : | ; |\. |, | \()', said[:limit + 1]) if m.start() >= 24]
    return (said[:cuts[-1]] if cuts else said[:limit].rsplit(' ', 1)[0].rstrip(',;:.( ')) + '…'


def outline(items, runs, proven, framings=(), title=lambda text: text, progress=lambda run: None,
            found=None, proposed=(), couvert=None, issue=None):
    """The seven phases as a tree of facts: state, detail lines, linked missions, children.

    ``value`` exists for steps only: 100 once proven, the measured progress of the mission in hand,
    0 when nothing started, None when a delivered result still has to be checked.
    ``found`` ({phase: files}) and ``proposed`` (method lines awaiting an answer) keep a project that is
    not initialised here apart from a project without foundations.
    ``issue`` of a delivered mission: ``proven``'s answer, or ACCEPTE; the phases are always measured by ``proven``."""
    found, index, tard = found or {}, liens(items), plus_tard(items)
    issue = issue or proven
    proposals = [[p.strip() for p in line.split('|', 3)] for line in proposed]

    def suggestion(n, line):
        lu = cible(line[2])
        etat = lu['etat'] and SOURCE_STATES.get(lu['etat'], ('À réaliser',))[0]
        return {'id': f'proposition-{n}', 'label': nommer(line[3]), 'state': 'À confirmer', 'tone': 'wait', 'value': None,
                'runs': [], 'children': [], 'repere': lu['repere'], 'dans': lu['dans'], 'lines': [
                    ('Contenu', line[3]), *([('Constat', f'{etat}, selon vos documents.')] if etat else []),
                    *([('Preuve d’origine', lu['preuve'])] if lu['preuve'] else []),
                    *([('Priorité', lu['priorite'])] if lu['priorite'] else []),
                    ('Prochaine validation', NEXT['à confirmer'])]}

    def ranger(cartes):
        """Proposed sub-steps under their proposed parent; a loop stays visible, flat."""
        par = {c['repere']: c for c in cartes if c['repere']}
        haut = []
        for carte in cartes:
            parent, vus = par.get(carte['dans']), {id(carte)}
            while parent is not None and id(parent) not in vus:
                vus.add(id(parent))
                parent = par.get(parent['dans'])
            (haut if parent is not None or carte['dans'] not in par else par[carte['dans']]['children']).append(carte)
        return haut

    by_framing = {r['framing_id']: r for r in runs}
    known, repris = {f['id']: f for f in framings}, importes(items, framings)
    labels = {i['id']: nommer(i['text']) for i in items}

    def accepte(run):
        return run['state'] == 'delivered' and proven(run) != 'prouvé' and issue(run) == ACCEPTE

    def constat(run):
        """Why checks that failed do, or do not, count against this mission."""
        etabli, dits = run.get('echecs') or (True, [])
        return [('Échecs plus anciens que la mission' if etabli else 'Preuve incomplète', '\n'.join(dits))] if dits else []

    def livree(run):
        """A delivered result: in the project or waiting for it, with its proof. Unknown presence is never « in »."""
        prouve = proven(run) == 'prouvé'
        if accepte(run):        # an agreement counts only for work already in the project
            return 'Intégrée, réserves acceptées', 'wait'
        if run.get('base_sha') and run.get('base_sha') == run.get('head_sha'):
            return 'Sans changement', 'none'
        if run.get('dans_projet'):
            return ('Intégrée et prouvée', 'ok') if prouve else ('Intégrée, à vérifier', 'wait')
        if run.get(PRESENCE_NON_VERIFIABLE):        # Git could not answer: neither in nor waiting
            return 'Présence dans le projet non vérifiable', 'none'
        return 'En attente d’intégration' + ('' if prouve else ', à vérifier'), 'wait'

    def mission(run):
        reserve = accepte(run)
        dedans = run['state'] == 'cancelled' and run.get('integre')
        state = (('Dans le projet, prouvée', 'ok') if proven(run) == 'prouvé' else ('Dans le projet, à vérifier', 'wait')) if dedans else (
            livree(run) if run['state'] == 'delivered' else ('Arrêtée', 'none') if run['state'] == 'cancelled' else etat_actif(run))
        needs = known.get(run['framing_id'], {}).get('payload', {}).get('dependencies') or []
        return {'id': run['id'], 'label': title(run['title']), 'state': state[0], 'tone': state[1], 'children': [],
                'runs': [run['id']], 'lines': [('Résultat', run['message']), *constat(run),
                                               *([('Dépendances connues', '\n'.join(needs))] if needs else []),
                                               *([('Prochaine validation', ACCEPTE_SUITE)] if reserve else [])]}

    def leaf(item, children=()):
        linked = [by_framing[t['framing']] for t in item['history'] if t['claims'] and t['framing'] in by_framing]
        state, tone = ITEM_STATES.get(item['state']) or OPEN_STATES.get(
            item['phase'], ('Repris de vos documents', 'none') if item['id'] in repris else ('Validé par vous', 'ok'))
        if sans_essai_reel(item):
            state, tone = ITEM_STATES['à vérifier']
        relu = item.get('relu')
        if relu and not relu['etat'] and item['state'] in ('ouvert', 'en cours', INCONNU):
            state, tone = 'À actualiser', 'wait'
        value = {'terminé': 100, 'ouvert': 0}.get(item['state'])
        current = next((r for r in linked if r['state'] in ACTIVE), None)
        if item['state'] in OUVERTS and item['state'] not in ('à vérifier', 'à intégrer', NON_VERIFIABLE) and current is not None:
            (state, tone), value = etat_actif(current), progress(current)
        past = [f"{t['at'][:10]} · {'Repris de vos documents' if t['action'] == 'ajouter' and known.get(t['framing'], {}).get('idea', '').strip().startswith(REPRISE) else VERBS[t['action']]} : {sources_de(t['text'])[0]}"
                + (' (mission arrêtée, sans effet)' if t.get('sans_suite') else '') + (f" (demande : {' '.join(known[t['framing']]['idea'].split())[:80]})" if t['framing'] in known else '')
                for t in item['history']]
        after = {'ouvert': 'Une mission livrée, testée et contrôlée.' if item['phase'] in OPEN_STATES
                 else 'Aucune : décision validée, modifiable par un nouveau cadrage.',
                 PAST: 'Aucune : réalisé avant l’import, d’après le document cité. Aucune mission ne l’a vérifié.',
                 'en cours': 'Une mission livrée, testée et contrôlée.',
                 INCONNU: 'Un état écrit dans vos documents, une actualisation ou une mission. En attendant, rien n’est compté comme fait.',
                 'à tester': 'L’essai annoncé par vos documents, puis une mission si un défaut apparaît.',
                 'bloqué': 'La levée du blocage décrit dans vos documents.',
                 'suspendu': 'Votre décision de reprendre.',
                 'à intégrer': 'Votre accord pour l’ajouter au projet : le travail est prouvé dans sa branche seulement.',
                 NON_VERIFIABLE: 'Une lecture du projet par Git : sa présence n’a pas pu être vérifiée, rien n’est compté comme fait.',
                 'à vérifier': 'Des tests réussis et un contrôle sans réserve.',
                 ACCEPTE: ACCEPTE_SUITE}.get(item['state'], 'Aucune.')
        if sans_essai_reel(item):
            after = 'Un essai réel : vos documents annoncent ce travail réalisé, avec une preuve simulée ou hors conditions réelles.'
        # Priorité et dépendances : déclarées par une source, restituées telles quelles ;
        # une dépendance vers un élément inconnu n'est pas montrée comme connue.
        sources, (texte, raison) = sources_de(item['text'])[1], separer(item['text'])
        prevu = item.get('prevu')
        faits = [('Contenu', texte), *([('Modification prévue', f"{sources_de(prevu['text'])[0].partition(' Raison : ')[0]}\nÉtat : {prevu['ou']}.")] if prevu else []),
                 *([('Raison', raison)] if raison else []),
                 ('Sources', '\n'.join(sources) or 'Aucun document cité.')]
        if relu:
            faits.append(('État relu dans vos documents' if relu['etat'] else 'À actualiser', relu['dit']))
        if item['state'] in ('à vérifier', 'terminé'):
            faits += [c for r in linked for c in constat(r)]
        if item['id'] in tard:
            faits.append(('Calendrier', 'Prévu après la version en cours, compté à part.'))
        if item.get('parent') in labels:
            faits.append(('Fait partie de', labels[item['parent']]))
        if current is not None and item['state'] in OUVERTS:
            faits.append(('Avancement estimé', f'{value} % d’après les étapes de la mission en cours, pas encore vérifié.'
                          if value is not None else 'Mission en cours, pas encore vérifiée.'))
        if item.get('priority') is not None:
            faits.append(('Priorité', item.get('priority_text') or str(item['priority'])))
        elif item.get('priority_text'):
            faits.append(('Priorité', item['priority_text']))
        if item.get('proof'):
            faits.append(('Preuve d’origine', item['proof']))
        porteuse = next((r for r in reversed(linked) if accepte(r)), None) if item['state'] == ACCEPTE else None
        if porteuse is not None:
            dites = [str(r) for r in (porteuse.get('accepted') or {}).get('reserves') or ()]
            faits.append(('Réserves acceptées', '\n'.join(dites) or 'Aucune réserve ouverte au moment de l’accord.'))
        depends = [d for d in item.get('depends', ()) if d in labels]
        if depends:
            faits.append(('Dépend de', '\n'.join(f"{d} · {labels[d]}" for d in depends)))
        return {'id': item['id'], 'label': labels[item['id']], 'state': state, 'tone': tone,
                'value': value if item['phase'] == 'route' else None,
                'runs': [r['id'] for r in linked], 'children': list(children),
                'contexte': contexte(item, items, runs, index),
                'lines': [*faits, ('Origine et décisions', '\n'.join(past)),
                          ('Prochaine validation', after)]}

    def objectif(ident, noeuds, enfants):
        """An element with children: its state and value come from the proofs of its last sub-steps,
        and it gathers the missions of its sub-steps. Its own words and detail stay."""
        noeud, c = noeuds[ident], sous_etapes(ident, items, index, tard)
        if c['total']:
            noeud['value'], noeud['perimetre'] = c['pct'], perimetre(c)
            if c['prouvees'] + c['historiques'] + c['acceptees'] == c['total']:     # nothing open: the weakest proof is said
                cle = ('à vérifier' if c['sans_essai_reel'] else ACCEPTE if c['acceptees']
                       else PAST if c['historiques'] else 'terminé')
                noeud['state'], noeud['tone'] = ITEM_STATES[cle]
            elif index[0][ident]['state'] in (*FAIT, ACCEPTE):     # said done, but its sub-steps are not
                noeud['state'], noeud['tone'] = 'Sous-étapes à terminer', 'wait'
            elif noeud['state'] == OPEN_STATES['route'][0] and c['prouvees'] + c['historiques'] + c['acceptees']:
                # Said open, but some sub-steps are closed: begun, from its leaves. Grey, never a live « En cours ».
                noeud['state'], noeud['tone'] = 'Réalisation commencée', 'none'
        noeud['lines'].insert(1, ('Avancement de l’objectif', dire_sous_etapes(c)))
        vus, file, rattachees = {ident}, list(enfants.get(ident, ())), []
        while file:
            enfant = file.pop(0)
            if enfant in vus:
                continue
            vus.add(enfant)
            file += enfants.get(enfant, [])
            rattachees += [m for m in noeuds[enfant]['children'] if m['id'] in noeuds[enfant]['runs']]
        rattachees = list({m['id']: m for m in rattachees if m['id'] not in noeud['runs']}.values())
        if rattachees:
            noeud['runs'] = [*noeud['runs'], *(m['id'] for m in rattachees)]
            noeud['lines'].insert(2, ('Missions des sous-étapes', '\n'.join(f"{m['label']} · {m['state']}" for m in rattachees)))

    nodes, claimed = [], set()
    for (key, label), (_, state, proof) in zip(PHASES, phases(items, runs, proven, repris)):
        mine = [i for i in items if i['phase'] == key and i['state'] != 'retiré']
        lines, children = [('Constat', proof or 'Aucun élément validé.')], [leaf(i) for i in mine]
        if couvert and key in couvert:
            c = couvert[key]
            montre = lambda titre, ls: '' if not ls else f'\n{titre} :\n' + '\n'.join(ls[:40]) + (f'\net {len(ls) - 40} autres' if len(ls) > 40 else '')
            lines.append(('Couverture de vos documents', f"{c['gardes']} énoncés sur {c['total']} conservés mot pour mot, {c['exclus']} exclus avec leur raison, " +
                          (f"{c['proposes']} lus et proposés, en attente de votre validation, " if c.get('proposes') else '')
                          + f"{c['non_lus'] - c.get('proposes', 0)} jamais lus." + montre('Jamais lus', c['a_lire'] if c['non_lus'] > c.get('proposes', 0) else []) + montre('Exclus', c['raisons'])))
        if key == 'route':      # one list for both phases: shown once, as a tree, under development
            if mine:
                compte = {}
                for enfant in children:
                    compte[enfant['state']] = compte.get(enfant['state'], 0) + 1
                lines.append(('Répartition', '\n'.join(f'{etat} : {n}' for etat, n in sorted(compte.items(), key=lambda p: -p[1]))))
                lines.append(('Détail', 'Phases, chantiers et étapes se déplient dans Développement : c’est la même liste.'))
            children = []
        elif key == 'developpement':
            route = [i for i in items if i['phase'] == 'route' and i['state'] != 'retiré']
            noeuds = {}
            for item in route:
                node = leaf(item)
                node['children'] = [mission(r) for r in runs if r['id'] in node['runs']]
                claimed.update(node['runs'])
                noeuds[item['id']] = node
            enfants: dict[str, list[str]] = {}
            for item in route:      # hiérarchie réelle : un enfant sous son parent
                parent = item.get('parent')
                if parent and parent in noeuds:
                    noeuds[parent]['children'].append(noeuds[item['id']])
                    enfants.setdefault(parent, []).append(item['id'])
                else:
                    children.append(noeuds[item['id']])
            for ident, sous in enfants.items():   # état du parent sans écraser les enfants
                etats: dict[str, int] = {}
                for enfant in sous:
                    etats[noeuds[enfant]['state']] = etats.get(noeuds[enfant]['state'], 0) + 1
                noeuds[ident]['lines'].append(
                    ('Sous-chantiers', f"{len(sous)} : " + ', '.join(
                        f"{nombre} {etat}" for etat, nombre in sorted(etats.items()))))
                objectif(ident, noeuds, enfants)
            children += [mission(r) for r in runs if r['id'] not in claimed and r['state'] != 'cancelled']
        elif key == 'qualite':
            last = max((r for r in runs if r['state'] == 'delivered'), key=lambda r: r['created_at'], default=None)
            if last is not None:
                done = [t for t in (last['tests'] or {}).get('results', []) if not t.get('tool')]
                review = last['review'] or {}
                verdict = review.get('verdict')
                analyse = bool(review.get('analysis_unverified') or (
                    last.get('base_sha') and last.get('base_sha') == last.get('head_sha')
                    and last.get('plan') and all(s.get('changes_files') is False for s in last['plan'])
                    and not review.get('agent')))
                lines += [('Tests automatisés', f"{plural(sum(t['status'] == 'passed' for t in done), 'commande réussie')} "
                           f'sur {len(done)}, dernière livraison' if done else 'Aucun lancé à la dernière livraison'),
                          ('Contrôle du résultat', 'Conclusions de l’analyse non contrôlées' if analyse else
                           {'approved': 'Approuvé', 'changes': 'Corrections demandées'}.get(verdict, 'Non réalisé'))]
            lines.append(('Validation réelle', 'Non enregistrée : elle vous revient, en utilisant le résultat.'))
        gone = [i for i in items if i['phase'] == key and i['state'] == 'retiré']
        if gone:
            lines.append(('Retiré par décision', '\n'.join(f"{i['text']} (raison : {i['history'][-1]['text']})"
                                                           for i in gone)))
        tone = PHASE_TONES[state]
        if state == 'à établir':
            origin = 'route' if key == 'developpement' else key
            waiting = [suggestion(n, p) for n, p in enumerate(proposals) if p[0] == origin and p[1] == 'ajouter']
            if key == 'qualite' and mine:
                state, tone = 'règles validées', 'none'
            elif waiting:
                state, tone = 'à confirmer', 'wait'
                lines[0] = ('Constat', f"{plural(len(waiting), 'élément proposé')} par l'analyse, pas encore validé"
                                       + 's' * (len(waiting) > 1) + '.')
                children += [] if key == 'route' else ranger(waiting)
            elif found.get(key):
                state, tone = 'détecté', 'none'
                lines[0] = ('Constat', 'Présent dans le projet, pas encore repris ici.')
            elif items:
                state = 'absent'
                lines[0] = ('Constat', 'Vos documents ont été analysés : aucun élément validé dans cette rubrique.')
            elif any(found.values()):   # names only so far: nothing proves it is missing
                state = 'non détecté'
                lines[0] = ('Constat', 'Rien trouvé d’après le nom des fichiers. Seule une analyse des documents dira si cela manque.')
        if found.get(key):
            lines.insert(1, ('Trouvé dans le projet', '\n'.join(found[key])))
        if state in NEXT:
            lines.append(('Prochaine validation', NEXT[state]))
        nodes.append({'id': key, 'label': label, 'state': state.capitalize(), 'tone': tone,
                      'lines': lines, 'runs': [], 'children': children})
    return nodes


def _place(item):
    return ', '.join(filter(None, (item['state'], item.get('parent') and 'dans ' + item['parent'],
                                   item.get('proof') and 'preuve ' + item['proof'],
                                   item.get('depends') and 'après ' + ' '.join(item['depends']))))


REFERENCE_MAX = 45000       # a larger reference would leave no room for the request and its sources
MISSION_REFERENCE_MAX = 20000   # a mission is already framed: every rule, then what its own request is about


def _concernes(items, idea, limit):
    """(ids kept, left out) when the reference is too large: rules first, then what the request is about."""
    mots = lambda t: {m for m in re.findall(r'[^\W_]{4,}|\d+', t.lower())}
    sujet, par_id = mots(idea), {i['id']: i for i in items}
    cites = set(re.findall(r'\bM\d+\b', idea))
    def poids(i):
        parente = [par_id[x] for x in (i.get('parent'), *i.get('depends', ())) if x in par_id]
        return (i['id'] in cites, i['phase'] != 'route', len(sujet & mots(i['text'])) * 2
                + max((len(sujet & mots(p['text'])) for p in parente), default=0),
                i['state'] in ('en cours', 'bloqué'), i['state'] not in FAIT)
    gardes, place = set(), limit
    for item in sorted(items, key=poids, reverse=True):
        # Never without what it depends on nor what it belongs to: half of its meaning is there.
        avec, a_voir = {}, [item['id']]
        while a_voir:
            ident = a_voir.pop()
            if ident in par_id and ident not in gardes and ident not in avec:
                avec[ident] = len(par_id[ident]['text']) + 60
                a_voir += [par_id[ident].get('parent'), *par_id[ident].get('depends', ())]
        if sum(avec.values()) <= place:
            gardes |= set(avec)
            place -= sum(avec.values())
    return gardes, [i for i in items if i['id'] not in gardes]


def as_text(items, runs, title=lambda text: text, idea='', limit=REFERENCE_MAX):
    """Compact reference for the coordinator: active elements, then the last missions."""
    lines, laisses = [], []
    actifs = [i for i in items if i['state'] != 'retiré']
    if sum(len(i['text']) + 60 for i in actifs) > limit:
        gardes, laisses = _concernes(actifs, idea, limit)
        items = [i for i in items if i['state'] == 'retiré' or i['id'] in gardes]
    for key in WRITABLE:
        found = [i for i in items if i['phase'] == key and i['state'] != 'retiré']
        if found:
            lines += [f'[{key}]', *(f'{i["id"]} ({_place(i)}) : {i["text"]}' + (
                f" [modification {i['prevu']['ou']} : {i['prevu']['text']}]" if i.get('prevu') else '') for i in found)]
    if laisses:
        faits = sum(i['state'] in FAIT for i in laisses)
        lines.append(f'[non transmis, faute de place : {len(laisses)} éléments sans rapport apparent avec la demande, dont {faits} '
                     'déjà réalisés. Avant d’ajouter un chantier, dis dans critique qu’il peut déjà exister.]')
    gone = [i for i in items if i['state'] == 'retiré'][-10:]
    if gone:
        lines += ['[retirés par décision]', *(f'{i["id"]} : {i["text"]}. Raison : {i["history"][-1]["text"]}'
                                             for i in gone)]
    if runs:
        lines += ['[dernières missions]', *(f'{title(r["title"])} : {r["state"]}, branche {r["branch"]}. '
                                            f'{r["message"][:200]}' for r in runs[:6])]
    return '\n'.join(lines) or 'Référentiel vide : à établir dans ce cadrage.'


def as_markdown(name, items, rows, framings):
    ideas = {f['id']: f['idea'] for f in framings}
    lines = [f'# Référentiel de {name}', '', 'Établi à partir des cadrages que vous avez validés.', '',
             '| Phase | État | Constat |', '|---|---|---|', *(f'| {a} | {b} | {c or "—"} |' for a, b, c in rows)]
    for key in WRITABLE:
        found = [i for i in items if i['phase'] == key and i['state'] != 'retiré']
        if found:
            lines += ['', f'## {LABELS[key]}', '', *(f'- **{i["id"]}** ({i["state"]}) {i["text"]}' + (
                f"\n  - Modification {i['prevu']['ou']} : {i['prevu']['text']}" if i.get('prevu') else '') for i in found)]
    lines += ['', '## Historique des décisions', '']
    for item in items:
        for trace in item['history']:
            idea = ' '.join(ideas.get(trace['framing'], '').split())[:80]
            lines.append(f'- {trace["at"]} UTC · {item["id"]} · {trace["action"]} : {trace["text"]} '
                         f'(demande : {idea})')
    return '\n'.join(lines) + '\n'
