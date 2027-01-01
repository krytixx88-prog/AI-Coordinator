"""The cleanup dialog must not offer operations without an eligible selection."""
import time
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from ai_coordinator_gui.views.workspace_dialogs import CleanupDialog
from cleanup import REBUILD, PROTECTED


class Quarantine:
    rows = ()
    def held(self, root):
        return list(self.rows)


class Service:
    def __init__(self):
        self.quarantine = Quarantine()
    def scan_local(self, root):
        return [
            {'name': 'cache', 'kind': 'fichier', 'size': 7, 'mtime': 0, 'use': 'reproductible',
             'risk': 'Faible', 'category': REBUILD},
            {'name': 'conf', 'kind': 'fichier', 'size': 10, 'mtime': 0, 'use': 'Réglages',
             'risk': 'Outils ou projet mal configurés : conserver', 'category': PROTECTED},
        ]


def _wait(view, app):
    end = time.monotonic() + 10
    while view._runner.busy() or not view.found.topLevelItemCount():
        app.processEvents()
        assert time.monotonic() < end
        time.sleep(.02)
    app.processEvents()


def test_cleanup_actions_require_selection_and_show_risk_full(tmp_path):
    app = QApplication.instance() or QApplication([])
    service = Service()
    dialog = CleanupDialog(service, str(tmp_path))
    try:
        _wait(dialog, app)
        assert not dialog.isolate_btn.isEnabled()
        assert not dialog.restore_btn.isEnabled() and not dialog.delete_btn.isEnabled()
        dialog.found.topLevelItem(0).setCheckState(0, Qt.CheckState.Checked)
        assert dialog.isolate_btn.isEnabled()
        dialog.unknown.setChecked(True)
        protected = dialog.found.topLevelItem(1)
        assert not bool(protected.flags() & Qt.ItemFlag.ItemIsUserCheckable)
        assert protected.toolTip(4) == 'Outils ou projet mal configurés : conserver'
        service.quarantine.rows = ({'id':'q1','name':'cache','kind':'fichier','size':7,'at':time.time()},)
        dialog._show_held()
        assert not dialog.restore_btn.isEnabled() and not dialog.delete_btn.isEnabled()
        dialog.held.setCurrentItem(dialog.held.topLevelItem(0))
        assert dialog.restore_btn.isEnabled() and dialog.delete_btn.isEnabled()
        dialog.held.clearSelection()
        assert not dialog.restore_btn.isEnabled() and not dialog.delete_btn.isEnabled()
    finally:
        _wait(dialog, app)
        dialog.reject()