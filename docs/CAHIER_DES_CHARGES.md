# AI Coordinator — Cahier des charges V1
Application Windows indépendante, FICSIT AI comme projet pilote. Niveau 2 : coordination automatique ; niveau 3 : collaboration en direct.

## Vision consolidée (23 décembre 2026)
L'utilisateur pilote les intentions et les décisions importantes ; AI Coordinator pilote la réalisation. Il exprime librement un besoin, échange avec une IA avancée, confirme une fois, puis reçoit un résultat vérifié. Il ne rédige aucun prompt, ne transmet aucune réponse et ne répartit aucune mission.

Exigences validées :
- **Réflexion** : compréhension des demandes imprécises, lecture des sources réelles, esprit critique, distinction des faits et des hypothèses, questions limitées aux vrais arbitrages. Un petit modèle local n'est pas le moteur principal des missions complexes. Coordinateur interchangeable, choisi par l'utilisateur.
- **Économie** : aucune dépense au-delà des abonnements souscrits, aucun appel API facturé à part, aucun contournement de quota. Repli vers un agent compétent et autorisé, sinon suspension. Aucune baisse de qualité silencieuse. Ce qui n'est pas vérifiable est dit inconnu.
- **Orchestration** : plan, attribution, exécution en série ou en parallèle, isolation, tests, contrôle indépendant, corrections bornées, documentation, suspension et reprise.
- **Interface** : application PySide6 existante, conversation d'abord, suivi conforme à la capture de référence, détails repliés. Aucune progression fictive.
- **Autorisations** : nouvel outil, envoi de données à un fournisseur non autorisé et dépense exigent un accord explicite.
- **Livraison** : la première version est opérationnelle quand une demande réelle suit tout le parcours, avec un gain de temps constaté. Les tests automatisés ne suffisent pas.
- **Distribution** : la livraison finale de la V1 comprend un véritable exécutable Windows et un installateur autonome, indépendants des dossiers de développement et environnements Python du Bureau, avec un logo original validé par l'utilisateur. Critères : [PACKAGING_V1.md](PACKAGING_V1.md). Phase de finalisation, après validation fonctionnelle.

Évolution validée le 23 décembre 2026, dernier développement fonctionnel de la V1 — [ESPACE_PROJET.md](ESPACE_PROJET.md) :
- **Espace projet** : demande libre, missions, résultats et outils compatibles du projet sélectionné, au même endroit.
- **Huit actions** : auditer, contrôler le code, vérifier les tests, consolider le dépôt, optimiser, vérifier la documentation, nettoyer, rechercher des outils. Elles alimentent le parcours existant, sans exécution parallèle.
- **Catalogue actif** : il influence réellement le raisonnement, la sélection et l'utilisation des outils.
- **Continuité** : principe fondamental, le développement continue malgré l'indisponibilité d'une IA ([règle et limites](COORDINATION.md#sélection-et-repli)).
- **Fiabilité** : reprise automatique sans frais, erreurs distinguées, contrôle qualité renforcé.
- **Outils** : choix selon les technologies, besoins, capacités, autorisations et ressources. Recherche publique avec licence, sécurité, maturité, compatibilité, maintenance et coûts vérifiés avant toute proposition au catalogue.
- **Nettoyage** : vérifiable, réversible, validé avant suppression.
- **Contraintes** : identité visuelle et parcours principal préservés, moteurs existants réutilisés, aucune dépense.

Fondations méthodologiques, demandées par l'utilisateur le 23 décembre 2026 — [METHODE.md](METHODE.md) :
- **Cadre commun** : vision, cahier des charges, architecture, feuille de route, développement, contrôle qualité, livraison.
- **Adaptation** : projets nouveaux et existants ; architecture, arborescence, technologies, outillage et documentation proportionnés au projet.
- **Git et GitHub facultatifs** : fonctionnement local possible.
- **Traçabilité** : décisions datées et motivées, évolution maîtrisée des exigences et de la feuille de route, continuité entre les missions.
- **Livraison fiable** : critères définis à l'avance et prouvés, jamais déclarés.
- **Limites** : mécanismes existants réutilisés, aucun moteur parallèle.

## Clôture définitive de la V1
La V1 est close quand toutes ces conditions sont remplies, puis validées par l'utilisateur. État et preuves : [VALIDATION_V1.md](VALIDATION_V1.md).
1. Les huit lots de finalisation sont réalisés et testés.
2. Une mission réelle va de la demande à la livraison, sur un projet jetable puis sur FICSIT AI, après confirmation du cadrage par l'utilisateur.
3. La méthode est démontrée en réel sur un projet nouveau sans Git et sur un projet existant.
4. Claude, Codex et leur coordination sont validés par des appels réels.
5. L'exécutable et l'installateur remplissent les critères de [PACKAGING_V1.md](PACKAGING_V1.md), avec le logo choisi par l'utilisateur.
6. Aucune exigence n'est « non satisfaite » dans la matrice, sauf renoncement explicite de l'utilisateur.
7. `main` ne reçoit la V1 qu'après cette validation finale.

Réalisation : [COORDINATION.md](COORDINATION.md). Connexions constatées : [CONNEXIONS_AGENTS.md](CONNEXIONS_AGENTS.md). Les exigences ci-dessous restent en vigueur.

## Exigences initiales
Modules : agents, projets, missions, dépendances, messages, réservations de fichiers, quotas, validation, supervision et reprise.
L'utilisateur valide les changements majeurs, dépenses et opérations destructives. Aucun contournement de quota. Aucun résultat simulé présenté comme réel.
Critères : missions persistantes, échanges sans doublons, isolation Git, arrêt contrôlé, preuves de tests, reprise après interruption. Les trois CLI doivent être testées réellement avant validation.

Exigence transversale validée : appliquer le [protocole de cadrage intelligent](PROTOCOLE_CADRAGE.md) avant l'attribution des missions, avec arbitrage humain lorsque nécessaire. Automatisé dans l'écran Cadrage.

Exigence fondamentale : indépendance vis-à-vis des fournisseurs d'IA. Aucun abonnement particulier n'est indispensable ; ressources locales, gratuites et payantes autorisées choisies selon compétence démontrée, disponibilité, coût et efficacité ; traitement local quand un appel d'IA n'apporte rien. Audit, écarts et preuves : [indépendance vis-à-vis des fournisseurs](INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs).

Chantier transversal de maintenance intelligente et auto-amélioration contrôlée : voir docs/MAINTENANCE_INTELLIGENTE.md. Nettoyage local et choix des outils réalisés ; le reste sort du périmètre de la V1.

## Consolidation opérationnelle actée le 23 décembre 2026
Le [référentiel de pilotage intelligent](PILOTAGE_INTELLIGENT.md) précise les exigences de reprise, structure, états, avancement, actions contextuelles, rapidité et validation réelle. Il fait autorité sur ces points ; les garanties existantes restent applicables. La V1 publiée ne vaut pas preuve de satisfaction de ces exigences.

## Fondements transversaux de l'orchestration IA — 24 décembre 2026
Le [référentiel F1–F10](FONDEMENTS_ORCHESTRATION_IA.md) fixe les exigences transversales de maîtrise des IA, de sélection, de contexte, d'économie, de coopération et d'amélioration mesurable. Il complète les exigences existantes sans les supprimer ni déclencher de chantier concurrent.

## Fondements transversaux IHM — 24 décembre 2026
Le [référentiel UX1–UX10](FONDEMENTS_IHM.md) rend permanentes les exigences d'intelligence ergonomique, simplicité, qualité visuelle, transparence et robustesse. Applicable à chaque écran et interaction, sans refonte implicite.

## Excellence logicielle — 24 décembre 2026
Le [référentiel Q1–Q10](FONDEMENTS_QUALITE_LOGICIELLE.md) impose performance, réactivité, ressources maîtrisées, stabilité, concurrence, intégrité, sécurité, maintenabilité, compatibilité et endurance. Avec F1–F10 et UX1–UX10, il constitue le socle permanent de conception et validation.

## Intelligence proactive, critique, créative et innovante — décision de l'utilisateur du 28 décembre 2026
Pour lui-même et pour chaque projet confié, AI Coordinator recherche les améliorations, conteste les choix devenus moins bons, compare des voies différentes, expérimente en isolation et ne retient que les bénéfices démontrés. Décisions historiques, architectures, technologies et méthodes peuvent être remises en question ; elles s'appliquent jusqu'à leur remplacement. Protections, maîtrise des ressources et arbitrages fondamentaux de l'utilisateur sont préservés. Exigences I1–I10, décisions, mesures et preuves : [programme d'excellence](EXCELLENCE_POST_V1.md#9-intelligence-proactive-critique-créative-et-innovante--décision-de-lutilisateur-du-28-décembre-2026).
