"""Autoriser une IA avant toute sonde fournisseur : service et Qt, doubles exclusivement."""
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QMessageBox, QPushButton
from agents import Agent, AgentStatus, ECONOMY, Model
from test_gui_context_layout import gui


class Probe(Agent):
    provider = "Fournisseur fictif"
    access = "Acces fictif"
    note = "Limite fictive."
    local = False
    models = (Model("fixture", ECONOMY, "", "", "annonce", "source"),)

    def __init__(self, ident, calls):
        self.id = ident
        self.label = ident.capitalize()
        self.model = "fixture"
        self.calls = calls
        self.on_status = None

    def status(self):
        self.calls.append((self.id, "status"))
        if self.on_status:
            self.on_status()
        return AgentStatus("ready", "Connexion fictive mesuree.", "5 h : 20 % utilise")

    def offers(self):
        self.calls.append((self.id, "offers"))
        return ["fixture"]


class DynamicProbe(Probe):
    models = ()
    def levels(self):
        self.offers()  # a model catalogue can itself call a provider
        return [ECONOMY]


@pytest.fixture
def probes(gui):
    service = gui.vm.coordination
    pool = service.pool
    calls = []
    pool.agents = {a.id: a for a in (Probe("ollama", calls), Probe("claude", calls), DynamicProbe("opencode", calls))}
    pool._cache.clear()
    for ident in pool.agents: pool.set_enabled(ident, ident == "ollama")
    # The real local rediscovery is not needed for this fixture; ensure it still runs.
    with patch.object(pool, "rediscover") as discovery:
        yield service, pool, calls, discovery


def test_affichage_et_actualisation_ne_sondent_pas_agents_desactives(probes):
    service, pool, calls, discovery = probes
    pool.record("claude/fixture", write=False, duration_s=1., model="fixture")
    pool._cache["claude"] = (AgentStatus("ready", "Ancienne connexion", "42 %"), float("inf"))
    with patch.object(pool, "status", wraps=pool.status) as probed:
        first = {a["id"]: a for a in service.agents()}
        refreshed = {a["id"]: a for a in service.agents(refresh=True)}
    assert discovery.call_count == 2
    assert {a.args[0] for a in probed.call_args_list} == {"ollama"}
    assert {ident for ident, action in calls} == {"ollama"} and ("ollama", "offers") in calls
    for rows in (first, refreshed):
        for ident in ("claude", "opencode"):
            row = rows[ident]
            assert row["state"] == "not_authorized" and not row["enabled"]
            assert row["quota"] == "Non mesur\u00e9" and row["action"] is None
            assert row["models"] and "non v\u00e9rifi" in row["detail"]
        assert "Prouv" in rows["claude"]["proof"]  # historical evidence retained, not current status
        assert rows["ollama"]["state"] == "ready" and rows["ollama"]["action"]["kind"] == "verifier"


def test_retrait_pendant_status_ne_declenche_pas_offres_et_affiche_non_autorise(probes):
    service, pool, calls, _ = probes
    pool.agents["ollama"].on_status = lambda: pool.set_enabled("ollama", False)
    rows = {a["id"]: a for a in service.agents(refresh=True)}
    assert ("ollama", "status") in calls and ("ollama", "offers") not in calls
    assert not [c for c in calls if c[0] != "ollama"]
    assert all(r["state"] == "not_authorized" and not r["enabled"] and r["action"] is None for r in rows.values())


def test_activation_explicite_autorise_uniquement_agent_concerne(probes):
    service, pool, calls, _ = probes
    for ident in pool.agents: pool.set_enabled(ident, False)
    service.agents(refresh=True)
    assert calls == []
    pool.set_enabled("claude", True)
    rows = {a["id"]: a for a in service.agents(refresh=True)}
    assert set(calls) == {("claude", "status"), ("claude", "offers")}
    assert rows["claude"]["state"] == "ready" and rows["claude"]["action"]["kind"] == "verifier"
    assert rows["opencode"]["state"] == "not_authorized"
    with patch("agents.appel_autorise") as provider:
        with pytest.raises(ValueError, match="Autorisez"):
            service.verify_agent("opencode")
    provider.assert_not_called()


def test_vue_agents_affiche_non_autorisee_et_sonde_apres_clic_explicite(gui, probes):
    service, pool, calls, _ = probes
    view = gui.win.agents_view
    gui.win.navigate_to("agents")
    view._timer.stop()
    gui.attendre(lambda: not view._runner.busy() and bool(view._agents))
    assert not [c for c in calls if c[0] != "ollama"]
    seen = "\n".join(w.text() for w in view.zone.widget().findChildren(QLabel) if w.isVisible())
    assert "Non autoris\u00e9e" in seen and "Connexion" in seen
    assert "Pr\u00eates, \u00e0 autoriser" not in seen
    disabled = next(b for b in view.zone.widget().findChildren(QCheckBox) if b.accessibleName() == "Autoriser Claude")
    assert not disabled.isChecked()
    disabled.click()
    gui.attendre(lambda: not view._runner.busy())
    assert ("claude", "status") in calls and ("claude", "offers") in calls
    assert not [c for c in calls if c[0] == "opencode"]
    view.refresh_btn.click()
    gui.attendre(lambda: not view._runner.busy())
    assert not [c for c in calls if c[0] == "opencode"]


def test_entree_ne_declenche_pas_verification_agent(gui, probes):
    service, _, _, _ = probes
    view = gui.win.agents_view
    gui.win.navigate_to("agents")
    view._timer.stop()
    gui.attendre(lambda: not view._runner.busy() and bool(view._agents))
    button = next(b for b in view.zone.widget().findChildren(QPushButton) if b.accessibleName() == "V\u00e9rifier : Ollama")
    def enter():
        box = QApplication.activeModalWidget()
        assert isinstance(box, QMessageBox)
        QTest.keyClick(box, Qt.Key.Key_Return)
    with patch.object(service, "verify_agent", return_value={"text":"fixture"}) as verify:
        QTimer.singleShot(100, enter)
        button.click()
        gui.attendre(lambda: not view._runner.busy())
    verify.assert_not_called()


def test_retrait_pendant_niveau_dynamique_bloque_sonde_modele_suivante(probes):
    service, pool, _, _ = probes
    pool.set_enabled("ollama", False)
    pool.set_enabled("opencode", True)
    agent = pool.agents["opencode"]
    def niveau():
        pool.set_enabled("opencode", False)
        return [ECONOMY]
    with patch.object(agent, "levels", side_effect=niveau) as levels, \
            patch.object(agent, "using") as using:
        rows = {r["id"]: r for r in service.agents(refresh=True)}
    levels.assert_called_once()
    using.assert_not_called()
    assert rows["opencode"]["state"] == "not_authorized" and not rows["opencode"]["enabled"]
    assert "niveau non v\u00e9rifi\u00e9" in rows["opencode"]["models"][0]
