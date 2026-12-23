# Architecture V1
Mise en œuvre actuelle de la chaîne automatique : [COORDINATION.md](COORDINATION.md). WebSocket, MCP, messages entre agents et réservations de fichiers persistantes ci-dessous restent des cibles : aujourd'hui les agents communiquent par les résultats transmis d'une étape à l'autre, et l'isolation repose sur des clones Git.

Python 3.12, asyncio, SQLite WAL, PySide6 (interface ultérieure), WebSocket JSON et MCP selon compatibilité, Git worktrees, pytest.
Adaptateurs indépendants Claude Code, Codex, Antigravity. Authentification via outils officiels ; aucun secret dans les journaux.
Messages : identifiant unique, mission, émetteur, destinataire, type, contenu, corrélation, état. Livraison au moins une fois avec déduplication et accusé de réception. Limites de profondeur et de nombre d'échanges.
Missions : attente, attribuée, en cours, vérification, intégration, terminée ; bloquée, suspendue, refusée, à corriger, annulée. Les transitions et réservations doivent être atomiques.
Git : worktree et branche par mission, intégration contrôlée sur developpement, main réservé aux versions validées. Aucun force-push. Contrôler le diff réel contre les réservations ; celles-ci ne constituent pas une sandbox.
Quotas : plafonds locaux et suspension sur erreur fournisseur ; disponibilité exacte à vérifier. Les processus enfants doivent être arrêtables.

## Qualité technique transversale
Appliquer [Q1–Q10](FONDEMENTS_QUALITE_LOGICIELLE.md) à chaque évolution ; mesurer avant optimisation, préserver les contrats et les protections existants.
