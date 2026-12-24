# Fondements transversaux de l'IHM
Décision utilisateur du 24 décembre 2026. Cible normative, non preuve de réalisation. Complète UX_UI_V1, UX_CADRAGE_V1_0_1, PILOTAGE_INTELLIGENT et FONDEMENTS_ORCHESTRATION_IA. Préserve toutes les décisions visuelles et fonctionnelles validées, autorisations et protections. Aucun écran supplémentaire, refonte ou moteur parallèle implicite.

## Contrats permanents
| ID | Exigence | Critère de contrôle |
|---|---|---|
| UX1 Simplicité | Absorber la complexité technique ; langage courant, parcours direct, détails à la demande ; aucune distribution manuelle des missions ni rédaction de prompts imposée. | Un non-technicien réalise une demande représentative sans aide technique ; mesurer actions et temps humain. |
| UX2 Anticipation | Déduire la prochaine action utile des états et preuves, préparer sans exécuter hors autorisation ; exploiter les attentes pour les travaux indépendants autorisés. | Actions pertinentes dans les états vide, actif, bloqué, suspendu, à tester et terminé ; aucune action non autorisée. |
| UX3 Contextualisation | Projet actif, élément sélectionné, droits et état déterminent informations et actions ; réutiliser les parcours propriétaires ; aucune action impossible ou redondante. | Changement de projet sans contamination, actions valides pour chaque état, contexte transmis au cadrage. |
| UX4 Liberté | Demande et réponse libres toujours accessibles ; choix contextualisés et recommandation motivée, explication sans validation ; conserver brouillons et décisions encore valides. | Réponse libre, alternative, révision, annulation et confirmation obsolète testées ; aucune acceptation implicite. |
| UX5 Hiérarchie | Résumé utile, action principale et blocages visibles ; détails techniques repliables sans perte d'information. Ne pas masquer risque, décision ou preuve manquante. | Revue de chaque écran : comprendre état, prochaine action et obstacle sans ouvrir les journaux. |
| UX6 Cohérence | Réutiliser composants, styles, tokens, libellés, mapping d'états et services ; une même action a le même comportement. | Comparaison inter-écrans, aucune divergence d'état ni source métier dupliquée. |
| UX7 Qualité visuelle | Identité graphite, Segoe UI, pictogrammes linéaires, bordures fines, espacements multiples de 8 px selon UX_UI_V1 ; alignements, tailles, proportions et densité cohérents. Références validées prioritaires ; texture initiale à restaurer seulement si retrouvée. | Captures Windows comparées aux références, taille normale/réduite et mise à l'échelle ; aucun chevauchement ni texte inaccessible. |
| UX8 Transparence | Afficher agent/modèle réellement actif, étape, preuve, limites ; coût si un service est facturé à l'usage (inconnu s'il n'est pas mesurable), ETA en fourchette si elle est fiable ; distinguer état, priorité, progression et validation. | Scénarios simulés et réels identifiés ; aucun indicateur fictif, aucune réussite sans preuve. |
| UX9 Fluidité | Éviter appels, confirmations et tests redondants sans sacrifier sécurité ; conserver saisie et sélection lors des actualisations ; état d'attente et annulation visibles. | Mesurer temps humain, latence et nombre d'interactions sur parcours comparables ; aucune double soumission. |
| UX10 Robustesse | États vide, chargement, erreur, indisponibilité, reprise et données partielles explicites ; clavier, focus, contraste, texte associé aux couleurs, redimensionnement et défilement maîtrisés. | Tests des états et transitions, essais Windows souris/clavier, fermeture/reprise et non-régression. |

## Application aux espaces existants
- Projet : comprendre objectif, état et prochaine action ; huit actions existantes et demande libre, sans appel avant envoi.
- Structure : hiérarchie réelle, détail contextuel, preuves, dépendances et actions adaptées ; progression justifiée, aucune duplication du référentiel.
- Missions : étapes, agents, parallélisme, repli et interventions réels ; commandes pertinentes accessibles, historique et journaux à la demande.
- Agents IA : capacité, connexion, autorisation, disponibilité et quota observables ; distinguer agent détecté, raccordé et réellement testé.
- Outils : compatibilité, décision, présence et possibilité réelle de lancement distinctes ; aucune installation implicite.
- Paramètres : réglages à effet réel, conséquences compréhensibles, protections inchangées.
- Cadrage : synthèse, recommandation, arbitrages nécessaires, réponse libre et confirmation explicite selon UX_CADRAGE_V1_0_1.

## Discipline de conception et validation
Avant chaque modification : identifier intention utilisateur, information utile, action naturelle, automatisation autorisée, états et erreurs, composants réutilisables, preuves attendues. Écarter toute complexité sans bénéfice démontrable. Auditer le code et les captures actuelles avant correction ; tracer CONSERVÉ / À CORRIGER / NON PROUVÉ avec source et lot. Les spécifications ne prouvent pas la conformité.
Rattacher les écarts aux lots R5/R6 et PLAN_COORDINATION existants, notamment clôture Windows ; ne pas interrompre les travaux concurrents ni ouvrir de chantier parallèle. Les améliorations futures suivent les mêmes contrats.
Validation : tests ciblés et non-régression, essais Windows réels, captures comparatives, parcours simple et multi-agents, mesure du temps humain et des interventions selon PILOTAGE_INTELLIGENT §7. Aucun seuil arbitraire ni pourcentage de conformité sans inventaire. Validation utilisateur finale ; documenter limites dans TASKS et VALIDATION_V1. FICSIT AI, main et tags inchangés.
Audit initial : UX_UI_V1, UX_CADRAGE_V1_0_1 et PLAN_COORDINATION relus sur developpement ; les principes existants sont consolidés et rendus vérifiables. Aucun audit exhaustif du code, inspection des captures ou essai Windows effectué lors de cette consolidation documentaire.
