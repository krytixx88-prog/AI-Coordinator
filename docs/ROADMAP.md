# Feuille de route
## Lots de finalisation (23 décembre 2026)
| Lot | État |
|---|---|
| 1. Recadrage et faisabilité | Fait. Connexions relevées dans CONNEXIONS_AGENTS.md |
| 2. Coordinateur intelligent | Développé, validé en réel avec Claude et SubQ. Codex : essai réel différé |
| 3. Exécution automatique | Développé, validé en réel avec SubQ sur un projet jetable |
| 4. Contrôle et autocorrection | Développé et testé ; correction réelle par une IA à observer |
| 5. Suivi opérationnel | Développé ; estimations actives après trois mesures par type d'étape |
| 6. Pilote FICSIT AI | Cadrage prêt ; se poursuit en utilisation réelle après la livraison |
| 7. Livraison Windows | Lanceur validé, nettoyage du Bureau fait. Remplacée par le lot 9 |
| 8. Espace projet, catalogue actif et fiabilité | Développé et testé : [ESPACE_PROJET.md](ESPACE_PROJET.md) |
| 8 bis. Fondations méthodologiques | Développé et testé, à la demande de l'utilisateur : [METHODE.md](METHODE.md) |
| 9. Exécutable et installateur Windows | Fabriqués et essayés, choix définitif du logo après le 26 décembre : [PACKAGING_V1.md](PACKAGING_V1.md) |
| 10. Ergonomie définitive | Réalisée et essayée, validée par l'utilisateur : [UX_UI_V1.md](UX_UI_V1.md) |

État détaillé et preuves : [VALIDATION_V1.md](VALIDATION_V1.md). **V1 livrée le 23 décembre 2026 (`v1.0.0`)**, avec des validations différées. Suite éventuelle : [INTELLIGENCE_ADAPTATIVE_POST_V1.md](INTELLIGENCE_ADAPTATIVE_POST_V1.md), seulement sur accord.

Le pont MCP de `feature/local-agent-bridge` n'est pas nécessaire à cette chaîne, où l'application pilote les agents. Il reste une option pour qu'une IA distante pilote l'application.

## Qualification finale et clôture
Les conditions pour clore le développement structurel et passer à l'amélioration continue, leur statut et l'ordre des preuves restantes sont dans la [grille de qualification](VALIDATION_V1.md#qualification-finale-du-produit). Elle guide la suite des lots existants ; aucun chantier nouveau.

**État au 24 décembre 2026, version 1.1.0rc9.** Retours d'utilisation corrigés et extraction sans perte ([C18](PLAN_COORDINATION.md)) ; missions plus courtes et moins coûteuses (C17) ; mise en conformité rc6 et lecture exhaustive des documents livrées ([matrice de suivi](PLAN_COORDINATION.md#mise-en-conformité-rc6--matrice-de-suivi)). Restent, dans cet ordre :
1. Accord de l'utilisateur sur la correction des fondations FICSIT AI et sur les essais de la [campagne](VALIDATION_V1.md#campagne-de-qualification), prête et non lancée ; puis première des trois missions de clôture (0 sur 3).
2. Chaîne à plusieurs IA avec contrôle indépendant : Codex après le 26/12 à 23 h 39.
3. Temps d'une mission : redites supprimées, à confirmer sur une mission FICSIT AI ; écart restant avec l'usage direct à accepter ou non (F4, QF10).
4. Essais différés : nuit complète, désinstallation, autre PC, coupure réelle de forfait.

## Phases historiques
1. Socle Python, SQLite, projets et missions.
2. Adaptateurs réels et vérification des CLI.
3. Ordonnancement, réservations et isolation Git.
4. Communication automatique (niveau 2).
5. Supervision graphique.
6. Collaboration en direct (niveau 3).
7. Revue croisée et autocorrection.
Chaque lot exige des tests ciblés ; distinguer tests unitaires et intégration réelle.

Chantier transversal validé : automatisation du cadrage intelligent (PROTOCOLE_CADRAGE.md), à planifier après audit du socle et avant attribution automatique des missions. Les sept phases existantes restent inchangées.

Chantier transversal de maintenance intelligente et auto-amélioration contrôlée : voir docs/MAINTENANCE_INTELLIGENTE.md. Cadrage documenté, implémentation à planifier après catalogue/veille et prérequis d'isolation et de validation. Les phases existantes restent inchangées.

## Mise en conformité opérationnelle prioritaire
[R1–R6 — référentiel de pilotage intelligent](PILOTAGE_INTELLIGENT.md) : sélection des sources, manifeste, réutilisation, compréhension structurée, pilotage et états cohérents, validation réelle. Cible actée, réalisation non attestée. Suspendre les enrichissements post-V1 jusqu'à mesure de l'utilité ; conserver les validations différées et versions publiées.

## Consolidation des fondements IA
Appliquer la grille [F1–F10](FONDEMENTS_ORCHESTRATION_IA.md) aux lots existants. R1–R6 restent prioritaires ; audit code/preuves avant attribution des écarts aux lots opérationnels ou post-V1 déjà prévus. Aucun nouveau chantier autonome ni validation implicite.

## Consolidation IHM
Appliquer [UX1–UX10](FONDEMENTS_IHM.md) aux lots existants R5/R6 et à la clôture Windows de PLAN_COORDINATION. Audit des écarts avant correction, aucune refonte ni chantier concurrent.

## Consolidation qualité logicielle
Appliquer [Q1–Q10](FONDEMENTS_QUALITE_LOGICIELLE.md) aux lots existants et à la clôture Windows de PLAN_COORDINATION. Auditer et mesurer avant correction ; aucun chantier concurrent ni refonte implicite. Stabiliser les trois socles F1–F10, UX1–UX10 et Q1–Q10.
