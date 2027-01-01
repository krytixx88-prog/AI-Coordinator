"""Turns catalogue entries into decisions that bind the coordinator.

A tool offered to the coordinator is chosen, proposed or set aside; the answer is then
enforced here, not trusted: a refused tool can never be used, a tool that is absent or not
validated can only be proposed, and a chosen checker really runs during the mission.
Commands live in this file only. Nothing read on the Internet can become a command.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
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
# What the end of each checker's report counts; unread when the wording is unknown.
COUNTS = {
    'https://github.com/astral-sh/ruff': r'Found (\d+) error',
    'https://github.com/pycqa/bandit': r'Medium: (\d+)\s+High: (\d+)',
    'https://github.com/gitleaks/gitleaks': r'leaks found: (\d+)'}
# Official packages only, always installed apart from the project and after the user's agreement.
INSTALLERS = {
    'https://github.com/astral-sh/ruff': ('pip', 'ruff'),
    'https://github.com/pycqa/bandit': ('pip', 'bandit'),
    'https://github.com/gitleaks/gitleaks': ('winget', 'winget install --id Gitleaks.Gitleaks --source winget')}
# Tools that already do a checker's work, by the name found in the project's own files.
SAME_ROLE = {'https://github.com/astral-sh/ruff': ('flake8', 'pylint'),
             'https://github.com/gitleaks/gitleaks': ('trufflehog', 'detect-secrets')}
_AGENTS = 'Sert à faire travailler des IA : AI Coordinator s’en charge déjà.'
# url: (for AI Coordinator itself or for projects, what it would bring)
PROFILES = {
    'https://github.com/openhands/openhands': ('interne', _AGENTS),
    'https://github.com/langchain-ai/langgraph': ('interne', _AGENTS),
    'https://github.com/crewaiinc/crewai': ('interne', _AGENTS),
    'https://github.com/berriai/litellm': ('interne', 'Répartit des appels vers des API payantes, que AI Coordinator n’utilise pas.'),
    'https://github.com/ollama/ollama': ('interne', 'Fait tourner des IA sur ce PC : se règle dans Agents IA.'),
    'https://github.com/semgrep/semgrep': ('projet', 'Repère des défauts et des failles dans de nombreux langages.'),
    'https://github.com/features/actions': ('projet', 'Lance les tests sur GitHub à chaque envoi.')}
# Installed and allowed is not used: only the project's own files or a mission that ran it prove use.
ACTIONS = 'https://github.com/features/actions'
_TESTS = re.compile(r'\b(pytest|unittest|tox|nox|ctest|jest|vitest|(?:npm|pnpm|yarn|dotnet|cargo|go|mvn|gradlew?)\s+(?:run\s+)?test|automation runtests?)\b')
_TEST_FILE = re.compile(r'(?i)(^|/)(test_[^/]*\.py|[^/]*_test\.(py|go)|[^/]*\.(test|spec)\.[jt]sx?|[^/]*tests?\.(cs|java|kt|cpp))$')
USED, READY, FIT, STUDY, USELESS = 'déjà exploité', 'prêt à servir', 'pertinent', 'à évaluer', 'non nécessaire'
RUFF = 'https://github.com/astral-sh/ruff'
GITLEAKS = 'https://github.com/gitleaks/gitleaks'
# Without rules of its own, a project is only told about probable errors, never about style.
RUFF_ERRORS = ['--select', 'E9,F']
KINDS = {'F401': 'import inutile', 'F841': 'variable inutile', 'F821': 'nom peut-être inexistant',
         'F811': 'définition écrasée par une autre', 'F541': 'texte à trous sans trou', 'F632': 'comparaison douteuse'}
SERIOUS = ('F821', 'F811', 'F632', 'E9', 'F7')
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


def tools_folder():
    return Path(os.environ.get('AI_COORDINATOR_OUTILS', str(Path.home() / '.ai-coordinator' / 'outils')))


def on_path(program):
    """Where Windows finds this program now. An open application keeps the path it was started with: a program
    installed since, by winget for example, is only named in the path Windows records."""
    found = shutil.which(program)
    if found or os.name != 'nt':
        return found
    import winreg

    folders = []
    for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'), (winreg.HKEY_CURRENT_USER, 'Environment')):
        try:
            with winreg.OpenKey(hive, key) as opened:
                folders.append(os.path.expandvars(winreg.QueryValueEx(opened, 'Path')[0]))
        except OSError:
            continue
    return shutil.which(program, path=os.pathsep.join(folders)) if folders else None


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
    own = tools_folder() / program / 'Scripts' / (program + '.exe')
    found = (str(local) if local and local.is_file() else str(own) if own.is_file() else on_path(program))
    if found and url == RUFF and not _own_ruff_rules(root):
        args = [*args[:-1], *RUFF_ERRORS, args[-1]]
    return [found, *args] if found else None


def checker_url(argv):
    """Recognise a known checker even if absent, invoked by path or with Python -m."""
    if not argv:
        return None
    name = str(argv[0]).replace('\\', '/').rsplit('/', 1)[-1].lower()
    name = re.sub(r'\.(exe|com|bat|cmd|ps1)$', '', name)
    if re.fullmatch(r'python[0-9.]*|py', name) and '-m' in argv:
        at = argv.index('-m') + 1
        name = argv[at].lower() if at < len(argv) else ''
    return next((u for u, c in CHECKERS.items() if c[3] == name), None)


def asked(argv, root):
    """(command, catalogue address) of a check asked by an agent: a catalogue tool is the one ``command`` would run, wherever it is.

    Named alone or through Python, it is not always known to Windows: the application installs its own apart."""
    at = 3 if len(argv) > 3 and Path(argv[0]).stem.lower() == 'python' and argv[1] == '-m' else 1
    name = argv[2] if at == 3 else Path(argv[0]).name.removesuffix('.exe')
    url = next((u for u, c in CHECKERS.items() if u != BUILT_IN and c[3] == name), None)
    ready = command(url, root) if url else None
    if not ready:
        return list(argv), None
    words = list(argv[at:])
    if url == RUFF and words[:1] == ['check'] and not _own_ruff_rules(root) and not any(w.startswith('--select') for w in words):
        words[1:1] = RUFF_ERRORS
    return [ready[0], *words], url


def _own_ruff_rules(root):
    if any((Path(root) / n).is_file() for n in ('ruff.toml', '.ruff.toml')):
        return True
    try:
        return '[tool.ruff' in (Path(root) / 'pyproject.toml').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False


def trial_command(url, root):
    """The same check for a trial, with its findings grouped by kind when the tool can do it."""
    argv = command(url, root)
    if argv and url == GITLEAKS:
        return [*argv, '--verbose', '--no-color']      # says where; the secret itself stays hidden by --redact
    return [*argv[:-1], '--statistics', argv[-1]] if argv and url == RUFF else argv


def kinds(url, output):
    """[(count, code, words)] of a trial, probable failures first; empty when the report does not say."""
    if url == RUFF:
        rows = [(int(n), code, KINDS.get(code, name)) for n, code, name in re.findall(r'(?m)^\s*(\d+)\s+([A-Z]+\d+)\s+\[.\]\s+(\S+)', output)]
    elif url == GITLEAKS:
        rows = [(1, 'SECRET', f'secret possible dans {f}, ligne {n}') for f, n in re.findall(r'(?m)^File:\s+(.+?)\s*\nLine:\s+(\d+)', output)]
    else:
        seen = re.findall(r'Issue: \[(\w+):([\w-]+)\]', output)
        rows = [(seen.count(pair), pair[0], pair[1].replace('_', ' ')) for pair in dict.fromkeys(seen)]
    return sorted(rows, key=lambda r: (not r[1].startswith(SERIOUS), -r[0]))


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


def _run(argv, timeout=600):
    done = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if done.returncode:
        raise RuntimeError((done.stderr or done.stdout).strip()[-400:] or 'Commande refusée.')
    return done.stdout.strip()


def install(url, root):
    """Put an official Python package in its own folder; the project and its environment stay untouched."""
    kind, package = INSTALLERS[url]
    python, folder = project_python(root), tools_folder() / CHECKERS[url][3]
    if kind != 'pip':
        raise ValueError('Cet outil a son propre installateur.')
    if python is None:
        raise RuntimeError('Python est introuvable sur ce PC : il est nécessaire pour cet outil.')
    if not (folder / 'Scripts' / 'python.exe').is_file():
        _run([python, '-m', 'venv', str(folder)])
    _run([str(folder / 'Scripts' / 'python.exe'), '-m', 'pip', 'install', '--upgrade', '--no-input',
          '--disable-pip-version-check', package])
    return version(url, root)


def version(url, root):
    argv = command(url, root)
    if argv is None or url == BUILT_IN:
        return None
    found = re.search(r'\d+(?:\.\d+)+', _run([argv[0], 'version' if CHECKERS[url][3] == 'gitleaks' else '--version'], 60))
    return found.group(0) if found else None


def findings(url, output):
    """Number of problems a checker reports, None when it cannot be read."""
    found = re.findall(COUNTS.get(url, r'(?!)'), output)
    return sum(int(n) for n in ((found[-1],) if isinstance(found[-1], str) else found[0])) if found else None


def named_in(root):
    """Where the project itself names tools: its dependencies, settings and automations only."""
    root, texts = Path(root), {}
    files = [root / n for n in ('pyproject.toml', 'setup.cfg', 'package.json', '.pre-commit-config.yaml', 'tox.ini')]
    files += [*sorted(root.glob('requirements*.txt'))[:5], *sorted((root / '.github' / 'workflows').glob('*.y*ml'))[:10]]
    for path in files:
        try:
            texts[path.relative_to(root).as_posix()] = path.read_text(encoding='utf-8', errors='replace')[:200_000].lower()
        except OSError:
            continue
    return texts


def automation(root, texts):
    """(status, reason) of GitHub Actions here, read in the project itself: its automations, its tests, where it is kept. No mission, no AI."""
    from reflection import git

    flows = {f: text for f, text in texts.items() if f.startswith('.github/workflows')}
    testing = [f for f, text in flows.items() if _TESTS.search(text)]
    if testing:
        often = 'à chaque envoi' if any('push' in flows[f] or 'pull_request' in flows[f] for f in testing) else 'à la demande ou à heure fixe'
        return USED, f'Le projet l’utilise déjà : ses tests sont lancés sur GitHub {often} ({", ".join(testing)}).'
    if not (Path(root) / '.git').exists():
        return USELESS, 'Le projet n’est pas relié à GitHub : cet outil ne peut pas y servir.'
    try:
        remotes = git(root, 'remote', '-v')
        tests = sum(bool(_TEST_FILE.search(f)) for f in git(root, '-c', 'core.quotePath=false', 'ls-files').splitlines())
    except (ValueError, OSError):
        return STUDY, 'Le contenu du projet n’a pas pu être lu : aucune conclusion.'
    if flows:
        return USED, f'Le projet l’utilise déjà ({", ".join(flows)}), mais aucun lancement de tests n’y est reconnu.'
    if 'github.com' not in remotes.lower():
        return USELESS, 'Le projet n’est pas relié à GitHub : cet outil ne peut pas y servir.'
    if not tests:
        return USELESS, 'Aucun fichier de test reconnu dans le projet : il n’aurait rien à lancer aujourd’hui.'
    return FIT, (f'Facultatif. Le projet est sur GitHub et contient {tests} fichier{"s" * (tests > 1)} de test, mais aucune automatisation. '
                 'Vos missions lancent déjà les tests sur ce PC ; GitHub Actions les relancerait en plus à chaque envoi, sur une machine neuve. '
                 'Gratuit pour un dépôt public ; la durée gratuite est limitée pour un dépôt privé.')


def trial_established(trial):
    """Old status/count alone is not evidence that the trial finished."""
    return (isinstance(trial, dict) and trial.get("proof") is True
            and trial.get("status") in ("passed", "failed")
            and type(trial.get("findings")) is int and trial["findings"] >= 0)


def guide(tool, trial, notes, root=None):
    """Repères d'évaluation sans preuve inventée : ce qui est lu, ce qui est inconnu, pourquoi pas d'essai, quel test borné faire.

    Un avis documentaire (faits publics, fiche) n'est jamais une preuve ; seule ``trial_established`` en est une."""
    url, notes = tool['url'], notes or {}
    proof = trial_established(trial)
    windows = tool.get('compatible_windows')
    risk = (notes.get('securite') or {}).get('justification')
    lic = tool.get('licence') or (notes.get('licence') or {}).get('justification')
    cost = tool.get('couts') or (notes.get('cout') or {}).get('justification')
    if proof:
        why, advice = None, None
    elif url not in CHECKERS:
        why = 'Aucun adaptateur d’essai ne connaît cet outil : AI Coordinator ne peut pas le lancer seul sur une copie.'
    elif root is not None and command(url, root) is None:
        why = 'L’outil est connu mais absent de ce poste : il doit d’abord être installé pour être essayé.'
    elif trial:
        why = 'Un essai a eu lieu mais n’a pas donné de résultat exploitable : ' + (trial.get('raison') or 'cause inconnue') + '.'
    else:
        why = 'Aucun essai n’a encore été lancé sur une copie du projet.'
    if why and url not in CHECKERS:
        advice = 'Prochaine action du coordinateur : étudier un raccordement et un essai en lecture seule. Pas d’installation ni d’adoption sans autorisation.'
    elif why:
        advice = 'Réévaluer après résolution du prérequis, sans installation implicite.'
    return {
        'preuve': 'essai réel sur copie' if proof else 'avis documentaire, aucune preuve',
        'pertinence': 'essai terminé ; bénéfice à interpréter' if proof else 'inconnue : non démontrée',
        'compatibilite': 'Windows : oui' if windows else 'Windows : non' if windows is not None else 'Windows : inconnu',
        'cout': cost or 'inconnu (non lu)', 'licence': lic or 'inconnue (non lue)',
        'risque': risk or 'inconnu (sécurité non lue)', 'impossibilite': why, 'conseil': advice}


def fit(tool, technologies, texts, trial=None, runs=None, root=None):
    """(status, reason) of a tool for this project, from local facts only; ``runs``: missions that really ran it here."""
    url, technologies = tool['url'], {t.lower() for t in technologies}
    if url == ACTIONS and root is not None:
        return automation(root, texts)
    checker, profile = CHECKERS.get(url), PROFILES.get(url)
    word = lambda name: next((f for f, text in texts.items() if re.search(rf'(?<![\w-]){re.escape(name)}(?![\w-])', text)), None)
    if url.endswith('/features/actions'):
        place = next((f for f in texts if f.startswith('.github/workflows')), None)
    else:
        place = word(tool['nom'].split('/')[-1].lower())
    if place:
        return USED, f'Le projet l’utilise déjà ({place}).'
    if checker:
        wanted = checker[2]
        if wanted and technologies and not wanted & technologies:
            return USELESS, f'Ne concerne que {", ".join(sorted(wanted)).capitalize()}, absent de ce projet.'
        other = next((n for n in SAME_ROLE.get(url, ()) if word(n)), None)
        if other:
            return STUDY, f'{other} remplit déjà ce rôle dans le projet.'
        if tool['utilisable'] and runs:
            when = datetime.fromtimestamp(runs['at']).strftime('%d/%m/%Y')
            return USED, f'{checker[1]}. Lancé par {runs["missions"]} mission{"s" * (runs["missions"] > 1)} sur ce projet, la dernière le {when}.'
        if tool['utilisable']:
            return READY, checker[1] + '. Autorisé et installé, mais aucune mission ne l’a encore lancé sur ce projet.'
        if trial_established(trial):
            return FIT, f'{checker[1]}. Essai sur ce projet : {trial["findings"]} point(s) signalé(s) en {trial["duration_s"]:.0f} s.'
        return FIT, checker[1] + '. Le projet contient des fichiers qu’il sait contrôler.' if wanted else \
            checker[1] + '. Utile à tout projet partagé ou publié.'
    if profile and profile[0] == 'interne':
        return USELESS, profile[1] + ' Aucune trace dans les dépendances du projet.'
    return STUDY, (profile[1] if profile else 'Découvert par la recherche.') + ' Son intérêt pour ce projet reste à établir.'


def offers(catalogue, project_id, root, technologies, every=False):
    """Bounded tools relevant to this project, refused ones included so they stay refused."""
    technologies = {t.lower() for t in technologies}
    found = []
    for tool in catalogue.decisions(project_id):
        linked = bool(tool['projet_lie'])
        checker = CHECKERS.get(tool['url_canonique'])
        wanted = checker[2] if checker else None
        text = f'{tool["usage"] or ""} {tool["categorie"] or ""}'.lower()
        matches = ((checker is not None and (wanted is None or wanted & technologies))
                   or any(t in text.split() for t in technologies))
        # Nothing recognised yet, as in a new project: every known checker can be weighed.
        possible = checker is not None and not technologies
        if not every and not linked and not matches and not possible and tool['statut'] != 'rejete':
            continue
        argv = command(tool['url_canonique'], root)
        found.append({
            'nom': tool['nom'], 'url': tool['url_canonique'], 'usage': tool['usage'],
            'decision_utilisateur': tool['statut'], 'raison': tool['justification'],
            'interne': PROFILES.get(tool['url_canonique'], ('',))[0] == 'interne',   # the coordinator's own trade
            'id': tool['id'], 'version_installee': tool['version_installee'],
            'licence': tool['licence'], 'couts': tool['couts'],
            'compatible_windows': tool['compatible_windows'], 'present': argv is not None,
            'utilisable': argv is not None and tool['statut'] == 'valide',
            'lie_au_projet': linked, 'adapte': bool(matches),
            'portee_decision': tool['portee_decision'], 'decision_projet': tool['decision_projet'],
            'decision_globale': tool['decision_globale'], 'raison_projet': tool['raison_projet'],
            'raison_globale': tool['raison_globale']})
    found.sort(key=lambda t: (not t['utilisable'], t['decision_utilisateur'] != 'rejete',
                              not t['lie_au_projet'], t['nom'].lower()))
    return found if every else found[:MAX_OFFERS]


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


def current_choices(choices, rows, root):
    """Revalidate stored choices; never silently promote a former proposal to a use."""
    names = {}
    for tool in rows:
        names.setdefault(tool['nom'], []).append(tool)
    settled = {}
    for line in choices:
        parts = [p.strip() for p in line.split('|', 2)]
        if len(parts) != 3:
            continue
        name, decision, reason = parts
        candidates = names.get(name, [])
        if len(candidates) != 1:
            continue
        tool = candidates[0]
        if tool['statut'] == 'rejete':
            decision, reason = REFUSE, 'Refusé dans le catalogue pour ce projet. ' + (tool['justification'] or '')
        elif decision == USE and (tool['statut'] != 'valide' or not command(tool['url_canonique'], root)):
            decision, reason = PROPOSE, 'À valider pour ce projet et vérifier sa disponibilité ; aucun usage autorisé.'
        elif decision not in (USE, PROPOSE, REFUSE):
            continue
        settled.setdefault(name, f'{name} | {decision} | {reason}')
    return list(settled.values())


def mission_tools(payload, catalogue, root, project_id=None):
    """What a confirmed framing makes the mission run, and what it must never add."""
    rows = catalogue.decisions(project_id)
    tools = {t['nom']: t for t in rows}
    choices = current_choices(payload.get('tools', []), rows, root)
    approved = {line.split('|', 2)[0].strip() for line in choices if line.split('|', 2)[1].strip() == USE}
    requested = {line.split('|', 2)[0].strip() for line in payload.get('tools', [])
                 if len(line.split('|', 2)) == 3 and line.split('|', 2)[1].strip() == USE}
    blocked = sorted(requested - approved)
    checks = []
    for line in choices:
        name, decision, _ = (p.strip() for p in line.split('|', 2))
        tool = tools[name]
        if decision == USE and tool['statut'] == 'valide':
            argv = command(tool['url_canonique'], root)
            if argv:
                checks.append({'name': name, 'argv': argv, 'url': tool['url_canonique'],
                               'only': '.py' if CHECKERS[tool['url_canonique']][2] else ''})
    return {'checks': checks, 'choices': choices, 'blocked': blocked,
            'forbidden': sorted({t['nom'].split('/')[-1] for t in rows if t['statut'] == 'rejete'})}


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

