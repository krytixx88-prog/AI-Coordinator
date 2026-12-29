# Architecture V1
Mise en œuvre actuelle de la chaîne automatique : [COORDINATION.md](COORDINATION.md). WebSocket, MCP, messages entre agents et réservations de fichiers persistantes ci-dessous restent des cibles : aujourd'hui les agents communiquent par les résultats transmis d'une étape à l'autre, et l'isolation repose sur des clones Git.

## Réalisé
- **Interface** : `src/ai_coordinator_gui` (PySide6). Le travail long se fait hors du fil de l'écran.
- **Moteur** : `orchestrator.py` conduit la mission ; `reflection.py`, `framing.py`, `method.py` et `exigences.py` préparent la demande et le référentiel ; `agents.py` appelle les programmes officiels des IA.
- **Enceintes** : `enclosure.py` enferme commandes et tests ; `mxc.py` et `relay.py` enferment aussi les IA quand l'utilisateur active MXC.
- **Git** : une copie privée par mission ; `local_history.py` tient l'historique d'un projet sans Git, écarte les programmes qu'un projet demande à Git de lancer, et ajoute un résultat en entier ou pas du tout.
- **Données** : trois bases SQLite hors des projets. `bases.py` les contrôle à l'ouverture et en garde des copies datées, en nombre borné. `telemetrie.py` reste sur ce PC.

## Arborescence courante — 29 décembre 2026

- `src/coordinator/` : orchestration, agents, ressources et persistance des missions.
- `src/audit/` : cadrage, audit, exigences et veille.
- `src/security/` : enceinte, MXC, fiabilité et santé.
- `src/core/` : données locales, historique, espace de travail et télémétrie.
- `src/ai_coordinator_gui/` : interface ; `executor/src/` : exécuteur.
- `tests/`, `executor/tests/`, `qualification/` : suite complète ; `.github/scripts/` : outils et tests S4.
- `packaging/` : fabrication ; `docs/` et `ressources_ia.json` : données de référence à la racine.

Compatibilité : les imports historiques de modules (par exemple `from coordinator import Store`) restent valides ; `src/ai_coordinator_paths.py` donne la priorité aux dossiers métier avant `src/`. Le lancement source, les outils de qualification et PyInstaller respectent cet ordre ; le bundle lit ses données depuis sa propre racine. Pytest utilise `pytest.ini` et le mode importlib, notamment pour distinguer les deux suites `test_ressources.py`. Les historiques de mesures antérieurs restent inchangés.

## Cible d'origine
Python 3.12, asyncio, SQLite WAL, PySide6 (interface ultérieure), WebSocket JSON et MCP selon compatibilité, Git worktrees, pytest.
Adaptateurs indépendants Claude Code, Codex, Antigravity. Authentification via outils officiels ; aucun secret dans les journaux.
Messages : identifiant unique, mission, émetteur, destinataire, type, contenu, corrélation, état. Livraison au moins une fois avec déduplication et accusé de réception. Limites de profondeur et de nombre d'échanges.
Missions : attente, attribuée, en cours, vérification, intégration, terminée ; bloquée, suspendue, refusée, à corriger, annulée. Les transitions et réservations doivent être atomiques.
Git : copie privée et branche par mission, intégration contrôlée sur developpement, main réservé aux versions validées. Aucun force-push. Contrôler le diff réel contre les réservations ; celles-ci ne constituent pas une sandbox.
Quotas : plafonds locaux et suspension sur erreur fournisseur ; disponibilité exacte à vérifier. Les processus enfants doivent être arrêtables.

## Qualité technique transversale
Appliquer [Q1–Q10](FONDEMENTS_QUALITE_LOGICIELLE.md) à chaque évolution ; mesurer avant optimisation, préserver les contrats et les protections existants.
