"""Service de coordination : réflexion, agents et missions, sans dépendance Qt."""

from __future__ import annotations

import json
from pathlib import Path
import shlex
import sqlite3
import subprocess
import threading
import time


class CoordinationService:
    """Façade unique entre l'interface et les moteurs de coordination."""

    def __init__(self, store, data_dir: Path, agents=None, catalogue_path: Path | None = None) -> None:
        from agents import AgentPool
        from orchestrator import Orchestrator, RunStore

        self.store = store
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.pool = AgentPool(self.data_dir / "agents.json", agents)
        self.runs = RunStore(self.data_dir / "missions.db")
        self.engine = Orchestrator(store, self.runs, self.pool, self.data_dir / "travail")
        self.catalogue_path = Path(catalogue_path or self.data_dir / "catalogue.db")
        self._active: dict[str, tuple] = {}
        self._reflection = threading.Event()
        import local_history

        local_history.HOME = self.data_dir / "historiques"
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
                "state": state.state, "detail": state.detail, "quota": state.quota,
                "models": self._models(agent)})
        rows += [{"id": None, "label": label, "provider": provider, "access": "", "note": "",
                  "advanced": False, "enabled": False, "coordinator": False,
                  "state": "not_connected", "detail": detail, "quota": "—"}
                 for label, provider, detail in NOT_CONNECTED]
        return rows

    def _models(self, agent) -> list[str]:
        """Une ligne par modèle : son rôle annoncé par le fournisseur, puis ce qui a été observé ici."""
        from agents import LEVELS, Model
        from method import plural

        seen, lines = self.pool.observed(agent.id), []
        for model in agent.models or (Model("", agent.levels()[0], "", "", "", ""),):
            ok, count, median = seen.get(agent.fitted(model.level).key.partition("/")[2], (0, 0, 0))
            facts = (f"{plural(ok, 'réussite')} sur {plural(count, 'essai')}" + (f", {median:.0f} s en médiane" if median else "")
                     if count else "pas encore observé ici")
            name = (model.name or "modèle par défaut").capitalize().replace("Gpt", "GPT") + ", niveau " if agent.models else "Niveau "
            lines.append(f"{name}{LEVELS[model.level]}" + (f" (annoncé : {model.declared})" if model.declared else "")
                         + f" · {facts}")
        return lines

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

    def _manifeste_path(self, project_id: str) -> Path:
        return self.data_dir / "reprises" / f"{project_id}.json"

    def _lire_manifeste(self, project_id: str) -> dict | None:
        try:
            return json.loads(self._manifeste_path(project_id).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    @staticmethod
    def _contrat() -> str:
        """Empreinte des consignes : une reprise faite avec d'autres règles est à refaire."""
        import hashlib

        import framing
        import method
        import workspace

        return hashlib.sha256("\0".join((framing.RULES, framing.SNAPSHOT_RULES, method.RULES, method.TAKEOVER,
                                         workspace.RESUME.request)).encode()).hexdigest()[:16]

    def _ecrire_manifeste(self, project_id: str, sources: dict,
                          inventaire: dict | None = None, cadrage: str = "",
                          releve: list[str] = (), *, evidence: dict | None = None) -> None:
        path = self._manifeste_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sources": sources,
                                    "inventaire": inventaire or sources,
                                    "cadrage": cadrage, "releve": list(releve), "contrat": self._contrat(),
                                    "date": time.time(), "evidence": evidence or {}}, ensure_ascii=False),
                        encoding="utf-8")

    def _reprise(self, project_id: str) -> tuple[dict, dict] | None:
        """(manifeste, cadrage) de la dernière reprise, dans sa version la plus récente."""
        manifeste = self._lire_manifeste(project_id)
        if not manifeste or manifeste.get("contrat") != self._contrat():
            return None
        rows = self.store.framings(project_id)
        found = next((f for f in rows if f["id"] == manifeste.get("cadrage")), None)
        while found is not None:
            suite = next((f for f in rows if f["parent_id"] == found["id"]), None)
            if suite is None:
                break
            found = suite
        if found is None or found["decision"] in ("rejected", "correction"):
            return None
        return manifeste, found

    def _documents_changes(self, project_id: str, root: str) -> int:
        """Documents modifiés depuis la dernière reprise, y compris par une mission intégrée."""
        from framing_sources import etat_sources

        manifeste = self._lire_manifeste(project_id)
        if not manifeste or not manifeste.get("cadrage"):
            return 0
        try:
            etat = etat_sources(root, manifeste["inventaire"])
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0
        return len(etat["changes"]) + len(etat["disparus"])

    def reprise_inchangee(self, project_id: str, root: str) -> dict | None:
        """Dernière reprise, réutilisable si aucun document n'a changé, sans IA."""
        from framing_sources import etat_sources

        reprise = self._reprise(project_id)
        if reprise is None or not etat_sources(root, reprise[0]["inventaire"])["inchange"]:
            return None
        return reprise[1]

    def _adoption(self, project_id: str, root: str, idea: str, parent_id: str | None) -> dict | None:
        """Proposition écrite sans IA quand la demande nomme une branche existante à reprendre."""
        from orchestrator import adopted, adoption

        parent = next((f["payload"] for f in self.store.framings(project_id) if f["id"] == parent_id), None)
        if parent is not None and not adopted(parent):
            return None
        return adoption(root, idea, parent)

    def reflect(self, project_id: str, root: str, idea: str, parent_id: str | None = None) -> str:
        from reflection import reflect
        from workspace import action_of

        self._reflection.clear()
        start = time.time()
        repris = self._adoption(project_id, root, idea, parent_id)
        if repris is not None:
            return self.store.add_framing(project_id, idea, repris, parent_id=parent_id)
        self.refresh_history(root)
        action = action_of(idea)
        precedents, connus, reprise = None, [], action is not None and action.id == "reprise"
        if parent_id is None and reprise:
            dernier = self.reprise_inchangee(project_id, root)
            if dernier is not None:
                return dernier["id"]      # actualisation locale : aucun appel IA
            connue = self._reprise(project_id)
            if connue is not None and connue[1]["decision"] == "approved":
                # Ce qui est validé figure déjà dans le référentiel transmis. Toute autre
                # demande relit les documents : leur contenu n'est nulle part ailleurs.
                precedents, connus = connue[0]["sources"], connue[0].get("releve", [])
        facts = self.action_facts(project_id, root, idea)
        try:
            tools = self.tools(project_id, root)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # Le cadrage continue, mais l'absence du catalogue est dite, jamais masquée.
            tools = None
            facts["catalogue d'outils"] = f"Indisponible, aucun outil n'a pu être comparé : {exc}"
        methode, empreintes = self._method_for(project_id, root), []
        if parent_id is None and reprise:
            # Ce que les documents énumèrent est relevé ici : l'IA rapproche et ordonne, elle ne cherche pas.
            from framing_sources import empreinte, relever

            releve = relever(root, precedents, connus=connus)
            methode |= {"releve": releve["elements"], "releve_incomplet": releve["laisses"],
                        "releve_documents": releve["documents"]}
            empreintes = [*connus, *map(empreinte, releve["elements"].values())]
        manifeste_sortie: dict = {}
        framing_id, agent = reflect(
            self.store, project_id, root, idea, self.pool, parent_id=parent_id,
            cancel=self._reflection, tools=tools, facts=facts,
            method=methode, precedents=precedents,
            manifest=manifeste_sortie)
        if manifeste_sortie.get("inventaire") and parent_id is None and reprise:
            self._ecrire_manifeste(project_id, manifeste_sortie["sources"],
                                   manifeste_sortie.get("inventaire"), framing_id, empreintes,
                                   evidence={"revision": manifeste_sortie.get("revision"),
                                             "segments_lus": manifeste_sortie.get("segments_lus", {})})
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
            # Un projet encore sans tests : ceux que la mission créera seront cherchés après coup.
            argv = detect_commands(root) or [["auto"]]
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
        from toolbox import mission_tools

        rows = {f["id"]: f for f in self.store.framings(project_id)}
        try:
            tools = mission_tools(rows[framing_id]["payload"], self.catalogue(), root)
        except (sqlite3.Error, OSError) as exc:
            raise ValueError(f"Liste des outils illisible : {exc}") from None
        if rows[framing_id]["decision"] is None:
            if not rows[framing_id]["payload"]["lots"]:
                raise ValueError("Ce cadrage ne contient aucun travail à réaliser.")
            self.store.decide_framing(framing_id, "approved", "Utilisateur",
                                      "Confirmé dans l'interface", self.choices(framing_id))
        elif rows[framing_id]["decision"] != "approved":
            raise ValueError("Cette proposition a été remplacée : confirmez la plus récente.")
        self.refresh_history(root)
        tools["reference"] = self.method(project_id)["text"]
        run_id = self.engine.create(framing_id, root, parsed, tools)
        self._remember(project_id, parsed)
        self.start(run_id)
        return run_id

    def choices(self, framing_id: str) -> dict[int, str]:
        """Choix de l'utilisateur pour ce cadrage précis ; une révision repart sans choix."""
        return {int(n): label for n, label in self._read("choix.json").get(framing_id, {}).items()}

    def choose(self, framing: dict, number: int, label: str | None) -> None:
        """Enregistre ou retire un choix. Rien d'autre ne se produit."""
        from decisions import options

        if framing["decision"] in ("approved", "rejected"):
            raise ValueError("Cette proposition est déjà décidée.")
        answers = self.choices(framing["id"])
        answers.pop(number, None)
        if label is not None:
            if label not in [o[1] for o in options(framing["payload"])[number]["options"]]:
                raise ValueError("Choix inconnu.")
            answers[number] = label
        self._save("choix.json", framing["id"], answers)

    def validate(self, framing_id: str, project_id: str, commands: str) -> None:
        """Valide le référentiel proposé, sans créer de mission ni toucher au projet."""
        parsed = self.parse_commands(commands)
        framing = next(f for f in self.store.framings(project_id) if f["id"] == framing_id)
        if not framing["payload"].get("method"):
            raise ValueError("Cette proposition ne contient aucune fondation à valider.")
        if framing["decision"] is None:
            self.store.decide_framing(framing_id, "approved", "Utilisateur", "Fondations validées sans mission",
                                      self.choices(framing_id))
        elif framing["decision"] != "approved":
            raise ValueError("Cette proposition a été remplacée : confirmez la plus récente.")
        if parsed:
            self._remember(project_id, parsed)

    def checks(self, project_id: str | None, root: str) -> dict:
        """Tests du projet : approuvés ou seulement proposés, et dernier résultat mesuré."""
        from reflection import head

        measure = self._read("mesures.json").get(project_id) if project_id else None
        try:
            current = bool(measure) and measure["commit"] == head(root)
        except ValueError:
            current = False
        return {"commands": self.commands(project_id or "", root), "measure": measure, "current": current,
                "approved": project_id in self._read("verifications.json")}

    def save_checks(self, project_id: str, commands: str) -> None:
        parsed = self.parse_commands(commands)
        if not parsed:
            raise ValueError("Aucune commande de tests indiquée.")
        self._remember(project_id, parsed)

    def _remember(self, project_id: str, commands: list[list[str]]) -> None:
        self._save("verifications.json", project_id, commands)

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

    # ------------------------------------------- méthode et historique local

    @staticmethod
    def versioned(root: str) -> bool:
        from local_history import versioned

        return versioned(root)

    @staticmethod
    def enable_history(root: str) -> None:
        """Avec l'accord de l'utilisateur : son dossier ne change pas."""
        from local_history import enable

        enable(root)

    @staticmethod
    def refresh_history(root: str) -> list[str]:
        """Sans Git, enregistre l'état du dossier avant de le lire ; sinon ne fait rien."""
        from local_history import active, record

        return record(root) if active(root) else []

    @staticmethod
    def _proven(run: dict) -> str:
        """Une livraison ne prouve quelque chose que testée et contrôlée sans réserve."""
        review, tests = run["review"] or {}, (run["tests"] or {}).get("results", [])
        real = [t for t in tests if not t.get("tool")]
        clean = (review.get("verdict") == "approved" and real and all(t["status"] == "passed" for t in tests)
                 and all(c["status"] == "met" for c in review.get("criteria", [])))
        return "prouvé" if clean else "à vérifier"

    def method(self, project_id: str | None) -> dict:
        """Référentiel du projet, rejoué depuis les cadrages validés, et état des sept phases."""
        import method
        from orchestrator import lot_title

        framings = self.store.framings(project_id) if project_id else []
        runs = self.runs.runs(project_id) if project_id else []
        by_framing = {r["framing_id"]: r for r in runs}

        def outcome(framing_id: str) -> str | None:
            run = by_framing.get(framing_id)
            return self._proven(run) if run and run["state"] == "delivered" else None

        items = method.reference(framings, outcome)
        return {"items": items, "phases": method.phases(items, runs, self._proven),
                "text": method.as_text(items, runs, lot_title)}

    def _method_for(self, project_id: str, root: str) -> dict:
        """Référentiel transmis à la réflexion, avec ce que l'historique local laisse de côté."""
        from local_history import active, left_out

        state = self.method(project_id)
        left = left_out(root) if active(root) else []
        if left:
            shown = ", ".join(left[:8]) + (f" et {len(left) - 8} autre(s)" if len(left) > 8 else "")
            note = ("Non lus ni modifiables ici, car ce sont des projets Git distincts ou des fichiers de plus "
                    f"de 20 Mo : {shown}. Un projet distinct s'ajoute séparément depuis Projet > Ajouter.")
            state["notes"] = [note]
            state["text"] += "\n" + note
        return state

    def export_method(self, project_id: str, name: str) -> Path:
        import method

        state = self.method(project_id)
        path = self.data_dir / "rapports" / f"referentiel-{project_id[:8]}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(method.as_markdown(name, state["items"], state["phases"],
                                           self.store.framings(project_id)), encoding="utf-8")
        return path

    # ------------------------------------------------- actions du projet

    def _read(self, name: str) -> dict:
        try:
            return json.loads((self.data_dir / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, name: str, key: str, value) -> None:
        saved = self._read(name)
        saved[key] = value
        path = self.data_dir / name
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        partial.replace(path)

    def measure_tests(self, project_id: str, root: str, commands: str) -> dict:
        """Lance sur une copie les tests que l'utilisateur vient d'approuver ; aucune IA."""
        parsed = self.parse_commands(commands)
        if not parsed:
            raise ValueError("Aucune commande de tests indiquée.")
        self._reflection.clear()
        self.refresh_history(root)
        measure = self.engine.measure(root, parsed, self._reflection)
        self._remember(project_id, parsed)
        self._save("mesures.json", project_id, measure)
        return measure

    def last_measure(self, project_id: str, root: str) -> dict | None:
        """Dernière mesure, seulement si elle décrit encore la version courante."""
        from reflection import head

        measure = self._read("mesures.json").get(project_id)
        return measure if measure and measure["commit"] == head(root) else None

    def action_facts(self, project_id: str, root: str, idea: str) -> dict[str, str]:
        from workspace import action_of, facts

        if action_of(idea) is None:
            return {}
        return facts(idea, root, technologies=self.technologies(root),
                     measure=self.last_measure(project_id, root), search=self.last_search(project_id))

    def workspace(self, project_id: str | None, root: str, known: dict | None = None) -> dict:
        """Ce que Projet et Structure montrent : missions, outils et quarantaine réels.

        ``known`` est une lecture précédente : ses outils sont repris sans relire le dossier avec Git.
        """
        runs = self.runs.runs(project_id) if project_id else []
        try:
            if known is not None:
                tools, error = known["tools"], known["tools_error"]
            else:  # un projet jamais cadré n'a pas encore d'identifiant, mais ses outils se voient déjà
                tools, error = self.tools(project_id or "nouveau", root), ""
        except (sqlite3.Error, OSError, ValueError) as exc:
            tools, error = [], f"Liste des outils illisible : {exc}"
        candidates = (self.last_search(project_id) or {}).get("candidats", []) if project_id else []
        if known is not None:
            found = known["found"]
        else:
            from workspace import traces

            try:
                found = traces(root)
            except OSError:
                found = {}
        return {"runs": runs, "tools": tools, "tools_error": error, "candidates": len(candidates),
                "held": self.quarantine.held(root), "method": self.method(project_id),
                "found": found, "structure": self.structure(project_id, found, root)}

    def structure(self, project_id: str | None, found: dict | None = None,
                  root: str | None = None) -> dict:
        """Arbre du projet : validé, proposé ou seulement détecté dans les fichiers ; rien d'ajouté."""
        import re

        import method
        from orchestrator import lot_title

        framings = self.store.framings(project_id) if project_id else []
        runs = self.runs.runs(project_id) if project_id else []
        items = self.method(project_id)["items"]
        # La prochaine étape affichée suit la priorité déclarée par une source,
        # à périmètre égal (feuilles ouvertes de la feuille de route).
        # Seules les feuilles comptent : un parent et ses enfants ne sont pas
        # comptés deux fois. Les acquis historiques sont mesurés à part des
        # missions AI Coordinator, jamais présentés comme des preuves de mission.
        route = [i for i in items if i["phase"] == "route" and i["state"] != "retiré"]
        parents = {i.get("parent") for i in route if i.get("parent")}
        feuilles = [i for i in route if i["id"] not in parents]
        past = sum(i["state"] == method.PAST for i in feuilles)
        prouvees = sum(i["state"] == "terminé" for i in feuilles)
        total_feuilles = len(feuilles)
        avancement = {
            "projet_pct": round(100 * (past + prouvees) / total_feuilles) if total_feuilles else None,
            "missions_pct": round(100 * prouvees / total_feuilles) if total_feuilles else None,
            "prouvees": prouvees, "historiques": past,
            "ouvertes": total_feuilles - past - prouvees, "total": total_feuilles,
        }
        steps = [i for i in feuilles if i["state"] != method.PAST]
        prochaine = method.next_step(items)
        last, analysis = (framings[-1] if framings else None), ""
        if last is not None:
            author = self.runs.author(last["id"])
            matches = (re.match(r"([0-9a-f]{40}):", s) for s in last["payload"]["sources"])
            version = next((m[1][:8] for m in matches if m), "")
            analysis = (f"Dernière analyse : {last['created_at'][:16]} UTC"
                        + (f" par {self.agent_label(author['agent'])}" if author else "")
                        + (f", version {version}" if version else ""))
        waiting = last is not None and last["decision"] is None
        proposed = last["payload"].get("method") or [] if waiting else []
        ecarts, changes = (), 0
        if root and items:
            changes = self._documents_changes(project_id, root)
        if root:
            try:
                from project_audit import inventory
                from reflection import git

                _, entries = inventory(root)
                propre = not git(root, "status", "--short", "--untracked-files=no").strip()
                ecarts = method.incoherences(items, runs, {e.path for e in entries}, propre)
            except Exception:  # vue informative : une lecture impossible ne la casse pas
                ecarts = ()
        return {"nodes": method.outline(items, runs, self._proven, framings, lot_title,
                                        lambda run: self.overview(run["id"])["progress"],
                                        found, proposed),
                "done": prouvees, "total": len(steps), "past": past,
                "avancement": avancement,
                "found": any((found or {}).values()), "proposed": len(proposed),
                "vision": next((method.short(i["text"], 240) for i in items if i["phase"] == "vision" and i["state"] != "retiré"), ""),
                "next": method.short(prochaine["text"], 120) if prochaine else "",
                "analysis": analysis, "empty": not items,
                "incoherences": ecarts, "changes": changes, "waiting": waiting}

    # --------------------------------------------------- nettoyage local

    @property
    def quarantine(self):
        from cleanup import Quarantine

        return Quarantine(self.data_dir / "quarantaine")

    def scan_local(self, root: str) -> list[dict]:
        from cleanup import scan

        return scan(root)

    # ------------------------------------------------- outils du catalogue

    def catalogue(self):
        from catalogue import Catalogue
        from toolbox import prepare

        self.catalogue_path.parent.mkdir(parents=True, exist_ok=True)
        catalogue = Catalogue(self.catalogue_path)
        prepare(catalogue)
        return catalogue

    @staticmethod
    def technologies(root: str) -> tuple[str, ...]:
        from .project_discovery import discover_project

        return tuple(t for t in discover_project(root).tags if t not in ("git", "configuration"))

    def tools(self, project_id: str, root: str) -> list[dict]:
        from toolbox import offers

        return offers(self.catalogue(), project_id, root, self.technologies(root))

    def tool_searches(self, root: str) -> dict:
        """Mots techniques qui seront envoyés à GitHub, à montrer avant l'envoi."""
        from toolbox import searches

        return searches(self.technologies(root))

    def last_search(self, project_id: str) -> dict | None:
        return self._read("recherches.json").get(project_id)

    def search_tools(self, project_id: str, root: str, client=None) -> dict:
        from veille import ClientGitHub, rechercher

        catalogue = self.catalogue()
        report = rechercher(catalogue, client or ClientGitHub(catalogue, max_requetes=30),
                            self.tool_searches(root))
        self._save("recherches.json", project_id, report)
        return report

    def decide_tool(self, project_id: str, url: str, decision: str, reason: str) -> None:
        """Décision de l'utilisateur : ``candidat`` (ajouter), ``valide`` ou ``rejete``."""
        catalogue = self.catalogue()
        report = self.last_search(project_id) or {"candidats": []}
        found = next((c for c in report["candidats"] if c["url"] == url), None)
        tool = catalogue.outil_par_url(url)
        if tool is None:
            if found is None:
                raise ValueError("Outil inconnu.")
            measures = found.get("mesures") or {}
            catalogue.ajouter(found["nom"], url, usage=found["usage"] or None,
                              categorie=found["besoin"], licence=measures.get("licence"),
                              activite=measures.get("activite"),
                              version_observee=measures.get("version_observee"))
            tool = catalogue.outil_par_url(url)
            for criterion, value in (found.get("evaluation") or {}).items():
                catalogue.evaluer(tool["id"], criterion, value["note"], value["justification"])
        if decision != "candidat":
            catalogue.modifier(tool["id"], statut=decision, justification=reason)
        catalogue.associer(tool["id"], project_id)
        if found is not None:
            report["candidats"].remove(found)
            self._save("recherches.json", project_id, report)

    # ------------------------------------------------- reprise automatique

    def set_auto_resume(self, run_id: str, enabled: bool) -> None:
        self.runs.update_run(run_id, auto_resume=int(enabled),
                             **({} if enabled else {"resume_at": None}))

    def resume_due(self, now: float | None = None) -> list[str]:
        """Reprend les missions dont le forfait est revenu, jamais avec des crédits payants."""
        from agents import ADVANCED
        from orchestrator import MAX_RESUMES, RELAPSE_S

        now = now if now is not None else time.time()
        resumed = []
        for run in self.runs.runs():
            if run["state"] != "suspended" or not run["auto_resume"] or self.executing(run["id"]):
                continue
            need, due = run["waiting"], run["resume_at"] and run["resume_at"] <= now
            if not due:
                # Une autre IA autorisée et assez compétente peut revenir avant l'heure prévue, ou sans heure connue.
                if (not need or run["resumes"] >= MAX_RESUMES
                        or now - (run["resumed_at"] or 0) < RELAPSE_S or self.pool.select(**need) is None):
                    continue
            else:
                # Une IA trop limitée pour la mission ne justifie pas de la relancer.
                need = need or {"level": ADVANCED}
                for agent in self.pool.eligible(**need):
                    self.pool.status(agent.id, refresh=True)
            if due and self.pool.select(**need) is None:
                reset = self.pool.next_reset()
                self.runs.update_run(run["id"], resume_at=reset + 60 if reset and reset > now else None)
                if not reset or reset <= now:
                    self.runs.event(run["id"], "Aucune IA disponible pour l'instant. La mission repartira dès qu'une IA "
                                    "autorisée et assez compétente le sera." if run["waiting"] else
                                    "Aucune IA disponible : la reprise vous revient.")
                continue
            self.runs.update_run(run["id"], resumes=run["resumes"] + 1, resumed_at=now)
            self.runs.event(run["id"], "Agent de nouveau disponible : reprise automatique.")
            self.start(run["id"])
            resumed.append(run["id"])
        return resumed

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
