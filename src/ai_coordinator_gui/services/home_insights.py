"""Synthèse déterministe d'accueil V0.3 — zéro progression fictive, zéro faux feu vert."""

from __future__ import annotations

from ..models import (
    BlockerItem,
    BusinessProgressSummary,
    ContextualSuggestion,
    PriorityItem,
    ProjectHomeSummary,
    ProjectLiveSnapshot,
    TechnicalReadinessSummary,
)


def build_project_home_summary(
    snapshot: ProjectLiveSnapshot | None,
    *,
    executor_available: bool,
    scoping_available: bool,
    agents_available: bool,
    saved_intent_draft: str,
    all_projects_count: int,
) -> ProjectHomeSummary:
    """Construit le récapitulatif d'accueil strictement à partir des faits locaux."""
    business_progress = BusinessProgressSummary(
        available=scoping_available,
        percent=None,
        label="Non raccordé" if not scoping_available else "En attente de données",
        detail=(
            "Aucune donnée fictive affichée"
            if not scoping_available
            else "Établissez la feuille de route du projet pour suivre ses étapes."
        ),
    )

    if snapshot is None:
        tech_readiness = TechnicalReadinessSummary(
            analyzed=False,
            completed_steps=0,
            total_steps=4,
            percent=None,
            label="En attente d'analyse (—)",
            steps=(
                ("Configuration validée", False),
                ("Dépôt propre et aligné", False),
                ("Vérification exécutée", False),
                ("Dernier résultat conforme", False),
            ),
        )
        blockers: list[BlockerItem] = []
        if not executor_available:
            blockers.append(
                BlockerItem(
                    blocker_id="executor_missing",
                    title="Moteur local en attente",
                    detail=(
                        "Ajoutez le paquet de l'exécuteur local à PYTHONPATH "
                        "pour activer les vérifications automatisées."
                    ),
                    target_view="quality",
                )
            )
        return ProjectHomeSummary(
            snapshot=None,
            technical_readiness=tech_readiness,
            business_progress=business_progress,
            workstreams_headline="En attente d'analyse",
            workstreams_detail="Enregistrez un projet pour consulter ses contrôles et rapports réels.",
            workstreams_available=False,
            agents_headline="Raccordé" if agents_available else "Non raccordé",
            agents_detail=(
                "Consultez l'écran Agents pour les disponibilités mesurées." if agents_available
                else "Aucun connecteur d'agents ni de quotas n'est raccordé."
            ),
            agents_available=agents_available,
            priorities=(
                PriorityItem(
                    level="high",
                    title="Ajouter un premier projet local",
                    detail="Associez un fichier de configuration externe pour lancer l'analyse.",
                    target_view="projects",
                    action_id="open_projects",
                ),
            ),
            blockers=tuple(blockers),
            blockers_analyzed=False,
            blockers_empty_message="Analyse requise avant de vérifier les blocages.",
            suggestions=(
                ContextualSuggestion(
                    suggestion_id="add_first_project",
                    title="Ajouter un projet",
                    reason="Aucun projet local n'est encore enregistré.",
                    target_view="projects",
                    action_id="open_projects",
                    tone="primary",
                ),
                ContextualSuggestion(
                    suggestion_id="open_modules",
                    title="État des modules",
                    reason="Consulter les sources raccordées ou en attente.",
                    target_view="scoping",
                    tone="neutral",
                ),
            ),
            saved_intent_draft=saved_intent_draft,
            scoping_available=scoping_available,
            technical_details={
                "Moteur local": "Prêt" if executor_available else "En attente (absent de PYTHONPATH)",
                "Cadrage et missions": "Raccordé" if scoping_available else "Non raccordé",
                "Agents et quotas": "Raccordé" if agents_available else "Non raccordé",
                "Projets enregistrés": str(all_projects_count),
            },
            all_projects_count=all_projects_count,
        )

    # Un projet existe : préparation technique calculée uniquement sur 4 faits locaux vérifiés
    cfg_ok = bool(snapshot.validation.valid)
    # Un TOML de projet (pyproject.toml) n'est pas une configuration d'exécuteur.
    sans_config = (not snapshot.project.config_path
                   or snapshot.validation.est_config_projet)
    repo_clean = bool(
        cfg_ok
        and snapshot.git_error is None
        and not snapshot.git_dirty_entries
        and (
            not snapshot.git_branch
            or not snapshot.validation.branch
            or snapshot.git_branch == snapshot.validation.branch
        )
    )
    has_run = snapshot.report_count > 0 or snapshot.last_tested_commit is not None
    last_clean_pass = (
        snapshot.last_status == "passed"
        and not snapshot.suspended
        and not snapshot.cleanup_failed
    )
    etapes_executeur = (
        ("Configuration de l'exécuteur", cfg_ok),
        ("Vérification exécutée", has_run),
        ("Dernier résultat conforme", last_clean_pass),
    )
    if cfg_ok:
        steps = (
            ("Configuration validée", cfg_ok),
            ("Dépôt propre et aligné", repo_clean),
            ("Vérification exécutée", has_run),
            ("Dernier résultat conforme", last_clean_pass),
        )
        executeur_requis: tuple[tuple[str, bool], ...] = ()
        libelle = f"{sum(1 for _, d in steps if d)} / {len(steps)} étapes vérifiées"
    else:
        # Sans exécuteur, seules les vérifications du projet s'appliquent ;
        # celles de l'exécuteur restent visibles à part.
        steps = (
            ("Dossier du projet renseigné",
             bool(snapshot.project.root_path or snapshot.project.config_path)),
            ("Dépôt Git lu", bool(snapshot.project.git_commit or snapshot.git_commit)),
        )
        executeur_requis = etapes_executeur
        libelle = f"{sum(1 for _, d in steps if d)} / {len(steps)} étapes projet vérifiées"
    completed = sum(1 for _, done in steps if done)
    percent = round((completed / len(steps)) * 100) if steps else None
    tech_readiness = TechnicalReadinessSummary(
        analyzed=True,
        completed_steps=completed,
        total_steps=len(steps),
        percent=percent,
        label=libelle,
        steps=steps,
        executor_configured=cfg_ok,
        executor_steps=executeur_requis,
    )

    if cfg_ok:
        cmd_n = len(snapshot.validation.command_ids)
        work_headline = f"{cmd_n} contrôle(s) · {snapshot.report_count} rapport(s)"
        work_detail = "Chiffres réels de l'exécuteur local (missions du dépôt principal non raccordées)."
    elif sans_config:
        work_headline = "Découverte et analyse seules"
        work_detail = "Aucune configuration d'exécuteur : les vérifications automatiques ne sont pas disponibles."
    else:
        work_headline = "Configuration invalide"
        work_detail = "Impossible de lire les contrôles configurés."

    blockers: list[BlockerItem] = []
    if not executor_available:
        blockers.append(
            BlockerItem(
                blocker_id="executor_missing",
                title="Moteur local en attente",
                detail="Les vérifications restent désactivées tant que le moteur local est absent.",
                target_view="quality",
            )
        )
    if not cfg_ok and not sans_config:
        blockers.append(
            BlockerItem(
                blocker_id="config_invalid",
                title="Configuration invalide",
                detail=snapshot.validation.error or "Le fichier de configuration est refusé.",
                target_view="projects",
            )
        )
    if snapshot.suspended:
        detail = (
            "Un précédent cycle a signalé un échec de nettoyage."
            if snapshot.cleanup_failed
            else "La précédente exécution a été interrompue sans confirmation du nettoyage."
        )
        blockers.append(
            BlockerItem(
                blocker_id="cleanup_suspended",
                title="Reprise automatique suspendue",
                detail=detail + " Une vérification humaine est requise avant toute reprise.",
                target_view="quality",
                requires_explicit_confirmation=True,
            )
        )
    if snapshot.git_error:
        blockers.append(
            BlockerItem(
                blocker_id="git_error",
                title="Lecture du dépôt impossible",
                detail=snapshot.git_error,
                target_view="projects",
            )
        )
    if snapshot.last_status == "concurrent_change":
        blockers.append(
            BlockerItem(
                blocker_id="concurrent_change",
                title="Modification concurrente détectée",
                detail="Le dépôt a été modifié pendant la dernière vérification.",
                target_view="quality",
            )
        )
    if snapshot.locked:
        blockers.append(
            BlockerItem(
                blocker_id="locked",
                title="Vérification en cours",
                detail="Un verrou actif protège actuellement ce projet.",
                target_view="quality",
            )
        )

    priorities: list[PriorityItem] = []
    if not cfg_ok and not sans_config:
        priorities.append(
            PriorityItem(
                level="high",
                title="Corriger la configuration du projet",
                detail="Contrôlez le chemin et l'isolation hors du dépôt surveillé.",
                target_view="projects",
            )
        )
    elif sans_config:
        priorities.append(
            PriorityItem(
                level="low",
                title="Configurer l'exécuteur (optionnel)",
                detail="La découverte et l'analyse fonctionnent sans TOML ; ajoutez-en un pour lancer des vérifications.",
                target_view="projects",
            )
        )
    elif snapshot.suspended:
        priorities.append(
            PriorityItem(
                level="high",
                title="Examiner la pause de sécurité",
                detail="Vérifiez qu'aucun processus ne tourne encore avant de reprendre.",
                target_view="quality",
                action_id="force_resume_prompt",
            )
        )
    elif snapshot.last_status in {"failed", "error"}:
        priorities.append(
            PriorityItem(
                level="high",
                title="Lire le dernier rapport en échec",
                detail="Identifiez la cause avant de relancer un cycle.",
                target_view="quality",
            )
        )
    elif snapshot.last_status == "concurrent_change":
        priorities.append(
            PriorityItem(
                level="medium",
                title="Confirmer l'état du dépôt",
                detail="Relancez une simulation pour revalider le commit courant.",
                target_view="quality",
                action_id="dry_run",
            )
        )

    if cfg_ok and snapshot.git_dirty_entries:
        priorities.append(
            PriorityItem(
                level="medium",
                title="Nettoyer les modifications locales",
                detail=f"{len(snapshot.git_dirty_entries)} élément(s) non validé(s) dans le dépôt.",
                target_view="projects",
            )
        )
    if (
        cfg_ok
        and snapshot.git_branch
        and snapshot.validation.branch
        and snapshot.git_branch != snapshot.validation.branch
    ):
        priorities.append(
            PriorityItem(
                level="medium",
                title="Vérifier la branche active",
                detail=(
                    f"Actuelle : « {snapshot.git_branch} » · "
                    f"Attendue : « {snapshot.validation.branch} »."
                ),
                target_view="projects",
            )
        )
    if cfg_ok and not has_run and not snapshot.suspended:
        priorities.append(
            PriorityItem(
                level="medium",
                title="Lancer une première simulation",
                detail="Aucun rapport n'a encore été généré pour ce projet.",
                target_view="quality",
                action_id="dry_run",
            )
        )
    if not priorities:
        priorities.append(
            PriorityItem(
                level="info",
                title="Suivi prêt",
                detail="Le projet est propre et la dernière vérification est conforme.",
                target_view="quality",
            )
        )

    suggestions: list[ContextualSuggestion] = []
    if not cfg_ok and not sans_config:
        suggestions.append(
            ContextualSuggestion(
                suggestion_id="fix_config",
                title="Corriger la configuration",
                reason="La validation locale a signalé une anomalie.",
                target_view="projects",
                tone="danger",
            )
        )
    elif sans_config:
        suggestions.append(
            ContextualSuggestion(
                suggestion_id="discover_project",
                title="Explorer le projet sans exécuteur",
                reason="Découverte et analyse du dossier restent disponibles.",
                target_view="projects",
                tone="neutral",
            )
        )
    elif snapshot.suspended:
        suggestions.append(
            ContextualSuggestion(
                suggestion_id="review_suspension",
                title="Examiner la suspension",
                reason="Reprise manuelle explicite requise.",
                target_view="quality",
                action_id="force_resume_prompt",
                tone="danger",
            )
        )
    elif not has_run and executor_available:
        suggestions.append(
            ContextualSuggestion(
                suggestion_id="first_dry_run",
                title="Lancer une simulation",
                reason="Contrôle initial sans modification.",
                target_view="quality",
                action_id="dry_run",
                tone="primary",
            )
        )
    elif executor_available and not snapshot.locked:
        suggestions.append(
            ContextualSuggestion(
                suggestion_id="run_cycle",
                title="Lancer une vérification",
                reason="Exécute un cycle complet local.",
                target_view="quality",
                action_id="run_once",
                tone="primary",
            )
        )

    if snapshot.report_count > 0:
        suggestions.append(
            ContextualSuggestion(
                suggestion_id="open_reports",
                title="Consulter le dernier rapport",
                reason=f"{snapshot.report_count} rapport(s) disponible(s).",
                target_view="quality",
                tone="neutral",
            )
        )
    suggestions.append(
        ContextualSuggestion(
            suggestion_id="manage_projects",
            title="Ouvrir les détails du projet",
            reason="Configuration, responsable et dépôt.",
            target_view="projects",
            tone="neutral",
        )
    )

    blockers_analyzed = cfg_ok and snapshot.git_error is None
    if blockers_analyzed:
        empty_msg = "Aucun blocage détecté sur ce projet."
    elif sans_config:
        empty_msg = "Vérifications automatiques non configurées : elles sont facultatives et ne se lancent pas."
    elif not cfg_ok:
        empty_msg = "Analyse incomplète : la configuration doit être corrigée."
    else:
        empty_msg = "Analyse incomplète : la lecture du dépôt a échoué."

    tech: dict[str, str] = {
        "Identifiant projet": snapshot.project.project_id,
        "Dossier du projet": snapshot.project.root_path or snapshot.project.location or "Non renseigné",
        # Des champs vides ne s'affichent pas : sans contrôle programmé, il n'y a ni dépôt surveillé ni verrou.
        "Contrôles programmés": "Configurés" if cfg_ok else "Non configurés (facultatifs, les missions s'en passent)",
        **({"Dépôt surveillé": snapshot.validation.repo_path or "—",
            "Branche attendue / active": f"{snapshot.validation.branch or '—'} / {snapshot.git_branch or '—'}",
            "Commit HEAD": snapshot.git_commit or "—",
            "Dernier commit vérifié": snapshot.last_tested_commit or "—",
            "Empreinte des commandes": snapshot.validation.commands_fingerprint or "—",
            "Verrou actif": "Oui" if snapshot.locked else "Non"} if cfg_ok else {}),
        "Lancement des tests": "Prêt" if executor_available else "En attente (moteur local introuvable)",
        "Cadrage et missions": "Raccordé" if scoping_available else "Non raccordé",
        "Agents et quotas": "Raccordé" if agents_available else "Non raccordé",
    }

    return ProjectHomeSummary(
        snapshot=snapshot,
        technical_readiness=tech_readiness,
        business_progress=business_progress,
        workstreams_headline=work_headline,
        workstreams_detail=work_detail,
        workstreams_available=cfg_ok,
        agents_headline="Raccordé" if agents_available else "Non raccordé",
        agents_detail=(
                "Consultez l'écran Agents pour les disponibilités mesurées." if agents_available
                else "Aucun connecteur d'agents ni de quotas n'est raccordé."
            ),
        agents_available=agents_available,
        priorities=tuple(priorities),
        blockers=tuple(blockers),
        blockers_analyzed=blockers_analyzed,
        blockers_empty_message=empty_msg,
        suggestions=tuple(suggestions[:3]),
        saved_intent_draft=saved_intent_draft,
        scoping_available=scoping_available,
        technical_details=tech,
        all_projects_count=all_projects_count,
    )
