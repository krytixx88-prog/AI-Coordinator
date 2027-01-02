"""Agents IA : qui peut travailler maintenant, ce qui manque aux autres, et ce qui reste seulement à évaluer."""

from __future__ import annotations

import math
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .scoping_view import sans_balises
from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import TEINTES, jauge, pastille, quotas
from ..widgets.pulse import beside
from ..workers import TaskRunner

STATES = {"ready": ("Disponible", "status_ok"), "quota": ("Quota épuisé", "status_wait"),
          "signed_out": ("À connecter", "status_wait"), "absent": ("Non installé", "text_muted"),
          "unavailable": ("Indisponible", "status_alert"), "unknown": ("État inconnu", "status_wait"),
          "not_connected": ("Non raccordé", "text_muted"),
          "not_authorized": ("Non autorisée", "text_muted")}
GROUPES = (("utilisables", "Utilisables maintenant"), ("autoriser", "À autoriser"),
           ("configurer", "À configurer ou en attente"))


def groupe(agent: dict) -> str:
    """Où ranger une IA pilotée, d'après son état mesuré et votre autorisation."""
    if agent["id"] is None:
        return "configurer"
    if not agent["enabled"]:
        return "autoriser"
    return "utilisables" if agent["state"] == "ready" else "configurer"


def capacites(agent: dict, *, short: bool = False) -> str:
    """Ce qu'elle peut faire en mission, lu dans le référentiel que le moteur applique déjà."""
    import ressources

    sheet = next((s for s in ressources.raccordes() if s["id"] == agent["id"]), None)
    said = [sheet["usage"]] if sheet and sheet["usage"] else []
    if short:
        return said[0] if said else "non renseigné"
    said.append("réflexion avancée" if agent["advanced"] else "réflexion plus limitée")
    if sheet:
        said.append("peut modifier les fichiers" if sheet["ecriture"] else "lecture seule")
    text = " · ".join(said)
    return text[:1].upper() + text[1:]


def action_reelle(agent: dict) -> dict | None:
    """L'action du service, seulement si elle mène quelque part : sans commande officielle, aucun bouton."""
    action = agent["action"]
    return action if action and (action["kind"] == "verifier" or action["command"]) else None


def _texte(value: str, role: str = "") -> QLabel:
    label = QLabel(sans_balises(value))
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if role:
        label.setProperty("role", role)
    return label


def _quota_context(agent: dict, gauges: list) -> list[str]:
    """Provenance of what the service actually reported, not a new account probe."""
    if not agent["enabled"]:
        return []
    ident = agent["id"]
    if ident == "claude":
        if gauges:
            date = re.search(r"Quota lu à sa dernière réponse, le (\d{2}/\d{2} à \d{2}:\d{2})", agent["detail"])
            when = f" le {date.group(1)}" if date else " (date non communiquée)"
            source = f"Quota historique, dernière réponse{when}. L’usage depuis est inconnu."
        else:
            source = "Quota actuel non communiqué par Claude ; la connexion seule ne suffit pas."
        return [source, "Supplément du compte : état actuel non vérifiable via Claude."]
    if ident == "codex":
        source = ("Quota : dernier relevé direct du fournisseur, actualisable sans appel IA." if gauges else
                  "Quota non communiqué pour l’instant.")
        return [source, "Supplément du compte : non confirmé par cet écran ; le moteur applique sa protection."]
    if ident == "opencode":
        return ["Quota non chiffré : limite gratuite connue au refus."]
    if ident == "ollama":
        return ["Exécution locale, sans quota fournisseur."]
    return ["Quota : dernier relevé communiqué." if gauges else "Quota non communiqué."]


def _quota_resume(agent: dict, gauges: list) -> str:
    """Short visible quota summary; no estimate if a window was not reported."""
    if not agent["enabled"]:
        return ""
    unknown = [window for window in (agent["quota"] or "").split(" · ")
               if "utilisation non communiquée" in window]
    parts = [f"{name.removeprefix('Quota ')} : {used:.0f} % utilisé, {max(0, 100 - round(used))} % restant"
             for name, used, _ in gauges] + unknown
    ident = agent["id"]
    if parts:
        source = "Dernier relevé"
        if ident == "claude":
            date = re.search(r"Quota lu à sa dernière réponse, le (\d{2}/\d{2} à \d{2}:\d{2})", agent["detail"])
            source = "Historique" + (f" le {date.group(1)}" if date else " (date inconnue)")
        elif ident == "codex":
            source = "Dernier relevé direct"
        return f"{source} : " + " · ".join(parts)
    if ident == "ollama":
        return ""   # "Sur ce PC, sans quota" is already shown as the declared mode
    if ident == "opencode":
        return "Quota non chiffré"
    if ident == "claude":
        return "Quota actuel non communiqué"
    return "Quota non communiqué"


class AgentsView(QWidget):
    NOTE = "Abonnements, offres gratuites et modèles locaux. Un supplément de compte n’est pas présumé nul."

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._runner = TaskRunner(self)
        self._agents: list[dict] | None = None
        self._verification_feedback = ""
        self._reload_pending = self._reload_force = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(14)
        head = QHBoxLayout()
        title = QLabel("Agents IA")
        title.setProperty("role", "pageTitle")
        head.addWidget(title, 1)
        self.refresh_btn = QPushButton("Actualiser les connexions")
        self.refresh_btn.setObjectName("LinkButton")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.setToolTip("Relit les connexions, quotas et modèles des IA autorisées seulement. "
                                    "Les autres ne sont pas contactées. Aucun appel à une IA.")
        self.refresh_btn.clicked.connect(lambda: self.recharger(refresh=True))
        head.addWidget(self.refresh_btn)
        layout.addLayout(head)
        self.policy_grid = QGridLayout()
        self.policy_grid.setHorizontalSpacing(12)
        self.policy_grid.setVerticalSpacing(8)
        self.coordinator_label = QLabel("Coordinateur principal")
        self.coordinator = QComboBox()
        self.coordinator.setToolTip("L'IA qui réfléchit à vos demandes et répartit le travail. "
                                    "« Automatique » choisit la meilleure disponible. Autorisez d'abord une IA pour pouvoir la choisir ici.")
        # Le thème fixe une largeur minimale qui l'emporte sur setMinimumWidth.
        self.coordinator.setStyleSheet("QComboBox { min-width: 280px; }")
        self.coordinator.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.coordinator.setMinimumContentsLength(24)
        self.coordinator.activated.connect(self._coordinateur)
        self.seuil_label = QLabel("Arrêt des abonnements à")
        self.seuil = QComboBox()
        for libelle, valeur in (("Aucun seuil", None), ("50 % utilisés", 0.5), ("70 % utilisés", 0.7), ("90 % utilisés", 0.9)):
            self.seuil.addItem(libelle, valeur)
        self.seuil.setToolTip("Au-delà, plus aucun appel à cet abonnement : une autre IA autorisée prend le relais, sinon le "
                              "travail attend. Une consommation non communiquée n'est jamais devinée.")
        self.seuil.activated.connect(self._seuiller)
        self._policy_layout = None
        self._arrange_policy("compact")
        layout.addLayout(self.policy_grid)
        self.message = QLabel("")
        self.message.setProperty("role", "muted")
        self.message.setWordWrap(True)
        layout.addLayout(beside(self.message, self._runner))
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.zone, 1)
        self._open: set[str] = set()
        # Pendant l'affichage, un quota revenu ou une connexion faite apparaît sans rien demander
        self._timer = QTimer(self)
        self._timer.setInterval(60_000)
        self._timer.timeout.connect(self.recharger)
        if viewmodel.coordination is None:
            self.message.setText("Coordination non disponible dans cet environnement.")
            self.refresh_btn.setEnabled(False)
            self.coordinator.setEnabled(False)
            self.seuil.setEnabled(False)

    def _arrange_policy(self, mode: str) -> None:
        if mode == self._policy_layout:
            return
        self._policy_layout = mode
        controls = (self.coordinator_label, self.coordinator, self.seuil_label, self.seuil)
        for widget in controls:
            self.policy_grid.removeWidget(widget)
        for column in range(4):
            self.policy_grid.setColumnStretch(column, 0)
        if mode == "compact":
            # Very narrow pane / larger Windows font: preserve the entire
            # text and give each selector the full available width.
            for row, widget in enumerate(controls):
                self.policy_grid.addWidget(widget, row, 0)
            self.policy_grid.setColumnStretch(0, 1)
        else:
            wide = mode == "wide"
            self.policy_grid.addWidget(self.coordinator_label, 0, 0)
            self.policy_grid.addWidget(self.coordinator, 0, 1)
            self.policy_grid.addWidget(self.seuil_label, 0 if wide else 1, 2 if wide else 0)
            self.policy_grid.addWidget(self.seuil, 0 if wide else 1, 3 if wide else 1)
            self.policy_grid.setColumnStretch(1, 1)
            if wide:
                self.policy_grid.setColumnStretch(3, 1)

    def _resize_policy(self, width: int) -> None:
        controls = (self.coordinator_label, self.coordinator, self.seuil_label, self.seuil)
        hints = [max(widget.minimumWidth(), widget.minimumSizeHint().width()) for widget in controls]
        margins = self.layout().contentsMargins()
        spacing = self.policy_grid.horizontalSpacing()
        # One spacing unit of breathing room before Qt can enforce an old
        # row's minimum width. Geometry follows the actual platform/font.
        outer = margins.left() + margins.right() + 8
        wide = max(860, sum(hints) + 3 * spacing + outer)
        paired = max(hints[0], hints[2]) + max(hints[1], hints[3]) + spacing + outer
        mode = "wide" if width >= wide else "paired" if width >= paired else "compact"
        self._arrange_policy(mode)
        # Equal stretch factors alone can allocate less than a Qt style's
        # minimumSizeHint to one selector even when their sum fits. Enforce
        # independent column widths, reset obsolete constraints on reflow.
        minima = (hints if mode == "wide" else
                  [max(hints[0], hints[2]), max(hints[1], hints[3])] if mode == "paired" else [max(hints)])
        for column, minimum in enumerate([*minima, *([0] * (4 - len(minima)))]):
            if self.policy_grid.columnMinimumWidth(column) != minimum:
                self.policy_grid.setColumnMinimumWidth(column, minimum)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_policy_layout"):
            self._resize_policy(event.size().width())

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._resize_policy(self.width())
        self.recharger()
        self._timer.start()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        self._timer.stop()
        super().hideEvent(event)

    def recharger(self, *, refresh: bool = False) -> None:
        service = self._vm.coordination
        if service is None:
            return
        if self._runner.busy():
            self._reload_pending = True
            self._reload_force |= refresh
            return
        if self._agents is None:
            self._identites_locales(reading=True)
            self.message.setText("Lecture des connexions autorisées : disponibilité et quotas non établis.")
        else:
            self.message.setText("Lecture en cours : les états et quotas affichés sont ceux du dernier relevé.")
        self.refresh_btn.setEnabled(False)
        self._runner.start(lambda: service.agents(refresh=refresh), self._afficher, self._echec)

    def _relire_si_attendu(self) -> bool:
        if not self._reload_pending:
            return False
        force = self._reload_force
        self._reload_pending = self._reload_force = False
        self.recharger(refresh=force)
        return True

    def _echec(self, message: str) -> None:
        previous = ("Connexions non vérifiées." if self._agents is None else "Dernier relevé non actualisé.")
        if self._agents is None:
            self._identites_locales(reading=False)
        self.message.setText("\n".join(filter(None, (previous, message, self._verification_feedback))))
        self.refresh_btn.setEnabled(True)
        self._relire_si_attendu()

    def _afficher_politique(self, agents: list[dict]) -> None:
        self.seuil.setCurrentIndex(max(0, self.seuil.findData(self._vm.coordination.pool.settings().get("seuil"))))
        self.coordinator.clear()
        self.coordinator.setEnabled(any(a.get('id') and a["enabled"] for a in agents))
        self.coordinator.addItem("Automatique : meilleur agent avancé disponible", None)
        for agent in agents:
            if agent["id"] and agent["enabled"]:
                self.coordinator.addItem(
                    agent["label"] + ("" if agent["advanced"] else " · réflexion plus limitée"), agent["id"])
                if agent["coordinator"]:
                    self.coordinator.setCurrentIndex(self.coordinator.count() - 1)

    def _identites_locales(self, *, reading: bool) -> None:
        identities = getattr(self._vm.coordination, "agent_identities", None)
        if callable(identities):
            try:
                agents = identities()
            except Exception:
                return    # the asynchronous reading still gets its chance
            self._afficher_identites(agents, reading=reading)

    def _afficher_identites(self, agents: list[dict], *, reading: bool) -> None:
        """Show known identities and declared roles while connectivity remains unknown."""
        self._afficher_politique(agents)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 0)
        column.setSpacing(8)
        column.addWidget(_texte("Agents déclarés · état en lecture" if reading else
                                "Agents déclarés · état non vérifié", "sectionTitle"))
        if not agents:
            column.addWidget(_texte("Aucun agent déclaré dans cet environnement.", "muted"))
        for agent in agents:
            row = QFrame()
            row.setObjectName("MissionCard")
            line = QHBoxLayout(row)
            line.setContentsMargins(16, 10, 16, 10)
            line.setSpacing(12)
            text = QVBoxLayout()
            text.setSpacing(4)
            text.addWidget(_texte(f"{agent['label']} · {agent['provider']}", "cardTitle"))
            text.addWidget(_texte("Rôle déclaré : " + capacites(agent, short=True), "subtitle"))
            line.addLayout(text, 1)
            status = QLabel(("Autorisée · en lecture" if reading else "Autorisée · non vérifiée")
                            if agent["enabled"] else "Non autorisée")
            pastille(status, "neutral")
            line.addWidget(status, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
            column.addWidget(row)
        column.addStretch()
        self.zone.setWidget(body)

    def _afficher(self, agents: list[dict]) -> None:
        if self._relire_si_attendu():
            return
        note = self.NOTE if any(a.get('id') for a in agents) else (
            "Aucune IA pilotable n'est détectée. Après une installation ou une connexion, actualisez les connexions. "
            + self.NOTE)
        note = "\n".join(filter(None, (note, self._verification_feedback)))
        self.seuil.setCurrentIndex(max(0, self.seuil.findData(self._vm.coordination.pool.settings().get("seuil"))))
        if agents == self._agents:   # rien de nouveau : ne pas perturber la lecture
            self.refresh_btn.setEnabled(True)
            self.message.setText(note)
            return
        self._agents, place = agents, self.zone.verticalScrollBar().value()
        self._afficher_politique(agents)
        self.refresh_btn.setEnabled(True)
        self.message.setText(note)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 0)
        column.setSpacing(8)
        for key, title in GROUPES:
            members = [agent for agent in agents if groupe(agent) == key]
            if not members and (key != "utilisables" or not agents):
                continue
            column.addWidget(_texte(title, "sectionTitle"))
            if not members:
                column.addWidget(_texte("Aucune pour l'instant : une mission attendrait. Les IA ci-dessous disent ce qui manque.", "muted"))
            for agent in members:
                column.addWidget(self._ligne(agent, key))
            column.addSpacing(8)
        self._ajouter_autres(column)
        column.addStretch()
        self.zone.setWidget(body)
        QTimer.singleShot(0, body, lambda: self.zone.verticalScrollBar().setValue(place))

    def _pli(self, key: str, title: str, meta: str = "") -> DisclosureRow:
        """Section repliée qui reste ouverte quand la page s'actualise."""
        row = DisclosureRow(title, meta=meta, default_expanded=key in self._open, show_top_hairline=False)
        row.toggle_btn.clicked.connect(lambda: (self._open.add if row.is_expanded() else self._open.discard)(key))
        return row

    def _ajouter_autres(self, column: QVBoxLayout) -> None:
        """Connues du référentiel, sans raccordement dans AI Coordinator : aucune ne se présente comme connectable."""
        from ressources import ETATS

        found = self._vm.coordination.other_resources()
        written_off = found.get(ETATS["incompatible"], [])
        study = [sheet for state, sheets in found.items() if state != ETATS["incompatible"] for sheet in sheets]
        for key, title, said, sheets in (
                ("evaluer", "À évaluer", "Repérées, mais AI Coordinator ne sait pas encore les faire travailler : les installer ou s'y "
                 "connecter ne les rendrait pas utilisables ici.", study),
                ("ecartees", "Écartées", "En double ou impossibles à piloter : rien à faire.", written_off)):
            if sheets:
                column.addWidget(self._autres(key, title, said, sheets))

    def _autres(self, key: str, title: str, said: str, sheets: list[dict]) -> DisclosureRow:
        row = self._pli(key, f"{title} ({len(sheets)})")
        row.body_layout.addWidget(_texte(said, "muted"))
        for sheet in sheets:
            one = self._pli(f"{key}/{sheet['name']}", sheet["name"], sheet["mode"])
            for value in (f"Fournisseur : {sheet['provider']}" + (" · programme présent sur ce PC" if sheet["present"] else ""),
                          sheet["reason"], f"Utile pour : {sheet['use']}." if sheet["use"] else "", f"Coût : {sheet['facts']}.",
                          f"Lu le {sheet['checked']} : " + ", ".join(sheet["sources"])):
                if value:
                    one.body_layout.addWidget(_texte(value, "muted"))
            row.body_layout.addWidget(one)
        return row

    def _ligne(self, agent: dict, key: str) -> QWidget:
        row = QFrame()
        row.setObjectName("MissionCard")
        row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        column = QVBoxLayout(row)
        column.setContentsMargins(12, 8, 12, 8)
        column.setSpacing(3)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(_texte(agent["label"], "cardTitle"), 1)
        state, color = STATES["not_authorized" if key == "autoriser" else agent["state"]]
        status = QLabel(state)
        pastille(status, TEINTES[color][1] if color in TEINTES else "neutral")
        head.addWidget(status, 0, Qt.AlignmentFlag.AlignVCenter)
        box = QCheckBox("Autorisée")
        box.setChecked(agent["enabled"])
        box.setEnabled(agent["id"] is not None)
        box.setToolTip("Coché : autorise la lecture de la connexion et du quota, et le travail confié par le coordinateur.")
        box.setAccessibleName(f"Autoriser {agent['label']}")
        box.toggled.connect(lambda on, i=agent["id"]: self._autoriser(i, on))
        head.addWidget(box, 0, Qt.AlignmentFlag.AlignVCenter)
        # Reuse the native disclosure's toggle in the compact heading. Its
        # body remains below the summary and spans the entire card.
        more = self._pli(agent["label"], "Détails")
        more.toggle_btn.setStyleSheet("QPushButton { padding: 2px 6px; font-size: 12px; }")
        more.layout().itemAt(0).layout().removeWidget(more.toggle_btn)
        more.meta_label.hide()
        head.addWidget(more.toggle_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        column.addLayout(head)

        column.addWidget(_texte(" · ".join(filter(None, (agent["mode"], capacites(agent, short=True)))), "subtitle"))
        action = action_reelle(agent)
        gauges = [g for g in quotas(agent["quota"]) if math.isfinite(g[1])] if agent["enabled"] else []
        if quota := _quota_resume(agent, gauges):
            column.addWidget(_texte(quota, "muted"))
        if key == "configurer" and agent["detail"]:
            # The useful cause stays visible; the exact long explanation remains in Details.
            cause = agent["detail"].split(". ", 1)[0].rstrip(".")
            if len(cause) > 140:
                cause = cause[:137].rsplit(" ", 1)[0] + "…"
            column.addWidget(_texte(cause, "muted"))

        # No information removed: retain exact roles, notes, provenance, gauges,
        # dates, credentials guidance and the existing action explanations.
        hint = action["hint"] if action else ""
        for value in (f"Fournisseur : {agent['provider']}", agent["mode"], capacites(agent),
                      agent["note"], hint, agent["access"], agent["detail"],
                      "Quota : non vérifié" if not agent["enabled"] else f"Quota : {agent['quota']}",
                      *_quota_context(agent, gauges)):
            if value:
                more.body_layout.addWidget(_texte(value, "muted"))
        for name, used, when in gauges:
            remaining = f"{max(0, 100 - round(used))} % restant"
            gauge = jauge(name, used, remaining)
            for label in gauge.findChildren(QLabel):
                if label.text().endswith(remaining):
                    label.setWordWrap(True)
            gauge.findChild(QProgressBar).setAccessibleName(f"{name} : {used:.0f} % utilisé, {remaining}")
            more.body_layout.addWidget(gauge)
            if when:
                more.body_layout.addWidget(_texte(when, "muted"))
        for value in (agent.get("proof", ""), *agent["models"], *agent["facts"]):
            if value:
                more.body_layout.addWidget(_texte(value, "muted"))
        column.addWidget(more)
        if action:
            button = QPushButton(action["text"])
            button.setToolTip(action["hint"])
            button.setAccessibleName(f"{action['text']} : {agent['label']}")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, a=agent: self._agir(a))
            column.addWidget(button, 0, Qt.AlignmentFlag.AlignRight)
        return row

    def _autoriser(self, agent_id: str, enabled: bool) -> None:
        self._vm.coordination.pool.set_enabled(agent_id, enabled)
        self.recharger()

    def _agir(self, agent: dict) -> None:
        action, service = agent["action"], self._vm.coordination
        if action["kind"] == "verifier":
            if self._runner.busy() or QMessageBox.question(
                    self, f"Vérifier : {agent['label']}", f"{action['hint']}\n\nC'est un vrai appel à cette IA : il compte dans son quota. "
                    "Aucun paiement n'est demandé par AI Coordinator."
                    + (" Votre abonnement peut toutefois prévoir un supplément, dont l’absence n’est pas confirmée ici."
                       if agent["mode"] == "Abonnement existant" else "") + "\n\nPoser la question ?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
            if self._runner.busy():      # une relecture automatique a pu commencer pendant la question
                self.message.setText("Relecture en cours : recommencez dans un instant.")
                return
            self._verification_feedback = ""
            self.message.setText(f"{agent['label']} répond à une question de contrôle…")

            def done(result: object) -> None:
                self._verification_feedback = f"{agent['label']} : {sans_balises(str(result['text']))}"
                self._agents = None
                if not self._relire_si_attendu():
                    self.recharger()
                self.message.setText(self._verification_feedback)
            self._runner.start(lambda: service.verify_agent(agent["id"]), done, self._echec)
            return
        if QMessageBox.question(
                self, f"{action['text']} : {agent['label']}",
                f"{action['hint']}\n\nAucun paiement n'est demandé par AI Coordinator. "
                f"La page se met à jour seule ensuite.\n\nCommande officielle : {action['command']}\nSource : {action['source']}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                service.open_official(action["command"])
            except (OSError, ValueError) as exc:
                self.message.setText(f"Ouverture impossible : {exc}")

    def _seuiller(self, index: int) -> None:
        self._vm.coordination.pool.set_seuil(self.seuil.itemData(index))
        self.recharger()

    def _coordinateur(self, index: int) -> None:
        pool = self._vm.coordination.pool
        ident = self.coordinator.itemData(index)
        settings = pool.settings()
        # Le choix du coordinateur ne doit pas rétablir une autorisation retirée.
        if ident is not None and not settings.get("enabled", {}).get(ident):
            self.coordinator.setCurrentIndex(max(0, self.coordinator.findData(settings.get("coordinator"))))
            self.message.setText("Autorisez d'abord cette IA pour la choisir comme coordinateur.")
            self.recharger()
            return
        pool.set_coordinator(ident)
        self.recharger()

    def shutdown(self) -> bool:
        return self._runner.shutdown()
