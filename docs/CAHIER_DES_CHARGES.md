# AI Coordinator — Cahier des charges V1
Application Windows indépendante, FICSIT AI comme projet pilote. Niveau 2 : coordination automatique ; niveau 3 : collaboration en direct.
Modules : agents, projets, missions, dépendances, messages, réservations de fichiers, quotas, validation, supervision et reprise.
L'utilisateur valide les changements majeurs, dépenses et opérations destructives. Aucun contournement de quota. Aucun résultat simulé présenté comme réel.
Critères : missions persistantes, échanges sans doublons, isolation Git, arrêt contrôlé, preuves de tests, reprise après interruption. Les trois CLI doivent être testées réellement avant validation.

Exigence transversale validée : appliquer le [protocole de cadrage intelligent](PROTOCOLE_CADRAGE.md) avant l'attribution des missions, avec arbitrage humain lorsque nécessaire. Automatisation à développer.

Chantier transversal de maintenance intelligente et auto-amélioration contrôlée : voir docs/MAINTENANCE_INTELLIGENTE.md. Cadrage documenté, implémentation à planifier après catalogue/veille et prérequis d'isolation et de validation. Les phases existantes restent inchangées.
