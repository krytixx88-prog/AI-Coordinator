from unittest.mock import patch
import subprocess

import pytest
from PySide6.QtWidgets import QApplication, QInputDialog

from ai_coordinator_gui.services.project_store import ProjectStore
from ai_coordinator_gui.viewmodels import CoordinatorViewModel
from ai_coordinator_gui.widgets.add_project import AddProjectDialog
from ai_coordinator_gui.widgets.dialogs import ProjectDialog


@pytest.fixture
def vm(tmp_path):
    _app = QApplication.instance() or QApplication([])  # keep the Qt application alive
    model = CoordinatorViewModel(project_store=ProjectStore(tmp_path / "registre.json"))
    yield model


def make_folder(path):
    path.mkdir()
    (path / "README.md").write_text("# Projet fictif\n", encoding="utf-8")
    return path


def make_repo(path):
    make_folder(path)
    subprocess.run(["git", "-C", str(path), "init", "-q"], check=True)
    return path


def test_import_parent_requires_explicit_child_before_reading(vm, tmp_path):
    parent = make_folder(tmp_path / "ensemble")
    code = make_repo(parent / "application")
    (parent / "sauvegardes").mkdir()
    dialog = AddProjectDialog(vm, "importer")
    dialog.import_folder.setText(str(parent))
    with patch.object(QInputDialog, "getItem", return_value=(f"Dossier : {code.name}", True)) as choose, \
            patch.object(vm, "discover_project", wraps=vm.discover_project) as discover:
        dialog.discover()
    choose.assert_called_once()
    discover.assert_called_once_with(str(code))
    assert dialog._found.root_path == str(code)
    dialog.save_btn.click()
    assert vm.get_active_project().root_path == str(code)
    assert (parent / "sauvegardes").is_dir()


def test_import_parent_cancel_never_reads_or_registers(vm, tmp_path):
    parent = make_folder(tmp_path / "ensemble")
    make_repo(parent / "application")
    dialog = AddProjectDialog(vm, "importer")
    dialog.import_folder.setText(str(parent))
    with patch.object(QInputDialog, "getItem", return_value=("", False)), \
            patch.object(vm, "discover_project", wraps=vm.discover_project) as discover:
        dialog.discover()
        dialog._import("")
    discover.assert_not_called()
    assert dialog._found is None and not dialog.save_btn.isEnabled()
    assert vm.list_projects() == []


def test_blank_folder_clears_previous_discovery(vm, tmp_path):
    old = make_folder(tmp_path / "ancien")
    dialog = AddProjectDialog(vm, "importer")
    dialog.import_folder.setText(str(old))
    dialog.discover()
    assert dialog._found
    dialog.import_folder.clear()
    dialog.discover()
    dialog._import("")
    assert dialog._found is None and not dialog.save_btn.isEnabled()
    assert vm.list_projects() == []


def test_store_new_root_never_inherits_old_git_or_executor(vm, tmp_path):
    old = make_folder(tmp_path / "ancien")
    new = make_folder(tmp_path / "nouveau")
    old_config = old / "executor.toml"
    old_config.write_text("branch = 'ancien'\n", encoding="utf-8")
    record = vm.add_project(name="Projet", root_path=str(old), config_path=str(old_config),
                            git_branch="ancien", git_commit="ancien-commit",
                            git_remote="https://example.invalid/ancien")
    vm.project_store.set_coordination_id(record.project_id, "ancienne-reference")
    vm.project_store.save_intent_draft(record.project_id, "idee")
    unchanged = vm.update_project(record.project_id, name="Renomme")
    assert unchanged.config_path == str(old_config) and unchanged.git_remote == record.git_remote
    changed = vm.update_project(record.project_id, name="Renomme", root_path=str(new))
    assert (changed.config_path, changed.git_branch, changed.git_commit,
            changed.git_remote, changed.coordination_id) == ("", "", "", "", "")
    assert vm.project_store.get_intent_draft(record.project_id) == "idee"
    assert old_config.is_file()


def test_edit_path_after_discovery_uses_only_new_metadata(vm, tmp_path):
    old = make_folder(tmp_path / "ancien")
    cfg = old / "executor.toml"
    cfg.write_text("branch = 'ancien'\n", encoding="utf-8")
    record = vm.add_project(name="Projet", root_path=str(old), config_path=str(cfg),
                            git_remote="https://example.invalid/ancien")
    new = make_folder(tmp_path / "nouveau")
    dialog = ProjectDialog(vm, existing=record)
    dialog._run_discovery()
    dialog.folder_edit.setText(str(new))
    dialog._on_save()
    assert dialog.result() == dialog.DialogCode.Accepted
    values = dialog.get_values()
    assert values["root_path"] == str(new)
    assert values["config_path"] == ""
    assert dialog._discovery.root_path == str(new)
    assert vm.list_projects()[0].root_path == str(old)  # dialog only, no implicit write

def test_parent_can_be_a_deliberate_operation_scope(vm, tmp_path):
    parent = make_folder(tmp_path / "ensemble")
    make_repo(parent / "application")
    dialog = AddProjectDialog(vm, "importer")
    dialog.import_folder.setText(str(parent))
    dialog.import_kind.setCurrentIndex(dialog.import_kind.findData("operation"))
    def choose(_parent, _title, _label, options, *_args):
        return options[-1], True
    with patch.object(QInputDialog, "getItem", side_effect=choose) as select:
        dialog.discover()
        dialog.save_btn.click()
    select.assert_called_once()
    record = vm.get_active_project()
    assert record.root_path == str(parent) and record.kind == "operation"


def test_direct_git_root_is_not_replaced_by_nested_git(vm, tmp_path):
    root = make_repo(tmp_path / "monorepo")
    make_repo(root / "module")
    dialog = AddProjectDialog(vm, "importer")
    dialog.import_folder.setText(str(root))
    with patch.object(QInputDialog, "getItem") as select:
        dialog.discover()
    select.assert_not_called()
    assert dialog._found.root_path == str(root)


def test_edit_cancelled_scope_selection_does_not_accept(vm, tmp_path):
    old = make_folder(tmp_path / "ancien")
    parent = make_folder(tmp_path / "ensemble")
    make_repo(parent / "application")
    record = vm.add_project(name="Projet", root_path=str(old))
    dialog = ProjectDialog(vm, existing=record)
    dialog.folder_edit.setText(str(parent))
    with patch.object(QInputDialog, "getItem", return_value=("", False)), \
            patch.object(vm, "discover_project", wraps=vm.discover_project) as discover:
        dialog._on_save()
    discover.assert_not_called()
    assert dialog.result() == dialog.DialogCode.Rejected
    assert vm.list_projects()[0].root_path == str(old)


def test_discovery_only_reads_bounded_local_readme_and_ignores_external_links(tmp_path):
    from ai_coordinator_gui.services.project_discovery import discover_project, scope_candidates
    root = tmp_path / "racine"
    root.mkdir()
    external = make_repo(tmp_path / "externe")
    try:
        (root / "README.md").symlink_to(external / "README.md")
        (root / "executor.toml").symlink_to(external / "README.md")
        (root / "lien").symlink_to(external, target_is_directory=True)
    except OSError:
        pytest.skip("Liens symboliques non autorises sur ce poste")
    assert scope_candidates(root) == ()
    found = discover_project(root)
    assert found.description == "" and found.config_candidates == ()


def test_edit_cannot_erase_existing_folder_accidentally(vm, tmp_path):
    old = make_folder(tmp_path / "ancien")
    cfg = old / "executor.toml"
    cfg.write_text("branch = 'ancien'\n", encoding="utf-8")
    record = vm.add_project(name="Projet", root_path=str(old), config_path=str(cfg))
    dialog = ProjectDialog(vm, existing=record)
    dialog.folder_edit.clear()
    dialog._on_save()
    assert dialog.result() == dialog.DialogCode.Rejected
