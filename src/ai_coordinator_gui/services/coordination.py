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


class CoordinationService:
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
        self._active: dict[str, tuple] = {}
        self._starting = threading.Lock()   # une reprise automatique et un clic ne lancent qu'une fois
        self._distants: dict[str, tuple] = {}       # réponse du dépôt distant par dossier
        self._avec_distant: dict[str, bool] = {}
        self._nommes: dict[tuple, bool] = {}        # fichiers cités que le code nomme lui-même
        self._attente: dict[tuple, frozenset] = {}  # fichiers d'une livraison pas encore ajoutée, par versions
        self._revus: dict[str, float] = {}          # dernière recherche d'une IA pour un contrôle prévu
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
        self.runs.recover()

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

    def agents(self, *, refresh: bool = False) -> list[dict]:
        """État mesuré de chaque agent, tous lus en même temps ; peut durer quelques secondes."""
        from ressources import MODES, acces, raccordes

        known = {sheet["id"] for sheet in raccordes()}
        self.pool.rediscover()
        settings = self.pool.settings()
        agents = list(self.pool.agents.values())
        if not agents:
            return []

        def lire(agent) -> dict:
            try:
                state = self.pool.status(agent.id, refresh=refresh)
                observed = self.pool.observed(agent.id)
                row = {
                    "id": agent.id, "label": agent.label, "provider": agent.provider,
                    "access": agent.access, "note": agent.note, "advanced": agent.advanced,
                    "enabled": settings["enabled"][agent.id],
                    "coordinator": settings["coordinator"] == agent.id,
                    "state": state.state, "detail": state.detail, "quota": state.quota,
                    "models": self._models(agent, observed), "mode": "", "facts": [], "action": None}
                if agent.id in known:
                    sheet = acces(agent.id)
                    proof, seen = self._proof(agent, sheet, observed)
                    row.update(mode=MODES[sheet["mode"]], proof=proof,
                               facts=self._facts(sheet, agent if state.ready else None, refresh),
                               action=self._next_action(agent, sheet, state, settings["enabled"][agent.id], seen))
                return row
            except Exception:
                # Une IA illisible garde sa ligne ; les autres restent affichables.
                return {
                    "id": agent.id, "label": agent.label, "provider": agent.provider,
                    "access": agent.access, "note": agent.note, "advanced": agent.advanced,
                    "enabled": settings["enabled"].get(agent.id, False),
                    "coordinator": settings["coordinator"] == agent.id,
                    "state": "unknown", "detail": "Illisible pour l'instant", "quota": "Inconnu",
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

    def _facts(self, sheet: dict, agent, refresh: bool) -> list[str]:
        """Conditions et offres, relues gratuitement une fois par jour quand l'outil répond."""
        import ressources
        from agents import AgentError

        notes = ressources.Releve(self.data_dir / "ressources-relevees.json")
        due = False
        if agent:
            with self._releve_lock:
                due = refresh or not notes.recent(sheet["id"])
        if due:
            try:
                offered = agent.offers()
            except (AgentError, OSError, ValueError):
                offered = None   # l'état affiché dit déjà ce qui ne répond pas
            if offered:
                with self._releve_lock:
                    notes.noter(sheet["id"], offered)
        lines = [f"Quota : {sheet['quota']}. Données : {sheet['donnees']}."]
        with self._releve_lock:
            lines += notes.changements(sheet["id"])
        if any(old["id"] == sheet["id"] for old in ressources.perimees()):
            lines.append(f"Fiche lue le {sheet['verifie']} : à relire dans ses sources officielles.")
        return lines

    def _models(self, agent, observed=None) -> list[str]:
        """Une ligne par modèle : son rôle annoncé par le fournisseur, puis ce qui a été observé ici."""
        from agents import LEVELS, Model
        from method import plural

        seen, lines = self.pool.observed(agent.id) if observed is None else observed, []
        for model in agent.models or (Model("", agent.levels()[0], "", "", "", ""),):
            ok, count, median = seen.get(agent.using(model.name).key.partition("/")[2], (0, 0, 0))
            facts = (f"{plural(ok, 'réussite')} sur {plural(count, 'essai')}" + (f", {median:.0f} s en médiane" if median else "")
                     if count else "pas encore observé ici")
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

    def _ecrire_manifeste(self, project_id: str, sources: dict,
                          inventaire: dict | None = None, cadrage: str = "",
                          releve: list[str] = ()) -> None:
        from agents import keep

        try:
            keep(self._manifeste_path(project_id), {
                "sources": sources, "inventaire": inventaire or sources, "cadrage": cadrage,
                "releve": list(releve), "contrat": self._contrat(), "date": time.time()})
        except OSError:
            pass   # noté dans la télémétrie : la prochaine reprise relira tout, rien n'est perdu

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
                trouves.append((cadrage["id"], self._registres_lus[cle]))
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
        items = method.reference([f | {"decision": "approved", "decided_at": f["decided_at"] or "9"} if f["id"] == aussi else f for f in rows])
        _, courant = exigences.attachees(self._registres(project_id, aussi), items)
        connus = {i["id"] for i in items}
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
            _, courant = exigences.attachees(self._registres(project_id), items)
            elements = self._enonces(root, relire)
            if cadrages is None:
                cadrages = self.store.framings(project_id)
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

    def reflect(self, project_id: str, root: str, idea: str, parent_id: str | None = None, *, choix_gratuit=None) -> str:
        from reflection import reflect, voeu_cadrage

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
        precedents, connus = None, []
        if reprise:
            if parent_id is None:
                dernier = self.reprise_inchangee(project_id, root)
                if dernier is not None and not self._exigences_a_lire(project_id, root, dernier["id"]):
                    return dernier["id"]      # actualisation locale : aucun appel IA
            connue = self._reprise(project_id)
            if connue is not None and connue[1]["decision"] == "approved":
                # Ce qui est validé figure déjà dans le référentiel transmis. Toute autre
                # demande relit les documents : leur contenu n'est nulle part ailleurs.
                precedents, connus = connue[0]["sources"], connue[0].get("releve", [])
        essai = None
        if not reprise and self.essai_avant:
            essai = threading.Thread(target=self.preparer_tests, args=(project_id, root), name="tests-avant", daemon=True)
            essai.start()
        facts = self.action_facts(project_id, root, idea, gratuit=voeu, niveau=niveau)
        try:
            tools = self.tools(project_id, root)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # Le cadrage continue, mais l'absence du catalogue est dite, jamais masquée.
            tools = None
            facts["catalogue d'outils"] = f"Indisponible, aucun outil n'a pu être comparé : {exc}"
        methode, empreintes, lecture, mesures = self._method_for(project_id, root, "" if reprise else idea), [], None, []
        if reprise:
            # Ce que les documents énumèrent est relevé ici : l'IA rapproche et ordonne, elle ne cherche pas.
            from framing_sources import empreinte, relever

            releve = relever(root, precedents, connus=connus)
            methode |= {"releve": releve["elements"], "releve_incomplet": releve["laisses"],
                        "releve_documents": releve["documents"]}
            empreintes = [*connus, *map(empreinte, releve["elements"].values())]
            lecture = self._lire_exigences(project_id, root, methode, mesures, gratuit=voeu)
            if lecture and connus and not any(e["genre"] != "titre" for e in releve["elements"].values()):
                # Rien de nouveau dans le suivi : la proposition s'écrit ici, sans appel supplémentaire.
                framing_id = self.store.add_framing(project_id, idea, self._proposition_exigences(root, lecture, methode),
                                                    parent_id=parent_id, gratuit=voeu)
                self._garder_exigences(project_id, framing_id, lecture)
                manifeste = self._lire_manifeste(project_id) or {}
                self._ecrire_manifeste(project_id, manifeste.get("sources", {}), manifeste.get("inventaire"), framing_id, empreintes)
                self.runs.set_author(framing_id, lecture["agent"], time.time() - start)
                self.runs.add_framing_calls(framing_id, mesures)
                return framing_id
        niveau_operation = None
        if reprise and lecture:
            from exigences import SURETE

            entrees = set(lecture.get("entrees_lues", ()))
            releve = methode.get("releve") or {}
            sensible = SURETE.search(idea + " " + methode.get("text", "")) or any(
                SURETE.search(str(e.get("section", "")) + " " + e.get("texte", ""))
                for e in releve.values())
            complete = bool(entrees) and entrees <= set(lecture["registre"])
            if (complete and releve and not methode.get("releve_incomplet") and not sensible
                    and not lecture["a_classer"] and not lecture["contradictions"]):
                from agents import STANDARD

                niveau_operation = STANDARD
        manifeste_sortie: dict = {}
        framing_id, agent = reflect(
            self.store, project_id, root, idea, self.pool, parent_id=parent_id, choix_gratuit=choix_gratuit,
            cancel=self._reflection, tools=tools, facts=facts,
            method=methode, precedents=precedents,
            manifest=manifeste_sortie, measures=mesures, watch=self._dire_reflexion,
            niveau_operation=niveau_operation)
        if manifeste_sortie.get("sources") and reprise:
            self._ecrire_manifeste(project_id, manifeste_sortie["sources"],
                                   manifeste_sortie.get("inventaire"), framing_id, empreintes)
        if lecture:
            self._garder_exigences(project_id, framing_id, lecture)
        self.runs.set_author(framing_id, agent, time.time() - start)
        self.runs.add_framing_calls(framing_id, mesures)
        if essai:
            self._dire_reflexion("Termine l'essai des tests du projet sur une copie")
            essai.join(60)                # presque toujours fini avant l'IA ; sinon la mission vérifiera elle-même
        return framing_id

    def _lire_exigences(self, project_id: str, root: str, methode: dict, mesures: list | None = None,
                        gratuit: str = "") -> dict | None:
        """Lecture exhaustive par lots ; chaque lot répondu est gardé, une interruption ne le refait pas.

        ``gratuit`` : votre souhait d'une IA gratuite, lu dans vos seuls messages."""
        import exigences
        from agents import STANDARD
        from reflection import classer

        restants = self._exigences_a_lire(project_id, root)
        if not restants:
            return None
        # Avec un souhait, la plupart des lots sont lus au niveau courant : l'auteur noté est celui de ce niveau.
        agent = self.pool.coordinator(gratuit=gratuit, level=STANDARD).id
        lecture = exigences.lire(restants, methode["items"], classer(self.pool, self._reflection, mesures, gratuit=gratuit),
                                 self.data_dir / "reprises" / project_id / "lecture.json", dits=exigences.abandons(root))
        lignes, notes = exigences.lignes_methode(lecture), exigences.notes(lecture)
        methode["lignes"] = lignes
        methode["notes"] = [*notes, *methode.get("notes", [])]
        if lignes:
            methode["text"] += "\n[déjà proposés par la lecture des documents fondateurs, à ne pas répéter]\n" + "\n".join(
                ligne.rsplit(" [", 1)[0] for ligne in lignes)
        return lecture | {"agent": agent, "entrees_lues": tuple(e["cle"] for e in restants)}

    def _garder_exigences(self, project_id: str, framing_id: str, lecture: dict) -> None:
        from agents import keep

        path = self._registre_path(project_id, framing_id)
        keep(path, lecture["registre"])
        (path.parent / "lecture.json").unlink(missing_ok=True)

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

    def confirm(self, framing_id: str, project_id: str, root: str, commands: str,
                suggestion: tuple[str, bool] | None = None) -> str:
        """Confirme le cadrage, prépare la mission et la démarre. ``suggestion`` : (texte, personnelle) préremplis à l'écran."""
        parsed = self.parse_commands(commands)
        if not parsed and self.commande_illisible(project_id):
            raise ValueError("Commande de tests personnelle illisible. Indiquez une commande ou saisissez « auto ».")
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
        tools["reference"] = self._mission_reference(project_id, rows[framing_id]["payload"])
        if (pret := self.tests_prets(project_id, root, commands)) and not pret["ready"]:
            tools["sans_preuve"] = True   # dit à l'écran avant la confirmation : la mission ne s'arrête pas pour le redire
        tools["commandes_personnelles"] = personnelle = self._personnelle(project_id, root, parsed, suggestion)
        run_id = self.engine.create(framing_id, root, parsed, tools)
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

    def checks(self, project_id: str | None, root: str) -> dict:
        """Tests du projet : approuvés ou seulement proposés, et dernier résultat mesuré."""
        measure = self._read("mesures.json").get(project_id) if project_id else None
        commit, branch = self.version(root)
        return {"commands": self.commands(project_id or "", root), "measure": measure, "commit": commit, "branch": branch,
                "current": bool(measure) and measure["commit"] == commit,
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
        checks, mission = self.checks(project_id, root), self.tests_de_mission(project_id)
        measure, commit = checks["measure"], checks["commit"]
        same = "la version actuelle" if checks["current"] else "une version plus ancienne"
        return {"Dépôt Git": "Lu" if commit else "Aucun, ou illisible",
                "Branche active": checks["branch"] or ("Aucune (version détachée)" if commit else "Inconnue"),
                "Version actuelle": commit[:12] or "Inconnue",
                "Dernière version testée ici": f"{measure['commit'][:12]}, {same}" if measure else "Aucune",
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
        real = [t for t in results if isinstance(t, dict) and not t.get("tool")]
        clean = (review.get("verdict") == "approved" and real and all(isinstance(c, dict) and c.get("status") == "met" for c in criteria)
                 and self._echecs(run)[0])
        return "prouvé" if clean else "à vérifier"

    def _echecs(self, run: dict) -> tuple:
        """(aucun échec dû à la mission, ce qui le montre ou ce qui manque), relu une fois par version."""
        tests = run.get("tests")
        results = tests.get("results") if isinstance(tests, dict) else None
        if not isinstance(results, list) or not all(isinstance(t, dict) and t.get("status") for t in results):
            return False, ["Résultats de vérification illisibles."]
        if all(t["status"] == "passed" for t in results):
            return True, []
        cle = (run.get("id"), run.get("head_sha"))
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
        from orchestrator import actual_command, launched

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
                            and r.get("nature", "reussi") == "reussi" and launched(r)}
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

    def _mission_reference(self, project_id: str, payload: dict) -> str:
        """Référentiel transmis au plan et au contrôle d'une mission déjà cadrée : règles, puis ce qui touche sa demande."""
        from method import MISSION_REFERENCE_MAX

        idea = " ".join([payload.get("objective") or "", *payload.get("lots", [])])
        return self.method(project_id, idea, MISSION_REFERENCE_MAX)["text"] + self._bloc_lecons(self.lecons(project_id))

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

            exige, _ = exigences.attachees(registres, items)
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
            actuels = {e["cle"] for e in self._enonces(root)}      # un énoncé supprimé des documents n'oblige plus
            exige = {i["id"]: [d for d in i["enonces"] if d["cle"] in actuels]
                     for i in state["items"] if i["state"] != "retiré" and i.get("enonces")}
            state["text"] += "\n[exigences des documents, mot pour mot, à respecter]\n" + "\n".join(
                exigences.verbatim(exige, idea, exigences.TRANSMIS_MAX))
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

    def measure_tests(self, project_id: str, root: str, commands: str, watch=None) -> dict:
        """Lance sur une copie les tests que l'utilisateur vient d'approuver ; aucune IA."""
        parsed = self.parse_commands(commands)
        if not parsed:
            raise ValueError("Aucune commande de tests indiquée.")
        self._reflection.clear()
        self.refresh_history(root)
        personnelle = self._personnelle(project_id, root, parsed, None)     # avant la mesure, qui peut changer la suggestion
        measure = self.engine.measure(root, parsed, self._reflection, watch)
        self._remember(project_id, parsed, personnelle)
        self._save("mesures.json", project_id, measure)
        return measure

    def last_measure(self, project_id: str, root: str) -> dict | None:
        """Dernière mesure, seulement si elle décrit encore la version courante."""
        from reflection import head

        measure = self._read("mesures.json").get(project_id)
        return measure if measure and measure["commit"] == head(root) else None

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
        """Faits joints au cadrage. ``gratuit`` : votre souhait d'une IA gratuite ; il ajoute les IA gratuites autorisées."""
        from workspace import action_of, facts

        gratuites = {"IA gratuites autorisées": self.pool.ligne_gratuites()} if gratuit else {}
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
        tree["lecons"] = self.lecons(project_id, runs) if project_id else None
        if known is None:
            base = self._foundations(project_id, root, found, tools, tree)
        return {"runs": runs, "tools": tools, "tools_error": error, "candidates": len(candidates),
                "held": self.quarantine.held(root), "method": reference,
                "found": found, "listing": listing,
                "structure": tree, "base": compared(base, self.distant(root)), "local": base, "partial": partial}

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
            seen = discover_project(root)
            base = foundations(root, found, self.technologies(root), tools, self.checks(project_id, root), tree)
            return base | {"readme": seen.description}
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
        return "incomplete" if manquent or any(c.get("sources_indisponibles") for c in couvert.values()) else "complete"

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
        results = tests.get("results")
        if not isinstance(results, list) or not all(isinstance(r, dict) for r in results):
            return False
        reels = [r for r in results if not r.get("tool")]
        complet = bool(reels) and all(r.get("status") in ("passed", "failed") and not r.get("partial") for r in results)
        a_jour = tests.get("commit") in (None, head) and review.get("commit") == head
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
        prochaine = method.next_step(items)
        last, analysis = (framings[-1] if framings else None), ""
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
        nodes = method.outline(items, [{**r, "message": self.message(r), "echecs": self._echecs(r) if r["tests"] else None,
                                        "integre": r["state"] == "cancelled" and bool(self.engine.integrated(r["id"])),
                                        "dans_projet": present.get(r["id"]) is True,
                                        method.PRESENCE_NON_VERIFIABLE: r["id"] in present and present[r["id"]] is None,
                                        **dict(zip(("etat", "sens"), self._etat(r)))} for r in runs], self._proven, framings, lot_title,
                                        lambda run: self.overview(run["id"])["progress"],
                                        found, proposed, couvert, issue=issue)
        par_id, file = {}, list(nodes)
        while file:
            node = file.pop()
            par_id[node["id"]] = node
            file += node["children"]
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
        return {"nodes": nodes, "ecarts_mission": self.ecarts_mission, "manquent": manquent, "couverture": couverture,
                "exigences": fiches,
                "suivi_exigences": suivi, "sources_indisponibles": indisponibles, "ecarts_exigences": registre,
                "done": prouvees, "total": len(steps), "past": past,
                "avancement": avancement,
                "found": any((found or {}).values()), "proposed": len(proposed),
                "vision": next((method.short(method.separer(i["text"])[0], 240) for i in items if i["phase"] == "vision" and i["state"] != "retiré"), ""),
                "vision_full": next((method.sources_de(i["text"])[0].split(" Raison : ")[0] for i in items if i["phase"] == "vision" and i["state"] != "retiré"), ""),
                "next": method.nommer(prochaine["text"], 100) if prochaine else "",
                "analysis": analysis, "empty": not items,
                "incoherences": ecarts, "changes": changes, "waiting": waiting,
                "perimees": sum(bool(i.get("relu")) and not i["relu"]["etat"] for i in items)}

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
                before, now = decided.get(row["url"]) or {}, self._context(row, technologies)
                row["change"] = [f"{name} : {before['contexte'][name]} → {value}" for name, value in now.items()
                                 if value and before.get("projet") == project_id
                                 and before["contexte"].get(name) not in (None, value)]
        return rows

    def _outils_lances(self, project_id: str) -> dict:
        """Outils réellement lancés par les missions de ce projet : seule preuve d'une exploitation effective."""
        found: dict[str, dict] = {}
        for run in self.runs.runs(project_id):
            for name in {r["tool"] for r in (run["tests"] or {}).get("results", []) if r.get("tool") and r["status"] in ("passed", "failed")}:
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
        return new + self._tools(project_id, root, every=True)

    def evaluate_tool(self, project_id: str, root: str, url: str, client=None) -> dict:
        """Analyse d'un outil pour ce projet : faits publics, faits locaux, essai sur une copie. Aucune IA."""
        import toolbox
        from veille import ClientGitHub, QuotaEpuise, _mesures_depot, depot_a_lire

        tool = next(t for t in self.tool_choices(project_id, root) if t["url"] == url)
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
            done = self.engine.measure(root, [argv], self._essai)["results"][0]
            count = 0 if done["status"] == "passed" else toolbox.findings(url, done["output"])
            trial = {"status": done["status"], "duration_s": done["duration_s"], "findings": count,
                     "natures": toolbox.kinds(url, done["output"])[:4],
                     "extrait": done["output"][-1500:]}
            if not tool.get("version_installee") and (got := self._version(url, root)):
                catalogue.modifier(tool["id"], version_installee=got)
        technologies = self.technologies(root)
        fit, why = toolbox.fit(tool, technologies, toolbox.named_in(root), trial, tool.get("missions"), root)
        if trial and trial["findings"] is not None:
            shown = (f"Démontré par un essai sur une copie du projet : {trial['findings']} point(s) signalé(s), à vérifier, en {trial['duration_s']:.0f} s."
                     + ("" if trial["findings"] else " Son intérêt serait surtout préventif.")
                     + ("\nDétail : " + " ; ".join(f"{n} × {words}" for n, _, words in trial["natures"]) + "." if trial["natures"] else ""))
        elif trial:
            shown = "L'essai n'a pas donné de résultat lisible : rien n'est démontré."
        else:
            shown = ("Rien n'est encore démontré : " + ("l'outil doit d'abord être installé pour être essayé." if tool["installable"]
                                                        else "un essai demande une mission."))
        grave = sum(n for n, code, _ in (trial or {}).get("natures", ()) if code.startswith(toolbox.SERIOUS))
        essaye = (f"Je le recommande, et {trial['findings']} secret(s) possible(s) sont à vérifier en premier : un vrai mot de passe ou une vraie clé devrait être remplacé."
                  if trial and trial["findings"] and url == toolbox.GITLEAKS else f"Je le recommande : {grave} point(s) signalé(s) seraient de vraies pannes s'ils se confirment." if grave else
                  "Je le recommande pour contrôler les prochaines modifications ; rien de grave n'a été trouvé aujourd'hui." if trial and trial["findings"] else
                  "Il peut convenir ; son bénéfice reste à démontrer." if not trial or trial["findings"] is None else "Il peut être autorisé, sans urgence.")
        advice = {toolbox.USED: "Rien à faire : il sert déjà.", toolbox.USELESS: "Je ne le recommande pas pour ce projet.",
                  toolbox.STUDY: "Je ne recommande pas de l'adopter sans une étude dans une mission."}.get(fit, essaye)
        study = {"at": time.time(), "pertinence": fit, "essai": trial, "criteres": notes, "langages": sorted(technologies),
                 "texte": f"{advice}\nBénéfice attendu : {why}\n{shown}{unread}"}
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

    def install_tool(self, root: str, url: str) -> str | None:
        """Après l'accord de l'utilisateur : installe à part du projet, puis vérifie que l'outil répond."""
        import toolbox

        kind, what = toolbox.INSTALLERS[url]
        if kind == "winget":
            self._visible(what)
            return None
        got, catalogue = toolbox.install(url, root), self.catalogue()
        catalogue.modifier(catalogue.outil_par_url(url)["id"], version_installee=got)
        return got

    @staticmethod
    def integration_request(tool: dict) -> str:
        study = tool.get("evaluation") or {}
        return (f"Intégrer {tool['nom']} au projet ({tool['url']}). Vérifie d'abord qu'il est utile ici et compatible avec "
                "l'architecture, compare-le à ce qui existe déjà, puis propose la plus petite intégration, réversible et testée. "
                "N'installe rien et n'ajoute aucune dépendance sans mon accord."
                + (f"\n\nÉvaluation déjà faite :\n{study['texte']}" if study else ""))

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

    def decide_tool(self, project_id: str, url: str, decision: str, reason: str = "", root: str = "") -> None:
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
            words = {"valide": "Autorisé", "rejete": "Refusé"}.get(decision, "Décidé") + " par l'utilisateur"
            catalogue.modifier(tool["id"], statut=decision, justification=reason.strip() or words)
        elif tool["statut"] in ("valide", "rejete"):   # décision reprise à zéro, à sa demande
            catalogue.modifier(tool["id"], statut="candidat", justification="À reconsidérer, à la demande de l'utilisateur")
        technologies = self.technologies(root) if root else ()
        self._save("decisions-outils.json", url, {"projet": project_id, "decision": decision, "at": time.time(), "contexte":
                   self._context({"veille": self.watched(catalogue).get(tool["id"])}, technologies) if root else {}})
        catalogue.associer(tool["id"], project_id)
        if found is not None:
            report["candidats"].remove(found)
            self._save("recherches.json", project_id, report)

    # ------------------------------------------------- reprise automatique

    def set_auto_resume(self, run_id: str, enabled: bool) -> None:
        self.runs.update_run(run_id, auto_resume=int(enabled),
                             **({} if enabled else {"resume_at": None}))

    def each_minute(self) -> tuple[list[str], str | None, list[str]]:
        """Travail de fond : (missions reprises, contrôle à lancer, problèmes). L'échec d'une tâche n'arrête pas les autres."""
        import telemetrie

        def watch() -> None:   # une fois par semaine : versions, licences et sécurité des outils connus
            if self.watch_due():
                self.watch_tools()

        found, problems = [], []
        # Un rapport local est écrit si une mission s'est arrêtée anormalement.
        for task in (self.resume_due, self.control_due, lambda: telemetrie.review(self.data_dir), watch, self.sauver_bases):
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
        from orchestrator import next_try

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
            need, due = run["waiting"], run["resume_at"] and run["resume_at"] <= now
            if not due:
                # Une autre IA autorisée et assez compétente peut revenir avant l'heure prévue, ou sans heure connue.
                if not need or now < (next_try(run) or float("inf")) or self.pool.select(**need) is None:
                    continue
            else:
                # Une IA trop limitée pour la mission ne justifie pas de la relancer.
                need = need or {"level": ADVANCED}
                for agent in self.pool.eligible(**need):
                    self.pool.status(agent.id, refresh=True)
            if due and self.pool.select(**need) is None:
                reset = self.pool.next_reset(gratuit=need.get("gratuit", ""))     # IA gratuite exigée : seules elles comptent
                self.runs.update_run(run["id"], resume_at=reset + 60 if reset and reset > now else None)
                if not reset or reset <= now:
                    self.runs.event(run["id"], "Aucune IA disponible pour l'instant. La mission repartira dès qu'une IA "
                                    "autorisée et assez compétente le sera." if run["waiting"] else
                                    "Aucune IA disponible : la reprise vous revient.")
                continue
            self.runs.update_run(run["id"], resumes=run["resumes"] + 1, resumed_at=now)
            self.runs.event(run["id"], "Agent de nouveau disponible : reprise automatique.")
            self.start(run["id"], alone=True)
            resumed.append(run["id"])
        return resumed

    # ---- contrôle indépendant remis au retour d'un forfait, seulement si l'utilisateur l'a demandé
    MAX_CONTROLES = 3
    REVOIR_S = 900.0   # entre deux recherches d'une IA libérée plus tôt que prévu

    def control_offer(self, run_id: str) -> tuple[str, float] | None:
        """(IA, heure) du premier contrôle indépendant possible plus tard, sinon None."""
        found = self.engine.next_independent(run_id)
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
        if (self.runs.run(run_id)["review"] or {}).get("independent"):
            return ""
        at, offer = self.planned_control(run_id), self.control_offer(run_id)
        dit = lambda t: f"le {time.strftime('%d/%m à %H:%M', time.localtime(t))}"
        if at:
            pret, raison = self.engine.independent(run_id)
            if not pret and not offer:     # l'heure seule laisserait croire qu'il partira
                return f"Contrôle indépendant programmé {dit(at)}, mais aucune IA ne peut le faire pour l'instant : il attendra. {raison}"
            return (f"Contrôle indépendant programmé {dit(at)}" + (f", par {offer[0]}" if offer else "")
                    + ". Il part plus tôt si une autre IA autorisée et assez compétente se libère. AI Coordinator doit être ouvert.")
        ready = self.engine.independent(run_id)[0]
        return ("Contrôle indépendant non programmé. " + (f"{ready[0].label} peut le faire maintenant." if ready else
                f"{offer[0]} sera disponible {dit(offer[1])}." if offer else "Aucune autre IA autorisée et assez compétente n'a de retour connu."))

    def mise_en_garde(self, run: dict) -> str:
        """À lire avant d'accepter un résultat que personne d'autre n'a contrôlé en entier ; vide sinon."""
        review = run["review"] or {}
        if review.get("independent") or run["head_sha"] == run["base_sha"]:
            return ""
        ready = self.engine.independent(run["id"])[0]
        return ("\n\nAttention : le contrôle n'est pas indépendant, une IA a relu son propre travail."
                + (f" {ready[0].label} peut la relire maintenant : « Approfondir le contrôle »." if ready else ""))

    def plan_control(self, run_id: str, at: float | None, tries: int = 0) -> None:
        """Accord de l'utilisateur pour un seul contrôle abouti, ou son retrait (``at`` à None)."""
        self._save("controles-prevus.json", run_id, {"at": at, "essais": tries} if at else None)

    def planned_control(self, run_id: str) -> float | None:
        return (self._read("controles-prevus.json").get(run_id) or {}).get("at")

    def control_due(self, now: float | None = None) -> str | None:
        """Une mission livrée dont le contrôle demandé peut enfin être fait par une autre IA."""
        from agents import ADVANCED

        now = now if now is not None else time.time()
        for run_id, plan in self._read("controles-prevus.json").items():
            if not plan or plan["at"] > now and now - self._revus.get(run_id, 0) < self.REVOIR_S:
                continue
            try:
                run = self.runs.run(run_id)
            except (KeyError, ValueError):
                run = None
            if run is None or run["state"] != "delivered" or (run["review"] or {}).get("independent"):
                self.plan_control(run_id, None)
                continue
            if plan["essais"] >= self.MAX_CONTROLES:   # coupé à chaque fois : on n'insiste pas en silence
                self.plan_control(run_id, None)
                self.runs.event(run_id, "Contrôle indépendant interrompu à chaque essai : il n'est plus programmé. "
                                        "Le contrôle précédent reste valable.")
                continue
            if plan["at"] > now:   # en attendant, une autre IA a pu se libérer
                self._revus[run_id] = now
                self._relire_autres(now)
                if self.engine.independent(run_id)[0]:
                    return run_id
                continue
            for agent in self.pool.eligible(level=ADVANCED):
                self.pool.status(agent.id, refresh=True)
            if self.engine.independent(run_id)[0]:
                return run_id
            later = self.control_offer(run_id)
            self.plan_control(run_id, later[1] + 60 if later else now + 3600, plan["essais"])
        return None

    def run_control(self, run_id: str, control=None) -> bool:
        """Fait le contrôle demandé ; coupé par un quota, il attend le prochain retour, trois fois au plus."""
        tries = (self._read("controles-prevus.json").get(run_id) or {}).get("essais", 0) + 1
        self.plan_control(run_id, time.time(), tries)   # gardé pendant l'essai : une fermeture ne l'oublie pas
        try:
            done = self.engine.deepen(run_id, control)
        except ValueError:
            later, stopped = self.control_offer(run_id), control is not None and control.event.is_set()
            # Une limite sans heure annoncée n'annule pas l'accord : 2 h, puis 4 h plus tard.
            at = later[1] + 60 if later else None if stopped else time.time() + 3600 * 2 ** tries
            self.plan_control(run_id, at if tries < self.MAX_CONTROLES else None, tries)
            if tries >= self.MAX_CONTROLES:
                self.runs.event(run_id, f"Contrôle indépendant non abouti après {tries} essais : il n'est plus programmé. "
                                        "Le contrôle précédent reste valable.")
            raise
        self.plan_control(run_id, None)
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
        return {"run": run, "steps": steps, "progress": progress(steps), "progress_scope": "étapes terminées sur prévues",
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

        try:
            ids = [r["id"] for r in self.runs.runs(project_id, states=("delivered",)) if self._issue(r) in ("prouvé", ACCEPTE)]
            found = accepted_costs(self.runs.path, ids)
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
            return [f"Consommation illisible : {type(exc).__name__}. Rien n'est compté."]
        absentes = [f"{plural(found['absentes'], 'mission')} introuvable(s) dans la base, non comptée(s)"] if found["absentes"] else []
        if not found["missions"]:
            return ["Aucune mission acceptée", *absentes]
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
        return lignes + absentes

    def controle(self, run: dict) -> dict:
        """Ce que le contrôle d'une mission a réellement établi, en chiffres et constats. Aucune IA."""
        from orchestrator import launched

        review = run["review"] or {}
        results = [r for r in (run["tests"] or {}).get("results") or [] if launched(r)]
        reussis = max((int(n) for r in results for n in re.findall(r"\b(\d+) passed", r.get("output") or "")), default=0)   # une suite peut en contenir une autre
        issues = review.get("issues", [])
        criteres = review.get("criteria", [])
        return {"tests": reussis or None, "verifications": sum(r["status"] == "passed" for r in results), "lancees": len(results),
                "bloquants": sum(i["severity"] == "blocking" for i in issues), "remarques": [i for i in issues if i["severity"] != "blocking"],
                "graves": [i for i in issues if i["severity"] == "blocking"], "resume": review.get("summary", ""),
                "remplis": [c for c in criteres if c["status"] == "met"], "ouverts": [c for c in criteres if c["status"] != "met"],
                "independant": review.get("independent"), "agent": self.agent_label(review["agent"]) if review.get("agent") else ""}

    @staticmethod
    def verification(run: dict, result: dict) -> str:
        """Le nom d'une vérification tel que l'utilisateur le comprend ; sa commande exacte reste dans les détails."""
        from orchestrator import collected_only

        if collected_only(result):
            return "Collecte préalable"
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
        from orchestrator import slower, timed_out

        found = []
        for r in (run["tests"] or {}).get("results", []):
            if r["status"] == "passed":
                continue
            verdict = self.engine._verdict(run, r)
            ancien = verdict.startswith("aucun")
            quoi = "déjà présent avant la mission, rien de plus" if ancien else (
                "plus lent que la version d'origine, écart démontré" if slower(r) else
                "vérification incomplète, cause non établie" if timed_out(r) else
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

    @staticmethod
    def _a_recontroler(run: dict) -> bool:
        """Vrai quand le résultat a changé depuis le dernier contrôle : ses constats ne décrivent plus l'état présent."""
        commit = (run["review"] or {}).get("commit")
        return bool(commit and commit != run["head_sha"])

    def bilan(self, run: dict, steps: list[dict]) -> dict:
        """« Anomalies et remarques » : une phrase, ce que l'utilisateur doit faire, puis les constats rangés par ce qu'ils demandent.
        Rien n'est retiré : ce qui est corrigé reste dans son groupe. Faits enregistrés, aucune IA."""
        from method import plural

        vu, attente, etat = self.controle(run), self._a_recontroler(run), run["state"]
        (bloque, acceptes), corriges = self.blocages(run), self._corriges(run, steps)
        en_cours = etat == "running" and any(s["kind"] == "correction" and s["state"] == "running" for s in steps)
        if attente:                 # le contrôle affiché est dépassé : ce qui est parti en correction n'est plus un blocage
            bloque = [b for b in bloque if not any(self._proches(b["cle"], c["cle"]) for c in corriges)]
        verifier = [{"dit": c["criterion"], "preuve": c.get("evidence") or ""} for c in vu["ouverts"] if c["status"] != "unmet"]
        remarques: list[dict] = []
        for i in vu["remarques"]:
            if not any(self._proches(i["description"], r["cle"]) for r in remarques) and not (attente and any(self._proches(i["description"], c["cle"]) for c in corriges)):
                remarques.append({"nature": self.NATURES.get(i.get("nature"), "Points mineurs"), "dit": self._dit(i), "cle": i["description"],
                                  "preuve": f"{i.get('file') or ''} : {i['description']}"})
        ordre = [*self.NATURES.values(), "Points mineurs"]
        remarques.sort(key=lambda r: ordre.index(r["nature"]))
        remarques += [{"nature": "Déjà présent avant la mission", "dit": said, "preuve": preuve} for said, preuve, tone in self.anomalies(run) if tone != "status_alert"]
        imprevus = self.restitution(run)["imprevus"]
        if imprevus:
            remarques.append({"nature": "Fichiers modifiés hors prévision du plan", "dit": plural(len(imprevus), "fichier"), "preuve": ", ".join(imprevus)})
        ecarts = [r for r in remarques if r["nature"] == self.NATURES["demande_non_tenue"]]
        joined = bool(self.engine.integrated(run["id"])) if etat == "delivered" else False
        groupes = [
            ("En cours de correction" if en_cours else "Resté ouvert" if etat == "cancelled" else "À régler", bloque,
             "accent" if en_cours else "text_secondary" if etat == "cancelled" else "status_wait" if joined else "status_alert",
             "L'application s'en occupe." if en_cours else "Ces points peuvent fausser le résultat."),
            ("Réserves que vous avez acceptées", acceptes, "status_wait", "Toujours présentes, livrées avec votre accord."),
            ("À vérifier", verifier, "status_wait", "Ni confirmé ni démenti par les tests : à voir à l'usage. Ce ne sont pas des défauts constatés."),
            ("Remarques", remarques, "text_secondary", "Rien ici n'empêche d'utiliser le résultat."),
            ("Corrigé, à confirmer par le prochain contrôle" if attente else "Corrigé pendant la mission", corriges, "text_secondary" if attente else "status_ok",
             "Envoyé en correction ; pas encore relu." if attente else "Envoyé en correction, puis plus signalé par les vérifications suivantes.")]
        n = len(bloque)
        phrase = "Aucun blocage." if not n else f"{plural(n, 'point')} en cours de correction." if en_cours else (
            f"{plural(n, 'point')} resté{'s' if n > 1 else ''} ouvert{'s' if n > 1 else ''}." if etat == "cancelled" else f"{plural(n, 'point')} à régler.")
        comptes = [t for t, v in ((plural(len(acceptes), "réserve") + " que vous avez acceptée" + ("s" if len(acceptes) > 1 else ""), acceptes),
                                  (plural(len(corriges), "correction") + (" à confirmer" if attente else " faite" + ("s" if len(corriges) > 1 else "") + " automatiquement"), corriges),
                                  (plural(len(remarques), "remarque"), remarques), (plural(len(verifier), "point") + " à vérifier à l'usage", verifier)) if v]
        if comptes:
            phrase += " " + ", ".join(comptes) + "."
        if etat in ("attention", "suspended"):
            action = "Votre décision est attendue, en haut de l'écran." if etat == "attention" else "La mission est en pause : la suite est expliquée en haut de l'écran."
        elif etat != "delivered":
            action = "Aucune intervention nécessaire : la mission continue." if etat != "cancelled" else "Aucune intervention nécessaire : la mission est arrêtée."
        elif joined and n:
            action = "Ce résultat est déjà dans votre projet : lisez « À régler », puis demandez une correction si ce point vous touche."
        elif joined:
            action = "Aucune intervention obligatoire. Ce résultat est déjà dans votre projet."
        elif n:
            action = "Votre intervention est nécessaire : lisez « À régler » avant d'intégrer."
        elif ecarts:
            action = "Aucune intervention obligatoire. Si l'écart avec votre demande vous gêne, faites-en une nouvelle demande."
        else:
            action = "Aucune intervention nécessaire avant d'intégrer." if verifier else "Aucune intervention nécessaire."
        zero = self.zero_blocage(run, n) and not attente      # le vert exige les trois faits, jamais le seul décompte
        return {"phrase": phrase, "action": action, "zero_vert": zero,
                "ton": "text_secondary" if etat == "cancelled" else "accent" if en_cours and n else "status_alert" if n and not joined else "status_wait" if n or acceptes or etat == "attention" else "status_ok" if zero else "text_secondary",
                "groupes": [{"titre": t, "lignes": v, "ton": ton, "sens": sens, "ouvert": t == "À régler"} for t, v, ton, sens in groupes if v],
                "controles": [f"Contrôle {k} par {self.agent_label(c['agent']) if c['agent'] else 'une IA'} : {'approuvé' if c['verdict'] == 'approved' else 'corrections demandées'}, "
                              f"{plural(len(c['constats']), 'constat')}." for k, c in enumerate(self.engine._controls(run), 1)]}

    def synthese(self, run: dict, trust: dict | None = None) -> dict | None:
        """La conclusion d'une mission finie, dite une fois : verdict, résultat, points qui comptent, action. Faits enregistrés, aucune IA."""
        if run["state"] == "cancelled" and self.engine.integrated(run["id"]):
            return {"ton": "status_ok", "titre": "Travail déjà dans votre projet", "resultat": "", "volet": "Anomalies et remarques",
                    "points": [("Il y est entré par un autre chemin que cette mission, qui n'est pas allée jusqu'à sa livraison.", "text_secondary")],
                    "suite": "Aucune action requise. Il n'y a rien à reprendre."}
        if run["state"] == "cancelled":
            return {"ton": "text_secondary", "titre": "Mission arrêtée", "resultat": "", "points": [], "volet": "Anomalies et remarques",
                    "suite": "Aucune action requise. Rien n'a été ajouté à votre projet."}
        if run["state"] != "delivered":
            return None
        if run["base_sha"] and run["head_sha"] == run["base_sha"]:      # deux références absentes ne disent pas « sans changement »
            return {"ton": "text_secondary", "titre": "Terminée, sans changement", "resultat": run["message"], "points": [], "volet": "Anomalies et remarques",
                    "suite": "Aucune action requise."}
        vu, anomalies = self.controle(run), self.anomalies(run)
        nouvelles = [a for a in anomalies if a[2] == "status_alert"]
        acceptees = self._acceptees(run)
        bloquants = self.blocages(run)[0]
        points = [(b["dit"], "status_alert") for b in bloquants]
        if self.zero_blocage(run, len(bloquants)) and not (trust or {}).get("bloque"):
            points.append(("0 blocage.", "status_ok"))
        doutes = [c for c in vu["ouverts"] if c["status"] != "unmet"]
        if doutes:
            points.append((f"À vérifier à l'usage : {doutes[0]['criterion']}" if len(doutes) == 1 else f"{len(doutes)} points restent à vérifier à l'usage.", "status_wait"))
        if acceptees:
            points.append((f"Réserves que vous avez acceptées : {len(acceptees)}.", "status_wait"))
        if not run["review"]:
            points.append(("Aucun contrôle n'a relu ce résultat.", "status_wait"))
        elif not vu["independant"]:
            points.append((f"Relu par {vu['agent']}, qui a aussi fait tout ou partie du travail : contrôle non indépendant.", "status_wait"))
        else:
            points.append((f"Relu par {vu['agent']}, qui n'a rien écrit : contrôle indépendant.", "status_ok"))
        if len(nouvelles) < len(anomalies):
            points.append(("Certaines vérifications échouaient déjà avant la mission. Rien de plus depuis.", "text_secondary"))
        bloque = bool((trust or {}).get("bloque"))
        if bloque:
            points.insert(0, ("Le rapport contredit les faits enregistrés : ne vous y fiez pas.", "status_alert"))
        resume = [p for p in re.split(r"(?<=[.!?])\s+", vu["resume"]) if p]
        joined, sent = self.engine.integrated(run["id"]), self.engine.sent(run["id"])
        rouge = any(tone == "status_alert" for _, tone in points)
        ambre = any(tone == "status_wait" for _, tone in points)
        if joined:
            titre, ton = "Intégrée à votre projet" + (", avec des réserves" if rouge or acceptees else ", à vérifier à l'usage" if doutes else ""), "status_wait" if rouge or acceptees or doutes else "status_ok"
            suite = "Aucune action requise." + (" Sur le dépôt distant, elle reste à fusionner séparément." if sent else "")
        elif rouge:
            titre, ton, suite = "En attente d’intégration : un problème reste à régler", "status_alert", "À vous : lisez le point signalé avant d'intégrer. Votre projet n'a pas changé."
        else:
            # Pas encore dans le projet : une intégration attend votre décision, jaune même quand les contrôles ont réussi (D66).
            titre, ton = ("En attente d’intégration, avec un point à connaître" if ambre else "En attente d’intégration, contrôlée"), "status_wait"
            suite = "À vous : intégrez ce résultat s'il vous convient. Votre projet n'a pas changé." + (" La branche est déjà envoyée au dépôt distant." if sent else "")
        if bloque:
            suite = "L'intégration est bloquée. Votre projet n'a pas changé."
        return {"ton": ton, "titre": titre, "resultat": " ".join(resume[:2]), "points": points, "suite": suite, "volet": "Anomalies et remarques"}

    def restitution(self, run: dict) -> dict:
        """Ce qui doit rester sous les yeux en plus du contrôle : échecs, fichiers imprévus, référentiel concerné."""
        return {"echecs": [(f"{self.engine.shown_command(run, r)} : {(dit := self.engine._verdict(run, r))}", dit.startswith("échec")) for r in (run["tests"] or {}).get("results", []) if r["status"] != "passed"],
                "imprevus": sorted({f for s in self.runs.steps(run["id"]) for f in (s["detail"] or {}).get("unplanned", [])}),
                "referentiel": self._referentiel_concerne(run)}

    def _referentiel_concerne(self, run: dict) -> list[str]:
        """Ce que cette mission change au référentiel, et si c'est déjà vrai dans le projet."""
        lines = next((f["payload"].get("method") or [] for f in self.store.framings(run["project_id"]) if f["id"] == run["framing_id"]), [])
        if not lines:
            return []
        import method

        present = self._dans_le_projet(run)
        when = ("" if present else "Appliqué une fois le travail dans le projet : " if present is False
                else "Présence dans le projet non vérifiable : ")
        return [when + line for line in method.describe(lines, self.method(run["project_id"])["items"])]

    def fondations_proposees(self, project_id: str, framing: dict) -> dict:
        """Proposition rangée par catégorie : nouveau, modifié, retiré ; ce qui reste, et les contradictions relevées."""
        import exigences
        import method

        items = self.method(project_id)["items"]
        connus = {i["id"]: i for i in items}
        registre = dict(self._registres(project_id, framing["id"])).get(framing["id"], {})
        exige: dict[str, list] = {}
        for d in registre.values():
            for cible in exigences.cibles(d):
                exige.setdefault(cible, []).append(d)
        groupes: dict[str, list] = {}
        touches = set()
        for line in framing["payload"].get("method") or []:
            phase, action, target, words = (p.strip() for p in line.split("|", 3))
            lu = method.cible(target)
            ident = lu["id"] or (target if target in connus else None)
            touches.add(ident)
            texte, sources = method.sources_de(words)
            groupes.setdefault(phase, []).append({
                "etat": {"ajouter": "Nouveau", "modifier": "Modifié", "retirer": "Retiré", "terminer": "Terminé, si prouvé"}[action],
                "texte": connus[ident]["text"] if action in ("retirer", "terminer") and ident in connus else texte,
                "avant": method.sources_de(connus[ident]["text"])[0] if action == "modifier" and ident in connus else "",
                "sources": sources, "enonces": exige.get(lu["repere"] or ident, [])})
        precises = {c: ds for c, ds in exige.items() if c in connus and c not in touches}
        for ident, ds in precises.items():
            groupes.setdefault(connus[ident]["phase"], []).append({
                "etat": "Précisé", "texte": method.sources_de(connus[ident]["text"])[0], "avant": "",
                "sources": [], "enonces": ds})
        actifs = [i for i in items if i["state"] != "retiré"]
        groupes = {phase: groupes[phase] for phase in method.LABELS if phase in groupes}
        releves = {mot: [a.split(" : ", 1)[1] for a in framing["payload"]["assumptions"] if a.startswith(mot)]
                   for mot in ("Contradiction dans vos documents : ", "Déjà tranché dans vos documents : ", "Évolution normale du projet : ")}
        return {"groupes": groupes, "conserves": len([i for i in actifs if i["id"] not in touches and i["id"] not in precises]),
                "contradictions": releves.pop("Contradiction dans vos documents : "), "reglees": [d for dits in releves.values() for d in dits],
                "a_lire": len([d for d in groupes.values() for e in d if e["texte"].startswith(exigences.CLASSER)])}

    def fiabilite(self, run_id: str) -> dict | None:
        """Affirmations du rapport confrontées aux faits ; relu seulement si la mission ou sa branche change."""
        import fiabilite

        run = self.runs.run(run_id)
        if run["state"] != "delivered" or run["head_sha"] == run["base_sha"]:
            return None
        self._constater(run)
        points = self.engine.reliability(run_id)
        return {"points": points, "resume": fiabilite.summary(points), "bloque": bool(fiabilite.locked(points)),
                "independant": bool((run["review"] or {}).get("independent")), "attente": self.etat_controle(run_id)}

    @staticmethod
    def abrege(run: dict) -> tuple[str, str]:
        """(cause de l'arrêt en clair, message complet s'il dit plus). Une cause non reconnue et courte est rendue telle quelle."""
        from orchestrator import NOTHING_DONE

        message = run["message"]
        if message.startswith("Aucun travail accepté"):
            dit = "L'IA a répondu sans rien modifier." if NOTHING_DONE in message else "L'IA n'a pas rendu de travail utilisable."
        elif message.startswith("Aucun agent suffisamment"):
            dit = "Aucune IA assez compétente n'est libre pour l'instant."
        elif message.startswith("Les tests de ce projet ne fonctionnaient déjà pas"):
            dit = ("Les tests du projet ne démarrent pas sur ce PC. Rien n'a été modifié. Pour les corriger : « Diagnostic avancé », "
                   "puis « Remplacer la commande de tests ». « Reprendre » continue sans eux.")
        elif len(message) > 220:
            dit = "Un obstacle a arrêté la mission."
        else:
            return message, ""
        return dit + (" Le travail déjà terminé est conservé." if run["head_sha"] != run["base_sha"] else ""), message

    @staticmethod
    def reserves_simples(run: dict, reserves: list[str]) -> list[str]:
        """Chaque réserve par ce que l'utilisateur subirait, dans le même ordre ; à défaut, son texte d'origine."""
        effets = {f"{i['file']} : {i['description']}": i["consequence"] for i in (run["review"] or {}).get("issues", []) if (i.get("consequence") or "").strip()}
        return [effets.get(r) or r.replace("Critère non atteint : ", "Demande non remplie : ", 1) for r in reserves]

    QUIET_S = 180.0  # au-delà, l'absence de signe est dite au lieu d'une activité supposée

    def _situation(self, run: dict, steps: list[dict], executing: bool) -> dict:
        """Ce que la mission fait ou attend vraiment : nature, titre, faits, action utile de l'utilisateur."""
        state, message = run["state"], run["message"]
        if state == "running" and not executing:
            return {"kind": "blocage", "title": "Le travail s'est arrêté sans prévenir", "live": False, "action": "Aucune",
                    "lines": ["L'application le relance d'elle-même dans la minute."]}
        if state == "queued" and not executing and (file := self._file(run)):
            return file
        if state in ("running", "queued"):
            active = [s for s in steps if s["state"] == "running"]
            if not active:
                return {"kind": "execution", "title": "Démarrage" if run["plan"] is None else "Passage à l'étape suivante",
                        "live": executing, "action": "Aucune" if executing else "À démarrer",
                        "lines": ["Préparation d'une copie privée du projet."] if executing and run["plan"] is None else []}
            now, lines, relay, quiet = time.time(), [], False, False
            calls = self.runs.calls(run["id"])
            for step in active:
                who = "Sans IA, sur ce PC" if step["agent"] == "local" else self.agent_label(step["agent"]) + (
                    f" ({step['model']})" if step["model"] else "") if step["agent"] else "Choix de l'IA"
                lost = next((c for c in reversed(calls) if c["step_id"] == step["id"]), None)
                doing = step["activity"] or ("Consigne envoyée, première réponse attendue"
                                             if step["agent"] not in ("", "local") else "En préparation")
                lines.append((f"{step['title']} : " if len(active) > 1 else "") + f"{who}. {doing}.")
                if lost and lost["outcome"] not in ("ok", "cancelled") and lost["at"] >= (step["running_since"] or 0):
                    relay = True
                    before = self.agent_label(lost["agent"]) + (f" ({lost['model']})" if lost["model"] else "")
                    why = {"quota": "forfait épuisé", "transient": "service momentanément indisponible", "auth": "connexion perdue",
                           "timeout": "aucune réponse à temps", "invalid": "résultat inutilisable"}.get(lost["outcome"], "arrêt inattendu")
                    done = sum(s["state"] == "completed" for s in steps)
                    lines.append(f"Relais de {before} : {why}. Progression conservée : {done} étapes sur {sum(s['state'] != 'skipped' for s in steps)}"
                                 + (", travail commencé transmis." if (step["partial"] or {}).get("difference") else "."))
                silence = now - (step["seen_at"] or step["running_since"] or now)
                if silence >= self.QUIET_S:
                    quiet = True
                    lines.append(f"Aucun signe d'activité depuis {silence / 60:.0f} min. Sans réponse, "
                                 + ("la commande sera arrêtée." if step["agent"] == "local" else
                                    "une autre IA autorisée prendra le relais."))
            if not quiet and (suite := self._suite(steps, active)):
                lines.append(suite)
            return {"kind": "basculement" if relay else "execution", "live": not quiet, "lines": lines, "action": "Aucune",
                    "title": active[0]["title"] if len(active) == 1 else f"{len(active)} étapes en parallèle"}
        if state == "suspended":
            if run["resume_at"]:
                when = time.strftime("%d/%m à %H:%M", time.localtime(run["resume_at"]))
                dit, entier = self.abrege(run)
                return {"kind": "attente", "title": f"Reprise automatique le {when}", "live": False, "action": "Aucune", "entier": entier,
                        "lines": [dit, "L'application doit rester ouverte. Aucun crédit payant ne sera utilisé."]}
            if run["waiting"] and run["auto_resume"]:
                dit, entier = self.abrege(run)
                return {"kind": "attente", "title": "Attend une IA disponible et assez compétente", "live": False, "entier": entier,
                        "action": "Aucune", "lines": [dit, "La mission repartira seule dès qu'une IA autorisée le permettra."]}
            asked = message.startswith("À votre demande")
            if message.startswith("Avant toute modification, les tests échouent déjà"):   # mission d'une version antérieure
                message = ("Des tests échouaient déjà avant la mission. Ils ne la bloquent plus : cliquez sur Reprendre, "
                           "le coordinateur les distinguera de ses propres erreurs.")
            dit, entier = self.abrege({**run, "message": message})
            return {"kind": "suspension" if asked else "blocage", "live": False, "action": "Reprendre", "entier": entier,
                    "title": "Suspendue" if asked else "Arrêtée par un obstacle", "lines": [dit]}
        if state == "attention":
            rapproche = self.rapprochement(run)
            if dit := self.dit_rapprochement(rapproche):
                # Le même calcul que _restes et Structure ; l'affichage ne modifie rien. Seul resume_due la clôt (settle), et
                # seulement quand toutes ses étapes de développement sont terminées.
                resolue = bool(rapproche.get("resolue")) and not rapproche.get("erreur")
                titre = "Résolue hors de l'application" if resolue else "Travail déjà dans votre projet"
                # « Rien n'est à refaire » seulement pour une résolution établie : sinon les écarts restants sont à vérifier.
                suite = ("Rien n'est à refaire. " if resolue else "") + "La mission reste en attente de votre décision."
                return {"kind": "decision", "title": titre, "live": False, "action": "Votre décision",
                        "lines": [dit[:1].upper() + dit[1:] + ".", suite]}
            return {"kind": "decision", "title": "Votre décision est nécessaire", "live": False,
                    "action": "Votre décision", "lines": [self.decision(run)["situation"]]}
        return {"kind": "fin", "title": "", "live": False, "action": "Aucune", "lines": [message]}

    def _file(self, run: dict) -> dict | None:
        """Une mission en file que sa précédente retient (Orchestrator.held_by) : elle démarre seule, sans action ni
        « Reprendre » ; une précédente bloquée dit sa cause et ce qu'elle attend. None sans précédente, ou une fois libérée."""
        if not (run.get("tools") or {}).get("apres"):
            return None
        try:
            prior = self.engine.held_by(run)
        except ValueError:
            return {"kind": "file", "title": "Démarre seule après la mission précédente", "live": False, "action": "Aucune",
                    "lines": ["La mission précédente est illisible : rien ne démarre sur une supposition."]}
        if prior is None:
            return None
        nom = self.titre(prior)
        lines = []
        if prior["state"] in ("suspended", "attention"):
            # La situation de la précédente, telle que ses propres écrans la disent.
            vue = self._situation(prior, self.runs.steps(prior["id"]), self.executing(prior["id"]))
            cause = next((line for line in vue["lines"] if line), "")
            lines.append(f"« {nom} » est arrêtée" + (f" : {cause}" if cause else "."))
            lines.append(f"Elle attend : {vue['title']}" + ("." if vue["action"] == "Aucune" else f" (action : {vue['action']})."))
        elif prior["state"] == "running":
            lines.append(f"« {nom} » est en cours.")
        elif prior["state"] == "queued":
            lines.append(f"« {nom} » est elle-même en file.")
        return {"kind": "file", "title": f"Démarre seule après « {nom} »", "live": False, "action": "Aucune", "lines": lines}

    @staticmethod
    def _suite(steps: list[dict], active: list[dict]) -> str:
        """L'étape d'après, telle que le plan la prévoit ; ce qui dépend d'un résultat est dit ainsi."""
        kinds = {s["kind"] for s in active}
        if kinds & {"tests", "review"}:
            quoi = "des tests" if "tests" in kinds else "du contrôle"
            return f"→ Ensuite, selon le résultat {quoi} : " + ("contrôle ou corrections." if "tests" in kinds else "livraison ou corrections.")
        if "correction" in kinds:
            return "→ Ensuite : nouvelles vérifications, puis nouveau contrôle."
        suivante = next((s for s in steps if s["state"] == "pending" and s["kind"] != "correction"), None)
        return f"→ Ensuite : {suivante['title']}." if suivante else ""

    def explication(self, run: dict, steps: list[dict], step: dict) -> tuple[str, str, str] | None:
        """Un échec en quatre réponses : nouveau ou non, corrigé ou non, la mission continue-t-elle, dois-je agir. Faits enregistrés seulement."""
        from orchestrator import collected_only, cut_text, launched, slower, timed_out

        detail = step["detail"] or {}
        results = detail.get("results") or []
        rates = [r for r in results if r["status"] not in ("passed", "ready")]
        if step["state"] in ("completed", "skipped") and detail.get("resume") and step["kind"] in ("baseline", "tests"):
            if rates and all(not launched(r) for r in rates):
                collecte = any(collected_only(r) and r["status"] in ("failed", "timeout") for r in rates)
                titre = "Collecte incomplète" if collecte else "Lancement impossible"
                return titre, "status_alert", detail["text"]
            if not rates and not any(launched(r) for r in results):
                titre = "Collecte préalable" if results else "Aucun nouveau lancement"
                return titre, "status_wait", detail["text"]
            if step["kind"] == "baseline" and any(timed_out(r) for r in rates):
                return "Vérification incomplète", "status_alert", detail["text"]
        demande = detail.get("verdict") == "changes"
        if step["state"] != "completed" or not rates and not demande:
            return None
        etat = run["state"]
        suite = {"attention": "Votre décision est attendue, en haut de l'écran.", "suspended": "La mission est en pause : la suite est expliquée en haut de l'écran.",
                 "cancelled": "La mission a été arrêtée.", "delivered": "La mission est allée au bout. Aucune action requise pour cette étape."}.get(
                     etat, "La mission continue. Aucune action requise.")
        if step["kind"] == "baseline":
            return ("Déjà présent avant", "status_wait", f"Constaté avant toute modification : la mission n'en est pas la cause. {suite}")
        corrige = next((s["state"] for s in steps if s["kind"] == "correction"), "")
        correction = "Correction automatique en cours. " if corrige == "running" else (
            "Si nécessaire, une correction automatique suivra. " if etat == "running" else "")
        if demande:
            return ("Corrections demandées", "status_wait", f"Le contrôle a relevé des points à corriger. {correction}{suite}")
        verdicts = [(r, self.engine._verdict(run, r)) for r in rates]
        neufs = [r for r, v in verdicts if r.get("nouveaux") or "de plus" in v and not v.startswith("aucun")]
        lents = [r for r in rates if slower(r)]
        coupes = [r for r in rates if timed_out(r) and r not in lents]
        flous = [r for r, v in verdicts if r not in neufs + lents + coupes and not v.startswith("aucun")]
        if neufs:
            noms = sum(len(r.get("nouveaux") or [1]) for r in neufs)
            return ("Nouvel échec" if noms == 1 else "Nouveaux échecs", "status_alert", f"Apparu pendant la mission, absent avant. {correction}{suite}")
        if lents:
            return ("Plus lent qu'avant", "status_alert", f"Vérification {cut_text(lents[0])} : écart démontré. {correction}{suite}")
        if flous:
            return ("Échec constaté", "status_alert", f"Origine non établie : la comparaison avec l'état d'avant n'est pas possible. {correction}"
                    + ("La mission a été livrée avec ce doute : lisez « Résultat du contrôle »." if etat == "delivered" else suite))
        if coupes:
            return ("Vérification incomplète", "status_alert", f"Vérification {cut_text(coupes[0])}. Aucune correction automatique "
                    "n'est lancée pour cela, et « Intégrer au projet » reste bloqué tant qu'elle n'est pas allée au bout. " + suite)
        return ("Rien de nouveau", "status_wait", f"Mêmes remarques qu'avant la mission, aucune de plus. {suite}")

    @staticmethod
    def jetons(nombre: float) -> str:
        """Un ordre de grandeur, jamais une fausse précision."""
        return (f"{nombre / 1e6:.1f}".replace(".", ",").removesuffix(",0") + (" million" if nombre < 2e6 else " millions") if nombre >= 950_000 else
                f"{max(1, round(nombre / 1000))}\u202f000")

    def prevision(self, payload: dict) -> str:
        """Ce que la mission peut utiliser avant de redemander l'avis de l'utilisateur, corrections comprises."""
        from orchestrator import forecast

        if not payload["lots"]:
            return ""
        vu = forecast(len(payload["lots"]), self.runs.reading())
        appels = f"Consommation prévue : {vu['appels'][0]} à {vu['appels'][1]} appels à une IA, corrections comprises"
        if vu["jetons"] is None:
            return appels + ". Jetons : inconnus, pas encore assez de missions mesurées sur ce PC."
        return (appels + f". Environ {self.jetons(vu['jetons'][0])} de jetons lus d'ordinaire, jusqu'à {self.jetons(vu['jetons'][1])}. ".replace("000 de jetons", "000 jetons")
                + "Estimé d'après vos missions passées ; ce n'est pas un plafond.")

    def cout_reprise(self, run_id: str) -> str:
        """Ce que « Reprendre » peut utiliser, d'après cette mission."""
        plan = self.engine.resume_plan(run_id)
        if plan.get("verification"):
            return "Aucun appel à une IA : seule la vérification incomplète est relancée, une fois, sans correction ni contrôle."
        if not plan["controles"]:
            return "Aucun appel à une IA : seules les vérifications sont relancées."
        noms = [self.agent_label(a) if a else "" for a in plan["agents"]]
        quoi = [f"{n} {mot}{'s' * (n > 1)}" + (f" ({nom})" if nom else "")
                for n, mot, nom in zip((plan["corrections"], plan["controles"]), ("correction", "contrôle"), noms) if n]
        return ("Au plus " + " et ".join(quoi) + (
            f", environ {self.jetons(plan['jetons'])} de jetons lus".replace("000 de jetons", "000 jetons") + " d'après cette mission" if plan["jetons"] else
            ", jetons inconnus") + ".")

    def decision(self, run: dict) -> dict:
        """Une mission arrêtée, dite simplement : la situation, l'action conseillée, et ce que chaque choix entraîne. Aucune IA."""
        import telemetrie

        review, tests = run["review"] or {}, (run["tests"] or {}).get("results", [])
        acceptables, bloquees = self.engine.reserves(run)
        # Le même rapprochement que la situation, _restes et Structure : un critère levé par les preuves du projet n'est
        # plus un point à reprendre ; le contrôle d'origine, lui, reste tel quel.
        rapproche = CoordinationService.rapprochement(self, run)
        etabli = bool(CoordinationService.dit_rapprochement(rapproche)) and not rapproche.get("erreur")
        resolue = etabli and bool(rapproche.get("resolue"))
        leves = {e["id"] for e in rapproche.get("leves", [])} if etabli else set()

        def leve(c: dict) -> bool:
            return resolue or telemetrie._gap_id("critère", " ".join(str(c.get("criterion", "")).split()).casefold()) in leves

        ouverts = [c for c in review.get("criteria", []) if c["status"] == "unmet" and not leve(c)]
        enlise = self.engine.stalled(run)
        points = [] if resolue else [i.get("consequence") or i["description"] for i in review.get("issues", []) if i["severity"] == "blocking"]
        points += [f"Demande non remplie : {c['criterion']}" for c in ouverts]
        from orchestrator import cut_text, slower

        coupes = self.engine._cut(run)
        lents = [r for r in tests if slower(r)]
        incompletes = self.engine._incomplete(run)
        danger = any(i.get("nature") in ("securite", "perte") for i in review.get("issues", []) if i["severity"] == "blocking")
        echecs = any(b not in incompletes for b in bloquees) and not danger
        seule = self.engine.check_only(run)
        qui = self.agent_label(review["agent"]) if review.get("agent") else "Le contrôle"
        if not review and not bloquees and not tests:
            situation = run["message"]
        elif echecs and lents:
            autres = len([b for b in bloquees if b not in incompletes]) > len(lents)
            situation = (f"Le travail est fait, mais une vérification est {cut_text(lents[0])} : écart démontré."
                         + (" D'autres vérifications échouent aussi sur ce PC." if autres else ""))
        elif echecs:
            situation = "Le travail est fait, mais des vérifications échouent sur ce PC."
        elif coupes and not danger:
            situation = f"Le travail est fait, mais sa vérification est incomplète : {cut_text(coupes[0])}."
        elif bloquees:
            situation = f"Le travail est fait, mais {qui} signale un danger."
        elif points:
            fait = "Le travail est fait et ses vérifications réussissent" if tests and all(r["status"] == "passed" for r in tests) else "Le travail est fait"
            situation = f"{fait}. {qui} signale encore {'un point' if len(points) == 1 else f'{len(points)} points'}."
        else:
            situation = "Le travail est fait. Un point n'a pas pu être vérifié et reste à lire."
        situation += " Rien n'a été ajouté à votre projet."
        if enlise:
            situation += f" Les corrections n'avancent plus : {enlise}"

        restants = sum(c["status"] != "met" and not leve(c) for c in review.get("criteria", []))
        if restants:
            situation += f" {restants} critère(s) sans validation."
        obstacle = bool(points or bloquees or restants or any(r.get("nouveaux") for r in tests))
        if resolue:
            conseil, raison = "wait", ("Rien n'est à refaire : le travail est déjà dans votre projet et ses écarts sont levés "
                                       "par les preuves locales. Une reprise n'est pas nécessaire.")
        elif obstacle and enlise:
            conseil, raison = "wait", "Laissez la mission en attente. Les corrections n’avancent plus."
        elif seule:
            conseil, raison = "resume", ("Reprendre relance seulement la vérification, une fois, sans aucun appel à une IA. "
                                         "D'ici là, « Intégrer au projet » reste bloqué : la vérification est incomplète.")
        elif obstacle or not review or acceptables and not enlise:
            conseil, raison = "resume", "Reprendre permet de corriger ou de vérifier les points restants."
        else:
            conseil, raison = "force", "Le point restant demande votre lecture."
        suite = ("Le résultat est gardé à part. « Intégrer au projet » restera bloqué : " + (
                    "des vérifications échouent." if echecs else "ce danger ne peut pas être accepté." if danger else "la vérification est incomplète.")
                 if bloquees else "Vous pourrez ensuite l'intégrer à votre projet, ou le laisser à part.")
        return {"situation": situation, "points": points, "conseil": conseil, "raison": raison, "reserves": acceptables, "choix": [
            ("resume", "Reprendre", self.cout_reprise(run["id"]),
             "Relance la seule vérification, une fois : elle peut aller au bout, sans garantie." if seule else "Peut régler les points restants, sans garantie.",
             "Vous serez de nouveau consulté s'il en reste."),
            ("force", "Livrer malgré les réserves", "Aucun appel à une IA.", "Le résultat reste tel quel, avec les points signalés.", suite),
            ("stop", "Arrêter", "Aucun appel à une IA.", "Ce travail n'est pas livré.", "Votre projet reste comme avant. La mission ne pourra plus reprendre.")]}

    def request_text(self, run_id: str) -> list[tuple[str, str]]:
        """La demande de l'utilisateur telle qu'il l'a écrite, ses réponses, puis ses décisions."""
        run = self.runs.run(run_id)
        rows = {f["id"]: f for f in self.store.framings(run["project_id"])}
        chain, current = [], rows.get(run["framing_id"])
        while current is not None:
            chain.insert(0, current)
            current = rows.get(current["parent_id"])
        if not chain:
            return []
        said = [("Votre demande", chain[0]["idea"])]
        said += [("Votre réponse", f["reason"]) for f in chain[:-1] if f["reason"]]
        decided = "\n".join((chain[-1]["reason"] or "").splitlines()[1:])
        return said + ([("Vos décisions", decided)] if decided else [])

    def shutdown(self, timeout_s: float = 30.0) -> bool:
        """Suspend proprement toute activité ; elle pourra reprendre plus tard."""
        self._essai.set()
        self.cancel_reflection()
        for thread, control in self._active.values():
            if thread.is_alive():
                control.suspend()
        deadline = time.monotonic() + timeout_s
        for thread, _ in self._active.values():
            thread.join(max(0.0, deadline - time.monotonic()))
        return not any(thread.is_alive() for thread, _ in self._active.values())


def project_verified_progress(runs: list[dict]) -> dict:
    """Compute strictly verified progress across a project's missions (G2: never counts unverified work as 100%)."""
    total = len(runs)
    if total == 0:
        return {
            "total": 0, "verified": 0, "with_reserves": 0,
            "active": 0, "blocked": 0, "verified_pct": 0,
            "label": "Aucune mission lancée",
        }
    verified = with_reserves = active = blocked = 0
    for r in runs:
        state = r.get("state", "")
        msg = (r.get("message") or "").lower()
        if state == "delivered":
            if "réserve" in msg or "reserve" in msg or "sans cette preuve" in msg:
                with_reserves += 1
            else:
                verified += 1
        elif state in ("running", "queued"):
            active += 1
        elif state in ("suspended", "attention"):
            blocked += 1
    score = (verified * 1.0) + (with_reserves * 0.5)
    pct = int(round((score / total) * 100))
    parts = [f"{verified}/{total} prouvée(s)"]
    if with_reserves:
        parts.append(f"{with_reserves} avec réserve")
    if active:
        parts.append(f"{active} en cours")
    if blocked:
        parts.append(f"{blocked} en attente")
    return {
        "total": total,
        "verified": verified,
        "with_reserves": with_reserves,
        "active": active,
        "blocked": blocked,
        "verified_pct": pct,
        "label": " · ".join(parts),
    }
