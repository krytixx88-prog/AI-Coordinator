# Matrice de conformité V1

État au 23 décembre 2026, branche `developpement`. **La V1 n'est pas terminée** : elle ne le sera qu'après
la validation finale de l'utilisateur.

| Signe | Sens |
|---|---|
| **Réel** | Constaté avec une vraie IA, un vrai service ou un vrai projet |
| **Testé** | Tests automatisés réussis, avec des agents simulés si nécessaire |
| **Codé** | Écrit, sans preuve suffisante |
| **Non** | Non satisfait |

Une ligne « Testé » n'est pas une validation réelle.

## Lot 1 — Espace projet et huit actions
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Demande libre, missions, résultats et outils au même endroit | Testé | `test_parcours_complet`, écran contrôlé sur une copie des données de l'utilisateur | `dashboard_view.py`, `main_window.py` | |
| Huit actions qui préparent une demande, sans IA avant l'envoi | Testé | `test_une_action_prepare_la_demande_sans_appeler_d_ia` | `workspace.py`, `scoping_view.py` | |
| Faits réunis sans IA et transmis | Réel (deux actions sur huit) | Journal de TASKS.md | `workspace.py` | Audit et contrôle du code observés avec une vraie IA ; six à essayer |
| Tests mesurés avant la demande, après accord | Testé | `test_les_tests_sont_mesures_avant_la_demande` | `orchestrator.py`, `coordination.py` | |
| Aucun parcours d'exécution parallèle | Testé | Même cadrage et même confirmation que la demande libre | `coordination.py` | |

## Lot 2 — Catalogue actif et recherche d'outils
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Le catalogue influence le raisonnement | Réel | Claude a écarté Ruff, refusé au catalogue, alors que la demande le réclamait | `toolbox.py`, `framing.py` | |
| Un refus s'impose jusqu'à la livraison | Réel | Mission du 23/12 : Ruff absent du résultat ; `test_catalogue_tools_really_run_and_refused_ones_are_corrected` | `orchestrator.py` | |
| Un outil validé est réellement lancé | Réel | compileall lancé avant et après deux missions réelles ; `test_a_validated_local_program_becomes_a_real_command` | `toolbox.py` | Quatre contrôles connus seulement |
| Choix selon technologies, autorisations et présence sur le poste | Testé | `test_offers_only_relevant_tools` | `toolbox.py` | |
| Recherche publique gratuite, mots généraux seulement | Réel | Recherche GitHub : cinq candidats, aucune erreur | `veille.py` | |
| Licence, sécurité, maturité, maintenance vérifiées | Réel | Même recherche | `veille.py`, `workspace_dialogs.py` | |
| Coût et compatibilité Windows vérifiés avant proposition | Codé | Affichés « inconnu » tant que personne ne les a vérifiés | `toolbox.py` | L'API GitHub ne les fournit pas |
| Aucune installation automatique | Testé | Aucune commande d'installation dans le code | `toolbox.py` | |

## Lot 3 — Nettoyage sécurisé et réversible
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Analyse en lecture seule | Réel | FICSIT AI analysé en 4,9 s, non modifié | `cleanup.py` | |
| Travail récent, secrets et environnements protégés | Testé | `test_doubt_protects` ; défaut trouvé sur FICSIT AI puis corrigé | `cleanup.py` | |
| Choix ligne par ligne, quarantaine, restauration à l'identique | Testé | `test_quarantine_never_claims_more_than_it_did`, `test_quarantine_restores_identically_and_deletes_only_on_second_decision` | `cleanup.py` | Fichiers réels sur disque, projet d'essai |
| Contenu d'un dossier protégé jugé élément par élément | Réel | FICSIT AI : 19 sauvegardes de compilation repérées, 1,2 Go ; `test_a_secret_protects_its_folder_but_not_everything_beside_it` | `cleanup.py` | |
| Élément modifié, utilisé ou protégé laissé en place | Testé | `test_changed_protected_or_tracked_elements_are_left_alone`, `test_an_element_in_use_stays_in_place` | `cleanup.py` | |
| Branches : preuve d'intégration exigée, retour possible | Testé | `test_branches_need_proof_and_come_back` | `cleanup.py` | |
| Nettoyage d'un projet réel | Non | | | Attend le choix de l'utilisateur sur FICSIT AI |

## Lot 4 — Fondations méthodologiques
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Sept phases communes, état calculé et jamais déclaré | Testé | `test_phases_are_measured_not_declared` | `method.py`, `dashboard_view.py` | |
| Projet nouveau initialisé intelligemment | Réel | Dossier vide devenu un projet testé : huit éléments de référentiel ; `test_an_empty_folder_without_git_becomes_a_tested_project` | `method.py`, `framing.py` | |
| Projet existant pris en charge | Réel | FICSIT AI : sept éléments tirés de sa feuille de route et de ses règles | `method.py` | Éléments proposés pour FICSIT AI, à confirmer par l’utilisateur |
| Architecture, technologies et documentation proportionnées | Réel | Règles données au coordinateur | `method.py` | Jugement de l'IA, à confirmer par l'usage |
| Git et GitHub facultatifs, fonctionnement local | Réel | `test_private_history_excludes_secrets_and_large_files_and_never_loses_work` | `local_history.py` | Le programme Git doit être installé |
| Dossier de l'utilisateur intact | Réel | Dossier sans Git de 924 fichiers : contenus identiques après enregistrement | `local_history.py` | |
| Décisions datées, motivées, remplacements conservés | Testé | `test_requirements_change_only_with_a_trace_and_steps_need_a_proof` | `method.py` | |
| Continuité entre missions | Réel | Seconde demande réelle : exigence M4 modifiée, étapes 3 à 5 ajoutées à la suite | `coordination.py`, `method.py` | |
| Critères de livraison prouvés par une mission contrôlée | Testé | Même test | `method.py` | |

## Lot 5 — Reprise, erreurs et contrôle qualité
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Reprise automatique sans frais | Testé | `test_resume_waits_for_the_plan_and_never_spends` | `orchestrator.py` | Épuisement réel d'un forfait non observé |
| Reprise bornée et désactivable | Testé | `test_a_limit_met_again_at_once_or_a_refusal_stops_the_automatic_resume` | `orchestrator.py`, `missions_view.py` | |
| Suspension, fermeture et reprise | Réel | Mission avec Claude reprise après réouverture | `orchestrator.py` | |
| Panne passagère, quota, crédits et connexion distingués | Testé | `test_failures_are_told_apart`, `test_a_passing_outage_is_retried_then_bounded` | `agents.py` | |
| Corrections bornées | Réel | Échec provoqué, corrigé par Claude en 22 s | `orchestrator.py` | |
| Défaut sans preuve non bloquant, critère oublié signalé | Testé | `test_an_unproven_defect_does_not_block_and_a_forgotten_criterion_is_said` | `orchestrator.py` | |
| Tests supprimés ou ignorés signalés | Testé | `test_reviewer_is_told_that_a_test_disappeared` | `orchestrator.py` | |

## Lot 6 — Agents, coordination et pilote FICSIT AI
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Claude : réflexion, plan, écriture, contrôle, correction | Réel | CONNEXIONS_AGENTS.md | `agents.py` | |
| Codex : appel réel | Non | Connexion et quota lus, aucune réponse obtenue | `agents.py` | Forfait épuisé jusqu'au 26/12 à 23 h 39 |
| SubQ, modèle gratuit | Réel | Mission complète sur un projet jetable | `agents.py` | Désactivé par défaut : service tiers |
| Repli quand le coordinateur est épuisé | Réel | Codex choisi mais épuisé : Claude a pris le relais ; `test_quota_moves_to_another_agent_then_suspends_and_resumes` | `agents.py`, `orchestrator.py` | |
| Deux IA différentes dans une même mission | Réel | SubQ a écrit deux modules, Claude a planifié et contrôlé | `orchestrator.py` | |
| Étapes en parallèle avec de vraies IA | Réel | Deux modules écrits en même temps par Claude, en 33 s ; `test_independent_lots_run_together_and_merge` | `orchestrator.py` | |
| Contrôle par une autre IA que l'auteur | Réel | Même mission : contrôle indépendant, approuvé | `orchestrator.py` | |
| Aucune dépense supplémentaire | Réel | `isUsingOverage: false`, 0 € constaté ; clés API retirées | `agents.py` | Codex : à constater |
| Pilote FICSIT AI de bout en bout | Non | Cadrage réel fait en 3 min, projet inchangé | | Confirmation du cadrage par l'utilisateur |
| Gain de temps constaté | Non | | | Se mesure sur le pilote |

## Lot 7 — Exécutable, installateur et logo
Critères détaillés : [PACKAGING_V1.md](PACKAGING_V1.md).

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Véritable exécutable Windows | Codé | Recette écrite, jamais lancée | `packaging/ai_coordinator.spec` | Accord pour PyInstaller 6.22.3 |
| Installateur autonome, mise à jour, désinstallation | Codé | Script écrit, jamais compilé | `packaging/installateur.iss` | Accord pour Inno Setup 6.7.3 |
| Indépendance des dossiers et environnements du Bureau | Non | Le lanceur actuel utilise encore `AI-Coordinator-GUI` | `Lancer AI Coordinator.cmd` | Se prouve sur l'exécutable installé |
| Persistance des données | Réel | Projets, cadrage et brouillon relus après mise à jour du code | `app.py` | À refaire avec l'installateur |
| Agents détectés depuis l'exécutable | Non | | `app.py` | Après fabrication |
| Logo original validé | Non | Trois propositions | `packaging/logo/` | Choix de l'utilisateur |

## Lot 8 — Documentation, nettoyage et audit de clôture
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Documents cohérents avec le code | Testé | Liens vérifiés, états périmés corrigés, accents perdus restaurés | `docs/`, `README.md`, `TASKS.md` | |
| Branches contrôlées | Réel | Sept intégrées ; `audit/orchestration` et `feature/local-agent-bridge` ont des commits propres | | Suppression à décider par l'utilisateur |
| Nettoyage du Bureau | Réel | Six copies de travail retirées, trois dossiers archivés | TASKS.md | `AI-Coordinator-GUI` reste nécessaire jusqu'à l'installateur |
| `main` inchangé avant validation | Réel | Aucun envoi sur `main` | | |
| Audit de clôture | Réel | Action « Auditer le projet » lancée sur AI Coordinator : trois défauts démontrés et corrigés | TASKS.md | À compléter après les lots 6 et 7 |

## Exigences permanentes
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Demande libre reformulée, questions utiles, une confirmation | Réel | Validation avec Claude dans la fenêtre Windows | `reflection.py`, `scoping_view.py` | |
| Coordinateur interchangeable | Testé | `test_selection_respects_permissions_competence_and_economy` | `agents.py` | Codex à constater |
| Aucune baisse de qualité silencieuse | Testé | `test_complex_work_is_never_silently_given_to_a_weak_agent` | `orchestrator.py` | |
| Copie isolée, projet intact avant la livraison | Réel | Projets jetables comparés avant et après | `orchestrator.py` | |
| Une intégration n'écrase aucun fichier personnel | Testé | `test_integration_never_replaces_an_ignored_file`, `test_integration_refuses_to_lose_local_work` | `orchestrator.py`, `local_history.py` | |
| Dépense ou absence de test toujours dite | Testé | `test_a_paid_answer_is_never_shown_as_free`, `test_without_command_the_report_says_untested` | `orchestrator.py` | |
| Aucune progression fictive | Testé | `test_un_echec_n_est_jamais_affiche_comme_une_reussite`, `test_home_summary_empty_state_is_strictly_honest` | `missions_view.py`, `dashboard_view.py` | |
| Temps restant | Testé | `test_plan_order_and_estimate` | `orchestrator.py` | « Inconnu » avant trois mesures |
| Interface existante préservée | Réel | Parcours complet à la souris et au clavier | `src/ai_coordinator_gui/` | Écrans ajoutés depuis : contrôlés par rendu, pas à la souris |
| Reprise après interruption, missions persistantes | Testé | `test_suspend_stop_and_recovery` | `orchestrator.py`, `coordinator.py` | |

## Ce qui empêche la clôture
1. Accord pour PyInstaller et Inno Setup, puis fabrication et essais.
2. Choix du logo.
3. Réponse à la question du cadrage FICSIT AI et confirmation, puis mission pilote et mesure du temps gagné.
4. Appel réel de Codex, possible après le 26 décembre à 23 h 39.
5. Validation finale par l'utilisateur, avant toute fusion dans `main`.
