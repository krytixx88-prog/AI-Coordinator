"""Interleavings reproductibles du registre et de la sélection, sans IA ni Qt."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, current_thread
from unittest.mock import patch

from ai_coordinator_gui.services.project_store import ProjectStore
from ai_coordinator_gui.viewmodels import CoordinatorViewModel


def test_ancienne_lecture_ne_reselectionne_pas_le_premier_projet(tmp_path):
    store = ProjectStore(tmp_path / "registre.json")
    vm = CoordinatorViewModel(project_store=store)
    first = vm.add_project(name="Premier", root_path=str(tmp_path / "premier"))
    loaded, release = Event(), Event()
    real_load = store.load

    def stale_load():
        result = real_load()
        if current_thread().name.startswith("lecture"):
            loaded.set()
            assert release.wait(5)
        return result

    with patch.object(store, "load", side_effect=stale_load), ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="lecture") as reading, ThreadPoolExecutor(max_workers=1) as selecting:
        old = reading.submit(vm.list_projects)
        try:
            assert loaded.wait(5)
            chosen = selecting.submit(vm.add_project, name="Second", root_path=str(tmp_path / "second"))
            # Sans protection, l'ajout peut passer devant la lecture déjà effectuée.
            try:
                chosen.result(timeout=0.5)
            except TimeoutError:
                pass
        finally:
            release.set()
        old.result(timeout=5)
        second = chosen.result(timeout=5)
    assert first.project_id != second.project_id
    assert vm.active_project_id == second.project_id
    assert vm.get_active_project().project_id == second.project_id


def test_deux_ecritures_ne_perdent_pas_un_projet(tmp_path):
    store = ProjectStore(tmp_path / "registre.json")
    first = store.add_project(name="Premier", root_path=str(tmp_path / "premier"))
    loaded, release = Event(), Event()
    real_open = store._ouvrir

    def stale_open():
        result = real_open()
        if current_thread().name.startswith("cadrage"):
            loaded.set()
            assert release.wait(5)
        return result

    with patch.object(store, "_ouvrir", side_effect=stale_open), ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="cadrage") as framing, ThreadPoolExecutor(max_workers=1) as adding:
        link = framing.submit(store.set_coordination_id, first.project_id, "cadrage-premier")
        try:
            assert loaded.wait(5)
            chosen = adding.submit(store.add_project, name="Second", root_path=str(tmp_path / "second"))
            try:
                chosen.result(timeout=0.5)
            except TimeoutError:
                pass
        finally:
            release.set()
        link.result(timeout=5)
        second = chosen.result(timeout=5)
    records = {r.project_id: r for r in store.load()[0]}
    assert set(records) == {first.project_id, second.project_id}
    assert records[first.project_id].coordination_id == "cadrage-premier"
    assert store.get_last_selected_project_id() == second.project_id


def test_lecture_temporairement_illisible_preserve_selection(tmp_path):
    store = ProjectStore(tmp_path / "registre.json")
    vm = CoordinatorViewModel(project_store=store)
    project = vm.add_project(name="Projet", root_path=str(tmp_path / "projet"))
    with patch.object(store, "load", return_value=([], "Registre temporairement indisponible")):
        assert vm.list_projects() == []
        assert vm.active_project_id == project.project_id
    assert vm.get_active_project().project_id == project.project_id
