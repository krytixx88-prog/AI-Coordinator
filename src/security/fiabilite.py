"""Is the delivery report true? Its claims against recorded facts, on this PC, without any AI.

Used by the final control of ``orchestrator``: nothing here decides, runs or stores anything."""
from __future__ import annotations

import re

CONFIRMED, CHECK, CRITICAL = 'confirme', 'a_voir', 'critique'
INCOMPLETE = 'Vérification incomplète.'
UNSETTLED = re.compile(r'désaccord|contradiction|non réglé|sans correction|à trancher', re.I)
UNTOUCHED = re.compile(r"aucun fichier (.{0,300}?)n['’](?:a été|est)\s+(?:touché|modifié)", re.I | re.S)
RAN_TESTS = re.compile(r"\bj['’]ai (?:bien )?(?:lancé|relancé|exécuté)[^.\n]{0,60}\btests?\b", re.I)
PLACE = re.compile(r'[\w.\-]+(?:/[\w.\-]*)+|[\w\-]+\.\w{1,5}\b')
CITED = re.compile(r'([\w./\-]*[\w\-]+\.\w{1,5}):\d+')


def unsettled(text):
    """What an agent says it saw and did not settle: the list under its own heading."""
    found, inside = [], False
    for line in text.splitlines():
        item = re.match(r'(?:\d+\.|[-*])\s+(.+)', line)
        if re.match(r'#+ |\*\*', line):
            inside = bool(UNSETTLED.search(line))
        elif inside and item:
            found.append(item.group(1).replace('**', '').strip())
    return found


def examine(run, steps, calls, files, tracked, *, problems=(), objections=(), accepted=(), reserves=(), tip='', idle=0.0,
            incomplete=()):
    """[(level, claim, proof)] : ``problems`` and ``reserves`` come from the existing final control.

    ``objections``: opinions of the control that the user may accept; ``accepted``: those they did, for this very version.
    ``incomplete``: verifications stopped by the time limit, neither a defect nor a success: locked whatever is accepted.
    """
    points, review, tests = [], run['review'] or {}, run['tests'] or {}
    add = lambda level, claim, proof: points.append({'niveau': level, 'constat': claim, 'preuve': proof})
    head = run['head_sha']
    if head == run['base_sha']:
        return points

    # The version that was checked is the version delivered.
    if tip and tip != head:
        add(CRITICAL, 'La branche livrée a changé depuis le contrôle.', f'Contrôlée : {head[:8]} ; trouvée : {tip[:8]}.')
    for part, name in ((tests, 'tests'), (review, 'contrôle')):
        if part and part.get('commit') != head:
            add(CRITICAL, f'Le {name} porte sur une autre version que celle livrée.' if part is review else
                'Les tests portent sur une autre version que celle livrée.', f'{str(part.get("commit"))[:8]} au lieu de {head[:8]}.')
    if not review:
        add(CRITICAL, 'Aucun contrôle du résultat n’est enregistré.', 'Étape de contrôle sans résultat.')
    for text in problems:
        add(CRITICAL, 'Défaut non résolu.', text)
    for text in incomplete:
        add(CRITICAL, INCOMPLETE, text)
    for text in objections:
        if text in accepted:
            add(CHECK, 'Réserve du contrôle, acceptée par vous.', text)
        else:
            add(CRITICAL, 'Réserve du contrôle, en attente de votre accord.', text)
            points[-1]['accord'] = True

    results = [r for r in tests.get('results', []) if not r.get('tool')]
    if not results:
        add(CHECK, 'Aucun test du projet n’a vérifié ce résultat.', 'Aucune commande de tests lancée.')
    elif not problems and not incomplete and not reserves and all(r['status'] == 'passed' for r in results):
        add(CONFIRMED, 'Les tests réussissent sur la version livrée.', f'{len(results)} commande(s) lancée(s) par l’application.')
    for text in reserves:
        add(CHECK, 'Un échec existait déjà avant la mission.', text)
    for r in results:
        for key, said in (('deja_avant', 'Échouaient déjà avant la mission'), ('instables', 'Résultat instable')):
            if r.get(key):
                add(CHECK, f'{said} : {len(r[key])} test(s).', ', '.join(r[key][:5]))
    was = {r['command']: r for r in run['baseline'] or []}
    healed = [r for r in results if r['status'] == 'passed' and was.get(r['command'], {}).get('status') == 'failed']
    if healed:
        add(CHECK, 'Des tests échouaient avant la mission et réussissent après.',
            'Si la mission ne touche pas leur code, ils sont instables : leur succès ne prouve rien de plus.')

    # What the agents say they changed, or left alone, against the difference itself.
    said = {f for s in steps for f in (s['detail'] or {}).get('files', [])}
    missing = sorted(set(files) - said) if said and not any(s['kind'] == 'correction' and s['state'] == 'completed' for s in steps) else []
    if missing:
        add(CHECK, 'Des fichiers modifiés n’apparaissent dans aucune étape.', ', '.join(missing[:8]))
    elif said:
        add(CONFIRMED, 'La liste des fichiers modifiés correspond aux différences.', f'{len(files)} fichier(s).')
    texts = [(s['title'], (s['detail'] or {}).get('text', ''), (s['detail'] or {}).get('files', files)) for s in steps
             if s['kind'] in ('development', 'correction', 'analysis')] + [('Contrôle', review.get('summary', ''), files)]
    for title, text, own in texts:
        for claim in UNTOUCHED.findall(text):
            wrong = [f for f in own for p in PLACE.findall(claim) if f == p or (p.endswith('/') and f.startswith(p))]
            if wrong:
                add(CRITICAL, f'« {title} » dit ne pas avoir touché des fichiers qui sont modifiés.', ', '.join(wrong[:5]))
        if title != 'Contrôle' and RAN_TESTS.search(text):
            add(CHECK, f'« {title} » dit avoir lancé des tests.', 'Les agents n’ont pas de terminal : seuls les tests de l’application comptent.')
        for item in unsettled(text):
            add(CHECK, f'Signalé par « {title} » sans être réglé.', item)
        if re.search(r'\[… \d+ caractères non repris\]', text) or len(text) == 20000:
            add(CHECK, f'Le compte rendu de « {title} » est incomplet.', 'Texte plus long que la limite conservée.')

    criteria = review.get('criteria', [])
    open_ = [c for c in criteria if c['status'] in ('unverified', 'contradictory')]
    for c in open_:
        add(CHECK, 'Critère non vérifié.', c['criterion'])
    if any('tronqu' in c['evidence'].lower() for c in criteria) or 'tronqu' in review.get('summary', '').lower():
        add(CHECK, 'Le contrôle n’a pas reçu toutes les données.', 'Il signale lui-même un texte tronqué.')
    names = set(tracked)
    lost = sorted({p for c in criteria if c['status'] == 'met' for p in CITED.findall(c['evidence'])
                   if p not in names and not any(n.endswith('/' + p.lstrip('./')) for n in names)})
    if lost:
        add(CHECK, 'Le contrôle cite comme preuve des fichiers absents de la version livrée.', ', '.join(lost[:5]))
    met = sum(c['status'] == 'met' for c in criteria)
    if met and not lost:
        add(CONFIRMED, f'{met} critère(s) sur {len(criteria)} atteints, avec des preuves qui existent.', 'Fichiers cités retrouvés.')
    if review.get('avant_reunion'):
        add(CHECK, 'Le contrôle a lu le travail avant sa réunion avec les changements récents du projet.',
            f'Version relue : {review["avant_reunion"][:8]}. Les tests, eux, portent sur la version réunie.')
    if review and not review.get('independent'):
        add(CHECK, 'Le contrôle n’est pas indépendant.', 'Une autre version de la même IA.' if review.get('other_model')
            else 'La même IA a réalisé et contrôlé le travail.')
    elif review:
        add(CONFIRMED, 'Le contrôle vient d’une autre IA que la réalisation.', review.get('agent', ''))

    made = {s['id'] for s in steps if s['agent'] not in ('', 'local') and s['state'] == 'completed' and s['kind'] != 'framing'
            and 'avec' not in (s['detail'] or {})}
    if made - {c['step_id'] for c in calls if c['outcome'] == 'ok'}:
        add(CHECK, 'Des appels à une IA manquent dans la comptabilité.', 'Étape réalisée sans appel enregistré.')
    elif calls:
        blind = [c for c in calls if c['tokens_out'] is None or c.get('tokens_in') is None]
        add(CHECK if blind else CONFIRMED, 'La consommation annoncée est partielle.' if blind else 'Chaque appel fait pendant la mission est compté.',
            f'{len(blind)} appel(s) sur {len(calls)} sans tous leurs jetons.' if blind else f'{len(calls)} appel(s), sans celui du cadrage.')
    if idle > 60:
        add(CHECK, 'Une partie du temps de travail n’appartient à aucune étape.', f'{idle:.0f} s.')
    return points


def critical(points):
    return [f'{p["constat"]} {p["preuve"]}' for p in points if p['niveau'] == CRITICAL]


def to_accept(points):
    """What only waits for the user's agreement."""
    return [p['preuve'] for p in points if p.get('accord')]


def locked(points):
    """What no agreement can lift: another version, failing tests, a danger, a report contradicted by facts."""
    return critical([p for p in points if not p.get('accord')])


def summary(points):
    """One argued sentence, never a score."""
    if not points:
        return ''
    waiting = len(to_accept(points))
    if waiting and not locked(points):
        return (f'{waiting} réserves du contrôle attendent votre accord : « Intégrer au projet » vous les présentera avant d’agir.'
                if waiting > 1 else
                'Une réserve du contrôle attend votre accord : « Intégrer au projet » vous la présentera avant d’agir.')
    bad, look, sure = (sum(p['niveau'] == level for p in points) for level in (CRITICAL, CHECK, CONFIRMED))
    cut = sum(p['constat'] == INCOMPLETE for p in points)
    if cut and cut == bad:
        return ('Vérification incomplète : elle a été arrêtée avant la fin, sans défaut démontré. L’intégration est bloquée '
                'jusqu’à ce qu’elle aille au bout.')
    bad -= cut      # said apart in the list, never counted as a defect
    if bad:
        return (f'Rapport non fiable en l’état : {bad} défaut{"s" * (bad > 1)} critique{"s" * (bad > 1)}. L’intégration est bloquée '
                'jusqu’à correction.')
    if look:
        return (f'Aucune contradiction critique. {sure} vérification{"s" * (sure > 1)} confirmée{"s" * (sure > 1)} par des faits, '
                f'{look} point{"s" * (look > 1)} à lire avant d’intégrer.')
    return 'Chaque affirmation contrôlable du rapport est confirmée par un fait enregistré.'
