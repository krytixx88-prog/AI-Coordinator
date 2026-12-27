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

## Aide pédagogique cyan
Exigence de l'utilisateur du 27 décembre 2026. **Objectif : se servir d'AI Coordinator seul, sans accompagnement extérieur.** Précise UX1, UX5 et UX6, ainsi que la règle de couleur déjà écrite sous [QF9](VALIDATION_V1.md#qf9--harmonisation-visuelle-et-compréhension-immédiate-retour-utilisateur-rc16). Réalisation après la qualification V1.

**Ce que dit une aide**, seulement ce qui est utile à cet endroit :
1. À quoi sert la fonction.
2. Pourquoi elle est utile.
3. Ce que l'application fait toute seule.
4. Ce que l'utilisateur doit faire, et pourquoi. S'il n'y a rien à faire, le dire.

**Règles**
- Une à trois phrases courtes, sans mot technique ; un mot inévitable est expliqué sur place.
- Le cyan est réservé à l'aide. Ambre : attention ; rouge : blocage ; bleu : action ou progression. Un risque ou une décision ne s'écrit jamais en cyan.
- Icône et titre avec la couleur, jamais la couleur seule. Même composant partout.
- Une aide par sujet et par écran, jamais une répétition de ce qui est visible. Elle se replie, reste repliée, et se rouvre au même endroit.
- Elle dépend de la situation : premier usage, attente, blocage, travail livré non intégré.

**Audit du code, 27 décembre 2026**

| Constat | Suite |
|---|---|
| **Aucune aide cyan n'existe** : ni couleur dans le thème, ni composant. La règle de QF9 n'est pas réalisée sur ce point | Une teinte cyan nettement distincte du bleu d'action `#8DB5E5`, et un seul composant commun |
| Les explications sont surtout dans une trentaine de bulles, visibles seulement au survol de la souris | Garder la bulle pour un détail ; ce qui est nécessaire pour comprendre devient visible |
| Quelques phrases grises existent (Projet, Projets, Qualité, Outils, Demande) ; rien sur Structure, Agents IA et Paramètres | Reprendre ces phrases dans l'aide commune au lieu d'en ajouter d'autres ; compléter les écrans qui n'en ont pas |

**Sujets à couvrir en premier**

| Écran | À expliquer |
|---|---|
| Projet | Ce qui se passe après l'envoi d'une demande ; rien n'est modifié avant votre accord |
| Demande | Pourquoi un accord est demandé ; différence entre une décision et un point que l'application vérifiera seule |
| Missions | « Livrée » : prête, pas encore dans votre projet. « Intégrée » : elle y est. Suspendue, réserve, contrôle indépendant |
| Structure | Différence entre prévu, à vérifier et prouvé |
| Agents IA | Quota, reprise automatique, repli sur une autre IA, aucun crédit payant |
| Outils | Présent, autorisé et utile sont trois choses différentes ; l'essai se fait sur une copie |
| Qualité et Paramètres | Ce que les tests montrent ; effet de chaque réglage ; à quoi sert l'enceinte de protection |

**Réussi si** : une personne débutante dit, devant chaque écran et sans aide extérieure, à quoi il sert et quoi faire ; aucune phrase en double sur un même écran ; aucune aide indispensable au seul survol ; à la plus petite fenêtre, l'action principale reste visible ; contraste vérifié.

## Page Paramètres
Exigence de l'utilisateur du 27 décembre 2026, **non bloquante, à réaliser après la qualification V1**. Trois catégories, sans refonte majeure, sans complexité ajoutée et sans perte de fonction.

| Catégorie | Fonctions actuelles à y ranger, lues dans le code le 27/12 |
|---|---|
| **Gestion** | Projets enregistrés ; Données de l'application |
| **Sécurité et automatisation** | Protection MXC ; Vérifications automatiques |
| **Maintenance avancée** | Diagnostic avancé et rapports ; Détails techniques du projet actif ; version de l'application |

- **Protection MXC** : « Activée » ou « Désactivée » se lit dès l'ouverture de la page, avec le changement prévu ou l'obstacle s'il y en a un. Aujourd'hui, l'état est caché dans une section repliée. Conditions et explications restent à un clic.
- **Diagnostics et détails techniques** : repliés par défaut, comme aujourd'hui.
- **Configuration automatique** : l'application règle elle-même ce qui ne demande ni accord, ni dépense, ni baisse de protection, et dit ce qu'elle a fait. L'activation de MXC garde l'accord explicite de l'utilisateur, car elle envoie des informations techniques à Microsoft.
- **Aide** : règles de l'[aide pédagogique cyan](#aide-pédagogique-cyan), une par catégorie au plus.

**Réussi si** : chaque fonction actuelle reste présente et testée ; l'état de MXC est compris sans clic ; aucun détail technique visible à l'ouverture.

## Discipline de conception et validation
Avant chaque modification : identifier intention utilisateur, information utile, action naturelle, automatisation autorisée, états et erreurs, composants réutilisables, preuves attendues. Écarter toute complexité sans bénéfice démontrable. Auditer le code et les captures actuelles avant correction ; tracer CONSERVÉ / À CORRIGER / NON PROUVÉ avec source et lot. Les spécifications ne prouvent pas la conformité.
Rattacher les écarts aux lots R5/R6 et PLAN_COORDINATION existants, notamment clôture Windows ; ne pas interrompre les travaux concurrents ni ouvrir de chantier parallèle. Les améliorations futures suivent les mêmes contrats.
Validation : tests ciblés et non-régression, essais Windows réels, captures comparatives, parcours simple et multi-agents, mesure du temps humain et des interventions selon PILOTAGE_INTELLIGENT §7. Aucun seuil arbitraire ni pourcentage de conformité sans inventaire. Validation utilisateur finale ; documenter limites dans TASKS et VALIDATION_V1. FICSIT AI, main et tags inchangés.
Audit initial : UX_UI_V1, UX_CADRAGE_V1_0_1 et PLAN_COORDINATION relus sur developpement ; les principes existants sont consolidés et rendus vérifiables. Aucun audit exhaustif du code, inspection des captures ou essai Windows effectué lors de cette consolidation documentaire.
