"""Vue Missions : suivi en direct, uniquement à partir des états enregistrés."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel

STEP_STATES = {
    "completed": ("✓", "Terminé", "status_ok"), "running": ("◌", "En cours", "accent"),
    "pending": ("●", "En attente", "text_secondary"),
    "skipped": ("–", "Non nécessaire", "text_muted")}
RUN_STATES = {"queued": "En attente", "running": "En cours", "suspended": "Suspendue",
              "attention": "Votre décision est attendue", "delivered": "Livrée",
              "cancelled": "Arrêtée"}


def duration_text(seconds: float) -> str:
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} s"
    if seconds < 3600:
        return f"{seconds // 60} min"
    return f"{seconds // 3600} h {seconds % 3600 // 60:02d}"


def left_text(overview: dict) -> str:
    state = overview["run"]["state"]
    if state in ("delivered", "cancelled"):
        return "—"
    if state != "running":
        return "En pause"
    if overview["left"] is None:
        return "Inconnu"
    low, high = (max(1, round(v / 60)) for v in overview["left"])
    return f"{low} min" if low == high else f"{low}–{high} min"


class StepRow(QWidget):
    """Une étape cliquable : état, agent, durée réelle, détail replié."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 7, 0, 7)
        layout.setSpacing(4)
        line = QHBoxLayout()
        line.setSpacing(12)
        self.mark = QLabel()
        self.mark.setFixedWidth(20)
        names = QVBoxLayout()
        names.setSpacing(1)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.title.setStyleSheet(
            f"font-size: 14px; font-weight: 600; color: {PALETTE['text_primary']};")
        self.agent = QLabel()
        self.agent.setProperty("role", "muted")
        names.addWidget(self.title)
        names.addWidget(self.agent)
        self.status = QLabel()
        self.toggle = QPushButton("Détails")
        self.toggle.setObjectName("LinkButton")
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.clicked.connect(lambda: self.detail.setVisible(not self.detail.isVisible()))
        line.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignVCenter)
        line.addLayout(names, 1)
        line.addWidget(self.toggle)
        line.addWidget(self.status)
        layout.addLayout(line)
        self.detail = QLabel()
        self.detail.setTextFormat(Qt.TextFormat.PlainText)
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.detail.setContentsMargins(32, 2, 0, 6)
        self.detail.hide()
        layout.addWidget(self.detail)

    def update_step(self, step: dict, agent: str, seconds: float) -> None:
        detail = step["detail"] or {}
        mark, text, color = STEP_STATES[step["state"]]
        # Une étape exécutée n'est pas forcément une étape réussie.
        if step["state"] == "completed":
            if any(r["status"] != "passed" for r in detail.get("results", [])):
                mark, text, color = "✗", "Échec constaté", "status_alert"
            elif detail.get("verdict") == "changes":
                mark, text, color = "!", "Corrections demandées", "status_wait"
        self.mark.setText(mark)
        self.mark.setStyleSheet(f"color: {PALETTE[color]}; font-size: 16px;")
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {PALETTE[color]};")
        self.title.setText(step["title"])
        who = agent if step["agent"] or step["state"] != "skipped" else ""
        self.agent.setText(" · ".join(filter(None, (
            who, duration_text(seconds) if seconds >= 1 else "",
            f"{step['attempts']} passages" if step["attempts"] > 1 else ""))))
        parts = [detail.get("text", "")]
        if detail.get("files"):
            parts.append("Fichiers : " + ", ".join(detail["files"]))
        parts += [f"{r['command']} (code {r['code']})\n{r['output'][-3000:]}"
                  for r in detail.get("results", [])]
        content = "\n\n".join(p for p in parts if p)
        if content != self.detail.text():
            self.detail.setText(content)
        self.toggle.setVisible(bool(content))
        if not content:
            self.detail.hide()


class MissionsView(QWidget):
    """Écran conforme à la capture de référence validée par l'utilisateur."""

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._run_id: str | None = None
        self._rows: list[StepRow] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 20)
        layout.setSpacing(14)
        self.choice = QComboBox()
        self.choice.currentIndexChanged.connect(self._choisir)
        layout.addWidget(self.choice)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setProperty("role", "pageTitle")
        self.title.setWordWrap(True)
        layout.addWidget(self.title)

        self.content = QWidget()
        body = QVBoxLayout(self.content)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        metrics = QHBoxLayout()
        self.metrics: dict[str, QLabel] = {}
        for key, caption in (("progress", "Progression"), ("elapsed", "Temps écoulé"),
                             ("left", "Temps restant estimé")):
            column = QVBoxLayout()
            label = QLabel(caption)
            label.setProperty("role", "muted")
            value = QLabel()
            value.setStyleSheet("font-size: 22px; font-weight: 600;")
            column.addWidget(label)
            column.addWidget(value)
            metrics.addLayout(column, 1)
            self.metrics[key] = value
        self.metrics["left"].setToolTip(
            "Calculé à partir des durées observées ; « Inconnu » tant qu'il y en a trop peu.")
        body.addLayout(metrics)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setStyleSheet(
            f"QProgressBar {{ background: {PALETTE['bg_elevated']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background: {PALETTE['status_ok']}; border-radius: 3px; }}")
        body.addWidget(self.bar)

        self.notice = QLabel()
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setWordWrap(True)
        self.notice.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.notice)

        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        self.steps_layout = QVBoxLayout(holder)
        self.steps_layout.setContentsMargins(0, 0, 12, 0)
        self.steps_layout.setSpacing(0)
        self.steps_layout.addStretch()
        zone.setWidget(holder)
        body.addWidget(zone, 1)

        rule = QFrame()
        rule.setObjectName("HairlineH")
        body.addWidget(rule)
        spend = QHBoxLayout()
        caption = QLabel("Dépense supplémentaire")
        caption.setProperty("role", "muted")
        self.spent = QLabel()
        self.spent.setStyleSheet("font-weight: 600;")
        spend.addWidget(caption)
        spend.addStretch()
        spend.addWidget(self.spent)
        body.addLayout(spend)

        actions = QHBoxLayout()
        self.buttons: dict[str, QPushButton] = {}
        for key, text, name, handler in (
                ("resume", "Reprendre", "PrimaryButton", self._reprendre),
                ("manual", "Ne pas reprendre seule", "", self._reprise_manuelle),
                ("commands", "Modifier les tests", "", self._modifier_tests),
                ("integrate", "Intégrer au projet", "PrimaryButton", self._integrer),
                ("report", "Ouvrir le rapport", "", self._rapport),
                ("force", "Livrer malgré les réserves", "", self._forcer),
                ("suspend", "Suspendre", "", self._suspendre),
                ("stop", "Arrêter", "DangerButton", self._arreter)):
            button = QPushButton(text)
            if name:
                button.setObjectName(name)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(handler)
            actions.addWidget(button)
            self.buttons[key] = button
        actions.addStretch()
        body.addLayout(actions)
        layout.addWidget(self.content, 1)
        self.empty = QLabel("Aucune mission. Décrivez votre demande dans Cadrage, puis confirmez-la.")
        self.empty.setProperty("role", "subtitle")
        layout.addWidget(self.empty, 1, Qt.AlignmentFlag.AlignTop)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self.recharger()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.recharger()
        self._timer.start()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        self._timer.stop()
        super().hideEvent(event)

    def ouvrir(self, run_id: str) -> None:
        self._run_id = run_id
        self.recharger()

    def recharger(self) -> None:
        service, project = self._vm.coordination, self._vm.get_active_project()
        runs = (service.runs.runs(project.coordination_id)
                if service and project and project.coordination_id else [])
        self.choice.blockSignals(True)
        self.choice.clear()
        for run in runs:
            self.choice.addItem(self._entree(run), run["id"])
        if not any(r["id"] == self._run_id for r in runs):
            self._run_id = runs[0]["id"] if runs else None
        self.choice.setCurrentIndex(max(0, self.choice.findData(self._run_id)) if runs else -1)
        self.choice.blockSignals(False)
        self.choice.setVisible(len(runs) > 1)
        self.content.setVisible(bool(runs))
        self.title.setVisible(bool(runs))
        self.empty.setVisible(not runs)
        self._tick()

    def _entree(self, run: dict) -> str:
        when = datetime.fromtimestamp(run["created_at"]).strftime("%d/%m %H:%M")
        return f"{when} · {RUN_STATES[run['state']]} · {self._vm.coordination.lot_title(run['title'])}"

    def _choisir(self, index: int) -> None:
        self._run_id = self.choice.itemData(index)
        self._tick()

    def _tick(self) -> None:
        if self._run_id is None:
            return
        service = self._vm.coordination
        view = service.overview(self._run_id)
        run, steps = view["run"], view["steps"]
        state = run["state"]
        self.title.setText(service.lot_title(run["title"]))
        self.choice.setItemText(self.choice.currentIndex(), self._entree(run))
        self.metrics["progress"].setText(f"{view['progress']} %")
        self.metrics["elapsed"].setText(duration_text(view["elapsed"]))
        self.metrics["left"].setText(left_text(view))
        self.bar.setValue(view["progress"])
        needs_user = state in ("attention", "suspended")
        planned = state == "suspended" and run["resume_at"]
        text = f"{RUN_STATES[state]}. {run['message']}".strip()
        if planned:
            when = datetime.fromtimestamp(run["resume_at"]).strftime("%d/%m à %H:%M")
            text += (f"\nReprise automatique prévue le {when}, si l'application est ouverte. "
                     "Aucun crédit payant ne sera utilisé.")
        self.notice.setText(text)
        self.notice.setStyleSheet(
            f"color: {PALETTE['status_wait' if needs_user else 'text_secondary']};")
        self.notice.setVisible(state != "running")
        while len(self._rows) < len(steps):
            row = StepRow()
            self.steps_layout.insertWidget(len(self._rows), row)
            self._rows.append(row)
        now = datetime.now().timestamp()
        for index, row in enumerate(self._rows):
            row.setVisible(index < len(steps))
            if index < len(steps):
                step = steps[index]
                spent = step["duration_s"] + (now - step["running_since"] if step["running_since"] else 0)
                row.update_step(step, service.agent_label(step["agent"]), spent)
        amount = f"{run['spent']:.2f} €".replace(".", ",")
        if run["spent_unknown"]:
            amount += f" constaté · non vérifiable pour {run['spent_unknown']}"
        self.spent.setText(amount)
        busy = view["executing"]
        shown = {"manual": bool(planned), "resume": needs_user or state == "queued", "commands": needs_user,
                 "force": state == "attention",
                 "suspend": state == "running", "stop": state not in ("delivered", "cancelled"),
                 "report": bool(run["report"]),
                 "integrate": state == "delivered" and run["head_sha"] != run["base_sha"]}
        for key, button in self.buttons.items():
            button.setVisible(shown[key])
            button.setEnabled(key in ("suspend", "stop", "report") or not busy)

    # ------------------------------------------------------------ actions

    def _demander(self, title: str, text: str) -> bool:
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def _agir(self, action) -> bool:
        try:
            action()
        except (ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Action impossible", str(exc))
            return False
        finally:
            self.recharger()
        return True

    def _reprendre(self) -> None:
        self._agir(lambda: self._vm.coordination.start(self._run_id))

    def _reprise_manuelle(self) -> None:
        self._agir(lambda: self._vm.coordination.set_auto_resume(self._run_id, False))

    def _modifier_tests(self) -> None:
        text, ok = QInputDialog.getText(
            self, "Modifier les tests", "Commande exécutée sur une copie du projet "
            "(vide : aucun test). La mission reprendra ensuite.", QLineEdit.EchoMode.Normal,
            self._vm.coordination.run_commands(self._run_id))
        if ok:
            self._agir(lambda: self._vm.coordination.change_commands(self._run_id, text))

    def _suspendre(self) -> None:
        self._vm.coordination.suspend(self._run_id)

    def _arreter(self) -> None:
        if self._demander("Arrêter la mission", "Arrêter définitivement cette mission ? "
                          "Votre projet reste inchangé."):
            self._agir(lambda: self._vm.coordination.stop(self._run_id))

    def _forcer(self) -> None:
        if self._demander("Livrer malgré les réserves", "Les vérifications ne sont pas concluantes. "
                          "Livrer quand même le résultat dans une branche séparée ?"):
            self._agir(lambda: self._vm.coordination.engine.deliver_anyway(self._run_id))

    def _integrer(self) -> None:
        run = self._vm.coordination.runs.run(self._run_id)
        if self._demander("Intégrer au projet", f"Ajouter ce résultat à la branche "
                          f"{run['base_branch']} de votre projet ?"):
            if self._agir(lambda: self._vm.coordination.engine.integrate(self._run_id)):
                QMessageBox.information(self, "Intégré", f"La branche {run['base_branch']} "
                                        "contient maintenant le résultat.")

    def _rapport(self) -> None:
        run = self._vm.coordination.runs.run(self._run_id)
        QDesktopServices.openUrl(QUrl.fromLocalFile(run["report"]))
