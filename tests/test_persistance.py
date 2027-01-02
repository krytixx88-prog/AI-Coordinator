"""Un échec de lecture ou une fermeture n'efface jamais ce qui était enregistré."""

import threading
import time

import pytest

from ai_coordinator_gui.models import ProjectRecord
from ai_coordinator_gui.services.project_store import ProjectStore, ProjectStoreError


def store(tmp_path, *names):
    path = tmp_path / 'projects.json'
    kept = ProjectStore(path)
    kept.save([ProjectRecord.from_dict({'project_id': n, 'name': n, 'root_path': str(tmp_path / n)}) for n in names])
    return path, kept


@pytest.mark.parametrize('action', ['select', 'draft', 'save'])
def test_a_damaged_project_list_is_set_aside_never_erased(tmp_path, action):
    path, kept = store(tmp_path, 'un', 'deux')
    whole = path.read_text(encoding='utf-8')
    path.write_text(whole[:-40], encoding='utf-8')
    assert kept.load()[0] == [] and 'illisible' in kept.load()[1]
    {'select': lambda: kept.set_last_selected_project_id('un'), 'draft': lambda: kept.save_intent_draft('un', 'texte'),
     'save': lambda: kept.save([])}[action]()
    aside = list(tmp_path.glob('projects.json.abime-*'))
    assert [p.read_text(encoding='utf-8') for p in aside] == [whole[:-40]]


def test_a_project_list_only_locked_is_left_untouched(tmp_path, monkeypatch):
    path, kept = store(tmp_path, 'un', 'deux')
    whole, real_text, real_bytes = path.read_text(encoding='utf-8'), type(path).read_text, type(path).read_bytes
    refuse = lambda real: lambda self, *a, **k: (_ for _ in ()).throw(PermissionError('occupé')) if self == path else real(self, *a, **k)
    monkeypatch.setattr(type(path), 'read_text', refuse(real_text))
    monkeypatch.setattr(type(path), 'read_bytes', refuse(real_bytes))
    kept.set_last_selected_project_id('un')      # a comfort: no error, and above all nothing erased
    with pytest.raises(ProjectStoreError, match='Rien n.a été effacé'):
        kept.add_project(name='trois', root_path=str(tmp_path))
    from ai_coordinator_gui.viewmodels import CoordinatorViewModel
    assert not CoordinatorViewModel(project_store=kept).save_intent_draft('un', 'texte').saved
    monkeypatch.undo()
    assert path.read_text(encoding='utf-8') == whole


def test_a_list_released_between_two_reads_is_not_taken_for_damaged(tmp_path, monkeypatch):
    path, kept = store(tmp_path, 'un')
    real, calls = type(path).read_text, []

    def once(self, *a, **k):
        if self == path and not calls:
            calls.append(1)
            raise PermissionError('occupé')
        return real(self, *a, **k)
    monkeypatch.setattr(type(path), 'read_text', once)
    kept.add_project(name='deux', root_path=str(tmp_path))
    assert len(kept.load()[0]) == 2 and not list(tmp_path.glob('*.abime-*'))


def test_a_file_that_is_not_a_project_list_is_also_kept_aside(tmp_path):
    path = tmp_path / 'projects.json'
    path.write_text('{"projects": "autre chose"}', encoding='utf-8')
    ProjectStore(path).add_project(name='un', root_path=str(tmp_path))
    assert [p.read_text(encoding='utf-8') for p in tmp_path.glob('*.abime-*')] == ['{"projects": "autre chose"}']
    assert [r.name for r in ProjectStore(path).load()[0]] == ['un']


@pytest.mark.parametrize('cut', [KeyboardInterrupt, OSError])
def test_a_planned_control_survives_a_closure_during_it(tmp_path, cut):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    from test_orchestrator import Scripted

    def service():
        return CoordinationService(Store(tmp_path / 'c.db'), tmp_path / 'donnees', [Scripted('a')], tmp_path / 'cat.db')
    desk = service()
    run = {'state': 'delivered', 'review': None, 'head_sha': 'a' * 40, 'base_sha': 'b' * 40, 'project_id': 'p'}
    desk.runs.run = lambda _: run
    desk.plan_control('m', 1.0)

    def vanish(*_, guard):
        guard(run)
        raise cut
    desk.engine.deepen = vanish
    with pytest.raises(cut):
        desk.run_control('m')
    again = service()                            # opened again
    again.runs.run = lambda _: run
    assert again.planned_control('m') and again._read('controles-prevus.json')['m']['essais'] == 1
    again.engine.deepen = lambda *_, guard: guard(run) or True
    again.engine.independent = lambda _: ([object()], '')
    again.pool.eligible = lambda **_: []
    ticket = again.control_due(time.time() + 1)
    assert ticket.attempts == 1 and again.run_control('m', scheduled=ticket)
    assert again.planned_control('m') is None


def test_a_control_cut_every_time_stops_after_its_attempts(tmp_path, monkeypatch):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    from test_orchestrator import Scripted
    desk = CoordinationService(Store(tmp_path / 'c.db'), tmp_path / 'donnees', [Scripted('a')], tmp_path / 'cat.db')
    monkeypatch.setattr(desk.runs, 'run', lambda _id: {'state': 'delivered', 'review': None, 'head_sha': 'a' * 40, 'base_sha': 'b' * 40, 'project_id': 'p'})
    said = []
    monkeypatch.setattr(desk.runs, 'event', lambda _id, message: said.append(message))
    desk.plan_control('m', 1.0, desk.MAX_CONTROLES)
    assert desk.control_due() is None and desk.planned_control('m') is None and 'plus programmé' in said[0]


def test_a_search_that_failed_is_not_an_absence(tmp_path, monkeypatch):
    import subprocess

    import workspace
    run = lambda *a: subprocess.run(['git', '-C', str(tmp_path), *a], check=True, capture_output=True)
    run('init', '-q')
    (tmp_path / 'test_a.py').write_text('x = 1')
    run('add', 'test_a.py')
    run('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'a')
    assert '(aucun trouvé)' in workspace._tests(tmp_path, None)
    assert 'inconnu' in workspace._tests(tmp_path / 'absent', None)


# ------------------------------------------------------------- databases: opening and daily copies

@pytest.fixture(autouse=True)
def _catalogue_isole(monkeypatch):
    # Each persistence test has its own catalogue; an external test runner's override must not share it.
    monkeypatch.delenv("AI_COORDINATOR_CATALOGUE", raising=False)


def test_catalogue_personnalise_supporte_son_nom_de_fichier(tmp_path, monkeypatch):
    import sqlite3
    from ai_coordinator_gui.app import bases_pretes
    from catalogue import Catalogue
    custom = tmp_path / "catalogue-essai.db"
    Catalogue(custom)
    monkeypatch.setenv("AI_COORDINATOR_CATALOGUE", str(custom))
    asked = []
    assert bases_pretes(tmp_path / "projects.json", lambda *a: asked.append(a) or "Quitter")
    assert not asked
    with sqlite3.connect(custom) as db:
        db.execute("PRAGMA user_version=999")
    assert not bases_pretes(tmp_path / "projects.json", lambda *a: asked.append(a) or "Quitter")
    assert "catalogue" in asked[0][0].lower()


def _bases(tmp_path):
    from catalogue import Catalogue
    from coordinator import Store
    from orchestrator import RunStore
    paths = [tmp_path / name for name in ('coordinator.db', 'missions.db', 'catalogue.db')]
    store = Store(paths[0])
    RunStore(paths[1]), Catalogue(paths[2])
    store.add_project('P', 'depot')
    return paths, store


def test_the_known_structures_are_those_really_created(tmp_path):
    import bases
    import sqlite3
    for path in _bases(tmp_path)[0]:
        db = sqlite3.connect(path)
        assert db.execute('PRAGMA user_version').fetchone()[0] == bases.NEWEST[path.name] and bases.problem(path, tmp_path) is None
        db.close()


def test_a_copy_is_made_once_a_day_only_when_something_changed(tmp_path):
    import bases
    paths, store = _bases(tmp_path)
    bases.save(paths, tmp_path, '2026-01-01')
    first = {p.name: p.read_bytes() for p in bases.folder(tmp_path).iterdir()}
    assert len(first) == 3
    store.add_project('Q', 'autre')
    bases.save(paths, tmp_path, '2026-01-01')       # same day: the copy already there is never replaced
    assert {p.name: p.read_bytes() for p in bases.folder(tmp_path).iterdir()} == first
    bases.save(paths, tmp_path, '2026-01-02')
    assert [d for d, _ in bases.copies(tmp_path, 'coordinator.db')] == ['2026-01-02', '2026-01-01']
    assert [d for d, _ in bases.copies(tmp_path, 'missions.db')] == ['2026-01-01']


def test_copies_are_bounded_and_nothing_else_is_ever_removed(tmp_path):
    import bases
    from datetime import date, timedelta
    paths, store = _bases(tmp_path)
    bases.folder(tmp_path).mkdir()
    mine = [bases.folder(tmp_path) / n for n in ('coordinator.db', 'coordinator-ma copie.db', 'notes.txt')]
    [p.write_text('à moi') for p in mine]
    days = [str(date(2026, 1, 1) + timedelta(n)) for n in range(70)]
    for n, day in enumerate(days):
        store.add_project(str(n), 'x')
        bases.save(paths[:1], tmp_path, day)
        kept = [d for d, _ in bases.copies(tmp_path, 'coordinator.db')]
        assert kept[0] == day and len(kept) <= bases.DAYS + bases.WEEKS
    assert kept[:7] == days[:-8:-1] and len(kept) == 11
    assert (date.fromisoformat(days[-1]) - date.fromisoformat(kept[-1])).days >= 21     # at least three weeks to notice a loss
    assert all(p.read_text() == 'à moi' for p in mine)


def test_a_damaged_base_never_replaces_nor_expels_a_good_copy(tmp_path):
    import bases
    paths, store = _bases(tmp_path)
    bases.save(paths, tmp_path, '2026-01-01')
    good = {p.name: p.read_bytes() for p in bases.folder(tmp_path).iterdir()}
    paths[0].write_bytes(b'ceci n est pas une base ' * 500)
    with pytest.raises(ValueError, match='impossible'):
        bases.save(paths, tmp_path, '2026-01-02')
    assert {p.name: p.read_bytes() for p in bases.folder(tmp_path).iterdir()} == good


def _damage(path, how):
    data = path.read_bytes()
    path.write_bytes({'texte': b'pas une base ' * 900, 'coupee': data[:len(data) // 2], 'vide': b'',
                      'milieu': data[:4096] + b'\xaa' * 8192 + data[12288:]}[how])


@pytest.mark.parametrize('how', ['texte', 'coupee', 'vide', 'milieu'])
@pytest.mark.parametrize('name', ['coordinator.db', 'missions.db', 'catalogue.db'])
def test_a_damaged_base_is_said_then_restored_with_agreement(tmp_path, name, how):
    import bases
    from ai_coordinator_gui.app import bases_pretes
    paths, _ = _bases(tmp_path)
    bases.save(paths, tmp_path, '2026-01-01')
    path = tmp_path / name
    _damage(path, how)
    broken, asked = path.read_bytes(), []
    answers = iter(['Quitter', 'Reprendre la sauvegarde'])

    def ask(title, text, details, choices):
        asked.append((title, text, details, choices))
        return next(answers)
    assert not bases_pretes(tmp_path / 'projects.json', ask) and path.read_bytes() == broken     # leaving changes nothing
    assert bases_pretes(tmp_path / 'projects.json', ask) and len(asked) == 2
    title, text, details, choices = asked[1]
    assert 'illisible' in title and '01/01/2026' in text and str(path) in details and choices[-1] == 'Quitter'
    assert not any(word in title + text for word in ('.db', 'SQL', 'database'))
    assert bases.problem(path, tmp_path) is None
    assert [p.read_bytes() for p in tmp_path.glob(name + '.abime-*') if not p.name.endswith(('-wal', '-shm'))] == [broken]


def test_without_any_copy_the_user_may_go_on_and_the_file_is_kept(tmp_path):
    from ai_coordinator_gui.app import bases_pretes
    paths, _ = _bases(tmp_path)
    _damage(paths[1], 'texte')
    assert bases_pretes(tmp_path / 'projects.json', lambda title, text, details, choices: choices[0])
    assert not paths[1].exists() and list(tmp_path.glob('missions.db.abime-*'))
    assert bases_pretes(tmp_path / 'projects.json', lambda *_: pytest.fail('plus rien à demander'))


def test_newer_or_busy_bases_are_told_apart_and_left_alone(tmp_path):
    import sqlite3
    from ai_coordinator_gui.app import bases_pretes
    paths, _ = _bases(tmp_path)
    db = sqlite3.connect(paths[1], isolation_level=None)
    db.execute('PRAGMA user_version=9')
    seen = []
    ask = lambda title, text, details, choices: seen.append((title, choices)) or 'Quitter'
    assert not bases_pretes(tmp_path / 'projects.json', ask)
    db.execute('PRAGMA user_version=5')
    db.execute('PRAGMA journal_mode=DELETE')
    db.execute('BEGIN EXCLUSIVE')
    assert not bases_pretes(tmp_path / 'projects.json', ask)
    db.execute('ROLLBACK')
    db.close()
    assert 'plus récente' in seen[0][0] and seen[0][1] == ('Quitter',) and 'autre programme' in seen[1][0]
    assert not list(tmp_path.glob('*.abime-*')) and bases_pretes(tmp_path / 'projects.json', ask)


def test_the_background_work_copies_once_and_a_failure_waits(tmp_path, monkeypatch):
    import bases
    from ai_coordinator_gui.services.coordination import CoordinationService
    paths, store = _bases(tmp_path)
    service = CoordinationService(store, tmp_path, agents=[], catalogue_path=paths[2])
    calls, real = [], bases.save
    monkeypatch.setattr(bases, 'save', lambda *a: calls.append(a) or (_ for _ in ()).throw(ValueError('disque plein')))
    with pytest.raises(ValueError):
        service.sauver_bases()
    service.sauver_bases()                                  # not again every minute
    assert len(calls) == 1
    monkeypatch.setattr(bases, 'save', lambda *a: calls.append(a) or real(*a))
    service._sauvees = ('', 0.0)
    service.sauver_bases(), service.sauver_bases()
    assert len(calls) == 2 and len(list(bases.folder(tmp_path).iterdir())) == 3


def test_deux_ecritures_simultanees_n_effacent_aucun_projet(tmp_path):
    """Un cadrage note son identifiant pendant que l'utilisateur ajoute un projet : les deux doivent rester."""
    kept = ProjectStore(tmp_path / 'projects.json')
    premier = kept.add_project(name='Un', root_path=str(tmp_path / 'un'))
    lu, ecrire, lente = threading.Event(), kept._write_raw, threading.current_thread()

    def pause(*args, **kwargs):
        if threading.current_thread() is not lente:
            lu.set()
            time.sleep(0.3)          # l'autre écriture a tout le temps de passer, si rien ne l'arrête
        ecrire(*args, **kwargs)
    kept._write_raw = pause
    fil = threading.Thread(target=kept.set_coordination_id, args=(premier.project_id, 'c1'))
    fil.start()
    assert lu.wait(10)
    kept.add_project(name='Deux', root_path=str(tmp_path / 'deux'))
    fil.join(10)
    records, _ = kept.load()
    assert {r.name: r.coordination_id for r in records} == {'Un': 'c1', 'Deux': ''}
