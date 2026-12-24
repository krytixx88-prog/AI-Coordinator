"""Un échec de lecture ou une fermeture n'efface jamais ce qui était enregistré."""
import json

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
    desk.plan_control('m', 1.0)

    def vanish(*_):
        raise cut
    desk.engine.deepen = vanish
    with pytest.raises(cut):
        desk.run_control('m')
    again = service()                            # opened again
    assert again.planned_control('m') and again._read('controles-prevus.json')['m']['essais'] == 1
    again.engine.deepen = lambda *_: True
    assert again.run_control('m') and again.planned_control('m') is None


def test_a_control_cut_every_time_stops_after_its_attempts(tmp_path, monkeypatch):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    from test_orchestrator import Scripted
    desk = CoordinationService(Store(tmp_path / 'c.db'), tmp_path / 'donnees', [Scripted('a')], tmp_path / 'cat.db')
    monkeypatch.setattr(desk.runs, 'run', lambda _id: {'state': 'delivered', 'review': None})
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
