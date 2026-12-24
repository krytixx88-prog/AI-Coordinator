# Matrice de conformité V1

État au 23 décembre 2026, version 1.0.0. **La V1 est livrée sur décision de l'utilisateur**, avec des
validations différées, listées à la fin : elles ne sont pas acquises et ne bloquent pas la livraison.

| Signe | Sens |
|---|---|
| **Réel** | Constaté avec une vraie IA, un vrai service ou un vrai projet |
| **Testé** | Tests automatisés réussis, avec des agents simulés si nécessaire |
| **Codé** | Écrit, sans preuve suffisante |
| **Différé** | Pas encore validé en réel ; reporté après la livraison par l'utilisateur |

Une ligne « Testé » n'est pas une validation réelle.

## Lot 1 — Espace projet et huit actions
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Demande libre, missions, résultats et outils au même endroit | Testé | `test_parcours_complet`, écran contrôlé sur une copie des données de l'utilisateur | `dashboard_view.py`, `main_window.py` | |
| Huit actions qui préparent une demande, sans IA avant l'envoi | Testé | `test_une_action_prepare_la_demande_sans_appeler_d_ia` | `workspace.py`, `scoping_view.py` | |
| Faits réunis sans IA et transmis | Réel | Les huit actions ont tourné avec Claude : deux sur de vrais projets, six sur un projet jetable ; constats exacts, projet intact ; `test_the_remote_default_pointer_is_not_a_branch` | `workspace.py`, `reflection.py` | Cadrages observés ; les missions proposées n'ont pas été lancées |
| Tests mesurés avant la demande, après accord | Réel | Programme installé, à la souris : 1 réussi et 1 ignoré, transmis à Claude ; `test_les_tests_sont_mesures_avant_la_demande` | `orchestrator.py`, `coordination.py` | |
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
| Choix ligne par ligne, quarantaine, restauration à l'identique | Testé | `test_quarantine_never_claims_more_than_it_did`, `test_quarantine_restores_identically_and_deletes_only_on_second_decision` ; dossier de 6 Mo, cache et branche isolés puis rendus sur le projet jetable | `cleanup.py` | |
| Contenu d'un dossier protégé jugé élément par élément | Réel | FICSIT AI : 19 sauvegardes de compilation repérées, 1,2 Go ; `test_a_secret_protects_its_folder_but_not_everything_beside_it` | `cleanup.py` | |
| Élément modifié, utilisé ou protégé laissé en place | Testé | `test_changed_protected_or_tracked_elements_are_left_alone`, `test_an_element_in_use_stays_in_place` | `cleanup.py` | |
| Branches : preuve d'intégration exigée, retour possible | Testé | `test_branches_need_proof_and_come_back` | `cleanup.py` | |
| Nettoyage d'un projet réel | Différé | | | Choix de l'utilisateur, ligne par ligne, dans « Nettoyage local » |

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
| Quota, limite de sortie, indisponibilité, authentification, panne temporaire et timeout distingués ; délais Retry-After/reset respectés | Testé | `test_failures_are_told_apart`, `test_failure_classification_keeps_provider_retry_and_quota_reset`, `test_process_output_limit_is_typed_even_when_the_child_exits_quickly`, `test_transient_failure_fails_over_without_waiting_or_retrying_same_agent` | `agents.py`, `ai_provider.py` | Fournisseurs réels non retestés |
| Corrections bornées | Réel | Échec provoqué, corrigé par Claude en 22 s | `orchestrator.py` | |
| Défaut sans preuve non bloquant, critère oublié signalé | Testé | `test_an_unproven_defect_does_not_block_and_a_forgotten_criterion_is_said` | `orchestrator.py` | |
| Tests supprimés ou ignorés signalés | Testé | `test_reviewer_is_told_that_a_test_disappeared` | `orchestrator.py` | |

**Failover cadrage/orchestration — testé** : les agents factices couvrent la sélection autorisée et compétente, la reprise après délai fournisseur, l'absence de double appel, la conservation du plan, du contexte et de la demande, la suspension et l'absence de brouillon partiel. Après fusion sans conflit des changements disponibles sur `developpement` (`06d62e7`, `f360e7e`, `a626109`), suite complète Windows/Python 3.12.13, PySide6 6.12.1, pytest 9.2.0 : **390 réussis, 1 ignoré, 9 sous-tests réussis en 280,20 s**. Aucun appel d'inférence n'a été exécuté ; ces tests ne prouvent ni l'interopérabilité réelle des fournisseurs ni la qualité/latence d'une IA.

## Lot 6 — Agents, coordination et pilote FICSIT AI
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Claude : réflexion, plan, écriture, contrôle, correction | Réel | CONNEXIONS_AGENTS.md | `agents.py` | |
| Codex : appel réel | Différé | Connexion et quota lus, aucune réponse obtenue | `agents.py` | Forfait épuisé jusqu'au 26/12 à 23 h 39 ; essai par l'utilisateur |
| SubQ, modèle gratuit | Réel | Mission complète sur un projet jetable | `agents.py` | Désactivé par défaut : service tiers |
| Repli quand le coordinateur est épuisé | Réel | Codex choisi mais épuisé : Claude a pris le relais ; `test_quota_moves_to_another_agent_then_suspends_and_resumes` | `agents.py`, `orchestrator.py` | |
| Deux IA différentes dans une même mission | Réel | SubQ a écrit deux modules, Claude a planifié et contrôlé | `orchestrator.py` | |
| Étapes en parallèle avec de vraies IA | Réel | Deux modules écrits en même temps par Claude, en 33 s ; `test_independent_lots_run_together_and_merge` | `orchestrator.py` | |
| Contrôle par une autre IA que l'auteur | Réel | Même mission : contrôle indépendant, approuvé | `orchestrator.py` | |
| Aucune dépense supplémentaire | Réel | `isUsingOverage: false`, 0 € constaté ; clés API retirées | `agents.py` | Codex : à constater |
| Pilote FICSIT AI de bout en bout | Différé | Cadrage révisé avec la réponse de l'utilisateur (aucune limitation automatique) : une seule modification, projet inchangé | | Confirmation du cadrage par l'utilisateur |
| Gain de temps constaté | Différé | | | Se mesure sur le pilote |

## Lots T, M, V — mise en conformité R1–R6 (commit 06d62e7, developpement)

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Texture graphite restaurée (lot T) | Testé | `test_gui_v0_3` : QSS transparent, palette sémantique, canvas instancié et texture non nulle (smoke offscreen) ; capture `14_structure_etats_texture.png` | `graphite_canvas.py`, `main_window.py`, `theme.py` | Essai réel souris/clavier : à l'utilisateur |
| Palette sémantique complète (R5) | Testé | Couleurs #75B99A/#D76B73/#D5AE65/#DF9259/#92909B correspondant aux six états PILOTAGE_INTELLIGENT section 3 | `theme.py`, `structure_view.py` | Cohérence Missions/Agents : non re-vérifiée, aucune régression constatée |
| Priorités et dépendances par chantier (lot M) | Testé | `test_priorities_and_dependencies_come_from_the_sources` : priorité, dépendance, tri, restitution, absence d'invention, rétrocompatibilité | `method.py`, `coordination.py` | Essai IA réel (R6) : sources à annoter, mesure à faire |
| Prochaine étape triée par priorité (R5) | Testé | Même test + `test_gui_coordination.py` : prochaine étape affichée selon priorité déclarée | `method.py`, `coordination.py` | |
| Cartes contextuelles Structure (R5) | Testé | `test_structure_propose_des_cartes_contextuelles_sans_ia` : ActionCard, contexte transmis, zéro appel IA avant envoi | `structure_view.py` | Essais réels souris/clavier : à l'utilisateur |
| Validation réelle R6 partielle | Différé | Rappel chantiers ~27 %, priorités ~25 % avant lot M ; lots C et S (DeepSeek, Copilot) en cours | | Lots C/S + mesure post-intégration |

**Tests au commit 06d62e7, Windows, Python 3.12.10 : 367 réussis, 1 ignoré, 9 sous-tests.**

## Lots T, M, V — détail des travaux (Kiro, 23 décembre 2026)
Travaux conduits en parallèle de DeepSeek (lots C/S), Goose (R6) et Copilot (performances). Le commit `cdc46a6` (critère de coordination multi-agents, PILOTAGE_INTELLIGENT) intégré sans conflit.

**Lot T — texture graphite restaurée.** `graphite_canvas.py` rétabli à l'identique du commit `1bde5aa` (micro-grain procédural, halo minéral, voiles organiques, zéro asset). Surface centrale remplacée par `GraphiteCanvas` ; QSS `#Canvas` → `transparent`. Palette sémantique : `status_fix` #DF9259, `status_hold` #92909B, `status_alert` #D76B73, `status_wait` #D5AE65 selon PILOTAGE_INTELLIGENT section 3.

**Lot M — priorités et dépendances rétrocompatibles.** `method.py` : `priorite_de`, `dependances_de`, `next_step`. Chaque étape porte `priority` (entier ou None) et `depends` (tuple d'ids), lus dans le texte libre à la création/modification — sans migration. `outline` restitue Priorité et Dépend de dans le détail Structure ; dépendance vers id inconnu jamais montrée. Prochaine étape triée par priorité déclarée, puis ordre du référentiel.

**Lot V ergonomique — cartes contextuelles Structure.** `structure_view.py` : `_actions_pour` retourne des dicts `ActionCard` (icône, titre, description, action) ; signal `action_requested(str, str)` porte le contexte de l'élément ; `_notice` accepte un `tone` coloré ; TONES étendu (fix, blocked, hold). Aucun appel IA avant envoi, parcours cadrage existant réutilisé.

Défauts résiduels : essais réels souris/clavier non faits dans cette session ; fidélité sémantique R6 après intégration lots C/S ; capture texture offscreen produite, comparaison souris différée.

## Ergonomie définitive
Référence : [UX_UI_V1.md](UX_UI_V1.md) et ses maquettes. « Rendu » : image produite sur ce poste, sans souris.

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Navigation Projet, Structure, Missions, Agents IA, Outils, Paramètres | Réel | Parcourue à la souris dans le programme installé, tailles normale et réduite | `sidebar.py`, `main_window.py` | Agents IA et Missions en taille réduite : rendu |
| Projet actif commun, brouillon propre à chaque projet | Réel | Changement au clavier dans la liste ; `test_gui_coordination.py` | `dashboard_view.py`, `main_window.py` | Conservation du brouillon : testée |
| Huit actions accessibles, sans IA avant l'envoi | Réel | « Contrôler le code » prépare une demande modifiable, rien n'est envoyé ; les huit testées | `action_card.py`, `scoping_view.py` | |
| Structure fidèle aux preuves | Réel | Sept phases, 3 étapes prouvées sur 4 sur le projet d'essai, comme dans ses missions | `method.py`, `structure_view.py` | |
| Missions : état, durée, coût, commandes selon l'état | Réel | Mission livrée consultée ; une intégration déjà faite n'est plus proposée | `missions_view.py` | Suspendre, reprendre, arrêter : testés, pas refaits à la souris |
| Importer un projet | Réel | Dossier choisi, synthèse sans IA affichée, annulation sans ajout ; fondations détectées ajoutées en 1.0.1, testées | `add_project.py` | Enregistrement après import : testé |
| Créer un projet | Réel | Projet d'essai créé, demande de fondations préparée en moins d'une seconde, non envoyée | `add_project.py` | |
| Aucun texte coupé en taille réduite | Réel | Projet, Structure, Outils et Paramètres à la souris, les autres en rendu | `theme.py` | |
| Cadrage interactif (1.0.1) | Réel | Une analyse réelle de Claude sur le projet jetable : 2 questions, 7 choix et 2 explications valides. Dans le programme fabriqué : explication sans choix, alternative qui bloque, recommandations qui débloquent, choix relus. Clavier, révision, plusieurs questions, données malformées, avis indisponible : testés | `scoping_view.py`, `decisions.py` | Mission lancée après un choix, et révision après une alternative : testées avec une IA simulée. Clics par l'accessibilité Windows, pas à la souris |
| Reprise d'un projet existant (1.0.1) | Réel | FICSIT AI, sur une copie des données : fondations détectées en 0,2 s sans IA ; une analyse réelle de 3 min, 22 éléments sourcés dont 2 déjà réalisés, aucune mission | `workspace.py`, `method.py`, `structure_view.py` | Validation des fondations dans les vraies données : à l'utilisateur |
| Tests existants repris (1.0.1) | Réel | FICSIT AI : commandes affichées comme configurées, puis lancées sur une copie : 1 703 réussis, 10 ignorés, 8 min | `quality_view.py` | |
| Conformité aux maquettes | Réel | Captures comparées aux cinq références, écarts justifiés dans UX_UI_V1.md | `docs/design/reference/`, `docs/design/captures/` | Interface validée par l'utilisateur |

## Lot 7 — Exécutable, installateur et logo
Critères détaillés : [PACKAGING_V1.md](PACKAGING_V1.md).

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Véritable exécutable Windows | Réel | `AI Coordinator.exe` 1.0.0, ouvert sans console ; `test_aucun_programme_n_ouvre_de_console` | `packaging/ai_coordinator.spec`, `packaging/lancement.py` | Non signé : avertissement Windows possible |
| Installateur autonome et raccourcis | Réel | Installé sans droits d'administrateur ; raccourcis Bureau et menu Démarrer créés, le premier ouvert | `packaging/installateur.iss` | Non essayé sur un autre PC |
| Mise à jour | Réel | Refusée tant que le programme est ouvert, sans le couper ; réussie ensuite, anciens fichiers retirés | `packaging/installateur.iss` | |
| Désinstallation | Réel | Programme, raccourcis et inscription Windows retirés ; données conservées | `packaging/installateur.iss` | |
| Indépendance des dossiers et environnements du Bureau | Réel | Ouvert avec un PATH réduit à Windows ; aucune bibliothèque chargée hors du programme et de Windows ; aucun chemin du Bureau dans les fichiers livrés | `packaging/ai_coordinator.spec` | Compte sans Python non essayé |
| Persistance des données | Réel | Fichiers identiques avant et après installation, mise à jour, désinstallation et réinstallation | `app.py` | |
| Agents détectés depuis l'exécutable | Réel | Claude, SubQ et Ollama disponibles, Codex épuisé jusqu'au 26/12 ; un cadrage réel de Claude réussi | `app.py`, `agents.py` | Mission complète depuis l'exécutable : à constater sur le pilote |
| Logo original | Différé | Proposition A choisie, intégrée à la fenêtre, aux raccourcis et à l'installateur, lisible jusqu'à 16 pixels | `packaging/logo/icone.py`, `packaging/logo/proposition-a.svg` | Logo A livré ; choix définitif après le 26 décembre |

## Lot 8 — Documentation, nettoyage et audit de clôture
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Documents cohérents avec le code | Testé | Liens vérifiés, états périmés corrigés, accents perdus restaurés | `docs/`, `README.md`, `TASKS.md` | |
| Branches contrôlées | Réel | Sept intégrées ; `audit/orchestration` et `feature/local-agent-bridge` ont des commits propres | | Suppression à décider par l'utilisateur |
| Nettoyage du Bureau | Réel | Six copies de travail retirées, trois dossiers archivés | TASKS.md | `AI-Coordinator-GUI` ne sert plus qu'au développement ; retrait à décider par l'utilisateur |
| `main` inchangé avant validation | Réel | Aucun envoi sur `main` | | |
| Audit de clôture | Réel | Action « Auditer le projet » lancée sur AI Coordinator : trois défauts démontrés et corrigés ; un quatrième trouvé pendant la validation des actions | TASKS.md | Pilote et Codex à ajouter |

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
| Interface existante préservée | Réel | Parcours complet à la souris et au clavier | `src/ai_coordinator_gui/` | Remplacée par l'ergonomie définitive, ci-dessus |
| Reprise après interruption, missions persistantes | Testé | `test_suspend_stop_and_recovery` | `orchestrator.py`, `coordinator.py` | |

## Contrat de confiance
Rapprochement de [CONTRAT_DE_CONFIANCE.md](CONTRAT_DE_CONFIANCE.md) avec les preuves ci-dessus, sans nouvel audit.

| Garantie | État | Preuve | Limite |
|---|---|---|---|
| Intelligence | Réel | Sélection testée ; relais de Codex épuisé vers Claude | Codex jamais appelé |
| Cohérence | Réel | Référentiel relié aux missions, avis indépendant obtenu | Contrôle par la même IA quand une seule est disponible : dit à l'écran |
| Traçabilité | Réel | Historique, rapport de mission, auteur de chaque étape | |
| Véracité | Testé | Échec, dépense et absence de test toujours affichés ; inconnues dites | |
| Autonomie | Testé | Reprises et corrections bornées, suspension motivée | Correction réelle par une IA à observer |
| Ressources | Réel | 0 € constaté, quotas lus | Quota de SubQ non communiqué par le service |
| Protection | Réel | Travail sur copie, fichiers ignorés jamais écrasés | |
| Réversibilité | Testé | Arrêt, reprise, quarantaine et restauration | Nettoyage d'un projet réel différé |
| Actualisation | Réel | Veille datée et sourcée ; aucune installation automatique | |
| Qualité | Réel | Tests avant et après, critères relus un par un | |
| Convergence | Testé | Corrections limitées, livraison quand les critères sont atteints | |
| Transparence | Réel | Blocages et limites affichés, cadrage court avec détails dépliables | |

## Lots T, M, V — mise en conformité R1–R6, 23 décembre 2026 (suite de la session)

Référentiel indépendant FICSIT AI (`efe570b`) et mesure de la reprise du 23/12 par Claude, antérieure à R1–R6 : 9 chantiers sur 20, 9 sous-chantiers sur 34, 3 priorités sur 6 distincts ou cités. **R6 non atteinte** ; effet de R1 à R4 non mesuré avec une IA avancée. Détail, défauts reproduits et suite : [PLAN_COORDINATION.md](PLAN_COORDINATION.md).

Restent les essais réels à la souris et au clavier (R5).


## Validations différées
Aucune n'est présentée comme acquise.
1. **Codex** : premier appel réel, par l'utilisateur, après le 26 décembre à 23 h 39.
2. **FICSIT AI** : le pilote se poursuit en utilisation réelle. Il mesurera le temps gagné et la mission complète depuis le programme installé. Le projet n'a pas été modifié.
3. **Logo définitif** : après le 26 décembre.
4. **Nettoyage d'un projet réel** et retrait des anciens dossiers du Bureau : au choix de l'utilisateur.
5. **Autre PC, ou compte sans Python** : installation non essayée.
6. **Validation de la 1.0.1 par l'utilisateur** : `main` et `v1.0.0` restent inchangés jusque-là.

## Reprise fidèle d'un projet — 24 décembre 2026
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Reprendre FICSIT AI fidèlement | Réel | [Mesure R6](PLAN_COORDINATION.md#mesure-r6-du-24-décembre) : 20 chantiers sur 20, 262 s, aucune invention vue | `framing_sources.py`, `method.py`, `reflection.py` | Un seul projet mesuré ; durée variable ; pas encore dans la version installée |
| Ne rien relire quand rien n'a changé | Réel | 0,1 s, aucun appel | `coordination.py` | |
| Ne traiter que les lignes modifiées | Réel | Deux lignes changées : 35 s, trois modifications exactes | `framing_sources.py` | |
| Dire ce qui a été écarté ou oublié | Réel | 31 lignes écartées avec raison, 11 documents incomplets nommés | `method.py` | |

## Coordination — 24 décembre 2026
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Une correction simple reste simple | Réel | 3 appels, 90 s ; `test_a_simple_correction_takes_three_calls_at_most` | `orchestrator.py` | 4 fois plus long que Claude seul |
| Contrôler et livrer une branche existante | Réel | Branche cassée refusée, branche saine livrée ; `test_adoption.py` | `orchestrator.py`, `coordination.py` | Demande à écrire : « Reprends la branche X » |
| Basculer vers une autre IA | Réel | Deux échecs réels d'Ollama repris par Claude | `orchestrator.py` | |
| Reprendre après un forfait épuisé | Testé | Panne injectée, vraie IA ensuite | `orchestrator.py` | Vraie coupure non observée |
| Agent en échec répété placé après les autres | Testé | `test_an_agent_that_keeps_failing_comes_after_the_others` | `agents.py` | |
| Refaire une chaîne avec deux IA avancées | Différé | Démontrée le 23/12 avec SubQ, retiré depuis ; une seule IA avancée disponible le 24/12 | | Codex, ou un autre modèle gratuit avec accord |
