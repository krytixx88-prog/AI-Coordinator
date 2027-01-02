"""Parcours Projet dans la vraie fenêtre Qt ; états de mission simulés, sans appel IA."""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea
from ai_coordinator_gui.views.dashboard_view import DashboardView
from ai_coordinator_gui.theme import build_stylesheet
from test_gui_health import _dashboard_home, _workspace_data
from orchestrator import progress


@pytest.fixture
def projet(tmp_path):
    app = QApplication.instance() or QApplication([])
    dash = DashboardView()
    dash.setStyleSheet(build_stylesheet())
    dash.resize(756, 640)  # largeur utile de Projet dans une fenêtre de 960 px ; voir capture MainWindow
    dash.update_home(_dashboard_home("proj", tmp_path))
    dash.show()
    app.processEvents()
    yield dash
    dash.close()
    dash.deleteLater()
    app.processEvents()


def situation(projet, *, delivery=True, decision=False, proposal=False, live=True, unknown=False, **kw):
    runs = [{'id': 'r', 'title': 'Mission active', 'state': 'running'}]
    states = {'r': ('En cours', 'actif') if live else ('En attente', 'neutre')}
    presence = {}
    if delivery:
        runs.append({'id': 'l', 'title': 'Livraison indépendante', 'state': 'delivered'})
        presence['l'] = None if unknown else False
    if decision:
        runs.append({'id': 'd', 'title': 'Mission à arbitrer', 'state': 'attention'})
        states['d'] = ('Votre décision est attendue', 'vigilance')
    def overview(ident):
        run = next(r for r in runs if r['id'] == ident)
        now = dict(kind='decision' if ident == 'd' else 'execution' if live and ident == 'r' else 'fin' if ident == 'l' else 'attente',
                   action='Répondre' if ident == 'd' else 'Aucune',
                   title='Réalisation' if ident == 'r' and live else 'Démarrage à vérifier' if ident == 'r' else 'Décision' if ident == 'd' else 'Livrée',
                   live=ident == 'r' and live, lines=['Arbitrage réel'] if ident == 'd' else [])
        steps = [{'state': 'completed'}, {'state': 'skipped'}, {'state': 'running'}, {'state': 'pending'}]
        return dict(run=run, now=now, steps=steps, progress=progress(steps), progress_scope='étapes terminées sur prévues')
    data = _workspace_data(runs=runs, presence=presence, situations=states, waiting=proposal,
                           next_step='Référentiel : travail futur', **kw)
    projet.update_workspace(data, overview=overview)
    QApplication.processEvents()


def test_delivery_priority_not_hidden_by_parallel_mission(projet):
    situation(projet)
    assert '1 en cours' in projet.mission_summary.text()
    assert '1 à intégrer' in projet.mission_summary.text()
    assert projet.point.isVisible()
    assert 'intégration' in projet.next_label.text().lower()
    assert projet._run_id == 'r'
    assert '2 sur 4' in projet.mission_box.detail.text()
    opened = []
    projet.mission_requested.connect(opened.append)
    QTest.mouseClick(projet.next_btn, Qt.MouseButton.LeftButton)
    assert opened == ['l']


def test_decision_priority_survives_active_request(projet):
    situation(projet, decision=True, proposal=True)
    assert projet.point.isVisible()
    assert 'décision' in projet.next_label.text().lower()
    assert projet._run_id == 'd'
    projet.show_request(dict(title='Demande parallèle', project_id='proj', project='P', error='', activity='lecture', seconds=1))
    assert projet.next_label.isVisible() and projet.next_btn.isVisible()
    opened = []
    projet.mission_requested.connect(opened.append)
    QTest.mouseClick(projet.next_btn, Qt.MouseButton.LeftButton)
    assert opened == ['d']


def test_progress_real_count_and_no_misleading_recommendation(projet):
    situation(projet, delivery=False)
    assert projet.point.isVisible()
    assert 'aucune intervention' in projet.next_label.text().lower()
    assert '2 sur 4' in projet.mission_box.detail.text()
    assert projet.mission_box.value.text() == '50 %'
    assert 'travail futur' not in projet.next_label.text()
    situation(projet, delivery=False, live=False)
    assert 'attente' in projet.next_label.text().lower()
    assert 'travail futur' not in projet.next_label.text()
    situation(projet, live=False, unknown=True)
    assert 'intégration' not in projet.next_label.text().lower()
    assert 'présence' in projet.next_label.text().lower()


def test_small_screen_shortcuts_and_tools_reachable_by_keyboard(projet):
    situation(projet)
    zone = projet.findChild(QScrollArea)
    def visible(widget):
        point = widget.mapTo(zone.viewport(), QPoint(0, 0))
        return 0 <= point.y() and point.y() + widget.height() <= zone.viewport().height()
    assert visible(projet.request_shortcut)
    assert visible(projet.actions_shortcut)
    QTest.mouseClick(projet.request_shortcut, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert visible(projet.intent_input)
    assert projet.intent_input.hasFocus()
    zone.verticalScrollBar().setValue(0)
    QTest.mouseClick(projet.actions_shortcut, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    first = projet.actions_grid.first_card
    assert visible(first)
    first_key = next(k for k, card in projet.action_buttons.items() if card is first)
    assert first.hasFocus()
    assert first_key == 'audit'
    calls = []
    projet.action_requested.connect(lambda k, c: calls.append(k))
    for k, button in projet.action_buttons.items():
        zone.ensureWidgetVisible(button)
        button.setFocus()
        QApplication.processEvents()
        assert button.hasFocus() and button.isVisible() and visible(button)
        assert not button.actions()      # aucune mission n'est préparée à partir d'un outil
        QTest.keyClick(button, Qt.Key.Key_Space)
        assert calls[-1] == k
    assert len(calls) == 8


def test_project_quality_label_distinguishes_direct_checks_from_missions(projet):
    situation(projet,delivery=False,live=False)
    assert 'directes du projet' in projet.quality_summary.text().lower()


def test_same_priority_uses_one_warning_and_one_decision_action(projet):
    situation(projet, decision=True, proposal=True)
    assert projet.next_label.text() == "Mission en attente de décision"
    assert "Mission à arbitrer" in projet.mission_box.detail.text()
    assert "décision est attendue" not in projet.mission_box.detail.text().casefold()
    assert projet.mission_box.open_btn.isHidden() and projet.next_btn.isVisible()
    # A different delivery must remain separately accessible from the ongoing mission.
    situation(projet, decision=False)
    assert not projet.mission_box.open_btn.isHidden() and projet._run_id == "r"


def test_operation_prefers_diagnostic_and_tri_without_documentation_warning(projet, tmp_path):
    home = _dashboard_home("operation", tmp_path)
    home.snapshot.project.kind = "operation"
    projet.update_home(home)
    data = _workspace_data()
    data['pc_diagnostic'] = {'available': False, 'text': 'Aucune mesure connue.'}
    projet.update_workspace(data)
    assert projet._order.index('health_box') < projet._order.index('pilotage_box')
    assert projet.health_title.text() == 'Diagnostic et tri'
    assert projet.pc_summary_link.isVisible() and projet.health_grid.isHidden()
    assert projet.actions_grid.first_card is projet.action_buttons['nettoyage']
    assert 'lecture seule' in projet.next_label.text()
    opened = []
    projet.pc_diagnostic_requested.connect(lambda: opened.append(True))
    projet.pc_summary_link.click()
    assert opened == [True]


def test_first_view_keeps_intervention_and_next_objective_above_request(projet):
    projet.resize(720, 584)
    situation(projet, decision=True, proposal=True)
    zone = projet.findChild(QScrollArea)
    def seen(widget):
        top = widget.mapTo(zone.viewport(), QPoint()).y()
        return widget.isVisible() and 0 <= top and top + widget.height() <= zone.viewport().height()
    assert seen(projet.point) and seen(projet.roadmap_line)
    assert projet.roadmap_line.mapTo(zone.viewport(), QPoint()).y() < projet.point.mapTo(zone.viewport(), QPoint()).y()
    assert "Mission à arbitrer" in projet.point_context.text()
    assert "travail futur" in projet.roadmap_label.text()
    assert seen(projet.request_shortcut) and seen(projet.actions_shortcut)
    assert not projet.pilotage_more.is_expanded()
    projet.pilotage_more.toggle_btn.click()
    assert projet.pilotage_more.is_expanded() and projet.mission_box.isVisible()
    projet.pilotage_more.toggle_btn.click()
    projet.request_shortcut.click(); QApplication.processEvents()
    assert seen(projet.intent_input)


def test_old_mission_does_not_replace_the_documented_objective_or_claim_delivery():
    from datetime import datetime
    from ai_coordinator_gui.views.dashboard_view import documented_objective, pending_mission_context
    title = "Continuer le développement de l'élément M19 en respectant le référentiel"
    run = {"created_at": datetime(2026,12,29,12).timestamp(), "message":"Vérifications non concluantes : commandes",
           "review":{"criteria":[{"status":"unverified"}]*5 + [{"status":"met"}]}}
    head, facts = pending_mission_context(run, {"title":"Votre décision est nécessaire"}, title)
    assert "M19" in head and "29/12/2026" in head and "en attente" in head
    assert "Vérifications non concluantes" in facts and "5 critères sans validation" in facts and "non livrée" in facts
    assert documented_objective("G1/G2 — rendre AI Coordinator clair et utilisable. Ouvrir les sources.") == "G1/G2 — rendre AI Coordinator clair et utilisable."
    head, facts = pending_mission_context(run, {"title":"Résolue hors de l'application", "lines":["Résolution prouvée"]}, title)
    assert "Résolue" in head and facts == "Résolution prouvée" and "5 critères" not in facts


def test_known_direction_keeps_tools_and_lossless_composer_one_click_away(projet):
    situation(projet,decision=True)
    assert projet.intent_card.isHidden() and projet.request_shortcut.isVisible()
    assert projet.actions_box.isVisible()
    calls=[];projet.request_submitted.connect(calls.append)
    projet.request_shortcut.click(); QApplication.processEvents()
    assert projet.intent_card.isVisible() and projet.intent_input.hasFocus()
    projet.intent_input.setPlainText("Un vrai besoin à conserver")
    projet.politique.choisir("exigence")
    projet.intent_fold_btn.click();QApplication.processEvents()
    assert projet.intent_card.isHidden() and projet.request_shortcut.text()=="Reprendre le brouillon"
    projet.request_shortcut.click();QApplication.processEvents()
    assert projet.intent_input.toPlainText()=="Un vrai besoin à conserver"
    assert projet.politique.choix()=="exigence" and not calls
