"""Projects without Git, new projects and the reference that links missions."""
import subprocess
import time
from pathlib import Path

import pytest

import local_history
import method
from ai_coordinator_gui.services.coordination import CoordinationService
from coordinator import Store
from test_orchestrator import Scripted, step


def _item(ident='M1', texte='Étape', etat='ouvert', cadrage='f1', claims=True):
    trace = {'action': 'ajouter', 'text': texte, 'framing': cadrage,
             'at': '2026-01-01T00:00:00+00:00', 'claims': claims}
    return {'id': ident, 'phase': 'route', 'text': texte, 'state': etat,
            'history': [trace]}


def test_incoherences_between_reference_missions_and_repository():
    items = [_item(texte='Fait, voir docs/absent.md'),
             _item('M2', 'Terminé', etat='terminé')]
    runs = [{'id': 'r1', 'framing_id': 'f1', 'state': 'running'}]
    trouve = method.incoherences(items, runs, tracked={'TASKS.md'}, local_propre=False)
    types = {t['type'] for t in trouve}
    assert types == {'source_absente', 'termine_sans_livraison', 'modifications_locales'}
    assert all(t['action'] for t in trouve)
    # La même référence avec une mission livrée et un dépôt propre ne signale rien.
    items = [_item(texte='Fait, voir TASKS.md', etat='terminé')]
    runs = [{'id': 'r1', 'framing_id': 'f1', 'state': 'delivered'}]
    assert method.incoherences(items, runs, tracked={'TASKS.md'}, local_propre=True) == ()


@pytest.fixture
def desk(tmp_path):
    store = Store(tmp_path / 'c.db')

    def make(*agents):
        service = CoordinationService(store, tmp_path / 'donnees', list(agents))
        service.project = store.add_project('P', 'local')
        return service
    root = tmp_path / 'projet'
    root.mkdir()
    make.root, make.store = root, store
    return make


def framing(**changes):
    return {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS} | {
        'objective': 'But', 'acceptance': ['add'], 'lots': ['A']} | changes


def build(cwd, prompt):
    (cwd / 'calc.py').write_text('def add(a, b):\n    return a + b\n', encoding='utf-8')
    (cwd / 'tests').mkdir(exist_ok=True)
    (cwd / 'tests/test_calc.py').write_text(
        'import unittest\nfrom calc import add\nclass T(unittest.TestCase):\n'
        '    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n', encoding='utf-8')



def _attendre_mission(service, run_id, *, timeout=180):
    # This fixture is testing the delivered result, not a 60-second
    # performance SLA. Hosted Windows IO/sandbox startup can be slow.
    # Wait for the worker itself; keep a hard bound and stop on timeout
    # so a failed test cannot leave an active mission in its temp folder.
    thread, control = service._active[run_id]
    start = time.monotonic()
    thread.join(timeout)
    elapsed = time.monotonic() - start
    if thread.is_alive():
        events = service.runs.events(run_id)
        control.stop()
        thread.join(15)
        pytest.fail(f'Mission non terminée après {elapsed:.1f} s : {events}')
    return elapsed


def test_a_second_reprise_without_change_makes_no_ai_call(desk):
    root = desk.root
    (root / 'TASKS.md').write_text('Chantier A', encoding='utf-8')
    prompts = []
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        method=['route | ajouter | - | Chantier A'])))
    service.enable_history(str(root))
    idee = "Reprendre l'existant : retrouve les chantiers et priorités."
    premier = service.reflect(service.project, str(root), idee)
    assert len(prompts) == 1
    second = service.reflect(service.project, str(root), idee)
    assert second == premier and len(prompts) == 1   # actualisation locale, aucun appel IA


def _cadrage(lignes, ident='f1', at='2026-01-01T00:00:00+00:00'):
    return {'id': ident, 'decision': 'approved', 'decided_at': at,
            'payload': {'method': lignes}}


def test_real_hierarchy_from_method_lines():
    items = method.reference([_cadrage(['route | ajouter | - | Parent',
                                        'route | ajouter | M1 | Enfant'])])
    assert items[1]['parent'] == 'M1' and items[0]['parent'] is None
    gardees, refusees = method.settle(['route | ajouter | M1 | Petit-enfant'], items)
    assert gardees == ['route | ajouter | M1 | Petit-enfant'] and not refusees
    nodes = method.outline(items, [], lambda run: None)
    dev = next(n for n in nodes if n['id'] == 'developpement')
    parent = next(c for c in dev['children'] if c['id'] == 'M1')
    assert [c['id'] for c in parent['children']] == ['M2']
    assert any(caption == 'Sous-chantiers' for caption, _ in parent['lines'])


def test_une_metadonnee_de_feuille_de_route_seule_n_est_pas_perdue():
    first = _cadrage(["route | ajouter | - | Parent"])
    items = method.reference([first])
    propose = ["route | ajouter | dans M1 | Enfant",
               "route | ajouter | après M1 | Dépendant",
               "route | ajouter | plus tard | Futur",
               "route | ajouter | priorité 2 | Prioritaire"]
    kept, refused = method.settle(propose, items)
    assert not refused and kept == propose
    suite = method.reference([first, _cadrage(kept, "f2", "2026-01-02T00:00:00+00:00")])
    assert suite[1]["parent"] == "M1"
    assert suite[2]["depends"] == ("M1",)
    assert suite[3]["id"] in method.plus_tard(suite)
    assert suite[4]["priority"] == 2


def _objectif(issues, parent_cible='@g2', avant=()):
    """G2 et ses sous-étapes : une déjà réalisée, une ouverte, puis une mission par issue, rattachée par « ici ; dans M1 »."""
    cadrages = [_cadrage([f'route | ajouter | {parent_cible} | G2 : pilotage', *avant], 'f0')]
    runs = []
    for n, (nom, suite) in enumerate(issues, 1):
        cadrages.append(_cadrage([f'route | ajouter | ici ; dans M1 | {nom}'], f'f{n}', f'2026-01-0{n + 1}T00:00:00+00:00'))
        runs.append({'id': f'r{n}', 'framing_id': f'f{n}', 'state': 'delivered', 'title': f'Mission {nom}', 'message': 'Livré',
                     'created_at': float(n), 'tests': None, 'review': None,
                     method.PRESENCE_NON_VERIFIABLE: suite == method.NON_VERIFIABLE})
    cadrages = [{**c, 'idea': 'Pilotage'} for c in cadrages]     # a stored framing always carries its request (Store.framings)
    issue = {f'f{n}': suite for n, (_, suite) in enumerate(issues, 1)}
    items = method.reference(cadrages, issue.get)
    par_run = {r['id']: issue[r['framing_id']] for r in runs}
    preuve = lambda run: 'prouvé' if par_run[run['id']] == 'prouvé' else 'à vérifier'     # noqa: E731
    nodes = method.outline(items, runs, preuve, cadrages, issue=lambda run: par_run[run['id']])
    dev = next(n for n in nodes if n['id'] == 'developpement')
    return items, next(c for c in dev['children'] if c['id'] == 'M1'), runs


def test_an_objective_counts_only_the_proven_sub_steps_and_gathers_their_missions():
    avant = ('route | ajouter | @a ; dans @g2 ; acquis | A déjà faite', 'route | ajouter | @b ; dans @g2 | B ouverte')
    issues = [('C prouvée', 'prouvé'), ('D acceptée', method.ACCEPTE), ('E non vérifiable', method.NON_VERIFIABLE),
              ('F livrée non prouvée', 'à vérifier')]
    items, g2, runs = _objectif(issues, avant=avant)
    assert [i['parent'] for i in items] == [None] + ['M1'] * 6      # « ici ; dans M1 » range sous G2
    assert [i['state'] for i in items[3:]] == ['terminé', method.ACCEPTE, method.NON_VERIFIABLE, 'à vérifier']
    compte = method.sous_etapes('M1', items)
    assert {k: compte[k] for k in ('total', 'prouvees', 'historiques', 'acceptees', 'a_verifier', 'inconnues', 'pct')} == {
        'total': 6, 'prouvees': 1, 'historiques': 1, 'acceptees': 1, 'a_verifier': 2, 'inconnues': 0, 'pct': 17}
    # Seule la preuve d'une mission compte : ni l'acquis, ni l'accord, ni une présence non vérifiable, ni une livraison à vérifier.
    assert (g2['value'], g2['perimetre']) == (17, '1 sur 6 sous-étapes prouvées')
    lignes = dict(g2['lines'])
    assert lignes['Avancement de l’objectif'].startswith('1 sur 6 sous-étapes prouvées par une mission, soit 17 %.')
    assert 'Intégrées avec réserves acceptées, non comptées : 1' in lignes['Avancement de l’objectif']
    assert 'comptées à part : 1' in lignes['Avancement de l’objectif']
    # Ses sous-étapes restent dessous ; leurs missions lui sont rattachées, sans être dupliquées dans l'arbre.
    assert [c['id'] for c in g2['children']] == ['M2', 'M3', 'M4', 'M5', 'M6', 'M7']
    assert g2['runs'] == [r['id'] for r in runs]
    assert lignes['Missions des sous-étapes'].split('\n') == [
        'Mission C prouvée · En attente d’intégration', 'Mission D acceptée · Intégrée, réserves acceptées',
        'Mission E non vérifiable · Présence dans le projet non vérifiable', 'Mission F livrée non prouvée · En attente d’intégration, à vérifier']
    assert [n['id'] for c in g2['children'] for n in c['children']] == ['r1', 'r2', 'r3', 'r4']     # une fois chacune, sous sa sous-étape
    # Déclaré ouvert, mais une sous-étape est close : l'état vient des feuilles, jamais « À réaliser ».
    assert (g2['state'], g2['tone']) == ('Réalisation commencée', 'none')
    # Une feuille garde ses libellés et tons.
    feuilles = {c['id']: c for c in g2['children']}
    assert (feuilles['M5']['state'], feuilles['M5']['tone']) == ('Intégré, réserves acceptées', 'wait')
    assert (feuilles['M6']['state'], feuilles['M7']['state']) == ('Présence non vérifiable', 'À vérifier')


def test_an_objective_is_proven_only_when_all_its_sub_steps_are():
    _, g2, _ = _objectif([('C', 'prouvé'), ('D', 'prouvé')])
    assert (g2['state'], g2['tone'], g2['value'], g2['perimetre']) == ('Prouvé par une mission', 'ok', 100, '2 sur 2 sous-étapes prouvées')
    _, g2, _ = _objectif([('C', 'prouvé'), ('D', method.ACCEPTE)])
    assert (g2['state'], g2['tone'], g2['value']) == ('Intégré, réserves acceptées', 'wait', 50)
    # Annoncé réalisé par vos documents, alors qu'une sous-étape reste à vérifier : jamais montré fini.
    _, g2, _ = _objectif([('C', 'prouvé'), ('D', 'à vérifier')], parent_cible='@g2 ; acquis')
    assert (g2['state'], g2['tone'], g2['value']) == ('Sous-étapes à terminer', 'wait', 50)
    # Une sous-étape prévue après la version en cours sort du total, dite à part.
    _, g2, _ = _objectif([('C', 'prouvé')], avant=('route | ajouter | @z ; dans @g2 ; plus tard | Z plus tard',))
    assert (g2['value'], g2['perimetre']) == (100, '1 sur 1 sous-étape prouvée')
    assert 'Prévues après la version en cours, hors total : 1' in dict(g2['lines'])['Avancement de l’objectif']
    # Une prouvée, une ouverte : commencé ; rien de clos : il reste à réaliser.
    _, g2, _ = _objectif([('C', 'prouvé')], avant=('route | ajouter | @b ; dans @g2 | B ouverte',))
    assert (g2['state'], g2['tone'], g2['value']) == ('Réalisation commencée', 'none', 50)
    _, g2, _ = _objectif([], avant=('route | ajouter | @b ; dans @g2 | B ouverte',))
    assert (g2['state'], g2['tone'], g2['value']) == ('À réaliser', 'none', 0)


def test_priorities_and_dependencies_come_from_the_sources():
    items = method.reference([_cadrage([
        'route | ajouter | - | Chantier A Priorité 2 [docs/ROADMAP.md]',
        'route | ajouter | - | Chantier B Priorité 1, Dépend de M1 [docs/ROADMAP.md]'])])
    assert [i['priority'] for i in items] == [2, 1]
    assert items[1]['depends'] == ('M1',)
    # Un prérequis inachevé passe avant ce qui l'attend, même plus prioritaire.
    assert method.next_step(items)['id'] == 'M1'
    # Une fois levé, la prochaine étape suit la priorité déclarée, pas l'ordre d'écriture.
    items[0]['state'] = 'terminé'
    assert method.next_step(items)['id'] == 'M2'
    items[0]['state'] = 'ouvert'
    nodes = method.outline(items, [], lambda run: None)
    feuille = next(c for c in next(n for n in nodes if n['id'] == 'developpement')['children']
                   if c['id'] == 'M2')
    lignes = dict(feuille['lines'])
    assert lignes['Priorité'] == '1'
    assert lignes['Dépend de'].startswith('M1 · ')
    # Une dépendance vers un élément inconnu n'est jamais montrée comme connue.
    seul = method.reference([_cadrage(['route | ajouter | - | Seul, Dépend de M9 [docs/ROADMAP.md]'])])
    noeud = next(c for c in next(n for n in method.outline(seul, [], lambda run: None)
                                  if n['id'] == 'developpement')['children'])
    assert not any(caption == 'Dépend de' for caption, _ in noeud['lines'])
    # Rétrocompatibilité : sans marqueur, rien n'est inventé.
    simples = method.reference([_cadrage(['route | ajouter | - | Étape'])])
    assert simples[0]['priority'] is None and simples[0]['depends'] == ()
    assert method.next_step([]) is None


def test_progress_includes_history_and_separates_missions(desk):
    service = desk(Scripted('dev'))
    payload = framing(method=['route | ajouter | - | Parent',
                              'route | ajouter | M1 | Enfant',
                              'route | ajouter | acquis | Déjà fait [TASKS.md]'])
    identifiant = desk.store.add_framing(service.project, 'demande', payload)
    desk.store.decide_framing(identifiant, 'approved', 'test', 'accord')
    av = service.structure(service.project)['avancement']
    # Feuilles seules : M2 (enfant ouvert) et M3 (acquis), pas le parent M1.
    assert (av['total'], av['historiques'], av['prouvees'], av['ouvertes']) == (2, 1, 0, 1)
    assert av['projet_pct'] == 50 and av['missions_pct'] == 0


def test_unknown_states_stay_in_the_total_and_never_in_what_is_done(desk):
    service = desk(Scripted('dev'))
    payload = framing(lots=[], method=['route | ajouter | @a ; acquis | Fait [TASKS.md]', 'route | ajouter | @b ; preuve annoncé | Muet [TASKS.md]',
                                       'route | ajouter | @c ; à réaliser | Reste [TASKS.md]', 'route | ajouter | @d ; acquis ; plus tard | Ensuite [TASKS.md]'])
    ident = desk.store.add_framing(service.project, "Reprendre l'existant : tout", payload)
    desk.store.decide_framing(ident, 'approved', 'test', 'accord')
    av = service.structure(service.project)['avancement']
    assert (av['total'], av['historiques'], av['inconnues'], av['ouvertes'], av['plus_tard']) == (3, 1, 1, 2, 1)
    assert av['projet_pct'] == 33      # not 50: what nobody stated is not taken out to look better


def test_a_mission_closed_because_its_work_is_already_there_is_judged_on_its_proofs(monkeypatch):
    desk = _bureau(monkeypatch)
    desk.engine.integrated = lambda run_id: 'Intégré dans dev'
    run = _livree(state='cancelled', accepted=None)
    run['review'] = {'commit': 'abc', 'verdict': 'approved', 'criteria': [{'criterion': 'c', 'status': 'met'}]}
    run['tests'] = {'commit': 'abc', 'results': [{'command': 'pytest', 'status': 'passed'}]}
    reference, tree, etapes = _vue(desk, run)
    assert reference['items'][0]['state'] == 'terminé' and etapes['M1']['children'][0]['state'] == 'Dans le projet, prouvée'
    run['tests'] = {'commit': 'abc', 'results': [{'command': 'pytest', 'status': 'failed'}]}
    reference, tree, etapes = _vue(desk, run)
    assert reference['items'][0]['state'] == 'à vérifier' and etapes['M1']['children'][0]['state'] == 'Dans le projet, à vérifier'
    desk.engine.integrated = lambda run_id: ''
    assert _vue(desk, run)[0]['items'][0]['state'] == 'ouvert'


def test_an_empty_folder_without_git_becomes_a_tested_project(desk, record_property):
    root, prompts = desk.root, []
    lines = ['vision | ajouter | - | Une calculatrice', 'route | ajouter | - | Addition',
             'livraison | ajouter | - | Les additions sont justes', 'inconnue | ajouter | - | x']

    def frame(cwd, prompt):
        prompts.append(prompt)
        return framing(method=lines if len(prompts) == 1 else ['route | terminer | M2 | test', 'livraison | terminer | M3 | test'])
    service = desk(Scripted('dev', build=build, frame=frame, plan=[step(0)]), Scripted('relecteur'))
    assert not service.versioned(str(root))
    service.enable_history(str(root))
    first = service.reflect(service.project, str(root), 'Une calculatrice')
    assert 'Référentiel vide' in prompts[0] and list(root.iterdir()) == []
    payload = desk.store.framings(service.project)[-1]['payload']
    assert len(payload['method']) == 3 and any('inconnue' in a for a in payload['assumptions'])
    assert service.method(service.project)['items'] == []  # nothing before the approval
    assert service.commands(service.project, str(root)) == 'auto'
    run = service.confirm(first, service.project, str(root), 'auto')
    record_property("attente_mission_initiale_s", round(_attendre_mission(service, run), 3))
    done = service.runs.run(run)
    assert done['state'] == 'delivered', service.runs.events(run)
    assert 'unittest' in done['tests']['results'][0]['command'] and done['tests']['results'][0]['status'] == 'passed'
    assert list(root.iterdir()) == []
    (root / 'notes.txt').write_text('ajouté par moi', encoding='utf-8')
    service.engine.integrate(run)
    assert (root / 'calc.py').is_file() and (root / 'notes.txt').is_file() and not (root / '.git').exists()
    # The next request knows what was decided, and a delivered mission finishes the step.
    second = service.reflect(service.project, str(root), 'Terminer')
    assert 'M2 (ouvert) : Addition' in prompts[1] and 'delivered' in prompts[1]
    assert {i['state'] for i in service.method(service.project)['items']} == {'ouvert'}
    run = service.confirm(second, service.project, str(root), 'auto')
    record_property("attente_mission_suivante_s", round(_attendre_mission(service, run), 3))
    text = Path(service.export_method(service.project, 'P')).read_text(encoding='utf-8')
    assert '## Historique des décisions' in text and 'Une calculatrice' in text


def test_what_the_history_leaves_out_is_said_in_the_framing(desk, monkeypatch):
    monkeypatch.setattr(local_history, 'MAX_FILE', 1000)
    (desk.root / 'plan.bin').write_text('z' * 2000, encoding='utf-8')
    prompts = []
    service = desk(Scripted('dev', build=build, frame=lambda c, p: prompts.append(p) or framing()))
    service.enable_history(str(desk.root))
    for _ in range(2):  # still said once the file is already set aside
        service.reflect(service.project, str(desk.root), 'x')
        payload = desk.store.framings(service.project)[-1]['payload']
        assert any('plan.bin' in a for a in payload['assumptions']) and 'plan.bin' in prompts[-1]


def test_a_failure_in_tests_created_by_the_mission_is_corrected(desk):
    writes = []

    def broken_then_good(cwd, prompt):
        build(cwd, prompt)
        writes.append(1)
        if len(writes) == 1:
            (cwd / 'calc.py').write_text('def add(a, b):\n    return 0\n', encoding='utf-8')
    service = desk(Scripted('dev', build=broken_then_good, frame=lambda c, p: framing(), plan=[step(0)]),
                   Scripted('relecteur'))
    service.enable_history(str(desk.root))
    run = service.confirm(service.reflect(service.project, str(desk.root), 'x'), service.project, str(desk.root), 'auto')
    _attendre_mission(service, run)
    assert service.runs.run(run)['state'] == 'delivered' and service.runs.run(run)['corrections'] == 1


def test_private_history_excludes_secrets_and_large_files_and_never_loses_work(tmp_path, monkeypatch):
    monkeypatch.setattr(local_history, 'HOME', tmp_path / 'h')
    monkeypatch.setattr(local_history, 'MAX_FILE', 1000)
    root = tmp_path / 'p'
    root.mkdir()
    for name, text in {'a.py': 'x = 1\n', '.env': 'CLE=1', 'gros fichier.bin': 'z' * 2000}.items():
        (root / name).write_text(text, encoding='utf-8')
    local_history.enable(root)
    (root / 'env').mkdir()
    (root / 'env/reglages.py').write_text('y = 2\n', encoding='utf-8')
    (root / 'python perso').mkdir()
    (root / 'python perso/pyvenv.cfg').write_text('home', encoding='utf-8')
    (root / 'autre').mkdir()
    subprocess.run(['git', 'init', '-q', str(root / 'autre')], check=True)
    (root / 'autre/b.py').write_text('y = 1\n', encoding='utf-8')
    subprocess.run(['git', '-C', str(root / 'autre'), 'add', '.'], check=True)
    assert sorted(local_history.record(root)) == ['autre', 'gros fichier.bin']
    assert sorted(local_history.left_out(root)) == ['autre', 'gros fichier.bin']
    tracked = local_history._git(root, 'ls-files').split('\n')
    assert 'env/reglages.py' in tracked and not any('perso' in n for n in tracked)
    assert 'a.py' in tracked and '.env' not in tracked and local_history.record(root) == []
    local_history._git(root, 'branch', 'mission')
    (root / 'a.py').write_text('x = 2\n', encoding='utf-8')
    local_history.record(root)
    tree = local_history._git(root, 'rev-parse', 'HEAD').strip()
    # A mission changing the same line must not overwrite the user's version.
    other = tmp_path / 'clone'
    run = lambda *a: subprocess.run(['git', '-C', str(other), '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', *a],
                                    check=True, capture_output=True)
    subprocess.run(['git', 'clone', '-q', '-b', 'mission', local_history.source(root), str(other)], check=True,
                   capture_output=True)
    (other / 'a.py').write_text('x = 3\n', encoding='utf-8')
    run('commit', '-qam', 'm')
    local_history._git(root, 'fetch', '-q', str(other), '+refs/heads/mission:refs/heads/mission')
    with pytest.raises(ValueError):
        local_history.merge(root, 'mission')
    assert (root / 'a.py').read_text(encoding='utf-8') == 'x = 2\n'
    assert local_history._git(root, 'rev-parse', 'HEAD').strip() == tree
    (root / '.git').mkdir()
    assert not local_history.active(root)  # the user's own Git takes over


def approved(number, *lines):
    return {'id': f'f{number}', 'idea': f'demande {number}', 'decision': 'approved', 'decided_at': f'2026-01-0{number}',
            'payload': {'method': list(lines)}}


def test_an_ignored_file_is_never_replaced_and_a_surrounding_repository_does_not_count(desk):
    service = desk(Scripted('dev', build=build, frame=lambda c, p: framing(), plan=[step(0)]), Scripted('relecteur'))
    root = desk.root
    subprocess.run(['git', 'init', '-q', str(root.parent)], check=True)
    subprocess.run(['git', '-C', str(root.parent), '-c', 'user.name=T', '-c', 'user.email=t@example.invalid',
                    'commit', '-q', '--allow-empty', '-m', 'x'], check=True)
    assert not service.versioned(str(root))
    service.enable_history(str(root))
    assert service.versioned(str(root))
    run = service.confirm(service.reflect(service.project, str(root), 'x'), service.project, str(root), 'auto')
    _attendre_mission(service, run)
    with open(local_history.folder(root) / 'info' / 'exclude', 'a', encoding='utf-8') as out:
        out.write('calc.py\n')
    (root / 'calc.py').write_text('à moi', encoding='utf-8')
    with pytest.raises(ValueError, match='calc.py'):
        service.engine.integrate(run)
    assert (root / 'calc.py').read_text(encoding='utf-8') == 'à moi' and not (root / 'tests').exists()
    (root / 'calc.py').unlink()
    service.engine.integrate(run)
    assert (root / 'tests/test_calc.py').is_file()


def test_requirements_change_only_with_a_trace_and_steps_need_a_proof():
    rows = [approved(1, 'exigences | ajouter | - | Hors ligne', 'route | ajouter | - | Étape'),
            approved(2, 'exigences | modifier | M1 | En ligne aussi. Raison : demande', 'route | terminer | M2 | test'),
            {**approved(3, 'exigences | retirer | M1 | plus utile'), 'decision': 'correction'}]
    items = method.reference(rows, lambda framing: 'à vérifier')
    assert items[0]['text'].startswith('En ligne') and len(items[0]['history']) == 2 and items[0]['state'] == 'ouvert'
    assert items[1]['state'] == 'à vérifier' and method.reference(rows, lambda f: 'prouvé')[1]['state'] == 'terminé'
    done = [approved(1, 'route | ajouter | ici | Étape'), approved(2, 'route | ajouter | - | Suite')]
    assert [i['state'] for i in method.reference(done, lambda f: 'prouvé')] == ['terminé', 'ouvert']
    assert method.reference(done)[0]['state'] == 'ouvert'  # not delivered yet
    assert method.settle(['route | ajouter | Ici | Étape'], [])[0] == ['route | ajouter | ici | Étape']
    kept, refused = method.settle(['route | retirer | M9 | inconnu', 'exigences | retirer | M1 | plus utile',
                                   'developpement | ajouter | - | triche'], items)
    assert kept == ['exigences | retirer | M1 | plus utile'] and len(refused) == 2
    again = method.reference([*rows[:2], approved(3, 'exigences | retirer | M1 | plus utile'),
                              approved(4, 'exigences | terminer | M1 | test')], lambda f: 'prouvé')
    assert again[0]['state'] == 'retiré'
    assert 'avant' in method.describe(['exigences | modifier | M1 | Autre'], items)[0]


def test_a_reworded_or_retired_requirement_does_not_inherit_the_previous_proof():
    rows = [approved(1, 'route | ajouter | ici | Date exacte')]
    for action in ('modifier', 'retirer'):
        items = method.reference([*rows, approved(2, f'route | {action} | M1 | Autre')], lambda _: 'prouvé')
        lien = method.rattachement(items[0], method.liens(items)[0])
        assert not lien['engagement'] and lien['cadrage'] == 'f2'
        assert items[0]['history'][0]['claims']


def test_service_links_the_actual_files_once_and_keeps_the_documentary_measure_on_read_error(monkeypatch):
    import exigences

    desk = _bureau(monkeypatch)
    rows = [approved(1, 'route | ajouter | @a ; ici | Date exacte')]
    rows[0]['payload']['acceptance'] = ['Date exacte']
    run = _livree(project_id='p', tests={'commit': 'abc', 'results': [{'command': 'pytest test_date.py', 'status': 'passed'}]},
                  review={'commit': 'abc', 'verdict': 'approved', 'criteria': [
                      {'criterion': 'Date exacte', 'status': 'met', 'evidence': 'test_date.py:8'}]})
    items = method.reference(rows, lambda _: 'prouvé')
    elements = exigences.Inventaire('abc')
    elements.extend(exigences.enonces('A.md', '- Date exacte\n- Heure exacte', 'exigences'))
    registre = {e['cle']: e | {'etat': 'reprise', 'cible': '@a'} for e in elements}
    monkeypatch.setattr(desk, '_registres', lambda _: [('f1', registre)])
    monkeypatch.setattr(desk, '_enonces', lambda *_: elements)
    lectures = []

    def steps(ident):
        lectures.append(ident)
        if len(lectures) > 1:
            raise PermissionError('occupé')
        return [{'kind': 'development', 'state': 'completed', 'detail': {'commit': 'abc', 'files': ['date.py']}}]

    desk.runs.steps = steps

    def mesure():
        phase = desk._couverture('p', items, '.', True, runs=[run], cadrages=rows)['exigences']
        assert phase['gardes'] == 2 and not phase['non_lus']
        return list(phase['traces'].values())

    date, heure = mesure()
    assert lectures == ['r1'] and date['conformite'] == 'conforme' and heure['conformite'] == 'inconnue'
    assert date['liens'][0]['implementation'] == [{'revision': 'abc', 'fichiers': ['date.py']}]
    assert mesure()[0]['conformite'] == 'inconnue'


def test_a_damaged_register_never_reuses_the_proof_of_its_parent(tmp_path):
    from types import SimpleNamespace

    import exigences
    from agents import keep

    desk = CoordinationService.__new__(CoordinationService)
    rows = [approved(1) | {'parent_id': None}, approved(2) | {'parent_id': 'f1'}]
    desk.store = SimpleNamespace(framings=lambda _: rows)
    desk.data_dir, desk._registres_lus = tmp_path, {}
    e, = exigences.enonces('A.md', 'Date exacte', 'exigences')
    registre = {e['cle']: e | {'etat': 'reprise', 'cible': 'M1'}}
    keep(desk._registre_path('p', 'f1'), registre)
    path = desk._registre_path('p', 'f2')
    path.write_text('{"interrompu":', encoding='utf-8')
    with pytest.raises(ValueError, match='illisible'):
        desk._registres('p')
    keep(path, registre)
    assert dict(desk._registres('p'))['f2'] == registre


def test_phases_are_measured_not_declared():
    items = method.reference([approved(1, *(f'{p} | ajouter | - | x' for p in method.WRITABLE))])
    states = {label: state for label, state, _ in method.phases(items, [], lambda r: 'prouvé')}
    assert states['Vision'] == 'renseignée' and states['Contrôle qualité'] == 'à établir'
    assert states['Livraison'] == 'en cours' and states['Développement'] == 'à établir'


def test_an_existing_project_is_not_a_project_without_foundations():
    found = {'vision': ['README.md'], 'route': ['docs/ROADMAP.md'], 'exigences': []}
    lines = ['route | ajouter | acquis | Étape 1 [docs/ROADMAP.md]', 'qualite | ajouter | - | Tests verts']
    states = lambda items, proposed=(), files=found: {n['id']: n['state'] for n in method.outline(
        items, [], lambda r: 'prouvé', found=files, proposed=proposed)}
    assert states([])['vision'] == 'Détecté' and states([])['exigences'] == 'Non détecté'
    assert set(states([], files={}).values()) == {'À établir'}  # a new project has nothing to take over
    pending = states([], lines)
    assert pending['route'] == pending['developpement'] == pending['qualite'] == 'À confirmer'
    assert pending['vision'] == 'Détecté'
    kept, refused = method.settle([*lines, 'exigences | ajouter | acquis | x'], [])
    assert not refused and kept[0] == lines[0] and kept[2] == 'exigences | ajouter | - | x'
    items = method.reference([approved(1, *kept)])
    assert items[0]['state'] == 'acquis'
    after = states(items)
    assert after['qualite'] == 'Règles validées' and after['vision'] == 'Détecté' and after['exigences'] != 'Absent'


def test_foundations_are_found_by_name_without_archives(tmp_path):
    from workspace import traces
    for name in ('README.md', 'docs/ROADMAP.md', 'docs/archives/CAHIER_DES_CHARGES.md', 'src/a.py',
                 'tests/test_a.py', '.github/workflows/tests.yml'):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text('x', encoding='utf-8')
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    assert not any(traces(tmp_path).values())  # nothing tracked yet
    subprocess.run(['git', '-C', str(tmp_path), 'add', '--', 'README.md', 'docs', 'src', 'tests', '.github'], check=True)
    found = traces(tmp_path)
    assert found['vision'] == ['README.md'] and found['route'] == ['docs/ROADMAP.md'] and found['exigences'] == []
    assert found['qualite'] == ['1 fichier de tests', '.github/workflows/tests.yml']
    assert found['developpement'] == ['1 fichier de code'] and found['livraison'] == []


def test_the_tree_says_only_what_is_proven():
    framings = [approved(1, 'vision | ajouter | - | But', 'route | ajouter | ici | Lecture : ouvrir un fichier',
                         'route | ajouter | - | Étape 2 : écrire')]
    framings[0] |= {'idea': 'ma demande', 'payload': framings[0]['payload'] | {'dependencies': ['Fichier fourni']}}
    run = {'id': 'r', 'framing_id': framings[0]['id'], 'state': 'delivered', 'title': 'Lot', 'message': 'ok',
           'tests': {'results': [{'status': 'passed'}]}, 'review': {'verdict': 'approved'}, 'created_at': 1.0}

    def tree(proof, **change):
        runs = [run | change] if proof else []
        items = method.reference(framings, lambda f: proof)
        return {n['label']: n for n in method.outline(items, runs, lambda r: proof, framings)}

    def states(nodes):
        return [c['state'] for c in nodes['Développement']['children']]

    assert list(tree('')) == [label for _, label in method.PHASES]
    assert states(tree('')) == ['À réaliser', 'À réaliser']  # approved is not done
    assert states(tree('à vérifier')) == ['À vérifier', 'À réaliser']
    nodes = tree('prouvé')
    first, second = nodes['Développement']['children']
    assert (first['label'], first['state'], first['runs']) == ('Lecture', 'Prouvé par une mission', ['r'])
    assert second['label'] == 'Étape 2 : écrire' and second['runs'] == [] and second['children'] == []
    assert ('Dépendances connues', 'Fichier fourni') in first['children'][0]['lines']
    assert nodes['Vision']['children'][0]['state'] == 'Validé par vous' and nodes['Vision']['state'] == 'Renseignée'
    quality = dict(nodes['Contrôle qualité']['lines'])
    assert quality['Contrôle du résultat'] == 'Approuvé' and quality['Validation réelle'].startswith('Non enregistrée')
    assert 'ma demande' in dict(first['lines'])['Origine et décisions']
    # A full bar needs a proof: an approved decision has none, a delivery to check has no value yet
    assert (first['value'], second['value']) == (100, 0) and '%' not in str(nodes)
    assert all(c['value'] is None for c in nodes['Vision']['children'])
    assert tree('à vérifier')['Développement']['children'][0]['value'] is None


REPRISE = ['route | ajouter | @k ; en cours ; priorité prioritaire sur toute nouvelle fonction | Consolider [TASKS.md]',
           'route | ajouter | @k2 ; dans @k ; après @k1, @zz ; bloqué ; preuve attend le capteur | K2 : Courant. Dépend de M1 [P.md]',
           'route | ajouter | @k21 ; dans @k2 ; à tester ; preuve testé hors ligne | K2.1 : Poteaux [P.md]',
           'route | ajouter | @k1 ; dans @k ; acquis | K1 : Retrait [P.md]',
           'route | ajouter | @v ; suspendu | Voix [P.md]',
           'route | ajouter | @a ; dans @b ; à réaliser | Boucle A [P.md]',
           'route | ajouter | @b ; dans @a ; à réaliser ; priorité objectif n°1 | Boucle B [P.md]']


def test_a_takeover_keeps_hierarchy_states_evidence_and_order():
    kept, refused = method.settle(REPRISE, [])
    assert len(kept) == 7 and len(refused) == 1 and '@zz' in refused[0]
    proposed = {n['id']: n for n in method.outline([], [], lambda r: None, proposed=kept)}['developpement']
    racine = next(c for c in proposed['children'] if c['label'].startswith('Consolider'))
    assert [c['label'][:2] for c in racine['children']] == ['K2', 'K1'] and racine['children'][0]['children'][0]['label'].startswith('K2.1')
    items = {i['text'].split(' [')[0]: i for i in method.reference([_cadrage(kept)])}
    k, k2, k21 = items['Consolider'], items['K2 : Courant. Dépend de M1'], items['K2.1 : Poteaux']
    assert (k2['parent'], k21['parent']) == (k['id'], k2['id'])
    assert k2['depends'] == (items['K1 : Retrait']['id'],)      # the project's own « M1 » is not taken for an id
    assert [i['state'] for i in items.values()] == ['en cours', 'bloqué', 'à tester', 'acquis', 'suspendu', 'ouvert', 'ouvert']
    assert None in (items['Boucle A']['parent'], items['Boucle B']['parent'])
    assert method.next_step(list(items.values())) in (items['Boucle B'], items['Boucle A'], k21)
    nodes = {n['id']: n for n in method.outline(list(items.values()), [], lambda r: None)}['developpement']['children']
    racine = next(n for n in nodes if n['label'].startswith('Consolider'))
    bloque = racine['children'][0]
    assert (bloque['state'], bloque['tone']) == ('Bloqué', 'blocked')
    assert (bloque['children'][0]['state'], dict(bloque['children'][0]['lines'])['Preuve d’origine']) == ('À tester', 'testé hors ligne')
    assert dict(racine['lines'])['Priorité'] == 'prioritaire sur toute nouvelle fonction'
    assert next(n for n in nodes if n['label'].startswith('Voix'))['tone'] == 'hold'
    assert 'Dans : K2' in method.describe(kept, [])[2]


def test_a_later_takeover_changes_a_state_and_nothing_else():
    first = _cadrage(method.settle(REPRISE, [])[0])
    items = method.reference([first])
    kept, refused = method.settle(['route | modifier | M2 ; en cours ; preuve capteur reçu | K2 : Courant [P.md]'], items)
    assert not refused
    after = method.reference([first, _cadrage(kept, 'f2', '2026-01-02T00:00:00+00:00')])
    assert (after[1]['state'], after[1]['proof'], after[1]['parent'], after[1]['depends']) == ('en cours', 'capteur reçu', 'M1', ('M4',))
    assert [i for n, i in enumerate(after) if n != 1] == [i for n, i in enumerate(items) if n != 1]


def test_a_takeover_is_not_cut_at_forty_lines():
    lines = [f'route | ajouter | @c{n} ; à réaliser | Chantier {n} [P.md]' for n in range(120)]
    assert len(method.settle(lines, [])[0]) == 120
    assert len(method.settle([f'route | ajouter | - | Chantier {n}' for n in range(120)], [])[0]) == method.MAX_CHANGES


SUIVI = """# Suivi
| Chantier | État |
|---|---|
| Moteur | En cours, voir [les lots](docs/PLAN.md#les-lots) |
| Écran | Bloqué |

## Prochaines étapes
1. Finir le moteur
```
| faux | tableau |
```
"""
PLAN = "# Plan\nLongue histoire.\n## Les lots\nAprès l'écran.\n| Lot | État |\n|---|---|\n| L1 lecture | À tester |\n| L2 écriture | À faire |\n"


def test_the_survey_follows_the_tracking_document_and_says_what_was_left_out(desk):
    from framing_sources import relever
    root, prompts, changed = desk.root, [], []
    (root / 'docs').mkdir()
    (root / 'TASKS.md').write_text(SUIVI, encoding='utf-8')
    (root / 'docs/PLAN.md').write_text(PLAN, encoding='utf-8')

    def frame(cwd, prompt):
        prompts.append(prompt)
        return framing(lots=[], method=changed or [
            'route | ajouter | @m ; en cours ; R2, R5 ; priorité 1 | Moteur',
            f'route | ajouter | @l1 ; dans @m ; à tester ; {ids["L1 lecture | À tester"]} | L1 : lecture',
            f'route | écarter | {ids["L2 écriture | À faire"]} | déjà couvert'])
    service = desk(Scripted('dev', frame=frame))
    service.enable_history(str(root))
    service.refresh_history(str(root))
    elements = relever(root)['elements']
    ids = {e['texte']: i for i, e in elements.items()}
    assert 'faux | tableau' not in ids and ids['Moteur | En cours, voir [les lots](docs/PLAN.md#les-lots)'] == 'R2'
    assert ids['Finir le moteur'] == 'R5' and elements['R6']['texte'].startswith("Les lots — Après l'écran")
    idee = "Reprendre l'existant : tout"
    first = service.reflect(service.project, str(root), idee)
    assert 'L2 écriture' in prompts[0] and 'structure déterministe' not in prompts[0]
    payload = desk.store.framings(service.project)[-1]['payload']
    assert payload['method'][0].endswith('| Moteur [TASKS.md:4, TASKS.md:8]') and len(payload['method']) == 2
    said = '\n'.join(payload['assumptions'])
    assert '1 oubliée.' in said and 'TASKS.md ligne 5, « Écran | Bloqué »' in said and 'déjà couvert' in said
    desk.store.decide_framing(first, 'approved', 'U', 'ok')
    assert service.structure(service.project, root=str(root))['changes'] == 0
    (root / 'TASKS.md').write_text(SUIVI.replace('Bloqué', 'En cours'), encoding='utf-8')
    service.refresh_history(str(root))
    assert service.structure(service.project, root=str(root))['changes'] == 1
    changed.append('route | ajouter | en cours ; R1 | Écran')
    service.reflect(service.project, str(root), idee)
    survey = prompts[1].split('"releve": "')[1].split('", "')[0]
    assert 'Écran | En cours' in survey and 'Moteur' not in survey and 'PLAN.md' not in survey   # only what changed


def test_the_next_step_inherits_the_priority_of_its_chantier():
    kept, _ = method.settle(['route | ajouter | @b ; priorité 2 | Deuxième', 'route | ajouter | @a ; priorité objectif n°1 | Premier',
                             'route | ajouter | @r ; dans @a | Reste du premier'], [])
    assert method.next_step(method.reference([_cadrage(kept)]))['text'] == 'Reste du premier'


def test_a_file_named_without_its_folder_is_not_missing_and_titles_hide_sources():
    item = {'id': 'M1', 'state': 'prévu', 'history': [],
            'text': 'Déplacer route.py puis planner/terrain.py et vieux.py [TASKS.md:3]'}
    found = method.incoherences([item], [], ['src/app/route.py', 'src/planner/terrain.py', 'TASKS.md'])
    assert [e['detail'] for e in found] == ['« vieux.py » cité mais absent du dépôt']
    assert method.short('Bâtir une usine [docs/A.md:3, TASKS.md:13]') == 'Bâtir une usine'


def reprise(*lines):
    return [{'id': 'f1', 'idea': "Reprendre l'existant", 'decision': 'approved', 'decided_at': '2026-12-24 08:00:00',
             'payload': {'method': list(lines)}}]


def test_imported_elements_are_never_shown_as_validated_by_the_user():
    fs = reprise('vision | ajouter | - | Drone local. Raison : dit deux fois. [docs/V.md:3 ; docs/D.md:9]')
    items = method.reference(fs)
    vision = method.outline(items, [], lambda r: None, fs, lambda t: t, lambda r: 0)[0]
    child, lines = vision['children'][0], dict(vision['children'][0]['lines'])
    assert child['state'] == 'Repris de vos documents' and '1 repris de vos documents' in vision['lines'][0][1]
    assert lines['Contenu'] == 'Drone local.' and lines['Raison'] == 'dit deux fois.'
    assert lines['Sources'].split('\n') == ['docs/V.md:3', 'docs/D.md:9']


def test_the_roadmap_is_one_list_and_a_parent_is_not_counted_with_its_children():
    fs = reprise('route | ajouter | @a ; en cours | Chantier.', 'route | ajouter | @b ; dans @a ; acquis | Fait.',
                 'route | ajouter | @c ; dans @a ; après @b | Reste.')
    items = method.reference(fs)
    nodes = {n['id']: n for n in method.outline(items, [], lambda r: None, fs, lambda t: t, lambda r: 0)}
    assert not nodes['route']['children'] and 'Développement' in dict(nodes['route']['lines'])['Détail']
    assert [c['label'] for c in nodes['developpement']['children']] == ['Chantier']
    assert '0 étape terminée sur 1' in nodes['developpement']['lines'][0][1]
    said = nodes['developpement']['children'][0]['contexte']
    assert 'à ne pas refaire : M2' in said and 'Reste à faire : M3' in said
    assert 'Prérequis : M2' in method.contexte(items[2], items)


def test_a_huge_reference_keeps_the_rules_and_what_the_request_is_about():
    lines = ['vision | ajouter | - | But.', 'exigences | ajouter | - | Hors ligne.']
    lines += [f'route | ajouter | @c{n} | Chantier {n} du domaine général à terminer.' for n in range(200)]
    lines.append('route | ajouter | @z | Convoyeur vertical à raccorder.')
    items = method.reference(reprise(*lines))
    whole = method.as_text(items, [])
    assert 'non transmis' not in whole and whole.count('\n') > 200
    said = method.as_text(items, [], idea='Raccorde le convoyeur', limit=3000)
    assert len(said) < 3500 and 'Hors ligne' in said and 'Convoyeur vertical' in said and 'éléments sans rapport' in said




def test_new_words_keep_the_progress_of_an_element():
    import method
    framing = lambda n, *lines: {'id': str(n), 'decision': 'approved', 'decided_at': str(n), 'payload': {'method': list(lines)}}
    lues = [framing(1, 'route | ajouter | @a | Socle', 'route | ajouter | @b ; après @a ; en cours ; priorité 2 | Bloc', 'route | ajouter | acquis | Fait')]
    suite = framing(2, 'route | modifier | M2 | Bloc, jamais avant le pilote', 'route | modifier | M3 | Fait autrement')
    avant, apres = method.reference(lues), method.reference([*lues, suite])
    assert {k: avant[1][k] for k in ('state', 'priority', 'depends')} == {k: apres[1][k] for k in ('state', 'priority', 'depends')}
    assert 'jamais avant' in apres[1]['text'] and apres[2]['state'] == 'ouvert'      # finished work whose words change is open again


def test_done_with_a_simulated_proof_is_never_shown_as_validated():
    items = method.reference([approved(1, *(f'route | ajouter | @{k} ; acquis ; preuve {p} | Étape {k} [P.md]' for k, p in (
        ('a', 'validé en jeu le 22/12'), ('b', 'simulé'), ('c', 'validé hors jeu 28/28'), ('d', 'lot clôturé'))))])
    nodes = method.outline(items, [], lambda r: 'prouvé', found={})
    shown = {c['id']: c['state'] for n in nodes for c in n['children']}
    assert [shown[i['id']] for i in items] == ['Déjà réalisé', 'À vérifier', 'À vérifier', 'À vérifier']
    assert [i['state'] for i in items] == ['acquis'] * 4       # what the documents say is not rewritten


def test_a_shortened_reference_never_separates_an_element_from_what_it_depends_on():
    """Measured on a real reference of 198 elements: half of the direct dependencies were left out."""
    def item(n, text, **more):
        return {'id': f'M{n}', 'phase': 'route', 'state': 'ouvert', 'text': text, **more}
    items = [item(1, 'Chantier général ' + 'x' * 200), item(2, 'Socle commun ' + 'y' * 200),
             *(item(n, f'export tableau colonne {n} ' + 'z' * 200) for n in range(10, 20)),
             item(3, 'export tableau accents et dates', parent='M1', depends=['M2'])]
    kept, left = method._concernes(items, 'export tableau accents dates', 900)
    assert {'M1', 'M2', 'M3'} <= kept and left
    assert sum(len(i['text']) + 60 for i in items if i['id'] in kept) <= 900


def test_a_mission_receives_the_part_of_the_reference_its_own_request_is_about(tmp_path):
    """The sort existed, but missions called it without the request: what was left out was arbitrary."""
    desk = CoordinationService.__new__(CoordinationService)
    route = [{'id': f'M{n}', 'phase': 'route', 'state': 'ouvert', 'text': f'Sujet {n} ' + 'remplissage ' * 60} for n in range(1, 60)]
    route.append({'id': 'M90', 'phase': 'route', 'state': 'ouvert', 'text': 'Export tableur avec accents'})
    rule = {'id': 'M91', 'phase': 'exigences', 'state': 'ouvert', 'text': 'Aucun envoi sur internet'}
    seen = []

    def lasting(project_id, idea='', limit=method.REFERENCE_MAX):
        seen.append((idea, limit))
        return {'text': method.as_text([*route, rule], [], idea=idea, limit=limit)}
    desk.method = lasting
    _sans_lecons(desk, tmp_path)
    text = desk._mission_reference('p', {'objective': 'Export tableur', 'lots': ['Garder les accents']})
    assert seen == [('Export tableur Garder les accents', method.MISSION_REFERENCE_MAX)]
    assert 'Export tableur avec accents' in text and 'Aucun envoi sur internet' in text
    assert 'non transmis' in text and len(text) < method.MISSION_REFERENCE_MAX
    assert CoordinationService.LECONS_TITRE not in text      # aucune mission terminée : aucun bloc


def _sans_lecons(desk, folder, runs=(), steps=None):
    """Missions simulées pour un service sans base : ``steps`` {mission: étapes}, chaque lecture comptée dans ``desk.lues``."""
    from types import SimpleNamespace
    desk.lues = []
    desk.data_dir, desk._lecons_vues = folder, {}
    desk.runs = SimpleNamespace(runs=lambda project_id: [r for r in runs if r['project_id'] == project_id],
                                steps=lambda run_id: desk.lues.append(run_id) or (steps or {}).get(run_id, []))


def _terminee(n, project='p', said=('pytest échoue. Nouveaux échecs : tests/test_a.py::test_x.',), proven=True):
    """Mission terminée n (la plus grande est la plus récente), avec une correction qui dit ``said``."""
    run = {'id': f'{n:08d}-mission', 'project_id': project, 'state': 'delivered', 'created_at': 1_000.0 + n,
           'finished_at': 1_766_000_000.0 + n * 86_400, 'head_sha': f'h{n}', 'title': f'Mission {n}',
           'review': {'verdict': 'approved', 'commit': f'h{n}' if proven else 'autre', 'issues': [], 'criteria': []}}
    return run, [{'kind': 'correction', 'detail': {'defauts': [{'constats': list(said)}]}}]


def _reference(desk):
    desk.method = lambda project_id, idea='', limit=None: {'text': 'RÉFÉRENTIEL'}
    return desk._mission_reference('p', {'objective': 'x', 'lots': []})


def test_what_comes_back_in_two_missions_reaches_the_plan_and_the_review_until_the_user_removes_it(tmp_path):
    desk = CoordinationService.__new__(CoordinationService)
    (r1, s1), (r2, s2) = _terminee(1), _terminee(2, proven=False)
    autre, s3 = _terminee(3, project='q', said=('src/x.py : défaut',) * 1)
    _sans_lecons(desk, tmp_path, [r1, autre], {r1['id']: s1, autre['id']: s3})
    seule = _reference(desk)
    assert seule == 'RÉFÉRENTIEL'           # une seule mission : une observation, jamais transmise
    _sans_lecons(desk, tmp_path, [r1, r2, autre], {r1['id']: s1, r2['id']: s2, autre['id']: s3})
    texte = _reference(desk)
    assert texte.startswith('RÉFÉRENTIEL\n' + CoordinationService.LECONS_TITRE)
    assert 'tests/test_a.py::test_x' in texte and '00000001, 00000002' not in texte and '00000002, 00000001' in texte
    assert 'éprouvée dans 1, non dans 1' in texte and 'src/x.py' not in texte and autre['id'] not in desk.lues
    assert desk.lecons('q')['lecons'][0]['missions'] == 1      # l'autre projet ne compte que ses missions
    desk.retirer_lecon('p', 'test:tests/test_a.py::test_x')
    assert 'test_x' not in _reference(desk)
    assert desk.lues == [r2['id'], r1['id'], autre['id']]          # retirer ne relit aucune étape
    desk.retirer_lecon('p', 'test:tests/test_a.py::test_x', False)
    assert 'test_x' in _reference(desk)


def test_the_repeated_findings_block_keeps_to_its_bound_and_is_not_recomputed_without_a_new_mission(tmp_path):
    desk = CoordinationService.__new__(CoordinationService)
    said = tuple(f'pytest échoue. Nouveaux échecs : tests/test_{"n" * 60}_{k}.py::test_{k}.' for k in range(8))
    missions = [_terminee(n, said=said) for n in (1, 2)]
    _sans_lecons(desk, tmp_path, [r for r, _ in missions], {r['id']: s for r, s in missions})
    texte = _reference(desk)
    bloc = texte.removeprefix('RÉFÉRENTIEL')
    assert len(bloc) <= CoordinationService.LECONS_MAX and bloc.count('\n- ') >= 2
    assert desk._mission_reference('p', {'objective': 'x', 'lots': []}) == texte and len(desk.lues) == 2
    lu = desk.lecons('p')
    actifs = [x['cle'] for x in lu['lecons'] if x['etat'] == 'actif']
    # Ce que Structure annonce comme transmis est exactement ce que le bloc borné contient.
    assert len(actifs) == 8 and len(lu['transmis']) == bloc.count('\n- ') < len(actifs)
    assert all(cle.split(':', 1)[1] in bloc for cle in lu['transmis'])
    assert not any(cle.split(':', 1)[1] in bloc for cle in actifs if cle not in lu['transmis'])


def test_removing_or_restoring_a_finding_applies_the_choice_without_analysing_the_missions_again(tmp_path, monkeypatch):
    import telemetrie
    desk = CoordinationService.__new__(CoordinationService)
    missions = [_terminee(n) for n in (1, 2)]
    _sans_lecons(desk, tmp_path, [r for r, _ in missions], {r['id']: s for r, s in missions})
    analyses, lire = [], telemetrie.lesson_findings
    monkeypatch.setattr(telemetrie, 'lesson_findings', lambda *a: analyses.append(a) or lire(*a))
    assert 'test_x' in _reference(desk)
    desk.retirer_lecon('p', 'test:tests/test_a.py::test_x')
    assert 'test_x' not in _reference(desk)
    desk.retirer_lecon('p', 'test:tests/test_a.py::test_x', False)
    assert 'test_x' in _reference(desk)
    assert len(analyses) == 1 and len(desk.lues) == 2      # une seule analyse tant que les missions terminées sont les mêmes


def test_an_old_finding_and_missions_of_an_earlier_version_are_never_sent(tmp_path):
    desk = CoordinationService.__new__(CoordinationService)
    anciennes = [_terminee(n) for n in (1, 2)]
    recentes = [(r, [{'kind': 'correction', 'detail': {'statut': 'version antérieure, sans défauts'}}])
                for r, _ in (_terminee(n) for n in range(3, 13))]
    _sans_lecons(desk, tmp_path, [r for r, _ in anciennes + recentes], {r['id']: s for r, s in anciennes + recentes})
    assert _reference(desk) == 'RÉFÉRENTIEL'
    lu = desk.lecons('p')
    assert {x['etat'] for x in lu['lecons']} == {'ancien'} and lu['illisibles'] == 0 and lu['erreur'] == ''


RESERVE = 'Critère non atteint : export CSV'
ACCORD = [{'id': 'f1', 'idea': 'demande 1', 'decision': 'approved', 'decided_at': '2026-01-01', 'parent_id': None,
           'created_at': '2026-01-01T00:00:00', 'payload': {'method': ['route | ajouter | ici | Lecture : ouvrir un fichier',
                                                                       'route | ajouter | - | Écriture, dépend de M1']}}]


def _livree(**change):
    """Mission livrée et dans le projet, testée, avec un critère du contrôle non rempli et un accord sur sa version."""
    return {'id': 'r1', 'framing_id': 'f1', 'state': 'delivered', 'title': 'Lot', 'message': 'Livré', 'created_at': 1.0, 'branch': 'aic/lot',
            'root': '.', 'base_sha': 'abc', 'head_sha': 'abc', 'accepted': {'commit': 'abc', 'reserves': [RESERVE], 'at': 1.0},
            'tests': {'results': [{'command': 'pytest', 'status': 'passed'}]},
            'review': {'verdict': 'approved', 'criteria': [{'criterion': 'export CSV', 'status': 'unmet'}]}} | change


def _bureau(monkeypatch, reserves=lambda run: ([RESERVE], []), dedans=True):
    """Service sans base ni mission simulée : seules les réserves et la présence dans le projet sont remplacées."""
    from types import SimpleNamespace
    desk = CoordinationService.__new__(CoordinationService)
    desk.engine = SimpleNamespace(reserves=reserves, integrated=lambda run_id: '')
    desk.store = SimpleNamespace(framings=lambda project_id: ACCORD)
    desk.runs = SimpleNamespace(author=lambda framing_id: None)
    desk._anciens, desk._relus = {}, {}
    monkeypatch.setattr(desk, '_dans_le_projet', lambda run: dedans)
    monkeypatch.setattr(desk, '_registres', lambda project_id, aussi='': [])
    monkeypatch.setattr(desk, '_lire_manifeste', lambda project_id: None)
    return desk


def _vue(desk, run):
    reference = desk.method('p', runs=[run])
    tree = desk.structure('p', runs=[run], reference=reference)
    dev = next(n for n in tree['nodes'] if n['id'] == 'developpement')
    return reference, tree, {c['id']: c for c in dev['children']}


def test_an_integrated_step_with_accepted_reserves_is_shown_without_counting_as_proven(monkeypatch):
    desk = _bureau(monkeypatch)
    assert desk._issue(_livree()) == method.ACCEPTE
    reference, tree, etapes = _vue(desk, _livree())
    assert [i['state'] for i in reference['items']] == [method.ACCEPTE, 'ouvert']
    etape, lignes = etapes['M1'], dict(etapes['M1']['lines'])
    # D66: its own words, yellow (vigilance), never green: an agreement is not a proof.
    assert (etape['state'], etape['tone']) == ('Intégré, réserves acceptées', 'wait') and etape['value'] != 100
    assert lignes['Réserves acceptées'] == RESERVE and lignes['Prochaine validation'] == method.ACCEPTE_SUITE
    mission = etape['children'][0]
    assert (mission['state'], mission['tone']) == ('Intégrée, réserves acceptées', 'wait')
    assert dict(mission['lines'])['Prochaine validation'].startswith('Aucune action requise')
    # No longer the next step: the step that depends on it becomes doable.
    assert method.next_step(reference['items'])['id'] == 'M2' and tree['next'].startswith('Écriture')
    # The same proofs and percentages as without the agreement: never a proof.
    sans, tree_sans, etapes_sans = _vue(desk, _livree(accepted=None))
    assert etapes_sans['M1']['state'] == 'À vérifier' and method.next_step(sans['items'])['id'] == 'M1'
    assert reference['phases'] == sans['phases']
    garde = ('projet_pct', 'missions_pct', 'prouvees', 'historiques', 'total', 'pct_affiche', 'couverture')
    assert {k: tree['avancement'][k] for k in garde} == {k: tree_sans['avancement'][k] for k in garde}
    # D66: counted apart, it leaves the open steps; without a valid agreement it stays open.
    assert (tree['avancement']['acceptees'], tree_sans['avancement']['acceptees']) == (1, 0)
    assert tree['avancement']['ouvertes'] == tree_sans['avancement']['ouvertes'] - 1
    assert (tree['done'], tree['total']) == (tree_sans['done'], tree_sans['total'])
    assert (tree['avancement']['a_tester'], tree_sans['avancement']['a_tester']) == (0, 1)


def _leve(run):
    raise ValueError('Opération Git impossible')


@pytest.mark.parametrize('cas, run, reserves, dedans', [
    ('accord sur une autre version', _livree(head_sha='def'), lambda r: ([RESERVE], []), True),
    ('test en échec', _livree(tests={'results': [{'command': 'pytest', 'status': 'failed'}]}),
     lambda r: ([RESERVE], ['pytest échoue.']), True),
    ('danger', _livree(), lambda r: ([RESERVE], ['src/a.py : perte de données']), True),
    ('réserve non acceptée', _livree(), lambda r: ([RESERVE, 'Critère non atteint : autre'], []), True),
    ('hors du projet', _livree(), lambda r: ([RESERVE], []), False),
    ('sans accord', _livree(accepted=None), lambda r: ([RESERVE], []), True),
    ('accord abîmé', _livree(accepted='oui'), lambda r: ([RESERVE], []), True),
    ('réserves abîmées', _livree(accepted={'commit': 'abc', 'reserves': {RESERVE: False}, 'at': 1.0}),
     lambda r: ([RESERVE], []), True),
    ('réserve qui n’est pas un texte', _livree(accepted={'commit': 'abc', 'reserves': [RESERVE, None], 'at': 1.0}),
     lambda r: ([RESERVE], []), True),
    ('réserves illisibles', _livree(), _leve, True)])
def test_reserves_count_only_for_this_exact_version_and_nothing_blocking(monkeypatch, cas, run, reserves, dedans):
    desk = _bureau(monkeypatch, reserves, dedans)
    assert desk._issue(run) == 'à vérifier', cas
    reference, tree, etapes = _vue(desk, {**run, 'base_sha': '000'})      # a result that changes files
    assert reference['items'][0]['state'] == 'à vérifier' and etapes['M1']['state'] == 'À vérifier'
    assert etapes['M1']['children'][0]['state'] == ('Intégrée, à vérifier' if dedans else 'En attente d’intégration, à vérifier')
    assert tree['avancement']['acceptees'] == 0, cas      # an invalid agreement never takes a step out of the open ones
    assert method.next_step(reference['items'])['id'] == 'M1'


def test_a_proven_mission_stays_proven_with_or_without_an_agreement(monkeypatch):
    desk = _bureau(monkeypatch, lambda r: ([], []))
    for accord in ({'commit': 'abc', 'reserves': [], 'at': 1.0}, None):
        run = _livree(accepted=accord, review={'commit': 'abc', 'verdict': 'approved', 'criteria': [{'criterion': 'x', 'status': 'met'}]},
                      tests={'commit': 'abc', 'results': [{'command': 'pytest', 'status': 'passed'}]})
        assert desk._issue(run) == 'prouvé'
        etape = _vue(desk, run)[2]['M1']
        assert (etape['state'], etape['value']) == ('Prouvé par une mission', 100)


def test_accepted_reserves_through_terminer_are_neither_done_nor_open_and_new_words_reopen():
    rows = [approved(1, 'route | ajouter | - | Socle'), approved(2, 'route | terminer | M1 | preuve'),
            approved(3, 'route | ajouter | - | Suite, dépend de M1')]
    suite = lambda f: method.ACCEPTE if f == 'f2' else None
    items = method.reference(rows, suite)
    assert [i['state'] for i in items] == [method.ACCEPTE, 'ouvert']
    assert method.ACCEPTE not in method.FAIT and method.ACCEPTE not in method.OUVERTS
    assert method.next_step(items)['id'] == 'M2'
    sans = method.reference(rows, lambda f: 'à vérifier' if f == 'f2' else None)
    assert method.next_step(sans)['id'] == 'M1'
    assert method.phases(items, [], lambda r: 'à vérifier') == method.phases(sans, [], lambda r: 'à vérifier')
    noeud = next(c for n in method.outline(items, [], lambda r: None) if n['id'] == 'developpement' for c in n['children'])
    assert noeud['state'] == 'Intégré, réserves acceptées' and noeud['value'] is None
    assert method.reference([*rows, approved(4, 'route | modifier | M1 | Socle revu')], suite)[0]['state'] == 'ouvert'


def test_a_cited_file_waiting_in_a_delivery_is_not_called_absent():
    items = [_item(texte='Voir docs/nouveau.md, outil.py et docs/absent.md')]
    attente = '« {} » cité, en attente : présent dans une livraison pas encore ajoutée au projet'
    trouve = method.incoherences(items, [], tracked={'TASKS.md'}, attente={'docs/nouveau.md', 'src/outil.py'})
    assert [(e['type'], e['detail']) for e in trouve] == [
        ('source_en_attente', attente.format('docs/nouveau.md')), ('source_en_attente', attente.format('outil.py')),
        ('source_absente', '« docs/absent.md » cité mais absent du dépôt')]
    seul = method.incoherences(items, [], tracked={'TASKS.md'})
    assert seul == method.incoherences(items, [], tracked={'TASKS.md'}, attente=())
    assert [e['type'] for e in seul] == ['source_absente'] * 3


def test_a_cited_file_waiting_in_a_delivery_is_reported_even_without_tracked_files():
    items = [_item(texte='Voir outil.py')]
    trouve = method.incoherences(items, [], tracked=set(), attente={'src/outil.py'})
    assert [e['type'] for e in trouve] == ['source_en_attente']
    assert method.incoherences(items, [], tracked=set()) == ()


def test_a_file_waiting_in_a_delivery_is_reported_even_if_the_code_names_it():
    items = [_item(texte='Voir outil.py')]
    trouve = method.incoherences(items, [], tracked={'README.md'}, cree=lambda nom: True, attente={'src/outil.py'})
    assert [e['type'] for e in trouve] == ['source_en_attente']
    # Named by the code and in no delivery: still not called absent.
    assert method.incoherences(items, [], tracked={'README.md'}, cree=lambda nom: True) == ()


def test_one_view_keeps_one_decision_even_if_reading_the_reserves_fails_later(monkeypatch):
    appels = []

    def une_fois(run):
        appels.append(run['id'])
        if len(appels) > 1:
            raise ValueError('Opération Git impossible')
        return [RESERVE], []
    reference, _, etapes = _vue(_bureau(monkeypatch, une_fois), _livree())
    assert reference['items'][0]['state'] == method.ACCEPTE
    assert dict(etapes['M1']['lines'])['Réserves acceptées'] == RESERVE
    assert etapes['M1']['children'][0]['state'] == 'Intégrée, réserves acceptées'


def test_pending_files_come_only_from_deliveries_not_yet_in_the_project(monkeypatch):
    import reflection
    desk = _bureau(monkeypatch)
    desk._attente = {}
    monkeypatch.setattr(desk, '_dans_le_projet', lambda run: run['id'] == 'dedans')
    asked = []

    def git(root, *args):
        asked.append(args)
        if root == 'illisible':
            raise ValueError('Opération Git impossible')
        return 'docs/a.md\0src/b.py\0'
    monkeypatch.setattr(reflection, 'git', git)
    runs = [_livree(id='hors', head_sha='def'), _livree(id='dedans'), _livree(id='casse', root='illisible', head_sha='fed'),
            _livree(id='encours', state='running', head_sha='123')]
    assert desk._en_attente(runs) == {'docs/a.md', 'src/b.py'}
    assert asked == [('diff', '--name-only', '-z', '--diff-filter=d', 'abc', 'def'),
                     ('diff', '--name-only', '-z', '--diff-filter=d', 'abc', 'fed')]


def test_a_title_names_the_element_and_leaves_its_reason_to_the_detail():
    long = 'P1 : diagnostic matériel et logiciel complet en lecture seule, avec synthèse hiérarchisée (raison : première mission demandée).'
    assert method.nommer(long) == 'P1 : diagnostic matériel et logiciel complet en lecture seule…'
    assert method.separer(long) == ('P1 : diagnostic matériel et logiciel complet en lecture seule, avec synthèse hiérarchisée', 'première mission demandée')
    assert method.nommer('Rotation réversible des sauvegardes. Raison : place [docs/A.md:3]') == 'Rotation réversible des sauvegardes'
    assert method.separer('Les essais de la raison sociale') == ('Les essais de la raison sociale', '')
    assert all(len(method.nommer('mot ' * n)) <= 65 for n in (1, 30, 90))


def test_reprise_does_not_hide_a_return_to_an_older_documentary_state(desk):
    from framing_sources import relever, empreinte
    root, prompts = desk.root, []
    path = root / 'TASKS.md'
    path.write_text('# Suivi\n- Travail bloqué\n', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail'])))
    service.enable_history(str(root))
    service.refresh_history(str(root))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    old = next(empreinte(e) for e in relever(root)['elements'].values() if e['texte'] == 'Travail bloqué')
    desk.store.decide_framing(first, 'approved', 'U', 'ok')
    path.write_text('# Suivi\n- Travail réalisé\n', encoding='utf-8')
    second = service.reflect(service.project, str(root), idea)
    assert 'Travail réalisé' in prompts[-1].split('"releve": "')[1].split('", "')[0]
    assert old not in service._lire_manifeste(service.project)['releve']
    desk.store.decide_framing(second, 'approved', 'U', 'ok')
    path.write_text('# Suivi\n- Travail bloqué\n', encoding='utf-8')
    service.reflect(service.project, str(root), idea)
    assert 'Travail bloqué' in prompts[-1].split('"releve": "')[1].split('", "')[0]
    assert len(prompts) == 3


def _reprise_accounted_frame(prompts, _cwd, prompt):
    """Test fixture: explicitly account for every supplied survey ID."""
    import json
    prompts.append(prompt)
    data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
    ids = [line.split(' ', 1)[0] for line in data.get('releve', '').splitlines()
           if line.startswith('R') and line.split(' ', 1)[0][1:].isdigit()]
    return framing(lots=[], method=[f"route | ajouter | {','.join(ids) if ids else '-'} | Travail"])


def test_reprise_continues_partial_survey_without_repaying_unchanged_rows(desk, monkeypatch):
    import framing_sources
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- Premier point\n- Deuxième point\n- Troisième point\n', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: _reprise_accounted_frame(prompts, c, p)))
    service.enable_history(str(root))
    original = framing_sources.relever
    budget = [43]
    monkeypatch.setattr(framing_sources, 'relever', lambda *args, **kwargs: original(
        *args, **kwargs, max_chars=budget[0]))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    first_survey = prompts[-1].split('"releve": "')[1].split('", "')[0]
    assert 'Premier point' in first_survey and 'Deuxième point' not in first_survey
    assert service._lire_manifeste(service.project).get('releve_incomplet') == ['TASKS.md']
    desk.store.decide_framing(first, 'approved', 'U', 'ok')
    budget[0] = 1000
    second = service.reflect(service.project, str(root), idea)
    assert second != first and len(prompts) == 2
    second_survey = prompts[-1].split('"releve": "')[1].split('", "')[0]
    assert 'Premier point' not in second_survey and 'Deuxième point' in second_survey and 'Troisième point' in second_survey
    assert not service._lire_manifeste(service.project)['releve_incomplet']
    assert service.reflect(service.project, str(root), idea) == second and len(prompts) == 2


def test_legacy_reprise_manifest_does_not_certify_an_unverified_source(desk):
    from agents import keep
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- Premier', encoding='utf-8')
    (root / 'README.md').write_text('Texte unique à transmettre.', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail'])))
    service.enable_history(str(root))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    desk.store.decide_framing(first, 'approved', 'U', 'ok')
    old = service._lire_manifeste(service.project)
    old.pop('sources_version', None)
    old['sources']['README.md'] = old['inventaire']['README.md']
    keep(service._manifeste_path(service.project), old)
    (root / 'TASKS.md').write_text('# Suivi\n- Deuxième', encoding='utf-8')
    service.reflect(service.project, str(root), idea)
    assert 'Texte unique à transmettre.' in prompts[-1]
    assert service._lire_manifeste(service.project)['sources_version'] == 2


def test_reprise_refuses_changed_revision_after_survey_before_classification(desk, monkeypatch):
    import framing_sources
    root = desk.root
    path = root / 'TASKS.md'
    path.write_text('# Suivi\n- Ancien', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda *_: pytest.fail('Aucune IA')))
    service.enable_history(str(root))
    original = framing_sources.relever
    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        path.write_text('# Suivi\n- Nouveau', encoding='utf-8')
        service.refresh_history(str(root))
        return result
    monkeypatch.setattr(framing_sources, 'relever', changed)
    monkeypatch.setattr(service, '_lire_exigences', lambda *_a, **_kw: pytest.fail('Aucune classification'))
    with pytest.raises(ValueError, match='révision'):
        service.reflect(service.project, str(root), "Reprendre l'existant : chantiers.")
    assert not desk.store.framings(service.project)


def test_reprise_refuses_changed_revision_after_classification_before_cadrage(desk, monkeypatch):
    root, prompts = desk.root, []
    path = root / 'TASKS.md'
    path.write_text('# Suivi\n- Ancien', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail'])))
    service.enable_history(str(root))
    def changed(*_a, **_kw):
        path.write_text('# Suivi\n- Nouveau', encoding='utf-8')
        service.refresh_history(str(root))
        return None
    monkeypatch.setattr(service, '_lire_exigences', changed)
    with pytest.raises(ValueError, match='révision'):
        service.reflect(service.project, str(root), "Reprendre l'existant : chantiers.")
    assert not desk.store.framings(service.project) and not prompts


def test_reprise_transmits_changed_long_row_without_truncating_the_decisive_end(desk):
    root, prompts = desk.root, []
    path = root / 'TASKS.md'
    prefix = 'Exigence longue. ' * 35
    path.write_text('# Suivi\n- ' + prefix + 'Valeur de référence A.', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail'])))
    service.enable_history(str(root))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    assert 'Valeur de référence A.' in prompts[-1].split('"releve": "')[1].split('", "')[0]
    desk.store.decide_framing(first, 'approved', 'U', 'ok')
    path.write_text('# Suivi\n- ' + prefix + 'Valeur de référence B.', encoding='utf-8')
    service.reflect(service.project, str(root), idea)
    assert 'Valeur de référence B.' in prompts[-1].split('"releve": "')[1].split('", "')[0]
    assert len(prompts) == 2


@pytest.mark.parametrize('approved', [False, True])
def test_identical_partial_reprise_does_not_repay_when_no_new_row_can_fit(desk, monkeypatch, approved):
    import framing_sources
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- ' + 'Exigence longue. ' * 100 + '\n- Point court\n', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: _reprise_accounted_frame(prompts, c, p)))
    service.enable_history(str(root))
    original = framing_sources.relever
    monkeypatch.setattr(framing_sources, 'relever', lambda *args, **kwargs: original(
        *args, **kwargs, max_chars=350))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    if approved:
        desk.store.decide_framing(first, 'approved', 'U', 'ok')
    assert service._lire_manifeste(service.project)['releve_incomplet'] == ['TASKS.md']
    assert service.reprise_inchangee(service.project, str(root)) is None
    again = service.reflect(service.project, str(root), idea)
    assert again == first and len(prompts) == 1
    assert service.reprise_inchangee(service.project, str(root)) is None  # never upgraded to complete proof
    assert 'incomplet' in service.activite_reflexion.lower()


def test_different_request_is_not_discarded_by_partial_reprise_cache(desk, monkeypatch):
    import framing_sources
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- ' + 'Exigence longue. ' * 100 + '\n- Point court\n', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail'])))
    service.enable_history(str(root))
    original = framing_sources.relever
    monkeypatch.setattr(framing_sources, 'relever', lambda *args, **kwargs: original(
        *args, **kwargs, max_chars=350))
    first = service.reflect(service.project, str(root), "Reprendre l'existant : chantiers.")
    second = service.reflect(service.project, str(root), "Reprendre l'existant : priorités.")
    assert second != first and len(prompts) == 2


@pytest.mark.parametrize('approved', [False, True])
def test_complete_reprise_cache_does_not_ignore_a_different_request(desk, approved):
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- Point court\n', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail'])))
    service.enable_history(str(root))
    first = service.reflect(service.project, str(root), "Reprendre l'existant : chantiers.")
    if approved:
        desk.store.decide_framing(first, 'approved', 'U', 'ok')
    second = service.reflect(service.project, str(root), "Reprendre l'existant : priorités uniquement.")
    assert second != first and len(prompts) == 2


@pytest.mark.parametrize('partial', [False, True])
def test_reprise_cache_does_not_bypass_a_new_strict_free_choice(desk, monkeypatch, partial):
    import framing_sources
    from agents import AgentError
    root, prompts = desk.root, []
    text = '# Suivi\n- Point court\n'
    if partial:
        text += '- ' + 'Exigence longue. ' * 100
        original = framing_sources.relever
        monkeypatch.setattr(framing_sources, 'relever', lambda *args, **kwargs: original(
            *args, **kwargs, max_chars=350))
    (root / 'TASKS.md').write_text(text, encoding='utf-8')
    paid = Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | ajouter | - | Travail']))
    service = desk(paid)
    service.enable_history(str(root))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    assert desk.store.framings(service.project)[-1]['gratuit'] != 'exigence'
    with pytest.raises(AgentError, match='Aucune IA payante'):
        service.reflect(service.project, str(root), idea, choix_gratuit=(idea, 'exigence'))
    assert len(prompts) == 1 and len(desk.store.framings(service.project)) == 1
    assert desk.store.framings(service.project)[0]['id'] == first


def test_reprise_records_new_free_choice_and_then_reuses_only_that_choice(desk):
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- Point court\n', encoding='utf-8')
    free = Scripted('dev', frame=lambda c, p: _reprise_accounted_frame(prompts, c, p))
    free.subscription = False
    service = desk(free)
    service.pool.set_enabled(free.id, True)
    service.pool.set_coordinator(free.id)
    service.enable_history(str(root))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    second = service.reflect(service.project, str(root), idea, choix_gratuit=(idea, 'exigence'))
    assert first != second and len(prompts) == 2
    assert desk.store.framings(service.project)[-1]['gratuit'] == 'exigence'
    assert service.reflect(service.project, str(root), idea, choix_gratuit=(idea, 'exigence')) == second
    assert len(prompts) == 2


def test_reprise_revisits_only_an_omitted_row_without_repaying_covered_rows(desk):
    import json
    from framing_sources import relever, empreinte
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- Livrable A\n- Livrable B\n', encoding='utf-8')
    def frame(cwd, prompt):
        data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
        survey = data.get('releve', '')
        prompts.append(survey)
        chosen = 'Livrable A' if len(prompts) == 1 else 'Livrable B'
        rid = next(line.split(' ', 1)[0] for line in survey.splitlines() if chosen in line)
        return framing(lots=[], method=[f'route | ajouter | {rid} | {chosen}'])
    service = desk(Scripted('dev', frame=frame))
    service.enable_history(str(root))
    service.refresh_history(str(root))
    idea = "Reprendre l'existant : chantiers."
    first = service.reflect(service.project, str(root), idea)
    ids = {e['texte']: empreinte(e) for e in relever(root)['elements'].values()}
    manifest = service._lire_manifeste(service.project)
    assert ids['Livrable A'] in manifest['releve'] and ids['Livrable B'] not in manifest['releve']
    assert manifest.get('releve_omis') == ['TASKS.md']
    desk.store.decide_framing(first, 'approved', 'U', 'ok')
    assert service.reprise_inchangee(service.project, str(root)) is None
    second = service.reflect(service.project, str(root), idea)
    assert second != first and len(prompts) == 2
    assert 'Livrable A' not in prompts[-1] and 'Livrable B' in prompts[-1]
    manifest = service._lire_manifeste(service.project)
    assert not manifest['releve_omis'] and ids['Livrable B'] in manifest['releve']
    assert service.reflect(service.project, str(root), idea) == second and len(prompts) == 2


def test_reprise_does_not_cache_invalid_survey_reference_as_covered(desk):
    root, prompts = desk.root, []
    (root / 'TASKS.md').write_text('# Suivi\n- Point non établi\n', encoding='utf-8')
    service = desk(Scripted('dev', frame=lambda c, p: prompts.append(p) or framing(
        lots=[], method=['route | modifier | M999 ; R2 | Cible inexistante'])))
    service.enable_history(str(root))
    first = service.reflect(service.project, str(root), "Reprendre l'existant : chantiers.")
    row = next(r for r in desk.store.framings(service.project) if r['id'] == first)
    assert any('oubliée' in n for n in row['payload']['assumptions'])
    assert service._lire_manifeste(service.project).get('releve_omis') == ['TASKS.md']
    assert service.reprise_inchangee(service.project, str(root)) is None


def test_mission_reference_preserves_exact_documentary_rule_and_its_budget(tmp_path):
    desk = CoordinationService.__new__(CoordinationService)
    words = 'La passerelle refuse toute connexion sans jeton et sans exception.'
    rule = {'id': 'M91', 'phase': 'exigences', 'state': 'ouvert', 'text': 'Sécuriser la passerelle',
            'enonces': [{'etat': 'reprise', 'cle': 'e1', 'texte': words, 'source': 'SECURITE.md', 'ligne': 4, 'section': 'Règles'}]}
    routes = [{'id': f'M{n}', 'phase': 'route', 'state': 'ouvert',
               'text': f'Sujet {n} ' + 'remplissage ' * 60} for n in range(1, 60)]
    routes.append({'id': 'M90', 'phase': 'route', 'state': 'ouvert', 'text': 'Export tableur avec accents'})
    items = [rule, *routes]
    desk.method = lambda project_id, idea='', limit=None: {'items': items,
            'text': method.as_text(items, [], idea=idea, limit=limit)}
    _sans_lecons(desk, tmp_path)
    text = desk._mission_reference('p', {'objective': 'Export tableur', 'lots': ['Garder les accents']})
    assert words + ' [SECURITE.md:4]' in text
    assert 'Export tableur avec accents' in text and 'non transmis' in text
    assert len(text) <= method.MISSION_REFERENCE_MAX


def test_preparing_mission_uses_current_documentary_context_not_old_exception(tmp_path):
    import inspect
    import exigences
    desk = CoordinationService.__new__(CoordinationService)
    old, = exigences.enonces('A.md', '## Origine\n\nLa sécurité exige la vérification.', 'exigences')
    current, = exigences.enonces('A.md', '\n\n## Nouvelle rubrique\n\nLa sécurité exige la vérification.', 'exigences')
    item = {'id': 'M1', 'phase': 'exigences', 'state': 'ouvert', 'text': 'Vérifier',
            'enonces': [old | {'etat': 'reprise', 'sauf': 'Ancienne exception'}]}
    desk.method = lambda *_a, **_kw: {'items': [item], 'text': 'Référentiel'}
    desk._enonces = lambda *_: [current]
    _sans_lecons(desk, tmp_path)
    kwargs = {'root': 'repo'} if 'root' in inspect.signature(desk._mission_reference).parameters else {}
    text = desk._mission_reference('p', {'objective': 'Vérifier', 'lots': []}, **kwargs)
    assert f'La sécurité exige la vérification. [A.md:{current["ligne"]}]' in text
    assert 'contexte documentaire modifié' in text and 'Ancienne exception' not in text


def test_async_mission_wait_does_not_confuse_ci_slowness_with_a_business_failure():
    from types import SimpleNamespace
    class Thread:
        def __init__(self, completion):
            self.completion, self.waits, self.alive = completion, [], True
        def join(self, seconds):
            self.waits.append(seconds)
            if seconds >= self.completion:
                self.alive = False
        def is_alive(self):
            return self.alive

    slow = Thread(61)
    control = SimpleNamespace(stop=lambda: pytest.fail('A progressing mission must not be stopped early'))
    service = SimpleNamespace(_active={'r': (slow, control)}, runs=SimpleNamespace(events=lambda _: []))
    # Exercise the original synchronization policy on the reference copy.
    attendre = globals().get('_attendre_mission')
    if attendre is None:
        slow.join(60)
    else:
        attendre(service, 'r')
    assert not slow.is_alive()

    never, stopped = Thread(float('inf')), []
    service._active['r'] = (never, SimpleNamespace(stop=lambda: stopped.append('r')))
    with pytest.raises(pytest.fail.Exception, match='Mission non terminée'):
        attendre(service, 'r', timeout=1)
    assert stopped == ['r'] and never.waits[-1] == 15

def test_progress_presentation_classifies_unproven_history_as_work_to_verify(desk):
    service=desk(Scripted('dev'))
    payload=framing(lots=[],method=[
        'route | ajouter | @a ; acquis ; preuve validé en jeu | Acquis déclaré [TASKS.md]',
        'route | ajouter | @b ; acquis ; preuve simulé | Simulation à vérifier [TASKS.md]',
        'route | ajouter | @c ; état non précisé | Inconnu [TASKS.md]',
        'route | ajouter | @d ; acquis ; plus tard | Ensuite [TASKS.md]'])
    fid=desk.store.add_framing(service.project,"Reprendre l'existant : tout",payload)
    desk.store.decide_framing(fid,'approved','test','accord')
    result=service.structure(service.project)
    av=result['avancement'];ui=av['presentation']
    assert av['historiques']==2 and av['sans_essai_reel']==1 and av['projet_pct']==67
    assert (ui['total'],ui['historiques'],ui['a_tester'],ui['ouvertes'])==(3,1,1,2)
    assert ui['projet_pct']==33 and ui['prouvees']==0 and ui['plus_tard']==1
    assert sum(ui['par_etat'].values())==ui['total']
    nodes={}; stack=list(result['nodes'])
    while stack:
        node=stack.pop();nodes[node['id']]=node;stack.extend(node['children'])
    matching=[n for n in nodes.values() if 'Simulation à vérifier' in n.get('label','')]
    assert len(matching)==1 and matching[0]['pilotage']['etat']=='à vérifier'
    assert result['next_id']==matching[0]['id']
    from ai_coordinator_gui.views.dashboard_view import travail_texte
    summary=travail_texte(av)
    assert '1 à tester ou intégrer' in summary and '1 réalisée selon vos documents' in summary
