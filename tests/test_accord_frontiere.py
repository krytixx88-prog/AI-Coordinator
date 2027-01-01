"""Race at the last boundary of authorizing a following mission (no agents run)."""
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from test_enchainement import Chef, _cadrage, _relecteur, bureau, objectif  # noqa:F401


def test_withdrawal_after_lookup_before_run_creation(objectif, monkeypatch):  # noqa: F811 - imported pytest fixture
    service, first, second_frame, objective, started = _prepare(objectif, monkeypatch)
    original = service._poursuivre
    happened = []
    def interrupted(*a, **k):
        found = original(*a, **k)
        if found is not None:
            service.arreter_suite(first)
            happened.append(first)
        return found
    monkeypatch.setattr(service, '_poursuivre', interrupted)
    with pytest.raises(ValueError, match='arrêté'):
        service.confirm(second_frame, service.projet, str(service.racine), 'auto', accord=objective['accord'])
    assert happened == [first]
    assert service.runs.run_for_framing(second_frame) is None
    assert started == [first]
    assert 'Vous avez arrêté' in service.dit_objectif(service.runs.run(first))


def _prepare(factory, monkeypatch):
    service = factory(Chef(), _relecteur())
    started = []
    monkeypatch.setattr(service, 'start', lambda rid: started.append(rid))
    first_frame = service.store.add_framing(service.projet, 'Calc puis x', _cadrage('Calc', ['Écrire x.py']))
    first = service.confirm(first_frame, service.projet, str(service.racine), 'auto', enchainer=True)
    service.runs.update_run(first, state='delivered')
    goal = service.runs.run(first)['tools']['objectif']
    second = service.store.add_framing(service.projet, service._demande_suite(goal), _cadrage('Écrire x.py'))
    return service, first, second, goal, started


def test_withdrawal_wins_before_launch_lock(objectif, monkeypatch):  # noqa: F811 - imported pytest fixture
    service, first, second, goal, started = _prepare(objectif, monkeypatch)
    ready, proceed = threading.Event(), threading.Event()
    old = service._personnelle
    def pause(*a, **k):
        value = old(*a, **k)
        ready.set()
        assert proceed.wait(5)
        return value
    monkeypatch.setattr(service, '_personnelle', pause)
    with ThreadPoolExecutor(1) as pool:
        running = pool.submit(service.confirm, second, service.projet, str(service.racine), 'auto', accord=goal['accord'])
        try:
            assert ready.wait(5)
            service.arreter_suite(first)
        finally:
            proceed.set()
        with pytest.raises(ValueError, match='arrêté'):
            running.result(5)
    assert service.runs.run_for_framing(second) is None
    assert next(f for f in service.store.framings(service.projet) if f['id'] == second)['decision'] is None
    assert started == [first]
    service._note_objectif(first, 'Autre fin tardive', fin=True)
    assert 'Vous avez arrêté' in service.dit_objectif(service.runs.run(first))


def test_launch_wins_reports_no_successful_withdrawal(objectif, monkeypatch):  # noqa: F811 - imported pytest fixture
    service, first, second, goal, started = _prepare(objectif, monkeypatch)
    inside, withdraw_called, proceed = threading.Event(), threading.Event(), threading.Event()
    old = service.engine.create
    def pause(*a, **k):
        inside.set()
        assert proceed.wait(5)
        return old(*a, **k)
    def withdraw():
        withdraw_called.set()
        return service.arreter_suite(first)
    monkeypatch.setattr(service.engine, 'create', pause)
    with ThreadPoolExecutor(2) as pool:
        running = pool.submit(service.confirm, second, service.projet, str(service.racine), 'auto', accord=goal['accord'])
        try:
            assert inside.wait(5)
            attempt = pool.submit(withdraw)
            assert withdraw_called.wait(5)
        finally:
            proceed.set()
        successor = running.result(5)
        with pytest.raises(ValueError, match='lancée entre-temps'):
            attempt.result(5)
    assert started == [first, successor]
    assert service.runs.run(first)['tools']['objectif']['suivie'] == successor
    assert service.runs.run_for_framing(second)['id'] == successor
    assert 'Vous avez arrêté' not in service.dit_objectif(service.runs.run(first))


def test_wrong_agreement_is_not_approval(objectif, monkeypatch):  # noqa: F811 - imported pytest fixture
    service, first, second, goal, started = _prepare(objectif, monkeypatch)
    with pytest.raises(ValueError):
        service.confirm(second, service.projet, str(service.racine), 'auto', accord='not-the-agreement')
    assert service.runs.run_for_framing(second) is None
    assert next(f for f in service.store.framings(service.projet) if f['id'] == second)['decision'] is None
    assert started == [first]
