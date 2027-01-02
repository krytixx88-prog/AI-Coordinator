"""Un seul accord pour un objectif : ses missions suivantes se cadrent et se lancent seules (G1-CHAIN-01, lot S1b).

L'accord porte sur les parties nommées à l'écran au moment de confirmer, rien d'autre. L'enchaînement s'arrête et le dit
dès qu'une décision revient à l'utilisateur. Chaque résultat reste sur sa branche : l'ajout au projet se demande toujours.
"""
from __future__ import annotations

from contextlib import contextmanager
import copy
import subprocess
import threading
import time
from uuid import uuid4

PREFIXE = "Reste à faire :"
SUITE = "Suite d'un objectif déjà accepté"
ESSAIS = 3                # cadrages manqués de suite, puis l'utilisateur décide
ATTENTE_S = 900.0         # avant un nouvel essai sans heure de retour connue, doublée à chaque fois
DEMANDE_MAX = 6000


def suites(payload: dict) -> list[str]:
    """Parties annoncées pour des missions suivantes, dans l'ordre, telles que le cadrage les a écrites."""
    from method import cible

    found = []
    for line in payload.get("method") or ():
        parts = [p.strip() for p in line.split("|", 3)]
        if len(parts) != 4 or parts[:2] != ["route", "ajouter"]:
            continue
        lu = cible(parts[2])
        if lu["ici"] or lu["etat"] or lu["plus_tard"]:
            continue              # réalisé par cette mission, déjà fait, ou après cet objectif
        # A roadmap or suspended item is not an authorized subsequent mission.
        if not parts[3].startswith(PREFIXE):
            continue
        found.append(parts[3].removeprefix(PREFIXE).strip())
    return list(dict.fromkeys(filter(None, found)))


class Arret(ValueError):
    """Une raison de rendre la main tout de suite : réessayer n'y changerait rien."""


class ObjectifsMixin:
    """Partie de CoordinationService : store, runs, engine, pool et reflect viennent d'elle."""

    def _init_objectifs(self) -> None:
        self._arret_suite = threading.Event()
        self._accord_lock = threading.RLock()  # retrait et création d’une suite se départagent au dernier moment
        self._fil_suite: threading.Thread | None = None

    # ------------------------------------------------------------- accord

    def _accorder(self, framing: dict, tools: dict) -> None:
        """Inscrit l'accord dans la mission : la demande, ses décisions et les parties acceptées, figées ici."""
        from framing import conversation

        reste = suites(framing["payload"])
        if (objectif := tools.get("objectif")) is not None:      # une suite confirmée à la main : ses ajouts acceptés s'y joignent
            neuves = [s for s in reste if s not in objectif["reste"]]
            objectif["reste"], objectif["total"] = objectif["reste"] + neuves, objectif["total"] + len(neuves)
            return
        if not reste:
            return
        parent = framing.get("parent_id")
        dits = [*(conversation(self.store, framing["project_id"], parent) if parent else []), framing["idea"],
                *(framing["reason"] or "").splitlines()[1:]]
        tools["objectif"] = {"accord": framing["id"], "demande": "\n".join(dict.fromkeys(dits)),
                             "gratuit": framing.get("gratuit") or "", "reste": reste, "rang": 1, "total": 1 + len(reste)}

    @staticmethod
    def _demande_suite(objectif: dict) -> str:
        """Texte de la mission suivante. Le même accord et le même rang donnent le même texte : il retrouve son cadrage."""
        partie, *ensuite = objectif["reste"]
        rang = objectif["total"] - len(ensuite)       # une partie jugée déjà réalisée garde son numéro
        return "\n".join(filter(None, (
            f"{SUITE} (accord {objectif['accord'][:8]}, mission {rang} "
            f"sur {objectif['total']}).",
            f"À cadrer maintenant, et seulement cela : {partie}",
            "Les missions précédentes sont déjà dans les fichiers fournis.",
            ("Hors périmètre ici, réservé aux missions suivantes : " + " ; ".join(ensuite)) if ensuite else "",
            "Demande d'origine, pour le contexte et ses contraintes :",
            objectif["demande"][:DEMANDE_MAX])))

    def _objectif_repris(self, project_id: str, framing_id: str) -> tuple[dict, dict] | None:
        """(mission précédente, objectif) quand ce cadrage, ou la demande qu'il précise, est une suite accordée."""
        rows = {f["id"]: f for f in self.store.framings(project_id)}
        row, seen = rows.get(framing_id), set()
        while row and row.get("parent_id") in rows and row["id"] not in seen:
            seen.add(row["id"])
            row = rows[row["parent_id"]]
        if row is None or not str(row.get("idea") or "").startswith(SUITE):
            return None
        for run in self.runs.runs(project_id, ("delivered", "cancelled")):
            objectif = (run["tools"] or {}).get("objectif")
            if objectif and objectif["reste"] and not objectif.get("fin") and self._demande_suite(objectif) == row["idea"]:
                return run, objectif
        return None

    def _poursuivre(self, project_id: str, framing_id: str, tools: dict) -> dict | None:
        """Une suite, lancée seule ou confirmée à la main après une réponse, garde le même accord et part du bon résultat.
        Rend la mission précédente, ou None si ce cadrage n'est pas une suite."""
        found = self._objectif_repris(project_id, framing_id)
        if found is None:
            return None
        prior, objectif = found
        tools["objectif"] = {k: objectif[k] for k in ("accord", "demande", "gratuit", "total", "deja") if k in objectif} | {
            "reste": objectif["reste"][1:], "rang": objectif["total"] - len(objectif["reste"]) + 1}
        tools["apres"] = prior["id"]
        return prior

    def _note_objectif(self, run_id: str, dit: str, *, journal: bool = True, **change) -> None:
        """Un enchaînement terminé ou retiré le reste : ce qui s'écrit après lui, depuis un autre fil, ne change plus rien."""
        ecrit = []

        def noter(tools: dict) -> dict:
            objectif = tools["objectif"]
            if objectif.get("retire") or objectif.get("fin") and not change.get("fin"):
                return tools
            ecrit.append(True)
            return tools | {"objectif": {**objectif, "dit": dit, **change}}
        self.runs.update_run(run_id, outils=noter)
        if journal and ecrit:
            self.runs.event(run_id, dit)

    # ------------------------------------------------------ à l'écran

    def suite_en_attente(self, run: dict) -> bool:
        """Vrai tant que l'accord peut encore lancer quelque chose après cette mission."""
        objectif = (run["tools"] or {}).get("objectif") or {}
        return bool(objectif.get("reste") and not objectif.get("fin") and run["state"] != "cancelled")

    def dit_objectif(self, run: dict) -> str:
        objectif = (run["tools"] or {}).get("objectif")
        if not objectif:
            return ""
        place = f"Mission {objectif['rang']} sur {objectif['total']} du même objectif."
        if objectif.get("deja"):
            place += " Jugé déjà réalisé au cadrage, donc non lancé : " + " ; ".join(objectif["deja"]) + "."
        if self.suite_en_attente(run) and run["state"] == "delivered":
            if cout := self._arret_cout(run):
                return f"{place} Suite en attente d'une décision : {cout}"
            if self.auto_control_state(run) in ("pending", "planned"):
                return f"{place} Suite en attente du contrôle approfondi automatique."
        if objectif.get("dit"):
            return f"{place} {objectif['dit']}"
        return f"{place} Ensuite, sans nouvelle confirmation : {objectif['reste'][0]}" if self.suite_en_attente(run) else place

    def arreter_suite(self, run_id: str) -> None:
        """Retire l'accord : la mission affichée n'est pas touchée, aucune autre ne partira d'elle."""
        with self._accord_lock:
            if not self.suite_en_attente(self.runs.run(run_id)):
                raise ValueError("Aucune mission suivante n'est prévue depuis cette mission ; elle a pu être lancée entre-temps.")
            self.revoke_auto_control(run_id, objective_only=True)
            self._arret_suite.set()
            self._note_objectif(run_id, "Vous avez arrêté l'enchaînement : les missions suivantes ne partiront pas.",
                                fin=True, retire=True)

    # -------------------------------------------------- travail de fond

    def enchainer(self, now: float | None = None) -> str | None:
        """Lance au plus une suite accordée, dans son propre fil ; rend la mission dont elle part."""
        now = now if now is not None else time.time()
        if self._fil_suite is not None and self._fil_suite.is_alive():
            return None
        for run in reversed(self.runs.runs(states=("delivered", "cancelled"))):
            objectif = (run["tools"] or {}).get("objectif")
            if (not objectif or not objectif["reste"] or objectif.get("fin") or objectif.get("a", 0) > now
                    or self.runs.runs(run["project_id"], ("queued", "running"))):
                continue
            control_state = self.auto_control_state(run)
            if control_state in ("pending", "planned") and run["state"] == "delivered" and not self._arret_cout(run):
                continue  # Le contrôle autorisé est encore possible ; ne pas clore l'objectif pour l'instant.
            if why := self._arret_necessaire(run, control_state=control_state):
                self._note_objectif(run["id"], f"Enchaînement arrêté : {why}", fin=True)
                continue
            self._arret_suite.clear()
            self._fil_suite = threading.Thread(target=self._suivante, args=(run["id"],), name=f"suite-{run['id'][:8]}")
            self._fil_suite.start()
            return run["id"]
        return None

    @staticmethod
    def _arret_cout(run: dict) -> str:
        """Aucun nouvel engagement automatique sur un coût constaté ou non vérifiable."""
        if run.get("spent") and run.get("spent_unknown"):
            amount = f"{run['spent']:.12g}".replace(".", ",")
            return (f"la mission précédente a entraîné une dépense mesurée de {amount} € et une part de coût non vérifiable. "
                    "Les suivantes demandent votre accord.")
        if run.get("spent"):
            return "la mission précédente a entraîné une dépense. Les suivantes demandent votre accord."
        if run.get("spent_unknown"):
            return "le coût de la mission précédente n'est pas entièrement vérifiable. Les suivantes demandent votre accord."
        return ""

    def _arret_necessaire(self, run: dict, *, control_state=None) -> str:
        """Ce qui rend la main après une mission : jamais une suite bâtie sur un résultat que personne n'a accepté."""
        if run["state"] == "cancelled" and not self.engine.integrated(run["id"]):
            return "la mission précédente a été arrêtée."
        if cout := self._arret_cout(run):
            return cout
        if (control_state in ("blocked", "failed") and not self.advanced_review(run["id"], run=run)):
            return "le contrôle approfondi automatique n'a pas abouti. Une décision est nécessaire."
        accept, locked = self.engine.reserves(self.runs.run(run["id"]))
        if accept or locked:
            return "la mission précédente a été livrée avec des réserves : " + (locked + accept)[0][:300]
        return ""

    @contextmanager
    def _dossier_de(self, run: dict):
        """Le projet tel que la mission l'a laissé : le dossier s'il la contient déjà, sinon une copie de son résultat."""
        from enclosure import remove_tree
        from local_history import source

        if run["state"] == "cancelled" or self.engine.integrated(run["id"]) or run["head_sha"] == run["base_sha"]:
            yield run["root"]
            return
        folder = self.engine.work / ("suite-" + uuid4().hex[:8])
        self.engine.work.mkdir(parents=True, exist_ok=True)
        try:
            self.engine._git(self.engine.work, "clone", "--quiet", "--no-checkout", source(run["root"]), str(folder))
            self.engine._git(folder, "checkout", "--quiet", "--detach", run["head_sha"])
            yield str(folder)
        finally:
            remove_tree(folder)

    def _cadrer_suite(self, run: dict, objectif: dict) -> dict:
        """Le cadrage de la partie suivante : celui déjà payé s'il existe, sinon un seul nouveau."""
        from reflection import SANS_AVANCEE, voeu_cadrage

        # Cost may become known (or unknown) between the timer scan and this worker.
        if cout := self._arret_cout(self.runs.run(run["id"])):
            raise Arret(cout)
        idea, project_id = self._demande_suite(objectif), run["project_id"]
        lus = lambda: next((f for f in reversed(self.store.framings(project_id)) if f["idea"] == idea), None)
        if (found := lus()) is not None:
            return found
        choix = (idea, objectif["gratuit"] or "pas_consigne")
        if (voeu_cadrage(self.store, project_id, idea, None, choix)[0] or "") != objectif["gratuit"]:
            raise Arret("la consigne sur les IA gratuites ne se transmet pas sans ambiguïté.")
        # Même service, mais son propre arrêt : annuler une demande à l'écran ne touche pas la suite, ni l'inverse.
        atelier = copy.copy(self)
        atelier._reflection, atelier.essai_avant = self._arret_suite, False
        atelier._dire_reflexion = lambda dit: self.runs.event(run["id"], dit) if dit and dit.startswith(SANS_AVANCEE) else None
        atelier._adoption = lambda *args: None        # une branche nommée par la demande d'origine est déjà reprise
        with self._dossier_de(run) as root:
            atelier.reflect(project_id, root, idea, choix_gratuit=choix, partie=objectif["reste"][0])
        return lus()

    def _suivante(self, run_id: str) -> None:
        from agents import AgentError

        run = self.runs.run(run_id)
        objectif = run["tools"]["objectif"]
        partie = objectif["reste"][0]
        self._note_objectif(run_id, f"Cadrage de la mission suivante en cours : {partie}")
        try:
            framing = self._cadrer_suite(run, objectif)
            if self._arret_suite.is_set():
                return self._suspendre_suite(run_id, partie)
            payload = framing["payload"]
            if framing["decision"] is not None:
                why = "" if framing["decision"] == "approved" else "vous avez demandé une autre proposition."
            elif payload["questions"] or payload["missing_sources"] or not payload["acceptance"]:
                why = "elle attend votre réponse dans Demande : " + (
                    payload["questions"] or payload["missing_sources"] or ["critères d'acceptation absents"])[0][:300]
            elif not payload["lots"] and any(
                    note.startswith(('Consolidation locale déterministe', 'Cadrage incomplet', 'Cadrage de la suite incomplet'))
                    for note in payload.get('assumptions', []) + payload.get('proposal', [])):
                why = "le cadrage est incomplet, aucune réalisation antérieure n'est prouvée. À relire dans Demande."
            elif not payload["lots"]:
                # Annoncée deux fois, ou faite en chemin : le dire suffit, les autres parties n'ont pas à attendre.
                self._note_objectif(run_id, f"Partie jugée déjà réalisée, non lancée : {partie}", reste=objectif["reste"][1:],
                                    deja=[*objectif.get("deja", ()), partie], essais=0, a=0)
                return
            else:
                why = ""
            if why:
                # Répondre puis confirmer dans Demande reprend le même accord (_poursuivre) : « fin » n'est pas posé.
                self._note_objectif(run_id, f"La mission suivante ne part pas seule : {why}", a=float("1e12"))
                return
            if self.runs.runs(run["project_id"], ("queued", "running")):
                return            # une autre mission est partie entre-temps : le cadrage est gardé, à reprendre ensuite
            suivie = self.confirm(framing["id"], run["project_id"], run["root"], self.suggestion(run["project_id"], run["root"])[0],
                                  accord=objectif["accord"])
        except Arret as exc:
            return self._note_objectif(run_id, f"Enchaînement arrêté : {exc}", fin=True)
        except AgentError as exc:
            if exc.kind == "cancelled" or self._arret_suite.is_set():
                return self._suspendre_suite(run_id, partie)
            return self._reessayer(run_id, str(exc), exc.reset_at or exc.retry_at, exc.kind in ("quota", "unavailable", "transient"))
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            return self._reessayer(run_id, str(exc) or type(exc).__name__, None, False)
        except Exception as exc:
            # Une erreur interne ne doit pas faire mourir le fil et relancer sans diagnostic chaque minute.
            return self._reessayer(run_id, f"{type(exc).__name__}: {exc}", None, False)
        neuves = [s for s in suites(payload) if s not in objectif["reste"]]
        self._note_objectif(run_id, f"Mission suivante lancée seule : {partie}", fin=True)
        if neuves:
            self.runs.event(suivie, "Hors de votre accord, proposé mais jamais lancé seul : " + " ; ".join(neuves)[:900])

    def _suspendre_suite(self, run_id: str, partie: str) -> None:
        """Arrêt demandé, ou application fermée : dans le second cas, la suite reprend à la prochaine ouverture."""
        if not self.runs.run(run_id)["tools"]["objectif"].get("fin"):
            self._note_objectif(run_id, f"Cadrage interrompu, repris à la prochaine ouverture : {partie}")

    def _reessayer(self, run_id: str, why: str, at: float | None, passing: bool) -> None:
        objectif = self.runs.run(run_id)["tools"]["objectif"]
        if objectif.get("fin"):
            return
        essais = objectif.get("essais", 0) + 1
        if essais >= ESSAIS and not (passing and at):
            self._note_objectif(run_id, f"Enchaînement arrêté après {essais} cadrages manqués : {why[:400]}", fin=True)
            return
        quand = max(at + 60 if at else 0, time.time() + (60 if at else ATTENTE_S * 2 ** (essais - 1)))
        self._note_objectif(run_id, f"La mission suivante sera cadrée de nouveau le {time.strftime('%d/%m à %H:%M', time.localtime(quand))} : "
                            f"{why[:400]}", essais=essais, a=quand)
