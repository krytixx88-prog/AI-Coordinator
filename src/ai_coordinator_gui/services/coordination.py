"""Service de coordination : réflexion, agents et missions, sans dépendance Qt."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import shlex
import shutil
import sqlite3
import subprocess
import threading
import time
from typing import NamedTuple
from uuid import uuid4


from .coordination_reports import CoordinationReportsMixin
from .objectifs import ObjectifsMixin


class ScheduledControl(NamedTuple):
    run_id: str
    agreement: str
    attempts: int
    at: float


class CoordinationService(ObjectifsMixin, CoordinationReportsMixin):
    """Façade unique entre l'interface et les moteurs de coordination."""

    def __init__(self, store, data_dir: Path, agents=None, catalogue_path: Path | None = None) -> None:
        import mxc
        from agents import AgentPool
        from orchestrator import Orchestrator, RunStore

        self.store = store
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        mxc.follow(self._read("enceinte.json"))     # jamais changé pendant une mission : lu à l'ouverture seulement
        self.pool = AgentPool(self.data_dir / "agents.json", agents)
        self.runs = RunStore(self.data_dir / "missions.db")
        self._changes: dict = {}    # documents modifiés, recomptés à chaque lecture du dossier
        self._anciens: dict = {}    # échecs comparés à la version d'avant, par mission et version
        self._relus: dict = {}      # états relus dans les documents : projet -> (version et cadrages, résultat)
        self._reunis: dict = {}     # missions déjà présentes dans le projet : (oui ou non, heure de la lecture)
        self._sections: dict = {}   # sections fondatrices par dossier, relues si la version change
        self._registres_lus: dict = {}   # registre des énoncés par fichier, relu si le fichier change
        self._lecons_vues: dict = {}     # projet -> (missions terminées, constats lus avant tout retrait)
        # Une enceinte ne peut pas examiner AppData : les copies de travail vont alors à côté des outils isolés.
        near = mxc.enabled() and os.environ.get("LOCALAPPDATA") and self.data_dir.resolve().is_relative_to(
            Path(os.environ["LOCALAPPDATA"]).resolve().parent)
        self.engine = Orchestrator(store, self.runs, self.pool, mxc.BASE / "travail" if near else self.data_dir / "travail",
                                   home=self.data_dir, former=(mxc.BASE / "travail",))     # MXC a pu être activé puis retiré
        self.engine.requirement_gaps = self.ecarts_exigences
        self.catalogue_path = Path(catalogue_path or self.data_dir / "catalogue.db")
        self.engine.catalogue_decisions = lambda project_id: self.catalogue().decisions(project_id)
        self._active: dict[str, tuple] = {}
        self._starting = threading.Lock()   # une reprise automatique et un clic ne lancent qu'une fois
        self._distants: dict[str, tuple] = {}       # réponse du dépôt distant par dossier
        self._avec_distant: dict[str, bool] = {}
        self._nommes: dict[tuple, bool] = {}        # fichiers cités que le code nomme lui-même
        self._attente: dict[tuple, frozenset] = {}  # fichiers d'une livraison pas encore ajoutée, par versions
        self._revus: dict[str, float] = {}          # dernière recherche d'une IA pour un contrôle prévu
        self._relues: dict[str, float] = {}         # mission en attente : dernière relecture des forfaits
        self._compares: set[str] = set()            # comparaisons en cours
        self._reflection = threading.Event()
        self._essai = threading.Event()      # essai d'un outil : l'arrêter ne touche jamais une demande en cours
        self._prets: dict = {}           # tests essayés pendant la réflexion, par projet
        self.essai_avant = True
        self._watch_tried = 0.0
        self._sauvees = ("", 0.0)   # (jour des dernières copies, heure du prochain essai après un échec)
        self._balaye = False        # restes d'une coupure, retirés une fois par ouverture, hors de l'écran
        import local_history

        local_history.HOME = self.data_dir / "historiques"
        self._init_objectifs()
        for run_id in self.runs.recover():      # coupées à l'instant : les pauses plus anciennes gardent leur état
            self.runs.update_run(run_id, resume_at=self.engine.reopening(self.runs.run(run_id)))

    def sauver_bases(self) -> None:
        """Une copie vérifiée par jour des bases qui ont changé ; après un échec, nouvel essai une heure plus tard."""
        import bases

        jour, now = time.strftime("%Y-%m-%d"), time.time()
        if self._sauvees[0] == jour or now < self._sauvees[1]:
            return
        self._sauvees = ("", now + 3600)
        bases.save((self.store.path, self.runs.path, self.catalogue_path), self.data_dir, jour)
        self._sauvees = (jour, 0.0)

    def garder_bases(self):
        """Garde une connexion ouverte par base tant que l'application vit ; rend la fonction qui les ferme.

        Sans elle, chaque lecture est la dernière : SQLite supprime puis recrée ses fichiers de travail,
        et l'écran attend le disque, l'antivirus ou une autre lecture. Aucune transaction ne reste ouverte.
        """
        ouvertes = []
        for path in (self.store.path, self.runs.path, self.catalogue_path):
            if Path(path).is_file():
                try:
                    db = sqlite3.connect(path, timeout=10)
                    ouvertes.append(db)
                    db.execute("SELECT count(*) FROM sqlite_master").fetchone()
                except sqlite3.Error:
                    pass    # confort seulement : chaque lecture ouvre encore la sienne
        return lambda: [db.close() for db in ouvertes]

    # ------------------------------------------------------------- agents

    def agent_identities(self) -> list[dict]:
        """Identities and local permissions only. No status, model or quota probe."""
        from ressources import MODES, raccordes

        sheets = {sheet["id"]: sheet for sheet in raccordes()}
        settings = self.pool.settings()
        rows = []
        for agent in list(self.pool.agents.values()):
            ident = agent.id
            enabled = bool(settings["enabled"].get(ident))
            sheet = sheets.get(ident)
            rows.append({"id": ident, "label": agent.label, "provider": agent.provider,
                         "advanced": agent.advanced, "enabled": enabled,
                         "coordinator": enabled and settings["coordinator"] == ident,
                         "mode": MODES[sheet["mode"]] if sheet else ""})
        return rows

    def agents(self, *, refresh: bool = False) -> list[dict]:
        """Discover local tools, but probe connections and offers only for authorised agents."""
        from agents import AgentStatus
        from ressources import MODES, acces, raccordes

        known = {sheet["id"] for sheet in raccordes()}
        self.pool.rediscover()  # local discovery only; a detected executable is not a connection
        settings = self.pool.settings()
        agents = list(self.pool.agents.values())
        if not agents:
            return []

        disabled = AgentStatus("not_authorized", "Connexion et quota non vérifiés : autorisez cette IA pour les lire.", "Non mesuré")

        def lire(agent) -> dict:
            ident = agent.id
            # A queued read may not start after a revocation. An activation is
            # handled by the next refresh rather than silently extending this one.
            def autorisee():
                return bool(settings["enabled"].get(ident) and self.pool.settings()["enabled"].get(ident))

            enabled = autorisee()
            try:
                state = self.pool.status(ident, refresh=refresh) if enabled else disabled
                enabled = autorisee()  # an in-flight status may have ended after revocation
                observed = self.pool.observed(ident)  # local history, not a provider probe
                sheet = acces(ident) if ident in known else None
                proof, seen = self._proof(agent, sheet, observed) if sheet else ("", False)
                facts = self._facts(sheet, agent if enabled and state.ready else None, refresh,
                                    authorized=enabled) if sheet else []
                enabled = autorisee()
                models = self._models(agent, observed, live=enabled)
                enabled = autorisee()  # a dynamic model lookup may also have ended after revocation
                if not enabled:
                    state = disabled
                row = {
                    "id": ident, "label": agent.label, "provider": agent.provider,
                    "access": agent.access, "note": agent.note, "advanced": agent.advanced,
                    "enabled": enabled, "coordinator": enabled and settings["coordinator"] == ident,
                    "state": state.state, "detail": state.detail, "quota": state.quota,
                    "models": models,
                    "mode": MODES[sheet["mode"]] if sheet else "", "facts": facts,
                    "proof": proof, "action": self._next_action(agent, sheet, state, enabled, seen) if sheet else None}
                return row
            except Exception:
                # A local read failure never upgrades an unauthorised agent to
                # an apparently available connection.
                enabled = autorisee()
                state = AgentStatus("unknown", "Illisible pour l'instant") if enabled else disabled
                return {
                    "id": ident, "label": agent.label, "provider": agent.provider,
                    "access": agent.access, "note": agent.note, "advanced": agent.advanced,
                    "enabled": enabled, "coordinator": enabled and settings["coordinator"] == ident,
                    "state": state.state, "detail": state.detail, "quota": state.quota,
                    "models": [], "mode": "", "facts": [], "action": None, "proof": ""}

        with ThreadPoolExecutor(max_workers=len(agents)) as executor:
            return list(executor.map(lire, agents))

    def _proof(self, agent, sheet: dict, observed=None) -> tuple[str, bool]:
        """Meilleure preuve disponible : missions réelles, puis vérification, puis essai de mise au point."""
        from method import plural

        seen = (self.pool.observed(agent.id) if observed is None else observed).values()
        ok, count = sum(s[0] for s in seen), sum(s[1] for s in seen)
        if ok:
            return f"Prouvé ici, missions et vérifications : {plural(ok, 'réussite')} sur {count} depuis {self.pool.FRESH_DAYS} jours.", True
        check = self._read("verifications-agents.json").get(agent.id)
        if check:
            when = time.strftime("%d/%m à %H:%M", time.localtime(check["at"]))
            return (f"Vérifié le {when} : {check['text']}", check["ok"])
        return ("Essai de mise au point : " + sheet["preuve"] if sheet["preuve"] else
                "Jamais vérifié : aucune réponse obtenue à ce jour."), False

    @staticmethod
    def _next_action(agent, sheet: dict, state, enabled: bool, proven: bool) -> dict | None:
        """La seule action utile maintenant, expliquée ; rien ne part sans l'accord de l'utilisateur."""
        if not enabled:
            return None
        how = sheet["installation"]
        if state.state == "absent" or (agent.id == "ollama" and not state.ready and not agent.installed()):
            return {"kind": "installer", "text": "Installer", "command": how["commande"], "source": how["source"],
                    "hint": f"Ouvre l'installation officielle dans une fenêtre visible. {how['condition']}"}
        if state.state == "signed_out" and how["connexion"]:
            return {"kind": "connecter", "text": "Se connecter", "command": how["connexion"], "source": how["source"],
                    "hint": f"Ouvre la connexion officielle : vous vous identifiez vous-même. {how['condition']}"}
        if state.ready and enabled and not proven:
            return {"kind": "verifier", "text": "Vérifier", "command": "", "source": "",
                    "hint": "Pose une question de quelques lignes, sans contenu de vos projets, et contrôle la réponse."}
        return None

    @staticmethod
    def open_official(command: str) -> None:
        """Lance une commande du référentiel dans une fenêtre que l'utilisateur voit et contrôle."""
        import ressources

        known = {c for sheet in ressources.raccordes() for c in (sheet["installation"]["commande"], sheet["installation"]["connexion"])}
        if not command or command not in known:
            raise ValueError("Commande inconnue du référentiel.")
        CoordinationService._visible(command)

    @staticmethod
    def _visible(command: str) -> None:
        subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command", command],
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))

    def verify_agent(self, agent_id: str, *, gratuit: str = '') -> dict:
        """Un vrai appel minuscule, sur un contenu inventé, dont la bonne réponse est connue."""
        import tempfile

        from agents import AgentError, appel_autorise

        if not self.pool.settings()["enabled"].get(agent_id):
            raise ValueError("Autorisez d'abord cette IA.")
        choice = self.pool.agents[agent_id]
        if choice.models:   # le modèle le plus léger suffit à prouver que l'accès répond
            choice = choice.using(min(choice.models, key=lambda m: m.level).name)
        schema = {"type": "object", "additionalProperties": False, "required": ["defaut", "correction"],
                  "properties": {"defaut": {"type": "string"}, "correction": {"type": "string"}}}
        text = ("Cette fonction Python doit rendre la moyenne d'une liste, et 0 si la liste est vide.\n"
                "def moyenne(v):\n    return sum(v) / len(v)\n"
                "Dis en une phrase courte quel cas échoue (defaut) et donne la ligne corrigée (correction). Ne lis aucun fichier.")
        try:
            import mxc

            with tempfile.TemporaryDirectory(prefix="aic-appel-", ignore_cleanup_errors=True, dir=mxc.folder()) as folder:
                result = appel_autorise(choice, gratuit, text, cwd=folder, schema=schema, timeout=180.0)
            fix = result.data["correction"].lower()
            good = "0" in fix and ("if" in fix or "or" in fix)
            self.pool.record(choice.key, write=False, duration_s=result.duration_s, model=result.model,
                             error=None if good else AgentError("invalid", "Réponse fausse."))
            said = f"{'réponse juste' if good else 'réponse fausse'} en {result.duration_s:.0f} s ({result.model or choice.model or 'modèle par défaut'})."
        except AgentError as exc:
            good, said = False, f"pas de réponse. {exc}"
            self.pool.report_failure(agent_id, exc)
        found = {"at": time.time(), "ok": good, "text": said}
        self._save("verifications-agents.json", agent_id, found)
        return found

    def other_resources(self) -> dict:
        """Ce que le référentiel connaît sans que l'orchestrateur le pilote, par état."""
        import ressources

        return {ressources.ETATS[state]: [
            {"name": name, "provider": provider, "reason": sheet["raison"], "use": sheet["usage"],
             "mode": ressources.MODES[sheet["mode"]], "present": bool(sheet["programme"] and "shim" not in (shutil.which(sheet["programme"]) or "shim")),
             "facts": f"{sheet['cout'].capitalize()} · quota : {sheet['quota']} · données : {sheet['donnees']}",
             "sources": sheet["sources"], "checked": sheet["verifie"]} for name, provider, sheet in sheets]
            for state, sheets in ressources.autres().items()}

    _releve_lock = threading.Lock()   # Releve.noter relit puis remplace le fichier : une écriture à la fois

    def _facts(self, sheet: dict, agent, refresh: bool, *, authorized: bool = True) -> list[str]:
        """Conditions et offres, relues gratuitement une fois par jour quand l'outil répond."""
        import ressources
        from agents import AgentError

        notes = ressources.Releve(self.data_dir / "ressources-relevees.json")
        due = False
        if agent:
            with self._releve_lock:
                due = refresh or not notes.recent(sheet["id"])
        # No offer reading can follow a status whose authorisation was withdrawn.
        if due and self.pool.settings()["enabled"].get(agent.id):
            try:
                offered = agent.offers()
            except (AgentError, OSError, ValueError):
                offered = None   # l'état affiché dit déjà ce qui ne répond pas
            if offered:
                with self._releve_lock:
                    notes.noter(sheet["id"], offered)
        lines = [f"Quota : {sheet['quota']}. Données : {sheet['donnees']}."]
        with self._releve_lock:
            changes = notes.changements(sheet["id"])
            if not authorized or (agent is not None and not self.pool.settings()["enabled"].get(agent.id)):
                changes = ["Dernier relevé non actualisé : " + text for text in changes]
            lines += changes
        if any(old["id"] == sheet["id"] for old in ressources.perimees()):
            lines.append(f"Fiche lue le {sheet['verifie']} : à relire dans ses sources officielles.")
        return lines

    def _models(self, agent, observed=None, *, live: bool = True) -> list[str]:
        """Une ligne par modèle : son rôle annoncé par le fournisseur, puis ce qui a été observé ici."""
        from agents import LEVELS, Model
        from method import plural

        seen, lines = self.pool.observed(agent.id) if observed is None else observed, []
        def observation(key):
            ok, count, median = seen.get(key, (0, 0, 0))
            return (f"{plural(ok, 'réussite')} sur {plural(count, 'essai')}" + (f", {median:.0f} s en médiane" if median else "")
                    if count else "pas encore observé ici")
        def can_probe():
            return live and bool(self.pool.settings()["enabled"].get(agent.id))

        def configured():
            key = agent.key.partition("/")[2]
            return [f"Modèle indiqué : {agent.model or 'par défaut'} · niveau non vérifié · {observation(key)}"]

        models = agent.models
        if not models:
            # Some adapters discover levels/models by calling the provider.
            # Retain the configured name and stored observations, not live claims.
            if not can_probe():
                return configured()
            level = agent.levels()[0]
            if not can_probe():
                return configured()
            models = (Model("", level, "", "", "", ""),)
        for model in models:
            # Recheck before each adapter call; there may be several models.
            key = agent.using(model.name).key.partition("/")[2] if can_probe() else (model.name or "défaut")
            facts = observation(key)
            name = (model.name or "modèle par défaut").split("/")[-1].capitalize().replace("Gpt", "GPT") + ", niveau " if agent.models else "Niveau "
            lines.append(f"{name}{LEVELS[model.level]}" + (f" (annoncé : {model.declared})" if model.declared else "")
                         + f" · {facts}")
        return lines

    def agent_label(self, agent_id: str) -> str:
        if agent_id == "local":
            return "AI Coordinator"
        agent = self.pool.agents.get(agent_id)
        if agent is None and agent_id:
            from ressources import ancien

            return ancien(agent_id) or agent_id
        return agent.label if agent else "À attribuer"

    # ---------------------------------------------------------- réflexion

    @staticmethod
    def lot_title(lot: str) -> str:
        from orchestrator import lot_title

        return lot_title(lot)

    def _manifeste_path(self, project_id: str) -> Path:
        return self.data_dir / "reprises" / f"{project_id}.json"

    def _lire_manifeste(self, project_id: str) -> dict | None:
        from agents import load_kept

        return load_kept(self._manifeste_path(project_id)) or None

    @staticmethod
    def _contrat() -> str:
        """Empreinte des consignes : une reprise faite avec d'autres règles est à refaire."""
        import hashlib

        import framing
        import method
        import workspace

        return hashlib.sha256("\0".join((framing.RULES, framing.SNAPSHOT_RULES, method.RULES, method.TAKEOVER,
                                         workspace.RESUME.request)).encode()).hexdigest()[:16]

    @staticmethod
    def _empreinte_reference(rows: list, hors: str) -> str | None:
        """Approved decisions are immutable; the draft's own approval is not new external context."""
        import hashlib
        import json

        if not isinstance(rows, list) or not all(isinstance(f, dict) and isinstance(f.get("id"), str) for f in rows):
            return None
        ids = [f["id"] for f in rows]
        if len(set(ids)) != len(ids):
            return None
        approuves = [(f["id"], f.get("decided_at")) for f in rows
                     if f["id"] != hors and f.get("decision") == "approved"]
        return hashlib.sha256(json.dumps(approuves, ensure_ascii=False).encode()).hexdigest()

    def _ecrire_manifeste(self, project_id: str, sources: dict,
                          inventaire: dict | None = None, cadrage: str = "",
                          releve: list[str] = (), releve_incomplet: list[str] = (),
                          releve_omis: list[str] = ()) -> None:
        from agents import keep

        try:
            reference = self._empreinte_reference(self.store.framings(project_id), cadrage)
        except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
            reference = None   # the sources remain useful, but a complete cache hit is not established
        try:
            keep(self._manifeste_path(project_id), {
                "sources": sources, "sources_version": 2, "inventaire": inventaire or sources, "cadrage": cadrage,
                "reference_stamp": reference,
                "releve": list(releve), "releve_incomplet": list(releve_incomplet),
                "releve_omis": list(releve_omis), "contrat": self._contrat(), "date": time.time()})
        except OSError:
            pass   # noté dans la télémétrie : la prochaine reprise relira tout, rien n'est perdu

    def _reprise(self, project_id: str) -> tuple[dict, dict] | None:
        """(manifest, draft) with exact lineage; a child's proof cannot come from its parent."""
        manifeste = self._lire_manifeste(project_id)
        if not manifeste or manifeste.get("contrat") != self._contrat():
            return None
        rows = self.store.framings(project_id)
        reference = self._empreinte_reference(rows, manifeste.get("cadrage"))
        if reference is None:
            return None
        found = next((f for f in rows if f["id"] == manifeste.get("cadrage")), None)
        if (found is None or found["decision"] in ("rejected", "correction")
                or any(f.get("parent_id") == found["id"] for f in rows)):
            return None     # a newer revision needs its own manifest, including after interrupted saving
        stable = bool(manifeste.get("reference_stamp")) and manifeste["reference_stamp"] == reference
        return {**manifeste, "_reference_inchangee": stable}, found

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
        if (reprise is None or not reprise[0].get("_reference_inchangee") or reprise[1]["payload"].get("missing_sources")
                or reprise[0].get("releve_incomplet") or reprise[0].get("releve_omis")
                or any(str(n).startswith(("Relevé incomplet", "Oublié par l'analyse"))
                       for n in reprise[1]["payload"].get("assumptions", ()))):
            # Unchanged bytes do not prove an incomplete reading was completed.
            # In particular, a partial D68 draft must remain a draft, not a cache hit.
            return None
        if not etat_sources(root, reprise[0]["inventaire"])["inchange"]:
            return None
        return reprise[1]

    @staticmethod
    def _meme_demande_reprise(cadrage: dict, idea: str, gratuit: str) -> bool:
        # A document cache is not permission to reuse a different request
        # or a framing approved under a different cost policy.
        return cadrage.get("idea") == idea and (cadrage.get("gratuit") or "") == gratuit

    def _reprise_partielle(self, project_id: str, root: str, idea: str, gratuit: str, reprise):
        """Local preflight: an incomplete draft is never a successful cache hit.

        Reuse it only for the identical request with no new readable evidence
        at the current budget. The user's previous decision remains unchanged.
        """
        from framing_sources import etat_sources, relever
        from reflection import head

        manifeste, cadrage = reprise
        incomplets = manifeste.get("releve_incomplet")
        if (not manifeste.get("_reference_inchangee") or not incomplets or manifeste.get("releve_omis")
                or ("releve_omis" not in manifeste and any(str(n).startswith("Oublié par l'analyse")
                    for n in cadrage["payload"].get("assumptions", ())))
                or not self._meme_demande_reprise(cadrage, idea, gratuit)
                or cadrage["payload"].get("missing_sources")):
            return None, False
        etat = etat_sources(root, manifeste["inventaire"])
        if not etat["inchange"]:
            return None, False
        connus = manifeste.get("releve", ())
        lecture = relever(root, manifeste.get("sources", {}), connus=connus)
        stable = (lecture["revision"] == etat["revision"] and not lecture["elements"]
                  and set(lecture["laisses"]) == set(incomplets)
                  and set(lecture["empreintes"]) == set(connus)
                  and not self._exigences_a_lire(project_id, root, cadrage["id"])
                  and head(root) == etat["revision"])
        return lecture, stable

    def _registre_path(self, project_id: str, framing_id: str) -> Path:
        return self.data_dir / "reprises" / project_id / f"{framing_id}.json"

    def _registres(self, project_id: str | None, aussi: str = "") -> list[tuple[str, dict]]:
        """Registre des énoncés de chaque cadrage validé, du plus ancien au plus récent ; ``aussi`` : une proposition en attente."""
        from agents import load_kept
        from exigences import registre_lisible

        rows = {f["id"]: f for f in self.store.framings(project_id)} if project_id else {}
        retenus = sorted((f for f in rows.values() if f["decision"] == "approved"), key=lambda f: f["decided_at"])
        if aussi in rows and rows[aussi] not in retenus:
            retenus.append(rows[aussi])
        trouves = []
        for cadrage in retenus:
            f = cadrage
            vus = set()
            while f is not None:       # une version corrigée garde la lecture de celle qu'elle remplace
                if f["id"] in vus:
                    raise ValueError("Cycle dans les versions du cadrage")
                vus.add(f["id"])
                path = self._registre_path(project_id, f["id"])
                try:
                    stat = path.stat()
                except FileNotFoundError:
                    f = rows.get(f["parent_id"])
                    continue
                cle = (str(path), stat.st_mtime_ns, stat.st_size)
                if cle not in self._registres_lus:
                    lu = load_kept(path)
                    apres = path.stat()
                    if not registre_lisible(lu) or (apres.st_mtime_ns, apres.st_size) != cle[1:]:
                        raise ValueError("Registre illisible ou modifié en cours de lecture")
                    self._registres_lus[cle] = lu
                registre = self._registres_lus[cle]
                if f["id"] != cadrage["id"]:
                    # The child's references are replayed in the child, but
                    # the original reading date/provenance is not rewritten.
                    registre = {ident: d | {"cadrage_lecture": f["id"]} for ident, d in registre.items()}
                trouves.append((cadrage["id"], registre))
                break
        return trouves

    def _enonces(self, root: str, relire: bool = True) -> list[dict]:
        """Tous les énoncés des documents fondateurs, relus seulement quand la version change."""
        import exigences
        from reflection import head

        version, connus = self._sections.get(root, ("", None))
        if connus is None or relire and version != head(root):   # naviguer ne relit rien
            connus = exigences.inventaire(root)
            self._sections[root] = (connus.revision, connus)
        return connus

    def _exigences_a_lire(self, project_id: str, root: str, aussi: str = "") -> list[dict]:
        """Énoncés nouveaux ou modifiés, qu'aucune lecture validée (ou en attente) ne contient."""
        import exigences
        import method

        rows = self.store.framings(project_id)
        reference_rows = [f | {"decision": "approved", "decided_at": f["decided_at"] or "9"}
                          if f["id"] == aussi else f for f in rows]
        items = method.reference(reference_rows)
        _, courant = exigences.attachees(self._registres(project_id, aussi), items,
                                         ordre=exigences.ordre_reference(reference_rows))
        connus = {i["id"] for i in items if i["state"] != "retiré"}
        return [e for e in self._enonces(root) if exigences.a_lire(e, courant, connus)]

    def _preuves_exigences(self, project_id, revision, runs, cadrages):
        """Une lecture par mission qui revendique un élément, partagée entre tous ses énoncés."""
        import exigences
        import telemetrie
        from orchestrator import FINISHED_STEPS

        par_cadrage = {r["framing_id"]: r for r in runs if project_id and r.get("project_id") == project_id}
        lire = None
        lus = {}

        def preuve(lien):
            nonlocal lire
            run = par_cadrage.get(lien["cadrage"])
            if not run:
                return {}
            ident = run["id"]
            if ident not in lus:
                try:
                    if lire is None:
                        lire = exigences.preuves_missions(project_id, revision, runs, cadrages)
                    # Les résultats viennent d'être relus, même si HEAD n'a pas changé depuis le dernier rapprochement.
                    vu = self.engine.rapprochement(run, listed=runs) if run["state"] in ("attention", "suspended") else None
                    trace = lire(run, vu)
                    if run["state"] in ("attention", "suspended", "queued") and trace["conformite"] != "conforme":
                        motif = (vu or {}).get("raison") or run.get("message")
                        if motif:
                            trace["attente"] = telemetrie.clean(motif)
                    code = []
                    for step in self.runs.steps(ident):
                        if step["kind"] not in ("development", "correction"):
                            continue
                        if step["state"] not in FINISHED_STEPS:
                            trace["restants"].append(step["title"])
                        detail = step.get("detail") or {}
                        fichiers = detail.get("files", [])
                        if not isinstance(fichiers, list) or not all(isinstance(f, str) and f.strip() for f in fichiers):
                            raise ValueError("Fichiers de l’étape illisibles")
                        if fichiers:
                            code.append({"revision": detail.get("commit"), "fichiers": [telemetrie.clean(f) for f in fichiers]})
                    trace["implementation"] = code
                    lus[ident] = trace
                except (OSError, sqlite3.Error, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
                    lus[ident] = {"mission": ident, "conformite": "inconnue", "raison": "Preuves de la mission illisibles."}
            trace = lus[ident]
            if trace["conformite"] == "conforme" and (trace["restants"] or (
                    run["state"] not in ("attention", "suspended") and lien["etat"] != "terminé")):
                return trace | {"conformite": "inconnue", "raison": "Travail non confirmé dans le projet."}
            return trace
        return preuve

    def _couverture(self, project_id: str | None, items: list, root: str | None, relire: bool, *,
                    runs: list | None = None, cadrages: list | None = None) -> dict | None:
        """Chaque énoncé des documents fondateurs face au référentiel : lecture locale, aucune IA."""
        import exigences

        if not root or not items and (runs is None or not project_id):
            return None
        try:
            if cadrages is None:
                cadrages = self.store.framings(project_id)
            _, courant = exigences.attachees(self._registres(project_id), items,
                                             ordre=exigences.ordre_reference(cadrages))
            elements = self._enonces(root, relire)
            preuve = None
            if runs is not None:
                preuve = self._preuves_exigences(project_id, getattr(elements, "revision", ""), runs, cadrages)
            couvert = exigences.couverture(elements, courant, items, preuve=preuve,
                                           dates={f["id"]: f["decided_at"] for f in cadrages if f["decision"] == "approved"})
            if runs is not None and getattr(elements, "missing", None):
                if not couvert:
                    couvert["exigences"] = {"total": 0, "gardes": 0, "exclus": 0, "non_lus": 0,
                                             "a_lire": [], "raisons": [], "traces": {}}
                for phase in couvert.values():
                    phase["sources_indisponibles"] = elements.missing
            attente = next((f for f in reversed(cadrages) if f["decision"] is None
                            and self._registre_path(project_id, f["id"]).exists()), None)
            propose = dict(self._registres(project_id, attente["id"])).get(attente["id"], {}) if attente else {}
            for e in elements:      # lu, mais pas encore validé : dit à part, jamais compté comme conservé
                if e["cle"] in propose and e["cle"] not in courant:
                    couvert[e["phase"]]["proposes"] = couvert[e["phase"]].get("proposes", 0) + 1
            return couvert
        except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error, subprocess.SubprocessError):
            return None

    def _adoption(self, project_id: str, root: str, idea: str, parent_id: str | None) -> dict | None:
        """Proposition écrite sans IA quand la demande nomme une branche existante à reprendre."""
        from orchestrator import adopted, adoption

        parent = next((f["payload"] for f in self.store.framings(project_id) if f["id"] == parent_id), None)
        if parent is not None and not adopted(parent):
            return None
        return adoption(root, idea, parent)

    def _est_reprise(self, project_id: str, idea: str, parent_id: str | None) -> bool:
        """True si la demande ou l'un de ses ancêtres directs est une reprise de l'existant (D65)."""
        from workspace import action_of

        action = action_of(idea)
        if action is not None and action.id == "reprise":
            return True
        if parent_id is None:
            return False
        rows = {f["id"]: f for f in self.store.framings(project_id)}
        seen: set[str] = set()
        current = parent_id
        while current is not None and current not in seen:
            seen.add(current)
            node = rows.get(current)
            if node is None:
                break
            anc_action = action_of(node.get("idea") or "")
            if anc_action is not None and anc_action.id == "reprise":
                return True
            current = node.get("parent_id")
        return False

    def reflect(self, project_id: str, root: str, idea: str, parent_id: str | None = None, *, choix_gratuit=None,
                project_kind: str = "unspecified", partie: str | None = None) -> str:
        from reflection import SensitiveDocument, head, reflect, sujet_demande, voeu_cadrage

        self._reflection.clear()
        # Vos seuls messages ; une demande encore ambiguë sur la gratuité est refusée ici, avant tout essai ou appel.
        voeu, niveau = voeu_cadrage(self.store, project_id, idea, parent_id, choix_gratuit)
        self._dire_reflexion("Lit le projet et son historique sur ce PC")
        start = time.time()
        repris = self._adoption(project_id, root, idea, parent_id)
        if repris is not None:
            return self.store.add_framing(project_id, idea, repris, parent_id=parent_id, gratuit=voeu)
        self.refresh_history(root)
        reprise = self._est_reprise(project_id, idea, parent_id)
        precedents, connus, releve_preliminaire = None, [], None
        if reprise:
            if parent_id is None:
                dernier = self.reprise_inchangee(project_id, root)
                if (dernier is not None and self._meme_demande_reprise(dernier, idea, voeu)
                        and not self._exigences_a_lire(project_id, root, dernier["id"])):
                    return dernier["id"]      # actualisation locale : aucun appel IA
            connue = self._reprise(project_id)
            if connue is not None and parent_id is None:
                tentative, sans_progres = self._reprise_partielle(project_id, root, idea, voeu, connue)
                if sans_progres:
                    self._dire_reflexion("Relevé incomplet conservé : aucune ligne entière supplémentaire dans le budget actuel.")
                    return connue[1]["id"]
                if connue[1]["decision"] == "approved":
                    releve_preliminaire = tentative
            if connue is not None and connue[1]["decision"] == "approved":
                # Ce qui est validé figure déjà dans le référentiel transmis. Toute autre
                # demande relit les documents : leur contenu n'est nulle part ailleurs.
                precedents = connue[0]["sources"] if connue[0].get("sources_version") == 2 else {}
                connus = connue[0].get("releve", [])
                if ("releve_omis" not in connue[0] and any(str(n).startswith("Oublié par l'analyse")
                        for n in connue[1]["payload"].get("assumptions", ()))):
                    connus = []     # anciennes preuves de transmission non distinguées des attributions
        essai = None
        if not reprise and self.essai_avant and project_kind not in ("artifact", "operation"):
            essai = threading.Thread(target=self.preparer_tests, args=(project_id, root), name="tests-avant", daemon=True)
            essai.start()
        facts = self.action_facts(project_id, root, idea, gratuit=voeu, niveau=niveau)
        if project_kind in ("artifact", "operation"):
            facts["Nature du projet (déclarée par l'utilisateur)"] = (
                "Réalisation d'un document, tableau ou autre livrable" if project_kind == "artifact" else
                "Opération réelle : le dossier est un espace de travail et de preuves, pas le périmètre d'action sur la machine")
            facts["Critères de résultat adaptés"] = (
                "Établir uniquement les étapes utiles, les critères et les preuves adaptées au résultat. "
                "Ne pas exiger du code, Git, des tests logiciels ni une installation pour ce seul type de projet. "
                "Pour toute action réelle hors dossier, expliciter la portée, distinguer diagnostic et modification ; "
                "ne jamais considérer une preuve documentaire comme l'exécution effective d'une action.")
        try:
            tools = self.tools(project_id, root)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # Le cadrage continue, mais l'absence du catalogue est dite, jamais masquée.
            tools = None
            facts["catalogue d'outils"] = f"Indisponible, aucun outil n'a pu être comparé : {exc}"
        revision_method = head(root)
        methode, empreintes, lecture = self._method_for(
            project_id, root, "" if reprise else sujet_demande(self.store, project_id, idea, parent_id)), [], None
        methode["source_revision"] = revision_method
        mesures = self.runs.begin_framing_calls(project_id)
        if reprise:
            # Ce que les documents énumèrent est relevé ici : l'IA rapproche et ordonne, elle ne cherche pas.
            from framing_sources import relever

            releve = (releve_preliminaire if releve_preliminaire
                      and releve_preliminaire["revision"] == revision_method
                      else relever(root, precedents, connus=connus))
            if releve["revision"] != revision_method or head(root) != revision_method:
                raise ValueError("La révision du projet a changé pendant le relevé. Aucun appel de cadrage effectué.")
            methode |= {"releve": releve["elements"], "releve_incomplet": releve["laisses"],
                        "releve_documents": releve["documents"], "releve_revision": releve["revision"]}
            empreintes = releve["empreintes"]
            lecture = self._lire_exigences(project_id, root, methode, mesures, gratuit=voeu, corrige=parent_id)
            if head(root) != revision_method:
                raise ValueError("La révision du projet a changé pendant la lecture. Aucun cadrage mélangé n’est conservé.")
            # Une correction attend une réponse : elle n'est jamais remplacée par une proposition écrite sans la lire.
            if (parent_id is None and lecture and connus and not releve["laisses"]
                    and not any(e["genre"] != "titre" for e in releve["elements"].values())):
                # Rien de nouveau dans le suivi : la proposition s'écrit ici, sans appel supplémentaire.
                framing_id = self.store.add_framing(project_id, idea, self._proposition_exigences(root, lecture, methode),
                                                    parent_id=parent_id, gratuit=voeu)
                self._garder_exigences(project_id, framing_id, lecture)
                manifeste = self._lire_manifeste(project_id) or {}
                sources_connues = manifeste.get("sources", {}) if manifeste.get("sources_version") == 2 else {}
                self._ecrire_manifeste(project_id, sources_connues, manifeste.get("inventaire"),
                                       framing_id, empreintes, releve["laisses"])
                self.runs.set_author(framing_id, lecture["agent"], time.time() - start, metadata_recorded=True)
                mesures.attach(framing_id)
                return framing_id
        niveau_operation = None
        if reprise and lecture:
            from exigences import SURETE

            entrees = set(lecture.get("entrees_lues", ()))
            elements_releves = methode.get("releve") or {}
            sensible = SURETE.search(idea + " " + methode.get("text", "")) or any(
                SURETE.search(str(e.get("section", "")) + " " + e.get("texte", ""))
                for e in elements_releves.values())
            complete = bool(entrees) and entrees <= set(lecture["registre"])
            if (complete and elements_releves and not methode.get("releve_incomplet") and not sensible
                    and not lecture["a_classer"] and not lecture["contradictions"]):
                from agents import STANDARD

                niveau_operation = STANDARD
        manifeste_sortie: dict = {}
        auteur: dict = {"metadata_recorded": True}
        def cadrer(niveau):
            return reflect(
                self.store, project_id, root, idea, self.pool, parent_id=parent_id, choix_gratuit=choix_gratuit,
                cancel=self._reflection, tools=tools, facts=facts,
                method=methode, precedents=precedents,
                manifest=manifeste_sortie, measures=mesures, watch=self._dire_reflexion,
                niveau_operation=niveau, partie=partie, author_meta=auteur)

        try:
            framing_id, agent = cadrer(niveau_operation)
        except SensitiveDocument:
            # Newly read source requires the original advanced level before any model call.
            # Do not retry arbitrary ValueErrors or a request already at its proper level.
            if niveau_operation is None:
                raise
            framing_id, agent = cadrer(None)
        if reprise and manifeste_sortie.get("sources_version") == 2:
            from framing_sources import empreinte
            omis = [releve["elements"][i] for i in methode.get("releve_omissions", ())
                    if i in releve["elements"]]
            if omis:
                non_etablies = {empreinte(e) for e in omis}
                anciens = set(connus)
                empreintes = [p for p in empreintes if p not in non_etablies
                              and (not p.startswith("couverture-releve-") or p in anciens)]
            self._ecrire_manifeste(project_id, manifeste_sortie["sources"],
                                   manifeste_sortie.get("inventaire"), framing_id, empreintes,
                                   releve["laisses"], sorted({e["source"] for e in omis}))
        if lecture:
            self._garder_exigences(project_id, framing_id, lecture)
        self.runs.set_author(framing_id, agent, time.time() - start, **auteur)
        mesures.attach(framing_id)
        if essai:
            self._dire_reflexion("Termine l'essai des tests du projet sur une copie")
            essai.join(60)                # presque toujours fini avant l'IA ; sinon la mission vérifiera elle-même
        return framing_id

    def _lire_exigences(self, project_id: str, root: str, methode: dict, mesures: list | None = None,
                        gratuit: str = "", corrige: str | None = None) -> dict | None:
        """Lecture exhaustive par lots ; chaque lot répondu est gardé, une interruption ne le refait pas.

        ``gratuit`` : votre souhait d'une IA gratuite, lu dans vos seuls messages.
        ``corrige`` : la proposition corrigée ; ses lots au contenu et au référentiel identiques ne sont pas relus (D65)."""
        import exigences
        from agents import STANDARD
        from reflection import classer, rejection_handler

        restants = self._exigences_a_lire(project_id, root)
        if not restants:
            return None
        # Avec un souhait, la plupart des lots sont lus au niveau courant : l'auteur noté est celui de ce niveau.
        agent = self.pool.coordinator(gratuit=gratuit, level=STANDARD).id
        checkpoint = self.data_dir / "reprises" / project_id / "lecture.json"
        repris = corrige is not None and self._reprendre_lecture(project_id, corrige, checkpoint)
        lecture = exigences.lire(restants, methode["items"],
                                 classer(self.pool, self._reflection, mesures, gratuit=gratuit,
                                         checkpoint=checkpoint.with_name("lecture-lots.json"),
                                         on_rejected=rejection_handler(self.data_dir, project_id, mesures, self._dire_reflexion)),
                                 checkpoint, dits=exigences.abandons(root))
        lignes, notes = exigences.lignes_methode(lecture), exigences.notes(lecture)
        if repris and not lecture["appels"]:
            notes.append("Lecture reprise de la proposition que vous corrigez : vos documents n'ont pas été relus par une IA.")
        methode["lignes"] = lignes
        methode["notes"] = [*notes, *methode.get("notes", [])]
        if lignes:
            methode["text"] += "\n[déjà proposés par la lecture des documents fondateurs, à ne pas répéter]\n" + "\n".join(
                ligne.rsplit(" [", 1)[0] for ligne in lignes)
        return lecture | {"agent": agent, "entrees_lues": tuple(e["cle"] for e in restants)}

    def _reprendre_lecture(self, project_id: str, framing_id: str, checkpoint: Path) -> bool:
        """Remet à disposition les réponses de lecture de ``framing_id``. Chacune est liée à sa question exacte :
        un document, une règle ou une décision modifiés la rendent sans effet. Illisible, elle est refaite."""
        from agents import keep, load_kept

        garde = load_kept(checkpoint.with_name("lecture-proposee.json")) or {}
        lots, encours = garde.get("lots"), load_kept(checkpoint)
        if garde.get("cadrage") != framing_id or not isinstance(lots, dict) or not lots or encours is None:
            return False
        try:
            keep(checkpoint, {**lots, **encours})
        except OSError:
            return False
        return True

    def _garder_exigences(self, project_id: str, framing_id: str, lecture: dict) -> None:
        from agents import keep, load_kept

        path = self._registre_path(project_id, framing_id)
        keep(path, lecture["registre"])
        lots = load_kept(path.parent / "lecture.json")
        if lots:
            try:                     # une correction de cette proposition ne repaiera pas la même lecture
                keep(path.parent / "lecture-proposee.json", {"cadrage": framing_id, "lots": lots})
            except OSError:
                pass                 # seule l'économie est perdue : la correction relira tout
        (path.parent / "lecture.json").unlink(missing_ok=True)
        (path.parent / "lecture-lots.json").unlink(missing_ok=True)

    @staticmethod
    def _proposition_exigences(root: str, lecture: dict, methode: dict) -> dict:
        from reflection import head

        documents = list(dict.fromkeys(d["source"] for d in lecture["registre"].values()))
        import exigences

        rattaches = sum(any(c.startswith("M") for c in exigences.cibles(d)) for d in lecture["registre"].values())
        return {
            "objective": "Compléter le référentiel avec toutes les exigences écrites dans vos documents.",
            "sources": [f"{head(root)}:{d}" for d in documents], "requirements": [], "assumptions": methode["notes"],
            "exclusions": ["Aucun fichier du projet n’est modifié."], "risks": [], "dependencies": [],
            "questions": [], "acceptance": ["Chaque énoncé de vos documents est conservé ou exclu avec sa raison."],
            "lots": [], "missing_sources": [], "critique": [c["constat"] for c in lecture["contradictions"] if c["nature"] == "arbitrage"],
            "proposal": [f"{len(lecture['nouveaux'])} éléments à ajouter.",
                         f"{rattaches} énoncés rattachés à des éléments déjà validés."],
            "method": methode["lignes"]}

    activite_reflexion = ""      # ce que la réflexion fait réellement, lu par l'écran chaque seconde

    def _dire_reflexion(self, dit: str | None) -> None:
        if dit:                      # None : simple signe de vie, sans rien de nouveau
            self.activite_reflexion = dit

    def cancel_reflection(self) -> None:
        self._reflection.set()

    def second_opinion(self, framing: dict, root: str) -> str:
        from framing import conversation
        from reflection import contrainte_cadrage, second_opinion

        self._reflection.clear()
        self._dire_reflexion("Relit la proposition et le projet")
        author = self.runs.author(framing["id"])
        # Vos seuls messages de cette conversation, jamais le cadrage produit.
        parent = framing.get("parent_id")
        dits = [*(conversation(self.store, framing["project_id"], parent) if parent is not None else []), framing["idea"]]
        agent, content = second_opinion(framing, root, self.pool, cancel=self._reflection,
                                        author=author["agent"] if author else None,
                                        gratuit=contrainte_cadrage(framing, {f["id"]: f for f in self.store.framings(framing["project_id"])}),
                                        premiere=dits[0])
        self.runs.add_opinion(framing["id"], agent, content)
        return agent

    # ----------------------------------------------------------- missions

    def _commands_path(self) -> Path:
        return self.data_dir / "verifications.json"

    def commands(self, project_id: str, root: str) -> str:
        """Commandes déjà approuvées pour ce projet, sinon une suggestion."""
        return self.suggestion(project_id, root)[0]

    def _saved_commands(self, project_id: str) -> tuple[list[list[str]] | None, bool]:
        """(commandes enregistrées ou None, personnelles ?). Un ancien enregistrement sans provenance est personnel."""
        try:
            saved = json.loads(self._commands_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        entry = saved.get(project_id) if isinstance(saved, dict) else None
        if isinstance(entry, dict):
            argv = entry.get("commandes")
            if not (isinstance(argv, list) and all(isinstance(a, list) and a and all(isinstance(s, str) for s in a)
                                                  and a[0].strip() for a in argv)):
                # Une commande identifiée comme personnelle mais illisible laisse le champ à corriger.
                return None, entry.get("origine") == "personnelle"
            return argv, entry.get("origine") != "automatique"
        return (entry, True) if isinstance(entry, list) else (None, False)

    def commande_illisible(self, project_id: str) -> bool:
        """Une liste vide peut être un choix explicite. Seule une entrée personnelle invalide est signalée."""
        return self._saved_commands(project_id) == (None, True)

    def suggestion(self, project_id: str, root: str) -> tuple[str, bool]:
        """(texte du champ prérempli, commande personnelle ?). Une commande personnelle n'est jamais remplacée ici."""
        from orchestrator import detect_commands

        argv, personnelle = self._saved_commands(project_id)
        if argv is None and personnelle:
            return "", True
        pret = self.tests_prets(project_id, root)
        if pret and pret["ready"] and not personnelle and argv in (None, pret["demandees"]):
            argv = pret["commands"]       # essayée à l'instant : elle démarre
        elif argv and not personnelle and all(len(a) >= 3 and a[1:3] in (["-m", "pytest"], ["-m", "unittest"]) for a in argv):
            fresh = detect_commands(root)
            # Reconsider only the interpreter of an automatically discovered command.
            # Never change an explicit command or omit any previously requested tests.
            if fresh and [a[1:] for a in fresh] == [a[1:] for a in argv]:
                argv = fresh
        if argv is None:
            # Un projet encore sans tests : ceux que la mission créera seront cherchés après coup.
            argv, personnelle = detect_commands(root) or [["auto"]], False
        return " && ".join(self._join(a) for a in argv), personnelle

    def _personnelle(self, project_id: str, root: str | None, parsed: list[list[str]],
                     suggestion: tuple[str, bool] | None) -> bool:
        """Provenance de ce qui est confirmé : la suggestion préremplie gardée telle quelle garde la sienne,
        toute autre saisie est celle de l'utilisateur. « auto » reste la découverte automatique."""
        if parsed == [["auto"]]:
            return False
        if suggestion is None:
            if root is None:
                return True               # rien à comparer : la prudence garde le choix de l'utilisateur
            suggestion = self.suggestion(project_id, root)
        texte, personnelle = suggestion
        return bool(personnelle) or parsed != self.parse_commands(texte)

    def preparer_tests(self, project_id: str, root: str) -> dict | None:
        """Pendant la réflexion : les tests démarrent-ils, et avec quelle commande ? Sans IA, sur une copie."""
        self._prets.pop(project_id, None)
        from enclosure import NoWalls
        from orchestrator import Stopped

        texte, personnelle = self.suggestion(project_id, root)
        demandees = self.parse_commands(texte)
        if not demandees or demandees == [["auto"]]:
            return None
        try:
            self._check_tool_commands(project_id, demandees)
            pret = self.engine.prepare(root, demandees, self._reflection)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, NoWalls, Stopped):
            return None                   # rien d'affirmé : la mission fera cette vérification elle-même
        if personnelle and pret["commands"] != demandees:
            # La vôtre ne démarre pas : celle du projet est seulement nommée, jamais substituée sans votre accord.
            autre = " && ".join(self._join(a) for a in pret["commands"])
            pret = pret | {"commands": demandees, "ready": False, "collected": 0,
                           "reason": f"la commande que vous avez choisie ne démarre pas ; celle du projet démarrerait : "
                                     f"« {autre} ». Elle n'est pas appliquée sans votre accord."}
        self._prets[project_id] = pret | {"demandees": demandees}
        return self.tests_prets(project_id, root)

    def tests_prets(self, project_id: str, root: str, commands: str | None = None) -> dict | None:
        """Résultat de cet essai, seulement s'il décrit encore la version courante et la commande affichée."""
        from reflection import head

        pret = self._prets.get(project_id)
        try:
            if not pret or pret["commit"] != head(root) or commands is not None and self.parse_commands(commands) != pret["commands"]:
                return None
        except ValueError:
            return None
        return pret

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


    def lancer_action_directe(self, project_id: str, root: str, action_id: str, idea: str = "",
                              choix_gratuit: str | None = None, *, analyse=False, cancel=None,
                              operation=False) -> tuple[str, dict]:
        """Un outil opérationnel livre ses propres résultats, jamais un cadrage ou une mission implicite."""
        from workspace import ACTIONS

        action = next((a for a in ACTIONS if a.id == action_id), None)
        if action is None:
            raise ValueError("Outil rapide inconnu.")
        if not root or not Path(root).is_dir():
            raise ValueError("Aucun dossier de projet accessible pour cet outil. Choisissez son périmètre.")
        if action_id == "tests":
            commands = self.commands(project_id, root)
            if commands == "auto":
                detected, error = CoordinationService._auto_test_detection(root)
                if detected:
                    return "outil", {"status": "inconnu", "raison":
                        "Tests détectés : le coordinateur choisira leur périmètre pendant une mission. "
                        "Aucun test lancé. Pour un essai ponctuel, choisissez un contrôle ciblé dans Vérifications.",
                        "commandes_detectees": detected}
                if error:
                    return "outil", {"status": "inconnu", "raison":
                        "Détection des tests indisponible : aucun test lancé, périmètre non établi."}
                technologies = set(self.technologies(root))
                if technologies.intersection({"gradle", "maven"}):
                    build = "Gradle" if "gradle" in technologies else "Maven"
                    return "outil", {"status": "inconnu", "raison":
                        f"{build} détecté : contrôle automatique non qualifié. "
                        "Aucun test ni build exécuté ; les fichiers de tests ne prouvent pas leur réussite."}
                return "outil", {"status": "inconnu", "raison": "Aucun test reconnu."}
            parsed = self.parse_commands(commands)
            mesure = self.last_measure(project_id, root)
            reused = bool(mesure and [r.get("argv") for r in mesure["results"]] == parsed)
            if not reused:
                mesure = self.measure_tests(project_id, root, commands, explicit=True)
            return "outil", {"status": "mesuré", "mesure": mesure, "réutilisé": reused}
        if action_id == "nettoyage":
            return "outil", {"status": "inventaire", "éléments": self.scan_local(root)}
        if action_id == "outils":
            # L'écran Catalogue demandera l'accord avant tout envoi de mots-clés.
            return "outil", {"status": "accord requis", "recherches": self.tool_searches(root)}
        roles = {
            "audit": ("governance", "contract", "documentation", "implementation", "test"),
            "code": ("implementation", "test", "contract"),
            "documentation": ("documentation", "contract", "implementation"),
            "optimiser": ("implementation", "test", "evidence", "documentation"),
        }
        from audit_plan import local_inspection
        # Do not inventory a parent repository or suggest code test commands
        # for an unversioned folder. The first read only checks Git's scope;
        # PC measurements and local cleanup have their own consent flow.
        try:
            stable_scope = self.versioned(root)
        except (OSError, ValueError, subprocess.SubprocessError):
            stable_scope = False
        local = local_inspection(root, action_id,
                                 technologies=self.technologies(root) if stable_scope else (),
                                 measure=self.last_measure(project_id, root) if stable_scope else None,
                                 cancel=cancel, operation=operation)
        result = {"outil": action_id, "status": "constats locaux", "faits": local["details"],
                  "lecture_locale": local, "limite": local["limite"]}
        if action_id == "depot":
            return "outil", result
        if not analyse:
            return "outil", result
        # A previous read-only finding without stable revision never grants
        # access to the optional IA. Do not construct a scope from the parent
        # repository of a selected subfolder or from an unversioned operation.
        if not local["revision"]:
            return "outil", result
        if not self.versioned(root):
            result["limite"] = "Analyse des sources non lancée : aucune révision stable disponible. L'inventaire local reste utilisable ; aucun historique n'a été créé."
            return "outil", result
        import re
        import threading
        from agents import STANDARD
        from reflection import head, snapshot, _AgentProvider, _local_context_budget
        from audit_runner import run_audit
        from audit_checkpoint import AuditCheckpoint
        if not re.fullmatch(r"[A-Za-z0-9_-]+", project_id):
            raise ValueError("Identifiant de projet invalide.")
        voeu = choix_gratuit if choix_gratuit in ("preference", "exigence") else ""
        revision = head(root)
        checkpoint = self.data_dir / "audits-outils" / project_id / (action_id + ".db")
        if checkpoint.resolve().is_relative_to(Path(root).resolve()):
            raise ValueError("Le stockage de l'audit doit rester hors du projet.")
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        stop = cancel or threading.Event()
        if stop.is_set():
            result["limite"] = "Analyse interrompue."
            return "outil", result
        agent_label, niveau = "", None
        cache = (AuditCheckpoint(checkpoint).completed_for(
            revision=revision, project=str(Path(root).resolve()), focus=action_id, roles=roles[action_id])
                 if checkpoint.is_file() else None)
        if cache:
            from audit_plan import build_plan
            run_id, manifest, batches = cache
            plan = build_plan(root, roles=roles[action_id])
            if plan.revision != revision:
                result["limite"] = "Révision modifiée : l'ancien résultat n'est plus établi sur cette version."
                return "outil", result
            details = dict(run_id=run_id, revision=revision, status="complete", calls=0,
                           completed=len(batches), total=len(manifest["batches"]),
                           deferred=len(plan.deferred), excluded=len(plan.excluded))
            agent_label, niveau = manifest["policy"]["model"], "résultat enregistré"
        else:
            choix = self.pool.select(level=STANDARD, gratuit=voeu, strict_level=True)
            if choix is None:
                result["limite"] = "Analyse des sources en attente : aucune IA autorisée suffisamment compétente n'est disponible."
                return "outil", result
            agent = choix.agent
            budget = _local_context_budget(agent)
            max_bytes = min(16000, max(500, int(budget["max_input_chars"] * .4))) if budget else 16000
            with snapshot(root, revision) as (folder, _):
                details = run_audit(root, checkpoint, _AgentProvider(agent, folder, stop, gratuit=voeu),
                                    model_id=agent.key, max_calls=1, max_bytes=max_bytes,
                                    roles=roles[action_id], focus=action_id, expected_revision=revision)
            _, batches, _ = AuditCheckpoint(checkpoint).resume(details["run_id"])
            agent_label, niveau = agent.label, choix.level
        constats = []
        for batch in batches.values():
            for kind, entries in batch["analysis"].items():
                for entry in entries:
                    sources = [batch["references"][ref] for ref in entry["sources"]]
                    constats.append({"type": kind, "texte": entry["text"],
                                    "sources": [f"{v['path']} · octets {v['start']}–{v['end']}" for v in sources]})
        limite = ("Constats d'IA associés aux sources, non contrôlés indépendamment. "
                  "Aucun changement du référentiel, du code ou du projet.")
        if details["status"] in ("error", "interrupted"):
            limite = "Analyse interrompue ou non concluante ; lots déjà enregistrés conservés. " + limite
        elif not details["total"]:
            limite = "Aucun lot de sources du périmètre sélectionné n'a pu être analysé. " + limite
        result.update(status=details["status"], analyse=details, constats=constats,
                      agent=agent_label, niveau=niveau, limite=limite)
        return "outil", result

    def confirm(self, framing_id: str, project_id: str, root: str, commands: str,
                suggestion: tuple[str, bool] | None = None, *, enchainer: bool = False, accord: str = "", controle_auto: bool = False) -> str:
        """Confirme le cadrage, prépare la mission et la démarre. ``suggestion`` : (texte, personnelle) préremplis à l'écran.
        ``enchainer`` : l'accord couvre aussi les missions suivantes annoncées ; ``accord`` : le cadrage qui l'a donné."""
        parsed = self.parse_commands(commands)
        if not parsed and self.commande_illisible(project_id):
            raise ValueError("Commande de tests personnelle illisible. Indiquez une commande ou saisissez « auto ».")
        existing = self.runs.run_for_framing(framing_id)
        if existing:
            return existing["id"]
        retire = "L'enchaînement a été arrêté : cette mission ne part pas."
        if accord and self._objectif_repris(project_id, framing_id) is None:
            raise ValueError(retire)
        self._check_tool_commands(project_id, parsed)
        from toolbox import mission_tools

        rows = {f["id"]: f for f in self.store.framings(project_id)}
        try:
            tools = mission_tools(rows[framing_id]["payload"], self.catalogue(), root, project_id)
        except (sqlite3.Error, OSError) as exc:
            raise ValueError(f"Liste des outils illisible : {exc}") from None
        if tools["blocked"]:
            raise ValueError("Contrôle prévu non autorisé ou indisponible : " + ", ".join(tools["blocked"]) +
                             ". Revoyez Outils ou faites actualiser la proposition avant de confirmer.")
        if rows[framing_id]["decision"] is None:
            if not rows[framing_id]["payload"]["lots"]:
                raise ValueError("Ce cadrage ne contient aucun travail à réaliser.")
            if not accord:  # automatic approval is recorded only at the protected launch boundary
                self.store.decide_framing(framing_id, "approved", "Utilisateur",
                                          "Confirmé dans l'interface", self.choices(framing_id))
        elif rows[framing_id]["decision"] != "approved":
            raise ValueError("Cette proposition a été remplacée : confirmez la plus récente.")
        self.refresh_history(root)
        if not accord:
            tools["reference"] = self._mission_reference(project_id, rows[framing_id]["payload"], root)
        if (pret := self.tests_prets(project_id, root, commands)) and not pret["ready"]:
            tools["sans_preuve"] = True   # dit à l'écran avant la confirmation : la mission ne s'arrête pas pour le redire
        tools["commandes_personnelles"] = personnelle = self._personnelle(project_id, root, parsed, suggestion)
        # No successful withdrawal can fall between the last check and the recorded successor.
        # Do not hold this lock during the preceding document/tool preparation.
        with self._accord_lock:
            suite = self._poursuivre(project_id, framing_id, tools)
            if accord:
                repris = self._objectif_repris(project_id, framing_id)
                if suite is None or repris is None or repris[0]["id"] != suite["id"] or repris[1]["accord"] != accord:
                    raise ValueError(retire)
                if cout := self._arret_cout(self.runs.run(suite["id"])):
                    from .objectifs import Arret
                    raise Arret(cout)
                current = next(f for f in self.store.framings(project_id) if f["id"] == framing_id)
                if current["decision"] is None:
                    self.store.decide_framing(framing_id, "approved", "Utilisateur",
                                              f"Couvert par votre accord sur l'objectif (cadrage {accord})", self.choices(framing_id))
                elif current["decision"] != "approved":
                    raise ValueError("Cette proposition a été remplacée : confirmez la plus récente.")
                tools["reference"] = self._mission_reference(project_id, current["payload"], root)
            if enchainer:
                self._accorder(next(f for f in self.store.framings(project_id) if f["id"] == framing_id), tools)
            if controle_auto:
                from agents import ADVANCED
                authorized = sorted(a.id for a in self.pool.eligible(level=ADVANCED, strict_level=True,
                                      gratuit=rows[framing_id].get("gratuit") or ""))
                tools["controle_auto"] = {"id": uuid4().hex, "origine": framing_id, "projet": project_id,
                    "scope": "objective" if enchainer and tools.get("objectif") else "mission",
                    "agents": authorized, "state": "pending"}
            elif accord and suite is not None:
                prior_grant = self._auto_control_grant(suite)
                if (prior_grant and prior_grant["scope"] == "objective" and prior_grant["origine"] == accord
                        and prior_grant["state"] in ("completed", "skipped") and not prior_grant.get("retire")):
                    tools["controle_auto"] = {k: prior_grant[k] for k in ("origine", "projet", "scope", "agents")} | {
                        "id": uuid4().hex, "state": "pending"}
            if accord and (cout := self._arret_cout(self.runs.run(suite["id"]))):
                from .objectifs import Arret
                raise Arret(cout)
            run_id = self.engine.create(framing_id, root, parsed, tools)
            if suite is not None:
                self._note_objectif(suite["id"], "Mission suivante lancée.", fin=True, suivie=run_id, journal=False)
        self._remember(project_id, parsed, personnelle)
        if (distant := self.distant(root)) and distant[0] == "ecart":
            self.runs.event(run_id, f"Au départ de la mission, {distant[1]}. Elle part de la version de ce PC.")
        self.start(run_id)      # en file : le moteur attend la mission précédente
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

    def validate(self, framing_id: str, project_id: str, commands: str,
                 suggestion: tuple[str, bool] | None = None) -> None:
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
            self._remember(project_id, parsed, self._personnelle(project_id, None, parsed, suggestion))

    @staticmethod
    def _measurement_commands(measure: dict | None) -> list[list[str]] | None:
        """Exact requested commands, or legacy argv when it is complete.

        A display string is not a lossless argv (quoted paths/arguments can
        contain spaces). Never attach an old unidentifiable test scope to a
        newly approved command.
        """
        if not isinstance(measure, dict):
            return None
        commands = measure.get("requested_commands")
        if commands is None:
            rows = measure.get("results")
            commands = [r.get("argv") if isinstance(r, dict) else None for r in rows] if isinstance(rows, list) else None
        if not isinstance(commands, list) or not commands or not all(
                isinstance(argv, list) and argv and all(isinstance(word, str) for word in argv) for argv in commands):
            return None
        return commands

    @staticmethod
    def _measurement_root(root: str) -> str:
        # Windows paths compare case-insensitively. The same logical Git
        # project can be opened in more than one local checkout.
        return os.path.normcase(os.path.abspath(root)) if root else ""

    @staticmethod
    def _measurement_key(project_id: str, root: str) -> str:
        return json.dumps([project_id, CoordinationService._measurement_root(root)], ensure_ascii=False)

    @staticmethod
    def _auto_test_detection(root: str) -> tuple[str, bool]:
        """Read only: candidate commands, not approval, launch, collection or proof."""
        from orchestrator import detect_commands
        try:
            detected = detect_commands(root)
            return " && ".join(CoordinationService._join(a) for a in detected), False
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            return "", True

    def checks(self, project_id: str | None, root: str) -> dict:
        """Tests du projet, révision et périmètre exact de la dernière mesure."""
        measures = self._read("mesures.json") if project_id else {}
        measure = measures.get(self._measurement_key(project_id, root), measures.get(project_id)) if project_id else None
        measured_root = measure.get("root") if isinstance(measure, dict) else None
        scope_match = measured_root == self._measurement_root(root) if measured_root else None
        commit, branch = self.version(root)
        commands = self.commands(project_id or "", root)
        actual = self._measurement_commands(measure)
        try:
            expected = self.parse_commands(commands)
        except (ValueError, TypeError):
            expected = []
        automatic = expected == [["auto"]]
        detected, detection_error = CoordinationService._auto_test_detection(root) if automatic else ("", False)
        # A sentinel is not a measured command; a historical explicit command stays historical.
        match = actual == expected if actual is not None and expected and not (automatic and actual == expected) else None
        return {"commands": commands, "automatic": automatic, "detected_commands": detected, "detection_error": detection_error, "measure": measure, "commit": commit, "branch": branch,
                "current": bool(commit and isinstance(measure, dict) and measure.get("commit") == commit),
                "commands_match": match, "scope_match": scope_match,
                "approved": project_id in self._read("verifications.json")}

    @staticmethod
    def version(root: str) -> tuple[str, str]:
        """(commit, branche) lus à l'instant dans le dépôt : jamais ceux notés à l'ajout du projet."""
        from reflection import git

        try:
            commit, _, branch = git(root, "rev-parse", "HEAD", "--abbrev-ref", "HEAD").strip().partition("\n")
            return commit.strip(), "" if branch.strip() == "HEAD" else branch.strip()
        except ValueError:
            return "", ""

    def technical_facts(self, project_id: str | None, root: str) -> dict[str, str]:
        """Paramètres : l'état réel du dépôt et des tests, sans vocabulaire d'exécuteur."""
        return self._technical_facts_from_checks(project_id, self.checks(project_id, root))

    def _technical_facts_from_checks(self, project_id: str | None, checks: dict) -> dict[str, str]:
        mission = self.tests_de_mission(project_id)
        measure, commit = checks["measure"], checks["commit"]
        same = "la révision enregistrée actuelle" if checks["current"] else "une révision plus ancienne ou non établie"
        if checks["current"] and checks["commands_match"] is not True:
            same += ", périmètre de tests différent ou non établi"
        if checks["scope_match"] is not True and measure:
            same += ", dossier de mesure différent ou non établi"
        tested_commit = measure.get("commit") if isinstance(measure, dict) else None
        return {"Dépôt Git": "Lu" if commit else "Aucun, ou illisible",
                "Branche active": checks["branch"] or ("Aucune (version détachée)" if commit else "Inconnue"),
                "Version actuelle": commit[:12] or "Inconnue",
                "Dernière version testée ici": f"{tested_commit[:12] if isinstance(tested_commit, str) and tested_commit else 'Révision inconnue'}, {same}" if measure else "Aucune",
                **({"Dernière version testée en mission": f"{mission['commit'][:12]}, branche {mission['branch']}"} if mission else {})}

    def tests_de_mission(self, project_id: str | None) -> dict | None:
        """Tests de la dernière mission terminée, avec sa branche : à distinguer de ceux de la version active."""
        for run in self.runs.runs(project_id) if project_id else ():
            run = self.runs.run(run["id"])
            if run["tests"] and run["tests"].get("results"):
                return run["tests"] | {"branch": run["branch"]}
        return None

    def save_checks(self, project_id: str, commands: str) -> None:
        parsed = self.parse_commands(commands)
        if not parsed:
            raise ValueError("Aucune commande de tests indiquée.")
        self._remember(project_id, parsed, parsed != [["auto"]])     # enregistrée explicitement : son choix

    def _remember(self, project_id: str, commands: list[list[str]], personnelle: bool = False) -> None:
        """Mémorise les commandes avec leur provenance : une commande personnelle n'est jamais remplacée ensuite."""
        self._save("verifications.json", project_id,
                   {"commandes": commands, "origine": "personnelle" if personnelle else "automatique"})

    def run_commands(self, run_id: str) -> str:
        """Le champ de remplacement en pause doit garder la commande autorisée, même après un ciblage."""
        from orchestrator import actual_command, launched

        run = self.runs.run(run_id)
        if run.get("state") in ("suspended", "attention"):
            return " && ".join(self._join(a) for a in run["commands"])
        if run.get("state") == "running":    # ce libellé reste affiché jusqu'au prochain changement d'état
            return "voir les étapes de vérification et le journal d’activité"
        results = (run.get("tests") or {}).get("results") or []
        return " && ".join(actual_command(r) for r in results if launched(r) and not r.get("tool"))

    def change_commands(self, run_id: str, text: str) -> None:
        """Remplace les tests d'une mission en pause, puis la reprend."""
        parsed = self.parse_commands(text)
        self.engine.set_commands(run_id, parsed)
        run = self.runs.run(run_id)
        # Une autre commande devient personnelle ; la même garde sa provenance (inconnue : personnelle, par prudence).
        self._remember(run["project_id"], parsed, (run["tools"] or {}).get("commandes_personnelles", True))
        self.start(run_id)

    def executing(self, run_id: str) -> bool:
        entry = self._active.get(run_id)
        return entry is not None and entry[0].is_alive()

    def start(self, run_id: str, *, alone: bool = False) -> None:
        from orchestrator import Control

        control = Control()

        def work() -> None:
            try:
                if not alone and (need := self.runs.run(run_id)["waiting"]):
                    self.pool.relire(**need)      # « Reprendre » relit les IA au lieu de croire la date gardée
                self.engine.execute(run_id, control)
            except (RuntimeError, ValueError) as exc:
                if self.runs.run(run_id)["state"] != "running":   # sinon une autre fenêtre l'exécute déjà
                    self.runs.event(run_id, f"Démarrage impossible : {exc}")

        with self._starting:
            if self.executing(run_id):
                return
            if not alone:      # l'utilisateur relance : les reprises automatiques passées ne comptent plus
                self.runs.update_run(run_id, resumes=0, resumed_at=None)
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

    def _dans_le_projet(self, run: dict) -> bool | None:
        """Le projet contient-il ce résultat, intégré ici ou fusionné ailleurs puis récupéré ?

        True : présent ; False : absent, selon Git ; None : non vérifiable (Git illisible, référence vide).
        Une présence acquise (intégration enregistrée, ou confirmée par Git) le reste ; None n'en est jamais une,
        et Git n'est relu qu'après 20 s, que la dernière réponse soit « absent » ou « non vérifiable »."""
        base, head = run.get("base_sha"), run.get("head_sha")
        if base and head and base == head:
            return True
        key = (run["id"], head)
        known, at = self._reunis.get(key, (None, 0.0))
        if known is True:
            return True
        if self.engine.integrated(run["id"]):
            self._reunis[key] = True, time.time()
            return True
        if not base or not head:
            return None     # rien à demander à Git : la présence n'est pas établie
        if time.time() - at > 20:
            from reflection import git

            try:
                known = not git(run["root"], "rev-list", "-1", head, "--not", "HEAD").strip()
            except (ValueError, OSError):
                known = None    # lecture impossible : ni présent ni absent
            self._reunis[key] = known, time.time()
        return known

    def _constater(self, run: dict) -> None:
        """Un résultat fusionné hors d'AI Coordinator est dans le projet : c'est noté une fois, et tous les écrans le disent. Le projet n'est que lu."""
        from local_history import active
        from reflection import git

        if run["state"] != "delivered" or run["head_sha"] == run["base_sha"] or active(run["root"]) or self.engine.integrated(run["id"]):
            return
        try:
            if not git(run["root"], "rev-list", "-1", run["head_sha"], "--not", "HEAD").strip():
                self.runs.event(run["id"], f"Intégré dans {git(run['root'], 'branch', '--show-current').strip() or 'votre projet'} : le projet contenait déjà ce résultat.")
        except (ValueError, OSError):
            return      # rien d'établi : l'intégration reste proposée

    def message(self, run: dict) -> str:
        """Le message de la mission, tant qu'il est vrai : une fois le résultat dans le projet, l'inviter à l'intégrer serait faux."""
        joined = self.engine.integrated(run["id"]) if run["state"] in ("delivered", "cancelled") else ""
        return joined or run["message"]

    def _proven(self, run: dict) -> str:
        """Une livraison ne prouve quelque chose que testée et contrôlée sans réserve.

        Un échec ne l'empêche pas s'il est démontré plus ancien que la mission, test par test."""
        review, tests = run["review"] or {}, run["tests"] or {}
        if not isinstance(review, dict) or not isinstance(tests, dict):
            return "à vérifier"
        criteria, results = review.get("criteria", []), tests.get("results", [])
        if not isinstance(criteria, list) or not isinstance(results, list):
            return "à vérifier"
        from orchestrator import bounded_control_reserves, launched
        real = [t for t in results if isinstance(t, dict) and not t.get("tool") and launched(t)]
        clean = (not bounded_control_reserves(review) and run.get("head_sha") and tests.get("commit") == review.get("commit") == run["head_sha"]
                 and review.get("verdict") == "approved" and real and all(isinstance(c, dict) and c.get("status") == "met" for c in criteria)
                 and self._echecs(run)[0])
        return "prouvé" if clean else "à vérifier"

    def _echecs(self, run: dict) -> tuple:
        """(aucun échec dû à la mission, ce qui le montre ou ce qui manque), relu une fois par version."""
        from orchestrator import collection_proved, verification_finished

        tests = run.get("tests")
        results = tests.get("results") if isinstance(tests, dict) else None
        if not isinstance(results, list) or not all(isinstance(t, dict) and t.get("status") for t in results):
            return False, ["Résultats de vérification illisibles."]
        if not run.get("head_sha") or tests.get("commit") != run["head_sha"] or not results:
            return False, ["Version vérifiée non établie."]
        if any(not (verification_finished(t) or collection_proved(t)) for t in results):
            return False, ["Vérification incomplète ou non établie."]
        if not any(verification_finished(t) for t in results):
            return False, ["Aucun test ou contrôle exécuté : collecte seulement."]
        if all(t["status"] == "passed" for t in results):
            return True, []
        cle = (run.get("id"), run.get("head_sha"), getattr(self.runs, "proof_changes", {}).get(run["id"]))
        if cle not in self._anciens:
            try:       # la liste des missions ne porte pas les textes des tests
                entier = self.runs.run(run["id"])
                if entier["head_sha"] != run["head_sha"]:
                    return False, []
                self._anciens[cle] = self.engine.earlier_failures(entier)
            except (ValueError, KeyError, TypeError, AttributeError, sqlite3.Error):
                return False, []      # rien d'établi
        return self._anciens[cle]

    def _issue(self, run: dict) -> str:
        """« prouvé », « réserves acceptées » ou « à vérifier ».

        Les réserves acceptées ne comptent que pour un travail dans le projet, avec un accord sur cette version
        exacte qui couvre chaque réserve acceptable, et rien de bloquant. Une lecture impossible n'accorde rien.
        """
        from method import ACCEPTE

        found = self._proven(run)
        given = run.get("accepted")
        if run["state"] != "delivered" or found != "à vérifier" or not isinstance(given, dict):
            return found
        if not run.get("head_sha") or given.get("commit") != run["head_sha"]:
            return found
        dites = given.get("reserves") or []
        if not isinstance(dites, (list, tuple)) or not all(isinstance(r, str) for r in dites):
            # accord abîmé : seule une liste de textes vaut accord
            return found
        try:
            acceptables, bloquantes = self.engine.reserves(run)
            couvert = not bloquantes and set(acceptables) <= set(dites)
        except Exception:  # dépôt de la mission illisible ou accord abîmé : rien n'est accordé
            return found
        # une présence non vérifiable (None) n'accorde rien
        return ACCEPTE if couvert and self._dans_le_projet(run) is True else found

    def _en_attente(self, runs: list, *, strict=False) -> set:
        """Fichiers ajoutés ou modifiés par les livraisons pas encore dans le projet ; une lecture impossible est ignorée."""
        from reflection import git

        chemins: set = set()
        for run in runs:
            # présent seulement si c'est établi : une présence non vérifiable laisse ses fichiers en attente, jamais dans le projet
            if run["state"] != "delivered" or not run.get("base_sha") or not run.get("head_sha") or self._dans_le_projet(run) is True:
                continue
            key = (run.get("root"), run["base_sha"], run["head_sha"])   # deux versions figées : la liste ne change plus
            if key not in self._attente:
                try:
                    sortie = git(run["root"], "diff", "--name-only", "-z", "--diff-filter=d", run["base_sha"], run["head_sha"])
                except (ValueError, OSError, KeyError, TypeError):
                    if strict:
                        raise
                    continue
                self._attente[key] = frozenset(filter(None, sortie.split("\0")))
            chemins |= self._attente[key]
        return chemins

    def rapprochement(self, run: dict) -> dict | None:
        """Le rapprochement d'une mission en attente (Orchestrator.rapprochement) : le seul calcul que _restes, Structure et
        la situation disent. None quand il ne s'applique pas ou ne peut pas être lu : l'affichage reste celui d'avant."""
        if run.get("state") not in ("attention", "suspended"):
            return None
        try:
            return self.engine.rapprochement(run)
        except (sqlite3.Error, OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
            return None

    @staticmethod
    def dit_rapprochement(vu: dict | None) -> str:
        """La conclusion d'un rapprochement, en une phrase ; '' tant que le travail n'est pas établi dans le projet."""
        if not vu or vu.get("presence") is not True:
            return ""
        if vu.get("erreur"):
            return f"travail présent dans le projet ; reste : état inconnu, {vu['erreur']}"
        if vu.get("resolue"):
            return f"résolue hors de l'application (version {vu['head'][:12]})"
        restants = vu.get("restants") or []
        dits = [f"{r['valeur']} ({r['raison'].rstrip('.')})" for r in restants[:3]]
        if len(restants) > 3:
            dits.append(f"et {len(restants) - 3} autre(s)")
        if vu.get("illisibles"):
            dits.append(f"{vu['illisibles']} enregistrement(s) illisible(s)")
        return "travail présent dans le projet ; reste : " + ", ".join(dits)

    @staticmethod
    def _restes(runs: list, limit: int = 6) -> list[str]:
        """Ce que les missions précédentes laissent : critères non remplis, étapes non faites, réserves du contrôle.

        Une mission en attente dont le travail est dans le projet (``run["rapprochement"]``) n'est plus à refaire : seule
        sa conclusion est transmise, avec les seuls écarts que les preuves locales ne lèvent pas."""
        lignes = []
        for run in runs[:limit]:
            dit = CoordinationService.dit_rapprochement(run.get("rapprochement"))
            if dit and run["state"] not in ("delivered", "cancelled"):
                texte = f"mission non terminée ({run['state']}), {dit}"
                lignes.append(f"{run['title'][:80]} : {' '.join(texte.split())[:300]}")
                continue
            review = run["review"] or {}
            ouverts = [f"critère non confirmé : {c.get('criterion', '')}" for c in review.get("criteria", []) if c.get("status") != "met"]
            ouverts += [f"réserve : {r if isinstance(r, str) else r.get('description') or r.get('title') or ''}" for r in review.get("issues", [])]
            if run["state"] not in ("delivered", "cancelled"):
                ouverts.append(f"mission non terminée ({run['state']}), à reprendre avant de la refaire")
            lignes += [f"{run['title'][:80]} : {' '.join(o.split())[:300]}" for o in ouverts]
        return lignes

    def _suivi_g3(self, project_id, root, items, runs, cadrages, listing, relire):
        """Même lecture pour Structure, le registre et le cadrage. Une lecture partielle ne vaut pas résolution."""
        import method
        import telemetrie

        couvert = self._couverture(project_id, items, root, relire, runs=runs, cadrages=cadrages)
        ecarts = None
        if listing:
            try:
                ecarts = method.incoherences(items, runs, *listing, attente=self._en_attente(runs, strict=True),
                                             cree=lambda nom: self._nomme_par_le_code(root, nom, relire))
            except (OSError, RuntimeError, ValueError, KeyError, TypeError, sqlite3.Error):
                ecarts = None
        registre = telemetrie.requirement_gaps(project_id, couvert, items, runs, ecarts)
        return couvert, ecarts or (), registre

    def ecarts_exigences(self, project_id: str, root: str, *, items=None, runs=None) -> dict:
        """Rejouer les décisions, résultats et versions du projet, même sans ouverture de Structure."""
        if runs is None:
            runs = self.runs.runs(project_id)
        if items is None:
            items = self.method(project_id, runs=runs, root=root)["items"]
        return self._suivi_g3(project_id, root, items, runs, self.store.framings(project_id),
                              self._listing(root) if root else None, True)[2]

    def ecarts_mission(self, run_id: str) -> dict:
        """Le registre et son cache nécessitent la mission complète, uniquement à l'ouverture de son détail."""
        from orchestrator import actual_command, verification_finished

        try:
            run = self.runs.run(run_id)
            lu = self.engine.gaps(run)
            tests, version = run.get("tests") or {}, run["head_sha"]
            # Un succès isolé ne crée pas d'écart dans le registre. Ne compter que les commandes
            # exécutées sur cette version, jamais la collecte ni l'avis du contrôleur.
            reussies = set()
            if not lu["illisibles"] and version and version.strip() and tests.get("commit") == version:
                resultats = tests.get("results", [])
                reussies = {actual_command(r) for r in resultats if r.get("status") == "passed"
                            and r.get("nature", "reussi") == "reussi" and verification_finished(r)}
                reussies.difference_update(actual_command(r) for r in resultats if r.get("status") == "failed")
            rapproche = self.rapprochement(run)
            return {**lu, "version": version, "reussies": len(reussies),
                    "rapprochement": rapproche, "rapprochement_dit": self.dit_rapprochement(rapproche)}
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError):
            return {"erreur": "État inconnu. Les preuves de la mission ou son journal sont illisibles."}

    LECONS_TITRE = "[constats répétés dans les missions précédentes de ce projet — à vérifier, ce ne sont pas des règles]"
    LECONS_MAX = 1500   # par bloc transmis, titre compris

    def lecons(self, project_id: str, runs: list | None = None) -> dict:
        """Constats revenus dans les corrections des missions terminées de ce projet (telemetrie.lessons) : ni IA, ni Git,
        ni réseau. Les étapes ne sont relues que si les missions terminées du projet changent ; un retrait ne relit rien.

        Retraits illisibles : ``erreur`` le dit, aucun constat n'est dit transmis (état « inconnu ») ni transmis."""
        import telemetrie

        if runs is None:
            runs = self.runs.runs(project_id)
        cle = telemetrie.lessons_key(project_id, runs)
        try:
            retires, erreur = frozenset(telemetrie.removed_lessons(self.data_dir, project_id)), ""
        except (OSError, ValueError) as exc:
            retires, erreur = frozenset(), f"Aucun constat répété n'est transmis : {exc}"
        connu = self._lecons_vues.get(project_id)
        if connu is None or connu[0] != cle:
            etapes = {run_id: self.runs.steps(run_id) for run_id, *_ in cle[:telemetrie.LESSONS_READ]}
            connu = self._lecons_vues[project_id] = (cle, telemetrie.lesson_findings(project_id, runs, etapes))
        lu = telemetrie.lessons_chosen(connu[1], retires)     # un retrait n'applique que ce choix, sans rien analyser
        lecons = [dict(r, etat="inconnu") if erreur and r["etat"] == "actif" else r for r in lu["lecons"]]
        vu = {**lu, "lecons": lecons, "erreur": erreur}
        vu["transmis"] = [c for c, _ in self._lignes_lecons(vu)]     # ce que la limite de longueur laisse vraiment passer
        return vu

    def retirer_lecon(self, project_id: str, cle: str, retirer: bool = True) -> set:
        """« Ne plus transmettre » (``retirer``) ou « Transmettre à nouveau » : enregistré à part, missions.db n'est pas écrit."""
        import telemetrie

        return telemetrie.set_lesson_removed(self.data_dir, project_id, cle, retirer)

    @classmethod
    def _lignes_lecons(cls, lu: dict) -> list:
        """[(clé, ligne)] des constats actifs qui tiennent avec le titre dans LECONS_MAX caractères ; aucun si les retraits
        sont inconnus. Seule source du bloc transmis et de ce que Structure annonce comme transmis."""
        taille, lignes = len("\n" + cls.LECONS_TITRE), []
        for lecon in lu["lecons"] if not lu.get("erreur") else ():
            if lecon["etat"] != "actif":
                continue
            ligne = (f"\n- {lecon['texte']} Missions {', '.join(lecon['provenance'])}, "
                     f"dernière le {lecon['derniere_le'] or 'date inconnue'}.")
            if taille + len(ligne) <= cls.LECONS_MAX:
                taille += len(ligne)
                lignes.append((lecon["cle"], ligne))
        return lignes

    @classmethod
    def _bloc_lecons(cls, lu: dict) -> str:
        """Bloc des constats actifs, au plus LECONS_MAX caractères ; vide sans constat actif ou si les retraits sont inconnus."""
        lignes = cls._lignes_lecons(lu)
        return "\n" + cls.LECONS_TITRE + "".join(ligne for _, ligne in lignes) if lignes else ""

    def _mission_reference(self, project_id: str, payload: dict, root: str | None = None) -> str:
        """Référentiel figé au départ, pour le plan et le contrôle : décisions et mots des documents."""
        import exigences
        import method
        from orchestrator import lot_title

        idea = " ".join([payload.get("objective") or "", *payload.get("lots", [])])
        state = self.method(project_id, idea, method.MISSION_REFERENCE_MAX)
        text, items = state["text"], state.get("items", [])
        attaches = {i["id"]: i["enonces"] for i in items if i["state"] != "retiré" and i.get("enonces")}
        if attaches:
            # One bounded reference for both roles. Reserve room for exact
            # protective constraints rather than silently relying on summaries.
            place = min(exigences.TRANSMIS_MAX, method.MISSION_REFERENCE_MAX // 2)
            if root is None:
                lignes = exigences.verbatim(attaches, idea, place)
            else:
                try:
                    actuels = self._enonces(root)
                except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
                    actuels = []  # dernière lecture clairement non confirmée
                lignes = exigences.verbatim_current(items, actuels, idea, place)
            bloc = ("\n[exigences documentaires, mots exacts de la source ; rattachements non confirmés à vérifier]\n"
                    + "\n".join(lignes))
            room = method.MISSION_REFERENCE_MAX - len(bloc)
            if len(text) > room:
                runs = self.runs.runs(project_id)
                limite = max(0, room)
                for _ in range(2):
                    text = method.as_text(items, runs, lot_title, idea, limite)
                    if len(text) <= room:
                        break
                    limite = max(0, limite - (len(text) - room) - 64)
                if len(text) > room:
                    raise ValueError("Le référentiel et les exigences ne tiennent pas dans le budget de mission sans perte silencieuse.")
            text += bloc
        return text + self._bloc_lecons(self.lecons(project_id))

    def _relire(self, project_id: str, root: str | None, framings: list, items: list) -> dict:
        """États écrits aujourd'hui dans les documents cités : Git et texte, aucune IA. Sans dossier, la dernière lecture sert."""
        import method
        from framing_sources import relire_etats
        from reflection import head

        faits = tuple(f["id"] for f in framings if f["decision"] == "approved")
        connu = self._relus.get(project_id)
        if root is None:
            return connu[1] if connu and connu[0][1] == faits else {}
        try:
            cle = (head(root), faits)
            if connu is None or connu[0] != cle:
                dates = {f["id"]: f["created_at"] for f in framings}
                citations = []
                for item in items:
                    # Une étape portée par une mission se juge sur ses preuves, jamais sur un texte.
                    if item["phase"] not in method.OPEN_STATES or item["state"] not in method.RELISIBLES:
                        continue
                    trace = next((t for t in reversed(item["history"]) if t["action"] in ("ajouter", "modifier")), None)
                    texte, sources = method.sources_de(item["text"])
                    if trace and sources and dates.get(trace["framing"]):
                        citations.append((item["id"], texte, sources, dates[trace["framing"]], item["state"] == method.INCONNU))
                connu = self._relus[project_id] = (cle, relire_etats(root, citations) if citations else {})
            return connu[1]
        except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
            return {}       # lecture impossible : les derniers états connus restent

    def method(self, project_id: str | None, idea: str = "", limit: int | None = None, runs: list | None = None,
               root: str | None = None, *, affichage: bool = False) -> dict:
        """Référentiel du projet, rejoué depuis les cadrages validés, et état des sept phases.

        ``runs`` : la liste des missions, quand l'appelant vient de la lire. ``root`` : relit aussi les états des documents.
        """
        import method
        from orchestrator import lot_title

        framings = self.store.framings(project_id) if project_id else []
        if runs is None:
            runs = self.runs.runs(project_id) if project_id else []
        by_framing = {r["framing_id"]: r for r in runs}
        decisions: dict = {}    # une seule décision par mission, reprise par structure

        def outcome(framing_id: str) -> str | None:
            run = by_framing.get(framing_id)
            if run is None or run["state"] != "delivered":
                return None if run is None else "prévu" if run["state"] != "cancelled" else (
                    self._proven(run) if self.engine.integrated(run["id"]) else "abandonné")
            found = decisions[run["id"]] = self._issue(run)
            present = self._dans_le_projet(run)
            if present is None:
                return method.NON_VERIFIABLE      # ni prouvé ni absent : jamais compté comme fait
            return found if present else {"prouvé": "à intégrer"}.get(found, "à relire")

        items = method.reference(framings, outcome)
        method.actualiser(items, self._relire(project_id, root, framings, items))
        try:
            registres = self._registres(project_id)
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError):
            if not affichage:
                raise
            registres = None  # garder l'arbre des décisions, sans conclure sur les rattachements
        if registres:
            import exigences

            exige, _ = exigences.attachees(registres, items, ordre=exigences.ordre_reference(framings))
            for item in items:
                item["enonces"] = exige.get(item["id"], [])
        return {"items": items, "phases": method.phases(items, runs, self._proven, method.importes(items, framings)),
                "text": method.as_text(items, runs, lot_title, idea, limit or method.REFERENCE_MAX),
                "decisions": decisions, "registre_indisponible": registres is None}

    def _method_for(self, project_id: str, root: str, idea: str = "") -> dict:
        """Référentiel transmis à la réflexion, avec ce que l'historique local laisse de côté."""
        from local_history import active, left_out

        import exigences

        runs = self.runs.runs(project_id)
        state = self.method(project_id, idea, runs=runs, root=root)
        # Seules les missions que _restes lit sont rapprochées : Git n'est lu que pour elles.
        restes = self._restes([{**r, "rapprochement": self.rapprochement(r)} if r["state"] in ("attention", "suspended") else r
                               for r in runs[:6]])
        if restes:
            state["text"] += "\n[laissé ouvert par les missions précédentes]\n" + "\n".join(restes[:30])
        lecons = self.lecons(project_id, runs)
        state["text"] += self._bloc_lecons(lecons)
        if lecons["erreur"]:
            state.setdefault("notes", []).append(lecons["erreur"])      # dit dans le cadrage, jamais pris pour « aucun constat »
        if state["items"]:
            registre = self.ecarts_exigences(project_id, root, items=state["items"], runs=runs)
            if registre["illisibles"]:
                state.setdefault("notes", []).append("Suivi des exigences incomplet, certaines sources sont illisibles.")
            ouverts = [e for e in registre["ecarts"] if e["etat"] == "ouvert"]
            ouverts.sort(key=lambda e: (e["priorite"] is None, e["priorite"] or 0))
            if ouverts:
                state["text"] += "\n[écarts du projet à vérifier dans le périmètre demandé]\n" + "\n".join(
                    f"- {e['prise_en_charge']} · {e['cause']} · {', '.join(e['elements']) or e.get('source', 'projet')}"
                    for e in ouverts[:6])
        if idea and any(i.get("enonces") for i in state["items"]):
            state["text"] += "\n[exigences des documents, mot pour mot, à respecter]\n" + "\n".join(
                exigences.verbatim_current(state["items"], self._enonces(root), idea, exigences.TRANSMIS_MAX))
        left = left_out(root) if active(root) else []
        if left:
            shown = ", ".join(left[:8]) + (f" et {len(left) - 8} autre(s)" if len(left) > 8 else "")
            note = ("Non lus ni modifiables ici, car ce sont des projets Git distincts ou des fichiers de plus "
                    f"de 20 Mo : {shown}. Un projet distinct s'ajoute séparément depuis Projet > Ajouter.")
            state.setdefault("notes", []).append(note)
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
        from agents import load_kept

        return load_kept(self.data_dir / name) or {}

    # Publication du résultat intégré, distincte de l'envoi avancé de sa branche.
    _PUBLICATION_PREFIX = "Publication automatique : "

    @staticmethod
    def _publication_key(run):
        return json.dumps([run["project_id"], run["base_branch"]], ensure_ascii=False)

    def auto_publication_enabled(self, run_id: str) -> bool:
        """Accord mémorisé pour ce projet et cette branche ; destination revérifiée avant tout envoi."""
        run = self.runs.run(run_id)
        saved = self._read("publication.json")
        entry = saved.get(self._publication_key(run)) if isinstance(saved, dict) else None
        return bool(isinstance(entry, dict) and entry.get("consent") == 1
                    and isinstance(entry.get("fingerprint"), str) and re.fullmatch(r"[0-9a-f]{64}", entry["fingerprint"]) and isinstance(entry.get("remote"), str))

    def _publication_destination(self, run_id: str) -> dict:
        from hashlib import sha256
        from urllib.parse import urlsplit
        from local_history import active, dials
        from orchestrator import STABLE
        from reflection import git

        run = self.runs.run(run_id)
        root, branch = run["root"], run["base_branch"]
        if not branch or STABLE.fullmatch(branch) or active(root) or dials(root):
            raise ValueError("Aucune publication automatique pour cette branche ou ce mode d'historique.")
        remote = git(root, "config", "--get", f"branch.{branch}.remote")
        if remote not in git(root, "remote").split() or git(root, "config", "--get", f"branch.{branch}.merge") != f"refs/heads/{branch}":
            raise ValueError("Configurez d'abord une branche distante de suivi correspondante.")
        urls = git(root, "remote", "get-url", "--push", "--all", remote).splitlines()
        if len(urls) != 1 or not urls[0]:
            raise ValueError("Une seule adresse distante doit être établie.")
        url = urls[0]
        # Never show embedded HTTP credentials, passwords, URL query or fragments.
        try:
            parts = urlsplit(url)
            if (parts.query or parts.fragment or parts.password or
                    (parts.scheme.lower() in ("http", "https") and
                     (parts.username is not None or "@" in parts.netloc))):
                raise ValueError
        except ValueError:
            raise ValueError("L'adresse distante contient des informations d'accès : accord automatique indisponible.") from None
        fingerprint = sha256(url.encode("utf-8")).hexdigest()
        return {"project_id": run["project_id"], "branch": branch, "remote": remote,
                "fingerprint": fingerprint, "url": url}

    def publication_offer(self, run_id: str) -> dict:
        """Adresse actuelle à confirmer ; aucun accès réseau ni enregistrement ici."""
        return self._publication_destination(run_id)

    def choose_auto_publication(self, run_id: str, offer: dict | None = None) -> None:
        """Une offre exacte est l'accord initial ; None révoque immédiatement l'accord mémorisé."""
        run = self.runs.run(run_id)
        key = self._publication_key(run)
        if offer is None:
            self._save("publication.json", key, None)
            return
        current = self._publication_destination(run_id)
        if offer != current:
            raise ValueError("La destination a changé : confirmez sa nouvelle adresse.")
        # Hash only; never persist the address or any credentials.
        self._save("publication.json", key, {"consent": 1, "remote": current["remote"],
                                              "fingerprint": current["fingerprint"]})

    def publication_status(self, run: dict) -> dict | None:
        """Last observed result for this exact integrated revision, never an old result."""
        prefix = self._PUBLICATION_PREFIX + run["head_sha"] + " | "
        for event in reversed(self.runs.events(run["id"])):
            if event["message"].startswith(prefix):
                status, sep, message = event["message"][len(prefix):].partition(" | ")
                if sep and status in ("blocked", "failed", "published", "already_published"):
                    return {"status": status, "message": message}
        return None

    def publish_after_integration(self, run_id: str, *, expected_before=None) -> dict:
        """Treat publishing as a distinct, bounded post-integration action."""
        from ai_coordinator.executor.report import redact_secrets

        run = self.runs.run(run_id)
        if not self.auto_publication_enabled(run_id):
            return {"status": "disabled", "message": "Publication automatique non autorisée."}
        try:
            destination = self._publication_destination(run_id)
            saved = self._read("publication.json").get(self._publication_key(run))
            if (not isinstance(saved, dict) or saved.get("consent") != 1
                    or any(saved.get(k) != destination[k] for k in ("remote", "fingerprint"))):
                result = {"status": "blocked", "message": "Destination distante modifiée : nouvel accord nécessaire."}
            else:
                auth = {k: destination[k] for k in ("project_id", "remote", "branch", "url")}
                result = self.engine.publish_integrated(run_id, auth, expected_before=expected_before)
        except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
            result = {"status": "failed", "message": "Intégration conservée ; publication indisponible. " + redact_secrets(str(exc))}
        if result["status"] != "disabled":
            # Event contains no authorization or raw URL, and survives the UI closing.
            self.runs.event(run_id, self._PUBLICATION_PREFIX + run["head_sha"] + " | "
                            + result["status"] + " | " + result["message"])
        return result

    def integrate_and_publish(self, run_id: str) -> dict:
        """The normal integration still requires its own agreement and unchanged protections."""
        from reflection import git

        run = self.runs.run(run_id)
        before = None
        if self.auto_publication_enabled(run_id):
            try:
                before = git(run["root"], "rev-parse", "HEAD")
            except ValueError:
                before = ""  # failed to establish the exact pre-integration revision
        self.engine.integrate(run_id)
        return self.publish_after_integration(run_id, expected_before=before)

    def enclosure_choice(self) -> dict:
        """Protection MXC : choix enregistré, état de cette ouverture, et motif si elle ne peut pas être activée."""
        import mxc

        try:
            mxc.engine()
            why = ""
        except OSError as exc:
            why = str(exc)
        return {"chosen": mxc.accepted(self._read("enceinte.json")), "running": mxc.enabled(), "problem": why, "notice": mxc.NOTICE}

    def choose_enclosure(self, active: bool) -> None:
        """Accord de l'utilisateur, daté et lié au texte montré ; s'applique à la prochaine ouverture."""
        import mxc
        from agents import keep

        if active:
            mxc.engine()
        keep(self.data_dir / "enceinte.json", {"active": active, "texte": mxc.consent(), "decide_le": time.time()}, indent=1)

    def _save(self, name: str, key: str, value) -> None:
        from agents import keep_one

        # Fichier occupé : refus, plutôt qu'effacer les autres entrées. Fichier abîmé : mis de côté.
        keep_one(self.data_dir / name, key, value, indent=1)

    def _check_tool_commands(self, project_id, commands, *, explicit=False):
        from toolbox import checker_url

        urls = {checker_url(argv) for argv in commands} - {None}
        if urls:
            decisions = {r["url_canonique"]: r["statut"] for r in self.catalogue().decisions(project_id)}
            allowed = {url for url, status in decisions.items() if status == "valide" or explicit and status != "rejete"}
            if urls - allowed:
                raise ValueError("Un outil de vérification n'est pas autorisé pour ce projet. Revoyez la décision dans Outils.")

    def measure_tests(self, project_id: str, root: str, commands: str, watch=None, *, explicit=False) -> dict:
        """Lance sur une copie les tests que l'utilisateur vient d'approuver ; aucune IA."""
        parsed = self.parse_commands(commands)
        if not parsed:
            raise ValueError("Aucune commande de tests indiquée.")
        if ["auto"] in parsed:
            raise ValueError("Le mode automatique sélectionne les tests en mission. Pour un essai ponctuel, choisissez une commande ciblée.")
        self._check_tool_commands(project_id, parsed, explicit=explicit)
        self._reflection.clear()
        self.refresh_history(root)
        personnelle = self._personnelle(project_id, root, parsed, None)     # avant la mesure, qui peut changer la suggestion
        saved_before = self._saved_commands(project_id)
        self._check_tool_commands(project_id, parsed, explicit=explicit)
        from toolbox import checker_url
        options = ({"guard": lambda argv, _tool: self._check_tool_commands(project_id, [argv], explicit=explicit)}
                   if any(checker_url(argv) for argv in parsed) else {})
        measure = self.engine.measure(root, parsed, self._reflection, watch, **options)
        measure["requested_commands"] = parsed
        measure["root"] = self._measurement_root(root)
        # A newer explicit command choice made during this measurement wins.
        if self._saved_commands(project_id) == saved_before:
            self._remember(project_id, parsed, personnelle)
        self._save("mesures.json", self._measurement_key(project_id, root), measure)
        return measure

    def last_measure(self, project_id: str, root: str) -> dict | None:
        """Dernière mesure, seulement si elle décrit encore la version courante."""
        checks = self.checks(project_id, root)
        return checks["measure"] if checks["current"] and checks["commands_match"] is True and checks["scope_match"] is True else None

    def _taille_conseillee(self, project_id: str, root: str, gratuit: str = "", niveau: int | None = None) -> str:
        from agents import ADVANCED, AgentError
        from orchestrator import pace

        try:
            coordinateur = self.pool.coordinator(gratuit=gratuit, level=niveau or ADVANCED).id
        except AgentError:
            coordinateur = None
        rythme = pace(self.pool.status(coordinateur).used if coordinateur else None, self.runs.durations(project_id),
                      bool(self.commands(project_id, root).strip()))
        return f"Environ {rythme.lots} étapes au plus pour une mission. Raison : {rythme.why}."

    def action_facts(self, project_id: str, root: str, idea: str, gratuit: str = "",
                     niveau: int | None = None) -> dict[str, str]:
        """Faits joints au cadrage. ``gratuit`` : votre souhait d'une IA gratuite ; il ajoute les IA gratuites autorisées.
        Elles sont aussi données, avec ce que cela change, quand aucune IA avancée n'est disponible."""
        from workspace import action_of, facts

        seules = self.pool.sans_avancee(gratuit)
        gratuites = ({"IA gratuites autorisées": self.pool.ligne_gratuites()} if gratuit or seules else {}) | (
            {"IA avancées": seules} if seules else {})
        if action_of(idea) is None:
            distant = self.distant(root)
            return {"taille conseillée": self._taille_conseillee(project_id, root, gratuit, niveau)} | (
                {"dépôt distant": distant[1]} if distant and distant[0] == "ecart" else {}) | gratuites
        return facts(idea, root, technologies=self.technologies(root),
                     measure=self.last_measure(project_id, root), search=self.last_search(project_id)) | gratuites

    def annonce(self, project_id: str, demande: str, *, voeu=None) -> str:
        """Ce qui sera fait d'une IA gratuite demandée, dit avant « Envoyer ». Aucune IA appelée, aucune erreur levée.

        '' sans préférence ni exigence dans ``demande`` (seule lue, même si un message précédent reste en vigueur).
        Une demande ambiguë rend la question posée avant tout envoi, sans lire l'état des IA."""
        from agents import GRATUIT_QUESTION, LEVELS, PREFERENCE_NON, AgentError, voeu_gratuit
        from reflection import cadreur, niveau_voeu

        if voeu is None:
            voeu = voeu_gratuit(demande)
        if not voeu:
            return ""
        if voeu == "ambigu":
            return GRATUIT_QUESTION
        cas = "IA gratuite exigée" if voeu == "exigence" else "Préférence pour une IA gratuite"
        try:
            niveau = niveau_voeu(voeu, demande)
            try:
                choix = cadreur(self.pool, voeu, niveau)
            except AgentError as exc:
                if voeu == "exigence":
                    return (f"{cas} : la demande attendra, aucune IA gratuite ne peut la cadrer. "
                            f"{self.pool.motifs_gratuits(level=niveau)}.")
                return f"{cas} : aucune IA ne peut cadrer cette demande pour l'instant. {exc}"
            prevue = f"le cadrage sera confié à {choix.agent.label}, niveau {LEVELS.get(choix.level, choix.level)}"
            if choix.reason.startswith(PREFERENCE_NON):
                return f"{cas} non applicable : {prevue}. Pourquoi : {self.pool.motifs_gratuits(level=niveau)}."
        except Exception as exc:      # l'état des IA illisible ne bloque jamais la saisie, mais il est dit
            return f"{cas} : état des IA illisible pour l'instant ({type(exc).__name__}), rien n'a été envoyé."
        return f"{cas} : {prevue}." + (" Aucune IA payante ne sera appelée." if voeu == "exigence" else "")

    # Ce qui se sait sans ouvrir le dossier : missions, référentiel et avancement.
    UNREAD = {"tools": [], "tools_error": "", "found": {}, "listing": None, "partial": True,
              "base": {"nature": "", "branch": "", "rows": [], "readme": ""}}

    def workspace(self, project_id: str | None, root: str, known: dict | None = None) -> dict:
        """Ce que Projet et Structure montrent : missions, outils et quarantaine réels.

        ``known`` est une lecture précédente : ses outils sont repris sans relire le dossier avec Git.
        ``UNREAD`` à sa place affiche tout de suite les registres, le temps de lire le dossier.
        """
        from workspace import compared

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
            found, listing, base = known["found"], known["listing"], known.get("local", known["base"])
        else:
            from workspace import traces

            listing = self._listing(root)
            try:
                found = traces(root)
            except OSError:
                found = {}
        partial = bool(known and known.get("partial"))
        reference = self.method(project_id, runs=runs, root=root if known is None else None, affichage=True)
        tree = self.structure(project_id, found, None if partial else root, listing, known is None, runs, reference)
        # Document clues are separate from approved reference, runs and all progress counters.
        from workspace import DOC_STATE, document_tree, roadmap_preview
        preview = roadmap_preview(root, found) if known is None else known.get("roadmap_preview", [])
        documents = document_tree(root, found) if known is None else known.get("document_tree", {})
        if tree["empty"] and not tree["waiting"]:
            for node in tree["nodes"]:
                node["children"].extend(documents.get(node["id"], ()))
        elif documents.get("route"):
            # A mission framing is not the whole project's roadmap. Keep the
            # documentary milestones visible, separate from approved items and counts.
            route = next((node for node in tree["nodes"] if node["id"] == "route"), None)
            if route is not None:
                route["children"].insert(0, {"id": "route:documents", "label": "Feuille de route des documents",
                    "state": DOC_STATE, "tone": "none", "runs": [], "children": documents["route"],
                    "lines": [("Sources", "Les documents du projet restent consultables ; ces repères ne constituent pas une validation des chantiers.")]})
        tree["document_tree"] = bool(documents) and tree["empty"] and not tree["waiting"]
        # A partial approved reference must not hide the current priorities written in its source documents.
        tree["roadmap_preview"] = preview
        tree["lecons"] = self.lecons(project_id, runs) if project_id else None
        if known is None:
            base = self._foundations(project_id, root, found, tools, tree)
        return {"runs": runs, "tools": tools, "tools_error": error, "candidates": len(candidates),
                "held": self.quarantine.held(root), "method": reference,
                "found": found, "listing": listing,
                "structure": tree, "base": compared(base, self.distant(root)), "local": base, "partial": partial,
                "roadmap_preview": preview, "document_tree": documents}

    DISTANT_S = 600.0   # une réponse du dépôt distant sert dix minutes ; « Actualiser » la redemande

    def comparer_distant(self, root: str, *, force: bool = False) -> None:
        """Lance la comparaison de la branche au dépôt distant ; rien n'est écrit ni téléchargé.

        Un fil à part, que la fermeture n'attend pas : ``distant`` donne la réponse quand elle arrive.
        """
        from workspace import remote_state

        lu = self._distants.get(root)
        if root in self._compares or not (force or lu is None or time.monotonic() - lu[0] > self.DISTANT_S):
            return

        def lire() -> None:
            try:
                self._distants[root] = (time.monotonic(), remote_state(root))
            finally:
                self._compares.discard(root)
        self._compares.add(root)
        threading.Thread(target=lire, daemon=True).start()

    def distant(self, root: str) -> tuple | None:
        """Dernière comparaison connue (état, texte), sans réseau."""
        return self._distants.get(root, (0, None))[1]

    def a_un_distant(self, root: str) -> bool:
        from local_history import active
        from reflection import git

        if root not in self._avec_distant:
            try:
                self._avec_distant[root] = not active(root) and bool(git(root, "remote"))
            except ValueError:
                return False
        return self._avec_distant[root]

    def _foundations(self, project_id: str | None, root: str, found: dict, tools: list, tree: dict) -> dict:
        """Fondations réellement présentes et manques utiles à ce projet : workspace.foundations."""
        from workspace import foundations

        from .project_discovery import discover_project

        try:
            from health import check_finding
            seen = discover_project(root)
            checks = self.checks(project_id, root)
            base = foundations(root, found, self.technologies(root), tools, checks, tree)
            return base | {"readme": seen.description, "qualite": check_finding(checks),
                           "versions": self._technical_facts_from_checks(project_id, checks)}
        except (ValueError, OSError):   # dossier absent ou illisible : dit tel quel
            return foundations(root, found) | {"readme": ""}

    def _nomme_par_le_code(self, root: str, nom: str, relire: bool) -> bool:
        """Un fichier que le programme écrit en marche est nommé entre guillemets dans son code, jamais suivi par Git."""
        from orchestrator import _git_answer

        if "/" in nom:
            return False
        if relire or (root, nom) not in self._nommes:
            code, _ = _git_answer(root, "grep", "-l", "-F", "-e", f'"{nom}"', "-e", f"'{nom}'", "--",
                                  ":!*.md", ":!*.rst", ":!*.txt")
            if code not in (0, 1):
                raise ValueError("Recherche du fichier cité impossible.")
            self._nommes[root, nom] = code == 0
        return self._nommes[root, nom]

    @staticmethod
    def _listing(root: str) -> tuple | None:
        """(fichiers suivis, aucun changement en attente), ou None si le dossier est illisible."""
        from project_audit import inventory
        from reflection import git

        try:
            _, entries = inventory(root)
            return {e.path for e in entries}, not git(root, "status", "--short", "--untracked-files=no").strip()
        except Exception:  # vue informative : une lecture impossible ne la casse pas
            return None

    @staticmethod
    def etat_couverture(couvert: dict | None, manquent: int) -> str:
        """« complete », « incomplete » ou « indisponible » : une mesure absente ou illisible n'est jamais une couverture complète."""
        if not isinstance(couvert, dict):
            return "indisponible"
        return "incomplete" if manquent or any(c.get("sources_indisponibles") or c.get("a_classer")
                                              for c in couvert.values()) else "complete"

    @staticmethod
    def pourcentage_affiche(projet_pct: int | None, couverture: str) -> int | None:
        """Le pourcentage du projet, inchangé, seulement quand ses étapes couvrent toutes les sections fondatrices ;
        sinon l'écran montre les étapes répertoriées et les manques, sans pourcentage ni barre."""
        return projet_pct if couverture == "complete" else None

    @staticmethod
    def zero_blocage(run: dict, blocages: int) -> bool:
        """« 0 blocage » se dit en vert seulement si les vérifications réelles sont toutes allées à leur terme sur cette version,
        si un contrôle a relu cette version même et si plus rien ne bloque. Une donnée absente, abîmée ou dépassée ne vaut pas réussite ;
        un arrêt par la limite de temps reste une vérification incomplète."""
        tests, review, head = run.get("tests"), run.get("review"), run.get("head_sha")
        if blocages or not head or not isinstance(tests, dict) or not isinstance(review, dict):
            return False
        if review.get("analysis_unverified") or (
                head == run.get("base_sha") and run.get("plan") and
                all(s.get("changes_files") is False for s in run["plan"]) and not review.get("agent")):
            return False
        results = tests.get("results")
        if not isinstance(results, list) or not all(isinstance(r, dict) for r in results):
            return False
        from orchestrator import collection_proved, launched, verification_finished

        reels = [r for r in results if not r.get("tool") and launched(r)]
        complet = bool(reels) and all((verification_finished(r) or collection_proved(r)) and not r.get("partial") for r in results)
        a_jour = tests.get("commit") == head and review.get("commit") == head
        return complet and a_jour and review.get("verdict") in ("approved", "changes")

    @staticmethod
    def etat_situation(now: dict) -> tuple[str, str]:
        """(libellé, sens) d'une mission active, d'après sa situation réelle (_situation) : la seule source des
        trois écrans. Le sens est celui de theme.sens_situation ; « En cours » seulement avec une activité observée."""
        from ..theme import sens_situation

        sens, kind = sens_situation(now), now.get("kind")
        if sens == "actif":
            libelle = "Relais en cours" if kind == "basculement" else "En cours"
        elif kind == "decision":
            libelle = "Votre décision est attendue"
        elif kind == "suspension":
            libelle = "Suspendue"
        elif sens == "bloque":
            libelle = "Bloquée"
        else:   # reprise automatique, mission à démarrer ou aucun signe d'activité
            libelle = "En attente"
        return libelle, sens

    def _etat(self, run: dict) -> tuple[str, str] | tuple[None, None]:
        """(libellé, sens) d'une mission active selon etat_situation, sur sa situation réelle : Structure dit
        et colore comme Projet et Missions. Une mission close ou une situation illisible n'en a pas (gris)."""
        import method

        if run["state"] not in method.ACTIVE:
            return None, None
        try:
            return self.etat_situation(self.overview(run["id"])["now"])
        except Exception:  # vue informative : sans situation lisible, aucune activité n'est affirmée
            return None, None

    @staticmethod
    def _exigences_structure(registre, suivi, par_id):
        """Une fiche par écart G3, partagée entre les éléments et leurs objectifs, y compris après résolution."""
        fiches = []
        for ecart in registre["ecarts"]:
            if ecart["genre"] != "exigence":
                continue
            trace = (suivi or {}).get(ecart["cle"], {})
            # Un rattachement peut paraître conforme alors que le référentiel reste incohérent.
            etat = "inconnue"
            if ecart["etat"] == "corrigé" and ecart["preuve"] and not registre["illisibles"]:
                etat = "conforme"
            elif trace.get("conformite") == "non conforme":
                etat = "non conforme"
            fiche = {"ecart": ecart, "trace": trace, "conformite": etat}
            fiches.append(fiche)
            cibles = set(ecart["elements"] + ecart["objectifs"]).intersection(par_id)
            if not cibles:  # omission, ou ancien rattachement à un élément retiré
                cibles = {trace.get("phase", "exigences")}
            for ident in cibles:
                par_id.get(ident, par_id["exigences"]).setdefault("exigences", []).append(fiche)
        return fiches

    def structure(self, project_id: str | None, found: dict | None = None,
                  root: str | None = None, listing: tuple | None = None, reread: bool = True,
                  runs: list | None = None, reference: dict | None = None) -> dict:
        """Arbre du projet : validé, proposé ou seulement détecté dans les fichiers ; rien d'ajouté."""
        from datetime import datetime, timezone

        import method
        from orchestrator import lot_title

        framings = self.store.framings(project_id) if project_id else []
        if runs is None:
            runs = self.runs.runs(project_id) if project_id else []
        reference = reference or self.method(project_id, runs=runs, root=root if reread else None, affichage=True)
        items = reference["items"]
        # L'étape, son détail et le nœud de sa mission reprennent la même décision, même si une relecture échoue.
        decisions = dict(reference.get("decisions") or {})

        def issue(run: dict) -> str:
            if run["id"] not in decisions:
                decisions[run["id"]] = self._issue(run)
            return decisions[run["id"]]
        # La prochaine étape affichée suit la priorité déclarée par une source,
        # à périmètre égal (feuilles ouvertes de la feuille de route).
        # Seules les feuilles comptent : un parent et ses enfants ne sont pas
        # comptés deux fois. Les acquis historiques sont mesurés à part des
        # missions AI Coordinator, jamais présentés comme des preuves de mission.
        route = [i for i in items if i["phase"] == "route" and i["state"] != "retiré"]
        parents = {i.get("parent") for i in route if i.get("parent")}
        toutes, tard = [i for i in route if i["id"] not in parents], method.plus_tard(items)
        # L'après-version n'est mis à part que si un document le dit. Un état inconnu reste dans le total, jamais dans le fait.
        feuilles = [i for i in toutes if i["id"] not in tard]
        past = sum(i["state"] == method.PAST for i in feuilles)
        prouvees = sum(i["state"] == "terminé" for i in feuilles)
        # Intégrées avec des réserves valables pour leur version : plus ouvertes, jamais prouvées ni comptées dans un pourcentage.
        acceptees = sum(i["state"] == method.ACCEPTE for i in feuilles)
        total_feuilles = len(feuilles)
        avancement = {
            "projet_pct": round(100 * (past + prouvees) / total_feuilles) if total_feuilles else None,
            "missions_pct": round(100 * prouvees / total_feuilles) if total_feuilles else None,
            "prouvees": prouvees, "historiques": past, "acceptees": acceptees, "sans_essai_reel": sum(map(method.sans_essai_reel, feuilles)),
            "hors_etapes": sum(i["state"] == "terminé" and i["phase"] != "route" for i in items),
            "ouvertes": total_feuilles - past - prouvees - acceptees, "total": total_feuilles,
            "inconnues": sum(i["state"] == method.INCONNU for i in feuilles), "plus_tard": len(toutes) - len(feuilles),
        }
        steps = [i for i in feuilles if i["state"] != method.PAST]
        en_attente = [i for i in feuilles if i["state"] in ("à tester", "à vérifier", "à intégrer", method.NON_VERIFIABLE)]
        avancement["a_tester"] = len(en_attente)
        from collections import Counter
        avancement["par_etat"] = dict(Counter(i["state"] for i in feuilles))
        # Historical/import contract stays intact. The UI uses a single
        # effective classification for both counters and filters.
        etats_visibles = Counter(method.pilotage_etat(i) for i in feuilles)
        hist_visibles = etats_visibles[method.PAST]
        presentation = {**avancement, "historiques": hist_visibles,
                        "ouvertes": total_feuilles - hist_visibles - prouvees - acceptees,
                        "a_tester": sum(etats_visibles[n] for n in ("à tester", "à vérifier", "à intégrer", method.NON_VERIFIABLE)),
                        "par_etat": dict(etats_visibles),
                        "projet_pct": round(100 * (hist_visibles + prouvees) / total_feuilles) if total_feuilles else None}
        prochaine = method.next_step(items)
        last, analysis = (framings[-1] if framings else None), ""
        if last is not None and last["decision"] == "rejected":
            last = next((f for f in reversed(framings) if f["decision"] is None), last)
        if last is not None:
            author = self.runs.author(last["id"])
            when = datetime.fromisoformat(last["created_at"]).replace(tzinfo=timezone.utc).astimezone()
            analysis = (f"Dernier cadrage le {when:%d/%m/%Y à %H:%M}"
                        + (f" par {self.agent_label(author['agent'])}" if author else ""))
            lu = (self._lire_manifeste(project_id) or {}).get("cadrage")
            lecture = next((f for f in framings if f["id"] == lu), None)
            if lecture is not None and lecture is not last:
                lue = datetime.fromisoformat(lecture["created_at"]).replace(tzinfo=timezone.utc).astimezone()
                analysis += f", documents relus le {lue:%d/%m/%Y}"
        waiting = last is not None and last["decision"] is None
        proposed = last["payload"].get("method") or [] if waiting else []
        changes = 0
        if root and items:
            if reread or (project_id, root) not in self._changes:
                self._changes[project_id, root] = self._documents_changes(project_id, root)
            changes = self._changes[project_id, root]
        listing = listing or (self._listing(root) if root else None)
        lecture = None if reference.get("registre_indisponible") else root
        couvert, ecarts, registre = self._suivi_g3(project_id, lecture, items, runs, framings, listing, reread)
        # Présence d'une livraison : True, False ou None (non vérifiable, dit par une marque explicite).
        present = {r["id"]: self._dans_le_projet(r) for r in runs if r["state"] == "delivered"}
        situations = {r["id"]: self._etat(r) for r in runs if r["state"] in method.ACTIVE}
        nodes = method.outline(items, [{**r, "message": self.message(r), "echecs": self._echecs(r) if r["tests"] else None,
                                        "integre": r["state"] == "cancelled" and bool(self.engine.integrated(r["id"])),
                                        "dans_projet": present.get(r["id"]) is True,
                                        method.PRESENCE_NON_VERIFIABLE: r["id"] in present and present[r["id"]] is None,
                                        **dict(zip(("etat", "sens"), situations.get(r["id"], (None, None))))} for r in runs], self._proven, framings, lot_title,
                                        lambda run: self.overview(run["id"])["progress"],
                                        found, proposed, couvert, issue=issue)
        par_id, file = {}, list(nodes)
        while file:
            node = file.pop()
            par_id[node["id"]] = node
            file += node["children"]
        # Données de pilotage dérivées des mêmes feuilles, sans deuxième référentiel.
        # Les nœuds parents, les missions et les phases ne sont pas recomptés.
        for item in toutes:
            if node := par_id.get(item["id"]):
                node["pilotage"] = {"etat": method.pilotage_etat(item), "version_courante": item["id"] not in tard}
        objectifs = {f["id"]: f["payload"].get("objective") for f in framings}
        for run in runs:
            mission = par_id.get(run["id"])
            if mission is None:
                continue
            objectif = objectifs.get(run["framing_id"])
            mission["objectif"] = objectif if isinstance(objectif, str) and objectif.strip() else run["title"]
            if (run["state"] in ("suspended", "attention", "queued", "cancelled")
                    and mission["lines"][0] == ("Résultat", run["message"])):
                motif = "Motif de l’arrêt" if run["state"] == "cancelled" else "Motif de l’attente"
                mission["lines"][0] = (motif, run["message"] or "Motif non enregistré.")
        for ecart in ecarts:   # dit aussi sur l'élément concerné
            if ecart["element"] in par_id:
                par_id[ecart["element"]]["lines"].insert(1, ("À consolider", ecart["detail"]))
                ecart["titre"] = par_id[ecart["element"]]["label"]
        manquent = sum(c["non_lus"] for c in (couvert or {}).values())
        a_classer = sum(c.get("a_classer", 0) for c in (couvert or {}).values())
        couverture = self.etat_couverture(couvert, manquent)
        suivi, indisponibles = None, None
        if couvert is not None:
            suivi = {cle: t for c in couvert.values() for cle, t in c.get("traces", {}).items()}
            indisponibles = next(iter(couvert.values()), {}).get("sources_indisponibles", [])
            # Un ancien énoncé peut avoir disparu d'un document toujours lisible.
            if any(e["genre"] == "exigence" and e["cle"] not in suivi for e in registre["ecarts"]):
                couverture = "incomplete"
        fiches = self._exigences_structure(registre, suivi, par_id)
        avancement["couverture"] = couverture
        avancement["pct_affiche"] = self.pourcentage_affiche(avancement["projet_pct"], couverture)
        presentation["couverture"] = couverture
        presentation["pct_affiche"] = self.pourcentage_affiche(presentation["projet_pct"], couverture)
        avancement["presentation"] = presentation
        constats = []
        for run in sorted(runs, key=lambda r: r["created_at"], reverse=True):
            if run["state"] != "delivered" or not self.analyse_seule(run):
                continue
            analyses = self.resultats_analyse(run)
            if analyses:
                constats.append({"id": run["id"], "titre": self.titre(run),
                                 "texte": self.extrait_analyse(analyses[0]["texte"], 500)})
            if len(constats) == 3:
                break
        return {"nodes": nodes, "analyses_recentes": constats, "ecarts_mission": self.ecarts_mission, "manquent": manquent, "a_classer": a_classer, "couverture": couverture,
                "exigences": fiches, "mission_presence": present, "mission_situations": situations,
                "suivi_exigences": suivi, "sources_indisponibles": indisponibles, "ecarts_exigences": registre,
                "done": prouvees, "total": len(steps), "past": past,
                "avancement": avancement,
                "found": any((found or {}).values()), "proposed": len(proposed),
                "vision": next((method.short(method.separer(i["text"])[0], 240) for i in items if i["phase"] == "vision" and i["state"] != "retiré"), ""),
                "vision_full": next((method.sources_de(i["text"])[0].split(" Raison : ")[0] for i in items if i["phase"] == "vision" and i["state"] != "retiré"), ""),
                "next": method.nommer(prochaine["text"], 100) if prochaine else "",
                "next_id": prochaine["id"] if prochaine else None,
                "next_state": par_id[prochaine["id"]]["state"] if prochaine and prochaine["id"] in par_id else "",
                "analysis": analysis, "empty": not items,
                "incoherences": ecarts, "changes": changes, "waiting": waiting,
                "perimees": sum(bool(i.get("relu")) and not i["relu"]["etat"] for i in items)}

    # --------------------------------------------------- nettoyage local

    @property
    def quarantine(self):
        from cleanup import Quarantine

        return Quarantine(self.data_dir / "quarantaine")

    def scan_local(self, root: str, *, operation: bool = False) -> list[dict]:
        from cleanup import scan

        return scan(root, operation=operation)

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
        return self._tools(project_id, root)

    def _tools(self, project_id: str, root: str, every: bool = False) -> list[dict]:
        """Outils avec quatre faits distincts : pertinence ici, décision, installation, disponibilité réelle."""
        import toolbox

        catalogue, technologies = self.catalogue(), self.technologies(root)
        texts, tried, decided = toolbox.named_in(root), self._read("evaluations-outils.json"), self._read("decisions-outils.json")
        rows, runs = toolbox.offers(catalogue, project_id, root, technologies, every), self._outils_lances(project_id)
        for row in rows:
            study = tried.get(f"{project_id}:{row['url']}")
            row["missions"] = runs.get(row["nom"])
            row["pertinence"], row["analyse"] = toolbox.fit(row, technologies, texts, (study or {}).get("essai"), row["missions"], root)
            row["evaluation"] = study if every else None
            row["automatique"] = row["url"] == toolbox.ACTIONS
            if row["automatique"] and every:      # relu à chaque ouverture : jamais une conclusion d'hier
                row["evaluation"] = {"at": time.time(), "essai": None, "criteres": {}, "texte": {
                    toolbox.USED: "Rien à faire : il sert déjà.", toolbox.USELESS: "Rien à faire : il n'apporterait rien à ce projet aujourd'hui.",
                    toolbox.FIT: "Rien d'obligatoire : c'est un complément, à ajouter seulement si vous le souhaitez."}.get(
                        row["pertinence"], "Le projet n'a pas pu être lu.") + "\nConclusion tirée des fichiers du projet, sans mission ni IA."}
            if every:
                row["veille"] = self.watched(catalogue).get(row["id"], {})
                row["installable"] = toolbox.INSTALLERS.get(row["url"])
                before, now = decided.get(f"{project_id}:{row['url']}") or decided.get(row["url"]) or {}, self._context(row, technologies)
                row["change"] = [f"{name} : {before['contexte'][name]} → {value}" for name, value in now.items()
                                 if value and before.get("projet") == project_id
                                 and before["contexte"].get(name) not in (None, value)]
        return rows

    def _outils_lances(self, project_id: str) -> dict:
        """Outils réellement lancés par les missions de ce projet : seule preuve d'une exploitation effective."""
        from orchestrator import verification_finished

        found: dict[str, dict] = {}
        for run in self.runs.runs(project_id):
            for name in {r["tool"] for r in (run["tests"] or {}).get("results", []) if r.get("tool") and verification_finished(r)}:
                seen = found.setdefault(name, {"missions": 0, "at": run["finished_at"] or run["created_at"]})
                seen["missions"] += 1
        return found

    @staticmethod
    def _context(row: dict, technologies) -> dict:
        """Ce qui peut justifier de revoir une décision, jamais de la contourner."""
        seen = row.get("veille") or {}
        return {"langages": ", ".join(sorted(technologies)), "version publiée": seen.get("version_observee"),
                "licence": seen.get("licence")}

    # ---- veille : ce que l'on apprend, sans rien installer ni mettre à jour
    WATCH_EVERY_S = 7 * 86400

    @staticmethod
    def watched(catalogue) -> dict:
        """Dernier relevé réussi de chaque outil : une lecture refusée n'efface pas la précédente."""
        return {i: {**o["mesures"], "date": report["date"]} for report in catalogue.collectes()
                for i, o in json.loads(report["resume"])["outils"].items() if o.get("mesures")}

    def watch_due(self) -> bool:
        from datetime import datetime, timezone

        last = max((seen["date"] for seen in self.watched(self.catalogue()).values()), default=None)
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() if last else None
        return time.time() - self._watch_tried > 3600 and (age is None or age > self.WATCH_EVERY_S)

    def watch_tools(self, client=None) -> dict:
        """Lecture publique et bornée : versions, licences, activité et avis de sécurité du catalogue."""
        from veille import ClientGitHub, collecter

        self._watch_tried = time.time()
        catalogue = self.catalogue()
        return collecter(catalogue, client or ClientGitHub(catalogue, max_requetes=30))

    # ---- évaluer, installer, intégrer : le coordinateur justifie, l'utilisateur décide
    def tool_choices(self, project_id: str, root: str) -> list[dict]:
        found = (self.last_search(project_id) or {}).get("candidats", [])
        new = [{"nom": c["nom"], "url": c["url"], "usage": c["usage"], "decision_utilisateur": "candidat", "present": False,
                "utilisable": False, "pertinence": "à évaluer", "analyse": "Trouvé par la recherche. Son intérêt reste à établir.",
                "veille": c.get("mesures") or {}, "licence": None, "couts": None, "raison": None, "installable": None, "change": [],
                "version_installee": None, "nouveau": True, "compatible_windows": None,
                "evaluation": self._read("evaluations-outils.json").get(f"{project_id}:{c['url']}")} for c in found]
        known = self._tools(project_id, root, every=True)
        from catalogue import url_canonique
        urls = {url_canonique(row["url"]) for row in known}
        unique = []
        for row in new:
            canonique = url_canonique(row["url"])
            if canonique not in urls:
                unique.append(row)
                urls.add(canonique)
        return unique + known

    def evaluate_tool(self, project_id: str, root: str, url: str, client=None) -> dict:
        """Analyse d'un outil pour ce projet : faits publics, faits locaux, essai sur une copie. Aucune IA."""
        import toolbox
        from veille import ClientGitHub, QuotaEpuise, _mesures_depot, depot_a_lire

        tool = next(t for t in self.tool_choices(project_id, root) if t["url"] == url)
        if tool["decision_utilisateur"] == "rejete":
            raise ValueError("Outil refusé pour ce projet ; reconsidérez d’abord la décision.")
        catalogue, repo, notes, unread = self.catalogue(), depot_a_lire(url), {}, ""
        if repo:
            try:
                measures, errors, _, alerts = _mesures_depot(client or ClientGitHub(catalogue, max_requetes=3), *repo)
                notes = toolbox.assess(measures, alerts, errors) if measures else {}
            except QuotaEpuise:
                pass
            unread = "" if notes else "\nLicence, activité et sécurité non lues : GitHub ne répond pas ou sa limite gratuite est atteinte. À relancer plus tard."
        argv, trial = toolbox.trial_command(url, root), None
        if argv:
            self._essai.clear()
            self.refresh_history(root)
            from orchestrator import verification_finished, _outcome
            rows = self.engine.measure(root, [argv], self._essai).get("results")
            done = rows[0] if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) else {}
            output = str(done.get("output") or "")
            exact = done.get("argv") == argv and verification_finished(done)
            count = (0 if done["status"] == "passed" else toolbox.findings(url, output)) if exact else None
            if exact and done["status"] == "failed" and count == 0:
                count = None   # a failed command with zero reported findings is not a clean check
            reason = _outcome(done) if done.get("status") else "aucun résultat enregistré"
            if not exact and reason in ("réussi", "échec"):
                reason = "résultat contradictoire ou commande non concordante"
            trial = {"status": done.get("status", "unknown"), "duration_s": done.get("duration_s") or 0,
                     "findings": count, "proof": exact and count is not None,
                     "natures": toolbox.kinds(url, output)[:4] if count is not None else [],
                     "extrait": output[-1500:], "raison": reason}
            if not tool.get("version_installee") and (got := self._version(url, root)):
                catalogue.modifier(tool["id"], version_installee=got)
        technologies = self.technologies(root)
        fit, why = toolbox.fit(tool, technologies, toolbox.named_in(root), trial, tool.get("missions"), root)
        if toolbox.trial_established(trial):
            shown = (f"Démontré par un essai sur une copie du projet : {trial['findings']} point(s) signalé(s), à vérifier, en {trial['duration_s']:.0f} s."
                     + ("" if trial["findings"] else " Son intérêt serait surtout préventif.")
                     + ("\nDétail : " + " ; ".join(f"{n} × {words}" for n, _, words in trial["natures"]) + "." if trial["natures"] else ""))
        elif trial:
            shown = "L'essai n'a pas établi de résultat exploitable : rien n'est démontré. " + trial.get("raison", "") + "."
        else:
            shown = ("Rien n'est encore démontré : " + ("l'outil doit d'abord être installé pour être essayé." if tool["installable"]
                                                        else "aucun essai automatique n'est possible ici (voir ci-dessous)."))
        grave = sum(n for n, code, _ in (trial or {}).get("natures", ()) if code.startswith(toolbox.SERIOUS))
        essaye = (f"Je le recommande, et {trial['findings']} secret(s) possible(s) sont à vérifier en premier : un vrai mot de passe ou une vraie clé devrait être remplacé."
                  if trial and trial["findings"] and url == toolbox.GITLEAKS else f"Je le recommande : {grave} point(s) signalé(s) seraient de vraies pannes s'ils se confirment." if grave else
                  "Je le recommande pour contrôler les prochaines modifications ; rien de grave n'a été trouvé aujourd'hui." if trial and trial["findings"] else
                  "Il peut convenir ; son bénéfice reste à démontrer." if not trial or trial["findings"] is None else "Il peut être autorisé, sans urgence.")
        advice = {toolbox.USED: "Rien à faire : il sert déjà.", toolbox.USELESS: "Je ne le recommande pas pour ce projet.",
                  toolbox.STUDY: "Je ne recommande pas de l'adopter sans une étude dans une mission."}.get(fit, essaye)
        marks = toolbox.guide(tool, trial, notes, root)
        follow = "\n".join(filter(None, (f"Pas d'essai : {marks['impossibilite']}" if marks["impossibilite"] else "", marks["conseil"] or "")))
        study = {"at": time.time(), "pertinence": fit, "essai": trial, "criteres": notes, "langages": sorted(technologies),
                 "reperes": marks,
                 "texte": f"{advice}\nBénéfice attendu : {why}\n{shown}{unread}" + (f"\n{follow}" if follow else "")}
        if not tool.get("nouveau"):
            for name, value in notes.items():
                catalogue.evaluer(tool["id"], name, value["note"], value["justification"])
        self._save("evaluations-outils.json", f"{project_id}:{url}", study)
        return study

    @staticmethod
    def _version(url: str, root: str) -> str | None:
        """Version d'un outil installé par son propre installateur ; illisible, elle reste inconnue."""
        import toolbox

        try:
            return toolbox.version(url, root)
        except (RuntimeError, OSError, subprocess.SubprocessError):
            return None

    @staticmethod
    def tool_there(root: str, url: str) -> bool:
        """L'outil est-il arrivé sur ce PC ? Lecture immédiate, sans rien lancer."""
        import toolbox

        return toolbox.command(url, root) is not None

    def a_essayer(self, tools: list[dict]) -> dict | None:
        """Un outil présent, utile ici et jamais essayé : l'essai, gratuit et sur une copie, n'a pas à être demandé. Une mission en cours passe avant."""
        import toolbox

        if any(self.executing(run_id) for run_id in list(self._active)):
            return None
        return next((t for t in tools if t["present"] and t["installable"] and not t["evaluation"]
                     and t["decision_utilisateur"] != "rejete" and t["pertinence"] in (toolbox.READY, toolbox.FIT)), None)

    def install_tool(self, root: str, url: str, *, project_id: str | None = None) -> str | None:
        """Après l'accord de l'utilisateur : installe à part du projet, puis vérifie que l'outil répond."""
        import toolbox

        if any(t["url_canonique"] == url and t["statut"] == "rejete" for t in self.catalogue().decisions(project_id)):
            raise ValueError("Outil refusé ; reconsidérez d’abord la décision.")
        kind, what = toolbox.INSTALLERS[url]
        if kind == "winget":
            self._visible(what)
            return None
        got, catalogue = toolbox.install(url, root), self.catalogue()
        catalogue.modifier(catalogue.outil_par_url(url)["id"], version_installee=got)
        return got

    @staticmethod
    def integration_request(tool: dict) -> str:
        import toolbox
        study = tool.get("evaluation") or {}
        trial = study.get("essai")
        evidence = study.get("texte", "") if not trial or toolbox.trial_established(trial) else "Essai antérieur non concluant ou non vérifié : établir son utilité."
        return (f"Intégrer {tool['nom']} au projet ({tool['url']}). Vérifie d'abord qu'il est utile ici et compatible avec "
                "l'architecture, compare-le à ce qui existe déjà, puis propose la plus petite intégration, réversible et testée. "
                "N'installe rien et n'ajoute aucune dépendance sans mon accord."
                + (f"\n\nÉvaluation déjà faite :\n{evidence}" if study else ""))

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

    def decide_tool(self, project_id: str, url: str, decision: str, reason: str = "", root: str = "", *, global_scope: bool = False) -> None:
        """Décision locale par défaut ; l'interface confirme séparément une décision globale."""
        if decision not in ("candidat", "valide", "rejete"):
            raise ValueError("Décision inconnue.")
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
        words = {"valide": "Autorisé", "rejete": "Refusé", "candidat": "À reconsidérer"}[decision] + " par l'utilisateur"
        if global_scope:
            catalogue.modifier(tool["id"], statut=decision, justification=reason.strip() or words)
            catalogue.associer(tool["id"], project_id)
        else:
            catalogue.decider_projet(tool["id"], project_id, decision, reason.strip() or words)
        technologies = self.technologies(root) if root else ()
        key = url if global_scope else f"{project_id}:{url}"
        self._save("decisions-outils.json", key, {"projet": project_id, "decision": decision, "at": time.time(), "contexte":
                   self._context({"veille": self.watched(catalogue).get(tool["id"])}, technologies) if root else {}})
        if found is not None:
            report["candidats"].remove(found)
            self._save("recherches.json", project_id, report)

    # ------------------------------------------------- reprise automatique

    def set_auto_resume(self, run_id: str, enabled: bool) -> None:
        self.runs.update_run(run_id, auto_resume=int(enabled),
                             **({} if enabled else {"resume_at": None}))

    def each_minute(self) -> tuple[list[str], ScheduledControl | None, list[str]]:
        """Travail de fond : (missions reprises, contrôle à lancer, problèmes). L'échec d'une tâche n'arrête pas les autres."""
        import telemetrie

        def watch() -> None:   # une fois par semaine : versions, licences et sécurité des outils connus
            if self.watch_due():
                self.watch_tools()

        found, problems = [], []
        # Un rapport local est écrit si une mission s'est arrêtée anormalement.
        for task in (self.resume_due, self.control_due, self.enchainer, lambda: telemetrie.review(self.data_dir), watch, self.sauver_bases):
            try:
                found.append(task())
            except Exception as exc:
                found.append(None)
                problems.append(str(exc) or type(exc).__name__)
                telemetrie.note("fond", erreur=type(exc).__name__, motif=telemetrie.clean(exc))
        return found[0] or [], found[1], problems

    def resume_due(self, now: float | None = None) -> list[str]:
        """Reprend les missions dont le forfait est revenu, jamais avec des crédits payants."""
        from agents import ADVANCED
        from orchestrator import CLOSED, next_try
        from run_store import RECOVERED_CLOSED_MESSAGE

        now = now if now is not None else time.time()
        if not self._balaye:
            import mxc

            self._balaye = True
            mxc.sweep()
            self.engine.sweep()
        resumed = []
        if any(run["state"] == "running" and run["id"] in self._active and not self.executing(run["id"])
               for run in self.runs.runs(states=("running",))):
            for run_id in self.runs.recover():
                # Une seule relance : un vrai défaut se reproduirait et doit alors être montré.
                again = not self.runs.run(run_id)["resumes"]
                self.runs.update_run(run_id, message="Le travail s'est arrêté sans prévenir.",
                                     resume_at=now if again else None)
        # Avec ou sans reprise automatique : un travail déjà dans le projet n'est jamais repris, et sa clôture libère la file.
        for run in self.runs.runs(states=("suspended", "attention")):
            if not self.executing(run["id"]):
                try:
                    self.engine.settle(run["id"])
                except (ValueError, RuntimeError, OSError):
                    continue      # occupée ou illisible : revue au prochain passage
        for run in self.runs.runs(states=("queued",)):
            if not (run["tools"] or {}).get("apres") or self.executing(run["id"]):
                continue
            try:
                if self.engine.held_by(run) is not None:     # la règle du moteur, la même qu'Orchestrator.execute
                    continue
            except ValueError:
                continue      # précédente illisible : rien ne démarre sur une supposition
            self.start(run["id"], alone=True)
            resumed.append(run["id"])
        for run in self.runs.runs(states=("suspended",)):
            if run["state"] != "suspended" or not run["auto_resume"] or self.executing(run["id"]):
                continue
            # A recovered OS lock proves the former process is gone. Resume
            # this already-approved run once, at its own persisted checkpoint.
            # Do not require an advanced agent before knowing the next step:
            # it may be local testing or delivery. execute() still enforces
            # the original provider, competence, cost and protection gates.
            if (run.get("message") == RECOVERED_CLOSED_MESSAGE and not run.get("resumes")
                    and not run.get("resume_at")):
                self.runs.update_run(run["id"], resumes=1, resumed_at=now, resume_at=None,
                                     message="Reprise automatique après redémarrage.")
                self.runs.event(run["id"], "Reprise automatique après redémarrage, au dernier point enregistré.")
                self.start(run["id"], alone=True)
                resumed.append(run["id"])
                continue
            need, due = run["waiting"], run["resume_at"] and run["resume_at"] <= now
            rouverte = due and run["message"] in (CLOSED, RECOVERED_CLOSED_MESSAGE)      # aucune IA n'a manqué : le moteur choisit, comme au départ
            if need and not rouverte and self._arret_cout(run):
                if run.get("spent") and run.get("spent_unknown"):
                    amount = f"{run['spent']:.12g}".replace(".", ",")
                    raison = f"dépense mesurée de {amount} € et part de coût non vérifiable"
                else:
                    raison = "dépense constatée" if run.get("spent") else "coût de la mission non vérifiable"
                message = f"Reprise automatique arrêtée : {raison}. Votre accord est nécessaire."
                self.runs.update_run(run["id"], auto_resume=0, resume_at=None, message=message)
                self.runs.event(run["id"], message)
                continue
            if rouverte:
                pass
            elif not due:
                # Une autre IA autorisée et assez compétente peut revenir avant l'heure prévue, ou sans heure connue.
                if not need or now < (next_try(run) or float("inf")):
                    continue
                if now - self._relues.get(run["id"], 0) >= self.REVOIR_S:      # un forfait a pu revenir plus tôt qu'annoncé
                    self._relues[run["id"]] = now
                    self.pool.relire(sure=True, **need)
                if self.pool.select(**need) is None:
                    continue
            else:
                # Une IA trop limitée pour la mission ne justifie pas de la relancer.
                need = need or {"level": ADVANCED}
                for agent in self.pool.eligible(**need):
                    self.pool.status(agent.id, refresh=True)
            if due and not rouverte and self.pool.select(**need) is None:
                reset = self.pool.next_reset(**need)     # Même niveau et mêmes autorisations que la mission en attente.
                self.runs.update_run(run["id"], resume_at=reset + 60 if reset and reset > now else None)
                if not reset or reset <= now:
                    self.runs.event(run["id"], "Aucune IA disponible pour l'instant. La mission repartira dès qu'une IA "
                                    "autorisée et assez compétente le sera." if run["waiting"] else
                                    "Aucune IA disponible : la reprise vous revient.")
                continue
            self.runs.update_run(run["id"], resumes=run["resumes"] + 1, resumed_at=now)
            self.runs.event(run["id"], "Application rouverte : la mission reprend seule, le travail terminé est conservé." if rouverte
                            else "Agent de nouveau disponible : reprise automatique.")
            self.start(run["id"], alone=True)
            resumed.append(run["id"])
        return resumed

    # ---- contrôle indépendant remis au retour d'un forfait, seulement si l'utilisateur l'a demandé
    MAX_CONTROLES = 3
    REVOIR_S = 900.0   # entre deux recherches d'une IA libérée plus tôt que prévu

    def control_offer(self, run_id: str, *, allowed=None) -> tuple[str, float] | None:
        """(IA, heure) du premier contrôle indépendant possible plus tard, sinon None."""
        found = self.engine.next_independent(run_id, **({"allowed": allowed} if allowed is not None else {}))
        return (found[0].label, found[1]) if found else None

    def _relire_autres(self, now: float) -> None:
        """Redemande l'état des IA compétentes, sauf celles dont le retour est daté : aucune analyse n'est lancée."""
        from agents import ADVANCED

        for agent in self.pool.eligible(level=ADVANCED):
            known = self.pool.status(agent.id)
            if not known.ready and not (known.state == "quota" and (known.reset_at or 0) > now):
                self.pool.status(agent.id, refresh=True)

    def controle_possible(self, run_id: str) -> tuple[list, str, tuple | None]:
        """(IA prêtes, raison sinon, premier retour daté), relu à l'instant."""
        self._relire_autres(time.time())
        return *self.engine.independent(run_id), self.control_offer(run_id)

    def etat_controle(self, run_id: str) -> str:
        """Où en est le contrôle indépendant, en une phrase ; vide s'il est fait."""
        run = self.runs.run(run_id)
        if self.advanced_review(run_id, run=run):
            return ""
        grant = self._auto_control_grant(run)
        if grant and grant["state"] in ("pending", "blocked", "failed", "revoked"):
            return grant.get("message") or "Contrôle approfondi automatique autorisé, à la livraison."
        plan = self._read(self._CONTROL_FILE).get(run_id)
        allowed = self._auto_allowed(plan)
        filt = {"allowed": allowed} if allowed is not None else {}
        at, offer = self.planned_control(run_id), self.control_offer(run_id, **filt)
        dit = lambda t: f"le {time.strftime('%d/%m à %H:%M', time.localtime(t))}"
        if at:
            pret, raison = self.engine.independent(run_id, **filt)
            if not pret and not offer:     # l'heure seule laisserait croire qu'il partira
                return f"Contrôle approfondi programmé {dit(at)}, mais aucune IA ne peut le faire pour l'instant : il attendra. {raison}"
            return (f"Contrôle approfondi programmé {dit(at)}" + (f", par {offer[0]}" if offer else "")
                    + ". Il part plus tôt si une autre IA autorisée et assez compétente se libère. AI Coordinator doit être ouvert.")
        ready = self.engine.independent(run_id, **filt)[0]
        return ("Contrôle approfondi non programmé. " + (f"{ready[0].label} peut le faire maintenant." if ready else
                f"{offer[0]} sera disponible {dit(offer[1])}." if offer else "Aucune autre IA autorisée et assez compétente n'a de retour connu."))

    def mise_en_garde(self, run: dict) -> str:
        """À lire avant d'accepter un résultat que personne d'autre n'a contrôlé en entier ; vide sinon."""
        review = run["review"] or {}
        from orchestrator import advanced_independent_review, bounded_control_reserves
        if advanced_independent_review(review) or run["head_sha"] == run["base_sha"]:
            return ""
        if reservations := bounded_control_reserves(review):
            return "\n\nAttention : " + " ".join(reservations)
        ready = self.engine.independent(run["id"])[0]
        return ("\n\nAttention : le contrôle n'est pas indépendant, une IA a relu son propre travail."
                + (f" {ready[0].label} peut la relire maintenant : « Approfondir le contrôle »." if ready else ""))

    _CONTROL_FILE = "controles-prevus.json"

    @staticmethod
    def _auto_control_grant(run):
        grant = (run.get("tools") or {}).get("controle_auto")
        if (not isinstance(grant, dict) or not isinstance(grant.get("id"), str) or not grant["id"]
                or not isinstance(grant.get("origine"), str) or not grant["origine"]
                or grant.get("projet") != run.get("project_id")
                or grant.get("scope") not in ("mission", "objective")
                or not isinstance(grant.get("agents"), list)
                or any(not isinstance(a, str) or not a for a in grant["agents"])
                or len(set(grant["agents"])) != len(grant["agents"])
                or grant.get("state") not in ("pending", "planned", "completed", "skipped", "blocked", "failed", "revoked")):
            return None
        return grant

    def auto_control_state(self, run) -> str:
        grant = self._auto_control_grant(run)
        return grant["state"] if grant else ""

    def _set_auto_control(self, run_id, grant_id, state, message, *, head=None) -> bool:
        changed = []
        def change(tools):
            current = tools.get("controle_auto")
            if (not isinstance(current, dict) or current.get("id") != grant_id
                    or current.get("state") not in ("pending", "planned")):
                return tools
            changed.append(True)
            fields = {"state": state, "message": message}
            if head is not None:
                fields["head"] = head
            return tools | {"controle_auto": {**current, **fields}}
        self.runs.update_run(run_id, outils=change)
        if changed:
            self.runs.event(run_id, message)
        return bool(changed)

    def revoke_auto_control(self, run_id, *, objective_only=False) -> None:
        with self._accord_lock:
            grant = self._auto_control_grant(self.runs.run(run_id))
            if not grant or (objective_only and grant["scope"] != "objective"):
                return
            if grant["state"] in ("completed", "skipped"):
                # The review may have finished while the confirmation dialog was open.
                # Keep its proof, but never transmit an explicitly withdrawn agreement.
                changed = []
                def withdraw(tools):
                    current = tools.get("controle_auto")
                    if (not isinstance(current, dict) or current.get("id") != grant["id"]
                            or current.get("retire")):
                        return tools
                    changed.append(True)
                    return tools | {"controle_auto": {**current, "retire": True}}
                self.runs.update_run(run_id, outils=withdraw)
                if changed:
                    self.runs.event(run_id, "Accord automatique retiré après contrôle : aucune transmission aux suites.")
                return
            if self._set_auto_control(run_id, grant["id"], "revoked",
                                      "Accord de contrôle approfondi automatique retiré."):
                plan = self._read(self._CONTROL_FILE).get(run_id)
                if isinstance(plan, dict) and plan.get("auto") == grant["id"]:
                    self._save(self._CONTROL_FILE, run_id, None)

    def _auto_result_gate(self, run_id, run):
        """The automatic permission never covers an integrated or now blocked result."""
        if run["head_sha"] == run["base_sha"] or self.engine.integrated(run_id):
            return "skipped", "Contrôle automatique inutile : aucun nouveau résultat à relire."
        if run.get("spent_unknown"):
            return "blocked", "Contrôle automatique non lancé : coût de la mission non vérifiable."
        if run.get("spent") or not run["head_sha"] or self.engine.reserves(run)[1]:
            return "blocked", "Contrôle automatique non lancé : preuve bloquante ou coût constaté."
        return None

    def _plan_auto_controls(self, now):
        """One automatic ticket per delivered result; a lost ticket fails closed."""
        for seen in self.runs.runs(states=("delivered",)):
            grant = self._auto_control_grant(seen)
            if not grant or grant["state"] not in ("pending", "planned"):
                continue
            run_id = seen["id"]
            with self._accord_lock:
                run = self.runs.run(run_id)
                current = self._auto_control_grant(run)
                if current != grant or run["state"] != "delivered":
                    continue
                plan = self._read(self._CONTROL_FILE).get(run_id)
                if self.advanced_review(run_id, run=run):
                    self._set_auto_control(run_id, grant["id"], "completed",
                                           "Contrôle approfondi déjà prouvé : aucun nouvel appel.")
                    if isinstance(plan, dict) and plan.get("auto") == grant["id"]:
                        self._save(self._CONTROL_FILE, run_id, None)
                    continue
                if grant["state"] == "planned":
                    if not isinstance(plan, dict) or plan.get("auto") != grant["id"]:
                        self._set_auto_control(run_id, grant["id"], "failed",
                                               "Ticket automatique absent : aucun nouveau contrôle sans accord.")
                    elif gate := self._auto_result_gate(run_id, run):
                        self._auto_plan_result(run_id, plan, *gate)
                        self._replace_control(run_id, plan, None)
                    continue
                if plan is not None:
                    # A manual agreement is never replaced by an automatic one.
                    self._set_auto_control(run_id, grant["id"], "revoked",
                                           "Le contrôle explicite remplace le contrôle automatique.")
                    continue
                if gate := self._auto_result_gate(run_id, run):
                    self._set_auto_control(run_id, grant["id"], *gate)
                    continue
                if not grant["agents"]:
                    self._set_auto_control(run_id, grant["id"], "blocked",
                                           "Contrôle automatique non lancé : aucune IA autorisée.")
                    continue
                # Both the grant state and the ticket must match before a provider can be asked.
                if self._set_auto_control(run_id, grant["id"], "planned",
                                          "Contrôle approfondi automatique programmé, sans frais supplémentaires établis.",
                                          head=run["head_sha"]):
                    self._save(self._CONTROL_FILE, run_id, {"at": now, "essais": 0, "head": run["head_sha"],
                            "projet": run["project_id"], "accord": uuid4().hex,
                            "auto": grant["id"], "agents": list(grant["agents"])})

    def _auto_plan_result(self, run_id, plan, state, message):
        if isinstance(plan, dict) and plan.get("auto"):
            self._set_auto_control(run_id, plan["auto"], state, message)

    @staticmethod
    def _auto_allowed(plan):
        if not isinstance(plan, dict) or not plan.get("auto"):
            return None
        agents = plan.get("agents")
        return tuple(agents) if isinstance(agents, list) and all(isinstance(a, str) and a for a in agents) else ()

    def advanced_review(self, run_id, *, run=None) -> bool:
        from orchestrator import advanced_review_for, advanced_independent_review
        run = self.runs.run(run_id) if run is None else run
        return bool(advanced_independent_review(run.get("review")) and advanced_review_for(run, self.runs.steps(run_id)))

    def _control_matches(self, run_id, run, plan) -> bool:
        if isinstance(plan, dict) and plan.get("auto"):
            grant = self._auto_control_grant(run) if run else None
            if (not grant or grant["id"] != plan["auto"] or grant["state"] != "planned"
                    or grant.get("head") != plan.get("head") or grant["agents"] != plan.get("agents")):
                return False
        return bool(run and isinstance(plan, dict) and isinstance(plan.get("accord"), str) and plan["accord"]
                    and plan.get("head") and plan.get("projet") and type(plan.get("essais")) is int
                    and plan["essais"] >= 0 and plan.get("projet") == run.get("project_id")
                    and plan["head"] == run.get("head_sha") and run["state"] == "delivered"
                    and run["head_sha"] != run.get("base_sha") and not self.advanced_review(run_id, run=run))

    def plan_control(self, run_id: str, at: float | None, tries: int = 0, *, expected_head=None) -> None:
        """Accord explicite pour une seule relecture de cette révision, ou retrait."""
        with self._accord_lock:
            if not at:
                self.revoke_auto_control(run_id)
                self._save(self._CONTROL_FILE, run_id, None)
                return
            run = self.runs.run(run_id)
            plan = {"at": at, "essais": tries, "head": run.get("head_sha"),
                    "projet": run.get("project_id"), "accord": uuid4().hex}
            if (expected_head is not None and expected_head != plan["head"]) or not self._control_matches(run_id, run, plan):
                raise ValueError("Ce résultat ne peut plus être contrôlé sur cet accord.")
            self.revoke_auto_control(run_id)
            self._save(self._CONTROL_FILE, run_id, plan)

    def planned_control(self, run_id: str) -> float | None:
        plan = self._read(self._CONTROL_FILE).get(run_id)
        if not isinstance(plan, dict) or not plan.get("accord"):
            return None  # Ancien format sans révision : renouveler explicitement l'accord.
        try:
            run = self.runs.run(run_id)
        except (KeyError, ValueError):
            return None
        return plan.get("at") if self._control_matches(run_id, run, plan) else None

    def _replace_control(self, run_id, old, new) -> bool:
        """Ne jamais ressusciter un accord retiré, ni écraser un nouvel accord."""
        with self._accord_lock:
            if self._read(self._CONTROL_FILE).get(run_id) != old:
                return False
            self._save(self._CONTROL_FILE, run_id, new)
            return True

    def cancel_scheduled_control(self, ticket: ScheduledControl) -> None:
        with self._accord_lock:
            plan = self._read(self._CONTROL_FILE).get(ticket.run_id)
            if isinstance(plan, dict) and plan.get("accord") == ticket.agreement:
                self._auto_plan_result(ticket.run_id, plan, "revoked", "Contrôle automatique retiré.")
                self._save(self._CONTROL_FILE, ticket.run_id, None)

    def control_due(self, now: float | None = None) -> ScheduledControl | None:
        """Rend le ticket de l'accord lu, jamais une autorisation de le renouveler."""
        from agents import ADVANCED
        now = now if now is not None else time.time()
        self._plan_auto_controls(now)
        for run_id, plan in self._read(self._CONTROL_FILE).items():
            if not plan:
                continue
            try:
                run = self.runs.run(run_id)
            except (KeyError, ValueError):
                run = None
            if (not self._control_matches(run_id, run, plan)
                    or type(plan.get("at")) not in (int, float) or not 0 < plan["at"] < float("inf")):
                if self._replace_control(run_id, plan, None) and run:
                    if isinstance(plan, dict) and plan.get("auto"):
                        self._auto_plan_result(run_id, plan, "completed" if self.advanced_review(run_id, run=run) else "failed",
                                               "Contrôle automatique clos : accord ou résultat modifié.")
                    elif run["state"] == "delivered" and not self.advanced_review(run_id, run=run):
                        self.runs.event(run_id, "Contrôle programmé retiré : accord ancien ou résultat modifié. "
                                                "Un nouvel accord est nécessaire.")
                continue
            if plan["essais"] >= self.MAX_CONTROLES:
                if self._replace_control(run_id, plan, None):
                    self._auto_plan_result(run_id, plan, "failed", "Contrôle automatique non abouti après trois essais.")
                    self.runs.event(run_id, "Contrôle indépendant interrompu à chaque essai : il n'est plus programmé. "
                                            "Le contrôle précédent reste valable.")
                continue
            allowed = self._auto_allowed(plan)
            filt = {"allowed": allowed} if allowed is not None else {}
            if plan["at"] > now:
                if now - self._revus.get(run_id, 0) < self.REVOIR_S:
                    continue
                self._revus[run_id] = now
                if allowed is None:
                    self._relire_autres(now)
                else:
                    for agent in self.engine._review_candidates(run_id, allowed):
                        self.pool.status(agent.id, refresh=True)
            else:
                agents = self.pool.eligible(level=ADVANCED) if allowed is None else self.engine._review_candidates(run_id, allowed)
                for agent in agents:
                    self.pool.status(agent.id, refresh=True)
            if self.engine.independent(run_id, **filt)[0]:
                return ScheduledControl(run_id, plan["accord"], plan["essais"], plan["at"])
            if plan["at"] <= now:
                later = self.control_offer(run_id, **filt)
                if allowed is not None and not later:
                    if self._replace_control(run_id, plan, None):
                        self._auto_plan_result(run_id, plan, "blocked", "Aucune IA avancée autorisée sans supplément établi : contrôle automatique arrêté.")
                else:
                    self._replace_control(run_id, plan, {**plan, "at": later[1] + 60 if later else now + 3600})
        return None

    def run_control(self, run_id: str, control=None, *, scheduled: ScheduledControl | None = None, expected_head=None) -> bool:
        """Déclenchement manuel explicite ou ticket programmé ; trois essais maximum par accord."""
        attempt = None

        def claim(run):
            nonlocal attempt
            # Appelé sous le verrou du moteur, avant de lire/contacter une IA.
            with self._accord_lock:
                plan = self._read(self._CONTROL_FILE).get(run_id)
                if scheduled is not None:
                    if (scheduled.run_id != run_id or not self._control_matches(run_id, run, plan)
                            or plan["accord"] != scheduled.agreement or plan["essais"] != scheduled.attempts
                            or plan["at"] != scheduled.at or plan["essais"] >= self.MAX_CONTROLES):
                        raise ValueError("Accord de contrôle retiré, périmé ou terminé : aucun contrôle lancé.")
                    if plan.get("auto") and (gate := self._auto_result_gate(run_id, run)):
                        self._auto_plan_result(run_id, plan, *gate)
                        self._replace_control(run_id, plan, None)
                        raise ValueError(gate[1])
                else:
                    if expected_head is not None and expected_head != run.get("head_sha"):
                        raise ValueError("Version changée : aucun contrôle lancé.")
                    # Un clic confirme un contrôle ; il peut reprendre un accord valide qui attend.
                    if ((isinstance(plan, dict) and plan.get("auto"))
                            or not self._control_matches(run_id, run, plan) or plan["essais"] >= self.MAX_CONTROLES):
                        plan = {"head": run.get("head_sha"), "projet": run.get("project_id"),
                                "accord": uuid4().hex, "essais": 0}
                        if not self._control_matches(run_id, run, plan):
                            raise ValueError("Ce résultat ne peut plus être contrôlé.")
                        self.revoke_auto_control(run_id)
                if control is not None and control.event.is_set():
                    raise ValueError("Contrôle arrêté : aucun contrôle lancé.")
                # Une fermeture inattendue conserve le compteur et l'accord exact.
                claimed = {**plan, "at": time.time(), "essais": plan["essais"] + 1}
                self._save(self._CONTROL_FILE, run_id, claimed)
                attempt = claimed
                return self._auto_allowed(claimed)

        try:
            done = self.engine.deepen(run_id, control, guard=claim)
        except ValueError:
            if attempt is not None and self._read(self._CONTROL_FILE).get(run_id) == attempt:
                tries = attempt["essais"]
                stopped = control is not None and control.event.is_set()
                if attempt.get("auto") and not stopped and (gate := self._auto_result_gate(run_id, self.runs.run(run_id))):
                    if self._replace_control(run_id, attempt, None):
                        self._auto_plan_result(run_id, attempt, *gate)
                    raise
                allowed = self._auto_allowed(attempt)
                filt = {"allowed": allowed} if allowed is not None else {}
                later = self.control_offer(run_id, **filt) if not stopped and tries < self.MAX_CONTROLES else None
                retry = not stopped and tries < self.MAX_CONTROLES
                if retry and allowed is not None and not later:
                    retry = bool(self.engine.independent(run_id, **filt)[0])
                at = (later[1] + 60 if later else time.time() + 3600 * 2 ** tries) if retry else None
                if self._replace_control(run_id, attempt, {**attempt, "at": at} if at else None):
                    if not at:
                        self._auto_plan_result(run_id, attempt, "revoked" if stopped else "failed",
                                               "Contrôle automatique arrêté ; le résultat précédent est conservé.")
                    if tries >= self.MAX_CONTROLES:
                        self.runs.event(run_id, f"Contrôle indépendant non abouti après {tries} essais : il n'est plus programmé. "
                                                "Le contrôle précédent reste valable.")
            raise
        if attempt is not None:
            replaced = self._replace_control(run_id, attempt, None)
            if attempt.get("auto"):
                proved = done and self.advanced_review(run_id)
                if replaced:
                    self._auto_plan_result(run_id, attempt, "completed" if proved else "failed",
                                           "Contrôle approfondi automatique prouvé." if proved else
                                           "Contrôle approfondi automatique non concluant : vérifiez le résultat.")
                if done and not proved:
                    # No defect is established, but neither is the promised advanced proof.
                    # Outside the retry handler: no renewed ticket and no false UI approval.
                    raise ValueError("Contrôle approfondi automatique non concluant : preuve indépendante avancée non établie.")
        return done

    def suspend(self, run_id: str) -> None:
        if self.executing(run_id):
            self._active[run_id][1].suspend()

    def stop(self, run_id: str) -> None:
        if self.executing(run_id):
            self._active[run_id][1].stop()
        else:
            self.engine.cancel(run_id)

    def closes(self, runs: list[dict]) -> list[dict]:
        """Celles où il n'y a plus rien à décider : intégrées, arrêtées ou livrées sans changement."""
        integrees = self.runs.joined()
        return [r for r in runs if r["state"] == "cancelled" or r["state"] == "delivered" and (
            r["head_sha"] == r["base_sha"] or r["id"] in integrees)]

    def overview(self, run_id: str) -> dict:
        """Tout ce que l'écran de suivi affiche, issu des seuls faits enregistrés."""
        from orchestrator import elapsed, estimate, estimate_basis, progress

        run, steps = self.runs.run(run_id), self.runs.steps(run_id)
        left, basis, executing = None, None, self.executing(run_id)
        if run["state"] == "running":
            durations = self.runs.durations(run["project_id"])
            left, basis = estimate(steps, durations), estimate_basis(steps, durations)
        # « progress » : étapes terminées (ou non nécessaires) sur étapes prévues, jamais une réussite.
        return {"run": run, "steps": steps, "progress": progress(steps), "progress_scope": "étapes traitées sur prévues",
                "elapsed": elapsed(run), "left": left, "left_basis": basis, "executing": executing,
                "now": self._situation(run, steps, executing)}

    ETAPES = {"framing": "Proposition", "baseline": "Tests avant modification", "planning": "Organisation", "development": "Réalisation",
              "tests": "Vérifications", "review": "Contrôle", "correction": "Corrections", "delivery": "Livraison"}

    def couts(self, run: dict, steps: list[dict]) -> list[str]:
        """Temps et jetons de chaque étape, tels que mesurés ; une valeur non communiquée est dite, jamais estimée."""
        from telemetrie import costs

        lignes = []
        for c in costs(steps, self.runs.calls(run["id"]), self.runs.framing_calls(run["framing_id"])):
            if not c["duree_s"] and not c["appels"]:
                continue
            inconnu = c["etape"] == "framing" and not c["appels"]
            jetons = ("jetons non mesurés" if inconnu else "sans IA" if not c["appels"] else f"{c['appels']} appel" + ("s" if c["appels"] > 1 else "") + ", "
                      + ("jetons non communiqués" if c["jetons_produits"] is None else f"{c['jetons_produits']:,} jetons produits".replace(",", "\u202f")))
            lignes.append(f"{self.ETAPES.get(c['etape'], c['etape'])} : {c['duree_s']:.0f} s, {jetons}")
        return lignes

    def consommation(self, project_id: str) -> list[str]:
        """Ce qu'ont consommé les missions acceptées du projet, par type d'étape, IA gratuites comprises.

        Acceptée : livrée, et prouvée ou intégrée avec des réserves acceptées (_issue, même décision que Structure).
        Une valeur non communiquée est dite, jamais comptée zéro ; une lecture impossible n'est jamais « aucune mission »."""
        from method import ACCEPTE, plural
        from telemetrie import accepted_costs
        from framing import rejected_costs

        rejets = []

        def ligne_mesures(found):
            comptes, c, i = found['appels'], found['connus'], found['inconnus']
            def mesure(key, format_value):
                if i[key] == comptes:
                    return "non communiqués"
                value = format_value(c[key])
                return f"{value} connus ({i[key]} inconnus)" if i[key] else value
            return (f"durée : {mesure('duration_s', lambda x: f'{x:.0f} s')}, "
                    f"jetons lus : {mesure('tokens_in', lambda x: str(int(x)))}, "
                    f"jetons produits : {mesure('tokens_out', lambda x: str(int(x)))}, "
                    f"euros : {mesure('cost', lambda x: f'{x:.2f} €'.replace('.', ','))}")

        try:
            found_rejets = rejected_costs(Path(self.store.path).parent, project_id)
            if found_rejets['appels']:
                rejets.append(f"Cadrages rejetés (suivi séparé, non additionnable) : {found_rejets['appels']} appel(s), "
                              + ligne_mesures(found_rejets))
            if found_rejets['illisibles']:
                rejets.append(f"{found_rejets['illisibles']} archive(s) de rejet illisible(s) : bilan incomplet.")
        except (OSError, ValueError, TypeError):
            rejets.append("Consommation des cadrages rejetés illisible ; total inconnu.")

        try:
            pending = self.runs.pending_framing_costs(project_id)
            if pending['appels']:
                rejets.append(f"Appels sans cadrage rattaché : {pending['appels']} appel(s), "
                              f"dont {pending['rejetes']} rejeté(s) ; " + ligne_mesures(pending)
                              + " (suivi séparé, non additionnable avec les rejets).")
        except (sqlite3.Error, OSError, ValueError, TypeError):
            rejets.append("Consommation des appels sans cadrage rattaché illisible ; total inconnu.")

        try:
            ids = [r["id"] for r in self.runs.runs(project_id, states=("delivered",)) if self._issue(r) in ("prouvé", ACCEPTE)]
            parents = self.store.framing_parents(project_id) if ids else {}
            found = accepted_costs(self.runs.path, ids, framing_parents=parents) if parents else accepted_costs(self.runs.path, ids)
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
            return [f"Consommation illisible : {type(exc).__name__}. Rien n'est compté.", *rejets]
        absentes = [f"{plural(found['absentes'], 'mission')} introuvable(s) dans la base, non comptée(s)"] if found["absentes"] else []
        if not found["missions"]:
            return ["Aucune mission acceptée", *absentes, *rejets]
        nombre = lambda n: "non communiqués" if n is None else f"{n:,}".replace(",", "\u202f")
        somme = lambda e: f"{e:.2f} €".replace(".", ",")

        def euros(montant, inconnu):
            # Un montant dont une part manque n'est jamais un total : il est dit inconnu, le connu à part.
            if not inconnu:
                return somme(montant)
            return "non communiqués" + (f" ({somme(montant)} connus)" if montant else "")

        lignes = [f"{plural(found['missions'], 'mission acceptée')}, IA gratuites comprises"]
        for c in found["etapes"]:
            if not c["duree_s"] and not c["appels"]:
                continue
            if c["appels"]:
                jetons = (f"{c['appels']} appel" + ("s" if c["appels"] > 1 else "")
                          + f", jetons lus : {nombre(c['jetons_lus'])}, jetons produits : {nombre(c['jetons_produits'])}"
                          + f", euros : {euros(c.get('euros') or 0.0, c.get('euros_inconnu', True))}")
            else:
                jetons = "jetons non mesurés" if c["etape"] == "framing" else "sans IA"
            lignes.append(f"{self.ETAPES.get(c['etape'], c['etape'])} : {c['duree_s']:.0f} s, {jetons}")
        # Le total se juge sur les dépenses des missions (un agent sans coût le rend inconnu), la répartition sur les
        # étapes : une répartition incomplète ne rend jamais inconnu un total enregistré.
        inconnu = bool(found["euros_inconnus"])
        repartition = "" if inconnu or not any(c.get("euros_inconnu") for c in found["etapes"] if c["appels"]) else \
            " ; répartition par étape incomplète"
        total = (f"Euros constatés au total : {somme(found['euros'])}{repartition}" if not inconnu else
                 "Euros constatés au total : inconnus" + (f" ; montants connus : {somme(found['euros'])}" if found["euros"] else ""))
        lignes.append(total + (f" ; non communiqués pour {', '.join(found['euros_inconnus'])}" if found["euros_inconnus"] else ""))
        return lignes + absentes + rejets

    def controle(self, run: dict) -> dict:
        """Ce que le contrôle d'une mission a réellement établi, en chiffres et constats. Aucune IA."""
        from orchestrator import launched, verification_finished, bounded_control_reserves

        review = run["review"] or {}
        results = [r for r in (run["tests"] or {}).get("results") or [] if launched(r)]
        comptes = [max((int(n) for n in re.findall(r"\b(\d+) passed", r.get("output") or "")), default=0)
                   for r in results if verification_finished(r)]
        comptes = [n for n in comptes if n]
        reussis = max(comptes, default=0)   # une suite peut en contenir une autre
        issues = review.get("issues", [])
        criteres = review.get("criteria", [])
        return {"tests": reussis or None, "tests_minimum": len(comptes) > 1, "verifications": sum(r["status"] == "passed" and verification_finished(r) for r in results), "lancees": len(results),
                "bloquants": sum(i["severity"] == "blocking" for i in issues), "remarques": [i for i in issues if i["severity"] != "blocking"],
                "graves": [i for i in issues if i["severity"] == "blocking"], "resume": review.get("summary", ""),
                "remplis": [c for c in criteres if c["status"] == "met"], "ouverts": [c for c in criteres if c["status"] != "met"],
                "independant": review.get("independent"), "borne": bool(bounded_control_reserves(review)),
                "agent": self.agent_label(review["agent"]) if review.get("agent") else ""}

    @staticmethod
    def verification(run: dict, result: dict) -> str:
        """Le nom d'une vérification tel que l'utilisateur le comprend ; sa commande exacte reste dans les détails."""
        from orchestrator import collected_only

        if collected_only(result):
            return "Collecte demandée" if result.get("criterion_collection") is True else "Collecte préalable"
        command = result["command"].lower()
        if result.get("tool") and result["tool"].lower() != "compileall":
            return f"Analyse du code ({result['tool']})"
        if re.search(r"\bruff|\beslint|\bflake8|\bmypy|\bpylint|\bclippy", command):
            return "Analyse du code"
        if re.search(r"compileall|\btsc\b|\bbuild\b", command):
            return "Compilation"
        if re.search(r"pytest|unittest|\btests?\b|vitest|jest", command):
            return "Tests du projet"
        return "Vérification complémentaire"

    def titre(self, run: dict) -> str:
        """Titre court et complet : celui de l'étape quand il n'y en a qu'une, sinon le début de l'objectif."""
        lots = {lot["lot"]: lot["title"] for lot in run.get("plan") or [] if lot.get("title")}
        return re.sub(r"^\d+\.\s*", "", next(iter(lots.values()))) if len(lots) == 1 else self.lot_title(run["title"])

    def anomalies(self, run: dict) -> list[tuple[str, str, str]]:
        """[(ce que c'est, commande et verdict, teinte)] : une seule source pour la synthèse et pour le volet « Anomalies »."""
        from orchestrator import collection_proved, slower, timed_out, verification_finished

        found = []
        for r in (run["tests"] or {}).get("results", []):
            if r["status"] == "passed" and (verification_finished(r) or collection_proved(r)):
                continue
            verdict = self.engine._verdict(run, r)
            ancien = verdict.startswith("aucun")
            quoi = "déjà présent avant la mission, rien de plus" if ancien else (
                "plus lent que la version d'origine, écart démontré" if slower(r) else
                "nouveau démontré et comparaison partielle non établie" if r.get("nouveaux") and r.get("origine_non_verifiee") else
                "vérification incomplète, cause non établie" if timed_out(r) or not verification_finished(r) or "non établie" in verdict else
                "nouveau, apparu pendant la mission" if r.get("nouveaux") or "de plus" in verdict else "échec, origine non établie")
            found.append((f"{self.verification(run, r)} : {quoi}.", f"{self.engine.shown_command(run, r)} : {verdict}", "text_secondary" if ancien else "status_alert"))
        return found

    NATURES = {"securite": "Sécurité", "perte": "Données", "regression": "Régression", "resultat_faux": "Résultat inexact",
               "demande_non_tenue": "Écart avec votre demande"}

    @staticmethod
    def _proches(un: str, autre: str) -> bool:
        """Le même constat, redit autrement : assez de mots communs."""
        a, b = (set(re.findall(r"\w{4,}", t.lower())) for t in (un, autre))
        return bool(a and b) and len(a & b) >= 0.6 * min(len(a), len(b))

    @staticmethod
    def _dit(constat: dict) -> str:
        """Ce que le défaut change pour l'utilisateur ; sa description quand il n'y change rien."""
        effet = (constat.get("consequence") or "").strip()
        return effet if effet and not re.match(r"aucune?\b", effet, re.I) else CoordinationService._debut(constat["description"])

    @staticmethod
    def _debut(texte: str) -> str:
        """La première phrase ; le texte entier reste dans les détails techniques."""
        return re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ü])", texte.strip(), maxsplit=1)[0]

    def _acceptees(self, run: dict) -> list[str]:
        given = run.get("accepted") or {}
        return list(given.get("reserves") or []) if given.get("commit") == run["head_sha"] else []

    def blocages(self, run: dict) -> tuple[list[dict], list[dict]]:
        """(ce qui empêche de se fier au résultat, ce que l'utilisateur a accepté) : une seule règle pour la synthèse et pour le volet."""
        vu, acceptees = self.controle(run), self._acceptees(run)
        found = [{"dit": i.get("consequence") or i["description"], "preuve": f"{i.get('file') or ''} : {i['description']}", "cle": i["description"]} for i in vu["graves"]]
        found += [{"dit": f"Demande non tenue : {c['criterion']}", "preuve": c.get("evidence") or "", "cle": c["criterion"]}
                  for c in vu["ouverts"] if c["status"] == "unmet"]
        connu = lambda x: any(x["cle"] in reserve for reserve in acceptees)
        nouvelles = [{"dit": said, "preuve": preuve, "cle": preuve} for said, preuve, tone in self.anomalies(run) if tone == "status_alert"]
        return nouvelles + [x for x in found if not connu(x)], [x for x in found if connu(x)]

    def _corriges(self, run: dict, steps: list[dict]) -> list[dict]:
        """Ce qui a été envoyé en correction et que rien, dans le dernier état connu, ne signale encore."""
        vu, attente = self.controle(run), self._a_recontroler(run)
        remplis = {c["criterion"] for c in vu["remplis"]}
        echecs = any(tone == "status_alert" for *_, tone in self.anomalies(run))
        encore = [] if attente else [i["description"] for i in vu["graves"] + vu["remarques"]]
        found: list[dict] = []
        for step in steps:
            for tour in (step["detail"] or {}).get("defauts", []) if step["kind"] == "correction" else []:
                for said in tour["constats"]:
                    critere = said.startswith("Critère non atteint : ")
                    test = re.search(r" échoue\.(?: |$)", said) and not critere
                    if critere:
                        nom = said.partition(" : ")[2]
                        if not attente and not any(nom[:200] == r[:200] for r in remplis):
                            continue
                        dit, preuve = f"Demande maintenant tenue : {nom}" if not attente else f"Demande non tenue : {nom}", ""
                    elif test:
                        if not attente and (echecs or not (run["tests"] or {}).get("results")):
                            continue
                        dit, preuve = "Des vérifications échouaient.", said
                    else:
                        fichier, sep, reste = said.partition(" : ")
                        dit, preuve = (reste, fichier) if sep and " " not in fichier.strip() else (said, "")
                        if any(self._proches(dit, e) for e in encore):
                            continue
                    if not any(dit == f["cle"] or not critere and not test and self._proches(dit, f["cle"]) for f in found):
                        found.append({"dit": dit if critere or test else self._debut(dit), "preuve": preuve if critere or test else said, "cle": dit})
        return found


from .coordination_metrics import project_verified_progress  # noqa: F401
