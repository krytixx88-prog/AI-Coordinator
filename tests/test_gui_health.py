"""Rubrique « Santé du projet » : prête, non raccordée."""

from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from health import report

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def row():
    from ai_coordinator_gui.widgets.health_row import HealthRow

    app = QApplication.instance() or QApplication([])
    widget = HealthRow()
    yield widget
    widget.deleteLater()
    app.processEvents()


def texts(widget):
    return [w.text() for w in widget.body_widget.findChildren(QLabel) if not w.isHidden()]


def test_la_rubrique_montre_le_rapport_et_renvoie_vers_l_existant(row, tmp_path):
    (tmp_path / "LISEZ.md").write_text("[a](absent.md)\n", encoding="utf-8")
    found, asked = report(tmp_path, deep=False), []
    assert not row.is_expanded() and row.meta_label.text() == "pas encore analysée"
    known = {"structure": {"empty": False, "incoherences": ({"detail": "« x.py » cité mais absent du dépôt"},), "changes": 0}, "suivi": True, "checks": {}}
    row.show_report(found, str(tmp_path), known)
    assert row.meta_label.text() == "2 points à entretenir, en partie non vérifiée" and "Documentation" in texts(row)
    assert any(t.startswith("Sans objet. Projet sans Git") for t in texts(row))
    row.action_requested.connect(asked.append)
    buttons = [b for b in row.body_widget.findChildren(QPushButton) if not b.isHidden()]
    assert sorted(b.text() for b in buttons) == ["Actualiser", "Voir la structure", "Vérifier la documentation"]
    next(b for b in buttons if b.text() == "Vérifier la documentation").click()
    assert asked == ["documentation"]


def test_une_analyse_en_cours_s_arrete_et_garde_le_rapport_precedent(row, tmp_path):
    asked = []
    row.analyse_requested.connect(lambda: asked.append("analyser"))
    row.stop_requested.connect(lambda: asked.append("arrêter"))
    row.go_btn.click()
    row.show_report(report(tmp_path, deep=False))
    before = texts(row)
    row.set_running(True)
    row.go_btn.click()
    assert asked == ["analyser", "arrêter"] and texts(row) == before and row.meta_label.text() == "analyse en cours…"
    row.set_running(False)
    assert row.meta_label.text() != "analyse en cours…"


def test_health_row_est_raccorde_dans_dashboard_view():
    from ai_coordinator_gui.views.dashboard_view import DashboardView
    from ai_coordinator_gui.widgets.health_row import HealthRow

    app = QApplication.instance() or QApplication([])
    dash = DashboardView()
    assert isinstance(dash.health_row, HealthRow)
    assert all("health_box" in order for order in dash.ORDERS.values())
    assert dash.health_box.isAncestorOf(dash.health_row) and not dash.health_box.isAncestorOf(dash.actions_box)
    called = []
    dash.cleanup_requested.connect(lambda: called.append("cleanup"))
    dash.health_row.action_requested.emit("nettoyage local")
    assert called == ["cleanup"]
    dash.deleteLater()
    app.processEvents()


def _dashboard_home(project_id, root):
    from types import SimpleNamespace
    project = SimpleNamespace(project_id=project_id, description='', root_path=str(root), location=str(root),
                              git_branch='')
    return SimpleNamespace(snapshot=SimpleNamespace(project=project, validation=SimpleNamespace(branch='')),
                           saved_intent_draft='', scoping_available=True, blockers=())


@pytest.fixture
def dashboard():
    from ai_coordinator_gui.views.dashboard_view import DashboardView
    app = QApplication.instance() or QApplication([])
    widget = DashboardView()
    yield widget
    widget.deleteLater()
    app.processEvents()


def test_health_report_and_action_context_follow_only_active_project(dashboard, tmp_path, monkeypatch):
    first, second = tmp_path / 'a', tmp_path / 'b'
    first.mkdir(); second.mkdir()
    (first / 'README.md').write_text('[a](absent.md)', encoding='utf-8')
    pending = []
    monkeypatch.setattr(dashboard._health_runner, 'start', lambda work, done, failed: pending.append((work, done, failed)) or True)
    dashboard.update_home(_dashboard_home('a', first))
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    found = report(first, deep=False)
    done(found)
    assert dashboard.health_row._shown is not None
    assert dashboard._health_found is found

    dashboard.update_home(_dashboard_home('b', second))
    assert dashboard.health_row._shown is None
    assert dashboard._health_found is None
    assert dashboard.health_row.meta_label.text() == 'pas encore analysée'
    assert not dashboard._cursors['nettoyage']['direct_cleanup']
    assert all(not data['context'] for data in dashboard._cursors.values())


def test_health_worker_returns_never_change_a_new_project_or_reopened_project(dashboard, tmp_path, monkeypatch):
    first, second = tmp_path / 'a', tmp_path / 'b'
    first.mkdir(); second.mkdir()
    pending = []
    monkeypatch.setattr(dashboard._health_runner, 'start', lambda work, done, failed: pending.append((work, done, failed)) or True)
    dashboard.update_home(_dashboard_home('a', first))
    dashboard._run_health_analysis()
    _, done, failed = pending.pop()
    event = dashboard._health_stop
    dashboard.update_home(_dashboard_home('b', second))
    assert event.is_set()
    done(report(first, deep=False))
    failed('ancienne erreur')
    assert dashboard.health_row._shown is None
    assert dashboard.health_row.meta_label.text() == 'pas encore analysée'

    dashboard.update_home(_dashboard_home('a', first))
    done(report(first, deep=False))
    assert dashboard.health_row._shown is None  # A -> B -> A cannot resurrect the cancelled worker
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    dashboard.update_home(_dashboard_home('a', second))  # correction du dossier, même ID
    done(report(first, deep=False))
    assert dashboard.health_row._shown is None


def test_stopped_or_stale_health_report_cannot_drive_project_actions(dashboard, tmp_path, monkeypatch):
    pending = []
    monkeypatch.setattr(dashboard._health_runner, 'start', lambda work, done, failed: pending.append((work, done, failed)) or True)
    dashboard.update_home(_dashboard_home('a', tmp_path))
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    dashboard._stop_health_analysis()
    done(report(tmp_path, deep=False))
    assert dashboard.health_row._shown is None
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    found = report(tmp_path, deep=False)
    done(found)
    assert dashboard.health_row._shown is not None
    (tmp_path / 'changed.md').write_text('nouveau', encoding='utf-8')
    dashboard._apply_cursors()
    assert 'périmée' in dashboard.health_row.meta_label.text()
    assert not dashboard._cursors['nettoyage']['direct_cleanup']
    assert not any('100 %' in c['detail'] for c in dashboard._cursors.values())


def _workspace_data(*, runs=(), presence=None, situations=None, av=None, coverage='indisponible', waiting=False, next_step=''):
    avancement = {'projet_pct': None, 'pct_affiche': None, 'total': 0, 'prouvees': 0, 'historiques': 0,
                  'acceptees': 0, 'ouvertes': 0, 'a_tester': 0, 'inconnues': 0} | (av or {})
    return {'structure': {'vision': '', 'vision_full': '', 'found': True, 'empty': not bool(avancement['total']),
                           'avancement': avancement, 'couverture': coverage, 'manquent': 0, 'a_classer': 0,
                           'waiting': waiting, 'next': next_step, 'total': avancement['total'],
                           'mission_presence': presence or {}, 'mission_situations': situations or {}},
            'runs': list(runs), 'base': {'branch': '', 'nature': '', 'readme': '', 'rows': []},
            'partial': False, 'tools': [], 'tools_error': '', 'candidates': 0}


def test_project_pilotage_groups_real_indicators_and_preserves_unknown_progress(dashboard, tmp_path):
    dashboard.update_home(_dashboard_home('a', tmp_path))
    dashboard.update_workspace(_workspace_data())
    assert dashboard.pilotage_box.isAncestorOf(dashboard.progress_box)
    assert dashboard.pilotage_box.isAncestorOf(dashboard.point)
    assert dashboard.pilotage_box.isAncestorOf(dashboard.mission_box)
    assert dashboard.pilotage_box.isAncestorOf(dashboard.blockers_row)
    assert dashboard.progress_box.value.text() == 'Inconnu'
    assert dashboard.progress_box.bar.isHidden()
    assert dashboard._order.index('pilotage_box') < dashboard._order.index('health_box') < dashboard._order.index('actions_box')

    av = {'projet_pct': 100, 'pct_affiche': None, 'total': 3, 'prouvees': 1, 'historiques': 2}
    dashboard.update_workspace(_workspace_data(av=av, coverage='incomplete'))
    assert dashboard.progress_box.bar.isHidden()
    assert 'Périmètre incomplet' in dashboard.progress_box.detail.text()
    assert dashboard.progress_box.value.text() == '3 étapes connues'
    assert 'prouvées' not in dashboard.next_label.text()
    av['pct_affiche'] = 100
    dashboard.update_workspace(_workspace_data(av=av, coverage='complete'))
    assert dashboard.progress_box.bar.value() == 100
    assert dashboard.progress_box.value.text() == '100 %'
    assert 'vérifiée par une mission' in dashboard.progress_box.detail.text()


def test_project_pilotage_highlights_pending_decision_and_distinguishes_mission_presence(dashboard, tmp_path):
    dashboard.update_home(_dashboard_home('a', tmp_path))
    runs = [{'id': 'r', 'title': 'Mission active', 'state': 'running'},
            {'id': 'd', 'title': 'Mission à arbitrer', 'state': 'attention'},
            {'id': 'q', 'title': 'Mission en file', 'state': 'queued'},
            {'id': 'l', 'title': 'Livrée non intégrée', 'state': 'delivered'},
            {'id': 'i', 'title': 'Livrée intégrée', 'state': 'delivered'},
            {'id': 'u', 'title': 'Livrée à vérifier', 'state': 'delivered'}]
    def overview(ident):
        run = next(r for r in runs if r['id'] == ident)
        return {'run': run, 'now': {'kind': 'decision' if ident == 'd' else 'execution',
                                    'action': 'Répondre' if ident == 'd' else 'Aucune',
                                    'title': 'Décision' if ident == 'd' else 'Travail', 'live': ident == 'r', 'lines': []},
                'progress': 50, 'progress_scope': 'étapes terminées sur prévues'}
    dashboard.update_workspace(_workspace_data(runs=runs, presence={'l': False, 'i': True, 'u': None},
                                               situations={'r': ('En cours', 'actif'), 'd': ('Votre décision est attendue', 'vigilance'),
                                                           'q': ('En attente', 'neutre')}), overview=overview)
    said = dashboard.mission_summary.text()
    for part in ('1 en cours', '1 en attente', '1 décision attendue', '1 à intégrer', '1 présence à vérifier'):
        assert part in said
    assert dashboard._run_id == 'd'
    assert 'arbitrer' in dashboard.mission_box.detail.text()
    # Persisted running without a live signal is not advertised as active.
    dashboard.update_workspace(_workspace_data(runs=[runs[0]], situations={'r': ('En attente', 'neutre')}), overview=overview)
    assert 'en cours' not in dashboard.mission_summary.text()
    assert '1 en attente' in dashboard.mission_summary.text()
    # The current project's counters, not a stale global history.
    dashboard.update_workspace(_workspace_data())
    assert dashboard.mission_summary.text() == 'Aucune mission enregistrée pour ce projet.'
    assert dashboard.mission_box.isHidden()
    assert dashboard._run_id == ''


def test_project_pilotage_distinguishes_used_ready_and_candidate_tools(dashboard, tmp_path):
    dashboard.update_home(_dashboard_home('a', tmp_path))
    data = _workspace_data()
    data['tools'] = [{'utilisable': True, 'pertinence': 'déjà exploité'},
                     {'utilisable': True, 'pertinence': 'prêt à servir'},
                     {'utilisable': False, 'pertinence': 'pertinent'}]
    data['candidates'] = 1
    dashboard.update_workspace(data)
    assert '1 déjà exploité' in dashboard.tools_btn.text()
    assert '1 prêt à servir' in dashboard.tools_btn.text()
    assert '1 à examiner' in dashboard.tools_btn.text()
    assert 'actif' not in dashboard.tools_btn.text()
    data['partial'] = True
    dashboard.update_workspace(data)
    assert 'Lecture' in dashboard.tools_btn.text()
    assert not dashboard.tools_btn.isEnabled()


def test_project_pilotage_exposes_exact_verification_summary_without_inventing_percentage(dashboard, tmp_path):
    from health import check_finding
    dashboard.update_home(_dashboard_home('a', tmp_path))
    data = _workspace_data()
    check = {'commit': 'a' * 40, 'current': True, 'measure': {'commit': 'a' * 40,
                'results': [{'command': 'pytest', 'status': 'passed', 'code': 0}]}}
    data['base']['qualite'] = check_finding(check)
    dashboard.update_workspace(data)
    assert dashboard.health_box.isAncestorOf(dashboard.quality_summary)
    assert '1/1' in dashboard.quality_summary.text() and 'aaaaaaaaaaaa' in dashboard.quality_summary.text()
    assert dashboard.health_tiles['tests'].state == 'ok' and dashboard.health_tiles['tests'].word.text() == 'Vérifié'
    assert all(tile.state != 'ok' for key, tile in dashboard.health_tiles.items() if key != 'tests')
    assert all(button._st != 'ok' for button in dashboard.action_buttons.values())      # un outil n'est pas une preuve
    data['partial'] = True
    dashboard.update_workspace(data)
    assert 'lecture' in dashboard.quality_summary.text().lower()
    assert dashboard.health_tiles['tests'].state != 'ok'


def test_sante_sans_controle_reste_grise_et_s_adapte_au_type_de_projet(dashboard, tmp_path):
    from types import SimpleNamespace
    dashboard.update_home(_dashboard_home('a', tmp_path))
    dashboard.update_workspace(_workspace_data())
    for key, tile in dashboard.health_tiles.items():
        assert tile.state in ('neutral', 'warning', 'alert'), key      # jamais vert sans contrôle
    assert dashboard.health_tiles['tests'].word.text() == 'Non vérifié'
    found = dict(dashboard._cursors, documentation={'state': 'warning', 'detail': 'Couverture documentaire non mesurée', 'context': ''})
    import health
    original = health.project_cursors
    health.project_cursors = lambda *a: found
    try:
        dashboard._apply_cursors()
    finally:
        health.project_cursors = original
    assert dashboard.health_tiles['documentation'].word.text() == 'Non vérifié'
    assert dashboard.software_row.isHidden()
    home = _dashboard_home('b', tmp_path)
    home.snapshot.project = SimpleNamespace(**vars(home.snapshot.project) | {'kind': 'operation', 'project_id': 'b'})
    dashboard.update_home(home)
    dashboard.update_workspace(_workspace_data())
    assert [key for key, tile in dashboard.health_tiles.items() if not tile.isHidden()] == []
    assert dashboard.health_title.text() == 'Diagnostic et tri' and not dashboard.pc_summary_row.isHidden()
    assert not dashboard.software_row.isHidden() and not dashboard.software_row.is_expanded()
    assert dashboard.software_row.isAncestorOf(dashboard.action_buttons['code'])
    assert not dashboard.software_row.isAncestorOf(dashboard.action_buttons['audit'])
