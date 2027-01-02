"""Read-only discovery plan; deferred sources remain visible."""
from dataclasses import dataclass
from project_audit import inventory
from audit_priority import prioritize, RankedSource
from audit_segments import segment_source, segment_python_ast

INITIAL_ROLES = frozenset({'governance', 'contract', 'documentation'})

@dataclass(frozen=True)
class AuditPlan:
    revision: str
    selected: tuple[RankedSource, ...]
    deferred: tuple[RankedSource, ...]
    excluded: tuple[RankedSource, ...]

def build_plan(root, *, roles=INITIAL_ROLES):
    try:
        roles = frozenset(roles)
    except TypeError:
        raise ValueError('Unknown source role') from None
    allowed = {'governance', 'contract', 'documentation', 'implementation',
               'test', 'data', 'asset_source', 'evidence', 'deferred'}
    if any(not isinstance(role, str) for role in roles) or not roles <= allowed:
        raise ValueError('Unknown source role')
    revision, entries = inventory(root)
    selected, deferred, excluded = [], [], []
    for item in prioritize(entries):
        if item.role == 'excluded':
            excluded.append(item)
        elif item.role in roles:
            selected.append(item)
        else:
            deferred.append(item)
    return AuditPlan(revision, tuple(selected), tuple(deferred), tuple(excluded))

def iter_batches(root, plan, *, max_bytes=24000, ast_aware=False):
    """Yield one bounded batch at a time; errors propagate, never disappear.

    Budget counts source bytes only, not serialized prompts or model tokens.
    """
    if type(max_bytes) is not int or not 4 <= max_bytes <= 30000:
        raise ValueError('Invalid batch budget')
    current, used = [], 0
    for item in plan.selected:
        segmenter = segment_python_ast if ast_aware else segment_source
        for segment in segmenter(root, item.source, max_bytes=max_bytes):
            size = segment.end - segment.start
            if current and used + size > max_bytes:
                yield tuple(current)
                current, used = [], 0
            current.append(segment)
            used += size
    if current:
        yield tuple(current)

# First read-only findings for the existing tools, before the optional audit IA.
# Reuses the same immutable inventory and verified Git blobs as build_plan.
_INSPECTION_ROLES = ('governance', 'contract', 'documentation', 'implementation', 'test', 'evidence')
_INSPECTION_SAMPLE = 8
_INSPECTION_MAX_BYTES = 256_000


def local_inspection(root, action, *, measure=None, technologies=(), cancel=None, operation=False):
    """Bounded, operation-specific facts; never run code, tests or contact agents."""
    from collections import defaultdict
    from pathlib import Path, PurePosixPath
    import ast
    import posixpath
    import re
    import subprocess
    import sys

    from project_audit import _git
    from audit_segments import _read_verified_utf8
    from workspace import size_text

    if action not in ('audit', 'code', 'optimiser', 'documentation', 'depot'):
        raise ValueError('Outil de lecture inconnu')
    sections = []
    details = {}
    revision = None

    def add(title, value):
        sections.append({'titre': title, 'texte': value})

    def lines(title, values, limit=_INSPECTION_SAMPLE):
        values = list(values)
        details[title] = '\n'.join(values[:limit] + (
            [f'… {len(values) - limit} autres non affichés.'] if len(values) > limit else []))

    def git(*args):
        return _git(root, *args).decode('utf-8', errors='replace')

    def check_cancel():
        if cancel is not None and cancel.is_set():
            raise InterruptedError()

    def quality():
        from health import check_finding
        return check_finding({'measure': measure, 'commit': revision,
                              'current': bool(measure and measure.get('commit') == revision),
                              'commands_match': True, 'scope_match': True})['texte']

    limit = 'Constats déterministes sur la révision Git locale ; aucune modification, IA ni conclusion de contrôle indépendant.'
    next_action = 'Examiner les preuves puis, si nécessaire, continuer avec l’analyse sourcée.'
    try:
        check_cancel()
        # A selected subfolder must never silently become its parent repository.
        if Path(git('rev-parse', '--show-toplevel').strip()).resolve() != Path(root).resolve():
            raise ValueError('Périmètre Git différent')
        if action == 'depot':
            # No remote queries; remote refs, if present, are only local records.
            revision = git('rev-parse', '--verify', 'HEAD').strip()
            refs = git('for-each-ref', '--no-merged=' + revision, '--format=%(symref)%09%(refname)',
                       'refs/heads', 'refs/remotes').splitlines()
            branches = [row.split('\t', 1)[1] for row in refs if row.startswith('\t')]
            stashes = git('stash', 'list', '--format=%gd').splitlines()
            changes = [r for r in git('--no-optional-locks', 'status', '--porcelain=v1', '-z',
                                      '--no-untracked-files', '--no-renames').split('\0') if r]
            add('Travaux à consolider', f'{len(branches)} référence(s) de branche non incluse(s) dans HEAD ; '
                f'{len(stashes)} stash(es) ; {len(changes)} entrée(s) modifiée(s) dans les fichiers suivis.')
            add('Décision proposée', 'Préserver les travaux non enregistrés et les stashes ; les examiner séparément avant toute intégration.'
                if changes or stashes else 'Aucun changement suivi ni stash relevé ; examiner les branches divergentes.'
                if branches else 'Aucune consolidation visible à partir des références locales.')
            lines('Références divergentes (locales ou distantes connues)', branches)
            # Preserve the detailed pre-existing comparison (including cherry
            # equivalence and stash descriptions), not a new divergence engine.
            from workspace import _branches
            try:
                details['Comparaison des commits et stashes (30 références max.)'] = _branches(root)[:9000]
            except (OSError, ValueError, subprocess.SubprocessError):
                details['Comparaison des commits et stashes'] = 'Détail non établi.'
            lines('Stashes à examiner', stashes)
            lines('État des fichiers suivis (Git porcelain)', changes)
            limit = 'Comparaison à HEAD des références connues localement ; fichiers non suivis, équivalence des contenus et état distant non vérifiés. Aucune fusion, suppression ni déplacement.'
            if changes or stashes:
                next_action = ('Examiner d’abord les changements et stashes, puis les commits divergents.'
                               if branches else 'Examiner les changements et stashes ; aucune branche à rapprocher sur ce relevé.')
                next_action += ' Aucun déplacement sans accord.'
            elif branches:
                next_action = 'Comparer les commits des références divergentes avant une éventuelle intégration.'
            else:
                next_action = 'Conserver le dépôt en l’état ; aucun déplacement recommandé sur ce relevé.'
        else:
            plan = build_plan(root, roles=_INSPECTION_ROLES)
            revision = plan.revision
            groups = defaultdict(list)
            for item in plan.selected:
                groups[item.role].append(item.source)
            code, tests = groups['implementation'], groups['test']
            canonical = groups['governance'] + groups['contract']
            if action == 'audit':
                add('Périmètre repéré', f'{len(code)} sources d’implémentation, {len(tests)} sources de test, '
                    f'{len(canonical)} références candidates de projet, {len(groups["documentation"])} documents complémentaires.')
                add('Preuves enregistrées', quality())
                add('Périmètre possible de l’analyse', f'{len(plan.selected)} sources retenues par l’inventaire, {len(plan.deferred)} différées, '
                    f'{len(plan.excluded)} exclues. Leur contenu n’a pas été audité en profondeur.')
                from workspace import _tests
                try:
                    current_measure = measure if measure and measure.get('commit') == revision else None
                    details['Vérifications connues et marqueurs de test'] = _tests(root, current_measure)[:9000]
                except (OSError, ValueError, subprocess.SubprocessError):
                    details['Vérifications connues et marqueurs de test'] = 'Détail non établi.'
                lines('Références candidates (rôle déduit du chemin)', [s.path for s in canonical])
                lines('Sources différées (motif)', [f'{s.source.path} · {s.reason}' for s in plan.deferred])
                lines('Sources exclues (motif)', [f'{s.source.path} · {s.reason}' for s in plan.excluded])
                next_action = 'Comparer les exigences aux preuves de tests et aux sources avant de conclure à un acquis ou un risque.'
            elif action == 'code':
                # Compare the newest ten first-parent transitions, not only a
                # documentation-only HEAD; only immutable, readable Python blobs
                # enter the syntax sample. Never import or execute project code.
                commits = git('rev-list', '--first-parent', '--max-count=11', revision).splitlines()
                changed = set(git('diff', '--name-only', '-z', '--no-renames', '--no-ext-diff',
                                  commits[-1], revision).split('\0')) - {''} if len(commits) > 1 else set()
                changed_code = [s for s in code if s.path in changed]
                changed_tests = [s for s in tests if s.path in changed]
                add('Changements récents à contrôler', f'{len(changed_code)} sources d’implémentation et {len(changed_tests)} sources de test '
                    f'diffèrent sur les {len(commits)-1} dernières transitions de la branche (comparaison des extrémités).')
                details['Révisions comparées'] = f'{commits[-1]} → {revision}'
                candidates = [s for s in code if s.path.lower().endswith('.py')]
                candidates.sort(key=lambda s: (s.path not in changed, -s.size, s.path))
                sample = [s for s in candidates if s.size <= _INSPECTION_MAX_BYTES][:_INSPECTION_SAMPLE]
                checked, problems, unread = [], [], []
                for source in sample:
                    check_cancel()
                    try:
                        raw, _ = _read_verified_utf8(root, source)
                        # compile/ast on bytes honors Python's UTF-8 BOM and
                        # encoding cookie exactly as a file, unlike str parsing.
                        ast.parse(raw, filename=source.path)
                        checked.append(source.path)
                    except (SyntaxError, ValueError) as exc:
                        if isinstance(exc, SyntaxError):
                            checked.append(source.path)
                            problems.append(f'{source.path}:{exc.lineno or "?"} · syntaxe refusée')
                        else:
                            unread.append(source.path)
                    except (OSError, subprocess.SubprocessError):
                        unread.append(source.path)
                add('Contrôle syntaxique borné', f'Python {sys.version_info.major}.{sys.version_info.minor} : '
                    f'{len(checked)}/{len(candidates)} sources Python analysées, {len(problems)} syntaxe(s) refusée(s), '
                    f'{len(unread)} tentative(s) de lecture non établie(s). Aucun code exécuté.')
                if problems:
                    add('Constats à vérifier', '\n'.join(problems))
                else:
                    add('Résultat', 'Aucun refus syntaxique dans les fichiers effectivement analysés.'
                        if checked else 'Aucun contrôle syntaxique établi.')
                lines('Implémentation modifiée', [s.path for s in changed_code])
                lines('Tests modifiés', [s.path for s in changed_tests])
                lines('Échantillon syntaxique', checked)
                lines('Lectures non établies', unread)
                limit = 'Échantillon Python statique sur Git, pas une preuve de comportement, de sécurité, de compatibilité avec une autre version Python ni un contrôle complet.'
                next_action = 'Vérifier les refus avec la version Python attendue.' if problems else 'Exécuter les vérifications ciblées autorisées sur les changements, puis contrôler leurs comportements.'
            elif action == 'optimiser':
                selected = code + tests
                volume = sum(s.size for s in selected)
                by_blob = defaultdict(list)
                for source in code:
                    if source.size:
                        by_blob[source.oid].append(source)
                identical = [v for v in by_blob.values() if len(v) > 1]
                identical.sort(key=lambda v: (-sum(s.size for s in v), v[0].path))
                add('Volume logique suivi', f'{size_text(volume)} dans {len(selected)} sources classées implémentation/test ; '
                    f'{len(code)} implémentation(s), {len(tests)} source(s) de test.')
                add('Contenus exactement identiques', f'{len(identical)} groupe(s) de blobs Git non vides identiques parmi les sources d’implémentation. '
                    'Une répétition peut être volontaire ; ce n’est ni un déchet ni un gain de disque démontré.')
                add('Mesure de référence', quality() + '. Aucune mesure de performance nouvelle, aucun gain estimé.')
                lines('Volumes à examiner (taille Git, pas coût d’exécution)', [f'{s.path} · {size_text(s.size)}'
                      for s in sorted(code, key=lambda s: (-s.size, s.path))])
                lines('Groupes d’identiques (même blob)', [' ; '.join(s.path for s in v[:8]) +
                      (f' ; et {len(v)-8} autres' if len(v) > 8 else '') for v in identical])
                limit = 'Volumes des blobs et égalité exacte de contenu, pas espace disque physique, temps d’exécution ni diagnostic de performance.'
                next_action = 'Choisir un ralentissement ou une répétition réelle, mesurer avant/après sur le même scénario, sans supprimer de fichier sur ces seuls constats.'
            else:
                # Check simple relative inline Markdown links in candidate
                # governance/contract sources only. Ignore external URLs,
                # anchors, escaped/quoted references and fenced code. A target
                # absent from HEAD might be intentionally generated/untracked.
                all_items = plan.selected + plan.deferred + plan.excluded
                paths = {i.source.path for i in all_items}
                dirs = {str(PurePosixPath(p).parent) for p in paths}
                dirs |= {str(parent) for p in paths for parent in PurePosixPath(p).parents}
                candidates = [s for s in canonical if s.path.lower().endswith('.md')]
                sample = [s for s in candidates if s.size <= _INSPECTION_MAX_BYTES][:_INSPECTION_SAMPLE]
                checked, absent, unread, links = [], [], [], 0
                pattern = re.compile(r'(?<![!\\])\[[^\[\]\n]+\]\(([A-Za-z0-9_./-]+(?:#[A-Za-z0-9_.-]+)?)\)')
                for source in sample:
                    check_cancel()
                    try:
                        _, source_text = _read_verified_utf8(root, source)
                    except (OSError, ValueError, subprocess.SubprocessError):
                        unread.append(source.path)
                        continue
                    checked.append(source.path)
                    fence = None
                    in_comment = False
                    for lineno, line in enumerate(source_text.splitlines(), 1):
                        if in_comment or '<!--' in line:
                            in_comment = '-->' not in line
                            continue
                        marker = re.match(r'^\s{0,3}(`{3,}|~{3,})(.*)$', line)
                        if marker:
                            token, after = marker.groups()
                            if fence is None:
                                fence = token
                            elif token[0] == fence[0] and len(token) >= len(fence) and not after.strip():
                                fence = None
                            continue
                        if fence or '`' in line or line.startswith(('    ', '\t')):
                            continue
                        for match in pattern.finditer(line):
                            path = match[1].split('#', 1)[0]
                            if path.startswith('/') or not path:
                                continue
                            target = posixpath.normpath(posixpath.join(posixpath.dirname(source.path), path))
                            if target == '..' or target.startswith('../'):
                                continue
                            links += 1
                            if target not in paths and target not in dirs:
                                absent.append(f'{source.path}:{lineno} → {target}')
                add('Documents de référence repérés', f'{len(canonical)} candidats par leur nom ou rôle ; {len(candidates)} Markdown parmi eux.')
                add('Liens internes vérifiés', f'{len(checked)}/{len(candidates)} documents Markdown lus ; {links} lien(s) relatif(s) simples comparés à Git ; '
                    f'{len(absent)} cible(s) absente(s) de HEAD, {len(unread)} lecture(s) non établie(s).')
                if absent:
                    add('Références à vérifier', '\n'.join(absent[:5]) +
                        (f'\n… {len(absent)-5} autres.' if len(absent)>5 else ''))
                else:
                    add('Résultat', 'Aucune cible absente parmi les liens comparés.' if links else 'Aucun lien interne simple comparé.')
                lines('Références candidates (rôle déduit du chemin)', [s.path for s in canonical])
                lines('Documents effectivement lus', checked)
                lines('Cibles absentes de HEAD', absent)
                lines('Lectures non établies', unread)
                limit = 'Liens Markdown relatifs simples seulement. Ancres, liens externes, documents générés/non suivis, exactitude du contenu et autorité des sources non établis.'
                next_action = ('Vérifier si les cibles absentes doivent exister dans Git avant de corriger les références.'
                               if absent else 'Comparer ensuite les exigences et la feuille de route au code et aux preuves, sans déduire leur exactitude des liens.')
        check_cancel()
        if git('rev-parse', '--verify', 'HEAD').strip() != revision:
            raise ValueError('Révision modifiée pendant la lecture')
    except InterruptedError:
        sections, details, revision = [], {}, None
        add('Lecture interrompue', 'Aucune conclusion conservée.')
        limit = 'Lecture interrompue ; aucun résultat attesté.'
        next_action = 'Relancer la lecture si nécessaire.'
    except (OSError, ValueError, subprocess.SubprocessError, IndexError):
        sections, details, revision = [], {}, None
        if operation:
            add('Contrôle versionné non applicable', 'Aucune version Git stable n’est disponible dans le périmètre choisi. '
                'Une opération réelle peut se dérouler sans dépôt Git : ce n’est pas une anomalie.')
            limit = 'Aucun diagnostic du PC effectué, aucune donnée de performance mesurée, aucune modification ni IA.'
            next_action = ('Pour une opération sur le PC, ouvrir Diagnostic PC pour mesurer son état, ou Nettoyage local '
                           'pour examiner les éléments à trier. Aucun lancement automatique.')
        else:
            add('Lecture non établie', 'Aucune version Git stable ou inventaire disponible. Aucun résultat de contrôle déduit.')
            limit = 'Aucun résultat établi ; aucune modification ni IA.'
            next_action = 'Les contrôles versionnés ne s’appliquent qu’à un historique stable. Aucun historique à créer pour cette seule lecture.'
    return {'sections': sections, 'details': details, 'revision': revision,
            'technologies': ', '.join(technologies), 'limite': limit, 'prochaine_action': next_action}
