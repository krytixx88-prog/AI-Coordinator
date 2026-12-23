"""One method for every project: seven phases, one reference that evolves by approval only.

The reference is not stored apart: it is replayed from the framings the user approved, so
each element keeps its origin, its date and its reason. An element is finished only when a
delivered and controlled mission proves it.
"""
from __future__ import annotations

PHASES = (('vision', 'Vision'), ('exigences', 'Cahier des charges'), ('architecture', 'Architecture'),
          ('route', 'Feuille de route'), ('developpement', 'Développement'), ('qualite', 'Contrôle qualité'),
          ('livraison', 'Livraison'))
WRITABLE = ('vision', 'exigences', 'architecture', 'route', 'qualite', 'livraison')
ACTIONS = ('ajouter', 'modifier', 'retirer', 'terminer')
LABELS = dict(PHASES)
MAX_CHANGES = 40
HERE = 'ici'               # added and delivered by the same mission

RULES = """
project_method is the project's lasting reference: seven phases (vision, exigences, architecture,
route = roadmap, developpement, qualite = quality rules, livraison = delivery criteria). Active
elements were approved by the user: respect them. If the request contradicts one, say so and
propose the change, never drop it silently.
method: the changes this request makes to that reference, one line each, exactly
"phase | action | target | text". phase: vision, exigences, architecture, route, qualite or
livraison. action: ajouter (target "-", or "ici" when the lots of this framing fully deliver it), modifier or retirer (target = element id such as M4,
text = new wording or reason), terminer (target = id, text = the proof this mission will give).
Give the reason inside the text of every decision. Use terminer only for what the lots of this
framing really complete; the application confirms it after a controlled delivery.
In route, write one line per step. A step or criterion that this mission does not deliver stays "-".
Be proportionate: a small correction changes nothing, return an empty list; a small project needs
about 5 to 10 short elements in total, a complex one at most 25. Refer to an existing document
instead of copying it. If the reference is empty, establish it in this framing: for an existing
project, from the documents and code you actually read, without inventing intentions; for a new
or empty project, propose the vision, the requirements, an architecture (folders, technologies,
tooling, each with its reason), the roadmap steps, the quality rules and the delivery criteria.
Choose what fits this project and the user's computer, prefer simple and free solutions, and do
not impose Git, GitHub, a framework or a document the project does not need. In a new project the
first lot creates only the minimal structure and something that runs, with its automatic tests;
in Python use the standard unittest module unless another tool is already in place."""


def _state(result, before='ouvert'):
    return {'prouvé': 'terminé', 'à vérifier': 'à vérifier'}.get(result, before)


def reference(framings, outcome=lambda framing_id: None):
    """Replay approved framings. ``outcome``: 'prouvé', 'à vérifier' or None for one framing."""
    items = {}
    approved = [f for f in framings if f['decision'] == 'approved']
    for framing in sorted(approved, key=lambda f: f['decided_at']):
        for line in framing['payload'].get('method', []):
            phase, action, target, text = (p.strip() for p in line.split('|', 3))
            trace = {'action': action, 'text': text, 'framing': framing['id'], 'at': framing['decided_at']}
            item = items.get(target)
            if action == 'ajouter' or item is None:
                if action in ('ajouter', 'modifier'):
                    key = f'M{len(items) + 1}'
                    items[key] = {'id': key, 'phase': phase, 'text': text, 'history': [trace],
                                  'state': _state(outcome(framing['id'])) if target == HERE else 'ouvert'}
                continue
            if item['state'] == 'retiré':
                continue  # a removed element comes back only by being added again
            item['history'].append(trace)
            if action == 'modifier':
                item.update(text=text, state='ouvert')
            elif action == 'retirer':
                item['state'] = 'retiré'
            else:
                item['state'] = _state(outcome(framing['id']), item['state'])
    return list(items.values())


def settle(lines, items):
    """Keep only changes that mean something here; the others are returned to be said."""
    known = {i['id']: i for i in items if i['state'] != 'retiré'}
    kept, refused, used = [], [], set()
    for line in lines:
        parts = [' '.join(p.split()) for p in line.split('|', 3)]
        if len(parts) == 4:
            parts[1] = parts[1].lower()
            parts[0] = parts[0].lower()
            phase, action, target, text = parts
            valid = phase in WRITABLE and action in ACTIONS and text and len(kept) < MAX_CHANGES
            if valid and action == 'ajouter':
                kept.append(f'{phase} | ajouter | {HERE if target.lower() == HERE else "-"} | {text}')
                continue
            if valid and target in known and target not in used:
                used.add(target)
                kept.append(f'{known[target]["phase"]} | {action} | {target} | {text}')
                continue
        refused.append(line)
    return kept, refused


def describe(lines, items):
    """The same changes in plain words, with what they replace."""
    known = {i['id']: i for i in items}
    words = []
    for line in lines:
        phase, action, target, text = (p.strip() for p in line.split('|', 3))
        old = known.get(target, {}).get('text', '')
        words.append({'ajouter': f'{LABELS[phase]} : {text}' + (
                          ' (réalisé par cette mission, si le contrôle le prouve)' if target == HERE else ''),
                      'modifier': f'{LABELS[phase]}, modifié : {text} (avant : {old})',
                      'retirer': f'{LABELS[phase]}, retiré : {old} (raison : {text})',
                      'terminer': f'{LABELS[phase]}, terminé si la mission le prouve : {old}'}[action])
    return words


def phases(items, runs, proven):
    """[(label, state, proof)] measured from the reference and the missions, never declared."""
    live = [i for i in items if i['state'] != 'retiré']
    of = lambda phase: [i for i in live if i['phase'] == phase]
    delivered = [r for r in runs if r['state'] == 'delivered']
    rows = []
    for key in ('vision', 'exigences', 'architecture', 'route'):
        found = of(key)
        rows.append((LABELS[key], 'établie' if found else 'à établir',
                     f'{len(found)} élément(s) validé(s)' if found else ''))
    steps = of('route')
    done = sum(i['state'] == 'terminé' for i in steps)
    complete = bool(steps) and done == len(steps)
    rows.append((LABELS['developpement'], 'établie' if complete else 'en cours' if delivered or done else 'à établir',
                 f'{done} étape(s) terminée(s) sur {len(steps)}, {len(delivered)} mission(s) livrée(s)'
                 if steps or delivered else ''))
    last = max(delivered, key=lambda r: r['created_at'], default=None)
    quality = last is not None and proven(last) == 'prouvé'
    rows.append((LABELS['qualite'], 'établie' if quality else 'en cours' if last else 'à établir',
                 '' if last is None else 'Dernière livraison testée et contrôlée' if quality
                 else 'Dernière livraison à vérifier'))
    criteria = of('livraison')
    met = sum(i['state'] == 'terminé' for i in criteria)
    ready = bool(criteria) and met == len(criteria) and complete and quality
    rows.append((LABELS['livraison'], 'établie' if ready else 'en cours' if criteria else 'à établir',
                 f'{met} critère(s) prouvé(s) sur {len(criteria)}' if criteria else ''))
    return rows


def as_text(items, runs, title=lambda text: text):
    """Compact reference for the coordinator: active elements, then the last missions."""
    lines = []
    for key in WRITABLE:
        found = [i for i in items if i['phase'] == key and i['state'] != 'retiré']
        if found:
            lines += [f'[{key}]', *(f'{i["id"]} ({i["state"]}) : {i["text"]}' for i in found)]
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
            lines += ['', f'## {LABELS[key]}', '', *(f'- **{i["id"]}** ({i["state"]}) {i["text"]}' for i in found)]
    lines += ['', '## Historique des décisions', '']
    for item in items:
        for trace in item['history']:
            idea = ' '.join(ideas.get(trace['framing'], '').split())[:80]
            lines.append(f'- {trace["at"]} UTC · {item["id"]} · {trace["action"]} : {trace["text"]} '
                         f'(demande : {idea})')
    return '\n'.join(lines) + '\n'
