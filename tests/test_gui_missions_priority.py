from types import SimpleNamespace
from unittest.mock import patch
import pytest
from PySide6.QtWidgets import QApplication
from ai_coordinator_gui.views.missions_view import MissionsView

@pytest.mark.parametrize("states,expected", [
    ([("suspended", ("Suspendue", "vigilance")), ("attention", ("Votre décision est attendue", "vigilance"))], "1"),
    ([("running", ("En cours", "actif")), ("suspended", ("Bloquée", "bloque"))], "1"),
    ([("queued", ("En attente", "neutre")), ("running", ("En cours", "actif"))], "1"),
])
def test_default_uses_observed_project_priority_but_explicit_selection_wins(states, expected):
    app = QApplication.instance() or QApplication([])
    runs = [dict(id=str(n), state=state, created_at=100-n) for n,(state,_) in enumerate(states)]
    situations = {str(n): situation for n,(_,situation) in enumerate(states)}
    service = SimpleNamespace(runs=SimpleNamespace(runs=lambda _:runs),
                              closes=lambda _:[], _etat=lambda r:situations[r["id"]])
    vm = SimpleNamespace(coordination=service, get_active_project=lambda:SimpleNamespace(coordination_id="p",name="P"))
    with patch.object(MissionsView, "_tick"), patch.object(MissionsView, "_entree", lambda self,r:r["id"]), patch.object(MissionsView, "_selection_scope",return_value=None):
        view = MissionsView(vm)
        assert view._run_id == expected
        view.ouvrir("0")
        view.recharger()
        assert view._run_id == "0"
        view.deleteLater()
@pytest.mark.parametrize("states,presence,expected",[
    ([("queued", ("En attente", "neutre")), ("delivered", (None,None))], {"1":False}, "1"),
    ([("delivered", (None,None)), ("delivered", (None,None))], {"0":None,"1":False}, "1"),
    ([("suspended", ("Suspendue", "vigilance")), ("suspended", ("Suspendue", "vigilance"))], {}, "0"),
])
def test_default_deliveries_before_waiting_but_unknown_not_declared_absent(states,presence,expected):
    app = QApplication.instance() or QApplication([])
    runs = [dict(id=str(n), state=state, created_at=100-n) for n,(state,_) in enumerate(states)]
    situations = {str(n): situation for n,(_,situation) in enumerate(states)}
    service = SimpleNamespace(runs=SimpleNamespace(runs=lambda _:runs),
                              closes=lambda _:[], _etat=lambda r:situations[r["id"]],
                              _dans_le_projet=lambda r:presence[r["id"]])
    vm = SimpleNamespace(coordination=service,get_active_project=lambda:SimpleNamespace(coordination_id="p",name="P"))
    with patch.object(MissionsView,"_tick"),patch.object(MissionsView,"_entree",lambda self,r:r["id"]),patch.object(MissionsView,"_selection_scope",return_value=None):
        view=MissionsView(vm)
        assert view._run_id==expected
        view.choice.setCurrentIndex(view.choice.findData("0"))
        view.recharger()
        assert view._run_id=="0"
        view.deleteLater()
