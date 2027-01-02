"""Reporting, summaries, explanations and decision cards for CoordinationService (extracted from coordination.py)."""
from __future__ import annotations




import re







import time



class CoordinationReportsMixin:
    """Mixin grouping run reports, summaries, explanations and user decision cards."""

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
        reserve_controlee = self._reserve_controlee(run, steps)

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

            ("Réserves que vous avez acceptées", acceptes, "text_secondary" if joined else "status_wait", "Toujours présentes, livrées avec votre accord."),

            ("À vérifier", verifier, "status_wait", "Ni confirmé ni démenti par les tests : à voir à l'usage. Ce ne sont pas des défauts constatés."),

            ("Remarques", remarques, "text_secondary",
             "Points classés comme remarques ; la réserve de cette mission reste à traiter avant intégration." if reserve_controlee else
             "Rien ici n'empêche d'utiliser le résultat."),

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

        if reserve_controlee:
            action = "Contrôle acquis, mais la réserve n'est pas levée : une correction est à préparer."
        elif etat in ("attention", "suspended"):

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

            action = "Votre décision d'intégration reste attendue. Si l'écart avec votre demande vous gêne, faites-en une nouvelle demande."

        else:

            action = ("Aucune correction bloquante. Votre décision d'intégration reste attendue."
                      + (" Des points restent à vérifier à l'usage." if verifier else ""))

        zero = self.zero_blocage(run, n) and not attente      # le vert exige les trois faits, jamais le seul décompte

        return {"phrase": phrase, "action": action, "zero_vert": zero,

                # Une réserve acceptée sur un résultat intégré est un fait de l'historique : vert, sans décompte de blocage.
                "ton": "text_secondary" if etat == "cancelled" else "accent" if en_cours and n else "status_alert" if n and not joined else "status_wait" if n or etat == "attention" or (acceptes and not joined) else "status_ok" if zero or (acceptes and joined and not attente) else "text_secondary",

                "groupes": [{"titre": t, "lignes": v, "ton": ton, "sens": sens, "ouvert": t == "À régler"} for t, v, ton, sens in groupes if v],

                "controles": [f"Contrôle {k} par {self.agent_label(c['agent']) if c['agent'] else 'une IA'} : {'approuvé' if c['verdict'] == 'approved' else 'corrections demandées'}, "

                              f"{plural(len(c['constats']), 'constat')}." for k, c in enumerate(self.engine._controls(run), 1)]}



    @staticmethod
    def analyse_seule(run: dict) -> bool:
        plan = run.get("plan") or []
        return bool(run.get("base_sha") and run.get("head_sha") == run["base_sha"]
                    and plan and all(isinstance(s, dict) and s.get("changes_files") is False for s in plan))

    def resultats_analyse(self, run: dict) -> list[dict]:
        """Restitutions effectivement conservées, jamais une déduction du seul état Git."""
        from agents import redact_secrets
        return [{"titre": s["title"], "texte": redact_secrets(s["detail"]["text"])}
                for s in self.runs.steps(run["id"])
                if s["kind"] == "analysis" and s["state"] == "completed"
                and isinstance(s.get("detail"), dict)
                and isinstance(s["detail"].get("text"), str) and s["detail"]["text"].strip()]

    @staticmethod
    def extrait_analyse(texte: str, limite: int = 1500) -> str:
        """Extrait fidèle : préférer les conclusions, limites et travaux restants déjà nommés.
        Le texte complet reste disponible, sans synthèse inventée ni nouvel appel IA."""
        titres = list(re.finditer(r"(?m)^\s*#{1,6}\s+([^\n]+)$", texte))
        sections = [texte[t.start():titres[n+1].start() if n+1 < len(titres) else len(texte)].strip()
                    for n,t in enumerate(titres)
                    if re.search(r"lacune|r[ée]serve|limite|conclusion|recommandation|restant|suite|priorit", t.group(1), re.I)]
        extrait = "\n\n".join(sections) if sections else texte.strip()
        if len(extrait) > limite:
            coupe = extrait.rfind("\n", 0, limite)
            extrait = extrait[:coupe if coupe > limite//2 else limite].rstrip() + "\n… (texte complet disponible)"
        return extrait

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

        if self.analyse_seule(run):
            analyses = self.resultats_analyse(run)
            relu = bool((run.get("review") or {}).get("agent"))
            return {"ton": "status_wait" if not relu or not analyses else "text_secondary",
                    "titre": "Analyse terminée, sans modification" if analyses else "Analyse sans résultat enregistré",
                    "resultat": "Les constats sont présentés ci-dessous. Aucun fichier modifié." if analyses else "Aucun constat exploitable n'a été conservé.",
                    "points": [] if relu else [("Les conclusions n'ont pas fait l'objet d'un contrôle indépendant.", "status_wait")],
                    "volet": "Résultat de l’analyse",
                    "suite": "Consultez les constats et préparez leur rattachement à Structure." if analyses else "Vérifiez le déroulement de la mission avant de considérer la demande satisfaite."}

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

            # Acceptée : un fait, pas une action. Orange seulement tant que la livraison attend encore l'intégration.
            points.append((f"Réserves que vous avez acceptées : {len(acceptees)}.", "text_secondary" if self.engine.integrated(run["id"]) else "status_wait"))

        if not run["review"]:

            points.append(("Aucun contrôle n'a relu ce résultat.", "status_wait"))

        elif vu.get("borne"):

            points.append((f"Relu par {vu['agent']} : contrôle de portée limitée, niveau avancé non démontré.", "status_wait"))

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

            # Intégrée et acceptée : verte, même avec une réserve historique. Orange ou rouge seulement pour un point réel non accepté.
            accord = bool(acceptees) and not rouge and not doutes
            titre = "Intégrée à votre projet" + (", avec des réserves" if rouge else ", à vérifier à l'usage" if doutes else
                                                 f", réserve{'s' * (len(acceptees) > 1)} acceptée{'s' * (len(acceptees) > 1)}" if acceptees else "")
            ton = "status_ok" if accord or not (rouge or acceptees or doutes) else "status_wait"

            suite = "Aucune action requise." + (" Sur le dépôt distant, elle reste à fusionner séparément." if sent else "")
            publication = self.publication_status(run)
            if publication:
                # The network action is not a quality reserve. Keep the local
                # integration verdict (and its existing technical reserves).
                suite = publication["message"]
                if publication["status"] in ("failed", "blocked"):
                    suite = "Intégrée localement, envoi à reprendre. " + suite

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

                "independant": bool((run["review"] or {}).get("independent")),
                "a_approfondir": not self.advanced_review(run_id, run=run), "attente": self.etat_controle(run_id)}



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

            from method import short
            dit = short(message, 160)

        else:

            return message, ""

        return dit + (" Le travail déjà terminé est conservé." if run["head_sha"] != run["base_sha"] else ""), message



    @staticmethod

    def reserves_simples(run: dict, reserves: list[str]) -> list[str]:

        """Chaque réserve par ce que l'utilisateur subirait, dans le même ordre ; à défaut, son texte d'origine."""

        effets = {f"{i['file']} : {i['description']}": i["consequence"] for i in (run["review"] or {}).get("issues", []) if (i.get("consequence") or "").strip()}

        return [effets.get(r) or r.replace("Critère non atteint : ", "Demande non remplie : ", 1) for r in reserves]



    QUIET_S = 180.0  # au-delà, l'absence de signe est dite au lieu d'une activité supposée



    @staticmethod
    def _reserve_controlee(run: dict, steps: list[dict]) -> bool:
        """A paused result explicitly kept for correction after an exact advanced review."""
        from orchestrator import advanced_review_for
        message = run.get("message", "")
        return bool(run["state"] == "suspended" and not run.get("waiting") and not run.get("resume_at")
                    and not message.startswith("À votre demande") and "réserve" in message.casefold()
                    and "correction à autoriser" in message.casefold() and (run.get("review") or {}).get("issues")
                    and advanced_review_for(run, steps))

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

                from orchestrator import CLOSED

                when = time.strftime("%d/%m à %H:%M", time.localtime(run["resume_at"]))

                dit, entier = self.abrege(run)

                when = "Reprend seule, application ouverte" if run["message"] == CLOSED else f"Reprise automatique le {when}"

                return {"kind": "attente", "title": when, "live": False, "action": "Aucune", "entier": entier,

                        "lines": [dit, "L'application doit rester ouverte. Aucun crédit payant ne sera utilisé."]}

            if run["waiting"] and run["auto_resume"]:

                dit, entier = self.abrege(run)
                from agents import ADVANCED
                from orchestrator import advanced_review_for, collection_proved, launched, tally, verification_finished
                tests = run.get("tests") or {}
                results = tests.get("results") or []
                waiting = run["waiting"]
                # A verified check on the produced commit is not a delivery.
                # Say what is acquired while preserving the independent gate.
                if (waiting.get("level") == ADVANCED and waiting.get("write") is False
                        and run.get("head_sha") and run.get("head_sha") != run.get("base_sha")
                        and tests.get("commit") == run["head_sha"] and results
                        and any(not r.get("tool") and launched(r) for r in results)
                        and all(r.get("status") == "passed" and (verification_finished(r) or collection_proved(r)) for r in results)
                        and not advanced_review_for(run, steps)):
                    mesure = tally(results[0])[0] if len(results) == 1 else ""
                    preuve = (f"Tests de la mission : {mesure} sur la copie." if mesure
                              else f"{len(results)}/{len(results)} commandes de vérification réussies sur la copie.")
                    return {"kind": "attente", "title": "Tests réussis · contrôle indépendant en attente", "live": False,
                            "entier": entier, "action": "Aucune",
                            "lines": [preuve + " Le résultat n'est pas intégré au projet.",
                                      "La mission repartira seule dès qu'une IA autorisée et assez compétente le permettra."]}

                return {"kind": "attente", "title": "Attend une IA disponible et assez compétente", "live": False, "entier": entier,

                        "action": "Aucune", "lines": [dit, "La mission repartira seule dès qu'une IA autorisée le permettra."]}

            asked = message.startswith("À votre demande")
            review = run.get("review") or {}
            if self._reserve_controlee(run, steps):
                vu = self.controle(run)
                criteria = len(vu["remplis"]) + len(vu["ouverts"])
                proof = f"Contrôle de {vu['agent']} : {len(vu['remplis'])}/{criteria} critères atteints." if criteria else f"Contrôle de {vu['agent']} obtenu."
                if vu["tests"]:
                    proof += f" {'Au moins ' if vu.get('tests_minimum') else ''}{vu['tests']} tests réussis."
                issues = [self._dit(i) for i in review["issues"][:2]]
                return {"kind": "suspension", "title": "Contrôle approfondi obtenu · réserve à traiter", "live": False,
                        "action": "Préparer une correction", "entier": message,
                        "lines": [proof, *issues, "Résultat conservé, non intégré. Demandez une correction de ce point dans Projet avant intégration ; Reprendre ne garantit pas de traiter cette remarque."]}

            if message.startswith("Avant toute modification, les tests échouent déjà"):   # mission d'une version antérieure

                message = ("Des tests échouaient déjà avant la mission. Ils ne la bloquent plus : cliquez sur Reprendre, "

                           "le coordinateur les distinguera de ses propres erreurs.")

            dit, entier = self.abrege({**run, "message": message})

            return {"kind": "suspension" if asked else "blocage", "live": False, "action": "Reprendre", "entier": entier,

                    "title": "Suspendue" if asked else "Arrêtée par un obstacle", "lines": [dit]}

        if state == "attention":

            from .coordination import CoordinationService
            rapproche = (getattr(self, 'rapprochement', None) or (lambda r: CoordinationService.rapprochement(self, r)))(run)

            if dit := getattr(self, 'dit_rapprochement', CoordinationService.dit_rapprochement)(rapproche):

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

        from orchestrator import Orchestrator, collected_only, collection_proved, cut_text, incomplete_text, launched, slower, timed_out, verification_finished



        detail = step["detail"] or {}

        results = detail.get("results") or []

        rates = [r for r in results if r["status"] not in ("passed", "ready")
                 or r["status"] == "passed" and not (verification_finished(r) or collection_proved(r))
                 and (step["kind"] != "baseline" or not collected_only(r))]

        if step["state"] in ("completed", "skipped") and detail.get("resume") and step["kind"] in ("baseline", "tests"):

            if rates and all(not launched(r) for r in rates):

                collecte = any(collected_only(r) and r["status"] in ("failed", "timeout") for r in rates)

                titre = "Collecte incomplète" if collecte else "Lancement impossible"

                return titre, "status_alert", detail["text"]

            if not rates and not any(launched(r) for r in results):

                if results and all(collection_proved(r) for r in results):
                    return "Collecte demandée réussie", "status_ok", detail["text"]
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
            non_etablie = next((r for r in rates if not verification_finished(r)), None)
            if non_etablie is not None:
                motif = ("isolation impossible" if non_etablie.get("enceinte") else
                         "accès nécessaire indisponible" if non_etablie.get("droits") else
                         incomplete_text(non_etablie) if non_etablie.get("incomplet")
                         or non_etablie["status"] in ("passed", "timeout") else
                         "résultat contradictoire ou lancement non attesté")
                return ("Mesure initiale non établie", "status_alert",
                        f"Vérification d'origine : {motif}. Aucune comparaison d'origine ne peut en être déduite. {suite}")

            return ("Déjà présent avant", "status_wait", f"Constaté avant toute modification : la mission n'en est pas la cause. {suite}")

        corrige = next((s["state"] for s in steps if s["kind"] == "correction"), "")

        correction = "Correction automatique en cours. " if corrige == "running" else (

            "Si nécessaire, une correction automatique suivra. " if etat == "running" else "")

        if demande:

            return ("Corrections demandées", "status_wait", f"Le contrôle a relevé des points à corriger. {correction}{suite}")

        verdicts = [(r, self.engine._verdict(run, r)) for r in rates]

        neufs = [r for r, v in verdicts if r.get("nouveaux") or "de plus" in v and not v.startswith("aucun")]

        lents = [r for r in rates if slower(r)]

        coupes = Orchestrator._cut({"tests": {"results": rates}})

        flous = [r for r, v in verdicts if r not in neufs + lents + coupes and not v.startswith("aucun")]

        if neufs:

            noms = sum(len(r.get("nouveaux") or [1]) for r in neufs)

            return ("Nouvel échec" if noms == 1 else "Nouveaux échecs", "status_alert", f"Apparu pendant la mission, absent avant. {correction}{suite}")

        if lents:

            return ("Plus lent qu'avant", "status_alert", f"Vérification {cut_text(lents[0])} : écart démontré. {correction}{suite}")

        if flous and all(r.get("origine_non_verifiee") for r in flous):

            return ("Comparaison non établie", "status_alert",
                    "Les échecs restent visibles, mais leur origine n'est pas prouvée. Aucune correction automatique sur ces seuls constats. " + suite)

        if flous:

            return ("Échec constaté", "status_alert", f"Origine non établie : la comparaison avec l'état d'avant n'est pas possible. {correction}"

                    + ("La mission a été livrée avec ce doute : lisez « Résultat du contrôle »." if etat == "delivered" else suite))

        if coupes:

            return ("Vérification incomplète", "status_alert", f"Vérification {incomplete_text(coupes[0])}. Aucune correction automatique "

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

        from .coordination import CoordinationService
        rapproche = (getattr(self, 'rapprochement', None) or (lambda r: CoordinationService.rapprochement(self, r)))(run)

        etabli = bool(getattr(self, "dit_rapprochement", CoordinationService.dit_rapprochement)(rapproche)) and not rapproche.get("erreur")

        resolue = etabli and bool(rapproche.get("resolue"))

        leves = {e["id"] for e in rapproche.get("leves", [])} if etabli else set()



        def leve(c: dict) -> bool:

            return resolue or telemetrie._gap_id("critère", " ".join(str(c.get("criterion", "")).split()).casefold()) in leves



        ouverts = [c for c in review.get("criteria", []) if c["status"] == "unmet" and not leve(c)]

        enlise = self.engine.stalled(run)

        points = [] if resolue else [i.get("consequence") or i["description"] for i in review.get("issues", []) if i["severity"] == "blocking"]

        points += [f"Demande non remplie : {c['criterion']}" for c in ouverts]

        from orchestrator import cut_text, incomplete_text, slower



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

            situation = f"Le travail est fait, mais sa vérification est incomplète : {incomplete_text(coupes[0])}."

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
                                         + ("D'ici là, « Intégrer au projet » reste bloqué : la vérification est incomplète."
                                            if coupes else "L'origine des échecs reste à établir."))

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

        self._arret_suite.set()      # le cadrage d'une suite reprendra à la prochaine ouverture

        for thread, control in self._active.values():

            if thread.is_alive():

                control.suspend(closing=True)

        deadline = time.monotonic() + timeout_s

        for thread, _ in self._active.values():

            thread.join(max(0.0, deadline - time.monotonic()))

        if self._fil_suite is not None:

            self._fil_suite.join(max(0.0, deadline - time.monotonic()))

            if self._fil_suite.is_alive():

                return False

        return not any(thread.is_alive() for thread, _ in self._active.values())


