"""Turns catalogue entries into decisions that bind the coordinator.

A tool offered to the coordinator is chosen, proposed or set aside; the answer is then
enforced here, not trusted: a refused tool can never be used, a tool that is absent or not
validated can only be proposed, and a chosen checker really runs during the mission.
Commands live in this file only. Nothing read on the Internet can become a command.
"""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

USE, PROPOSE, REFUSE = 'utiliser', 'proposer', 'écarter'
MAX_OFFERS = 20

# url: (name, use, technologies, module or program, arguments); only checks without network.
CHECKERS = {
    'https://docs.python.org/3/library/compileall.html': (
        'compileall', 'Vérifie que chaque fichier Python est lisible par Python', {'python'},
        'compileall', ['-q', '-x', r'[\\/](\.venv|venv|node_modules)[\\/]', '.']),
    'https://github.com/astral-sh/ruff': (
        'Ruff', 'Repère les erreurs courantes dans le code Python', {'python'}, 'ruff',
        ['check', '--no-cache', '.']),
    'https://github.com/pycqa/bandit': (
        'Bandit', 'Repère les faiblesses de sécurité du code Python', {'python'}, 'bandit',
        ['-q', '-ll', '-r', '.']),
    'https://github.com/gitleaks/gitleaks': (
        'Gitleaks', 'Repère les secrets enregistrés par erreur', None, 'gitleaks',
        ['dir', '.', '--redact', '--no-banner']),
}
BUILT_IN = 'https://docs.python.org/3/library/compileall.html'

GITHUB_LANGUAGES = {'python': 'python', 'typescript': 'typescript', 'javascript': 'javascript',
                    'c#': 'csharp', 'csharp': 'csharp', 'c++': 'cpp', 'cpp': 'cpp', 'java': 'java',
                    'kotlin': 'kotlin', 'rust': 'rust', 'go': 'go'}
SEARCH_NEEDS = {'qualite': 'topic:static-analysis', 'tests': 'topic:testing',
                'securite': 'topic:security-tools', 'documentation': 'topic:documentation-tool'}


def project_python(root):
    for name in ('.venv/Scripts/python.exe', 'venv/Scripts/python.exe', '.venv/bin/python'):
        if (Path(root) / name).is_file():
            return str(Path(root) / name)
    return shutil.which('python')


def command(url, root):
    """Trusted argv when the checker is present on this computer, else None."""
    checker = CHECKERS.get(url)
    if checker is None:
        return None
    program, args = checker[3], checker[4]
    python = project_python(root)
    if url == BUILT_IN:
        return [python, '-m', program, *args] if python else None
    local = Path(python).with_name(program + '.exe') if python else None
    found = str(local) if local and local.is_file() else shutil.which(program)
    return [found, *args] if found else None


def prepare(catalogue):
    """Register known checkers once; a decision already made is never changed."""
    for url, (name, use, *_) in CHECKERS.items():
        if catalogue.outil_par_url(url) is None:
            catalogue.ajouter(name, url, usage=use, categorie='verification')
            if url == BUILT_IN:
                catalogue.modifier(
                    catalogue.outil_par_url(url)['id'], statut='valide', licence='PSF-2.0',
                    couts='Gratuit', compatible_windows=True,
                    justification='Fourni avec Python : ni installation, ni frais, ni envoi de données.')


def offers(catalogue, project_id, root, technologies):
    """Bounded tools relevant to this project, refused ones included so they stay refused."""
    technologies = {t.lower() for t in technologies}
    linked = {t['id'] for t in catalogue.outils_projet(project_id)}
    found = []
    for tool in catalogue.lister():
        checker = CHECKERS.get(tool['url_canonique'])
        wanted = checker[2] if checker else None
        text = f'{tool["usage"] or ""} {tool["categorie"] or ""}'.lower()
        matches = ((checker is not None and (wanted is None or wanted & technologies))
                   or any(t in text.split() for t in technologies))
        # Nothing recognised yet, as in a new project: every known checker can be weighed.
        possible = checker is not None and not technologies
        if tool['id'] not in linked and not matches and not possible and tool['statut'] != 'rejete':
            continue
        argv = command(tool['url_canonique'], root)
        found.append({
            'nom': tool['nom'], 'url': tool['url_canonique'], 'usage': tool['usage'],
            'decision_utilisateur': tool['statut'], 'raison': tool['justification'],
            'licence': tool['licence'], 'couts': tool['couts'],
            'compatible_windows': tool['compatible_windows'], 'present': argv is not None,
            'utilisable': argv is not None and tool['statut'] == 'valide',
            'lie_au_projet': tool['id'] in linked, 'adapte': bool(matches)})
    found.sort(key=lambda t: (not t['utilisable'], t['decision_utilisateur'] != 'rejete',
                              not t['lie_au_projet'], t['nom'].lower()))
    return found[:MAX_OFFERS]


def settle(choices, offered):
    """Apply the catalogue rules to the coordinator's ``T1 | utiliser | raison`` lines."""
    ids, settled = {f'T{i}': t for i, t in enumerate(offered, 1)}, {}
    for line in choices:
        parts = [p.strip() for p in line.split('|', 2)]
        tool = ids.get(parts[0])
        if tool is None or len(parts) < 3 or tool['nom'] in settled:
            continue
        decision = {'ecarter': REFUSE}.get(parts[1].lower(), parts[1].lower())
        reason = parts[2]
        if tool['decision_utilisateur'] == 'rejete':
            decision, reason = REFUSE, 'Refusé dans votre catalogue. ' + (tool['raison'] or '')
        elif decision == USE and not tool['utilisable']:
            decision = PROPOSE
            reason += (' (à valider dans le catalogue)' if tool['present'] else ' (absent de ce poste)')
        elif decision not in (USE, PROPOSE, REFUSE):
            continue
        settled[tool['nom']] = f'{tool["nom"]} | {decision} | {reason.strip()}'
    for tool in offered:
        # Silence is not a decision: a tool the user validated runs unless set aside with a reason.
        if tool['utilisable'] and tool['adapte'] and tool['nom'] not in settled:
            settled[tool['nom']] = f'{tool["nom"]} | {USE} | Validé dans votre catalogue, appliqué par défaut.'
    return list(settled.values())


def mission_tools(payload, catalogue, root):
    """What a confirmed framing makes the mission run, and what it must never add."""
    tools = {t['nom']: t for t in catalogue.lister()}
    checks = []
    for line in payload.get('tools', []):
        name, decision, _ = (p.strip() for p in line.split('|', 2))
        tool = tools.get(name)
        # Checked again: the user may have changed the catalogue since the framing.
        if decision == USE and tool and tool['statut'] == 'valide':
            argv = command(tool['url_canonique'], root)
            if argv:
                checks.append({'name': name, 'argv': argv})
    return {'checks': checks, 'choices': payload.get('tools', []),
            'forbidden': sorted(t['nom'].split('/')[-1] for t in tools.values() if t['statut'] == 'rejete')}


def searches(technologies):
    """Public GitHub queries: general technical words only, never anything from the project."""
    low = [t.lower() for t in technologies]
    languages = list(dict.fromkeys(GITHUB_LANGUAGES[t] for t in low if t in GITHUB_LANGUAGES))[:2]
    queries = {f'{need} {lang}': f'{topic} language:{lang}'
               for lang in languages for need, topic in SEARCH_NEEDS.items()}
    if 'unreal' in low:
        queries['unreal'] = 'topic:unreal-engine topic:plugin'
    return queries or {need: topic for need, topic in SEARCH_NEEDS.items()}


def assess(measures, alerts, errors, now=None):
    """Notes for what is measured; anything else stays unknown and says so."""
    now = now or datetime.now(timezone.utc)
    licence = measures.get('licence')
    notes = {'licence': (None, 'Licence non identifiée')}
    if licence and licence != 'NOASSERTION':
        open_ones = {'MIT', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'ISC', '0BSD', 'Unlicense',
                     'Zlib', 'PSF-2.0'}
        notes['licence'] = ((5, f'{licence}, réutilisation libre') if licence in open_ones
                            else (2, f'{licence}, conditions à vérifier'))
    pushed = measures.get('activite')
    if measures.get('archive'):
        notes['maintenance'] = (1, 'Projet archivé')
    elif pushed:
        days = (now - datetime.fromisoformat(pushed.replace('Z', '+00:00'))).days
        notes['maintenance'] = (5 if days <= 90 else 3 if days <= 365 else 1,
                                f'Dernière activité il y a {max(days, 0)} jours')
    else:
        notes['maintenance'] = (None, 'Activité inconnue')
    unread = any('security-advisories' in str(e.get('source')) for e in errors)
    notes['securite'] = (None, 'Avis de sécurité non lus' if unread else
                         f'{len(alerts)} avis de sécurité publié(s) ; une absence ne prouve rien')
    notes['cout'] = (None, 'Code public ; services payants éventuels à vérifier')
    notes['compatibilite'] = (None, 'Compatibilité Windows à vérifier')
    return {k: {'note': n, 'justification': j} for k, (n, j) in notes.items()}

