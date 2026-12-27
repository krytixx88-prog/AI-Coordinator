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

**Mise à jour du 27 décembre 2026, version [1.1.0rc19](VALIDATION_V1.md#rc19-observations-qf9-et-tests-préparés-27-décembre-2026) installée.** La [qualification en usage réel](VALIDATION_V1.md#qualification-en-usage-réel) guide les prochaines missions. Choisir un lot utile sur AI Coordinator lui-même ou sur FICSIT AI selon le besoin, le risque et le quota. Réserve AppData levée : refus avant tout accès, inclus dans la rc18. Prochaine mission, sur FICSIT AI : [machine isolée](VALIDATION_V1.md#mission-machine-isolée-résultat-du-27-décembre-2026), livrée le 27 décembre, contrôle par Codex à faire. Les points suivants restent à suivre.
1. Reprise au retour d'un quota et relais avec un travail commencé, en réel (QF5).
2. Trois missions de clôture livrées ; la troisième n'a pas atteint QF3 ni QF4. Corrigé dans la rc16, installée ; [mission 4](VALIDATION_V1.md#résultats-de-la-mission-de-clôture-4) menée par l'utilisateur : résultat juste, mais QF4 et QF9 non atteints (D54 à D57). Corrigé avec deux constats de l'audit de Codex dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée, mission 4 intégrée. [Mission 5](VALIDATION_V1.md#mission-de-clôture-5-préparée-le-27-décembre-2026) arrêtée volontairement à 9 h 17, sans relance ni comparaison en double. Regrouper D60, D61 et les retours QF9 ; suite sur accord : [plan consolidé](VALIDATION_V1.md#plan-consolidé-des-corrections-avant-la-clôture-v1).
3. Chaîne à deux IA avancées avec contrôle indépendant : Codex après le 26/12 à 23 h 39, avec MXC activé (QF3).
4. Performances : [conditions révisées par l'utilisateur le 27/12](VALIDATION_V1.md#qf10-révisé-selon-lusage-réel-décision-du-27-décembre-2026), QF10 qualifié. Très grand projet réel : à mesurer quand il se présente.
5. Enfermer aussi les IA (D44) : MXC est intégré à l'essai, désactivé par défaut, avec Claude, OpenCode et Codex ([constats](VALIDATION_V1.md#intégration-expérimentale-de-mxc-25-décembre-2026)). Activé par l'utilisateur le 26/12, canal NVIDIA fermé ; connecteurs de Codex fermés dans la [rc15](VALIDATION_V1.md#rc15-sécurité-et-logo-26-décembre-2026).
6. Autre PC : [reporté après la V1](VALIDATION_V1.md#qf12-reporté-après-la-v1-décision-du-27-décembre-2026), non validé. Redémarrage du PC : fait le 26/12.

Après la V1 : [enrichissement en huit dimensions](INTELLIGENCE_ADAPTATIVE_POST_V1.md#enrichissement-en-huit-dimensions), audité et cadré le 24/12. Contexte, choix des IA et expériences : mécanismes existants consolidés à la demande de l'utilisateur, livrés dans la prochaine version ; le reste demande son accord. **Exigence fondamentale du 27/12** : [fonctionner sans abonnement Claude ni Codex](INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs-exigence-de-lutilisateur-27-décembre-2026), lot C, démontré par paliers ; sans effet sur la V1.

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

## Projet personnel post-qualification : nettoyage et optimisation du PC

**Décision utilisateur du 27/12/2026 — planifié, non démarré.** Regrouper le chantier personnel de tri, rangement et nettoyage du PC avec l'optimisation de ses performances. Projet distinct, piloté par AI Coordinator après qualification V1 ; aucun enrichissement du produit ni modification système autorisés par ce cadrage seul.

Objectif : exploiter au mieux le matériel existant pour les jeux, le développement (compilations/tests) et les IA locales, tout en préservant stabilité, sécurité et données. Aucun gain chiffré promis avant mesures.

| Lot | Périmètre et livrable |
| --- | --- |
| P1 — Diagnostic | Inventaire non destructif : matériel, Windows, pilotes, BIOS/UEFI, stockage, démarrage, services, températures, RAM/VRAM, réseau, projets et sauvegardes. Rapport local sans secrets. |
| P2 — Référence | Mesures reproductibles : FPS et temps de trame, compilation/tests, débit IA locale, mémoire, températures, espace disque, stabilité. Identifier les goulots réels. |
| P3 — Nettoyage et organisation | Plan de rangement, doublons et fichiers temporaires vérifiés, espace récupérable ; protéger dépôts, travaux non publiés, environnements, données personnelles, sauvegardes et accès IA. Aucune suppression sans accord explicite ; privilégier archivage réversible. |
| P4 — Optimisation | Réglages Windows, stockage, pilotes, énergie, CPU/GPU/RAM, refroidissement, réseau et outils de développement/IA selon diagnostic. Étudier XMP/EXPO, undervolting ou overclocking raisonné seulement si matériel compatible et bénéfice justifié. |
| P5 — Qualification | Comparaison avant/après à conditions identiques, tests ciblés de stabilité et non-régression, bilan des gains, coûts et limites ; retour arrière si dégradation. |

### Pilotage et protections
- Réutiliser les mécanismes existants de cadrage, missions, isolation, autorisations, contrôle indépendant et journalisation ; paralléliser uniquement les analyses indépendantes et économiser les quotas. PowerShell local pour les mesures et scripts adaptés.
- Distinguer analyse en enceinte et intervention réelle sur l'hôte. Ne jamais contourner MXC, l'isolation ou les permissions ; si une opération hôte n'est pas prise en charge, fournir un script auditable à exécuter manuellement après accord, sans ouvrir de privilège global.
- Avant toute modification : état initial, impact, justification, procédure de retour arrière et accord adapté. Suppressions, élévation de privilèges, pilotes, firmware/BIOS et réglages électriques ou de fréquence nécessitent un accord explicite spécifique ; sauvegarde préalable adaptée. Aucun affaiblissement des protections Windows ni accès aux secrets.
- Ne pas interrompre les missions ou travaux concurrents. Conserver rapports et inventaires sensibles localement, hors dépôt public. Aucun changement de code d'AI Coordinator prévu ; tout manque avéré de capacité est signalé séparément.
- Critère de clôture : gains réellement mesurés ou absence de gain documentée, données protégées, stabilité vérifiée et modifications traçables. Les simulations ne valent pas validation sur le PC réel.

Prochaine étape après qualification V1 et lancement explicite : P1, audit en lecture seule. Les priorités et critères V1 ci-dessus restent inchangés.
