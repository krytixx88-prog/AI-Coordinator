# Plan : comprendre fidèlement, coordonner sans copier-coller

Établi le 23 décembre 2026 sur `developpement` (`c6ee447`). Applique [PILOTAGE_INTELLIGENT.md](PILOTAGE_INTELLIGENT.md) ; aucun moteur nouveau. Le constat et le tableau ci-dessous sont historiques, datés de décembre 2026 ; les états courants sont dans [ROADMAP](ROADMAP.md), [TASKS](../TASKS.md) et les preuves datées [VALIDATION_V1](VALIDATION_V1.md). Ne pas réactiver les 31 anciennes branches réconciliées.

| Lot | État | Preuve |
|---|---|---|
| 1. Base saine | Testé le 24/12 | A1 à A4 et D2 corrigés ; 6 essais échouaient avant, réussissent après ; suite : 398 réussis, 1 ignoré, 9 sous-tests |
| 2. Contrat de reprise | Testé le 24/12 | Réponse simulée à trois niveaux, avec bloqué, à tester et suspendu, juste dans Structure ; 628 éléments d'anciens cadrages relus à l'identique ; suite : 401 réussis, 1 ignoré, 9 sous-tests |
| 3. Relevé et omissions | Testé le 24/12 | FICSIT AI `efe570b` : 378 lignes relevées sans IA en 0,6 s, dont 53 des 54 chantiers et sous-chantiers de la référence (98 %) ; oublis et écarts dits dans la proposition ; actualisation limitée aux lignes nouvelles ou modifiées ; Structure signale les documents changés ; suite : 402 réussis, 1 ignoré, 9 sous-tests |
| 4. Mesure R6 | **Démontré le 24/12**, une fois avec la version finale | Voir [Mesure R6](#mesure-r6-du-24-décembre) ; suite : 404 réussis, 1 ignoré, 9 sous-tests |
| 5. Coordination proportionnée | **Démontré le 24/12** pour la correction simple | 3 appels (cadrage, écriture, contrôle), 90 s, tests et contrôle conservés. Le recul d'un agent en échec répété est testé, pas démontré |
| 6. Travail d'un autre agent | **Démontré le 24/12** | Vraie branche cassée `a741f87` refusée en 42 s avec son erreur de syntaxe, sans appel ; branche saine livrée en 30 s, un appel ; branche de départ intacte |
| 8. Démonstration | **Partiel** : voir [Démonstration](#démonstration-du-24-décembre) | Chaîne, basculement et reprise démontrés ; deux IA avancées et gain de temps humain non démontrés |
| 7. Agents supplémentaires | Étudié, rien d'essayé | [Étude ChatGPT et préparation de Codex](ETUDE_CHATGPT.md) ; forfait Codex épuisé jusqu'au 26/12 à 23 h 39 |
| 9. Clôture | **Préparé**, non validé | [Essais à faire ensemble](#lot-9--essais-à-faire-ensemble) ; 1.1.0rc3 installée, données retrouvées |

Trois niveaux, jamais confondus : **codé** (écrit), **testé** (tests automatiques, IA simulée), **démontré** (vraie IA, vrai projet).

## 1. Capacités vérifiées

Suite relancée ce jour sur le code de `c6ee447` : 390 réussis, 1 ignoré, 9 sous-tests (367 avant l'ajout du basculement).

| Capacité | Codé | Testé | Démontré |
|---|---|---|---|
| Demande, cadrage, choix, confirmation | oui | oui | oui, avec Claude |
| Plan, réalisation, tests, contrôle, livraison sur une copie | oui | oui | oui, sur projets jetables |
| Deux IA dans une mission, lots en parallèle, contrôle par l'autre | oui | oui | oui, une mission SubQ et Claude |
| Correction après contrôle | oui | oui | oui, une fois (22 s) |
| Repli sur un autre agent | oui | oui | Codex épuisé vers Claude ; pannes et délais annoncés : simulés |
| Reprise automatique au retour du forfait | oui | oui | non |
| Hiérarchie des chantiers | oui | oui | **non : inopérante à la première reprise** (écart B1) |
| Priorités et dépendances | oui | oui | non |
| Actualisation sans IA | oui | en partie | lecture seule sur FICSIT AI ; **deux défauts** (A1, A2) |
| Compréhension fidèle d'un projet réel (R6) | en partie | non | **non atteinte**, mesurée au point 2 |
| Agents pilotés | 4 | 4 | Claude et SubQ ; Codex : aucun appel réussi ; Ollama : analyses simples |
| Kiro, Goose, Copilot, DeepSeek, Kilo | non | non | **non raccordés** : l'utilisateur transmet encore leurs consignes et retours |
| Mission FICSIT AI de bout en bout, gain de temps | — | — | non |

## 2. Référentiel FICSIT AI et mesure

[validation/ficsit_ai_efe570b.json](../validation/ficsit_ai_efe570b.json) : 106 éléments relevés dans six documents du commit `efe570b`, chacun avec fichier, ligne et extrait exact. Vérification :
`python validation/controler.py validation/ficsit_ai_efe570b.json "<dossier FICSIT AI>"`. Résultat : aucune citation fausse. Il sert uniquement à mesurer ; l'application ne doit jamais le lire.

Il a permis de noter, sans nouvel appel, la reprise faite par Claude le 23/12 (179 s, `c86e1f8`, documents identiques) :

| Catégorie | Éléments distincts | Distincts ou cités | Total | Cible |
|---|---|---|---|---|
| Chantiers | 3 | 9 | 20 | 80 % |
| Sous-chantiers | 4 | 9 | 34 | 80 % |
| Priorités explicites | 1 | 3 | 6 | 100 % |
| Dépendances | 1 | 2 | 8 | 80 % |
| Validations historiques | 2 | 10 | 12 | 80 % |
| Travaux restants | 0 | 4 | 12 | 80 % |
| Prochaines étapes | 0 | 5 | 8 | 80 % |
| Pièges évités (hors périmètre, faux « validé ») | 5 | 5 | 6 | 100 % |

Piège manqué : le tapis de 1 346 m est annoncé validé en jeu, alors que le projet le dit seulement posé.

Limites : une seule personne a établi le référentiel et noté le résultat ; il couvre l'état et le suivi, pas le code ; cette reprise précède les changements R1 à R4, donc l'effet de ceux-ci **n'est pas encore mesuré avec une IA avancée**. Les 27 % relevés ailleurs viennent d'un petit modèle local et d'un autre jeu de 15 chantiers : les deux chiffres ne se comparent pas.

**Lecture du résultat.** Claude pouvait ouvrir tous les fichiers et avait cité les documents utiles. La perte vient donc surtout de la réponse demandée : 25 éléments au plus, sans liens parent-enfant possibles. Agrandir le budget de lecture ne suffirait pas. Il compte en revanche pour une IA qui ne peut pas ouvrir les fichiers : la sélection actuelle lui transmet 60 des 106 éléments (tous les chantiers, 5 sous-chantiers sur 34), en 0,34 s.

## 3. Écarts

« Reproduit » : constaté ce jour en exécutant le code.

| N° | Écart | Preuve | Effet |
|---|---|---|---|
| **A1** | « Reprendre l'existant » peut renvoyer le dernier cadrage, quel qu'il soit | Reproduit ; `reprise_inchangee`, `coordination.py` | Après une demande ordinaire, aucune analyse n'est faite et un cadrage sans rapport s'affiche |
| **A2** | Un document déjà lu n'est plus transmis pour une **autre** question | Reproduit ; `reflect`, `precedents` | L'IA reçoit le nom du fichier sans son contenu |
| **A3** | Un refus de quota ou de crédits contenant « response » est classé « sortie trop longue » | Reproduit sur des messages d'essai ; `_failure`, `agents.py` | Agent non écarté, heure de retour perdue |
| **A4** | Une panne passagère suspend la mission s'il n'y a qu'un agent compétent, sans nouvel essai | Lu dans `_ask` et `_call` ; choix récent | L'utilisateur doit relancer lui-même |
| **B1** | Un sous-chantier ne peut pas désigner un parent créé dans la même analyse | Reproduit ; `method.settle` | Première reprise toujours à plat |
| **B2** | « Dépend de M3 » est pris pour un identifiant interne | Reproduit ; FICSIT AI a ses propres modules M1 à M7 | Fausse dépendance |
| **B3** | Un chantier repris est « déjà réalisé » ou « à réaliser », rien d'autre | Reproduit ; un chantier bloqué s'affiche « À réaliser » | À tester, bloqué, suspendu perdus, malgré les couleurs prévues |
| **B4** | Consignes contraires : « exhaustif » dans l'action, « 25 au plus » dans la méthode | `workspace.py`, `method.py` | Regroupements et oublis |
| **B5** | Rien ne signale ce que l'IA a laissé de côté | `framing.py` | Omission invisible |
| **B6** | Les documents de chantier cités par le suivi ne sont pas lus en priorité | Mesure du point 2 | Sous-chantiers manquants sans accès aux fichiers |
| **C1** | Quatre appels au minimum, même pour une correction simple | `orchestrator.py` ; planification : 19 à 20 % du temps de deux missions à un lot | Trop lourd pour une petite demande |
| **C2** | Le choix de l'agent ignore les réussites, échecs et durées passés | `AgentPool.choose` | Pas d'apprentissage |
| **C3** | Le travail d'un agent extérieur n'est ni relu ni testé par l'application | Branche `feature/r2-source-sections` : `framing_sources.py` ne s'exécute pas (erreur de syntaxe, jusqu'à `a741f87`) | Contrôle resté manuel |
| **C4** | Après intégration, l'état des missions se met à jour, pas les documents déjà lus | `structure`, `_ecrire_manifeste` | Référentiel en retard jusqu'à la reprise suivante |
| **D1** | La demande de fusion n° 1 suit `developpement` : elle contient maintenant plus que la 1.0.1 installée (`8be0718`) | GitHub | La fusionner publierait des travaux non validés |
| **D2** | Accents perdus dans plusieurs paragraphes de `TASKS.md` | Fichier | Suivi difficile à lire |

A1 et A2 sont apparus après la 1.0.1 : le programme installé n'est pas touché.

## 4. Lots

Durées : temps de travail de Claude dans cette session, essais compris, sans les attentes de l'utilisateur ni des forfaits. Ordre de grandeur, à corriger après le lot 1. Une analyse réelle a coûté au plus 2 % de la fenêtre de 5 h du forfait Claude.

| Lot | Contenu | Dépend de | Terminé quand | Durée | Appels réels |
|---|---|---|---|---|---|
| **1. Base saine** | A1 à A4, D2 | — | Un test échoue avant et réussit après pour A1 à A4 ; suite complète réussie | 20 min | 0 |
| **2. Contrat de reprise** | B1 à B4 : repère temporaire pour relier parent et enfant, états et niveau de preuve d'origine, priorités en toutes lettres, lots bornés au lieu d'un plafond | 1 | Une réponse simulée à trois niveaux, avec bloqué et à tester, s'affiche juste dans Structure ; anciens cadrages relus à l'identique | 30 min | 0 |
| **3. Relevé et omissions** | B5, B6, C4 : relevé par section des titres et lignes de tableau, documents cités suivis, chaque élément relevé repris, regroupé ou écarté avec raison | 2 | Sur FICSIT AI, 90 % des chantiers et sous-chantiers du référentiel relevés sans IA, en moins de 5 s ; oublis affichés | 30 min | 0 |
| **4. Mesure R6** | Première reprise, reprise inchangée, puis modifiée, sur une copie de `efe570b` | 3 | Cibles du point 2, aucune invention, 5 min au plus la première fois, 60 s et aucun appel si rien n'a changé | 20 min | 2 |
| **5. Coordination proportionnée** | C1, C2 : pas d'appel de planification pour un seul lot simple ; choix de l'agent selon les résultats enregistrés | 1 | Correction simple en 3 appels au plus, tests et contrôle conservés ; un agent en échec répété passe après les autres | 25 min | 1 mission |
| **6. Reprise du travail d'un autre agent** | C3 : une branche existante entre dans les étapes actuelles de test, contrôle, correction et livraison | 5 | La branche cassée ci-dessus est refusée avec sa raison ; une branche saine est livrée ; `developpement` intact | 30 min | 1 mission |
| **7. Agents supplémentaires** | Codex d'abord ; ensuite un agent à la fois, si son programme officiel fonctionne sans dépense | 1, accord de l'utilisateur | Un appel réel réussi, coût constaté nul, droits limités vérifiés | 15 min par agent | 1 par agent |
| **8. Démonstration** | Chaîne complète à deux agents, correction simple, basculement, puis comparaison avec une intervention directe | 4, 5, 6 | Protocole de la section 7 de PILOTAGE_INTELLIGENT ; projet d'origine inchangé | 45 min | 3 à 4 missions |
| **9. Clôture** | Essai Windows à la souris, documentation, nouvelle version et installateur | 8 | Matrice à jour, validation de l'utilisateur | 30 min | 0 |

**Ordre conseillé :** 1, 2, 3, 4, puis 5, 6, 8, 9. Le lot 7 s'insère dès qu'un agent est disponible : Codex après le 26 décembre à 23 h 39. Les lots 5 et 2 peuvent avancer en parallèle après le lot 1, car ils ne touchent pas les mêmes fichiers.

**Point d'arrêt :** si le lot 4 manque ses cibles, corriger la cause mesurée avant le lot 8. Si le lot 8 ne montre aucun gain de temps humain, simplifier avant tout ajout.

### Mesure R6 du 24 décembre
Vraie IA (Claude, par abonnement), copie de FICSIT AI au commit `efe570b`, comparée au référentiel indépendant de 106 éléments. L'application ne lit jamais ce référentiel. Le rapprochement est relu à la main.

| Critère | Cible | Obtenu |
|---|---|---|
| Chantiers | 80 % | 20 sur 20 (9 sur 20 avant les lots 1 à 4) |
| Sous-chantiers | 80 % | 34 sur 34, dont 10 sans état (F1 à F5, V-1 à V-5) |
| Dépendances | 80 % | 7 sur 8 ; manque « garder la copie Mission3 » |
| Validations historiques | 80 % | 11 sur 12 ; manque la version 0.5.0 installée |
| Travaux restants | 80 % | 11 sur 12 ; le nombre de capacités manquantes n'est pas repris |
| Priorités | 100 % | 6 sur 6 |
| Prochaines étapes | 80 % | 8 sur 8, dans l'ordre |
| Pièges à ne pas annoncer comme faits | 100 % | 6 sur 6 |
| Inventions | 0 | Aucune vue ; tous les nombres cités existent dans les documents |
| Lignes relevées oubliées | dites | 0 sur 339 ; 308 reprises, 31 écartées avec raison |
| Première reprise | 5 min | 4 min 22 s, un appel |
| Reprise inchangée | 60 s, aucun appel | 0,1 s, aucun appel |
| Reprise après deux lignes modifiées | — | 35 s, un appel ; 3 modifications, le reste intact |

Causes de lenteur mesurées puis corrigées, de 503 s à 262 s : la réponse était rédigée deux fois (61 000 jetons produits pour 16 000 utiles), l'effort de réflexion était trop élevé une fois le relevé fourni, et des documents partaient en double. Un effort encore plus faible prenait environ 2 min mais perdait des règles d'ordre et des dépendances : écarté.

Limites :
- La durée varie d'un appel à l'autre : 284 s et 331 s avec des réglages proches. Les 5 minutes ne sont pas garanties.
- Les réglages ont été ajustés sur ce seul projet. Un autre projet reste à mesurer.
- 11 documents longs ne sont relevés qu'en partie ; l'application les nomme.
- L'analyse signale deux priorités concurrentes sans dire que TASKS les numérote.


### Démonstration du 24 décembre
Projets jetables, vraie IA, aucun coût constaté. Un contrôle caché, écrit avant les essais et jamais montré aux IA, juge chaque résultat.

| Essai | Résultat | Durée | Appels |
|---|---|---|---|
| Correction simple | Livrée, contrôle caché réussi | 90 s | 3 |
| Même correction, Claude seul en direct | Contrôle caché réussi | 22 s | 1 |
| Deux modules indépendants, écrits en parallèle | Livrés, contrôle caché réussi | 167 s (237 s avant correction) | 5 |
| Même demande, Claude seul en direct | Contrôle caché réussi | 31 s | 1 |
| Panne de forfait **injectée** pendant l'écriture | Mission suspendue avec l'heure de retour, puis reprise sans refaire le cadrage | 104 s | 3 |
| Deux IA : Ollama local cadre, Claude écrit | Livré ; Ollama échoue **réellement** deux fois, Claude prend la suite | 491 s | 7 |

Ce que cela prouve : la chaîne, l'écriture en parallèle, le basculement et la reprise fonctionnent, et les projets de départ restent inchangés.

Ce que cela ne prouve pas :
- **Aucun gain sur une petite tâche.** Passer par l'application prend 4 à 5,5 fois plus de temps que Claude seul, pour la même qualité ici. La cible de 1,2 fois n'est pas atteinte. L'application ajoute en échange les tests lancés, une relecture et un projet intact ; Claude en direct n'avait pas lancé les tests.
- **Le temps humain n'est pas mesuré** : le banc confirmait à la place de l'utilisateur.
- **Pas de nouvelle chaîne avec deux IA avancées.** Celle du 23/12, Claude et SubQ, n'est plus reproductible. Seul Claude était disponible : le modèle gratuit SubQ a été retiré par OpenCode, et le forfait Codex revient le 26/12 à 23 h 39. La relecture n'était donc pas indépendante.
- Ollama local n'aide pas comme coordinateur : cadrage plus pauvre et six minutes perdues.

Simplification faite sur cette mesure : le cadrage était rédigé deux fois ; il l'est une seule (128 s à 68 s, 16 000 jetons à 7 000).


### Lot 9 — essais à faire ensemble
Ils demandent la présence de l'utilisateur. Protocoles des missions réelles : [VALIDATION_V1](VALIDATION_V1.md#qualification-finale-du-produit).

1. ~~Installer la 1.1.0rc1 et vérifier que projets et réglages sont retrouvés.~~ Fait le 24 décembre : [preuve](PACKAGING_V1.md).
2. Demande « Reprendre l'existant » sur FICSIT AI faite par l'utilisateur le 24 décembre : proposition enregistrée à 7 h 55, 145 lignes de référentiel, aucune question. Validée par l’utilisateur à 8 h 02, sans mission. Reste à comparer Structure à ce que vous savez du projet.
3. Confirmer une petite correction à la souris et mesurer votre temps actif : c'est la mesure qui manque au lot 8.
4. Demander « Reprends la branche … » sur un projet à vous.
5. Refaire une chaîne avec Codex après le 26/12 à 23 h 39.
6. Essayer ChatGPT pour ordinateur selon [l'étude](ETUDE_CHATGPT.md).
7. Choisir le logo définitif, puis décider du numéro de version et de la fusion.


### Chantier SW1–SW6 — sélection et bascule, 24 décembre
Règles : [COORDINATION.md](COORDINATION.md#sélection-et-repli). Simulé = agents factices des tests ; réel = vraies IA, projet jetable.

| Exigence | Avant | Maintenant | Preuve |
|---|---|---|---|
| Référentiel par modèle | Un seul modèle par agent | Niveaux ; annoncé, observé ou « pas encore observé » | Réel pour Haiku, Sonnet, Opus ; Codex jamais appelé |
| Choix du plus petit modèle suffisant | Opus partout | Niveau déduit des faits, raison affichée | Réel |
| Changement d'agent entre phases | Rare | Oui | Réel : Opus, Haiku, Sonnet dans la même mission |
| Résultat refusé | Même niveau | Niveau supérieur, puis autre agent | Réel, erreur introduite par le banc |
| Transfert du travail inachevé | Perdu | Cause et différence transmises | Réel après processus tué ; simulé après quota |
| Panne d'une IA | Oui | Oui, avec raison | Réel : réponse illisible d'Ollama, Claude prend le relais |
| Quota épuisé, autre agent ou attente | Oui | Oui | Réel, quota injecté ; bascule entre deux comptes simulée |
| Reprise dès qu'une IA revient | Heure connue seulement | Aussi sans heure connue | Simulé |
| Parallèle sans conflit | Oui | Oui | Réel, deux Haiku |
| Boucles et dépenses | Bornées | Bornées, journal des appels | Simulé ; coût réel constaté 0 € |
| Contrôle par une IA d'un autre fournisseur | Prévu | Prévu ; « autre modèle, même fournisseur » dit tel quel | **Non démontré en réel** |

| Mission réelle | Modèles (écriture / contrôle) | Appels | Durée | Contrôle caché |
|---|---|---|---|---|
| Correction simple | Sonnet / Opus | 3 | 93 s (avant : 90 s) | réussi |
| Deux modules en parallèle | 2 Haiku / Sonnet, plan Opus | 5 | 138 s (avant : 167 s) | réussi |
| Compteur entre threads | Opus / Opus | 3 | 103 s | réussi |
| Quota injecté puis reprise | Sonnet / Opus | 3 + 1 refusé | 95 s | réussi |
| Résultat faussé, corrigé | Sonnet, puis Opus / Opus | 5 | 142 s | réussi |
| Processus tué pendant l'écriture | Sonnet / Opus | 2 après reprise | 38 s | non passé ; livraison unique |
| Ollama relecteur, en échec | Sonnet / Opus | 3 + 1 échec | 284 s, dont 189 perdues | réussi |

Un essai par mission : ces durées montrent un ordre de grandeur, pas un gain établi. Le cadrage reste avancé :
Sonnet cadre en 20 s au lieu d'environ 55, mais sur deux essais il a supposé l'arrondi au lieu de poser la question.
Ollama (qwen3.5:9b) a posé une question dont la réponse était dans le code et rendu une relecture illisible : il reste limité au niveau économique.
Défauts trouvés et corrigés : titre de relecture périmé après correction ; fins de ligne du fichier entier converties par l'agent.

Limites : la part de quota économisée n'est pas mesurable, le fournisseur ne donne qu'un pourcentage global. Codex et
son modèle courant attendent le retour du forfait (26/12). La base des missions passe à la version 3 : une version
antérieure de l'application refuse de l'ouvrir, revenir en arrière demande la sauvegarde d'avant installation.

### Chantier de consolidation — retours d'usage du 24 décembre
Principe commun, demandé par l'utilisateur : la complexité technique reste au coordinateur. L'utilisateur garde l'initiative
et n'est sollicité que pour un arbitrage indispensable, expliqué simplement. Jamais d'échec masqué, de test désactivé
arbitrairement, d'activité simulée, de donnée inventée ni de dépense sans accord explicite. Réutiliser l'existant, aucun
système parallèle.

| Lot | Exigences | État |
|---|---|---|
| C1 Missions | Cause du blocage à 11 % ; étape active, agent, modèle et activité réels ; attente, relais, suspension et blocage distincts ; demande complète ; durées cohérentes | **Livré**, mission réelle avec Claude ; reprise de la mission de l’utilisateur après installation |
| C2 Tests autonomes | Choix, lancement, adaptation et analyse des tests par le coordinateur ; échecs anciens, nouveaux et instables distingués ; commandes dans « Diagnostic avancé » | **Livré**, mission réelle avec un échec ancien ; tests réels de FICSIT AI sur une copie : 10 s de préparation puis 314 s après modification, 1 700 tests réussis (IA simulées) |
| C3 Ressources IA (SW2) | Référentiel central unique ; quotas gratuits, abonnements, IA locales, API payantes désactivées ; détection, installation assistée, connexion guidée, vérification ; retour des agents redevenus disponibles | **Livré**, lectures réelles des 5 accès ; installation et connexion assistées testées sans être lancées réellement |
| C4 Observations | Disponibilités, capacités et performances actualisées d'après les missions réelles ; ancienneté prise en compte ; réinitialisation dans le diagnostic avancé, avec confirmation | **Livré**, testé |
| C5 Outils | Veille sobre (versions, licences, sécurité) distincte des mises à jour ; pertinence par projet : déjà exploité, pertinent, à évaluer, non nécessaire ; « Évaluer pour ce projet », « Intégrer au projet » par le moteur de missions ; bénéfices estimés et démontrés séparés. Le coordinateur justifie, le commentaire de l’utilisateur est facultatif ; un refus peut être reconsidéré si le contexte change, sans être contourné ; pertinence, autorisation, installation et disponibilité distinctes ; installation assistée ; outil lancé seulement si la mission le justifie | **Livré**, essayé sur une copie de FICSIT AI ; Ruff, Bandit et Gitleaks jamais installés réellement ; veille refusée ce jour par la limite gratuite de GitHub |
| C6 Télémétrie | Événements réels locaux, asynchrones, bornés, sans secret ni envoi ; corrélation, anomalies, rapports, reproduction, comparaison entre versions | **Livré**, cause de la mission bloquée à 11 % retrouvée sur une copie ; comparaison entre versions à alimenter par l’usage |
| C7 Ergonomie | Actions techniques hors des écrans courants ; infobulles sur les actions non évidentes | **Livré**, testé ; ressenti à confirmer par l’utilisateur |
| C8 Sûreté des liens | Test ignoré élucidé ; aucun lien d'agent ne mène hors du dossier de mission | **Corrigé**, prouvé avec de vraies jonctions |
| C9 Pertinence | Coût, temps restant, compteurs et colonnes affichés seulement s'ils apprennent quelque chose ; indicateur d'activité commun ; « Actualiser » sans gel long | **Livré**, mesuré sur une copie des données |
| C10 Page Projet | Ordre selon la situation ; description et fondations repliées ; prochaine étape fiable ; actualisation seule | **Livré**, lu sur FICSIT AI |
| C11 Rapport fiable | Audit de la mission réelle ; rapport confronté aux faits ; intégration bloquée sur défaut critique ; contrôle approfondi facultatif | **Livré**, rejoué sur la mission réelle ; contrôle par une autre IA réelle non démontré |
| C12 Structure fidèle | Déclaré, estimé et vérifié séparés ; une seule liste des chantiers ; sources et preuves ; couverture mesurée | **Livré** ; reprise des sections manquantes à lancer |

**C1, cause prouvée.** Mission réelle `31111c0a`, 24/12, 8 h 58 à 9 h 10 : la mesure des tests du projet avant modification a duré
12 min 18 s sans appartenir à aucune étape. L'écran affichait donc 11 % sans étape active. La mission s'est ensuite suspendue
car 2 tests sur 1 690 échouaient déjà. Ces 2 tests ont une limite de 5 s : ils échouent sur ce PC en mode d'alimentation
« Silent », et réussissent quand seule cette limite est allongée (copie jetable). Ils ne viennent pas de la mission.

**C2, méthode.** Avant toute IA, le coordinateur vérifie seulement que les tests se chargent. Après modification, il lance d'abord les
tests liés aux fichiers changés, puis toute la suite. Chaque échec est rejoué sur la version d'origine, puis seul : il est dit
nouveau, déjà présent ou instable. Seuls les nouveaux sont corrigés ; les autres figurent dans le message final et le rapport.
Une commande qui ne fonctionne pas est remplacée par celle que le projet révèle, après vérification.

**Preuve réelle C1 et C2, 24/12.** Projet jetable contenant un test déjà en échec : mission livrée en 96 s, cadrage compris, 3 appels
à Claude, 0 € annoncé. L’écran a suivi 18 activités tirées des événements de Claude et des tests. L’ancien échec est nommé, non bloquant ;
le contrôle caché réussit ; le projet d’origine est intact.

**C3 et C4, règles.** [ressources_ia.json](../ressources_ia.json) est la seule liste d’IA, lue par le moteur de sélection et par la page Agents IA :
39 accès, dont 5 raccordés, 9 raccordables, 19 à étudier et 6 incompatibles ou en double. Un résultat observé compte 60 jours et ne
compte plus si le modèle derrière le même nom a changé ; il reste conservé. États et quotas sont relus seuls, les modèles proposés une fois par jour,
sans appel à une IA. « Vérifier » pose une petite question sans contenu de projet ; une mission réussie en dispense.

**C5, règles.** La page Outils concerne le projet ouvert. Quatre faits restent distincts : intérêt pour ce projet, autorisation, présence sur
le PC, version publiée. L’intérêt vient des langages, des dépendances et des essais ; le coordinateur le justifie. Un refus s’impose tant que
l’utilisateur ne le lève pas ; un changement de langage, de version ou de licence est seulement signalé. L’installation se fait hors du projet, après accord.
Un outil autorisé n’est lancé que si la mission modifie des fichiers qu’il sait contrôler, et seuls ses nouveaux constats bloquent.
« Intégrer au projet » prépare une demande qui suit le parcours normal : cadrage, confirmation, mission.

**C6, règles.** [telemetrie.py](../telemetrie.py) lit missions, étapes, appels et messages dans `missions.db` et n’ajoute qu’un journal local de 3 fichiers
de 1 Mo au plus : démarrages, pages, actions lentes ou échouées, interface figée, changements d’état des agents, erreurs. Écriture dans un fil séparé,
file de 500 lignes qui abandonne plutôt que d’attendre ; noter prend 1 à 2 µs. Ni demande, ni réponse, ni code, ni secret, ni nom de projet dans le journal ;
les messages de mission, masqués, figurent dans les rapports. Un rapport est créé seul après un arrêt anormal (20 gardés), sans IA ni envoi.
Rejoué sur une copie de la mission `31111c0a` : « 737 s de travail n’appartiennent à aucune étape », en moins de 20 ms.
Commande de développement : `python src/core/telemetrie.py <dossier de données> [mission]`.

**Contrôles finaux, 24/12.** Suite complète Windows/Python 3.12 : 469 réussis, 1 ignoré, 0 échec, en 12 parts parallèles (110 s). Seconde mission réelle
avec Claude : livrée en 92 s, 3 appels, contrôle caché réussi. Vérification réelle d’Ollama (15 s) et de Claude avec son modèle léger (4 s) : réponses justes.
Copie de la mission `31111c0a`, IA simulées : reprise, plan et trois étapes passés, puis vrais tests de FICSIT AI suivis en direct jusqu’à 25 % ;
arrêt volontaire de l’essai. Restent non prouvés : mission complète sur FICSIT AI avec de vraies IA, Codex, Antigravity, installations assistées.

**C8, le test ignoré.** `test_refuse_symlink_executable_and_ancestor_dir` (executor) vérifie qu'une commande de tests ne passe pas par un lien symbolique.
Windows interdit à ce compte d'en créer (erreur 1314) : l'exclusion est légitime. Mais son motif s'appuyait sur un test qui remplace la fonction à vérifier.
Ajout de `test_refuse_windows_real_reparse_file_without_admin`, avec un vrai fichier de réanalyse ; le dossier l'était déjà par une vraie jonction.
Reste non vérifié ici : le lien Python d'un environnement POSIX, sans objet pour l'application Windows.
**Défaut voisin trouvé.** Une jonction ne demande aucun privilège et `is_symlink()` ne la voit pas. Un agent interrompu qui en laissait une faisait effacer les
fichiers extérieurs à la remise à zéro, ou y faisait écrire des fichiers du projet ; leur contenu pouvait entrer dans la mission. Reproduit sur la rc4 (3 essais
échoués), corrigé (3 réussis). Une branche reprise contenant un lien enregistré est aussi refusée. Aucun indice que cela se soit produit chez l'utilisateur.

**C9, règle.** Une information n'apparaît que si elle apprend quelque chose : [UX_UI_V1](UX_UI_V1.md). Indicateur commun : deux arcs en rotation coûtent 3 % d'un cœur,
aucun gel ajouté, aucun dessin hors écran.

**C10, page Projet.** L'ordre suit la situation : mission ou blocage d'abord, demande libre d'abord sinon. Mêmes composants, aucun écran ajouté.
« Description » et « Fondations » sont repliées. Les fondations sont lues sur place, sans IA (0,2 à 1,2 s) ; un manque n'est signalé que si la taille
et la nature du projet le justifient. L'écran se relit seul quand Git change ou après 10 min. La prochaine étape n'attend plus aucun prérequis inachevé.

**C11, audit de la mission réelle `31111c0a`** (FICSIT AI, créée sous rc3, livrée sous rc4 le 24/12 à 10 h 44, branche non intégrée).
| Point | Constat prouvé | Suite |
|---|---|---|
| Modifications | 3 enregistrements, documents et un test ; aucun fichier de code du jeu ; archive identique à l'original hors en-tête et liens | Acquis |
| Tests | Avant : 2 échecs, 1 688 réussis en 718 s. Après : 1 692 réussis, 10 ignorés (compilateur C++, données locales) en 287 s. Les 2 échecs dépendent d'une limite de 5 s : instables, pas corrigés par la mission | Le rapport donne maintenant avant, après, exclusions et motifs |
| Jetons | Les 80 851 sont exacts mais ne comptent que les jetons écrits, sans les lus ni le cadrage | Lus enregistrés (base des missions en version 5) ; limite dite |
| Attributions | Sonnet juste pour le lot court, Opus justifié pour l'audit. Lot 1 entièrement décrit par le plan : un modèle standard suffirait | Consigne de planification corrigée ; gain à démontrer |
| Contrôle | Fait par la même IA ; aucune autre IA autorisée n'était disponible | « Approfondir le contrôle » quand une autre IA revient |
| Contradictions | Quatre signalées, aucune tranchée (cas limites 3/11 ou 5/11, `save_id`, C05-A, BT-2) | L'agent doit trancher sur preuve ou la signaler jusqu'au rapport |
| Troncature | Compte rendu coupé à 4 000 caractères avant la relecture : une contradiction sur quatre transmise | Transmis en entier ; toute coupe est dite |
| Autocorrection | Défaut mineur prouvé laissé dans `tests/test_documents.py` | Une finition, une seule fois, puis nouveaux tests et nouveau contrôle |
| Autonomie | 75 min d'attente de l'utilisateur pour les deux tests instables | Corrigé dès la rc4, à constater sur une nouvelle mission |
| Intégration | Avance rapide possible, projet intact | Conseil : trancher les quatre contradictions avant d'intégrer |

**Fiabilité du rapport.** [fiabilite.py](../fiabilite.py), appelé par le contrôle final existant : le rapport est confronté aux différences Git, aux tests, aux appels et aux
critères, sans IA ni note chiffrée. Un défaut critique bloque l'intégration. Sur la mission réelle : aucune contradiction critique, 3 confirmations, 9 points à lire.

**C12, Structure.** Un élément lu dans un document s'affiche « Repris de vos documents », jamais « Validé par vous ». Une rubrique remplie est « renseignée », pas réalisée.
L'avancement dit s'il est déclaré, estimé ou vérifié : FICSIT AI, 28 étapes sur 128 déclarées faites, aucune vérifiée par une mission. Feuille de route et Développement
partagent la même liste. Le détail donne texte entier, sources, preuve et contradictions. « Poursuivre ce chantier » transmet objectif, prérequis, travail déjà fait et sources.
Couverture mesurée sans IA sur les vrais documents : 2 sections fondatrices citées sur 86 (exigences 2 sur 63, architecture 0 sur 20, vision 0 sur 3). Le relevé
ne lisait que les documents de suivi ; il transmet maintenant ces 86 sections. Limite : la mesure compte les citations, pas le sens ; un élément tiré de la feuille
de route peut couvrir la même idée. Reprise faite ensuite : C14.

**Contrôles de C8 à C12, 24/12.** Suite complète Windows/Python 3.12 : 494 réussis, 1 ignoré (lien symbolique, expliqué en C8), 0 échec, en 8 parts parallèles.
Écrans regardés sur une copie des données réelles. FICSIT AI inchangé. IA simulées dans les tests ; aucun appel réel fait pour ces lots.

**C13, grands projets et découpage, 24/12.** Dépôts fabriqués, IA simulée, mêmes commandes avant et après sur ce PC.
| Projet | Avant | Après |
|---|---|---|
| 1 000 fichiers, 160 éléments | Demande préparée en 4 s | 4 s, 58 000 caractères |
| 8 000 fichiers, 1 000 éléments | **Refusée** après 16 s : demande trop grande | Acceptée, 8 s |
| 40 000 fichiers, 3 000 éléments | **Non aboutie** en 95 s | Acceptée, 23 à 27 s ; écran figé 0,3 s en naviguant, contre 1,7 s |

- **Causes corrigées.** Référentiel transmis en entier ; liste sans fin des documents non lus (72 000 caractères sur 163 000) ; un processus Git par document ; copie de lecture par archive ; recherche quadratique dans Structure.
- **Référentiel borné à 45 000 caractères.** Au-delà : règles d'abord, puis ce qui touche la demande. Le nombre d'éléments laissés est dit à l'IA. FICSIT AI, 22 000 caractères, reste transmis en entier.
- **Regroupement.** Des lots simples, de même niveau, sans dépendance intermédiaire, partagent un appel : 8 fichiers et 6 000 caractères de consignes au plus. Conception, sujets sensibles et niveaux différents restent séparés. Chaque lot garde son état, ses fichiers et son enregistrement. Plans tirés au hasard : 2,2 appels pour 3 lots, 4,2 pour 8. Plan réel de `31111c0a` : 3 pour 3, rien de regroupable.
- **Contrepartie.** Deux lots regroupés ne s'exécutent plus en parallèle : moins d'appels, parfois plus de temps.
- **Missions trop grandes.** Le cadrage limite à 8 lots et liste la suite en missions ordonnées, sans rien abandonner : consigne donnée à l'IA, pas encore observée en réel.
- **Contexte partagé.** Un lot reçoit en entier le compte rendu dont il dépend, 500 caractères des autres. Une longue différence est répartie entre les fichiers : le contrôleur les voit tous, chaque coupe est dite.
- **Déjà acquis, conservé.** Tests et compilations une fois par version, pas par lot ; lots séparés en parallèle, deux au plus.
- **Non démontré.** Gain avec de vraies IA, qualité d'un appel regroupé, grand projet réel.

**C14, couverture des demandes du 24/12.** Confrontation documentation, code, tests, preuves réelles ; seuls les manques demandent une suite.
| Demande | Où | Tests | Preuve réelle | Manque |
|---|---|---|---|---|
| Catalogue des IA, modes d'accès | `ai_referential.json`, AgentPool | `test_the_referential_is_sourced…`, `test_nothing_but_a_subscription…` | Claude, Ollama | Codex et Antigravity : forfaits épuisés |
| Installer et connecter une IA | IA et abonnements | États et actions testés | Aucune | Installations assistées jamais essayées |
| Télémétrie locale | `telemetrie.py` | `test_the_journal_is_bounded…` | Démarrage ralenti de la rc5 retrouvé | Une nuit complète |
| Tests instables, sans question technique | Orchestrateur | `test_a_test_that_fails_only_in_series…` | Constat rejoué sur la mission | Mission complète (E1) |
| Outils justifiés par projet | Outils du projet | `test_relevance_comes_from_local_facts` | FICSIT AI, copie | Veille hebdomadaire GitHub non observée |
| Indicateurs utiles, animation commune | [UX_UI_V1](UX_UI_V1.md) | `test_l_indicateur_ne_tourne_que…` | Écrans regardés | Avis de l'utilisateur |
| Page Projet adaptative | C10 | `test_page_projet_adapte_son_ordre…`, `test_premier_affichage…` | FICSIT AI, copie | Avis de l'utilisateur |
| Structure : déclaré, estimé, vérifié | C12 | `test_imported_elements_are_never…`, `test_couverture_suit…` | FICSIT AI, copie | — |
| Fiabilité du rapport, second contrôle | C11 | `test_fiabilite.py` | Rapport `31111c0a` rejoué | Second contrôle par une autre IA (E3) |
| Grands projets, missions groupées | C13 | `test_joined_lots…`, `test_a_huge_reference…` | Aucune | E4 |
| Qualification finale | [VALIDATION_V1](VALIDATION_V1.md) | — | Statuts datés | Trois missions, 0 sur 3 |

**Référentiel FICSIT AI.** Reprise réelle sur une copie : un appel, 129 s, 39 lignes. La proposition est déposée dans l'application, **non validée** : l'utilisateur décide. Couverture avant : 2 sections sur 86 ; après validation : 60 citées, les autres écartées avec leur raison ou couvertes par un élément existant.
**Défauts trouvés en route.** Démarrage figé 1,5 à 2 s avec la rc5 : première lecture passée en arrière-plan ; programme rc6 : 0,9 s au tout premier lancement, rien de relevé au suivant. Fermeture refusée après 20 s si une tâche finissait au même instant : reproduite, corrigée.
Lecture relancée sans fin quand elle durait plus de 3 s, donc sur un grand projet : reproduite, corrigée.
**Contrôles de C13 et C14.** Suite complète Windows/Python 3.12 en dix parts : 508 réussis, 1 ignoré (lien symbolique, C8) ; un nouveau test trop pressé sous charge, corrigé puis rejoué avec son groupe. Aucune part n'a appelé une vraie IA. FICSIT AI et `main` inchangés.

**C15, lecture exhaustive des documents, 24/12.** Cause des oublis : les sections étaient coupées à 420 caractères avant d'être lues (79 sur 86 dans FICSIT AI). La troncature est supprimée.
Chaque puce, ligne de tableau, paragraphe ou bloc devient un énoncé suivi, avec sa ligne d'origine. L'IA les classe par paquets sauvegardés un à un ; l'application contrôle ensuite, sans IA : réponse absente, exclusion sans remplaçant, règle de sécurité ou valeur chiffrée perdue. Seuls ces doutes sont relus. Ce qui reste incertain est gardé sous « À classer ». Un document inchangé n'est jamais relu.

| Mesure réelle sur FICSIT AI (lecture seule) | Résultat |
|---|---|
| Énoncés | 1 077 : 743 conservés mot pour mot, 334 exclus avec leur raison, aucun sans réponse |
| Appels | 5, dont 1 relecture de 54 doutes ; 7 min |
| Exclusions relues une à une | 334 : **une injustifiée, trouvée ensuite** en analysant les contradictions : `01-produit.md` ligne 26 cite défense, chantiers à étages et coopération ; exclue en entier alors que les chantiers à étages ne relèvent pas de la phase 6. L'exclusion de l'escorte, douteuse à première vue, vient bien de `DECISIONS.md` ligne 91 |
| Points perdus par la proposition précédente | Tous retrouvés : accès local avec jeton, charge de 1 000 machines, détour limité à 30 % + 4 m, consentement jamais mémorisé, comparaison avant et après, Test Lab d'abord |
| Contradictions signalées | 12, avec document et ligne |

Limite : la lecture et ma vérification viennent toutes deux de Claude ; un contrôle par une autre IA attend Codex. La proposition est déposée dans l'application, **non validée**.

**C16, découpage, rythme et continuité, 24/12.** Plus de limite fixe de huit étapes : la taille conseillée dépend du forfait restant, des durées déjà observées et des tests. Regrouper économise des appels ; paralléliser fait gagner du temps : l'orchestrateur choisit selon ces mêmes faits et écrit son choix dans l'activité. Chaque exigence du cadrage reçoit une place (étape, règle, déjà partielle, suite) ; ce qui n'en a pas devient « Reste à faire » dans la feuille de route. Les critères non remplis, réserves et missions inachevées sont transmis au cadrage suivant. Testé avec IA simulées, plus l'essai réel ci-dessous.

**Comparaison réelle, 24/12.** Même demande de quatre modules, exigences écrites dans le projet, même Claude, deux copies d'un projet jetable. Contrôle caché écrit avant les essais. Un seul essai par méthode, sans mesure du temps humain.

| | Claude seul | AI Coordinator |
|---|---|---|
| Contrôle caché | 8 sur 8 | 8 sur 8 |
| Durée | 84 s | 295 s, dont 17 s perdues par le défaut ci-dessous |
| Appels ; jetons écrits | 1 ; 9 924 | 8 ; 37 066 (6 ; 35 753 sans le défaut) |
| Tests lancés | Aucun : Claude ne disposait pas de commandes dans cet accès | 41 réussis, l'échec ancien reconnu |
| Contrôle | Aucun | Relecture par la même IA, 11 critères sur 11 |
| Choix ambigu (promotion au-delà de 50 %) | Tranché et dit dans le code | Question posée avant de commencer |
| Projet pendant le travail | Modifié directement | Intact, résultat dans une branche |

- **Aucun gain de temps ni de quota ici** : 3,3 à 3,5 fois plus long, 3,6 à 3,7 fois plus de jetons, pour la même qualité. La cible de 1,2 n'est pas atteinte. L'écart est moindre que sur une petite tâche (4 à 5,5).
- **Constaté en réel** : deux étapes réunies en un appel, deux autres menées en même temps (13 s gagnées), trois niveaux de modèle selon la difficulté.
- **Où part le temps** : cadrage 108 s, puis plan 77 s, soit les deux tiers. Le plan redit en partie le cadrage, déjà découpé et détaillé : c'est la prochaine économie à étudier.
- **Défaut trouvé par l'essai, corrigé.** Quand un projet utilise des sous-tests, le bilan de pytest n'était plus lu : un échec ancien passait pour nouveau, coûtait deux appels et arrêtait la mission. Mission reprise avec le code corrigé et tout appel d'IA interdit : livrée en 2,7 s, échec ancien nommé, aucune correction. Autre correction : un résultat approuvé que personne ne sait améliorer attend la décision de l'utilisateur, au lieu d'annoncer « aucun agent disponible ».

**C17, temps et jetons, 24/12.** Mesurer d'abord, puis retirer ce qui se répète. Aucun contrôle supprimé : tests avant et après, relecture par une IA et corrections restent identiques.

| Constat mesuré | Changement |
|---|---|
| Le plan redisait le cadrage : 62 à 77 s et 7 400 à 8 600 jetons | Le cadrage décrit chaque étape (difficulté, fichiers, ordre). L'application vérifie ces lignes sans IA ; incomplètes, incohérentes ou « à préciser », elles ne servent pas et l'appel de planification a lieu |
| Une même consigne envoyée plusieurs fois | Chaque agent reçoit son étape en entier et le titre des autres ; le texte destiné à l'utilisateur n'est plus envoyé |
| Même réflexion pour toute demande | Réflexion moyenne si la demande est courte, précise et sans sujet sensible. Audit, nettoyage, reprise, refonte, documentation, sécurité, données : réflexion complète. Les demandes réelles de FICSIT AI la gardent toutes |
| Réponse structurée rédigée puis recopiée | Écrite une seule fois |
| Relecture aussi poussée pour un petit travail | Relecture moyenne seulement si le travail est courant, testé sans nouvel échec, non sensible et jamais corrigé ; complète sinon |
| Coût du cadrage inconnu | Enregistré pour chaque demande. Page Missions : « Temps et jetons par étape » ; une valeur non communiquée est dite, jamais estimée |

Comparaison réelle, même projet jetable, mêmes contrôles cachés écrits avant, rc7 et nouvelle version lancées ensemble. « Quatre modules » : 2 essais avant, 3 après ; les autres : 2 et 2. Chaque essai est donné.

| Mission | Durée avant | Durée après | Jetons écrits avant | Jetons écrits après | Contrôle caché |
|---|---|---|---|---|---|
| Correction simple | 99 et 140 s | 76 et 94 s | 9 753 et 11 032 | 6 941 et 7 028 | Réussi partout |
| Compteur partagé (sensible, réflexion complète) | 167 et 203 s | 126 et 180 s | 13 607 et 18 975 | 11 032 et 14 970 | Réussi partout |
| Quatre modules | 315 et 336 s | 172, 173 et 179 s | 36 680 et 38 538 | 18 396, 24 391 et 24 990 | 8 sur 8 partout |

- **Quatre modules** : 47 % de temps et environ 35 % de jetons en moins ; 6 appels deviennent 3 ou 4. Un premier essai avec cadrage complet avait mis 253 s et 27 949 jetons.
- **Compteur** : pas de conclusion. Les deux séries se recouvrent ; le gain n'apparaît que si l'ancienne version planifiait.
- **Qualité, critère identique** : des défauts placés dans chaque module livré sont repérés par les tests que la mission a écrits, 16 sur 17 avant, 28 sur 29 après.
- **Relecture allégée** : quatre défauts cachés, dont trois graves, tests verts. Tous trouvés avec la même gravité, 2 fois sur 2, comme par la relecture complète ; 52 et 55 s contre 56 et 81.
- **Parallélisme** : inchangé. Les étapes indépendantes avancent déjà ensemble quand le forfait le permet ; lancer la relecture pendant les tests a été écarté, car elle s'appuie sur leurs résultats.
- **Face à Claude seul**, mesuré plus tôt le même jour : quatre modules, 2,1 fois plus long au lieu de 3,3 à 3,5 ; correction simple, 3,5 à 4,3 fois au lieu de 4 à 5,5. La cible de 1,2 reste non atteinte : le cadrage et la relecture, absents de l'usage direct, en sont la cause.
- **Limites** : peu d'essais, une seule famille d'IA, projet jetable. À confirmer sur une mission FICSIT AI.
- **Contrôle d'ensemble de la rc8.** Suite complète, Windows/Python 3.12, dix parts : 532 réussis, 0 échec, 1 ignoré. Elle couvre aussi les corrections de la rc7. Aucune part n'a appelé une vraie IA.
- **Le test ignoré** est `test_refuse_symlink_executable_and_ancestor_dir` (C8) : ce compte Windows n'a pas le droit de créer un vrai lien symbolique. La même protection est prouvée ici avec une vraie jonction et un vrai fichier de redirection ; seul le cas du lien Python propre à Linux et macOS n'est pas vérifié.

**C18, retours d'utilisation de la rc7 et cohérence de l'extraction, 24/12 (1.1.0rc9).** Chantier unique ; les acquis de la rc8 n'ont pas été refaits.

| Constat | Correction | Preuve |
|---|---|---|
| Une phrase portant plusieurs décisions était rangée en entier sous une seule, ou écartée en entier | Un énoncé peut appartenir à plusieurs éléments ; une partie dépassée est notée sans écarter le reste ; un lot reporté reste une exigence « en attente » ; un mot identique sous deux titres reste distinct | Six tests, dont les phrases réelles de FICSIT AI |
| Contradictions mêlées, à trancher ou déjà tranchées | Trois natures : à trancher avec conseil, déjà décidée, simple évolution. Seule la première est une question | Testé ; écran regardé |
| Préciser un élément validé effaçait son état | État, priorité et dépendances gardés ; seul un travail terminé redevient à vérifier | Testé |
| Ruff « Déjà exploité » dès son installation | Quatre faits séparés : pertinent, autorisé, installé (« Prêt à servir »), exploité. Le dernier demande une mission qui l'a lancé ou le projet qui le nomme | Essai réel de Ruff sur une copie de FICSIT AI, sans IA ; testé |
| Ruff signalait 2 190 points, surtout du style | Sans règles du projet, erreurs probables seulement : 41 points, à vérifier et non prouvés. Le seul « nom inexistant » est une fausse alerte | Même essai ; code lu |
| Installer un outil ne disait pas s'il sert | Après l'accord et l'installation, essai isolé automatique puis conseil argumenté | Testé ; installation réelle déjà prouvée pour Ruff |
| Paramètres : branche, version et champs vides incohérents | Lus dans le dépôt à l'affichage ; aucun champ « — » | Testé |
| Tests lancés à la main : textes coupés, rien ne bouge, ancien résultat pris pour le nouveau | Page défilante, étape réelle et temps écoulé, résultat précédent séparé avec sa version | Testé ; captures |
| Contrôle indépendant impossible quand l'autre IA n'a plus de quota | Proposé à l'heure de retour annoncée, seulement après accord ; trois essais au plus ; annulable | Testé, IA simulées |
| Projet modifié pendant la mission : intégration sans issue | « Réunir puis intégrer » : réunion et tests sur une copie ; un conflit ne change rien | Testé avec de vrais dépôts |
| Quota Claude sans âge | Heure de lecture affichée ; l'usage postérieur est dit non compris | Testé |

- **Écran figé, trouvé en essayant la rc9.** 16 s sur l'accueil, une fois ; présent aussi dans la rc8. Chaque lecture recréait les fichiers de travail des bases, et l'écran attendait le disque. Une connexion reste ouverte par base : pire attente 43 ms au lieu de 884 sur 7 700 lectures concurrentes. L'écran des tests ne lit plus Git quand il est caché. Le gel exact de 16 s n'a pas été reproduit depuis.
- **Retours d'utilisation de la rc9.** Huit points audités puis corrigés dans l'existant : [preuves réelles](VALIDATION_V1.md#qualification-finale-du-produit).
- **Continuité entre IA.** Audit du relais existant, quatre lacunes corrigées dans `orchestrator.py` (étape parallèle perdue après coupure, travail d'une IA précédente écrasé ou tronqué, raisons d'arrêt perdues à la fermeture, action coupée avant d'être notée) : [preuves](VALIDATION_V1.md#qualification-finale-du-produit).
- **Git et GitHub.** Audit et cinq lacunes corrigées dans les fonctions existantes : [QF13](VALIDATION_V1.md#qualification-finale-du-produit).
- **Référentiel FICSIT AI.** Proposition corrective déposée dans l'application, non approuvée : cinq éléments précisés, un ajouté ; quinze énoncés écartés à tort sont repris, dont quatorze en attente. Aucun autre élément ne change. Sauvegarde : `.ai-coordinator\sauvegardes\avant-correction-fondations`.
- **Surcoût multimodule.** Lecture des journaux existants, sans nouvel appel : sur 172 à 179 s, le cadrage prend 84 à 91 s, la réalisation 35 à 43, la relecture 29 à 35, l'application 5 à 15. Il ne reste pas de gain local. Le seul levier est un cadrage plus court ; il demande des essais réels et attend la qualification.
- **Contrôle d'ensemble.** Suite complète, Windows/Python 3.12, dix parts : 554 réussis, 0 échec, 1 ignoré (lien symbolique, C8). Après la dernière correction (réponse du dépôt distant sans attente à la fermeture), les 62 tests des écrans touchés rejoués : aucun échec. Aucune vraie IA.
- **Limites.** Contrôle différé, réunion et nouvelle extraction jamais vus avec de vraies IA depuis l'application installée.

### Mise en conformité rc6 — matrice de suivi
Établie depuis l'audit utilisateur de la rc6 et les [sept références](design/reference/rc6/README.md). Preuves : **T** test automatique (IA simulée), **É** écran regardé avec les vraies données copiées, **R** usage réel. Rien ici ne vaut avis de l'utilisateur.

| Observation | Exigence | État initial | Correction | Preuve |
|---|---|---|---|---|
| Écrans ternes, états peu distincts | UX5, UX7 | Couleurs en partie écrites dans les écrans | Palette de la référence 07 dans `theme.py`, cases, survols et sections lisibles | T : contraste d'au moins 4,5 pour chaque texte, aucune couleur propre à un écran ; É |
| Projet actif peu visible | UX2 | Liste ordinaire | Projet encadré ; description et fondations dépliables | É |
| Fondations en liste brute | UX4, F1 | Une longue liste | Une section par catégorie ; nouveau, modifié, précisé, conservé ; source et texte exact sur place ; contradictions à part | T, É |
| Origine des informations confondue | F2 | Lu et validé mélangés | « Lus et proposés, en attente de votre validation » séparé de « conservés » et « jamais lus » | T, É |
| Exigences oubliées | F1, QF1 | Sections tronquées | C15 | T, R |
| Rapport à ouvrir pour comprendre une mission | UX4 | Fichier Markdown | Résultat, remarques, critères, fichiers et agents dans la page ; « Contrôle non indépendant » affiché | T, É |
| Quotas illisibles | UX8 | Une ligne de texte | Une jauge par période avec sa date de renouvellement ; sans donnée, aucune jauge | T, É |
| Autorisation et disponibilité confondues | F5 | Un seul état | Case d'activation, état du raccordement et preuves séparés ; « Non activé » distinct | É |
| Tableau des outils dense | UX4 | Outils inutiles au même niveau | Trois chiffres, conseil, outils non nécessaires repliés ; outils « Internes » au coordinateur séparés ; efficacité démontrée ou non, d'après un essai réel ; outil distant « Dans le projet », jamais « Non installé » | T, É |
| Résultats de tests ambigus | Q7 | Réussi ou non | Réussis, ignorés et écartés avec raison, durée, version ; version active et branche de mission séparées ; arrêt sans risque | T, É |
| Restauration jamais essayée | Q6 | Sauvegardes seulement | Sauvegarde d'avant rc6 restaurée dans un dossier neuf : 25 fichiers identiques, bases intègres, lue par la rc7 | Essai sur copie |

Déjà en place, réutilisé sans changement : activité réelle et silence anormal signalés, reprise automatique, échecs anciens distingués, retrait d'un projet sans suppression de ses fichiers, catalogue général des IA, veille hebdomadaire.
Reste ouvert : avis de l'utilisateur à l'écran, second contrôle indépendant.

**Contrôle d'ensemble de la rc7.** Suite complète unique, Windows/Python 3.12, dix parts : 524 réussis, 1 ignoré (lien symbolique, C8), 1 échec. L'échec venait de l'IA simulée des tests, modifiée par ce chantier, et non de l'application ; corrigé, puis les 98 tests des fichiers touchés rejoués sans échec. Aucune part n'a appelé une vraie IA. FICSIT AI et `main` inchangés.

### Consolidation en six lots
Organisation du travail demandée par l'utilisateur le 24/12/2026, pas un nouveau référentiel : chaque lot fait avancer les domaines de la [grille de qualification](VALIDATION_V1.md#qualification-finale-du-produit), critères inchangés.

| Lot | Domaines | État | Reste |
|---|---|---|---|
| 1. Audit exhaustif | QF1 à QF13 ; F, UX, Q | Fait le 25/12, dernière [revue de maturité](#revue-de-maturité-technique-25-décembre-2026) comprise | — |
| 2. Robustesse | QF5, QF7, QF8 | Défauts D1 à D48 corrigés et testés, D44 couvert par MXC, activé le 26/12 ; cinq défauts de sécurité fermés dans la [rc15](VALIDATION_V1.md#rc15-sécurité-et-logo-26-décembre-2026), installée le 26/12 | Reprise et relais réels |
| 3. Intelligence et efficacité | QF1, QF3, QF10 | Surcoût local évitable retiré ; cadrage et contrôle gardés (décision du 25/12) | Écart de durée [accepté sous condition](VALIDATION_V1.md#écarts-de-qf10-acceptés-sous-condition) ; contrôle par Codex, une fois MXC activé |
| 4. Ergonomie et performances | QF9, QF10 | Interface acceptée ; gels à l'ajout et à l'intégration corrigés | Missions 1 et 2 du [programme regroupé](VALIDATION_V1.md#essais-de-lutilisateur-pour-la-v1) |
| 5. Qualification approfondie | QF1 à QF13 | E6 à E8 et sept heures d'essai faits | [Programme regroupé](VALIDATION_V1.md#essais-de-lutilisateur-pour-la-v1) : trois missions et essais automatiques |
| 6. Consolidation finale | Clôture ; QF12 [reporté après la V1](VALIDATION_V1.md#qf12-reporté-après-la-v1-décision-du-27-décembre-2026), non validé | Non engagé | Conditions de clôture non remplies |

**Défauts trouvés et corrigés le 24/12**, tous livrés depuis. Cause commune des défauts D1 à D6 et D12 à D15 : un échec de lecture ou d'écriture traité comme une absence, sans le dire. Des défauts D7 à D9 : un texte d'erreur lu comme une phrase et non par ses champs.

| N° | Défaut | Domaine, exigence | Correction et test |
|---|---|---|---|
| D1 | Date de retour d'un quota oubliée au redémarrage : reprise trop tôt, puis abandonnée | QF5, F2 | `test_a_dated_refusal_survives_a_restart_only_when_the_agent_cannot_know_it` |
| D2 | Échec d'enregistrement d'un quota passé sous silence | QF5, Q6 | Dit dans l'état de l'IA et la télémétrie : `test_a_quota_date_that_cannot_be_kept_is_said` |
| D3 | `agents.json` illisible : les IA désactivées par l'utilisateur redevenaient actives | QF8, F5 | Dernier choix connu, sinon aucune IA : `test_an_unreadable_settings_file_never_widens_permissions` |
| D4 | Fichier occupé au mauvais moment : l'enregistrement suivant effaçait les autres entrées, dont les contrôles prévus | QF7, Q6 | `test_one_entry_is_never_kept_at_the_cost_of_the_others` |
| D5 | Mémoire de quota de Claude abîmée : erreur à l'ouverture ; écriture interrompue possible | QF7, Q4 | `test_a_damaged_claude_memory_is_ignored` |
| D6 | Travail transmis incomplet sans le dire : partie absente ou modifiée, fichier binaire ou protégé, lecture impossible ; lignes doublées si le projet garde les fins de ligne Windows | QF5, QF6, F6 | Empreinte vérifiée, manques dits à l'IA suivante et à l'utilisateur : `test_what_could_not_be_handed_over_is_said_to_the_next_agent_and_to_the_user` |
| D7 | Un délai de 502 s pris pour une panne, un identifiant contenant 403 pour une déconnexion | QF5, F5 | Lecture par champs : `test_a_provider_error_is_read_by_its_fields` |
| D8 | Date en millisecondes ou absurde : traitement de l'erreur interrompu | QF7, Q4 | `test_a_return_date_in_milliseconds_or_absurd_never_breaks_the_mission` |
| D9 | Codex : retour non lu, et plantage si l'erreur est un simple texte. Vérifié sans Codex réel | QF5 | `test_codex_gives_its_return_date_even_when_the_refusal_has_none` |
| D10 | Message technique brut montré à l'utilisateur | QF9, UX8 | `test_opencode_free_limit_gives_its_return_date_and_a_readable_message` |
| D11 | « Relais de Claude à Claude » pour une même IA | QF9 | Libellé « Reprise par » |
| D12 | Liste des projets occupée ou abîmée prise pour une liste vide : le simple choix d'un projet effaçait tous les autres | QF7, Q6 | Occupée : rien n'est écrit, et c'est dit. Abîmée : mise de côté. Cinq tests dans `test_persistance.py` |
| D13 | Contrôle indépendant prévu oublié si l'application se ferme pendant ce contrôle | QF5, QF6 | Gardé pendant l'essai, trois essais au plus, abandon dit : `test_a_planned_control_survives_a_closure_during_it` |
| D14 | Lecture des exigences et suivi de reprise écrits sans protection : une coupure pouvait les perdre et refaire des appels IA | QF7, QF10 | Même écriture protégée que les autres fichiers |
| D15 | Recherche impossible affichée « aucun trouvé » ; panne de Git prise pour une branche supprimée lors du contrôle de fiabilité | QF6, Q6 | Dit inconnu, ou envoi bloqué : `test_a_search_that_failed_is_not_an_absence` ; second cas sans test dédié |
| D16 | Coupure pendant la copie privée du projet : la copie paraissait prête, chaque reprise échouait ensuite de la même façon | QF7, Q6 | Copie refaite : `test_a_private_copy_cut_while_it_was_made_is_made_again` ; trouvé par la campagne d'endurance |
| D17 | Copies temporaires oubliées après une coupure, « à nettoyer plus tard » mais jamais nettoyées ; cinq restes réels vus sur ce PC | QF10, Q3, Q10 | Retirées une fois par ouverture, jamais un travail inachevé : `test_what_a_cut_left_behind_is_removed_at_the_next_start_and_nothing_else` |
| D18 | Disque plein annoncé « Erreur inattendue : RuntimeError » | QF9, Q4 | Dit simplement, travail repris ensuite : `test_a_full_disk_loses_nothing_and_is_said_plainly` |
| D19 | Git déjà occupé dans le projet annoncé « le projet a changé » | QF13, UX8 | Cause exacte dite, rien modifié : `test_git_busy_in_the_project_is_not_taken_for_a_changed_project` |
| D22 | Annonce fausse ou absente d'une IA : mission abandonnée après trois reprises, parfois en 11 min, alors que l'IA revenait plus tard | QF5, QF7 | Seules les reprises inutiles comptent, espacées, huit au plus : `test_what_a_provider_announces_wrongly_neither_loops_nor_gives_up` |
| D23 | Longue mission arrêtée au quatrième forfait épuisé, malgré une étape livrée à chaque fois | QF5, QF10 | `test_a_long_mission_crosses_as_many_limits_as_it_needs` |
| D24 | Après une relance par l'utilisateur, plus aucune reprise automatique : l'ancien compte restait plein | QF5 | Compte remis à zéro (même test que D22) |
| D25 | Contrôle programmé oublié en silence si l'IA refuse sans donner d'heure | QF3, QF5 | Nouvel essai 2 h puis 4 h plus tard, abandon dit : `test_a_planned_control_refused_without_an_hour_is_not_forgotten` |
| D26 | Veille : réponse coupée de GitHub = collecte entière perdue ; source non lue affichée comme un changement | QF7 | `test_a_cut_answer_stops_one_source_only_and_is_never_a_change` |
| D28 | Référentiel raccourci : un élément pouvait partir sans ceux dont il dépend (5 sur 10 à 20 000 caractères) | QF1, QF10 | `test_a_shortened_reference_never_separates_an_element_from_what_it_depends_on` |
| D29 | Mission : référentiel trié sans connaître la demande | QF1, QF10 | `test_a_mission_receives_the_part_of_the_reference_its_own_request_is_about` |
| D30 | Choix de l'IA la plus rapide : lecture et écriture mélangées, mauvaise IA désignée | QF3 | `test_speed_is_compared_on_the_same_kind_of_work` |
| D31 | Cause d'une correction effacée par le contrôle suivant | QF6, QF12 | `test_what_a_correction_had_to_repair_is_kept_and_summed_up_without_any_text` |
| D32 | Une seule réponse inutilisable (illisible, trop longue, sans réponse à temps) de la seule IA disponible arrêtait la mission jusqu'au retour de l'utilisateur | QF4, QF5 | Un nouvel essai seul, une fois, avec la cause du refus : `test_one_unusable_answer_of_the_only_agent_is_asked_again_once_never_more` |
| D33 | PC en veille pendant un appel ou un test : au réveil, l'outil semblait muet depuis des heures et était arrêté. Sur batterie, ce PC se met en veille après 3 min | QF5, QF7 | Temps de veille non compté ; pas de veille automatique pendant un appel ou un test : `test_a_sleeping_computer_is_not_taken_for_a_silent_tool` |
| D34 | Travail de chaque minute en un seul bloc : un rapport impossible à écrire ou la veille des outils en panne empêchait aussi le contrôle programmé | QF3, QF7 | Tâches séparées, reprise et contrôle d'abord : `test_a_background_failure_never_keeps_a_planned_control_from_starting` |
| D35 | Hors pytest, une commande de tests qui échouait une seule fois (connexion perdue, délai) était prise pour un défaut : une correction et un second contrôle payés, ou l'utilisateur sollicité avant la mission | QF4, QF7, QF10 | Relancée une fois sur la même version ; un second échec reste un défaut, une réussite est dite « incident » : `test_a_command_that_fails_once_then_passes_is_an_incident_not_a_defect` |
| D36 | Six messages plausibles de fournisseurs mal compris : limite de session, connexion expirée, compte désactivé, modèle saturé ou inexistant, liaison coupée. La mission s'arrêtait au lieu d'attendre, ou n'indiquait pas la vraie cause | QF5 | Reconnus : `test_failures_are_told_apart` |
| D21 | Heure de retour fausse donnée par une IA : l'historique disait « reprise automatique arrêtée » alors que la mission repart seule | QF5, UX8 | Dit exactement, reprise vérifiée : `test_an_announced_hour_that_was_wrong_is_waited_again_and_said_so` ; vu en réel à 19 h 44 |
| D20 | Travail ancien dont la preuve est « simulé », « hors jeu » ou « lot clôturé », affiché « Déjà réalisé » | QF1, UX5 | Affiché « À vérifier », compté à part ; le texte de vos documents n'est pas réécrit : `test_done_with_a_simulated_proof_is_never_shown_as_validated` |

Suite complète après ces corrections : 635 réussis, 1 ignoré (lien symbolique), aucun échec.

**Périmètre lu le 24/12 :** tous les endroits du code où une erreur est absorbée, l'enregistrement des fichiers, la lecture des erreurs des quatre IA, la transmission du travail, les liens et les états des documents. Laissé tel quel, sans perte possible : une réunion d'étapes refusée pour une autre raison qu'un conflit est refaite, au prix d'un appel IA. Relus ensuite : choix de l'IA et quotas (D22 à D25), veille (D26), catalogue et installateur, sans défaut trouvé pour ces deux derniers.

**Reprise réelle au retour d'un quota, 24/12.** Mission jetable arrêtée à 18 h 36 par la limite d'OpenCode : relancée seule à 19 h 44, plan et étapes conservés, 0 €. OpenCode a refusé de nouveau, sans rien écrire, avec un nouveau retour à 20 h 49. Prouvé : la reprise à l'heure et la conservation. **Non prouvé :** un travail commencé par une IA puis fini par une autre. À 21 h, OpenCode a encore refusé et annoncé 22 h 09. L'application a dit que l'heure n'était pas fiable, a gardé la mission et n'a fait qu'un appel. Plus d'essai avec OpenCode : ce relais attend Codex, après le 26/12 à 23 h 39.

**Fiabilité des annonces des IA, 24/12.** IA simulées, 30 heures simulées, avant puis après correction. Chaque essai est un seul appel, refusé ; le plan n'est jamais refait.

| Annonce | Avant | Après |
|---|---|---|
| Refus sans heure, retour réel à 5 h | Abandon après 1 h 30 | Livrée à 6 h 10, 7 essais |
| Heure déjà passée, retour à 3 h | Abandon après 11 min | Livrée à 3 h 30, 6 essais |
| Heure fausse d'une heure à chaque fois, retour à 5 h | Abandon après 3 h | Livrée à 5 h 20, 6 essais |
| Dite disponible, refuse le travail, retour à 5 h | Abandon après 15 min | Livrée à 5 h 15, 7 essais |
| Ne revient jamais | Arrêt après 4 essais | Arrêt après 9 essais en 22 h, utilisateur prévenu |
| Six étapes, une par fenêtre de 5 h | Abandon à la quatrième fenêtre | Livrée à 25 h |

Déjà sains, vérifiés : date aberrante ignorée, refus gardé après une fermeture, aucune boucle. **Reste :** la même preuve avec un vrai fournisseur.

**Réseau coupé, 24/12.** Vrais outils Claude et OpenCode, coupés du réseau par un relais local mort, sans joindre de fournisseur ni utiliser de forfait : panne reconnue comme temporaire en 184 s et 84 s, donc reprise espacée sans accuser l'IA. Une forme du message d'OpenCode était prise pour un échec de travail (D27, corrigé, `test_failures_are_told_apart`). Coupure pendant une écriture : simulée seulement.

**Une seule IA autorisée, 24/12, simulé.** Six pannes à trois étapes (plan, réalisation, contrôle), soit 18 cas : réponse illisible, trop longue, hors délai ou échec s'arrêtaient sans reprise (D32) ; une panne passagère reprenait déjà seule ; un compte déconnecté attend, car lui seul demande l'utilisateur. Projet déplacé, branche supprimée ou Git occupé pendant la mission : rien de perdu, livrée.

**Fenêtre ouverte longtemps, 24/12.** Vraie fenêtre hors écran, copie des vraies données, 2 648 actions et 602 passages de la minuterie, soit dix heures de travail de fond en une minute : 127 à 128 Mo après la mise en route, 935 éléments d'écran stables, action la plus longue 0,27 s. La veille du PC est simulée par un saut d'horloge ; une vraie veille reste à constater.

**Deux fenêtres ouvertes, 24/12, simulé.** Mission et contrôle échus en même temps dans les deux : un seul travail fait, aucun appel en double.

**Sept points approfondis le 24/12**, à la demande de l'utilisateur. Nature des preuves : tests, ou missions avec IA simulées, sauf mention « réel ».

| Point | Critères | Constaté | Reste |
|---|---|---|---|
| Résilience | QF5, QF7 ; Q4 à Q6 | Processus tué à des instants quelconques : campagnes d'une minute, 33 missions et 58 coupures, aucune perte ni doublon ; elles ont révélé D16 et D17. Disque plein, base non inscriptible, Git occupé, fichiers abîmés : testés | Réseau coupé pendant un vrai appel ; redémarrage du PC |
| Sécurité | QF8 ; Q7 | Dossier privé, fichiers protégés et clés retirées : testés ; évasion refusée en réel (E9). Depuis le 25/12, commandes et tests sont enfermés ; les IA aussi quand MXC est activé | Canal NVIDIA et activation par l'utilisateur ; E9 depuis la version installée |
| Compréhension | QF1 | Exigences dispersées, contradictions, omissions : E6 réussi en réel sur douze énoncés piégés ; lecture par lots testée | Un second projet complexe réel |
| Maturité | QF1, QF6 | 29 éléments faits de FICSIT AI confrontés à leurs sources : toutes existent, six preuves trop faibles (D20). Travaux anciens et missions comptés à part | — |
| Endurance | QF7, QF10 ; Q10 | Douze minutes avec 147 coupures brutales : 66 missions livrées, aucune perte, aucun doublon, aucun processus ni fichier oublié. Pages de l'application, sur une copie des données réelles : 0,08 s au plus par clic, 0,6 s à l'ouverture. En continu, un seul processus : 162 missions, mémoire de 45 à 50 Mo, fils et poignées stables, 54 ko de données par mission. 300 missions anciennes ajoutent 0,05 s de calcul à une nouvelle | Nuit complète, avec l'interface |
| Efficacité | QF10 | Comparaison réelle déjà faite (C17) : même qualité, 2,1 fois le temps d'un usage direct. Mesures suivantes dans [VALIDATION_V1](VALIDATION_V1.md#audit-des-douze-critères-qf10-et-hygiène-25-décembre-2026) | Temps humain ; écart à accepter ou non |
| Architecture | Q8 | Cinq modules et trois fonctions sans aucun usage retirés, dont deux scripts d'essai qui appelaient un fournisseur sans passer par vos autorisations. Restent non raccordés : audit par lots (`audit_runner.py`), ancien parcours de cadrage de `viewmodels.py`, utilisé par ses seuls tests | Raccorder ou retirer ces deux mécanismes |

**Anticipation.** Principe ajouté au [pilotage intelligent](PILOTAGE_INTELLIGENT.md) et aux consignes de réalisation et de contrôle données aux IA ; le cadrage le demandait déjà. Effet sur la qualité non encore mesuré avec de vraies IA.

### Écarts aux trois référentiels, relevés le 24 décembre
Établi depuis les preuves existantes et trois mesures locales, sans audit global. Seuls les points ouverts sont listés ; une exigence absente du tableau n'est pas déclarée conforme.

| Exigence | État | Reste à faire | Qui |
|---|---|---|---|
| UX9 attente visible | **Corrigé**, testé | La demande envoyée disparaissait en quittant son écran. Projet la montre avec sa durée, son accès et son échec ; la proposition y apparaît seule à la fin. À confirmer à la souris | Utilisateur |
| UX5, UX7 hiérarchie et rendu | Amélioré | Écrans comparés aux références rc6, trois regardés aussi à la taille minimale (960 × 640) ; avis à donner | Utilisateur |
| UX10 clavier et états | Partiel | Neuf écrans : chaque commande visible est accessible par Tab et porte un nom. Parcours complet au clavier et lecteur d'écran non essayés | Agent |
| UX1 temps humain | Non mesuré | Mesurer une demande réelle | Utilisateur |
| Q1 performance | Mesuré | Médianes sur la copie des données : Projet 191 ms, Structure 170 ms, autres écrans moins de 10 ms, « Actualiser » 511 ms. Un seul PC, sans affichage réel | — |
| Q2 réactivité | Amélioré | « Actualiser » lit le projet en arrière-plan : gel de 93 à 141 ms, contre 563 à 657. Changement et ajout de projet, intégration : lus en arrière-plan depuis le 25/12. Retard pendant une mission réelle : 0,33 à 0,39 s, deux fois en 11 min | Agent |
| Q3 ressources | Partiel | 38 cycles de neuf écrans et une lecture en 60 s : mémoire stable à 101 Mo, 926 éléments, 29 % d'un cœur ; au repos 3,7 %. Processus des agents non mesurés | Agent |
| Q10 endurance | Mesuré, IA simulées ; critère de mémoire non tenu | Deux essais de sept heures le 25/12, sans perte : [résultats](VALIDATION_V1.md#rc14-et-endurance-25-décembre-2026) | — |
| Q4 à Q6 pannes, concurrence, données | Testé | Arrêt brutal démontré sur le programme installé (rc10) et restauration d'une sauvegarde faite. Reste le redémarrage du PC | Utilisateur |
| Q9 compatibilité | Partiel | Mise à jour prouvée ; fenêtre minimale à deux échelles (150 et 225 %) : aucun texte simple coupé. Cycle complet, désinstallation comprise, réussi le 25/12 ; autre PC non essayé | Utilisateur |
| F3, F6, F7 plusieurs IA | Partiel | Chaîne avec deux IA avancées et relecture indépendante : Codex après le 26/12 à 23 h 39 | Quota |
| F4 économie | Amélioré | Quatre modules : 2,1 fois le temps de Claude seul au lieu de 3,3 à 3,5 ; correction simple : 3,5 à 4,3 fois au lieu de 4 à 5,5 ; cible 1,2 non atteinte (C17). Reste le cadrage, moitié du temps (C18) | Décision |
| F8 apprentissage | Partiel | Un agent souvent en échec passe en dernier ; amélioration non démontrée | Plus tard |


### Revue de maturité technique, 25 décembre 2026
Demandée par l'utilisateur ; F1–F10, UX1–UX10 et Q1–Q10 confrontés au code, aux tests et aux documents. Seules les lacunes non couvertes sont listées.

| N° | Constat | Exigence | Classement | Suite |
|---|---|---|---|---|
| D45 | Un fichier du projet ouvert dans un autre logiciel pendant l'intégration : une partie du résultat était écrite, l'application disait « Rien n'a été modifié », puis refusait de recommencer. Une suppression impossible était dite réussie | QF6, QF13 ; Q4, Q6 | **Bloquant** | Corrigé : fichiers vérifiés avant, remise en état après un échec. `test_a_project_file_open_elsewhere_never_leaves_half_a_result`, `test_a_join_cut_halfway_puts_the_project_back` |
| D46 | Les réglages Git d'un projet venu d'ailleurs pouvaient lancer un programme dès son ajout. Les copies de mission étaient protégées, pas la lecture du projet | QF8 ; Q7 | Amélioration | Corrigé, accord du 25/12 : rien n'est lancé, le projet reste ajoutable, l'écran le dit. LFS, git-crypt et clés SSH d'un projet ordinaire gardés. `test_a_project_from_elsewhere_starts_nothing_and_is_still_accepted` |
| D47 | Base abîmée ou plus récente : l'application ne s'ouvrait pas, message technique en anglais | QF7, QF9 ; Q4, UX10 | Amélioration | Corrigé, accord du 25/12 : message clair, reprise de la sauvegarde après accord, fichier abîmé gardé. `test_a_damaged_base_is_said_then_restored_with_agreement` |
| D48 | Aucune sauvegarde automatique des bases | QF7 ; Q6 | Amélioration | Corrigé, accord du 25/12 : une copie vérifiée par jour où une base a changé, onze au plus par base, sur au moins trois semaines. `test_copies_are_bounded_and_nothing_else_is_ever_removed` |
| D49 | **Confidentialité** : à chaque appel, Codex reçoit le nom, la description et l'emplacement des compétences personnelles de l'utilisateur (`~/.codex/skills`, deux aujourd'hui). Le chemin contient le nom du compte Windows. Mesuré le 26/12 dans la requête réelle : leur contenu n'est pas transmis, et elles n'ouvrent aucun accès ni outil | QF8 ; confidentialité | Écart, sans capacité d'exécution | **Corrigé** dans la [rc16](VALIDATION_V1.md#rc16-corrections-avant-la-clôture-26-décembre-2026), installée : requête relue, aucune compétence citée, réglages intacts. Vrai Codex, faux fournisseur |
| D50 | Référentiel : le nouveau texte d'un élément s'affiche comme acquis dès l'accord, avant la livraison. Il resterait faux si la mission était abandonnée, et il est transmis aux IA de la mission | QF1, QF7 | Défaut, sans perte de données | **Corrigé** dans la [rc16](VALIDATION_V1.md#rc16-corrections-avant-la-clôture-26-décembre-2026), installée ([constat](VALIDATION_V1.md#page-structure-de-ficsit-ai-constats-du-26-décembre-2026)) |
| D51 | Une vérification demandée par une IA avec un outil du catalogue (`ruff`) est cherchée dans Windows au lieu de l'outil installé par l'application ; elle ne démarre pas et retient une livraison approuvée | QF4, QF6 | Défaut, sans perte de travail | **Corrigé** dans la [rc16](VALIDATION_V1.md#rc16-corrections-avant-la-clôture-26-décembre-2026), installée, IA simulées ([constat](VALIDATION_V1.md#mission-de-clôture-3-préparée-le-26-décembre-2026)) |
| D52 | La correction est confiée à l'IA qui contrôle : elle contrôle ensuite son propre travail. Vu aux missions 2 et 3 ; dit par l'application | QF3 | Défaut | **Corrigé** dans la [rc16](VALIDATION_V1.md#rc16-corrections-avant-la-clôture-26-décembre-2026), installée, IA simulées. Une mission réelle reste nécessaire |
| D53 | En écriture, Codex ajoute le dossier de chaque mission à la liste des projets approuvés de l'utilisateur (`~/.codex/config.toml`). Trouvé le 26/12 en corrigeant D49 : quatre lignes, dont deux des missions 2 et 3 et deux de mes essais ; dossiers propres à l'application, aucun accès ouvert ailleurs | QF8 ; réglages personnels | Écart | **Corrigé** dans la [rc16](VALIDATION_V1.md#rc16-corrections-avant-la-clôture-26-décembre-2026), installée. Lignes déjà écrites laissées en place : leur retrait revient à l'utilisateur |
| D54 | Dans l’enceinte MXC, le dossier temporaire annoncé aux programmes n’existe pas : des tests justes échouent et une correction est payée | QF4, QF6 | Défaut | **Corrigé** dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée ; IA simulées et mission réelle rejouée sans IA |
| D55 | « Livrer malgré les réserves » puis intégration refusée pour ces mêmes réserves ; aucun essai n’allait jusque-là | QF4, QF9 | **Bloquant** | **Corrigé** dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée ; IA simulées et mission réelle rejouée sans IA. Constaté en réel : mission [intégrée](VALIDATION_V1.md#mission-convoyeur-intégrée-26-décembre-2026-23-h-57) |
| D56 | Écran d’arrêt technique, sans recommandation ni conséquences des boutons | QF9, QF4 | Défaut | **Corrigé** dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée ; IA simulées et mission réelle rejouée sans IA |
| D57 | Le contrôle ne converge pas : sans mémoire de ses constats, « bloquant » sans effet sur le besoin, compteur remis à zéro par une reprise | QF3, QF4, QF10 | Défaut | **Corrigé** dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée ; IA simulées et mission réelle rejouée sans IA |
| D58 | Comparaison des versions : jetons comptés avec le cadrage, appels sans. Trouvé par l'audit de Codex | QF10 | Défaut | **Corrigé** dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée |
| D59 | Consommation d'une mission jamais annoncée par l'application ; l'estimation faite à la main oubliait corrections et reprise. Trouvé par l'audit de Codex | QF5, QF10 | Défaut | **Corrigé** dans la [rc17](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée ; fourchette large, cinq missions mesurées |
| D60 | Après une intégration avec réserves acceptées, Structure et Projet proposent encore l'étape comme prochaine, sans dire qu'elle est intégrée ; avant l'intégration, l'alerte de fichier absent ignore la livraison en attente | QF1, QF9 | Défaut | **Corrigé**, installé en rc18 : [livraison regroupée](VALIDATION_V1.md#mission-d60-résultat-et-livraison-regroupée-27-décembre-2026). Constaté sur [Convoyeur](VALIDATION_V1.md#mission-convoyeur-intégrée-26-décembre-2026-23-h-57). Proposé : état « Intégré, réserves acceptées », distinct de « Prouvé », non compté comme prouvé ni proposé comme prochaine étape ; alerte rapprochée de la livraison en attente. **Retenu par l'utilisateur**, sans rc18 pour l'instant : à livrer avec D61. [Mission préparée](VALIDATION_V1.md#mission-d60-préparée-le-27-décembre-2026) |
| D61 | [Cadrage rc17](VALIDATION_V1.md#d61--comprendre-la-proposition-avant-de-la-lancer) trop technique, décisions et action principale difficiles à repérer. Messages d'arrêt, d'accord et d'intégration encore trop techniques et trop longs : les réserves reprennent le texte de l'IA qui contrôle | QF9 | Défaut | **Arrêts, accords et étape interrompue corrigés**, installés en rc18 : [livraison regroupée](VALIDATION_V1.md#mission-d60-résultat-et-livraison-regroupée-27-décembre-2026). Cadrage, étape suivante et synthèse des échecs reportés après la qualification. Avis de l'utilisateur du 27/12. À corriger avec l'[harmonisation QF9](VALIDATION_V1.md#qf9--harmonisation-visuelle-et-compréhension-immédiate-retour-utilisateur-rc16) déjà décrite ; protections et détail complet conservés **Le reste est installé en rc19** : [constats](VALIDATION_V1.md#rc19-observations-qf9-et-tests-préparés-27-décembre-2026). Avis de l’utilisateur attendu. |
| D62 | Une commande demandée par une IA compte comme nouveaux des échecs antérieurs à la mission : livraison juste retenue, correction payée pour rien | QF4 | Défaut | **Corrigé**, installé en rc18, constaté pendant la mission D60 : [livraison regroupée](VALIDATION_V1.md#mission-d60-résultat-et-livraison-regroupée-27-décembre-2026) |
| D63 | Tests du projet impossibles à lancer : l'écran dit seulement « Un obstacle a arrêté la mission », cause et remède cachés | QF4, QF9 | Défaut | **Corrigé**, installé en rc19 : cause, remède et effet de « Reprendre » dits d'emblée ; 60 tests de l'écran réussis. [Mission machine isolée](VALIDATION_V1.md#mission-machine-isolée-résultat-du-27-décembre-2026) |
| D64 | Commande de tests prise sans être essayée : Python sans pytest choisi pour une copie, arrêt et correction à la main | QF4 | Défaut | **Corrigé**, installé en rc19 : trouvée, essayée et remplacée si besoin avant le lancement. [Constat](VALIDATION_V1.md#tests-vérifiés-avant-le-lancement-27-décembre-2026) |
| D65 | Répondre à une proposition « Reprendre l'existant » par une correction saute le relevé des documents et la lecture des énoncés fondateurs (`CoordinationService.reflect`, condition `parent_id is None`), sans le dire. Tant qu'une proposition attend, Structure n'offre pas de relecture | QF1, QF9 | Défaut ; contournement prouvé | **Corrigé, prouvé en simulation** le 01/01/2027 : mêmes énoncés en correction qu'en nouvelle demande, lecture inchangée non repayée ([suivi](../TASKS.md)). Reste un essai avec des IA réelles. Ancien [contournement](VALIDATION_V1.md#structure-affichée-à-0--diagnostic-du-27-décembre-2026) |
| D66 | Rendu Markdown, cohérence des indicateurs de progression, couleurs, lisibilité et détails dépliables dans les écrans Structure, Missions, Tableau de bord, Scoping, Catalog et Agents | QF1, QF9 | Défaut ergonomique | **Corrigé et publié** sur la branche isolée `lot/d66-ergonomie-restante` (4 commits : palette à 5 teintes, nettoyage Markdown universel, statuts et étapes d'avancement cohérents, volet détail structuré). Validation : 84 tests du référentiel D66 passés en 0,73 s, tests GUI ciblés réussis (42 s). Pas d'impact M4, aucun agent externe non autorisé. |
| D67 | Une commande de tests arrêtée par la limite de 20 min était relancée avec la même limite, puis traitée comme un défaut à corriger, sans que l'écran dise pourquoi : 20 min perdues sur `f06d7114` | QF4, QF10 | Défaut ; aucun résultat faux, aucune perte | **Corrigé** le 27/12 sur `developpement`, **pas dans la 1.1.0 installée**. Réserves : [constat](VALIDATION_V1.md#d67-corrigé-après-la-v1-27-décembre-2026) |
| D68 | Une réponse de cadrage de plus de 60 000 caractères est jetée sans trace : 10 min 19 s de Claude perdues le 27/12 à 22 h 28 sur « Reprendre l'existant », taille réelle inconnue, appel absent de la consommation, conseil « Renvoyez votre demande » qui peut refaire la même perte (`framing.py`, `max_answer`) | QF1, QF5, QF10 | Défaut ; aucune donnée du projet touchée | **Corrigé, prouvé en simulation** les 30 et 31/12 (fractionnement, reprise, réponses rejetées gardées et comptées). Essai réel à faire. Rattaché à [D65](EXCELLENCE_POST_V1.md#d65--conserver-les-fondations-après-une-correction) par l'utilisateur le 27/12 |
| — | Dossier d'un projet déplacé dit « Configuration invalide » ; Git absent pendant l'intégration dit « version introuvable » | UX8 | Amélioration, non faite | Après la V1 |
| — | Fonctions très longues, `orchestrator.py` de 2 755 lignes, six façons d'appeler Git, audit par lots et ancien parcours de cadrage inutilisés, tests lancés sur un seul PC | Q8 | Évolution | Après la V1 |

Sans perte constatée : base verrouillée quelques secondes, fichiers en lecture seule, base pleine, Git absent pendant une mission, projet déplacé puis remis, double ouverture.

### Intégration de MXC — expérimentale, désactivée
Établi puis autorisé à titre expérimental le 25 décembre 2026 ([constats](VALIDATION_V1.md#intégration-expérimentale-de-mxc-25-décembre-2026)). Doit remplacer l'enceinte actuelle, pas s'y ajouter ; les deux coexistent le temps de l'essai. Sert D44 et QF8.

**État.** M1 fait, sauf le retrait des anciennes adaptations, qui attend l'acceptation. M2 fait pour Claude, OpenCode et Codex, ce dernier avec sa propre protection ; Antigravity écarté. Activation volontaire dans Paramètres. M3 fait. M4 écrit, renouvellement réel non prouvé. M5 : canaux recensés dans les constats, pas de relevé automatique. M6 fait : livré depuis la rc13, MXC activé par l'utilisateur le 26 décembre.


| Étape | Travail, dans l'existant | Terminé quand |
|---|---|---|
| M1 Commandes | `Enclosure` garde son interface et ses trois appels dans `orchestrator.py` ; seule sa façon de lancer change. Copies d'outils et adaptations de Python et Node (`enclosure_start.py`) retirées après égalité prouvée | `test_enclosure.py` et les attaques du banc passent ; `node --test` n'échoue plus ou reste dit « non vérifiable » |
| M2 IA | Une seule porte : `agents.run_process`. Par IA : sites permis, fichier de connexion en lecture seule, dossier. Relais : ébauche `relay.py` et canal du banc, sans interception | Claude, Codex, OpenCode livrent avec faux fournisseur, sorties refusées, aucun survivant. Antigravity : lecture seule tant que non prouvé |
| M3 Emplacement et diagnostic | Copies de travail sous `~/.ai-coordinator`, à côté des outils ; missions suspendues reprises où elles sont. Un refus de l'enceinte est dit comme tel, sans relais vers une autre IA | Mission commencée avant le déplacement reprise ; un seul appel dépensé sur un refus |
| M4 Connexions | Renouvelées hors de l'enceinte, par l'outil officiel, avant l'appel ; jamais copiées ni affichées. Aucune connexion dans l'enceinte des commandes | Un renouvellement réel réussi |
| M5 Canaux d'autres logiciels | Relevé au lancement ; un canal tiers qui accepte des ordres, comme celui de NVIDIA, est signalé en clair | Canal d'essai détecté ; sur ce PC, NVIDIA signalé |
| M6 Livraison | Un seul exécutable de 13 Mo, et un petit relais, version et empreinte figées, licence et télémétrie dites | Installateur d'essai : installation, retour arrière, désinstallation |

**Ordre.** M1 et M3 sont indépendants ; M2 suit M1 ; M4 et M5 suivent M2 ; M6 clôt.

**Qualification, sans refaire l'acquis.** Suite complète ; attaques et arrêts du banc ; une mission réelle de quatre modules, comparée aux 156 s du 25 décembre ; Codex dès le retour de son quota, sur accord ; puis version candidate, installée après le contrôle du 26 décembre à 23 h 40 et sur accord. QF8 se juge sur la version installée.

**On arrête et on garde l'enceinte actuelle si** une attaque passe, si une IA ne travaille plus, si un lancement coûte plus de 3 s, ou si MXC cesse d'être publié. Si l'enceinte ne démarre pas, rien n'est lancé.

**Décidé le 25 décembre 2026.** Télémétrie de Microsoft acceptée si elle est dite et si MXC est choisi. Protection de Codex gardée. Canal NVIDIA : coupé à la main par l'utilisateur, puis vérifié ([contrôle prêt](VALIDATION_V1.md#codex-sa-protection-gardée-25-décembre-2026)). M6 devient nécessaire à QF3 : sans MXC, la version installée ne peut pas employer Codex sur un projet.

## 5. Règles d'exécution
- Un seul agent écrit dans un fichier à la fois. `framing_sources.py` et `reflection.py` étaient visés au 23 décembre par la branche `feature/r2-source-sections` (alors active). Les branches historiques ont été réconciliées ; ne pas la réactiver. Ses idées (sections, intention, révision unique) et ses tests sont réutilisables, son fichier actuel ne l'est pas.
- FICSIT AI reste en lecture seule ; les essais se font sur une copie.
- Aucune dépense, aucun agent ajouté sans accord. Copilot et Gemini ont un programme présent sur ce PC, non essayé ; Kiro, Goose et Kilo n'ont pas été trouvés dans les commandes du poste.
- Un lot n'est « démontré » qu'avec une preuve réelle inscrite dans [VALIDATION_V1.md](VALIDATION_V1.md).

## 6. Décisions à prendre
1. **Demande de fusion n° 1.** Close le 27/12 par la publication de la 1.1.0 sur `main`, sur accord final de l'utilisateur.
2. **Branche R2.** Conseil : demander à l'agent concerné de s'arrêter, puis reprendre ses tests au lot 3.
3. **Agents à raccorder après Codex**, avec leurs conditions d'utilisation et de coût.

### Recette utilisateur du 31 décembre 2026 — R5/R6
Les décisions complémentaires sont consolidées dans [PILOTAGE_INTELLIGENT.md](PILOTAGE_INTELLIGENT.md) et [UX_UI_V1.md](UX_UI_V1.md) : projet = objectif polyvalent ; outils directs à résultats adaptés séparés des missions de développement. Les constats d'essai (analyse sans diff dont le résultat était caché, repli documentaire incomplet, besoin de filtrage/rattachement d'idées) restent dans les chantiers R5/R6 et autonomie existants. Les correctifs testés et limites sont tracés dans TASKS.md ; la recette complète et la qualification des IA locales réelles ne sont pas acquises.
