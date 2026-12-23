"""Service de coordination : réflexion, agents et missions, sans dépendance Qt."""

from __future__ import annotations

import json
from pathlib import Path
import shlex
import threading
import time


class CoordinationService:
    """Façade unique entre l'interface et les moteurs de coordination."""

    def __init__(self, store, data_dir: Path, agents=None) -> None:
        from agents import AgentPool
        from orchestrator import Orchestrator, RunStore

        self.store = store
        self.data_dir = Path(data_dir)
        self.pool = AgentPool(self.data_dir / "agents.json", agents)
        self.runs = RunStore(self.data_dir / "missions.db")
        self.engine = Orchestrator(store, self.runs, self.pool, self.data_dir / "travail")
        self._active: dict[str, tuple] = {}
        self._reflection = threading.Event()
        self.runs.recover()

    # ------------------------------------------------------------- agents

    def agents(self, *, refresh: bool = False) -> list[dict]:
        """État mesuré de chaque agent ; peut durer quelques secondes."""
        from agents import NOT_CONNECTED

        settings = self.pool.settings()
        rows = []
        for agent in self.pool.agents.values():
            state = self.pool.status(agent.id, refresh=refresh)
            rows.append({
                "id": agent.id, "label": agent.label, "provider": agent.provider,
                "access": agent.access, "note": agent.note, "advanced": agent.advanced,
                "enabled": settings["enabled"][agent.id],
                "coordinator": settings["coordinator"] == agent.id,
                "state": state.state, "detail": state.detail, "quota": state.quota})
        rows += [{"id": None, "label": label, "provider": provider, "access": "", "note": "",
                  "advanced": False, "enabled": False, "coordinator": False,
                  "state": "not_connected", "detail": detail, "quota": "—"}
                 for label, provider, detail in NOT_CONNECTED]
        return rows

    def agent_label(self, agent_id: str) -> str:
        if agent_id == "local":
            return "AI Coordinator"
        agent = self.pool.agents.get(agent_id)
        return agent.label if agent else (agent_id or "À attribuer")

    # ---------------------------------------------------------- réflexion

    @staticmethod
    def lot_title(lot: str) -> str:
        from orchestrator import lot_title

        return lot_title(lot)

    def reflect(self, project_id: str, root: str, idea: str, parent_id: str | None = None) -> str:
        from reflection import reflect

        self._reflection.clear()
        start = time.time()
        framing_id, agent = reflect(self.store, project_id, root, idea, self.pool,
                                    parent_id=parent_id, cancel=self._reflection)
        self.runs.set_author(framing_id, agent, time.time() - start)
        return framing_id

    def cancel_reflection(self) -> None:
        self._reflection.set()

    def second_opinion(self, framing: dict, root: str) -> str:
        from reflection import second_opinion

        self._reflection.clear()
        author = self.runs.author(framing["id"])
        agent, content = second_opinion(framing, root, self.pool, cancel=self._reflection,
                                        author=author["agent"] if author else None)
        self.runs.add_opinion(framing["id"], agent, content)
        return agent

    # ----------------------------------------------------------- missions

    def _commands_path(self) -> Path:
        return self.data_dir / "verifications.json"

    def commands(self, project_id: str, root: str) -> str:
        """Commandes déjà approuvées pour ce projet, sinon une suggestion."""
        from orchestrator import detect_commands

        try:
            saved = json.loads(self._commands_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        argv = saved.get(project_id)
        if argv is None:
            argv = detect_commands(root)
        return " && ".join(self._join(a) for a in argv)

    @staticmethod
    def _join(argv: list[str]) -> str:
        return " ".join(f'"{a}"' if " " in a else a for a in argv)

    @staticmethod
    def parse_commands(text: str) -> list[list[str]]:
        """Découpe des commandes sans jamais passer par un interpréteur."""
        result = []
        for part in text.split("&&"):
            if not part.strip():
                continue
            lexer = shlex.shlex(part.strip(), posix=True, punctuation_chars=False)
            lexer.whitespace_split, lexer.escape, lexer.commenters = True, "", ""
            result.append(list(lexer))
        return result

    def confirm(self, framing_id: str, project_id: str, root: str, commands: str) -> str:
        """Confirme le cadrage, prépare la mission et la démarre."""
        parsed = self.parse_commands(commands)
        existing = self.runs.run_for_framing(framing_id)
        if existing:
            return existing["id"]
        rows = {f["id"]: f for f in self.store.framings(project_id)}
        if rows[framing_id]["decision"] is None:
            if not rows[framing_id]["payload"]["lots"]:
                raise ValueError("Ce cadrage ne contient aucun travail à réaliser.")
            self.store.decide_framing(framing_id, "approved", "Utilisateur",
                                      "Confirmé dans l'interface")
        run_id = self.engine.create(framing_id, root, parsed)
        self._remember(project_id, parsed)
        self.start(run_id)
        return run_id

    def _remember(self, project_id: str, commands: list[list[str]]) -> None:
        try:
            saved = json.loads(self._commands_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        saved[project_id] = commands
        self._commands_path().write_text(json.dumps(saved, indent=2), encoding="utf-8")

    def run_commands(self, run_id: str) -> str:
        return " && ".join(self._join(a) for a in self.runs.run(run_id)["commands"])

    def change_commands(self, run_id: str, text: str) -> None:
        """Remplace les tests d'une mission en pause, puis la reprend."""
        parsed = self.parse_commands(text)
        self.engine.set_commands(run_id, parsed)
        self._remember(self.runs.run(run_id)["project_id"], parsed)
        self.start(run_id)

    def executing(self, run_id: str) -> bool:
        entry = self._active.get(run_id)
        return entry is not None and entry[0].is_alive()

    def start(self, run_id: str) -> None:
        from orchestrator import Control

        if self.executing(run_id):
            return
        control = Control()

        def work() -> None:
            try:
                self.engine.execute(run_id, control)
            except (RuntimeError, ValueError) as exc:
                self.runs.event(run_id, f"Démarrage impossible : {exc}")

        thread = threading.Thread(target=work, name=f"mission-{run_id[:8]}")
        self._active[run_id] = (thread, control)
        thread.start()

    def suspend(self, run_id: str) -> None:
        if self.executing(run_id):
            self._active[run_id][1].suspend()

    def stop(self, run_id: str) -> None:
        if self.executing(run_id):
            self._active[run_id][1].stop()
        else:
            self.engine.cancel(run_id)

    def overview(self, run_id: str) -> dict:
        """Tout ce que l'écran de suivi affiche, issu des seuls faits enregistrés."""
        from orchestrator import elapsed, estimate, progress

        run, steps = self.runs.run(run_id), self.runs.steps(run_id)
        left = None
        if run["state"] == "running":
            left = estimate(steps, self.runs.durations())
        return {"run": run, "steps": steps, "progress": progress(steps),
                "elapsed": elapsed(run), "left": left, "executing": self.executing(run_id)}

    def shutdown(self, timeout_s: float = 30.0) -> bool:
        """Suspend proprement toute activité ; elle pourra reprendre plus tard."""
        self.cancel_reflection()
        for thread, control in self._active.values():
            if thread.is_alive():
                control.suspend()
        deadline = time.monotonic() + timeout_s
        for thread, _ in self._active.values():
            thread.join(max(0.0, deadline - time.monotonic()))
        return not any(thread.is_alive() for thread, _ in self._active.values())
