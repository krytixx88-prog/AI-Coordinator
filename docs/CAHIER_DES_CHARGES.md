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
- **Fiabilité** : reprise automatique sans frais, erreurs distinguées, contrôle qualité renforcé.
- **Outils** : choix selon les technologies, besoins, capacités, autorisations et ressources. Recherche publique avec licence, sécurité, maturité, compatibilité, maintenance et coûts vérifiés avant toute proposition au catalogue.
- **Nettoyage** : vérifiable, réversible, validé avant suppression.
- **Contraintes** : identité visuelle et parcours principal préservés, moteurs existants réutilisés, aucune dépense.

Réalisation : [COORDINATION.md](COORDINATION.md). Connexions constatées : [CONNEXIONS_AGENTS.md](CONNEXIONS_AGENTS.md). Les exigences ci-dessous restent en vigueur.

## Exigences initiales
Modules : agents, projets, missions, dépendances, messages, réservations de fichiers, quotas, validation, supervision et reprise.
L'utilisateur valide les changements majeurs, dépenses et opérations destructives. Aucun contournement de quota. Aucun résultat simulé présenté comme réel.
Critères : missions persistantes, échanges sans doublons, isolation Git, arrêt contrôlé, preuves de tests, reprise après interruption. Les trois CLI doivent être testées réellement avant validation.

Exigence transversale validée : appliquer le [protocole de cadrage intelligent](PROTOCOLE_CADRAGE.md) avant l'attribution des missions, avec arbitrage humain lorsque nécessaire. Automatisation à développer.

Chantier transversal de maintenance intelligente et auto-amélioration contrôlée : voir docs/MAINTENANCE_INTELLIGENTE.md. Cadrage documenté, implémentation à planifier après catalogue/veille et prérequis d'isolation et de validation. Les phases existantes restent inchangées.
