# Feuille de route

## Référence commune et priorités — 1er janvier 2027

**Objectif permanent :** permettre de réaliser des projets grâce à la coordination autonome des IA et outils disponibles, avec des résultats vérifiés et un pilotage simple. Développement logiciel en priorité ; la méthode s'adapte aux autres projets et interventions, sans leur imposer une structure de code.

**Base de travail :** dossier principal et GitHub, branche `developpement` (convergence publiée `040b87c`, nettoyage documentaire suivant `e1e7aec`). `main` reste stable. Les 31 branches secondaires ont été réconciliées et retirées, leur historique est conservé. Pas de nouvelle branche distante ni de copie de développement persistante ; les espaces de mission temporaires restent protégés.

## Situation réelle par objectif

| Axe permanent | Acquis développés / vérifiés | Reste à faire et preuve de sortie |
|---|---|---|
| G1 Autonomie intelligente | Découpage, contrôle, correction, relais, reprise, enchaînement. 70 tests ciblés réussis sur `71d5f09`, avec agents simulés principalement ; essais réels partiels, pas de chaîne complète qualifiée. | Enchaîner réellement deux corrections utiles avec un seul accord ; livraison, contrôle et reprise sur un vrai projet. Prouver aussi une mission sans Claude ni Codex. |
| G2 Pilotage et performance | Structure métier locale rapide, sources accessibles, actions directes et indicateurs de projet. Tests ciblés de reprise et vérification. Sélection de tests S4 présente. | Exploiter les sources du vrai projet, adapter la structure et les contrôles à la tâche. Corriger le diagnostic de l'auto-test en enceinte ; mesurer S4 sur le PC, sans répétition des suites complètes. |
| G3 Intelligence cumulative | Mémoire de correction, rappel, invalidation et adaptation locale implémentés et testés. | Observer la réutilisation d'une correction réelle lors d'une seconde mission ; mesurer le bénéfice et vérifier l'invalidation après modification. |
| G4 Excellence logicielle | Interface simplifiée et lots Paramètres, Agents IA/Outils, Missions, Structure intégrés ; 39 tests du dernier lot Outils réussis. Base historique `441fede` : 2 865 tests Windows réussis. | Recette de la version courante, preuve complète des protections et du relais Ollama/MXC empaqueté, corriger les défauts constatés. Aucun succès global déduit des tests historiques. |
| G5 Qualification opérationnelle | 0/2 démonstrations complètes Q-A à Q-I. Mission FICSIT partielle : 27 tests et oracle sur copie, non livrée et non confirmée en jeu. | Deux objectifs réels distincts répondant aux neuf critères ci-dessous ; FICSIT AI prioritaire après le premier parcours utile sur AI Coordinator, Skali ensuite. |

## Ordre de travail à suivre

1. **G1/G2 — fiabiliser le parcours d'utilisation.** Ouvrir la version unique issue du véritable dépôt ; retrouver la structure métier sans audit répété. Diagnostiquer les échecs de droits du banc lancé depuis l'enceinte (copie `bfc5b0d` : 1 984 réussites, 291 échecs, 613 erreurs, 13 exclusions). Reproduire les causes avant correction ; ne pas assimiler ces erreurs à 904 défauts du produit.
2. **G1 — démonstration de développement continu.** Un seul objectif, deux travaux réels et ciblés, vérifications sélectionnées, correction et contrôle indépendant ; enchaîner sur la base validée. Utiliser les ressources autorisées selon leurs capacités ; Aider/Ollama candidat exécuteur local, non qualifié comme coordinateur. Si une alternative ne convient pas, l'expliquer et préserver les acquis.
3. **G3 — apprentissage.** Enregistrer un incident et son remède prouvé, puis mesurer son rappel sur une mission suivante et vérifier sa validité. Réutiliser les mécanismes existants ; aucune deuxième base de mémoire.
4. **G2/G4 — rendre la version utilisable.** Conclure les corrections ergonomiques utiles, mesurer le gain de tests S4, vérifier le relais local sous MXC en version installable. Une seule qualification technique de la révision exacte à un jalon justifié.
5. **G5 — qualification réelle.** Appliquer le protocole aux projets autorisés et vérifier les neuf critères. Enchaîner sur FICSIT AI puis Skali. Le résultat réel et indépendant prime sur le nombre de tests.

## À ne pas refaire ou à différer

- Ne pas recréer les infrastructures ou modules déjà intégrés, ni réouvrir les branches secondaires supprimées. Pas de refonte globale, pas de moteur d'orchestration concurrent, pas de nouveaux écrans sans besoin réel.
- M19 reste suspendue à la demande de Guillaume. Les enrichissements post-V1 non indispensables (dont J1 dialogue vocal complet, M4 et autres projets d'évolution) attendent le parcours utilisable et une preuve utile. Le travail de restitution vocale locale existant reste conservé.
- Ne pas répéter des suites globales, analyses exhaustives ou questions dont la réponse existe déjà. Ne pas modifier le produit en cours d'exécution ou contourner une protection. Ni dépense non autorisée, ni modification automatique de `main`.
- Ne jamais transformer des éléments documentaires non classés en travaux à faire, ni déclarer terminé un chantier faute de preuve. Les anciens audits restent historiques.

## Qualification opérationnelle : priorité absolue (décision de l'utilisateur, 29 décembre 2026)

Démontrer en réel, de façon reproductible et mesurée, l'autonomie d'AI Coordinator. Jusqu'à sa réussite, les enrichissements non indispensables sont **suspendus** ; seuls les travaux engagés et les défauts qui empêchent la démonstration avancent. Aucun chantier nouveau : elle se rattache à S2, S3, D66 et à la continuité entre IA.

### Critères (tous exigés, sur la même démonstration)

| # | Critère | Preuve attendue |
|---|---|---|
| Q-A | Un seul objectif global saisi par l'utilisateur | la demande, telle quelle |
| Q-B | Découpage en missions et dépendances par l'application | missions créées, ordre |
| Q-C | Enchaînement automatique, y compris après redémarrage | départs sans geste, horodatés |
| Q-D | Arbitrage et remplacement des IA (quota, panne, lenteur, échec) | choix, motif, relais réel |
| Q-E | Poursuite sans Claude ni Codex quand une alternative compétente existe ; sinon elle le dit | au moins une mission réelle livrée sans eux |
| Q-F | Incidents gérés : reprise, correction, partie bloquée isolée | incident, traitement, résultat |
| Q-G | Validation fiable : tests et contrôle indépendant, aucun résultat non vérifié annoncé réussi | rapports, défauts semés ou rencontrés |
| Q-H | Zéro intervention évitable ; seules les autorisations réelles (dépense, accès, protection, intégration, publication, main) | liste de chaque geste et de sa raison |
| Q-I | Aucune dépense non autorisée | consommations relevées, inconnues signalées |

Une démonstration réussit si les neuf critères sont prouvés ; la reproductibilité exige une **deuxième réussite** sur un autre objectif. Chaque démonstration consigne dans [VALIDATION_V1](VALIDATION_V1.md) : résultats, durées, consommations, interventions humaines, incidents et corrections. Un développement fait à la main par un superviseur ne compte pas comme preuve.

## Sources de travail

- [TASKS](../TASKS.md) : prochaines actions concrètes et preuves courantes.
- [PLAN_COORDINATION](PLAN_COORDINATION.md) : détails des lots et dépendances ; les états datés n'annulent pas la présente synthèse.
- [VALIDATION_V1](VALIDATION_V1.md) : preuves et réserves par révision ; [DEMONSTRATION_AUTONOMIE](DEMONSTRATION_AUTONOMIE.md) : protocole réel.
- [CAHIER_DES_CHARGES](CAHIER_DES_CHARGES.md), [ARCHITECTURE](ARCHITECTURE.md), [UX_UI_V1](UX_UI_V1.md) : exigences et contrats.
- [Historique complet de la feuille de route](archives/ROADMAP_JUSQU_AU_2027-01-01.md) : anciennes décisions, détails et preuves, non liste de tâches actives. Les exigences toujours applicables sont conservées dans leurs référentiels ; seuls les jalons ci-dessus pilotent les travaux actuels.
