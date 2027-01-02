# Feuille de route

## Référence commune et priorités — 2 janvier 2027

**Objectif permanent :** permettre de réaliser des projets grâce à la coordination autonome des IA et outils disponibles, avec des résultats vérifiés et un pilotage simple. Développement logiciel en priorité ; la méthode s'adapte aux autres projets et interventions, sans leur imposer une structure de code.

**Base de travail :** dossier principal et GitHub, branche `developpement` (convergence publiée `040b87c`, révision globale finale mesurée `8214db5`). `main` reste stable. Les 31 branches secondaires ont été réconciliées et retirées, leur historique est conservé. Pas de nouvelle branche distante ni de copie de développement persistante ; les espaces de mission temporaires restent protégés.

## Situation réelle par objectif

| Axe permanent | Acquis développés / vérifiés | Reste à faire et preuve de sortie |
|---|---|---|
| G1 Autonomie intelligente | Huit capacités distinctes. Preuves réelles partielles : deux missions successives `b756b74` et `ab1ac76` intégrées avec réserves acceptées par intervention ; mission CSV `7ab99816` publiée par le service après validation superviseur ; mission tableaux `b680805a` cadrée avec relais local→Sonnet et preuve avant/après, contrôle indépendant Codex niveau 3 obtenu (3/3, 0 €), non livrée ; relais local 7B→9B éprouvé réellement sur rapport sans cadrage exploitable. | Enchaîner des corrections utiles avec un seul accord sur un vrai projet, sans réserve à accepter à la main ; lever les réserves par capacité (tableau G1). |
| G2 Pilotage et performance | Structure métier locale, sources exactes, actions directes et indicateurs ; revue utilisateur `e18bee2` : import FICSIT 15/15 chantiers, 4/4 priorités et réouverture, cinq axes AI Coordinator, demande et priorité visibles à 960×640. Modèle/niveau réel du cadrage et participants persistés (`54ca846`), historique inconnu non inventé. S4 : six passages Win11 AppContainer, 79 identifiants concordants, gain parallèle total 3 % seulement (`dd69ff7`) ; preuve fichier partiel stepwise corrigée et complément strict. | Exploiter les sources du vrai projet, adapter structure et contrôles à la tâche. Causes AppContainer/Git principales localisées ; preuves individuelles de certains tests restent non vérifiées. Qualification globale native exacte distincte du contrôle sous enceinte. |
| G3 Intelligence cumulative | Mémoire de correction, rappel, invalidation et adaptation locale implémentés ; chaîne synthétique prouve enregistrement après intégration normale, rappel, invalidation et idempotence. | Observer la réutilisation d'une correction réelle lors d'une seconde mission ; mesurer le bénéfice et vérifier l'invalidation après modification. Aucun épisode réel avancé indépendant établi cette nuit. |
| G4 Excellence logicielle | Interface et consentements renforcés, portable exact final `8214db5` fabriqué, démarré puis fermé sans erreur, trois bases intègres sur profil fictif ; nettoyage non-Git conservateur sur dossiers fictifs (26 tests). Suite native exacte `8214db5` : **3 390 réussites, zéro échec/erreur**, 4 exclusions Windows, 9 sous-tests réussis ; +84 cas nets depuis `ca0b7c8`, tous les états communs inchangés, un ancien test paramétré en deux verts. | Relais Ollama/MXC empaqueté encore à prouver ; qualification sous enceinte distincte. Aucune optimisation réelle du PC ni installation de cette version. |
| G5 Qualification opérationnelle | 0/2 démonstrations complètes Q-A à Q-I. Mission FICSIT partielle : 27 tests et oracle sur copie, non livrée et non confirmée en jeu. Mission de collecte FICSIT simple fcb1ec76 livree et integree sur copie ; distincte du raccord mural non livre. | Deux objectifs réels distincts répondant aux neuf critères ci-dessous ; FICSIT AI prioritaire après le premier parcours utile sur AI Coordinator, Skali ensuite. |

## G1 détaillé par capacités — 2 janvier 2027

Trois niveaux séparés : **Preuve réelle** (observée sur mission réelle), **Acquis testé** (tests ciblés, souvent agents simulés), **Non qualifié** (objectif). Critères liés : Q-A à Q-I ci-dessous. Aucun niveau n'est déduit d'un autre.

| # | Capacité | Preuve réelle | Acquis testé | Non qualifié / reste à prouver | Critères |
|---|---|---|---|---|---|
| G1.1 | Décomposition en missions et dépendances | Objectif découpé en deux missions successives (`b756b74`, `ab1ac76`). | Découpage et dépendances (tests ciblés). | Découpage autonome d'un objectif global saisi tel quel, selon ses dépendances. | Q-A, Q-B |
| G1.2 | Choix et remplacement des IA | Ollama a échoué, Claude a repris automatiquement (mission 1). Cadrage réel tableaux `15beb8ec` : Qwen3:8b→Sonnet, 6 appels de cadrage à coût supplémentaire rapporté nul, plan exploitable sur deux sources exactes. Rapport : trois cadrages réels, 14 appels gratuits dont 11 rejetés ; deux relais réels 7B→9B, plan absent. | Arbitrage quota/panne/lenteur, relais borné entre révisions locales et choix anticipatif du relecteur indépendant testés. | Motif du choix lisible ; alternative locale compétente en cadrage métier, développement et contrôle. Mode sans Claude/Codex : exigence conservée, non préalable à la qualification réelle. | Q-D, Q-E |
| G1.3 | Reprise sur incident | Erreur de cadrage `None.startswith` rencontrée, corrigée (`a630dac`, 3 tests) ; création automatique de la mission 2 après redémarrage, sans recréation manuelle. | Reprises bornées (tests ciblés). | Reprise d'une partie bloquée isolée, sans intervention. | Q-C, Q-F |
| G1.4 | Correction | Missions `b756b74`/`ab1ac76` : 24/25 tests ciblés + 1 exclusion, défaut reproduit avant. Tableaux `b680805a` : correction fonctionnelle, 17/17 tests en enceinte et rejeu exact par application (1 rouge,16 verts →17 verts), oracle 3/10→10/10. | Boucle de correction simulée ; preuve rouge/vert réelle. | Tableaux suspendue : balayage quadratique non amélioré, contrôle avancé favorable avec réserve Unicode confirmée ; distinguer première passe et boucle complète. | Q-F, Q-G |
| G1.5 | Enchaînement automatique | Mission 2 lancée automatiquement après intégration de la mission 1, correction du moteur et redémarrage. | Enchaînement et opt-in de contrôle automatique sur trois missions simulées, un accord initial. | Enchaînement réel sans intervention évitable, mesuré et horodaté. | Q-C, Q-H |
| G1.6 | Décision lisible | Étapes et état réel de suspension du candidat `b680805a` ; preuve rouge/vert séparée des tests initiaux, aucun résultat livré annoncé. Sur le cadrage FICSIT `656b8526`, une comparaison non établie demandait à tort un arbitrage ; relance réelle après `e18bee2` signale analyse interne incomplète et garde le lancement bloqué. | Rendu Qt testé, modèle/niveau et participants du cadrage persistés (`54ca846`), statut et retrait du contrôle visibles à 960×640. | Restitution utilisable sans lecture de journaux et validation en usage réel au jalon. | Q-H |
| G1.7 | Contrôle indépendant | Réserves acceptées par intervention sur deux missions ; contrôle superviseur CSV. Tableaux : contrôle Codex niveau 3 indépendant réel sous MXC, 3/3 critères atteints, 0 € ; réserve Unicode reproduite, candidat non intégré. Causes principales des 337 échecs/erreurs en enceinte localisées (Git refs files, clone MSYS, enceintes imbriquées), preuves individuelles non vérifiées restantes. Mission FICSIT fcb1ec76 : ticket automatique niveau 3 execute, Codex independant 3/3, integration sur copie. | Contrôle approfondi automatique implémenté (`a710384`), niveau 3 effectif (`5f1ac8c`), consentement épinglé/révocable, coût inconnu ou payant refusé, trois missions simulées. | Minuteur autonome et qualification complete en enceinte encore a prouver ; reserve tableaux distincte a corriger. | Q-G |
| G1.8 | Publication automatique autorisée | Base `ab1ac76` publiée par superviseur. Mission CSV `7ab99816` : intégration validée par superviseur puis publication GitHub par le service de l'application sur `developpement` (`9c8449d`), SHA distant confirmé, `main` intacte. | Implémentée et testée (`2e15f98`, 335 tests ciblés dont Git local réel/Qt, preuve de révision distante et reprise idempotente). | Enchaînement global et déclenchement automatique du contrôle avancé restent à qualifier. Publication seulement après intégration autorisée, destination et branche explicites, sans force ni conflit ignoré. | Q-H |

**Réserves honnêtes :** aucune démonstration Q-A à Q-I complète. Les intégrations ont nécessité une intervention ; le service a publié la correction CSV après validation superviseur, pas un enchaînement complet sans intervention. La mission tableaux reste suspendue, non intégrée ; le cache reste non livré malgré le complément natif nominatif de 39 cas. Le cadrage rapport est arrêté sans plan ; ne pas relancer à l'identique. La mission réelle FICSIT `ae50effd` a produit le renommage exact `5be9fd4f` après contrôle et deux corrections, 1 717 tests collectés sans erreur par oracle externe puis par le moteur de verification sur archives exactes dans MXC ; contrôle final de niveau 3 par un coauteur, résultat non intégré. G5 reste à 0/2.

## Ordre de travail à suivre

1. **G1/G2 — rendre AI Coordinator clair et utilisable.** Sur les vrais projets copiés : voir immédiatement le prochain objectif, le travail restant et les actions utiles. Ouvrir la version source actuelle sans réinstallation ; distinguer les anciennes missions suspendues de la priorité actuelle. Conserver la vraie structure métier, ses sources et preuves accessibles. Achever ensuite la qualification des preuves individuelles sous enceinte : Git/clone MSYS et enceintes imbriquées localisés, complément cache natif séparé. Ne pas assimiler les erreurs historiques du banc à des défauts du produit ni la suite native verte à une mission qualifiée sous enceinte.
2. **G1 — démonstration de développement continu.** Un seul objectif, deux travaux réels et ciblés, vérifications sélectionnées, correction et contrôle indépendant ; enchaîner sur la base validée. Utiliser les ressources autorisées selon leurs capacités ; Aider/Ollama candidat exécuteur local, non qualifié comme coordinateur. Si une alternative ne convient pas, l'expliquer et préserver les acquis. MXC activé et contrôle indépendant réalisé avec absence de crédits vérifiée ; prochaine décision : ressource autorisée pour corriger la réserve tableaux, conserver Codex pour recontrôler, puis cadrage rapport avec niveau 2 compétent sans supplément. Priorité du 2 janvier : capacités G1.1 à G1.8 et qualification réelle d'abord, mode sans Claude/Codex ensuite (exigence maintenue).
3. **G3 — apprentissage.** Enregistrer un incident et son remède prouvé, puis mesurer son rappel sur une mission suivante et vérifier sa validité. Réutiliser les mécanismes existants ; aucune deuxième base de mémoire.
4. **G2/G4 — rendre la version utilisable.** Conclure les corrections ergonomiques utiles, mesurer le gain de tests S4, vérifier le relais local sous MXC en version installable. Une seule qualification technique de la révision exacte à un jalon justifié. La suite complète Windows ne se lance que sur décision explicite de Guillaume (déclenchement manuel). Entre jalons, contrôles ciblés S4 et conservation des preuves valides ; une portée ou une preuve insuffisante reste non qualifiée, même quand les contrôles sélectionnés sont verts.
5. **G5 — qualification réelle.** Appliquer le protocole aux projets autorisés et vérifier les neuf critères. Enchaîner sur FICSIT AI puis Skali. Le résultat réel et indépendant prime sur le nombre de tests.

## À ne pas refaire ou à différer

- Ne pas recréer les infrastructures ou modules déjà intégrés, ni réouvrir les branches secondaires supprimées. Pas de refonte globale, pas de moteur d'orchestration concurrent, pas de nouveaux écrans sans besoin réel.
- M19 reste suspendue à la demande de Guillaume. Elle ne constitue pas le prochain objectif actuel : conserver sa décision et ses preuves historiques distinctes. Les enrichissements post-V1 non indispensables (dont J1 dialogue vocal complet, M4 et autres projets d'évolution) attendent le parcours utilisable et une preuve utile. Le travail de restitution vocale locale existant reste conservé.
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
- [PLAN_COORDINATION](PLAN_COORDINATION.md) : détail historique des lots de décembre 2026 ; il ne donne pas l'état courant.
- [VALIDATION_V1](VALIDATION_V1.md) : preuves et réserves par révision ; [DEMONSTRATION_AUTONOMIE](DEMONSTRATION_AUTONOMIE.md) : protocole réel.
- [CAHIER_DES_CHARGES](CAHIER_DES_CHARGES.md), [ARCHITECTURE](ARCHITECTURE.md), [UX_UI_V1](UX_UI_V1.md) : exigences et contrats.
- [Historique complet de la feuille de route](archives/ROADMAP_JUSQU_AU_2027-01-01.md) : anciennes décisions, détails et preuves, non liste de tâches actives. Les exigences toujours applicables sont conservées dans leurs référentiels ; seuls les jalons ci-dessus pilotent les travaux actuels.
