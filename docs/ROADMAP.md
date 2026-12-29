# Feuille de route

## État de référence — audit du 29 décembre 2026

**Périmètre :** audit statique du commit [339d126](https://github.com/krytixx88-prog/AI-Coordinator/commit/339d12663cc27c0c0d1d961db758211245411598), version source 1.3.0rc9, consultation des résultats CI et des décisions connues. Les sections datées ci-dessous sont historiques ; elles ne constituent pas toutes des instructions actives. Les preuves restent dans [VALIDATION_V1](VALIDATION_V1.md), le suivi détaillé des neuf lots dans [PLAN_COORDINATION](PLAN_COORDINATION.md). Ce relevé ne certifie pas une nouvelle version, ni l'installation Windows. Les propositions de consolidation ne modifient pas les autorisations existantes.

### Carte opérationnelle

| Domaine | État observé à la base auditée | Condition de clôture / rattachement |
|---|---|---|
| Projets, découverte, Structure, sources, fondations, catalogue et veille | Implémentations et tests présents ; des démonstrations historiques existent, pas de requalification du HEAD | G1/G3 : actualisation incrémentale, sources exactes, exigences et preuves liées, aucune perte ni doublon |
| Cadrage libre, intention, questions et accord | Présent ; échecs CI et boucles de pseudo-arbitrage observés dans la rc9 | S3/D66 : [protocole](PROTOCOLE_CADRAGE.md), classer les décisions avant toute question ; preuve de décision pertinente, zéro intervention évitable |
| Orchestration, étapes, missions, dépendances, reprise, correction, relais, contrôle et intégration | Mécanismes présents ; scénario complet avec incident et redémarrage non qualifié sur ce HEAD | S1/G1 : deux démonstrations distinctes Q-A à Q-I ; indépendant = continue, dépendant = bloqué, reprise sans dupliquer les actions |
| Agents, quotas, coût, sélection et ressources | Adaptateurs et politique existants ; Ollama natif présent, compétences par opération à démontrer | S2/IA : qualification réelle, seuils fondés sur résultats, repli autorisé et gratuité stricte ; éviter les essais répétés |
| Équipe locale Aider/Ollama | Aider non retrouvé comme intégration dans les sources consultées ; banc externe fourni par l'utilisateur, pas une mission AI Coordinator | S1/S2/S4 : comparer Ollama natif et Aider dans l'enceinte, sans moteur parallèle ; un rôle à la fois sur GPU 8 Gio, contexte ciblé |
| Tests, sélection, parallélisation, CI et correction automatique | Workflow Windows et outils S4 présents ; suite récente en échec, mesure comparative complète non établie ; pilotage CI par l'application non démontré | S4 P0 : correction CI autonome, équivalence des identifiants/états, temps total et couverture préservée |
| Git, exécuteur local, MXC/enceinte et protections | Implémentations présentes ; échecs Windows natifs persistants au relevé | S4/G5 : tests natifs, Git, processus enfants, npm, intégrité, contrôle indépendant et app réelle ; zone protégée inchangée sans accord spécifique |
| IHM Windows / ergonomie | Vues et références validées historiques présentes ; rc9 expose des demandes répétées, travail vide et politique potentiellement changée après réponse : à reproduire | D66/QF9/G4 : parcours court, état honnête, choix contextuels, régression visuelle et fonctionnelle |
| Packaging, version, maintenance, mise à jour/restauration | Construction Windows et installateur présents ; qualification complète M4 sur la base auditée non établie | M4 après Q-A–I : artefact vérifié, installation selon politique explicite révocable, restauration et reprise réelles |
| Intelligence adaptative, initiative, apprentissage et performance | Fondations et décisions consignées ; capacités avancées non réputées acquises | G2/G3 et programme d'excellence I1–I10 : comparaison objective, apprentissage supervisé, amélioration continue et non-régression |
| Fonctions différées | Autre PC QF12, voix Jarvis, enrichissements post-V1 et pont MCP selon besoin ; PC-Optimizer est un projet distinct | Ne pas retarder la qualification ni créer de chantier supplémentaire ; traiter selon bénéfice démontré et décisions existantes |

### Constats prioritaires et correctifs à organiser

- **CI** : [run 39](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52604798421), échec de six tests : `test_une_preuve_sensible_hors_releve_interdit_la_consolidation_economique` (KeyError source), `test_choix_contextuel_puis_confirmation_sans_nouvelle_analyse` (délai), `test_lot3_local_wish_and_quick_reply_buttons` (préférence non reconnue), trois tests `test_enclosure.py` (stdout enfant vide, Node timeout, npm/build). [Run 41](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52608290509) en attente au relevé : ne pas confondre résultats de commits distincts. Relever les erreurs du HEAD, diagnostiquer par cause, corriger sur branches isolées puis valider. Ne pas neutraliser les tests ou l'enceinte.
- **Tests du HEAD** : [test_gui_coordination.py](../tests/test_gui_coordination.py) lignes 2289–2329, deux imports `ai_coordinator_gui.persistence` sans module correspondant (`services.project_store` existe), `tmp_path` non déclaré dans le test lot 3. Vérifier également QApplication et nettoyage, réutiliser le vrai parcours Qt existant. Ce sont des constats statiques sur le HEAD, pas des résultats d'exécution de ce commit.
- **Cadrage** : [framing.py](../src/audit/framing.py), `_arbitrate_framing_payload` écarte certaines questions par regex et comble un lot vide par une phrase générique : ce n'est pas une décision fondée sur exigences, risques et autorisations. Remplacer progressivement ce comportement dans le moteur existant, préserver les vraies autorisations, conserver les réponses déjà reçues sans redemander, et refuser un plan vide/inexploitable sans masquer l'échec. Ne pas transformer « ignorer tout » en contournement de protection.
- **Local** : banc externe Aider du 29/12 communiqué par l'utilisateur : Qwen2.5-Coder 7B développement 15,57 s sur un cas ; Qwen3.5 4B contrôle 23,38 s sur un cas ; Qwen3.5 9B correction ciblée qualifiée sur ordonnanceur (67,57 s). Équipe initiale : échec à 399,52 s, puis reprise par lots ciblés réussie à 74,26 s, 9 tests globaux et tests inchangés, coût API annoncé nul. Ce n'est pas une qualification autonome de l'équipe ni de l'architecte. Utiliser les rapports locaux comme preuves à importer avec empreintes et autorisation d'accès ; comparer mêmes tâches et critères entre natif et Aider. Contrôleur en lecture isolée et tests protégés ; limiter les tentatives sans progrès mesurable, réassigner seulement à une ressource autorisée, préserver les lots validés.
- **Branches/version** : `main` et `developpement` à 339d126 au relevé ; une branche `fix/enclosure-native-compat` distincte. Aucune PR ouverte au relevé. La présence d'un commit sur main ne prouve pas sa qualification. Réserver main aux versions validées, développer via branches dédiées, examiner protections effectives et travail local avant tout changement. Ne pas effacer l'historique ou déplacer main pour remettre en ordre ; utiliser tags et preuves.
- **Structure** : 282 fichiers suivis, environ 8,65 Mio, 166 Python (~64 255 lignes), 56 fichiers de tests, 1 147 définitions de test statiquement recensées (pas le total pytest), 41 Markdown (~1 Mo). Répertoires src/coordinator, audit, core, security, gui, executor, qualification, packaging et tests déjà séparés. Les grands modules (orchestrator ~5 237 lignes, services/coordination ~3 044, agents ~2 636, scoping_view ~1 261) et les imports historiques via [ai_coordinator_paths.py](../src/ai_coordinator_paths.py) méritent une simplification ciblée sur preuves, pas une refonte. Vérifier les usages des anciens ponts à la racine avant déplacement ou retrait. Les 20 occurrences de liens relatifs cassés identifiées dans EXCELLENCE_POST_V1 et PLAN_COORDINATION sont corrigées dans cette proposition documentaire.
- **Documentation** : conserver les références actives (cahier des charges, architecture, protocole, roadmap, plan, UX, méthode, sécurité), les preuves et les décisions. Les plus grands documents sont VALIDATION_V1 (280 Ko), INTELLIGENCE_ADAPTATIVE_POST_V1 (147 Ko), EXCELLENCE_POST_V1 (108 Ko), PLAN_COORDINATION (90 Ko). DOC : matrice exigence/décision → emplacement canonique → preuve/état, dédoublonner uniquement les équivalences vérifiées, séparer les annexes chronologiques, préserver liens/ancrages et traçabilité, vérifier 100 % des exigences. Ne pas déplacer des archives ou supprimer des captures sans référence et preuve.

### Cible visuelle et ergonomique (D66/QF9/G4, sans refonte)

| Écran | Résultat attendu |
|---|---|
| Projet / Demande | Objectif libre, contexte du bon projet, proposition actionnable et courte, un accord initial lorsque requis ; zéro pseudo-question. Pas de changement silencieux de gratuité stricte. |
| Arbitrage | Afficher uniquement le vrai blocage, impact et raison ; choix recommandés spécifiques à la décision, conséquences/coûts, réponse libre et possibilité de différer la partie bloquée. Les décisions autonomes restent dans le journal repliable. |
| Structure | Sources et état automatiquement actualisés ; distinguo prévu / en cours / testé / validé en réel / bloqué ; liens vers preuves. Aucun pourcentage global trompeur. |
| Missions | Étape réellement active, IA/modèle, durée et prochaine étape connue ; dépendances et blocages localisés, reprise, contrôle, résultat « En attente d'intégration » après livraison avant accord d'intégration. |
| Agents IA / Outils | Disponibilité, compétences par opération, preuve récente, quotas/renouvellements, politique de coût, état GPU local ; alternatives utiles sans détails techniques envahissants. |
| Rapports / Paramètres | Résumé, résultat, réserves, corrigé pendant la mission, preuves, détails dépliables ; autorisations et politiques explicites et révocables, paramètres courants simples. |

Préserver graphite, gris neutre, bleu actif, vert réussite confirmée, jaune vigilance localisée, rouge échec ; pas de vert sur une promesse. Contrôler contraste, clavier/focus, tailles de fenêtre et DPI Windows, absence de texte tronqué, navigation et fidélité aux [références visuelles](design/reference/README.md). Captures rc3/rc6 historiques ; refaire des captures de la version candidate et vérifier le parcours réel. La capture actuelle de l'utilisateur montre le problème à résoudre, pas une preuve de correction.

### Séquence de finalisation (travaux existants, pas de nouveau moteur)

1. **Socle sain / S4 P0 (immédiat).** Collecter CI du HEAD, réparer les défauts de cadrage/test et les causes natives identifiées dans la zone autorisée, valider par groupes puis suite complète justifiée. Préserver MXC ; mettre à jour preuves et références, pas de nouvelle livraison tant que les conditions ne sont pas remplies.
2. **Autonomie S1/G1 + S2/IA + S3/D66.** Rejouer l'objectif local complexe avec gratuité stricte : découper avant refus global, choisir par compétence, réutiliser contexte et preuves, appliquer décisions réversibles, isoler correction et contrôle indépendant. Qualifier les rôles/ressources sur cas inconnus, pas sur un seul exemple ; éviter le chargement simultané des modèles dépassant la VRAM. Poursuivre les tâches indépendantes. Raccorder la correction CI dans S4 à l'orchestration existante.
3. **Qualification réelle G5.** Deux objectifs distincts Q-A à Q-I sur Windows, avec l'enceinte, relance/reprise, alternative gratuite réelle, contrôle distinct, aucune dépense ni intervention évitable. Mesurer temps total, éventuels tokens, appels, gestes, tests, incidents, VRAM/mémoire selon disponibilité ; signaler inconnues, comparer à référence. Intégration/publication sous les autorisations déjà définies.
4. **DOC / G4 en parallèle des lots indépendants.** Audit des références, déduplication et nettoyage non destructif, liens et inventaire à jour ; consolider les écrans et le référentiel visuel ; ne pas refaire les éléments déjà validés. Corriger les incohérences version/README et chemins après vérification des usages. Chaque retrait doit être justifié, testé et réversible.
5. **M4/G2/G3 et post-V1.** Cycle de vie autonome (politique explicite, sauvegarde, artefact vérifié, installation/restauration/reprise), optimisation mesurée (copies, Git, cache, contexte, journaux), initiative et apprentissage supervisés. Traiter les enrichissements réellement utiles sans anticiper les chantiers différés.

**Definition de terminé :** exigence satisfaite, code intégré sur branche autorisée, preuves adaptées au risque, validation réelle si requise, documentation canonique à jour, pas de régression ni dépense non autorisée ; toute réserve est suivie jusqu'à preuve. Pas de statut « terminé » à partir d'une simple sortie IA, d'un code retour Aider ou d'un banc simulé. La prochaine opération est le diagnostic CI du HEAD, en parallèle avec les travaux documentaires indépendants.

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

**Mise à jour du 27 décembre 2026, version [1.1.0](PACKAGING_V1.md) installée.** Qualification V1 close avec une [dérogation](VALIDATION_V1.md#clôture-de-la-qualification-avec-dérogation-27-décembre-2026) et ses réserves. La [qualification en usage réel](VALIDATION_V1.md#qualification-en-usage-réel) guide les prochaines missions. Choisir un lot utile sur AI Coordinator lui-même ou sur FICSIT AI selon le besoin, le risque et le quota. Réserve AppData levée : refus avant tout accès, inclus dans la rc18. Prochaine mission, sur FICSIT AI : [machine isolée](VALIDATION_V1.md#mission-machine-isolée-résultat-du-27-décembre-2026), livrée le 27 décembre, contrôle par Codex à faire. Les points suivants restent à suivre.
1. Reprise au retour d'un quota et relais avec un travail commencé, en réel (QF5).
2. Trois missions de clôture livrées ; la troisième n'a pas atteint QF3 ni QF4. Corrigé dans la rc16, installée ; [mission 4](VALIDATION_V1.md#résultats-de-la-mission-de-clôture-4) menée par l'utilisateur : résultat juste, mais QF4 et QF9 non atteints (D54 à D57). Corrigé avec deux constats de l'audit de Codex dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée, mission 4 intégrée. [Mission 5](VALIDATION_V1.md#mission-de-clôture-5-préparée-le-27-décembre-2026) arrêtée volontairement à 9 h 17, sans relance ni comparaison en double. Regrouper D60, D61 et les retours QF9 ; suite sur accord : [plan consolidé](VALIDATION_V1.md#plan-consolidé-des-corrections-avant-la-clôture-v1).
3. Chaîne à deux IA avancées avec contrôle indépendant (QF3) : [faite le 27/12](VALIDATION_V1.md#rotation-contrôlée-par-codex-qf3).
4. Performances : [conditions révisées par l'utilisateur le 27/12](VALIDATION_V1.md#qf10-révisé-selon-lusage-réel-décision-du-27-décembre-2026), QF10 qualifié. Très grand projet réel : à mesurer quand il se présente.
5. Enfermer aussi les IA (D44) : MXC est intégré à l'essai, désactivé par défaut, avec Claude, OpenCode et Codex ([constats](VALIDATION_V1.md#intégration-expérimentale-de-mxc-25-décembre-2026)). Activé par l'utilisateur le 26/12, canal NVIDIA fermé ; connecteurs de Codex fermés dans la [rc15](VALIDATION_V1.md#rc15-sécurité-et-logo-26-décembre-2026).
6. Autre PC : [reporté après la V1](VALIDATION_V1.md#qf12-reporté-après-la-v1-décision-du-27-décembre-2026), non validé. Redémarrage du PC : fait le 26/12.

Après la V1 : [enrichissement en huit dimensions](INTELLIGENCE_ADAPTATIVE_POST_V1.md#enrichissement-en-huit-dimensions), audité et cadré le 24/12. Contexte, choix des IA et expériences : mécanismes existants consolidés à la demande de l'utilisateur, livrés dans la prochaine version ; le reste demande son accord. **Exigence fondamentale depuis l'origine** : [fonctionner sans abonnement Claude ni Codex](INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs), lot C, démontré par paliers ; sans effet sur la V1.

## Pilotage par grands objectifs (décision de l’utilisateur, 28 décembre 2026)

Les lots et référentiels existants sont regroupés en cinq objectifs, sans nouveau chantier. Les corrections ordinaires sont traitées à l’intérieur de l’objectif, sans sollicitation ; restent soumis à accord : périmètre, protections, dépense, installation, intégration et `main`. Une livraison est significative et dite avec sa preuve : **réel**, **simulé** ou **non commencé**.

| Objectif | Contenu | Référentiels et lots réutilisés | État au 28/12 |
|---|---|---|---|
| **G1** Autonomie intelligente | asservissement, fractionnement, replanification, relais, arbitrage des IA, seuils de quota, file de missions, enchaînement | [adaptatif](INTELLIGENCE_ADAPTATIVE_POST_V1.md#décomposition-dynamique-des-missions--consolidation-du-28-décembre-2026), lots A à D | en cours |
| **G2** Pilotage et performance | avancement vérifiable, estimation temporelle, grands objectifs, validation intelligente, ressources | [programme d’excellence](EXCELLENCE_POST_V1.md), [validation adaptative](INTELLIGENCE_ADAPTATIVE_POST_V1.md#validation-adaptative-et-optimisation-des-suites-de-tests-26-décembre-2026), lots A, F | préparé |
| **G3** Intelligence cumulative | connaissance, apprentissage, anticipation, auto-amélioration | lots B, C, E | premier socle et lot 1 de la [suite](INTELLIGENCE_ADAPTATIVE_POST_V1.md#suite-de-g3--demande-prête-à-soumettre) réalisés ; lots 2 et 3 non commencés |
| **G4** Excellence logicielle | ergonomie, esthétique, harmonisation, accessibilité, robustesse | [UX1–UX10](FONDEMENTS_IHM.md), [Q1–Q10](FONDEMENTS_QUALITE_LOGICIELLE.md), D66, D65 | non commencé |
| **G5** Qualification opérationnelle | scénarios complets et projets réels | lot F, [validation V1](VALIDATION_V1.md) | trois essais rc2 réels réussis |

**Règle transversale aux cinq objectifs, 28/12 :** [intelligence proactive, critique, créative et innovante](EXCELLENCE_POST_V1.md#9-intelligence-proactive-critique-créative-et-innovante--décision-de-lutilisateur-du-28-décembre-2026). G1 conteste et compare, G2 mesure et borne, G3 suit et capitalise, G4 profite des améliorations démontrées, G5 qualifie sur deux projets. Documentée ; première réalisation après l’intégration de la mission 013, sans nouveau chantier.

### Suite opérationnelle à partir du 28 décembre au soir

Décision de l'utilisateur : enchaîner sans attendre entre les lots, innovation incluse ([I1–I10](EXCELLENCE_POST_V1.md#raccordement-et-ordre)). Priorités P0 inchangées (preuves fiables, TESTS, D66/D65) ; aucun chantier nouveau.

| Lot | Contenu | Dépend de | Rattachement |
|---|---|---|---|
| S0 (intégré le 28/12) | Contrôler et intégrer la mission 013 (traçabilité) | mission 013 | G3-TRACE-01 |
| S1 (intégré le 28/12) | Enchaînement sans blocage : file libérée après intégration ou clôture prouvée, un accord pour les missions « suite », essai bloqué par l'enceinte jamais compté comme antérieur | S0 | G1-CHAIN-01, écarts G1 et G3 connus |
| S2 | Choix des IA appris des résultats (« départager seulement ») et opportunités suivies dans le registre | S0 | suite de G3, I1, I8 |
| S3 | Cadrage : décision contestable sur preuve, voies écartées gardées | S0 | G1, I2–I4 |
| S4 | Suite de tests en groupes parallèles, comparée à la série | S1 | TESTS (P0), I5–I7 |
| S5 | D65 : conserver les fondations après une correction | S0 | P0 inchangée |
| S6 | Qualification sur deux projets réels | S1–S4, installation | G5, I9, I10 |

S2 et S3 touchent des fichiers distincts en grande partie mais partagent le moteur : un lot à la fois écrit le code. Un lot bloqué est reporté seul, les suivants indépendants continuent.

**Assouplissements temporaires, soirée du 28/12**, à retirer au bilan : A1, lancement de chaque lot suivant sans nouvel accord ; A2, intégration et envoi sur `developpement` des résultats validés sans nouvel accord. Restent inchangés : `main`, installation, dépenses, enceinte, droits, seuils et critères de validation. Résultat validé : contrôle favorable ou défauts corrigés, suite complète hors enceinte sans échec nouveau, aucun secret, réunion propre.

### Missions successives après S1 (décision de l'utilisateur, 28 décembre au soir)

Une mission par ligne, dans le projet AI Coordinator, chacune livrable et vérifiable seule. Un seul écrivain dans un même fichier : parallèle seulement entre lignes sans fichier commun.

| Mission | Résultat vérifiable | Après |
|---|---|---|
| S1b | un accord couvre les missions « suite » nommées (G1-CHAIN-01) | S1 |
| S2a | résultats mesurés par IA et travail : contrôle réussi du premier coup, corrections réussies, durée, consommation si observable, sinon « inconnue » | S1 |
| S2b | ces résultats départagent des IA équivalentes en compétence et coût, sans exclure ni promouvoir sur peu de cas | S2a |
| S2c | toutes les ressources accessibles exploitées, découpage adapté, disponibilités actualisées, IA lente relayée (détail ci-dessous) | S2a, prioritaire |
| S2d | opportunités et blocages résiduels suivis dans le registre (I1, I8) | S1 |
| S3a | décision contestable sur preuve au cadrage (I2, I3) | S1 |
| S3b | voies écartées conservées avec leur raison (I4) | S3a |
| S4 (intégré le 29/12 ; gain non mesuré) | validations plus rapides à fiabilité égale, détail ci-dessous (I5–I7) | S1 |
| S5 | D65 : fondations conservées après correction | S1 |
| S6 | qualification sur un second projet, sans Git (I9, I10) | S1b à S4, installation |

**Qualifier les autres IA** (Antigravity, OpenCode, Ollama) : sur des travaux utiles, d'abord lecture, vérification et documentation, puis écritures bornées à contrôle indépendant. Un niveau ne s'élève que sur résultats ; aujourd'hui rien ne prouve qu'elles font le travail avancé. Claude et Codex restent pour ce qui l'exige. Aucun appel ajouté uniquement pour mesurer.

#### S4 avant S2 et S3 (décision de l'utilisateur, 28 décembre, 22 h)

Leviers : sélection des tests selon les fichiers touchés, groupes parallèles, réutilisation d'une preuve dont la version, les entrées et l'environnement n'ont pas changé, suppression des passages redondants. La suite complète reste exigée aux jalons et changements critiques ; aucun essai désactivé ni seuil modifié.

Objectif : **5 minutes**, puis **2 minutes** seulement sans perte de fiabilité (non démontré). Comparaison sur les mêmes essais et la même version, trois passages, défauts semés tous détectés. Points de départ du 28 décembre, non comparables entre eux : 1 480 s dans l'application (vérification de S1, enceinte, série) ; 468 s hors enceinte, 996 fonctions d'essai, 30 groupes, 8 à la fois.

**Comparaison série et parallèle : non mesuré** (28 décembre ; aucun commit, nombre de cœurs, mode d'enceinte ni durée à consigner). L'outil existe : `qualification/comparer.py`, essayé seulement sur un mini-projet (`qualification/test_comparer.py`). Sur un clone jetable, une enceinte par passage, il alterne trois passages série (`run_commands`) et trois passages parallèles (`groupes.run_groups`). Il exige les mêmes comptes et les mêmes échecs nommés, et note les essais instables. Il ajoute un passage de chaque mode avec 3 défauts semés dans le clone (`groupes.py`, `enclosure.py`, `qualification/suite.py`), qui doivent être détectés dans les deux modes. L'objectif de 5 minutes n'est dit « atteint » que si les trois passages parallèles durent chacun 300 s au plus et que la fiabilité est intacte. Commande, depuis la racine du dépôt (résumé dans `%USERPROFILE%\.ai-coordinator\qualification\comparaison-<date>\resume.json`) :

    python qualification/comparer.py --commit <commit>

Avec `AI_COORDINATOR_ENCEINTE=mxc`, les groupes refusent ce mode : la comparaison s'y conclut « non mesuré ». À surveiller : la vérification de S1 a pris 1 480 s, ce qui dépasse la limite de 1 200 s d'une seule commande. On ne sait pas encore combien en prend la seule commande pytest. Un passage qui atteint la limite est noté `timeout` et rend la comparaison non concluante, sans que la limite soit modifiée.

#### Preuves du 28 décembre au soir

- **Relais réel Codex → Claude** : Codex à son quota à 21 h 18 ; l'application a relayé à Claude avec demande, décisions et étapes terminées (19 k caractères), et la mission S1 a continué jusqu'au contrôle. Relais du développement, pas du coordinateur.
- **S1** : contrôle favorable avec trois remarques mineures ; suite hors enceinte réussie, 1 014 fonctions d'essai, intégrée par le relais local (`16d6f6f`). Restent : accord unique (S1b) ; les nouveaux essais bloqués par l'enceinte sont encore rangés « nouveaux » ; une relance d'origine inutile possible (environ 12 minutes). Contrôle non indépendant (même IA), Codex étant indisponible.

#### S2c : exploiter toutes les ressources (exigence fondamentale, confirmée le 29 décembre)

Indépendant des fournisseurs et extensible : une IA, un moteur local ou une opération sans IA s'ajoute par sa fiche et son adaptateur, sans toucher au moteur. Réutiliser découverte, fiches, sélection, découpage, relais et contrôles existants ; aucun chantier nouveau.

| Attendu | Critère vérifiable |
|---|---|
| Sans IA avancée, découper en tâches bornées, vérifiables et contextualisées, puis consolider et contrôler la cohérence | même résultat accepté, à fiabilité démontrée ; sinon la tâche attend et le dit |
| Capacités partielles exploitées une par une (lire un texte fourni, contrôler, petite écriture) | chaque capacité activée sur preuve, sans attendre les autres |
| Disponibilités relues avant l'échéance mémorisée, sans appel payant ; « Reprendre » force la lecture | retour anticipé détecté ; reprise sans geste |
| Crédits achetés détectés, jamais consommés sans accord explicite, révocable et plafonné si possible | aucun appel payant sans cet accord |
| Travaux indépendants poursuivis avec les autres ressources | aucune attente inutile |
| Mesure de l'efficacité réelle sans appel ajouté | résultats par IA et travail (S2a) |

**Constats du 29 décembre** (un passage par essai, mini-projets jetables, hors mission réelle) :

- 39 accès catalogués, 5 raccordés (Claude, Codex, Antigravity, OpenCode, Ollama). Raccordables à étudier : Copilot (installation avec accord), Kilo (filtre strict des modèles payants), OpenRouter et Groq (clé, offre limitée), moteurs locaux Whisper et Docling selon les projets.
- Sans Claude ni Codex, la sélection ne trouve **personne** pour un travail « courant » ou « avancé » ; OpenCode reçoit le travail « économique ». C'est le manque principal.
- OpenCode dans l'enceinte : lecture, réponse structurée, petite écriture réussies. Attribution en mission réelle non éprouvée.
- Ollama, contexte fourni dans la consigne (son adaptateur n'a aucun outil de fichiers) : `qwen2.5-coder:7b` et `qwen3:8b` réussissent lecture, contrôle avec et sans défaut, correction proposée ; `qwen3.5:4b` manque le défaut. Exemples très petits.
- Antigravity : bloqué dans l'enceinte. `play.googleapis.com/log` est sa télémétrie et reste fermé ; son adaptateur ne déclare ni adresses ni fichier de connexion. Proposition à accorder avant essai : `cloudcode-pa.googleapis.com`, `daily-cloudcode-pa.googleapis.com` et `oauth2.googleapis.com` seuls ; lecture du fichier de connexion à vérifier.
- Claude : aucune lecture gratuite du quota connue dans l'application ; Codex : lecture locale sans appel au modèle.
- `scripts/qualifier-agents.ps1` (branche d'Antigravity) n'activait pas l'enceinte ; corrigé sur `lot/s5-qualification`, non intégré.

### Continuité indépendante de chaque IA (décision de l'utilisateur, 28 décembre au soir)

Renforce l'[indépendance envers les fournisseurs](INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs) ; aucune dépense ni contournement d'une limite de fournisseur.

| Attendu | Déjà dans le code | Manque | Lot et critère vérifiable |
|---|---|---|---|
| Basculer sur quota, panne, échec répété, inadéquation | relais entre IA et modèles, travail partiel transmis | coordinateur remplacé en cours de mission non éprouvé | S1 : coordinateur coupé, la mission continue avec un autre |
| Basculer sur lenteur excessive | arrêt après un long silence | une IA active mais lente n'est jamais relayée | S2 : lenteur mesurée par type de travail, relais sans perdre le travail |
| Ne pas attendre un quota si une alternative compétente existe | attente seulement sans candidat admissible | niveau avancé limité à deux fournisseurs | S1 et S2 : découpage ou niveau adapté sans baisser le contrôle ; une alternative se prouve par des résultats |
| Adapter découpage et réflexion | découpage, réflexion selon la difficulté | pas selon la ressource restante | S2 : même résultat attendu, coût moindre |
| IA locales, outils, sans IA, parallèle | Ollama en lecture, contrôles locaux, lots parallèles | tri de ce qui n'a pas besoin d'IA incomplet | S4 et S6 : appels évités comptés |
| Isoler l'irréalisable et poursuivre | étapes indépendantes poursuivies, file de missions | une mission close hors application bloque la file | S1 : file libérée sur preuve |
| Blocages de fin de session devenus des améliorations | anomalies et écarts relevés | pas transformés en opportunités | S2 : chaque blocage résiduel a une entrée suivie ; en attendant, bilan du superviseur |

### G2 : préparation des travaux indépendants de G1

| Livrable | Existant à réutiliser | Critère vérifiable |
|---|---|---|
| Avancement vérifiable | étapes et contrôles enregistrés par mission | chaque pourcentage dit son périmètre et ne compte que du prouvé |
| Estimation temporelle | prévision par type d’étape (`forecast`), durées observées | fourchette et effectif affichés ; « inconnue » sans mission comparable |
| Grands objectifs dans l’application | filiation des cadrages, missions | un objectif regroupe des missions ; son état découle de leurs preuves |
| Validation intelligente | sélection des tests liés (1.2.0) | suite complète seulement aux jalons et changements critiques, raison dite |
| Ressources | relevés d’appels et de jetons | coût par étape acceptée, IA gratuites comprises |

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

### État au 29 décembre, 1 h

Non démontrée. Constats : la file ne démarrait pas après une mission close (version antérieure), puis le redémarrage mettait en pause les missions en attente (corrigé, non installé) ; le relancement et l'installation ont demandé des gestes du superviseur ; sans Claude ni Codex, la sélection ne trouve personne pour un travail courant ou avancé ; aucune mission livrée sans eux.

### Anomalies préexistantes, suivies jusqu'à leur résolution

| Anomalie | Cause établie | Résolution prouvée attendue |
|---|---|---|
| Gitleaks en échec | faux jeton écrit d'un seul tenant dans le test de masquage | contrôle réussi sur fichiers et historique ; une seule exception, pour ce commit |
| Ruff en échec (160 remarques) | 138 outils de test réimportés, 22 imports ou variables inutiles | zéro remarque, suite complète réussie |
| Rapport de mission peu lisible (D66) | détails techniques mêlés au résumé | résumé compréhensible, anomalies explicites, détails dépliables |

### Déploiement autonome d'AI Coordinator — décision du 29 décembre 2026

Planifié après les deux démonstrations Q-A à Q-I, dans M4 existant : [cycle de vie autonome et déploiement maîtrisé](MAINTENANCE_INTELLIGENTE.md#m4--cycle-de-vie-autonome-et-déploiement-maîtrisé-décision-utilisateur-29-décembre-2026). Audit et réutilisation de l'installation existante, artefacts vérifiés, politique explicite révocable, sauvegarde, installation en fenêtre sûre, redémarrage, reprise et restauration automatique. Aucun changement de priorité ni autorisation immédiate de déploiement. La politique M4, une fois explicitement activée, constitue l'exception bornée à l'approbation individuelle d'installation décrite dans les référentiels historiques ; toutes les autres protections restent applicables.

## Trois priorités après la qualification V1
**Décision de l'utilisateur, 27 décembre 2026 : planifié, non démarré.** **Complété le même jour : TESTS, avec l'intelligence de validation, est P0**, à la demande de l'utilisateur ; IA reste majeure. Aucun effet sur la qualification. **Détail et séquence : [programme d'excellence](EXCELLENCE_POST_V1.md).** Ces priorités précisent les [lots A à F existants](INTELLIGENCE_ADAPTATIVE_POST_V1.md#ordre-proposé-après-v1), sans les remplacer : pour éviter la confusion des lettres, elles s'appellent ici DOC, TESTS et IA.

| Priorité | Contenu | Où c'est déjà décrit | Point de départ mesuré le 27/12 |
|---|---|---|---|
| **IA** (C de l'utilisateur), **majeure** ; D66 en P0 | Choisir selon compétence démontrée, disponibilité, coût, quota, rapidité et complémentarité ; supprimer toute dépendance évitable à un fournisseur. [Même logique pour les agents et les outils](INTELLIGENCE_ADAPTATIVE_POST_V1.md#même-logique-pour-les-agents-et-les-outils-spécialisés) | Lot C : [moteur d'arbitrage](INTELLIGENCE_ADAPTATIVE_POST_V1.md#7-moteur-darbitrage-évolutif-des-ia) et [indépendance](INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs) | Constat historique du 27/12 : niveau avancé réservé à Claude et Codex ; hors d'eux, seul OpenCode écrit ; compétence alors déclarative. Voir le suivi de simplification du 29/12 pour les mécanismes présents sur rc8, non encore qualifiés de bout en bout. |
| **TESTS** (B), **P0** : intelligence de validation et optimisation des tests | Choisir les contrôles selon le changement réel, réutiliser les preuves encore valables, dire pourquoi un test est relancé, ne plus relancer un dépassement avec la même limite ([D67, fait](VALIDATION_V1.md#d67-corrigé-après-la-v1-27-décembre-2026)) ; auditer pertinence, couverture, redondance, structure, durée et détection réelle des régressions, puis optimiser ; supprimer la saisie manuelle de la commande de tests, l’application la trouvant et l’essayant elle-même (rattaché le 27/12, voir [D64](PLAN_COORDINATION.md)) | Lots A, B, D et F : [validation adaptative](INTELLIGENCE_ADAPTATIVE_POST_V1.md#validation-adaptative-et-optimisation-des-suites-de-tests-26-décembre-2026) ; mesures : [PERF_RC17](PERF_RC17.md) | 755 fonctions de test, environ 14 000 lignes ; suite entière d'environ 26 min par mode à la rc17 ; couverture inconnue |
| **DOC** (A) ; D65 en P0 | Réduire les redondances, séparer référentiels actifs et archives, garder toutes les exigences, décisions et preuves | Nouveau ; règle « une seule fois » d'[AGENTS](../AGENTS.md) | 39 documents, environ 101 000 mots, dont 38 000 dans VALIDATION_V1 et 14 000 dans PLAN_COORDINATION |

### Critères de réussite
Seuils proposés, à confirmer par l'utilisateur après la première mesure ; ils ne seront pas abaissés pour réussir.

| Priorité | Réussi si | Refusé si |
|---|---|---|
| **IA** | Pour chaque nature de travail (cadrage, réalisation, contrôle, correction), au moins une IA hors Claude et Codex réussit un contrôle caché ; une mission utile complète livrée sans eux ; Claude, puis Codex, puis les deux coupés : aucune mission bloquée si une autre IA démontrée est libre ; chaque choix expliqué ; chaque ressource compatible, accessible et autorisée est raccordée, ou l'intervention qui manque est affichée ; 0 € hors abonnements. Détail : [exigences du 27/12](INTELLIGENCE_ADAPTATIVE_POST_V1.md#exigences-de-lutilisateur-pour-le-lot-ia-27-décembre-2026) | Une IA est écartée seulement parce qu'elle est peu connue ; un travail à risque est livré sur le seul avis d'une IA peu connue ; baisse de qualité non dite ; protection contournée |
| **TESTS** | Défauts volontaires semés dans chaque module sensible : la suite optimisée en détecte au moins autant que l'actuelle ; durée de la suite entière réduite d'au moins 30 %, mesurée trois fois dans les mêmes conditions, avec et sans MXC ; chaque test retiré a un équivalent nommé | Un seul défaut n'est plus détecté ; test supprimé ou seuil abaissé pour gagner du temps |
| **DOC** | Inventaire des exigences, décisions et preuves fait avant : 100 % retrouvées après, dans un document actif ou une archive liée ; chaque sujet n'a qu'une référence active ; documents actifs réduits d'au moins 40 % en mots ; aucun lien cassé ; contexte lu par une mission de même nature en baisse | Une exigence, décision ou preuve perdue ou reformulée ; texte de l'utilisateur modifié |

### Réalisation
- **Par AI Coordinator lui-même**, en missions isolées sur son propre dépôt, avec contrôle caché écrit avant et contrôle par une IA qui n'a rien écrit lorsqu'elle est disponible. Intégration sur accord de l'utilisateur.
- **En parallèle** : les trois audits de départ, en lecture seule et indépendants. Ensuite, une mission par groupe de fichiers : DOC sur `docs/`, TESTS sur les fichiers de test, IA sur la sélection. IA livre avec ses propres tests ; TESTS ne touche pas ceux d'un module en cours de modification.
- **Ergonomie, après la V1** : [aide pédagogique cyan](FONDEMENTS_IHM.md#aide-pédagogique-cyan) sur tous les écrans et [page Paramètres](FONDEMENTS_IHM.md#page-paramètres) en trois catégories, avec les tableaux Agents IA et Outils du lot IA, pour ne pas reprendre deux fois les mêmes pages.
- **Exécution, après la V1** : [exploitation intelligente de Git](INTELLIGENCE_ADAPTATIVE_POST_V1.md#exploitation-intelligente-de-git-27-décembre-2026), rattachée aux lots A, B, D et F. Elle sert les trois priorités ci-dessus : IA pour choisir qui écrit et qui relit, TESTS pour ne pas rejouer inutilement.
- **Ordre en cas de concurrence** (quota, PC occupé, mêmes fichiers) : TESTS (P0) d'abord, puis IA. Missions : D67 (faite), puis D66, puis D65, ordre confirmé par l'utilisateur le 27/12 ; D65 comprend D68 (analyses volumineuses fractionnées, réponses incomplètes récupérées) ; chaque départ demande son accord. Jamais deux suites lourdes ensemble.
- **Limite connue** : dans l'enceinte, 212 tests d'AI Coordinator échouent déjà avant toute modification. TESTS devra traiter ce point, sinon ces missions ne valent que par comparaison.
- **Continuité, 28/12** : [décomposition dynamique des missions et capacités d'autonomie](INTELLIGENCE_ADAPTATIVE_POST_V1.md#décomposition-dynamique-des-missions--consolidation-du-28-décembre-2026), rattachées aux lots existants ; non démarré.
- **Première preuve de IA, acquise le 27/12** : [mission utile livrée sans Claude ni Codex](INTELLIGENCE_ADAPTATIVE_POST_V1.md#première-mission-utile-sans-claude-ni-codex-27-décembre-2026).

### Évaluation continue sur les projets réels
À chaque mission réelle, dans les relevés existants : IA employées et raison du choix, part faite sans Claude ni Codex, interventions de l'utilisateur, corrections, durée, consommation connue, défauts trouvés après livraison. Bilan toutes les dix missions ; une mesure absente est dite inconnue.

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

## Suivi de simplification au service de l'autonomie — 29/12/2026

Suivi transversal des chantiers existants G1, S1–S4, DOC, TESTS et M4 ; aucun nouveau chantier produit. Audit ciblé sur la rc8 (2b1b741), non assimilé à une qualification réelle. Les pourcentages représentent des jalons de travail : diagnostic 20, audit 20, correction 25, tests 20, validation réelle 15.

- Lot 1 (20/100, Copilot sollicité) : reflection.py (niveau_voeu, cadreur), agents.py (lead, eligible, proven), orchestrator.py (_ask, planification, revue). Décomposer avant le refus de sélection ; distinguer difficulté globale et compétence par opération. Préserver gratuité stricte, sécurité et contrôle indépendant. Rejouer la demande complexe de reprise documentaire avec seules ressources économiques, vérifier couverture et refus justifiés. État de l'audit initial, avant la mise à jour ci-dessous.
- Lot 2 (40/100, audit ciblé) : ressources_ia.json, ressources.py, qualification/ressources.py, agents.py. Ollama découvre les offres via /api/tags mais catalogue limité à qwen3:8b ; Releve annonce les nouveautés sans les rendre sélectionnables. Qualifier automatiquement les modèles locaux détectés par nature, réutiliser les preuves valides, sélectionner les variantes effectivement disponibles, actualiser sur changement pertinent. Les groupes quota_partage et leur propagation existent : vérifier persistance, expiration et absence de tentatives redondantes, sans recréer le mécanisme. Aucun téléchargement, coût ou accès non autorisé. Aucun correctif ni essai réel. Coordonner agents.py avec le lot 1.
- Lot 3 (40/100, audit ciblé rc8) : framing_sources.py et reflection.py disposent de manifestes, empreintes, collecte progressive, exclusion des documents déjà relevés et adaptation du contexte/effort. orchestrator.py évite la planification déjà décrite, les tests inchangés à environnement constant et le contrôle déjà enregistré au même commit. Vérifier la réutilisation intermissions et la validité des contrôles si les exigences changent. enclosure.py mutualise les miroirs d'outils ; _prepare réutilise le clone de mission. prepare crée un clone temporaire puis une enceinte qui copie le dépôt : étudier la suppression de cette double préparation à isolation équivalente. _git lance un processus par appel : mesurer puis regrouper les lectures compatibles. PERF_RC17.md : 15 609 commandes Git, 1 488,48 s cumulées, clones 208 s, commandes en enceinte 538,03 s (durées recouvrantes, campagne historique, aucun gain actuel prouvé). Mesurer préparation, copies, Git, tests et appels IA évités séparément, sans diminuer la couverture. Aucun correctif ni essai nouveau.
- Lot 4 (40/100, audit ciblé) : M4 sur lot/m4-mise-a-jour-autonome contient préparation sans IA, tests, fabrication, essai isolé, manifeste signé, veille, installation et restauration. fabrication.candidat exige une version supérieure sur la branche distante autorisée. Sur rc8, orchestrator.integrate et publish fournissent intégration locale protégée et publication de branche de mission, mais ne constituent pas une chaîne automatique de publication de version. Raccorder ces mécanismes sous autorisations explicites et révocables, consolider les missions cohérentes avant incrément pertinent, réutiliser les preuves S4 valides, préserver les fenêtres sûres et protections. Étudier préparation isolée concurrente sans perturber les missions. Qualification M4 réelle et raccordement non démontrés ; aucun correctif.
- Lot 5 (20/100, inventaire partiel) : les états historiques ne constituent pas des instructions actives. M4 : implémentation présente sur lot/m4-mise-a-jour-autonome, qualification réelle et intégration non attestées. Ressources : sur livraison/autonomie-rc8, qualification par nature et observations existent ; propagation des quotas partagés implémentée dans AgentPool, efficacité interaccès à démontrer. Ces états de branches ne valent pas intégration dans developpement. Conserver les historiques datés ; actualiser les référentiels concernés lors de leur intégration. DOC : inventaire exhaustif avant migration, couverture 100 %, référence active unique, réduction de volume et liens vérifiés. D66 : réutiliser les mécanismes existants, audit ergonomique restant.
- Lot 6 : qualification réelle de bout en bout, non commencée.

Ne pas fabriquer une nouvelle version pour ces seuls constats. Intégrer après revue des modifications concurrentes, tests ciblés et preuves ; distinguer tests simulés et usage réel Windows/MXC.

Mise à jour du lot 1 après l'audit : la reprise documentaire libre est traitée au niveau standard uniquement si le relevé est complet, toutes les opérations sont classées sans contradiction et aucune source ne signale un enjeu sensible. Le cas économique simulé couvre cinq énoncés provenant de quatre documents, maintient leurs liens au registre et refuse la consolidation sensible. Sur la base rc8 après intégration : 77 tests ciblés réussis. Aucun appel IA réel ni qualification réelle.


### Consolidation opérationnelle — décisions du 29 décembre 2026

Priorité : éprouver la rc9 en usage réel, sans attendre les quotas Claude/Codex. Ollama intégré (2c4163f), fabrication locale rc9 réussie, installation et qualification réelle à confirmer. GitHub Actions Windows publié (61ea820, correction imports 3922c67) ; première exécution arrêtée à la collecte, seconde en cours au dernier relevé. Ne pas assimiler fabrication ou tests simulés à une qualification.

- DOC / consolidation : comparer les branches divergentes à developpement (base audit 3922c67) : feature/local-agent-bridge (1 commit propre), feature/r2-source-sections (11), feature/r123-consolidation (6), lot/m4-mise-a-jour-autonome (12). Vérifier équivalence des changements, décisions, dépendances, obsolescence et preuves avant toute intégration ; aucune fusion aveugle ni suppression. Les branches universal-ia-antigravity, d66-ergonomie-restante, qualification-ia-locale et perf/tests-rc17 sont ancêtres de la base auditée ; cela ne prouve pas à lui seul l'absence de régression. Préserver main et travaux locaux concurrents.
- S1/G1 : décomposer un objectif global en chantiers indépendants et dépendants, répartir entre ressources autorisées selon capacités prouvées, isoler les modifications, poursuivre les travaux indépendants malgré les blocages, consolider les résultats avec contrôle de cohérence et non-régression. Démontrer une mission réelle de bout en bout sans Claude/Codex, sans dépense ni intervention évitable.
- S4/TESTS/M4 : exploiter GitHub Actions comme ressource de calcul distante pour tests, contrôles et fabrication, en complément des ressources locales. Mesurer référence séquentielle puis parallélisation compatible ; réutiliser les scripts existants, preuves valides et empreintes. Étudier le pilotage direct par le coordinateur via les mécanismes existants, permissions minimales, aucun secret exposé, aucun runner payant ni publication/installation non autorisée. Compatibilité MXC distante et obligations de distribution à vérifier avant diffusion d'installateurs. Le workflow actuel n'est pas encore piloté par AI Coordinator.
- Programme d'excellence / S4 / DOC : auditer après qualification les possibilités de compression sans perte, déduplication, indexation, réduction de contexte IA préservant les exigences et preuves, cache, traitement incrémental, répartition locale/distante, rotation des journaux et maîtrise des sauvegardes. Mesurer temps, mémoire, stockage, tokens et fiabilité avant/après ; réutiliser l'existant, ne retenir que les gains démontrés, préserver intégrité, confidentialité, restauration et couverture. Aucune compression destructive ni migration implicite.

Ces décisions complètent les lots existants, sans nouveau chantier produit. Ordre : qualification rc9 et audit non destructif des branches en parallèle ; intégrations justifiées et optimisations mesurées ensuite. Aucun de ces travaux futurs n'est déclaré terminé.


### S4 — Boucle autonome de correction CI (décision du 29 décembre 2026)

Exigence prioritaire validée : exploiter GitHub Actions comme banc distant piloté par AI Coordinator. Récupérer les résultats et preuves structurées, regrouper les échecs par cause, diagnostiquer, attribuer les corrections aux ressources autorisées disponibles, publier sur une branche isolée, relancer les tests ciblés puis effectuer une validation globale lorsque justifiée. Réutiliser les mécanismes existants de sélection, orchestration, correction, Git et validation ; poursuivre les tâches indépendantes, détecter la stagnation et éviter les relances redondantes. Aucun masquage d'échec, dépense non autorisée ou contournement des protections d'intégration. Les validations locales MXC, matériel et IA locales restent indispensables. Qualification : démontrer une boucle réelle de correction CI avec preuves avant/après, couverture préservée, temps total mesuré et absence d'intervention manuelle évitable. À réaliser dans S4, sans chantier supplémentaire ; non qualifié à ce stade.

**Qualification CI en cours (29 décembre, branche `fix/s4-qualification-windows`)** : les sondes Windows [52562738939](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52562738939) et [52563425363](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52563425363) ont chacune réussi 107/107 tests avec couverture exacte. Correction du comptage des sous-tests et rapport de relance ciblée vérifiés sur les sondes 52549789100 et 52550416226. Le défaut d'accès NUL de l'AppContainer est reproduit par cinq essais (52563656658), puis les cinq réussissent avec l'expérience de handle NUL hérité (52564603484). Cette expérience reste isolée, non intégrée : les contrôles d'enceinte et d'exécuteur sont lancés (52565118585). Aucune désactivation des protections ni suite complète qualifiée ; la mission réelle sur le PC reste à faire.
