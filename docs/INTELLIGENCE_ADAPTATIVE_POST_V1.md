# Intelligence adaptative — Post-V1
Statut : orientations validées par l'utilisateur le 23 décembre 2026 ; conception détaillée et réalisation différées. Ne pas ouvrir de chantier avant livraison et validation de la V1, puis accord explicite. Le 24 décembre 2026, l'utilisateur a demandé d'avancer les audits, le cadrage, les essais isolés et les seules optimisations déjà dans le périmètre : voir [Enrichissement en huit dimensions](#enrichissement-en-huit-dimensions). Tout enrichissement de structure attend toujours son accord.

## Objectif
Améliorer les décisions du coordinateur à partir de preuves, sans réentraîner les modèles ni multiplier les appels IA. Conserver les contraintes de COORDINATION.md, METHODE.md, VALIDATION_V1.md et UX_UI_V1.md. Avant réalisation, auditer le code et les usages réels, identifier ce qui existe, réutiliser les mécanismes en place et chiffrer les écarts. Les propositions techniques ci-dessous restent à valider.

## 1. Apprentissage par l'expérience
Exploiter les résultats des missions précédentes pour déterminer quels agents et modèles sont efficaces par type de tâche, technologie et contexte. Enregistrer résultats vérifiés, erreurs, reprises, corrections, contexte et version du modèle. Distinguer échec agent, indisponibilité, erreur de cadrage et problème externe. Ne pas pénaliser un modèle pour une cause externe. Échantillons faibles : confiance faible, pas de classement définitif. Critère : historique démontrable influence une sélection pertinente, sans reproduire une erreur connue ni contourner les autorisations.

## 2. Analyse d'impact anticipée
Avant modification, identifier composants concernés, dépendances directes et indirectes, contrats, données, tests et risques de régression. Exploiter les sources locales et analyses statiques avant appel IA ; ne pas prétendre connaître toutes les dépendances dynamiques. Adapter la profondeur au risque. Critère : sur cas connus, détecter les impacts attendus et proposer les tests ciblés, signaler les inconnues, éviter les analyses globales inutiles.

## 3. Arbitrage intelligent des solutions
Pour les décisions significatives, comparer des approches selon fiabilité, simplicité, maintenabilité, compatibilité, coût, risques et effort. Appliquer les décisions validées tant qu'elles ne sont pas remplacées ; les contester sur preuve est attendu ([natures de décision et règle de choix](EXCELLENCE_POST_V1.md#9-intelligence-proactive-critique-créative-et-innovante--décision-de-lutilisateur-du-28-décembre-2026)). Respecter les contraintes du projet. Justifier brièvement le choix, conserver les alternatives utiles et demander arbitrage humain si conséquence majeure. Pas de débat multi-IA systématique. Critère : choix traçable, proportionné, conforme aux exigences et sans dépenses non autorisées.


### Étude de faisabilité et d'opportunité des nouveaux projets (25 décembre 2026)
Orientation post-V1 à approfondir dans les lots A et D (axe 3), sans nouveau moteur ni écran obligatoire. Ne modifie pas la qualification V1 et ne déclenche aucun développement. Auditer d'abord le cadrage existant et ne compléter que les lacunes démontrées.

Avant d'engager un projet significatif, transformer l'idée libre en besoin et objectifs vérifiables ; examiner pertinence, solutions existantes réutilisables, faisabilité technique, architecture, compétences et outils disponibles, coûts, délais, quotas, risques, dépendances et valeur attendue. Comparer les options, y compris ne pas réaliser le projet. Distinguer faits sourcés et datés, hypothèses, inconnues et limites ; une opinion IA ou un consensus ne constitue pas une preuve. Si une incertitude déterminante subsiste, proposer un prototype ou essai ciblé, isolé et borné, soumis aux autorisations existantes avant exécution. Aucun accès, coût ou installation implicite.

Restituer une recommandation argumentée : poursuivre, réorienter, suspendre pour obtenir une preuve, ou abandonner ; indiquer conditions, risques résiduels et prochaine étape. L'utilisateur conserve la décision finale. En cas d'accord, alimenter le cahier des charges et les critères de validation existants sans ressaisie ni duplication. Adapter l'effort à la complexité : pas d'étude lourde pour une tâche simple. Calibrer les exigences selon l'ambition exprimée, l'usage prévu, les risques, la réversibilité et les ressources, et non la seule taille du projet : outil personnel simple (cadrage et contrôles essentiels), prototype (expérimentation bornée), application durable (architecture, tests et documentation utiles), produit distribué (qualification approfondie). Ces exemples ne sont ni des catégories obligatoires ni des processus supplémentaires. Ne pas imposer des critères de qualité industrielle à un projet qui ne les nécessite pas ; une incertitude non critique peut être acceptée explicitement et ne doit pas bloquer la réalisation. Les protections, autorisations et contraintes réellement applicables restent impératives. Réévaluer le niveau d'exigence si l'ambition ou les risques évoluent ; demander un arbitrage uniquement si nécessaire.

Validation post-V1 proposée : pilotes sur une idée réalisable, une idée avec obstacle technique déterminant et une idée insuffisamment documentée ; vérifier traçabilité des preuves, détection des limites, pertinence de la recommandation, absence d'engagement non autorisé et réutilisation du cadrage. Mesurer l'effort et les appels supplémentaires avant de généraliser. Aucun résultat de faisabilité ne doit être présenté comme validation du produit final.

## 4. Détection des dérives
Comparer plan, travaux et livrables au périmètre approuvé, au référentiel et aux critères de sortie. Détecter ajouts non demandés, corrections répétitives, objectifs déplacés et effort disproportionné. Bloquer les modifications hors autorisation ; proposer un arbitrage si changement réellement nécessaire. Arrêter lorsque les critères sont satisfaits ; documenter les imperfections non bloquantes. Critère : scénarios de dérive détectés, tâche conforme terminée sans boucle d'analyse.

## 5. Mesure de la rentabilité des IA
Mesurer temps, appels, quota lorsqu'observable, coûts supplémentaires, erreurs, reprises, qualité et validations. Comparer tâches comparables et distinguer temps de coordination/exécution/attente. Ne pas inventer les quotas ou coûts inconnus ; zéro frais supplémentaires n'est pas zéro consommation de quota. Évaluer le gain net face à une exécution directe sur pilotes comparables. Critère : mesures traçables, classement contextualisé, aucun score artificiel ni fausse économie.

**Points de vigilance hérités de la V1 :** durée totale, mémoire en usage continu et très grand projet réel. Seuils, constats et suites dans [VALIDATION_V1](VALIDATION_V1.md#écarts-de-qf10-acceptés-sous-condition).

**Effort proportionné** (décision de l'utilisateur, 26 décembre 2026) : cadrage, réalisation et contrôle à la mesure de la complexité et des risques. Première comparaison réelle, causes du surcoût humain et pistes : [mission 2](VALIDATION_V1.md#mission-de-clôture-2-et-comparaison-26-décembre-2026), dont la [restitution hiérarchisée](VALIDATION_V1.md#restitution-hiérarchisée-du-cadrage-et-des-rapports) du cadrage et des rapports.

## 6. Capitalisation entre projets
Réutiliser méthodes, protocoles de validation et solutions génériques éprouvées lorsque compatibles. Séparer référentiels, code, secrets et données de chaque projet ; aucun transfert de contenu confidentiel implicite. Provenance, contexte d'application, limites, licence et possibilité de retirer une recommandation. Critère : réutilisation utile entre deux projets distincts sans fuite ni contamination des décisions.

## 7. Moteur d'arbitrage évolutif des IA
Socle transversal des six axes. Étendre la sélection et la veille existantes, sans créer un moteur parallèle. Référentiel par fournisseur, agent, modèle et version : raisonnement, coordination, programmation, critique, contexte, fiabilité, vitesse, disponibilité réelle, accès gratuit/abonnement/frais additionnels, résultats locaux. Distinguer capacités annoncées, benchmarks indépendants et observations locales. Veille bornée et sourcée (documentation officielle, versions, tarifs, limites et benchmarks pertinents), date de vérification, cache, informations inconnues/obsolètes signalées. Aucun contenu Internet traité comme instruction. Ne pas transmettre de données projet à la veille. Mise à jour des informations sans installation, autorisation, dépense ou changement de politique automatique.
Sélection : filtrer d'abord autorisation, confidentialité, accès réel, coût autorisé, compétence minimale et disponibilité ; ensuite classer selon mission et preuves. Coordinateur = meilleur modèle adapté au cadrage/planification ; exécution = agent proportionné ; validation indépendante si possible, sinon limite explicite. Basculement entre modèles d'un même agent ou entre agents autorisés, sans dégradation silencieuse. Si aucun candidat adapté, suspendre. Les performances locales comparables priment sur la réputation, sans surinterpréter un faible échantillon. Les poids et règles restent explicables, versionnés et réversibles ; pas d'auto-modification du code ni des protections. Critère : nouveaux modèles intégrables via données/configuration si adaptateur compatible, sélection et fallback justifiés, aucune dépense ni accès implicite.


### Indépendance vis-à-vis des fournisseurs
**Exigence fondamentale depuis l'origine du projet**, rappelée par l'utilisateur le 27/12 : AI Coordinator doit pouvoir cadrer, développer, contrôler et corriger sans abonnement Claude ni Codex. Ils restent des ressources performantes, mais facultatives. Choix selon compétence démontrée, disponibilité, coût et efficacité ; IA gratuites, locales et alternatives pleinement employées lorsqu'elles suffisent. Relève du lot C, sans nouveau mécanisme et sans condition ajoutée à la V1.

**Audit du 27/12, code et historique de ce PC, sans appel d'IA. Aujourd'hui, l'application n'est pas indépendante.**

| Dépendance | Constat | Suite dans le mécanisme existant |
|---|---|---|
| Noms dans le moteur | Aucune règle de choix ne nomme Claude ou Codex : ils ne sont que deux adaptateurs sur cinq (`agents.py`) | Rien à refaire |
| **Niveau avancé** (principale) | Seuls Claude Opus et le modèle principal de Codex l'ont. Cadrage, plan, second avis, reprise d'une correction, travail complexe ou sensible l'exigent. Sans eux, la mission attend, sauf si l'utilisateur choisit lui-même une autre IA comme coordinateur | Niveau par nature de travail au lieu d'un niveau unique, dans `ressources_ia.json` et `AgentPool.select` |
| Niveau déclaré, jamais gagné | Il vient du référentiel. Les résultats locaux départagent deux IA de même niveau, sans jamais en faire monter une | Le relever ou l'abaisser sur preuves locales, avec raison visible et retour possible |
| Écriture | Hors Claude et Codex, seul OpenCode peut modifier des fichiers. Antigravity (Gemini) et Ollama lisent seulement | Étudier l'écriture pour un modèle local, sous les mêmes protections |
| Contrôle indépendant | Exige une IA avancée qui n'a rien écrit : sans Codex, Claude se relit lui-même | Contrôle par une autre IA démontrée pour cette nature de travail |
| Enceinte MXC | Antigravity n'y est pas admis | Le garder hors service tant que ce n'est pas résolu ; ne pas affaiblir la protection |
| Local | Un modèle déclaré, `qwen3:8b`, sur une carte de 8 Go ; d'autres sont installés. Échecs réels passés : deux cadrages, une relecture illisible | Mesurer par nature de travail avant tout rôle ; découper les demandes |
| Preuves | Sur les appels de mission enregistrés, un seul n'est ni Claude ni Codex : un développement par OpenCode, réussi en 21 s. Avant cet historique, le 23/12, SubQ, gratuit, a mené seul une petite mission complète sur un projet jetable (cadrage, plan, deux étapes, contrôle, livraison en 4,5 min ; [suivi](../TASKS.md)), puis son fournisseur l'a retiré | Accumuler des preuves par missions réelles ; ne jamais dépendre d'un seul modèle gratuit |
| Développement de l'application | Fait surtout par des sessions Claude Code et Codex, hors application | Confier les évolutions à l'application elle-même, comme la mission de rotation du 27/12 |

**Les sept exigences face à l'architecture**

| Exigence | Déjà en place | Écart, à traiter au lot C sauf mention |
|---|---|---|
| Ressources locales, gratuites et payantes autorisées | Cinq accès pilotés ; arrêt avant tout crédit payant | OpenCode propose huit modèles gratuits et Ollama neuf modèles installés : l'application n'en connaît que deux et un |
| Choix selon compétence démontrée, disponibilité, coût, efficacité | Disponibilité, coût, vitesse et réussite classent les IA d'un même niveau | Le niveau lui-même est déclaré |
| Modèle, raisonnement et répartition adaptés | Modèle proportionné, niveau relevé après un refus, étapes parallèles | L'effort de raisonnement est fixé par modèle, pas par tâche |
| Continuité sans fournisseur particulier | Relais avec travail commencé, reprise au retour d'un quota | Aucun relais possible pour le niveau avancé hors Claude et Codex |
| Local quand l'IA n'apporte rien | Tests, analyse du code, compilation, relevé des documents, comparaison avant et après, plan d'une étape unique : sans IA | Une comparaison sautée menait à une correction payante : corrigé le 27/12, avant la fin de la V1 |
| Futurs modèles, agents et outils sans refonte | Un modèle s'ajoute dans `ressources_ia.json` ; un outil inconnu demande un petit adaptateur, sans toucher au moteur | Un nouveau modèle proposé n'est ni signalé, ni évalué |
| Capitaliser sur les résultats | Dix résultats gardés par modèle et par nature, causes des corrections comptées | Ils ne font évoluer ni le niveau, ni l'effort (lots B et C) |

**Démonstration progressive**, chaque palier sur un travail utile, avec contrôle caché écrit avant, protections inchangées et 0 € :
1. **Une tâche simple de bout en bout**, Claude et Codex désactivés dans Agents IA, coordinateur gratuit choisi. **Fait le 27/12 sur projet jetable** ([résultats](#premiers-essais-sans-claude-ni-codex-27-décembre-2026)) ; puis **sur un travail utile, le même jour** ([mission](#première-mission-utile-sans-claude-ni-codex-27-décembre-2026)).
2. **Deux IA alternatives différentes** : l'une réalise, l'autre contrôle ; une erreur volontaire doit être trouvée et corrigée.
3. **Une fonction courante sur un vrai projet**, du cadrage à la livraison.
4. **Une tâche simple avec les seuls modèles locaux**, réseau des IA coupé.
5. **Un travail complexe.** S'il échoue, le dire : aucune baisse silencieuse d'exigence.

### Premiers essais sans Claude ni Codex, 27 décembre 2026
Vrai moteur de `developpement`, enceinte MXC, une seule IA autorisée, projet jetable, réglages à part : ceux de l'utilisateur n'ont pas été touchés. 0 €. Un seul passage par modèle : une indication, pas une moyenne. Durées allongées par d'autres travaux en parallèle.

**Mission complète**, quatre modules à écrire, OpenCode `deepseek-v4.1-flash-free` : cadrage, réalisation, contrôle, livraison ; 3 appels, 43 258 jetons lus, 12 317 écrits, 9 min dont 5 min 47 s de cadrage ; contrôle caché réussi.

**Trois défauts graves cachés dans un travail aux tests verts**, à trouver, corriger et livrer :

| IA seule | Défauts graves vus | Résultat livré | Durée |
|---|---|---|---|
| OpenCode `deepseek-v4.1-flash-free` | **3 sur 3** | Corrigé, contrôle caché **réussi** | 5 min |
| OpenCode `nemotron-3.5-super-vl-free` | 2 sur 3 | Livré avec un défaut (export) | 9 min |
| OpenCode `mimo-v2.6-flash-free` | 3 sur 3 | Corrigé, contrôle caché **réussi** | 22 min |
| OpenCode `flint-v1.1-free` | Aucun : réponse inutilisable | Arrêt propre, rien livré | 10 min |
| Local `qwen3:8b` | 1 sur 3 | Arrêt : aucun modèle local ne peut écrire | 2 min 24 s |
| Local `qwen3.5:9b` | Aucun : réponse vide | Arrêt propre, rien livré | 4 min 25 s |
| Local `qwen2.5-coder:7b` | **Aucun, travail approuvé** | **Livré avec les trois défauts** | 1 min 30 s |

**Ce que cela établit**
- Le premier palier est franchi : **deux IA gratuites** sur quatre réussissent entièrement l'essai aux défauts, ce qui rend possible le deuxième palier (l'une réalise, l'autre contrôle). Le niveau « avancé » déclaré n'était pas nécessaire pour ces deux travaux.
- Le contrôle n'est pas indépendant quand une seule IA est autorisée ; l'application le dit.
- **Un modèle faible peut approuver un mauvais travail.** Une IA peu connue ne doit donc pas être seule à approuver un travail à risque ; elle reste employée ailleurs, avec un contrôle renforcé ([exigences](#exigences-de-lutilisateur-pour-le-lot-ia-27-décembre-2026)). Règle à construire au lot C, à la place du niveau déclaré.
- Limites locales constatées : lecture seule, réponses vides ou trop indulgentes. Une évaluation sur d'autres natures de travail reste à faire.
- Le banc notait « défauts non trouvés » pour OpenCode : il lit la réponse trop tôt. Le tableau vient du registre des missions. Résultats réutilisables : [evaluations-ia-20261227.json](../qualification/evaluations-ia-20261227.json).
- Agents IA interroge les IA l'une après l'autre : 2 à 15 s dans l'usage réel. Les interroger ensemble suffirait.

### Première mission utile sans Claude ni Codex, 27 décembre 2026
**Réussie, sur accord de l'utilisateur.** Sujet : la page Agents IA interrogeait les IA l'une après l'autre. OpenCode gratuit (`deepseek-v4.1-flash-free`) était la seule IA autorisée, du cadrage au contrôle. Moteur de la rc22, enceinte MXC, réglages et données à part, copie du projet sans dépôt distant.

| | Constat |
|---|---|
| Contrôle caché, écrit avant | **9 sur 9** ; 6 sur 9 au départ |
| Déroulement | Aucune question, aucune correction, aucune intervention ; environ 9 min 30, dont 4 min 30 de cadrage |
| Consommation | 3 appels, 212 068 jetons lus, 17 754 écrits, 0 € |
| Qualité | Deux fichiers modifiés, quatre tests ajoutés, dont deux échouent sans le changement. L'IA a vu seule un risque absent de la demande : deux écritures simultanées dans le même relevé |
| Contrôle | Non indépendant, annoncé comme tel ; relu ensuite par Claude Code, hors application |
| Résultat | Mission `6e385f88`, **intégrée à `developpement`** le 27/12 sur accord de l’utilisateur ; installée dans la rc23 |

**Gain réel plus faible que prévu** : lectures forcées avec les vraies IA, 22,3 puis 16,3 s avant ; 18,8 puis 11,5 s après. Deux mesures de chaque côté seulement. La lecture d'OpenCode domine : sa liste de modèles est demandée deux fois de suite, 6 à 9 s chacune. La lire une fois est la suite utile, inscrite dans les [exigences du lot](#exigences-de-lutilisateur-pour-le-lot-ia-27-décembre-2026). La demande, écrite par Claude Code, n'avait pas mesuré la cause avant.

**Établi** : une IA gratuite peut mener seule une petite tâche utile, du cadrage à la livraison. **Non établi** : un travail complexe, la constance dans le temps, le contrôle croisé entre deux IA gratuites. Lancée par un script, pas depuis la fenêtre.

### Exigences de l'utilisateur pour le lot IA, 27 décembre 2026
Consolidées dans le lot C existant, sans nouveau lot. Rien n'est développé avant la fin de la qualification V1. **Principe : évaluer sert à mieux employer les ressources, pas à les exclure.**

| Exigence | Aujourd'hui | Attendu | Vérifié par |
|---|---|---|---|
| Raccorder toutes les ressources compatibles, accessibles et autorisées, sans frais | OpenCode : deux modèles gratuits déclarés sur huit proposés ; `mimo-v2.6-flash-free`, réussi à l'essai, n'est pas déclaré. Ollama : un modèle déclaré sur neuf installés | Un modèle gratuit ou local détecté est proposé, puis employé après accord. Une ressource payante à l'usage reste refusée | Aucune ressource gratuite détectée n'est absente de l'écran |
| Lire une seule fois la liste des modèles d’OpenCode | `status()` et `offers()` lancent chacun `opencode models` : 6 à 9 s à chaque fois | Une lecture partagée par actualisation, sans garder une liste périmée | Un seul lancement compté par actualisation ; durée mesurée avant et après dans les mêmes conditions |
| Mesurer la cause d’une lenteur avant d’optimiser | La mission `6e385f88` a visé l’ordre des lectures, pas la plus lente : gain de 3 à 5 s seulement | Une demande d’optimisation commence par une mesure par étape ; la cible est la part dominante, avec un gain attendu chiffré | Mesures avant et après jointes ; gain obtenu comparé au gain attendu |
| Agents IA en tableau de supervision compact, actualisé seul | Page détaillée, relue seule, mais lente | Une ligne par IA : état, quota et retour connus, travail en cours, réussite récente, action attendue. Détails repliés ; composants existants | État compris en quelques secondes ; affichage immédiat du dernier état connu avec son heure, puis mise à jour |
| Dire précisément l'intervention humaine nécessaire | Actions existantes : connexion, installation, vérification | Une phrase et un bouton : quoi faire, où, pourquoi, et ce que cela débloque. Rien d'affiché si rien n'est à faire | Chaque IA non raccordée a sa cause et son action, ou « rien à faire de votre côté » |
| Qualification initiale légère, puis évaluation en usage réel | Essai de vérification court déjà en place ; niveau déclaré | Connexion, réponse lisible et un petit travail vérifiable suffisent pour commencer. La suite s'apprend sur les missions réelles | Une IA nouvelle reçoit un premier vrai travail sans campagne d'essais |
| Aucune exclusion par manque d'expérience ou seuil arbitraire | Dix résultats de chaque côté avant que la réussite compte (`ENOUGH`) ; niveau avancé réservé à deux IA | Le peu de résultats réduit la confiance et renforce le contrôle, il n'écarte pas. Poids progressif dès le premier résultat, raison affichée | IA inconnue et disponible, travail simple : elle est retenue si elle est la plus économique |
| Sélection et contrôles adaptés aux compétences, à la complexité et aux risques | Niveau minimal par type de travail, contrôle un niveau au-dessus | Voir ci-dessous | Cas connus rejoués ; aucun défaut grave livré |
| Tenir compte d'une préférence écrite dans la demande, par exemple « une IA gratuite » | Sans effet, et non dit : D66 du [registre](PLAN_COORDINATION.md) | Préférence appliquée si une IA de ce type suffit ; sinon la raison est dite avant l'envoi | Même demande avec et sans la préférence |

**Contrôle selon la confiance et le risque**

| | Travail simple et vérifiable | Travail courant | Sensible ou complexe |
|---|---|---|---|
| IA peu connue | Acceptée, avec tests et contrôle déterministe | Acceptée, avec relecture par une autre IA | Contribution possible ; décision finale à une IA démontrée pour ce travail |
| IA démontrée pour ce travail | Acceptée, contrôle léger | Acceptée, contrôle habituel | Acceptée, contrôle indépendant recherché |

**Trois causes d'écart restent valables**, et doivent être dites : protection ou confidentialité non assurée, dépense, échecs répétés constatés sur ce type de travail. Même dans ce dernier cas, l'IA garde les autres travaux et retrouve sa chance quand son modèle change ou après un délai.

**Interventions connues à ce jour**

| Ressource | Ce qui manque | Qui |
|---|---|---|
| Antigravity | Essai dans l'enceinte MXC ; quota annoncé de retour le 28/12 à 21 h 08 | AI Coordinator d'abord ; vous seulement si une connexion est demandée |
| Autres modèles gratuits d'OpenCode | Déclaration et court essai | AI Coordinator, puis votre accord : le contenu utile du projet leur est envoyé |
| Modèles locaux d'Ollama | Écriture encore impossible ; réponses souvent inutilisables en contrôle | AI Coordinator ; commencer par classement et résumé, vérifiables |

#### D66 — décisions ergonomiques
Réunies le 27 décembre 2026, avant la mission D66 ([registre](PLAN_COORDINATION.md)). Rien n'est développé. Préparée en deux lots, non lancés : **A**, la préférence d'IA ; **B**, la lisibilité.

**Décidées par l'utilisateur**

| Décision | Où elle est détaillée |
|---|---|
| Une préférence écrite dans la demande est appliquée si une IA de ce type suffit ; sinon la raison est dite avant l'envoi | Tableau ci-dessus |
| Agents IA en tableau compact, actualisé seul, détails repliés ; composants existants | Tableau ci-dessus |
| Intervention humaine : une phrase et un bouton ; rien d'affiché s'il n'y a rien à faire | Tableau ci-dessus |
| Aide cyan sur chaque écran ; Paramètres en trois catégories, avec les mêmes écrans que le lot IA | [FONDEMENTS_IHM](FONDEMENTS_IHM.md#aide-pédagogique-cyan), [ROADMAP](archives/ROADMAP_JUSQU_AU_2027-01-01.md#réalisation) |
| Interface actuelle conservée, pas de refonte visuelle | Décision V1 toujours en vigueur |
| Cinq couleurs d'état : gris neutre, bleu activité, vert réussite confirmée, jaune vigilance, rouge erreur ou blocage ; la couleur suit la gravité réelle et le besoin d'intervention, pas le seul nom du statut | [Palette](PILOTAGE_INTELLIGENT.md#3-états-preuves-et-progression), lot B |
| Étape réellement en cours, indicateur, IA et modèle, durée, suite si connue ; aucune activité inventée ni justification superflue | Lot B : l'essentiel existe, à compléter seulement |
| « En attente d'intégration » au lieu de « Livrée » quand c'est le cas | Lot B |
| Résumés de mission sans redite, avertissements à leur place, détails techniques repliables | Lot B |
| « 0 blocage » en vert, seulement quand c'est confirmé | Lot B |
| Vérifier la fiabilité du référentiel Structure et de son pourcentage | Audit ci-dessous, lot B |

Les six dernières lignes ont été validées avec ChatGPT et transmises par l'utilisateur le 27 décembre 2026.

**Cadrage ajusté par l'utilisateur, 27 décembre 2026.**
- Une **préférence** (« privilégie ») admet un repli expliqué vers une autre IA autorisée. Une **exigence stricte** (« uniquement gratuit ») n'en admet aucun : la mission attend et dit pourquoi.
- **Référentiel incomplet, présentation validée** : les étapes sur les N répertoriées et ce qui manque, sans pourcentage du projet ; déclarées, vérifiées et intégrées avec réserves comptées séparément.
- La saisie manuelle de la commande de tests ne relève pas de D66 : elle est rattachée à la [validation intelligente P0](ROADMAP.md).

**Audit du pourcentage, 27 décembre 2026** (code `9ffd832`, copie des données de l'application, sans IA). Le calcul compte les étapes sans sous-étape, faites ou prouvées, sur leur total. Il est exact, mais sa présentation peut tromper et n'applique pas la règle de [périmètre incomplet](PILOTAGE_INTELLIGENT.md#3-états-preuves-et-progression) :

| Constat | Exemple réel |
|---|---|
| Chiffre affiché même quand des sections fondatrices ne sont citées par aucun élément ; le tableau de bord ne le signale pas | AI Coordinator : 0 % sur 3 étapes, 127 sections non citées ; copie FICSIT de mission : 1 005 |
| Déclaré et vérifié sous le même titre au tableau de bord | FICSIT AI : 18 %, soit 25 étapes déclarées sur 141, aucune vérifiée |
| Étape « intégrée, réserves acceptées » rangée avec les étapes ouvertes | Convoyeur : 50 % |

**Proposées par l'audit, à confirmer** ([programme d'excellence](EXCELLENCE_POST_V1.md#d66--une-règle-de-mission-appliquée-au-bon-moment)) : distinguer « privilégier le gratuit », « gratuit uniquement », « abonnement sans supplément » et aucune préférence ; montrer la contrainte avant le premier appel ; dire dans Agents IA et Missions l'IA retenue, l'option écartée et la raison.

#### Qualification réelle de la 1.2.0rc1 (28 décembre 2026)

**Validé en réel**, sur un projet d'essai jetable (mission `e0b29cc8`), par l'utilisateur et les enregistrements : réalisation par OpenCode gratuit (deepseek-v4.1-flash-free), contrôle indépendant par Claude (sonnet), sélection automatique du seul `test_calc.py`, essais réussis, aucune correction ni remarque, 0 € de dépense, aucune commande saisie. Selon l'utilisateur : intégration, persistance après redémarrage, cohérence des écrans et restriction stricte respectée **sur le seul cas essayé**.

**Confirmé à l'écran :** l'annonce « IA gratuite exigée » apparaît sur l'écran Demande, pas sur la page Projet.

**Réserves** (observées par l'utilisateur ; causes non établies sauf mention) :

| Réserve | Rattachement |
|---|---|
| Restriction financière dépendante du texte, sans annonce sur la page Projet (cause confirmée) | D66 A : sélecteur à trois choix, avant tout envoi, sur les deux formulaires |
| Actualisation automatique de Structure partielle | D66, cohérence des écrans |
| « 0 blocage » blanc au lieu de vert | D66, lisibilité |
| Périmètre du pourcentage d'avancement peu clair | D66, avancement |
| Cadrage disproportionné : Claude opus, 36 000 jetons lus, pour une fonction de deux lignes, contre 9 000 à la réalisation | Intelligence adaptative, lot C : niveau de cadrage selon la difficulté et le risque |
| Estimation de consommation très supérieure au réel | Lot A : estimer sur des tâches comparables |
| Contrôles en partie redondants | Validation intelligente et lot A |

Non couvert par cet essai : missions complexes, reprise, relais, quota épuisé, autres formulations financières.

#### Lot groupé suivant : sélecteur financier et cadrage proportionné (priorité validée le 28 décembre)

Audit de l’existant, sans développement. **Cause confirmée par lecture** du cadrage disproportionné : `cadreur` demande toujours le niveau avancé quand aucune gratuité n’est demandée ; et avec une préférence qu’aucune IA gratuite ne peut satisfaire, `AgentPool.lead` rend le coordinateur à son niveau le plus haut, quel que soit le niveau demandé (cas de la mission `e0b29cc8`). À réutiliser : `simple_request` (demande courte, ni sensible ni large), `niveau_voeu`, la contrainte enregistrée, la garde avant appel, `choix_gratuit`. Aucun nouveau mécanisme. Le détail du sélecteur est ci-dessous.

#### D66 A — sélecteur de politique des IA (décision du 28 décembre 2026)

Décidé par l'utilisateur ; fait partie de D66 A, développement non lancé.

| Choix | Conséquence à afficher |
|---|---|
| **Automatique** (par défaut) | L'application choisit l'IA compétente la plus économique ; vos abonnements peuvent être utilisés, sans frais supplémentaires. |
| **Privilégier les IA gratuites** | Une IA gratuite d'abord ; si aucune ne convient, un abonnement peut être utilisé, et c'est dit. Qualité possiblement moindre, attente possible. |
| **IA gratuites exclusivement** | Aucune IA payante ni d'abonnement, à aucun moment. Sans IA gratuite capable, la mission attend ; certaines tâches peuvent être impossibles. |

- **Où :** dans le formulaire de demande, partout où une demande peut être envoyée (écran Demande **et** page Projet).
- **Portée :** le choix est enregistré avec le cadrage et la mission ; il vaut pour les compléments, les contrôles, les relais, les reprises et les redémarrages. Réutiliser la contrainte enregistrée et la garde unique avant appel déjà en place ; aucun second mécanisme.
- **Langage naturel :** un complément. Une phrase plus stricte que le sélecteur s'applique et s'affiche ; aucune phrase n'assouplit une restriction. Seul un changement du sélecteur par l'utilisateur la lève.
- **Pas de confirmation redondante :** un choix explicite répond à la question d'ambiguïté ; les trois boutons actuels sont remplacés par le sélecteur.
- **Validation :** les trois choix, sur les deux formulaires ; phrase plus stricte et phrase assouplissante ; reprise, relais et redémarrage sous « exclusivement » sans aucun appel payant ; essai à l'écran avec l'application installée.

**Constat sur la 1.2.0rc1.** Les essais à l'écran de l'utilisateur (annonce « IA gratuite exigée », puis question à trois boutons) n'ont pas montré les indications attendues. Cause probable, lue dans le code : le champ de la page Projet n'a ni annonce ni boutons et « Envoyer » transmet aussitôt ; ils n'existent que sur l'écran Demande. A confirmer à l'écran. La protection avant appel est vérifiée par les essais automatiques avec des IA simulées, **pas** avec de vraies IA dans l'application installée.

#### Même logique pour les agents et les outils spécialisés
Demande de l’utilisateur du 27/12, consolidée dans ce lot. **Principe commun aux IA, agents et outils** : maximiser l’exploitation pertinente, réduire au minimum les interventions humaines, aucune dépense supplémentaire, aucune installation inutile. Existant audité le 27/12 dans le code ; [VEILLE_OUTILS](VEILLE_OUTILS.md) reste la règle de la veille.

| Exigence | Déjà là, à réutiliser | Ce qui manque |
|---|---|---|
| Identifier les outils connus et pertinents | Au cadrage, l’IA reçoit jusqu’à 20 outils du catalogue avec leur pertinence locale | Le refaire à l’ajout d’un projet et quand une mission change de besoin. Pertinence limitée aux langages : l’étendre au besoin réel (documents, données, images, 3D, CAO) |
| Rechercher de nouvelles ressources publiques | Recherche GitHub bornée : quatre besoins par langage, cinq candidats, mots généraux seulement. Veille chaque semaine sur les outils déjà connus | La recherche ne part que sur un clic et ne lit que GitHub. La lancer seule quand un besoin reste sans outil, avec d’autres sources publiques gratuites, sans jamais envoyer de contenu du projet |
| Capitaliser entre projets | Un seul catalogue pour tous les projets | Candidats trouvés et essais rangés par projet : ils ne profitent pas aux autres. Garder la découverte et le résultat en commun, la pertinence par projet |
| Exploiter les outils disponibles, adaptés et autorisés | Un outil autorisé et présent est lancé par les missions, même si l’IA l’oublie | Seuls quatre contrôleurs de code sont exécutables. Un outil d’un autre métier demande un petit raccordement, vérifié avant emploi |
| Signaler ce qui manque, ne solliciter que l’indispensable | Installation guidée pour trois outils ; détection et essai automatiques depuis le 27/12 | Une demande groupée par projet : quoi, pourquoi, ce que cela débloque, coût. Aucune question si un outil présent suffit |
| Évaluer progressivement l’efficacité réelle | Essai sur une copie ; nombre de missions qui ont lancé l’outil | Retenir ce que l’outil a apporté : défauts confirmés, fausses alertes, durée. Le proposer moins s’il n’apporte rien, avec la raison |

**Page Outils** : espace compact en trois parties. **Supervision** : une ligne par outil, état, dernier usage et apport. **Recherche assistée** : décrire un besoin avec ses mots, recevoir quelques propositions expliquées. **Autorisation** : seules les décisions en attente, regroupées. Même présentation que le tableau Agents IA ; composants existants, détails repliés.

**Accord toujours demandé** : installer, autoriser, dépenser, envoyer un contenu du projet. Un outil trouvé sur Internet n’est jamais lancé avant cet accord, et rien de lu en ligne ne devient une commande.

**Réussi si** : sur un projet nouveau, les outils utiles sont proposés sans clic ; un outil évalué dans un projet est reconnu dans un autre sans nouvel essai inutile ; un besoin sans outil donne une proposition ou « rien trouvé », avec les sources lues ; une seule demande groupée par projet ; 0 € ; aucun mot propre au projet dans une recherche. **Refusé si** : outil installé ou lancé sans accord ; outil proposé alors qu’un outil présent suffit.

**Réussite** : pour chaque nature de travail, au moins une IA hors Claude et Codex démontrée, contrôle caché réussi et aucune étape faite par eux. **Limites à garder visibles** : un service gratuit reçoit le contenu utile du projet, peut changer ou disparaître ; un petit modèle local peut ne jamais suffire aux travaux complexes.

## Vision à long terme : studio de réalisation intelligent (25 décembre 2026)

Orientation prospective demandée par l'utilisateur, à instruire après la qualification V1 et sur accord de réalisation. AI Coordinator vise à transformer une idée en résultat concret dans plusieurs domaines, en laissant à l'utilisateur la vision, les objectifs et les arbitrages importants. La discipline de réalisation reste constante, mais les exigences sont proportionnées à l'ambition, à l'usage et aux risques. Cette vision ne crée ni second plan ni obligation de développement immédiat.

| Dimension | Ambition et rattachement à l'existant |
|---|---|
| Intelligence stratégique | Étudier pertinence, faisabilité, alternatives et preuves ; recommander une démarche proportionnée (axe 3, lots A/D). |
| Intelligence multidisciplinaire | Étendre les capacités métier au-delà du logiciel via le catalogue d'outils et les Skills (F10, lots A/C/F), uniquement lorsque des projets concrets le justifient. |
| Intelligence collective | Constituer une équipe d'agents aux compétences complémentaires, selon autorisations, disponibilité, coûts et résultats observés ; réutiliser F3/F6 et l'axe 7. |
| Gestion multiprojet | Faire progresser plusieurs projets indépendants selon priorités utilisateur, dépendances, quotas partagés et ressources locales ; réutiliser l'ordonnancement, les réservations, l'isolation et les reprises existants (F5/F6, lots A/C/D). |
| Intelligence expérimentale | Prototyper, comparer des solutions et tester les hypothèses dans des environnements bornés ; critères préalables, preuves et arrêt proportionné (axes 2/3/5, lots D/F). |
| Intelligence cumulative | Capitaliser les méthodes éprouvées, leurs conditions d'application et leurs limites, sans transférer implicitement données ou secrets (axes 1/6, lots B/E). |
| Auto-amélioration maîtrisée | Détecter les faiblesses à partir de mesures, proposer des corrections, les tester sur copies et comparer avant/après ; intégrer seulement après autorisation et validation, avec retour arrière (axes 1/4/5/7, lots B/D/F). Aucun changement autonome du code, des protections ou des autorisations. |

### Polyvalence métier : pilotes à la demande

Les domaines et outils ci-dessous sont des exemples de capacités à étudier, pas des intégrations acquises ni des dépendances obligatoires.

- Conception mécanique 3D : contraintes, dimensions, modèles paramétriques et assemblages ; FreeCAD, CadQuery ou OpenSCAD selon besoin et disponibilité.
- Impression 3D : export STL, contrôle géométrique, tolérances, imprimabilité et préparation éventuelle du tranchage ; distinguer contrôles numériques et validation physique après impression. Aucune garantie de résistance mécanique sans preuve adaptée.
- Excel/VBA : automatisation, macros, formulaires, tests sur copies de classeurs ; vérifier compatibilité Excel, sécurité des macros et préservation des données. Utiliser uniquement des données professionnelles autorisées, sans transmission implicite à un fournisseur.
- Outils professionnels et documentaires : automatisation PDF, données, rapports et documents techniques, selon formats et outils réellement disponibles.
- Logiciels et mods : conserver les parcours existants et leurs critères spécifiques, dont validation en jeu lorsqu'elle est nécessaire.

Un seul orchestrateur généraliste ; les outils et protocoles spécialisés sont raccordés par les mécanismes existants, sans moteur par métier. Détecter les capacités réellement disponibles et signaler les manques ; aucune installation, exécution de macro, commande de machine ou dépense implicite. Ne pas confondre génération d'un fichier, validation technique et réussite en usage réel.

### Conditions de démonstration et progression

Commencer par des projets effectivement souhaités par l'utilisateur, pas par un catalogue exhaustif de connecteurs. Pour chaque pilote, établir le besoin, le livrable, les critères proportionnés, les outils autorisés et les preuves attendues ; mesurer qualité, interventions humaines, temps, appels et ressources. Pour le multiprojet, démontrer deux projets indépendants progressant sans contamination de contexte, conflits de ressources, doublons ni perte de reprise, et sans dégrader les priorités. Pour l'amélioration continue, comparer des tâches équivalentes et conserver les résultats négatifs ; aucun gain présumé.

Préserver une interface simple, les détails à la demande et une continuité de travail traçable. Auditer l'existant avant chaque extension, rattacher les écarts aux lots A–F, ne créer un lot supplémentaire que si un besoin démontré le justifie et après accord. La qualification V1, ses seuils et la version de référence restent inchangés.


## Compagnon mobile de supervision et de pilotage (26 décembre 2026)

**Statut :** orientation post-V1 demandée par l'utilisateur, cadrage fonctionnel prospectif ; réalisation uniquement sur décision ultérieure. Aucun impact sur la qualification V1. Objectif : permettre de suivre et débloquer les projets depuis un téléphone sans devoir accéder au bureau Windows, tout en préservant l'autonomie du coordinateur et le contrat de confiance. Android est le premier candidat à étudier ; choix de plateforme, technologie et transport à confirmer par une étude de faisabilité, sans dépendance imposée à ce stade.

### Périmètre fonctionnel et ergonomie

Le PC demeure l'autorité opérationnelle et la source de vérité des projets, missions, permissions et résultats. Le mobile est facultatif, ne fait pas tourner les agents et ne reproduit pas l'ensemble de l'interface PC. Parcours prioritaires :

| Espace | Informations et actions |
|---|---|
| Accueil | PC connecté, dernière synchronisation, missions actives/en attente/bloquées, décisions requises et alertes importantes ; accès direct au projet concerné. |
| Projets et missions | Objectif, état réel, étape actuelle, agent, dernières preuves, historique synthétique, erreurs et rapports ; détails à la demande. Progression chiffrée uniquement si calculable à partir d'étapes connues ; pas de pourcentage ou délai inventé. |
| Instructions | Nouvelle demande ou précision en langage libre, liée au projet et soumise au cadrage et aux autorisations habituels ; accusé de réception distinct de l'exécution. |
| Décisions | Consulter la proposition exacte, ses conséquences, alternatives, coûts et risques ; approuver, refuser ou demander une précision. Pas d'approbation globale implicite. |
| Pilotage | Suspendre, reprendre, annuler ou modifier la priorité lorsque ces transitions sont supportées par le moteur ; expliquer les conséquences et demander confirmation si nécessaire. |
| Ressources | Quotas observables, disponibilité des agents, état PC et ressources utiles ; distinguer mesures, estimations et inconnues. |
| Notifications | Intervention nécessaire, incident bloquant, fin de mission selon préférences explicites ; regroupement et déduplication, lien vers le contexte, aucune donnée sensible sur écran verrouillé par défaut. |

Afficher en priorité ce qui nécessite une action, éviter le flux permanent de journaux et les notifications répétitives. Les actions non disponibles doivent être expliquées, jamais simulées. Les rapports et aperçus de livrables sont consultables dans des formats autorisés et bornés ; pas de navigateur de fichiers généraliste, de terminal distant, de bureau distant ni d'accès aux secrets. Pas de modification directe du code depuis le mobile exigée.

### Architecture et sécurité

- Réutiliser les services métier, journal, états et contrôles d'autorisation existants ; ajouter seulement une interface de communication étroite et versionnée si nécessaire. Aucun accès direct du téléphone à SQLite, aux fichiers arbitraires, aux CLI agents ou aux identifiants fournisseurs. Ne pas contourner MXC ni les protections du PC.
- Étudier d'abord une connexion locale authentifiée et chiffrée, puis l'accès hors domicile via réseau privé sécurisé/VPN ou relais chiffré de bout en bout selon faisabilité. Aucun port de contrôle exposé directement sur Internet, aucune redirection de port automatique, aucun compte cloud ou abonnement payant obligatoire. Les dépendances, métadonnées et coûts éventuels des solutions sont à comparer ; ne pas promettre l'accès distant avant essai réel.
- Association explicite depuis le PC, preuve de possession à durée limitée, identité cryptographique par appareil, stockage sécurisé des clés, révocation immédiate côté PC, expiration et renouvellement des sessions. Vérifier l'identité du PC et du mobile, même sur LAN ; chiffrement en transit et protection du cache local. Ne jamais journaliser de secret.
- Autorisations vérifiées côté PC pour chaque action et projet ; le mobile ne peut étendre ses propres droits, modifier l'isolation, activer un fournisseur, engager des dépenses ou autoriser une opération hors politique. Pour les décisions sensibles déjà autorisées à distance, réauthentification et confirmation contextualisée ; conserver les décisions exigeant présence locale si le risque le justifie.
- Commandes structurées et bornées, identifiant unique, protection anti-rejeu, expiration, version de l'état attendu et contrôle de concurrence. Une approbation obsolète ou une commande contradictoire est refusée et expliquée. Journaliser appareil, action, cible, décision, résultat et horodatage sans données inutiles. Limiter débit et taille des échanges.
- Aucun élargissement des droits du processus PC ni des agents pour servir le mobile. Désactivation du service et révocation des appareils possibles localement ; le PC doit continuer à fonctionner seul. Menaces à étudier : téléphone perdu, appareil non associé, réseau hostile, interception, rejeu, requête malformée, accès interprojet et déni de service.

### Continuité, hors ligne et notifications

Le PC doit être allumé, le service disponible et le réseau accessible ; veille, arrêt ou perte réseau sont affichés comme indisponibilité, avec date de dernière donnée reçue. Le mobile ne doit jamais présenter un état en cache comme actuel. Consultation hors ligne facultative et limitée aux données autorisées ; aucune décision sensible mise en file pour exécution silencieuse à la reconnexion. Après coupure, réconcilier l'état avec le PC et retrouver le résultat d'une commande déjà envoyée sans la rejouer. Les états reçu, accepté, exécuté, refusé et inconnu sont distincts. La perte du mobile ne suspend pas une mission autorisée.

Étudier séparément la livraison des notifications Android lorsque l'application est en arrière-plan ou fermée : les contraintes du système peuvent nécessiter un service push externe ou une autre stratégie. Ne pas promettre une livraison instantanée sans preuve. Si un service tiers est retenu, limiter les données transmises au strict nécessaire, obtenir l'accord et documenter confidentialité, coûts et fonctionnement dégradé. Aucune notification n'est une preuve de réception ni une autorisation d'exécution.

### Découpage proposé, à confirmer après audit

1. **Faisabilité :** auditer services, modèle d'état, autorisations, concurrence et interfaces existantes ; comparer client Android natif et autres approches pertinentes, transport LAN et distant, notifications, sécurité, effort et coûts. Prototype isolé sans données réelles sensibles.
2. **Supervision locale :** association, lecture seule, état de connexion, projets, missions et décisions en attente ; vérifier fraîcheur, révocation et absence de fuite.
3. **Pilotage local :** décisions et instructions, puis transitions de mission réellement supportées ; vérifier idempotence, concurrence PC/mobile, refus et journal.
4. **Accès distant sécurisé :** démontrer depuis un réseau extérieur (dont réseau mobile), coupures et reconnexion, sans exposition directe du service ; ajouter notifications selon solution validée.
5. **Qualification :** pilote réel sur projet secondaire, comparaison du temps d'intervention et des blocages évités, tests de sécurité et non-régression PC, installation/mise à jour et désactivation. Étendre uniquement si bénéfice démontré.

Ces étapes sont des sous-lots prospectifs, pas un chantier concurrent aux lots A–F. Rattacher l'audit et les preuves aux mécanismes existants ; confirmer la priorité après V1 et accord utilisateur. Une première version utile peut se limiter à supervision et décisions à distance, sans attendre toutes les fonctions.

### Critères de validation

- Sur une mission réelle, consulter l'état exact et résoudre une demande d'arbitrage depuis le téléphone hors domicile ; le PC reprend selon les règles existantes, avec preuve de décision et résultat.
- Rejeter appareil non associé/révoqué, accès à un autre projet non autorisé, commande expirée, rejeu, approbation périmée et requête hors périmètre ; aucune fuite de secrets ni contournement des protections.
- Une commande dupliquée ou une reconnexion ne provoque aucune double exécution ; une décision concurrente sur PC est traitée de manière cohérente. Redémarrage PC/mobile et perte réseau sans corruption ni perte de mission.
- Les états indisponibles, données anciennes, erreurs et notifications non livrées restent compréhensibles ; parcours réel simple sur téléphone, sans obligation de consulter les journaux techniques.
- Mesurer latence, consommation réseau/batterie, ressources PC, interventions et temps humain économisé ; fixer des seuils proportionnés après baseline, sans régression significative du PC ni appels IA inutiles pour rafraîchir l'interface.
- Vérifier le fonctionnement PC autonome lorsque le mobile est absent ou désactivé ; aucune dépense supplémentaire ni transmission non autorisée. Documenter les limites et preuves réelles, distinctes des simulations.

**Hors périmètre initial :** exécution des IA sur téléphone, contrôle général du PC, réveil à distance, hébergement cloud obligatoire, synchronisation intégrale des projets, multi-utilisateur complexe et application iOS dédiée. Ces éléments ne sont ni interdits à long terme ni présumés nécessaires ; ils demanderaient un besoin et un accord distincts.


## Santé du projet et optimisation du stockage (26 décembre 2026)

Conception validée par l'utilisateur : rubrique informative compacte dans Projet, sans nouvelle page. Structure donne accès aux détails des fichiers et documents, Qualité aux preuves et anomalies, Missions aux interventions autorisées. Lot préparatoire autorisé avant clôture V1 : audit et cadrage, diagnostic isolé en lecture seule si réalisable sans perturber la qualification. Intégration produit après qualification V1 ; aucun changement de ses critères.

### Accès unique au nettoyage — décision utilisateur du 26 décembre 2026

Retour d'usage rc16 : la carte « Nettoyer le projet » et le lien discret « Nettoyage local » en bas de Projet donnent l'impression de deux fonctions concurrentes. Après V1, réunir ces parcours derrière un seul accès visible « Nettoyer le projet », en réutilisant les mécanismes existants. Présenter le périmètre analysé, la nature des éléments (branches Git locales, caches, fichiers, etc.), leur justification, les risques, le gain net potentiel et les conséquences de chaque action. Donner accès au diagnostic, aux recommandations, à la quarantaine, à la restauration et à la suppression autorisée depuis ce parcours cohérent. Privilégier les opérations déterministes sans appel IA ; déléguer les interventions complexes aux missions existantes. Conserver toutes les protections et confirmations, sans suppression automatique. Vérifier en usage réel que l'utilisateur comprend la différence entre entretien Git et récupération d'espace, et trouve l'action sans aide. Principe transversal : une intention utilisateur, un point d'entrée clair ; ne pas multiplier les accès concurrents. Aucun changement de la rc17 ni des critères V1.

### Existant à réutiliser

Audit documentaire initial : ESPACE_PROJET.md décrit cleanup.py, local_state, inventaire et tailles, quarantaine/restauration, double validation, protection des fichiers récents/non enregistrés et des éléments d'usage inconnu ; fichiers suivis traités par mission sur branche. project_audit.py, audit_priority.py, audit_plan.py, audit_runner.py et audit_analysis.py sont référencés ; le raccordement complet reste à vérifier dans le code actuel. PLAN_COORDINATION.md décrit les sources et niveaux de preuve de Structure. UX_UI_V1.md impose synthèse et détails à la demande. Ces constats documentaires ne constituent pas une validation du code actuel. Auditer les implémentations, tests et parcours avant modification ; ne pas créer un second moteur de nettoyage, inventaire ou audit.

### Contrat fonctionnel

Synthèse par projet : état de structure, documentation, stockage, Git si applicable, qualité et preuves existantes ; date, périmètre, fraîcheur et limites de l'analyse. États explicites (conforme sur contrôles effectués, entretien conseillé, anomalie critique, non vérifié, partiel ou périmé), sans note globale arbitraire. Chaque constat renvoie à une preuve et une action existante pertinente. Aucun projet sans Git pénalisé pour cette absence.

Stockage : mesurer taille logique et occupation réelle lorsque disponible, distinguer dossier actif, Git, caches, builds, dépendances régénérables, sauvegardes, archives et fichiers volumineux. Identifier doublons par contenu vérifié, candidats obsolètes avec justification, références et usages connus ; absence de référence statique ne prouve pas l'inutilité. Ne pas suivre jonctions/liens hors périmètre, ni lire des secrets inutilement. Distinguer fichiers locaux et suivis, travail non commité, fichiers verrouillés, données uniques et preuves à conserver. Inventaire borné, annulation possible, erreurs et exclusions explicites.

Proposer séparément nettoyage, archivage, compression sans perte et entretien Git non destructif. Mesurer ou estimer les gains nets avec méthode et confiance, sans double comptage, en tenant compte de la destination d'archive, de la quarantaine sur le même disque, des coûts CPU/temps, de l'espace temporaire et de la restauration. Une compression peut être inutile ou défavorable ; ne jamais compresser automatiquement les sources actives ou réécrire l'historique Git. Aucune suppression, compression, migration ou modification de permissions sans autorisation applicable. Préserver les règles existantes de quarantaine, revalidation avant action, restauration et confirmation définitive ; vérifier intégrité, récupération et non-régression. Mesurer l'espace réellement libéré après opération.

Documentation : détecter documents modifiés depuis dernière analyse, liens cassés, contradictions vérifiables, écarts code/documentation ; distinguer suspicion et preuve. Réutiliser Structure et Qualité ; pas de réécriture automatique. Adapter contrôles au type de projet (logiciel, VBA, CAO, etc.) et à son ambition.

### Intégration et validation

1. Auditer code/tests et cartographier réutilisation/lacunes ; produire un diagnostic lecture seule sur copie du dépôt AI Coordinator, sans quota IA si possible.
2. Consolider les mesures déterministes et le rapport ; actualisation légère asynchrone et bornée sur changement significatif, diagnostic profond à la demande, cache invalidé et état périmé visible. Pas de balayage lourd à chaque affichage.
3. Intégrer la rubrique Projet après qualification V1, avec détails contextuels dans les espaces existants. Réutiliser les missions et le nettoyage sécurisé pour les actions ; aucune intervention automatique destructrice.
4. Valider sur copies contenant doublons, fichiers protégés, caches, liens externes, fichiers verrouillés, archives et documentation contradictoire ; vérifier gains sans double comptage, intégrité/restauration, absence de fuite et réactivité. Puis pilote réel autorisé et mesure avant/après.

Rattachement aux lots A/D et aux contrôles de rentabilité existants, sans nouveau moteur. Priorité à la fiabilité des constats et à l'utilité réelle plutôt qu'à la multiplication des indicateurs.

### Lot préparatoire réalisé, 26 décembre 2026

> **Validé par l'utilisateur le 26 décembre 2026, chantier suspendu** jusqu'à la qualification V1. Son raccordement est pressenti comme l'une des premières missions d'auto-amélioration d'AI Coordinator : réalisée par l'application elle-même, dans une branche dédiée, avec contrôle indépendant et accord avant intégration. Les étapes de raccordement ci-dessous en sont la base.

Étapes 1 et 2 faites, étape 3 préparée mais **non raccordée** : aucun écran n'importe ces fichiers, un test le vérifie. La rc14 installée, ses critères et le contrôle de Codex sont inchangés. Aucun appel à une IA, aucun nettoyage réel. Preuves : `~/.ai-coordinator/qualification/sante-20261226`.

**Ce qui existait, lu dans le code**

| Besoin | Mécanisme réutilisé | Ce qui manquait |
|---|---|---|
| Ce qui peut être nettoyé, protections, branches intégrées | `cleanup.py` : `scan`, `classify`, `measure`, quarantaine et fenêtre « Nettoyage local » | Place réelle sur le disque, projets sans Git, détail d'un gros dossier mélangé |
| Lecture sûre d'un dépôt venu d'ailleurs | `local_history.prefix` | Durée bornée et arrêt sur demande |
| Écarts entre documents, référentiel et code ; documents changés | `method.incoherences`, `CoordinationService._documents_changes`, affichés dans Structure | Liens et titres cassés, fichiers cités absents |
| Constats affichés dans Projet | Format des lignes de `workspace.foundations`, `DisclosureRow` | Date, périmètre, fraîcheur et niveau de confiance |
| Travail hors de l'écran | `TaskRunner` | — |
| Audit par lots avec IA | `audit_runner.py`, `audit_analysis.py` | Toujours sans usage dans l'application, non employés ici |

Aucun moteur n'existait pour les doublons, les fichiers sans usage, la compression, l'archivage et l'entretien de Git.

**Ce qui est fait.** `health.py` mesure et recoupe ; il n'écrit rien, et n'a aucune fonction d'action. `widgets/health_row.py` est la rubrique repliée ; ses liens mènent au nettoyage local et aux demandes préparées existantes. `qualification/apercu_sante.py` la montre dans la vraie page, à part. Une limite de temps ou un fichier verrouillé donne « partiel » ou « non vérifié », jamais « conforme » ; un gain non mesuré reste inconnu. Les fichiers au nom de secret ne sont jamais ouverts, les liens jamais suivis.

**Résultat sur AI Coordinator** : 354 Mo sur le disque, dont 5 Mo de fichiers du projet.

| Proposition | Gain | Confiance | Avis |
|---|---|---|---|
| Caches de Python et des tests | 6,0 Mo | **Prouvé** : égal à l'octet près sur une copie, restauration identique | Sans risque, gain faible |
| `build`, dossier de travail de la fabrication | 16,6 Mo | **Prouvé** : idem | Sans risque, se recrée |
| `dist/AI Coordinator`, programme assemblé | 121,8 Mo | Estimé : recréé par la fabrication | Protégé par `cleanup.py` à cause d'un certificat public, `cacert.pem`, pris pour un secret. À garder jusqu'à la clôture : il sert de référence à la rc14 |
| Cinq installateurs | 155,5 Mo | Nommés dans les documents | **À garder** : décision de l'utilisateur, retour arrière |
| Compression ou archivage des installateurs | 0 | Mesuré par échantillon : déjà compressés | Inutile. Les déplacer sur un autre disque libérerait 155,5 Mo ici |
| Regroupement de l'historique Git | 0 aujourd'hui, 12,5 Mo au mieux | **Prouvé** : 12,57 Mo annoncés, 12,52 obtenus sur une copie | Les objets sont partagés avec d'autres copies locales : regrouper maintenant prendrait 3,3 Mo de plus |
| Doublons | 0 en plus | Prouvé, contenu comparé | Seulement des copies de fabrication, déjà comptées |

Gain sans risque : **22,6 Mo, 6 %**. Rien ne presse. Les lignes ne s'additionnent pas toutes : seules les deux premières forment ce total. L'espace n'est rendu qu'après la suppression définitive, la quarantaine étant sur le même disque.

Constats sans gain :
- Documentation : 38 documents, aucun lien cassé ; 7 fichiers cités absents, dont 6 appartiennent à d'autres projets étudiés et 1 est un ancien test.
- Fichiers dont l'usage n'est pas démontré, simple suspicion : quatre documents d'interface anciens, une capture, deux logos écartés, `audit_runner.py`.
- Git : sain ; 6 branches locales déjà intégrées, 3 copies de travail d'autres outils.
- Une base d'essai égarée le 24 décembre dans un dossier nommé `-q`, 66 Ko, laissée en place.

**Fiabilité et ressources**

| Mesure | AI Coordinator, 4 900 fichiers | Projet jetable, 20 000 fichiers et 1,3 Go |
|---|---|---|
| Analyse rapide | 0,9 s | 1,2 s |
| Analyse complète | 2,6 à 3,8 s, jusqu'à 8 s la première fois | 10,6 s |
| Processeur, analyse complète | 1,1 à 1,4 s | 9,7 s |
| Mémoire, pointe | Non mesurée | 53 Mo, dont 34 au départ |
| Plus long retard de l'écran | 0,05 s | Non mesuré |
| Arrêt demandé | 0,02 à 0,05 s | Non mesuré |

Défauts trouvés en l'essayant, corrigés avant publication : une commande Git attendait une entrée et bloquait 120 s ; des gains non mesurés valaient zéro ; un projet avec 1,3 Go d'usage inconnu était dit conforme ; l'analyse rapide ne finissait pas à froid sur 20 000 fichiers. Tests : `test_health.py` et `tests/test_gui_health.py`, sur copies avec doublons, secrets, liens, fichier verrouillé, dépôt abîmé, conflit et projet sans Git. Suite complète sans MXC : 753 réussis, 1 ignoré, aucun échec.

**Limites.** « Jamais nommé » ne prouve pas l'inutilité. Fraîcheur : voir la consolidation ci-dessous. Contradictions de sens entre documents : hors de portée sans IA. Formats VBA et CAO : inventoriés, contenu non contrôlé. Autres projets réels : voir ci-dessous.

**Consolidation du même jour**

Chaque défaut a été reproduit sur le code publié (`b65cdef`), puis corrigé ; preuves au même endroit, `demontre-avant.txt` et `demontre-apres.txt`.

| Point demandé | Démontré avant | Après |
|---|---|---|
| Fichiers liés (un contenu, plusieurs noms) | 10 Mo réels comptés 20 ; un dossier contenant les deux noms annoncé sans gain | Compté une fois ; le gain n'existe que si tous les noms partent, et une seule fois |
| États | Analyse rapide dite « conforme » pour Stockage et Git sans doublons ni intégrité vérifiés, et ligne Fichiers absente ; un document verrouillé dit conforme ; une réponse trop lente de Git dite « anomalie critique » ; une analyse de 30 jours toujours « Conforme » ligne par ligne | « Conforme » exige tous les contrôles du sujet. Sinon « partiel » ou « non vérifié », avec ce qui manque écrit en clair. « Périmé » s'affiche sur chaque ligne, avec l'état relevé alors |
| Arrêt pendant un très gros fichier | 3,6 s sur deux fichiers de 3 Go : il fallait finir la lecture | Immédiat ; au plus 0,8 s sur les projets réels |
| Changements en profondeur | Fichier modifié ou ajouté en profondeur non vu ; un simple `git status` rendait le rapport périmé à tort | Deux niveaux : contrôle immédiat (3 à 5 ms), et relecture des noms, tailles et dates sans ouvrir un fichier (0,1 s ici, 1,3 à 2,2 s pour 73 500 fichiers), à lancer hors de l'écran. Aucune surveillance du disque |
| Constats déjà établis | Structure et tests non repris | Lignes Structure et Qualité lues dans `CoordinationService` (`workspace` et `checks`), sans nouvelle mesure ; un écart déjà vu dans Documentation est signalé comme tel |

*Copies jetables de FICSIT AI et de Skàli.* Les originaux n'ont été que lus : version, état de Git et dates de l'index identiques avant et après la copie. Les fichiers au nom de secret n'ont pas été copiés, ni les dossiers de clés et de sauvegardes de Skàli. Skàli est lisible aujourd'hui par le compte de l'utilisateur, contrairement à ce qui avait été relevé plus tôt.

| | FICSIT AI | Skàli |
|---|---|---|
| Taille | 73 492 fichiers, 10,4 Go | 20 033 fichiers, 7,7 Go |
| Analyse rapide | 8,4 s ; à froid et PC chargé, 10 s et incomplète, dite telle | 4,7 s |
| Analyse complète | 120 s, limite atteinte pendant les doublons, dite « partielle » | 38 à 87 s |
| Mémoire, pointe | 121 Mo | 65 Mo |
| Stockage | Rien d'utile sans risque (5,8 Mo) ; 1,9 Go d'usage inconnu ; trois environnements Python protégés, 6,8 Go | Rien sans risque ; 6,7 Go d'usage inconnu, dont 1,7 Go de copies identiques et 5,9 Go dans `app/build` |
| Documentation | 71 documents, aucun lien cassé | 44 documents, aucun lien cassé, 3 mentions à vérifier |
| Git | 27,5 Mo à gagner par regroupement | 76 fichiers modifiés non enregistrés ; gain d'un regroupement non mesuré (historique de 597 Mo, limite 500) |

Quatre défauts vus seulement sur ces projets, corrigés : un mot courant (« Installed », « kotlin ») suffisait à dire un dossier « nommé dans les documents » ; 155 fichiers de Skàli soupçonnés, 14 désormais, les langages utilisés par symboles (Kotlin, Java, C#, Go…) étant déclarés non jugés ; un regroupement non mesuré laissait Git « conforme » ; l'état de Git, rapide à lire, passait après ce qui épuise le temps.

Sur AI Coordinator, les gains sont identiques à l'octet près à ceux du tableau plus haut.

Suites complètes : 763 réussis, 1 ignoré sans MXC ; 761 réussis, 3 ignorés avec MXC, demandé pour l'essai seulement. Aucun échec. Ce lot n'utilise pas l'enceinte : ces suites prouvent l'absence de régression, pas une qualification de MXC.

**Limites restantes.** `app/build` de Skàli est très probablement recréable par Gradle, mais `cleanup.py` ne le reconnaît pas : il reste « usage inconnu », par prudence. Au-delà de quelques dizaines de milliers de fichiers, la recherche de doublons peut ne pas finir en 120 s. Une modification qui garderait la même taille et la même date échappe à la relecture. À l'arrêt, une lecture déjà commencée par `cleanup.py` s'achève seule en tâche de fond, 45 s au plus, sans rien écrire ni afficher.

**Raccordement, après la qualification V1 et sur accord**
1. `CoordinationService` : lancer `health.report`, garder le dernier rapport par projet.
2. Page Projet : placer la rubrique sous « Fondations du projet » et brancher ses liens sur les signaux existants.
3. En tâche de fond, au plus toutes les dix minutes, `stale(whole=True)` puis analyse rapide si le projet a changé ; analyse complète sur clic ; arrêt à la fermeture.
4. `cleanup.py` : ne plus prendre un certificat public pour un secret, et reconnaître les dossiers de fabrication de Gradle.
5. Essai de nettoyage sur un projet réel autorisé, mesures avant et après.

## Assistant personnel intelligent — vision JARVIS et amélioration continue (26 décembre 2026)

**Statut :** orientation prospective demandée par l'utilisateur. Étendre progressivement le studio de réalisation intelligent décrit plus haut, après qualification V1 et accord sur chaque périmètre de réalisation. JARVIS est ici une référence d'expérience utilisateur, non un nom de produit arrêté ni une promesse d'équivalence avec une IA fictive ou ChatGPT. Aucun fournisseur, modèle, architecture vocale, coût ou délai n'est validé. Ne pas interrompre la consolidation V1.

### Expérience cible

L'utilisateur expose librement une idée, un besoin, une difficulté ou une instruction, par texte ou oralement, sans devoir rédiger de prompt technique. L'assistant comprend, reformule lorsque cela aide, confronte la demande aux sources de vérité, distingue exigences, hypothèses et inconnues, puis pose les questions réellement utiles à la compréhension. Une question à la fois par défaut ; regrouper les arbitrages seulement si cela simplifie la réponse. Ne pas acquiescer systématiquement : signaler incohérences, alternatives, faisabilité, risques et limites. Ne pas inventer une intention ou une décision importante. Une demande simple peut recevoir une réponse directe sans ouvrir une mission.

- Conversation naturelle : continuité entre échanges, corrections et interruptions ; langage accessible, réponses synthétiques, détails sur demande ; distinguer discussion, proposition, autorisation et exécution.
- Voix fluide, agréable, intelligible et naturelle en français en priorité ; rythme, volume et voix configurables parmi les options réellement disponibles. Réponses courtes par défaut, lecture détaillée à la demande. Possibilité d'interrompre la parole, de corriger une transcription, de revenir au texte et de couper immédiatement le microphone ou la restitution. Ne pas exiger une imitation de voix particulière.
- Compréhension contextualisée : projet explicitement identifié, état réel et documents canoniques relus selon besoin, références aux décisions précédentes, vérification de leur fraîcheur. En cas d'ambiguïté interprojet, demander confirmation avant toute action.
- Assistance stratégique : étude de faisabilité proportionnée, organisation des idées, priorités, dépendances, alternatives, critères de validation ; l'utilisateur reste auteur de la vision et arbitre des décisions majeures.
- Pilotage opérationnel : créer une proposition de mission, consulter l'avancement et les preuves, transmettre une précision, demander un arbitrage, suspendre ou reprendre via les services autorisés. Aucune action implicite parce qu'une idée a été évoquée oralement.
- Assistance proactive : signaler uniquement un incident, une décision, un risque ou une opportunité utile et étayée ; regrouper les alertes, respecter les préférences et ne pas interrompre inutilement. Pas de surveillance générale du PC ni d'écoute permanente par défaut.

### Architecture à étudier, sans second orchestrateur

Privilégier une couche conversationnelle au-dessus d'AI Coordinator : entrée texte/voix, compréhension et dialogue, contexte pertinent, interface métier bornée, restitution texte/voix. Réutiliser cadrage, arbitrage IA, missions, autorisations, journal, référentiels, isolation et reprise existants. L'assistant ne dispose pas d'un terminal généraliste ni d'un accès direct aux secrets, fichiers arbitraires ou bases métier. Les opérations passent par les mêmes contrôles que l'interface actuelle. Le PC demeure la source de vérité opérationnelle ; le compagnon mobile pourra réutiliser cette interface, sans dupliquer le moteur.

Étudier reconnaissance et synthèse vocales locales ou distantes, conversation audio temps réel ou chaîne transcription–raisonnement–synthèse, qualité en français, latence, interruptions, bruit, confidentialité, fonctionnement hors ligne, matériel et consommation. Comparer les modèles disponibles sur des dialogues représentatifs plutôt que promettre une intelligence identique à celle d'un service particulier. Vérifier les droits et conditions d'utilisation des abonnements : un abonnement conversationnel ne garantit pas un accès API ou vocal automatisable. Aucun achat, compte, service distant, installation ou transfert audio implicite. Microphone activé explicitement ; état d'écoute visible ; pas de conservation audio brute par défaut. Une transcription incertaine portant sur une action sensible exige confirmation. Une voix reconnue n'est pas une preuve d'identité ni une autorisation. Prévoir un mode texte complet si la voix est indisponible.

### Mémoire et apprentissage utiles

Distinguer contexte conversationnel temporaire, préférences personnelles validées, référentiels canoniques des projets, historique des missions et connaissances génériques éprouvées. Relire les sources métier au lieu de créer une seconde vérité. Chaque apprentissage durable porte provenance, date, domaine, preuve, limites et possibilité de correction ou retrait. Une hypothèse, un échec, un avis IA ou un résultat simulé ne devient pas une règle validée. Ne pas réentraîner les modèles ni conserver indistinctement les conversations, secrets ou données professionnelles. Capitaliser entre projets uniquement sur les méthodes génériques compatibles et autorisées. Les préférences utilisateur restent modifiables ; aucune inférence sensible nécessaire à ce fonctionnement.

### Amélioration continue pendant les projets

Le développement de l'assistant et du coordinateur doit pouvoir progresser au fil des réalisations de l'utilisateur, sans attendre une campagne de refonte globale. Réutiliser les axes 1, 4, 5, 6 et 7 et les lots A–F. La boucle cible est :

1. Observer les missions réelles : temps humain, latence, appels, jetons, corrections, défauts, interruptions, qualité, décisions évitables, satisfaction et limites observables ; collecte locale minimale et bornée, sans appel IA systématique.
2. Identifier les causes et opportunités : distinguer incident isolé, défaut reproductible, friction ergonomique, manque de capacité, erreur de cadrage et problème fournisseur. Regrouper les constats et éviter les doublons.
3. Proposer une amélioration proportionnée : preuve initiale, bénéfice attendu, risque, effort, critères mesurables, dépendances et possibilité de retour arrière. Prioriser selon utilité réelle, non selon le nombre de fonctionnalités.
4. Expérimenter en arrière-plan sur une copie ou branche isolée d'AI Coordinator, uniquement dans un périmètre préautorisé et borné. Préférer tests déterministes et ressources locales ; appels IA seulement si nécessaires et autorisés.
5. Comparer avant/après sur cas équivalents, contrôle indépendant de la version finale lorsque requis, non-régression et validation réelle adaptée. Conserver aussi les résultats négatifs et abandonner une piste non rentable.
6. Soumettre une livraison synthétique avec preuves, limites, coût et action attendue. Intégration, installation et changement de politique uniquement selon autorisations explicites applicables ; sauvegarde, migration, retour arrière et vérification après installation.
7. Réutiliser les améliorations validées dans les missions suivantes et mesurer leur effet durable. Une modification non intégrée ne devient pas un acquis du référentiel.

**Concurrence et ressources :** les projets de l'utilisateur restent prioritaires. Réutiliser l'ordonnanceur, les réservations, quotas et mécanismes de reprise ; travaux d'amélioration à priorité inférieure, suspendables, bornés en temps, CPU, mémoire, disque et appels, sans monopoliser les modèles nécessaires aux missions. Éviter les analyses lourdes répétées, les boucles d'auto-amélioration et les copies non maîtrisées. Ne jamais modifier l'instance installée, les branches actives, les protections ou les permissions pendant une mission. Les améliorations préparées attendent une fenêtre de livraison sûre. Prévoir arrêt manuel, arrêt sur incident, quota ou dépassement de budget ; aucun travail en arrière-plan ne doit être présenté comme actif si le PC, le service ou l'agent est indisponible. Pas d'auto-autorisation, de dépense supplémentaire, de fusion ou d'installation silencieuse. Les améliorations des règles de sécurité et du mécanisme d'auto-amélioration lui-même exigent un contrôle externe approprié.

### Interpellation intelligente et autonomie graduée (26 décembre 2026)

Orientation confirmée par l'utilisateur : l'assistant détecte au fil des expériences les améliorations pertinentes, peut les préparer sans sollicitation systématique et, dans un périmètre explicitement préautorisé, réaliser certaines améliorations mineures. Cette orientation ne constitue pas encore une autorisation opérationnelle de modifier le logiciel. Elle précise la boucle d'amélioration continue ci-dessus et ne crée pas de moteur parallèle.

**Détection et sélection.** Exploiter les constats de missions, corrections récurrentes, mesures de performance, difficultés ergonomiques, retours utilisateur et écarts aux exigences. Distinguer une anomalie reproductible d'une préférence ou d'une opportunité hypothétique. Vérifier l'existant, la pertinence pour les usages réels, les dépendances, le coût de réalisation et de maintenance, les risques et le bénéfice net. Écarter les pistes sans valeur démontrable ou déjà traitées ; regrouper les propositions liées et conserver les refus afin de ne pas les représenter sans élément nouveau significatif. Une seule observation peut justifier une alerte de sécurité, mais pas une généralisation statistique.

| Niveau | Conditions | Comportement |
|---|---|---|
| Autonome, préautorisé | Périmètre précis, faible risque démontré, modification réversible, sans changement de contrat fonctionnel, d'autorisation, de données utilisateur ou de comportement sensible ; ressources et tests disponibles | Préparer, réaliser et tester sur copie ou branche isolée ; journaliser les preuves. Livrer dans le périmètre autorisé. L'intégration ou l'installation reste une autorisation distincte, jamais déduite de l'autorisation de développer. |
| Assisté | Bénéfice plausible mais changement fonctionnel, ergonomique, technique significatif, incertitude ou impact dépassant le périmètre autonome | Présenter une proposition compréhensible ; demander l'arbitrage nécessaire avant réalisation. Une expérimentation non destructive peut être préparée si déjà autorisée. |
| Protégé | Sécurité, confidentialité, droits, secrets, dépenses, données sensibles, opérations destructives, architecture structurante, changement du mécanisme d'auto-amélioration ou de ses contrôles | Autorisation explicite contextualisée, analyse de risque et contrôle indépendant approprié ; aucune délégation implicite ni auto-autorisation. |

La taille d'un diff ne détermine pas le risque. Une modification de deux lignes peut être protégée. En cas de doute, classer au niveau supérieur. Exemples candidats au niveau autonome : correction d'une coquille documentaire non normative, ajout d'un test de régression déterministe, optimisation interne sans changement observable démontrée par tests et mesures. Ces exemples ne valent pas autorisation générale ; une modification de test ne peut affaiblir les critères, masquer un échec ni changer les preuves historiques.

**Autorisations permanentes encadrées.** Réutiliser le système d'autorisations existant, avec politique explicite par projet et catégorie d'action, chemins ou composants autorisés, exclusions, budget de temps, ressources, appels et dépenses, durée de validité, conditions d'arrêt et preuves requises. Distinguer observation, expérimentation, écriture sur branche, publication distante, intégration et installation. Par défaut, aucune nouvelle permission. L'utilisateur peut consulter, modifier, suspendre ou révoquer ces droits ; une révocation arrête les nouveaux travaux et met en sécurité le travail partiel sans effacement silencieux. Revalider les droits avant chaque action et avant livraison, y compris après reprise. Une autorisation expirée, ambiguë ou devenue inadaptée au risque impose une nouvelle décision. Aucun accès aux projets tiers, changement de protections, fusion de branche stable ou déploiement silencieux. Même une évolution mineure ne modifie pas l'instance installée pendant une mission. Les règles de qualification et de contrôle ne peuvent être assouplies par le mécanisme qu'elles encadrent.

**Interpellation utile et naturelle.** Présenter les opportunités au moment pertinent : fin de mission, disponibilité de l'utilisateur, regroupement périodique choisi, ou immédiatement si incident bloquant ou risque significatif. Respecter les préférences de notification, le mode silencieux et les priorités des projets. Pas de notification pour chaque observation ou correction mineure ; proposer un bilan synthétique des améliorations autonomes et de leurs preuves. Dédupliquer, différer les propositions non urgentes, ne pas relancer un refus sans fait nouveau. La restitution visuelle et, si disponible et autorisée, vocale doit être concise, naturelle et compréhensible sans connaissance technique.

Chaque proposition indique en priorité :
- le constat concret et son origine, avec preuve accessible ;
- ce qui changerait et pourquoi, en langage courant ;
- le bénéfice attendu pour l'utilisateur (qualité, temps, confort, quotas, fiabilité), distingué du bénéfice effectivement mesuré ;
- les risques, limites, coût et impact sur les projets en cours, ainsi que l'alternative de ne rien changer ;
- la recommandation, le niveau d'autonomie, l'action attendue et les options pertinentes : accepter, refuser, différer ou demander des précisions.

Une réponse orale ambiguë, une simple discussion ou une absence de réponse ne vaut pas accord. Pour les actions sensibles, présenter la cible et les conséquences exactes, puis appliquer les confirmations existantes. Les détails techniques, comparatifs et preuves restent accessibles à la demande. Une proposition préparée et testée peut présenter ses résultats avant/après, sans prétendre qu'elle est déjà intégrée.

**Validation spécifique.** Tester sur copies : amélioration mineure autorisée réalisée sans question inutile ; modification mineure en taille mais sensible correctement bloquée ; autorisation expirée ou révoquée ; dépassement de budget ; proposition rejetée non répétée ; opportunité devenue obsolète ; interruption et reprise sans double action ; deux projets concurrents sans contamination ; refus d'une approbation orale ambiguë ; échec d'une expérimentation sans effet sur la version installée. Mesurer pertinence des propositions, sollicitations évitables, temps humain, bénéfices réels, faux positifs, consommation et régressions. Objectif impératif : zéro action hors autorisation. Rattacher les essais aux lots A–F et jalons J3/J4 existants ; aucune réalisation avant clôture V1 et accord de périmètre.

### Progression incrémentale proposée

| Étape | Livrable utile | Condition de passage |
|---|---|---|
| J0 — Faisabilité | Audit de l'existant, dialogue et interfaces disponibles, options vocales, coûts et risques | Prototype borné et choix utilisateur ; aucune échéance promise |
| J1 — Conversation | Dialogue texte et voix, questions pertinentes, interruption, restitution naturelle | Essais réels en français, ambiguïtés correctement résolues, aucune action involontaire |
| J2 — Pilotage | Conversation contextualisée et délégation aux missions existantes | Projet correct, autorisations respectées, états et résultats vérifiables, reprise et mode texte |
| J3 — Capitalisation | Préférences et méthodes validées, observation des missions, propositions d'amélioration | Provenance, fraîcheur, retrait, séparation des projets et gain mesuré |
| J4 — Amélioration continue | Missions d'auto-amélioration isolées pendant les projets, priorisation et livraison contrôlée | Deux travaux concurrents sans interférence, amélioration démontrée, arrêt et retour arrière |
| J5 — Assistance étendue | Proactivité proportionnée, continuité multiprojet et mobile selon besoins réels | Pilotes autorisés, confidentialité, coût et fiabilité démontrés |

Ces étapes sont des jalons de capacité, pas un second plan de développement obligatoire. Les rattacher aux lots A–F et au compagnon mobile existants ; les observations et la capitalisation peuvent commencer dès les premières missions post-V1, sans attendre la voix. Développer en petits lots utiles, testables et réversibles, paralléliser uniquement les travaux indépendants. L'intégration de Santé du projet peut constituer un premier pilote d'auto-amélioration déjà cadré, sous réserve d'audit et d'accord.

### Validation et limites

Établir une baseline avant chaque pilote : compréhension de demandes libres et ambiguës, pertinence et nombre de questions, erreurs d'interprétation, actions non autorisées (objectif zéro), fidélité aux sources, temps humain, qualité des livrables, latence vocale et d'interruption, intelligibilité perçue par l'utilisateur, consommation et impact sur les missions concurrentes. Fixer les seuils de confort et de performance après mesure, sans inventer de gains. Tester bruit, transcription erronée, changement de projet, refus, interruption, perte réseau, quota, redémarrage, données périmées, injection d'instructions et tentative d'action hors droits. Vérifier qu'une amélioration en arrière-plan n'altère ni la mission principale ni les données, et que son échec n'empêche pas l'utilisation normale. Distinguer simulation, intégration et usage réel. L'objectif est un assistant de plus en plus pertinent et fiable au fil des usages, non une autonomie illimitée ni une promesse d'apprentissage instantané.

## Validation adaptative et optimisation des suites de tests (26 décembre 2026)

Orientation confirmée par l'utilisateur, post-V1, rattachée aux axes 1, 2, 5 et aux lots A/B/D/F. Objectif : réduire le temps humain, la durée et les ressources de validation sans dégrader la détection des défauts. Auditer d'abord les mécanismes existants de sélection, exécution, cache et télémétrie ; aucun moteur parallèle ni changement des critères V1.

**Expérience initiale rapportée lors de la rc16 :** sur le PC utilisateur (24 cœurs, 32 fils selon Claude), deux suites de 812 essais lancées ensemble avec 14 groupes ont saturé le processeur à 97 %. Deux essais de durée ont échoué sous charge puis réussi isolément dans les deux modes MXC. Claude rapporte que huit groupes sont plus rapides que quatorze sur cette charge. Conserver ces constats comme observations contextualisées, non comme optimum universel ; mesures détaillées et reproductibilité à vérifier dans les rapports de qualification. Ne pas effacer les échecs initiaux ni modifier les seuils pour les faire réussir.

**P0 depuis le 27 décembre 2026**, décision de l'utilisateur ; reste après la V1. Décisions attendues à chaque relance : [programme d'excellence](EXCELLENCE_POST_V1.md#cas-directeur--pytest-interrompu-puis-relancé-à-limite-inchangée). Point de départ mesuré sur la mission `f06d7114` : 81 min de tests sur 1 h 50, trois versions du travail, quatre passages complets, dont un inutile de 20 min (D67). La dernière correction touchait deux règles : 19 fichiers voisins lancés, puis la suite entière, environ 10 min. L'écran ne disait ni pourquoi ni combien de temps.

### Sélection proportionnée
Analyser le diff réel, les contrats touchés, dépendances directes et indirectes, configuration, données, outils et risques. Réutiliser les liens tests/composants existants ; les heuristiques historiques ou statiques ne constituent pas une preuve de couverture exhaustive. Documenter les tests retenus, écartés et les raisons. Documentation non normative : contrôles documentaires pertinents ; correction locale à faible risque : tests ciblés et voisins ; évolution fonctionnelle : module, dépendances et intégration ; architecture, sécurité, migration, changement transversal ou impact inconnu : élargissement conservateur, suite complète et modes applicables. Un petit diff n'implique pas un faible risque. Les jalons de livraison exigent les contrôles complets prévus par le contrat du projet. En cas d'échec, couverture incertaine ou changement inattendu, élargir les contrôles. Aucun test obligatoire supprimé, aucun échec masqué, aucun critère abaissé.

### Exécution et réutilisation
Mesurer temps total, débit, charge CPU, mémoire, disque, concurrence, durée par groupe et erreurs. Calibrer le parallélisme sur des essais comparables et la charge disponible ; réserver les ressources des missions prioritaires, éviter deux suites lourdes concurrentes si cela réduit le débit, limiter et suspendre les tâches secondaires. Les essais sensibles au temps ou à l'isolation peuvent nécessiter une exécution exclusive. Distinguer saturation, blocage réel et défaut produit par preuves ; un rejeu favorable ne supprime pas un échec initial. Réutiliser un résultat uniquement si sa provenance, version, entrées, dépendances pertinentes, environnement, mode MXC, outils et critères restent valides ; invalider conservativement en cas de doute. Ne pas assimiler un résultat réutilisé à une nouvelle exécution. Éviter les compilations et tests redondants, préserver les preuves et vérifier que le livrable final correspond à la version contrôlée.

### Progression et preuve
1. Après V1 et accord, auditer l'existant et établir une baseline sur missions représentatives.
2. Corriger les redondances démontrées et calibrer les ressources, sans nouvelle infrastructure inutile.
3. Consolider la sélection des tests et l'invalidation des résultats ; comparer en mode observation les sélections proposées aux suites complètes avant de réduire effectivement les contrôles.
4. Tester sur défauts connus, changements transversaux, dépendances indirectes, cache périmé, concurrence et deux modes MXC lorsque pertinents. Comparer couverture des défauts, faux échecs, temps humain, durée, ressources et appels IA ; toute omission d'un défaut attendu impose correction ou retour à une stratégie conservatrice.
5. Capitaliser les stratégies validées par projet, type de modification, environnement et charge ; réévaluer lorsque ces conditions changent. Aucun gain annoncé sans mesure, aucun apprentissage sur un seul résultat présenté comme règle générale.

Rattacher les propositions d'amélioration aux règles d'autonomie graduée et d'interpellation intelligente. Les protections, tests obligatoires et seuils de qualification ne sont jamais modifiables par apprentissage autonome. Aucun développement ni nouvelle suite de qualification déclenchés par cette documentation.

## Exploitation intelligente de Git, 27 décembre 2026
Demande de l'utilisateur, rattachée à l'optimisation existante (axes 1 et 2, lots A, B, D et F). **Après la V1, aucun développement avant.** But : aller plus vite à plusieurs IA sans perdre la stabilité, la traçabilité ni les accords.

**Audit du code, 27 décembre 2026**

| Sujet | Déjà en place, à réutiliser | Limite |
|---|---|---|
| Isolation | Copie privée et branche par mission ; le projet n'est modifié qu'à l'intégration, sur accord | Même parcours pour une retouche d'une ligne et pour un gros chantier |
| Travaux parallèles | Les étapes sans dépendance ni fichier commun s'écrivent ensemble, chacune dans sa copie ; deux à la fois, trois si le forfait et les durées le permettent (`levels`, `pace`) | Dans une même mission seulement. Fichiers comparés par nom ; une étape sans liste de fichiers attend seule |
| Conflits | Entre étapes : l'étape est refaite à la suite. Avec le projet : réunion sur une copie, tests rejoués, puis nouvelle version (`reconcile`) | Découverts à la réunion, pas prévus avant. Rien ne signale que deux missions ouvertes visent les mêmes fichiers |
| Relecture croisée | Contrôle par une autre IA quand il y en a une ; contrôle final obligatoire | Profondeur peu liée au risque réel du changement |
| Demande de fusion | Une par mission, sur accord, branche de la mission seule, jamais de force | Les avis et vérifications laissés sur GitHub ne sont pas relus |
| Tests | Tests voisins d'abord ; un résultat n'est repris que pour la même version | Rejoués après chaque réunion, même sans fichier commun |

**Premier gain mesuré**, mission `050995b0` (PC Optimizer, six étapes) : 71 min 30 de réalisation cumulée faites en 53 min, soit 18 min gagnées, environ 26 %. La préparation du plan a pris 9 min 38. Aucun conflit. **Frein constaté** : trois essais de Codex se sont arrêtés sans rien écrire, faute de pouvoir lire les fichiers du projet, et Claude a repris le travail. Cause à établir avant d'augmenter le parallélisme.

**Stratégie attendue, choisie par l'application et expliquée en une phrase**

| Mission | Parcours |
|---|---|
| Petite, réversible, bien testée | Une étape, tests touchés, contrôle léger, livraison. Pas de demande de fusion sauf souhait |
| Courante | Branche de mission, tests touchés puis suite utile, contrôle habituel |
| Grande, parties indépendantes | Étapes ou missions parallèles, fichiers réservés à l'avance, réunion dans l'ordre des dépendances, une seule suite complète à la fin |
| Sensible ou structurante | Branche isolée, contrôle par une IA qui n'a rien écrit, demande de fusion si le projet est sur GitHub, intégration après accord explicite |

« Livraison directe » veut dire un parcours plus court, jamais une écriture sans copie, sans test ou sans accord.

**À réaliser, dans cet ordre**
1. Mesurer temps d'attente, conflits, tests rejoués et relais, avec la télémétrie existante.
2. Établir et corriger la cause des arrêts de Codex ci-dessus.
3. Prévoir les conflits : comparer les fichiers des missions ouvertes avant de lancer, puis essayer la réunion sur une copie sans attendre la fin.
4. Lancer ensemble des missions indépendantes d'un même projet, dans la limite du PC et des forfaits.
5. Ne rejouer que les tests touchés par la réunion ; suite complète une fois, sur la version finale.
6. Relire les avis et vérifications d'une demande de fusion et proposer la correction ; rien n'est envoyé ni fusionné sans accord.

**Réussi si**, sur au moins trois missions à parties indépendantes comparées à la même demande faite à la suite : durée réduite d'au moins 25 % ; qualité égale au contrôle caché ; pas plus d'appels d'IA que 10 % en plus ; aucun test nécessaire omis ; chaque changement rattaché à sa mission et à son IA. Sur une petite mission : aucune étape ajoutée. **Refusé si** : travail perdu ou écrasé, envoi de force, fusion ou écriture sur une branche stable sans accord. Seuils proposés, à confirmer après la première mesure.

## Ordre proposé après V1
Priorités de l'utilisateur, critères mesurables et répartition : [ROADMAP](archives/ROADMAP_JUSQU_AU_2027-01-01.md#trois-priorités-après-la-qualification-v1). Le lot C passe en premier en cas de concurrence.

A. Observer les missions réelles et auditer les capacités existantes ; établir baseline et critères.
B. Consolider télémétrie minimale, rentabilité et apprentissage (1, 5).
C. Étendre référentiel et arbitrage IA (7), avec l'[indépendance vis-à-vis des fournisseurs](#indépendance-vis-à-vis-des-fournisseurs).
D. Consolider analyse d'impact, arbitrage technique et garde-fous de dérive (2, 3, 4).
E. Capitalisation interprojets (6).
F. Pilotes comparatifs, validation des gains et non-régression.
Ordre à confirmer après audit ; chaque lot indépendant et testable, aucune duplication. Interface : intégrer les informations utiles dans Agents IA, Structure et Missions existants, détails à la demande ; aucun écran supplémentaire par défaut.

## Conditions de livraison
V1 validée avant lancement ; accord utilisateur sur périmètre et critères mesurables après baseline. Préserver zéro frais additionnels sans accord, économie de quotas, isolation, confidentialité, contrôle humain des décisions majeures, preuves de réussite et arrêt borné. Tests hors jeu puis validation réelle des pilotes ; FICSIT AI ne doit jamais être modifié sans autorisation. Documenter résultats, limites et décisions. Publier sur branche de travail autorisée ; pas de fusion main sans validation. Ce document est une feuille de route post-V1, pas une preuve d'implémentation.

## Enrichissement en huit dimensions
Audit du 24 décembre 2026 sur `4f906e8`. Les huit dimensions sont une lecture des sept axes ci-dessus et des lots A à F, pas un second plan. Rien ici ne change les critères de la [grille](VALIDATION_V1.md#qualification-finale-du-produit) ni l'ordre de la [feuille de route](ROADMAP.md).

**Méthode.** Modules et liens entre eux relevés dans le code, consignes et décisions du moteur lues, données réelles de l'application en lecture seule, essais sur copies. **Limite majeure :** l'application n'a qu'une vraie mission enregistrée (5 appels, une seule IA). Aucun apprentissage ne peut être réglé ni prouvé sur cette base. Les gains sans mesure sont marqués « à mesurer ».

### État par dimension
| Dimension | Déjà en place | Sous-exploité | Manque ou limite |
|---|---|---|---|
| Cognitive (axes 2, 3 ; F1, F2, F9) | Lecture bornée et datée, exigences suivies ligne à ligne, contradictions relevées, reprise sans relire (`framing`, `exigences`, `method`) | Fait le 24/12 : référentiel limité pour le plan et le contrôle | Compréhension prouvée sur un seul projet complexe |
| Stratégique (axe 3 ; F5) | Options et recommandation, priorités et dépendances, rythme selon forfait et durées (`decisions`, `method`, `pace`) | Durées observées : utiles à partir de trois étapes, rarement réunies | Coût d'une option jamais comparé au coût réel des précédentes |
| Anticipative (axes 2, 4 ; UX2, Q4) | Travail sensible confié au meilleur niveau, tests voisins d'abord, reprise espacée (`SENSITIVE`, `_related`, `next_try`) | Fichiers modifiés hors du plan : enregistrés, mais dits seulement dans le rapport final | Impact d'un changement non annoncé avant de coder ; tests voisins reconnus en Python seulement |
| Collaborative (F6) | Relais avec travail commencé, second avis, contrôle par une autre IA, étapes en parallèle | Second avis : à la demande seulement, son effet n'est pas mesuré | Chaîne à deux IA avancées non prouvée ; aucune discussion directe, sans besoin démontré |
| Adaptative (axes 1, 7 ; F3, F8) | Choix par compétence, disponibilité, échecs répétés et vitesse ; niveau relevé après un refus | Fait le 24/12 : réussite et vitesse comparées par nature de travail, écrire ou lire | Technologie non distinguée ; dix résultats gardés par modèle et par nature |
| Cumulative (axes 1, 6 ; F9) | Réserves des missions passées transmises au cadrage, demandes et preuves gardées | Fait le 24/12 : causes des corrections gardées et comptées ; pas encore réutilisées | Aucune réutilisation entre projets, volontairement |
| Qualitative (F7, Q8) | Tests avant et après, défauts prouvés seulement, deux corrections, rapport confronté aux faits | — | Contrôle indépendant réel en attente du 26/12 |
| Opérationnelle (axe 5 ; F4, Q1 à Q10) | Regroupement d'étapes, quotas, reprises, télémétrie, comparaison entre versions | Comparaison entre versions : trop peu de missions pour conclure | Temps humain non mesuré ; 2,1 fois le temps d'un usage direct |

Skills : le dépôt en contient un, réservé au développement d'AI Coordinator. Les missions n'en reçoivent pas ; leurs protocoles sont dans les consignes du moteur. Raccorder des Skills par projet relève de F10 et du lot C, seulement si un essai montre un gain. Code sans usage : `audit_runner` et `audit_analysis` ne sont appelés par aucun écran ; à raccorder au lot D ou à retirer, au choix de l'utilisateur.

### Synergies retenues
Elles relient des faits déjà enregistrés, sans nouvel appel IA.
1. **Plan → contrôle :** les fichiers non prévus sont signalés à l'IA qui contrôle. **Fait** le 24/12 : fait déjà enregistré, écart de périmètre déjà exigé (`test_the_reviewer_is_told_of_files_the_plan_did_not_foresee`). Gain sur la qualité à mesurer.
2. **Contrôle → choix de l'IA :** le taux de réussite par nature de travail départage deux IA de même niveau (axe 1). **Fait** le 24/12, sans effet tant que l'historique est insuffisant.
3. **Corrections → cadrage :** causes désormais gardées ; la réutilisation reste à décider : une cause de défaut vue plusieurs fois dans un projet devient une vérification proposée (axes 1 et 4).
4. **Télémétrie → stratégie :** les coûts réels d'étapes comparables accompagnent les options proposées (axes 3 et 5).

### Asservissement adaptatif multicritère — cadrage du 28 décembre 2026

Orientation validée par l'utilisateur : consolider les lots A à F, sans moteur, écran ni chantier parallèle. Cadrage documentaire uniquement ; réalisation après qualification V1 et arbitrages existants. Ne pas interrompre D66 ou Validation intelligente P0.

**Constats de lecture du code.** Dans `orchestrator.py`, `_deliver_all` borne les corrections à deux, `_correct` relève le niveau et peut changer d'agent, `_past` transmet les contrôles antérieurs, `stalled` compare notamment les descriptions et le nombre de constats bloquants. Dans le chemin examiné, la détection de stagnation intervient après la boucle, non avant chaque nouvelle correction. Dans `agents.py`, `record`, `observed` et `refute` exploitent un historique borné à dix résultats par clé lecture/écriture. Réutiliser ces mécanismes, la télémétrie et les synergies ci-dessus ; confirmer leur couverture exacte avant réalisation. Les rapports des missions 004, 005 et 006 constituent des cas pilotes à récupérer et confronter aux preuves locales ; leurs causes ne sont pas toutes établies par cet audit.

**Contrat de régulation.** Trois échelles : pendant une mission (correction), entre missions (prévention), entre versions (évolution). Comparer à chaque cycle les exigences satisfaites/non satisfaites/non vérifiées, les défauts résolus/persistants/nouveaux et leur gravité, les preuves, les différences de code, le temps, les appels et les ressources observables. Ne jamais agréger de façon à masquer un blocage. Les autorisations, la confidentialité, la sécurité, l'intégrité et l'absence de frais non autorisés sont des contraintes impératives, non des variables optimisables.

- Avant une nouvelle correction, évaluer la convergence et la pertinence de la stratégie. En cas de stagnation, identifier la cause commune à partir des preuves, distinguer défaut de code, cadrage, contrôle, environnement, disponibilité et compétence. Une similarité textuelle seule ne prouve pas une cause. Privilégier les identifiants de tests, contrats, composants et preuves ; demander une analyse IA seulement si nécessaire.
- Si progrès vérifié, poursuivre dans les limites autorisées ; si conformité démontrée, terminer. Si stagnation, changer réellement d'approche : diagnostic, découpage, test discriminant, correction de cause commune ou autre agent/modèle adapté. Si régression, isoler et restaurer le dernier état sûr lorsque pertinent, sans perdre les travaux indépendants. Si aucune approche raisonnable, suspendre avec cause et prochaine action. Conserver les bornes existantes tant qu'une modification n'est pas validée ; ne pas relancer indéfiniment par reprises successives.
- Capitaliser dans les mécanismes existants : symptôme, cause hypothétique ou confirmée, contexte et version, preuves, stratégies tentées et résultats, solution validée, portée, confiance et conditions d'invalidation. Dédupliquer, borner, retirer les enseignements obsolètes. Exploiter les enseignements pertinents au cadrage, à l'exécution et au contrôle ; pas de transfert de données confidentielles entre projets.
- Adapter la sélection des IA, l'effort de réflexion, le contexte, les tests et le rythme selon la tâche et les résultats comparables. Distinguer quota épuisé et incompétence ; basculer vers une ressource autorisée suffisante, privilégier les opérations locales. Ne pas inventer les coûts, quotas ou gains inconnus.
- Stabilité : éviter les oscillations, ne pas généraliser un incident isolé, pondérer selon confiance et fraîcheur, conserver les acquis, versionner les adaptations et permettre le retour arrière. Automatiser seulement les ajustements sûrs, autorisés et réversibles ; soumettre les changements structurels ou sensibles à arbitrage. Aucune auto-modification non autorisée du code ou des protections.

**Rattachement unique aux lots existants :** A mesure et convergence ; B causes, apprentissage et prévention ; C arbitrage des IA et ressources ; D impact, stagnation proactive et dérives ; E enseignements génériques transférables ; F essais comparatifs et stabilité. Validation intelligente P0 reste propriétaire de la sélection des tests ; D66 conserve ses exigences propres. Aucun doublon.

**Validation.** Rejouer les cas connus avec contrôles indépendants lorsque possibles : même défaut persistant, symptômes différents d'une cause commune, nouvelle régression, mission similaire, quota épuisé, adaptation nuisible, mission déjà conforme, preuve manquante et interdiction financière. Vérifier respectivement changement de stratégie sans répétition aveugle, diagnostic étayé, restauration sûre, réutilisation pertinente, relais sans perte, retour arrière, absence de correction superflue, absence de faux succès et zéro contournement. Distinguer tests simulés, intégration et missions réelles. Comparer à périmètre, difficulté et qualité comparables, avec références avant/après, médianes et dispersion, échantillons et limites explicites. Réutiliser les pilotes A/F et les critères déjà établis ; ne pas multiplier les bancs.

Cibles exploratoires proposées, non garanties et à recalibrer après mesure initiale : corrections par mission −30 %, réapparition d'anomalies −50 %, jetons −30 %, durée −25 %, interventions humaines −50 %. Mesurer les taux sur dénominateurs explicites et ne pas optimiser un indicateur au détriment des autres ou de la couverture. Aucun gain déclaré sans preuve ; aucune baisse des critères de qualité. Prioriser les améliorations selon valeur, risque, effort et preuves. Le cadrage est établi ; audit exhaustif, mesures initiales et réalisation restent ouverts.

#### Cas pilotes : missions 004, 005 et 006 (27-28 décembre 2026)

Relevés pour alimenter les lots existants ; aucun développement engagé. Portée : ce projet, à la version 1.1.0 installée.

**Faits confirmés**

| Lot | Fait | Preuve |
|---|---|---|
| A | Les trois missions ont utilisé leurs deux corrections et fini en attente de décision (37, 27 et 91 minutes d'activité). | Historique des missions. |
| A | 004 : la lecture par règles lexicales n'a pas convergé (39 contrôles sur 45, deux régressions). La demande de correction, qui exigeait toute tournure sans liste ni IA, a aggravé la boucle. | Contrôle indépendant ; texte de la demande. |
| A, D | `stalled()` n'est appelé qu'après la boucle de corrections et compare des textes (ressemblance de plus de 80 %). | Lecture de `orchestrator.py`. |
| C | Codex a rendu trois étapes d'écriture sans rien modifier (005 : une ; 006 : deux), en répondant qu'il ne pouvait pas lire sans terminal. Le relais a abouti. | Événements de mission. |
| C | La consigne commune dit « Tu n'as ni terminal ni accès réseau », alors que Codex ne lit les fichiers que par des commandes : ses étapes réussies en ont lancé sous la même enceinte. | `COMMON` dans `orchestrator.py` ; actions des étapes. |
| C | 006 : Claude puis Codex à quota épuisé ; reprise automatique à la remise à disposition, sans perte. Une observation. | Événements de mission. |
| F | Des contrôles indépendants ont signalé de faux écarts : nom interne, projet sans essai, appel que l'application ne fait pas. | Diagnostic des contrôles de D66 B et de P0. |

**Hypothèses, à vérifier avant d'agir**

| Lot | Hypothèse | Confiance | Infirmée si |
|---|---|---|---|
| C | La phrase « ni terminal » cause les trois échecs de Codex : il l'applique parfois à la lecture. | **Cause établie le 28/12** ([diagnostic](#codex-sans-lecture)). | Un essai à consigne précisée échoue de la même façon. |
| B | Les défauts tardifs viennent d'un cadrage qui ne liste pas les cas « information absente, illisible ou ancienne » (deux cas : 005, 006). | Faible. | Non confirmée sur d'autres missions. |
| C, D | Les 83 échecs « déjà présents » de 006 viennent de Git, qui ne démarre pas dans l'enceinte. | Moyenne. | Les mêmes essais échouent hors enceinte. |

**Pistes rattachées :** A, évaluer la convergence avant chaque correction, sur les essais et fichiers touchés ; B, proposer au cadrage les cas « absent, illisible, ancien » ; C, dire à Codex que la lecture par commande est permise, et surveiller le volume transmis lors d'un relais (jusqu'à 230 000 caractères) ; D, distinguer panne d'environnement et échec d'essai ; F, contrôler un comportement visible sur un cas réaliste. Aucun gain mesuré.

### Décomposition dynamique des missions — consolidation du 28 décembre 2026

Demande de l'utilisateur : poursuivre le maximum de travaux même sans Claude ni Codex, et n'isoler que les blocages réellement insurmontables. Rattachement à l'asservissement adaptatif ci-dessus et à l'[indépendance vis-à-vis des fournisseurs](#indépendance-vis-à-vis-des-fournisseurs), lots existants, **sans nouveau moteur**. Prolonge « poursuivre les lots indépendants » du [programme d'excellence](EXCELLENCE_POST_V1.md). Documentation seule.

#### Audit de l'existant (lecture du code, sans essai)

| Capacité | En place | Écart |
|---|---|---|
| Planification | Une étape par lot ; aucun appel quand le cadrage décrit déjà les étapes | Le plan n'est jamais revu en cours de mission |
| Regroupement (`batches`) | Petites étapes de même niveau jointes, taille selon forfait et durées | Regroupe, ne fractionne jamais |
| Parallélisme (`levels`, `_parallel`) | 1 à 3 étapes sans fichier commun, espaces séparés, fusion ordonnée, conflit refait à la suite | Une étape prête attend la fin de tout le palier |
| Relais (`orchestrator.py`) | Autre IA de niveau suffisant, travail commencé transmis, reprise automatique au retour d'une IA | Niveau fixe par étape ; sans candidat, **toute la mission** est suspendue |
| Blocage | Étapes réussies conservées | Les étapes suivantes indépendantes ne sont pas tentées |
| Contrôles locaux | Essais choisis, Ruff, compilation, sans IA | Moment du contrôle de chaque sous-étape à préciser avant réalisation |
| Acquis | Chaque étape réussie est enregistrée ; travail interrompu gardé | À préserver tel quel |

#### Cible, par ordre de valeur

1. **Isoler** : une étape bloquée ne suspend que ce qui dépend d'elle ; les autres avancent. Sans appel d'IA supplémentaire.
2. **Replanifier les seules tâches restantes**, sur fait constaté : aucune IA capable, échecs répétés, quota épuisé, réponse trop longue. Même périmètre, mêmes décisions validées, contrôles jamais abaissés, changement affiché.
3. **Fractionner selon les compétences démontrées** : par fichiers ou interfaces, niveau calculé pour chaque morceau. Un travail sensible garde son exigence. Sans planificateur compétent : découpage mécanique si les fichiers sont connus, sinon isolement.
4. **Assembler et vérifier** : fusion existante, essais touchés, puis critères du lot d'origine. Des morceaux réussis ne prouvent pas le lot.
5. **Protéger les acquis** : étape acceptée jamais refaite ; une replanification par blocage et un seul niveau de découpage, puis suspension avec cause et prochaine action.

**Insurmontable** seulement si aucune IA autorisée et démontrée ne peut prendre aucun morceau, ou si la suite exige un accord, une dépense ou la levée d'une protection.

#### Autres leviers sous-exploités, gains non mesurés

| Levier | Apport | Point d'attention |
|---|---|---|
| Modification proposée en texte par une IA en lecture seule (Ollama, Antigravity), appliquée et vérifiée par l'application | Des IA capables d'écrire au-delà d'OpenCode | Mêmes fichiers protégés, mêmes contrôles ; Antigravity reste hors enceinte |
| Lancer une étape dès que ses dépendances sont prêtes | Moins d'attente | Fusion toujours ordonnée |
| Dire avant le lancement quelles étapes n'auront aucune IA | Blocage connu d'avance, sans appel | Estimation, jamais une promesse |
| N'envoyer aux petits modèles que les extraits utiles, comme au cadrage | Tâches à leur portée, moins de jetons | Ne jamais couper les règles du projet |
| Étendre la qualification des IA gratuites à l'écriture | Plus de candidats | Seulement sur travaux vérifiés par essais, pas sur simple réponse |
| Autres modèles gratuits, liste lue une fois, résultats de contrôles réutilisés | Déjà cadrés dans ce document et la validation adaptative | Aucun doublon |

#### Essais progressifs, sans frais

| Palier | Essai | Réussite |
|---|---|---|
| 0, IA simulées | Quota épuisé et étape hors niveau injectés | Aucune étape acceptée perdue ; toutes les étapes indépendantes tentées ; aucun appel payant sous « gratuit exclusivement » |
| 1, projet jetable, OpenCode gratuit seul | Trois étapes dont une hors de portée | Deux livrées sur la branche, une isolée avec cause et action |
| 2, fractionnement | Une étape à plusieurs fichiers refusée puis divisée | Critères du lot d'origine et contrôle caché réussis |
| 3, vrai projet, Claude et Codex désactivés | Une fonction courante | Livrée, ou blocage limité à la partie réellement hors de portée |

Mesures, avec une référence prise avant : part des étapes acceptées sans Claude ni Codex ; étapes acceptées refaites (cible 0) ; blocages dont la cause et l'action sont dites (cible 100 %) ; défauts graves livrés au contrôle caché (cible 0) ; appels, jetons, durée et interventions par étape acceptée.

**Limites.** Découper ne rend pas un modèle compétent. Les quotas gratuits bornent le volume. Sans second contrôleur, le résultat reste annoncé non contrôlé de façon indépendante.

#### Trois capacités d'autonomie, rattachements validés par l'utilisateur

| Capacité | Rattachement | Réutilise | Critères | Protections |
|---|---|---|---|---|
| Arrêt à un seuil de quota choisi | Lot C | quota lu, `SPEND_SPARINGLY`, `pace`, suspension et reprise | Au seuil, plus d'appel à cette IA ; relais ou attente ; travail conservé | Quota inconnu dit inconnu ; aucun dépassement payant |
| File de missions et départ différé | Gestion multiprojet (lots A, C, D) | minuteur de reprise, réservations, isolation | Missions confirmées d'avance ; départ visible et annulable ; rien de perdu ni doublé | Aucune mission créée ou confirmée seule |
| Enchaîner sur un résultat non intégré | Exploitation intelligente de Git (lots A, B, D, F) | branche livrée, adoption, réconciliation | Chaîne choisie et affichée ; la suite n'est jamais intégrée seule | Intégration sur accord, dans l'ordre |

Ordre suggéré : quota, file, enchaînement.

### Essais isolés du 24 décembre, sans IA
**Annoncer l'impact d'un changement.** Pour chaque fichier modifié dans l'historique, retrouver les autres fichiers du même commit.

| Méthode | AI Coordinator : retrouvés / justes | FICSIT AI, copie : retrouvés / justes |
|---|---|---|
| Fichiers qui citent son nom | 30 % / 27 % | 36 % / 20 % |
| Fichiers souvent modifiés avec lui | 38 % / 28 % | 21 % / 50 % |
| Les deux réunis | 52 % / 26 % | 45 % / 29 % |

233 et 163 cas, 50 à 75 ms par recherche. **Conclusion :** trop imprécis pour bloquer ou élargir seul une mission. Un commit réunit aussi des fichiers sans lien, ce qui abaisse les deux chiffres. Utilisable au mieux comme indication courte donnée à l'IA qui code ; son utilité reste à prouver avant de l'ajouter.

**Poids des consignes** de la mission réelle : règles 700 à 2 200 caractères, cadrage 10 900, référentiel 22 400, différence 54 600 pour un plafond de 60 000. Le référentiel est la première piste d'économie. Le tri existe déjà (`method._concernes` : règles d'abord, puis éléments liés à la demande, omissions dites), mais sa limite de 45 000 caractères ne se déclenche pas ici. Sur le référentiel actuel de FICSIT AI, 198 éléments dont 54 règles :

| Limite | Texte transmis | Règles gardées |
|---|---|---|
| 45 000 (actuelle) | 31 700 caractères | 54 sur 54 |
| 20 000 | 17 300, soit 46 % de moins | 54 sur 54 |
| 15 000 | 12 900 | 52 sur 54 |

20 000 est donc le plancher à essayer pour ce projet. Risque : manquer une contradiction avec un chantier non transmis. **Comparé et adopté le 24/12 :** voir [Réalisations](#réalisations-du-24-décembre).

### Cibles, gains et validation
| Cible | Gain attendu | Complexité | Risque | Critère objectif |
|---|---|---|---|---|
| Référentiel limité au nécessaire | **Mesuré :** 36 % de jetons lus en moins sur FICSIT AI | Faible | Contradiction manquée avec un chantier non transmis | **Atteint sur un jeu de 16 faits ;** à confirmer en mission réelle |
| Choix selon la réussite par type de travail (en place) | À mesurer | Faible | Conclure sur trop peu de cas | Seuil actuel de dix résultats, à remplacer par un poids progressif ([exigences](#exigences-de-lutilisateur-pour-le-lot-ia-27-décembre-2026)) ; choix expliqué ; retour arrière |
| Causes de défauts réutilisées au cadrage | Moins de corrections, à mesurer | Moyenne | Règle fausse qui s'installe | Baisse des corrections sur dix missions comparables ; chaque règle citée et retirable |
| Coût réel à côté des options | Décision plus rapide, à mesurer | Faible | Fausse précision | Fourchette affichée seulement avec cinq étapes comparables |
| Impact annoncé avant de coder | À mesurer ; essai ci-dessus décevant | Moyenne | Bruit, périmètre élargi | Deux défauts évités sur un jeu connu, sans fichier modifié en trop |
| Méthodes réutilisées entre projets | À mesurer | Élevée | Fuite entre projets | Deux projets, aucune donnée de l'un dans les consignes de l'autre |

Écartés pour l'instant, faute de bénéfice démontré : discussion directe entre IA, débat systématique à plusieurs, base vectorielle, entraînement, écran supplémentaire.

### Progression par lots
| Lot existant | Contenu précisé | Dépend de | État |
|---|---|---|---|
| A Observer | Vingt vraies missions environ, sur au moins deux projets, avec temps humain noté | Clôture de la V1 | Audit fait ; données à réunir |
| B Rentabilité et apprentissage | Référentiel limité, choix selon la réussite, causes de défauts | A | Mécanismes en place le 24/12 ; effets à mesurer avec A ; réutilisation des causes soumise à accord |
| C Arbitrage des IA | Résultats par type de travail ; Skills si utiles | B, deux IA avancées réelles | Cadré, accord attendu |
| D Impact et dérives | Nouvel essai d'impact avec IA ; sort de `audit_runner` | A | Synergie 1 faite ; le reste attend |
| E Entre projets | Méthodes génériques seulement | B, C | Cadré, accord attendu |
| F Pilotes comparatifs | Mêmes demandes en usage direct et avec AI Coordinator | B à E | Protocole de R6 à réutiliser |

**Première vérification après la qualification V1** (utilisateur, 27 décembre 2026), dans les lots A à C, sans dépense ni nouveau moteur : confronter au code et aux missions réelles les huit exigences ci-dessous. Ne retenir que ce qui manque ou sert trop peu.

| Exigence | Règle écrite | À confronter |
|---|---|---|
| Sélection des IA | [COORDINATION](COORDINATION.md#sélection-et-repli) | Choix faits en missions réelles |
| Raisonnement | Même section, complétée le 27 décembre | Effort fixe par modèle : le varier selon le risque et les résultats |
| Quotas | Même section, seuils de 80 et 90 % | Consommation prévue contre consommation réelle |
| Coûts | [CAHIER_DES_CHARGES](CAHIER_DES_CHARGES.md), « Économie » | Aucun crédit utilisé, mission par mission |
| Ressources gratuites | COORDINATION, ordre de choix ; F4 | Usage réel d'OpenCode et d'Ollama, sans doute faible |
| Performances | QF10 ; axe 5 | Durée et temps humain, objectifs non atteints à ce jour |
| Basculement | COORDINATION, « Principe fondamental » et « Bascule » | Relais réussis et réponses inutilisables |
| Opérations locales d'abord | F4 ; PILOTAGE_INTELLIGENT | Appels évitables par un calcul local |

### Réalisations du 24 décembre
Demandées par l'utilisateur dans le périmètre existant : trois mécanismes consolidés, aucun module ni stockage ajouté.

**1. Contexte.** Deux défauts trouvés dans le tri existant. Il séparait un élément de ceux dont il dépend : à 20 000 caractères, 5 dépendances directes sur 10 et 53 parents sur 91 seulement étaient gardés. Les missions l'appelaient aussi sans la demande, donc le tri ne pouvait pas en tenir compte. Corrigés : chaque élément part avec ses parents et dépendances (10 sur 10, 91 sur 91), et une mission reçoit 20 000 caractères au plus. Le cadrage garde 45 000, car il doit voir les chantiers existants.

| Contrôle de 16 faits par Claude Opus, deux passages chacun | Référentiel entier | Référentiel limité |
|---|---|---|
| Contradictions trouvées | 12 sur 12, deux fois | 12 sur 12, deux fois |
| Fausses alertes sur 4 faits conformes | 0 | 0 |
| Jetons lus, premier passage | 22 494 | 14 429, soit 36 % de moins |
| Jetons écrits, premier passage | 301 | 304 |

Les 54 règles (vision, exigences, architecture, qualité, livraison) sont toutes gardées. **Limites :** un seul projet, faits courts et faciles à lire, écrits par la même IA que celle qui a développé ; 117 chantiers sans lien avec la demande ne sont plus transmis, ce qui est dit dans la consigne. Le deuxième passage entier a demandé deux tours, d'où 45 028 jetons lus : il n'est pas compté dans le gain.

**2. Choix de l'IA.** Défaut trouvé : la vitesse mélangeait lecture et écriture, et désignait la mauvaise IA dans un cas reproduit. Corrigé. La réussite départage maintenant deux IA de même niveau, à partir de dix résultats chacune dans la même nature de travail et d'un écart de 50 points. Elle passe après le choix de l'utilisateur, avant la gratuité et la vitesse, et la raison est affichée. Le coût en jetons est mesuré mais ne décide de rien : aucune donnée comparable entre IA. **État réel :** au plus deux résultats par modèle, donc aucun effet aujourd'hui.

**3. Expériences.** Défaut trouvé : le second contrôle remplaçait le premier, et la cause d'une correction était perdue. Elle est gardée avec l'étape de correction. `telemetrie.experience` résume `missions.db` : aboutis, refus, durée et jetons par type d'étape, niveau et modèle ; causes des corrections ; corrections éprouvées, c'est-à-dire suivies d'un contrôle favorable et d'une livraison. Des nombres seulement, marqués non concluants sous dix appels. **État réel :** une mission, aucune correction.

**4. Anticipation.** Essais sur l'historique, sans IA.

| Essai | AI Coordinator | FICSIT AI, copie |
|---|---|---|
| Fichiers qui importent le fichier modifié : retrouvés / justes | 29 % / 26 % | 44 % / 27 % |
| Tests qui l'importent, pour trouver les tests à changer | 42 % / 44 % | 49 % / 22 % |
| Corrections tombées dans les 5 fichiers les plus modifiés récemment | 52 % | 39 % |
| … dans les 5 plus gros fichiers | 50 % | 21 % |
| … dans 5 fichiers au hasard | 26 % | 4 % |

**Conclusion :** rien n'est intégré. Les liens d'import ne font pas mieux que le nom ou l'historique. L'activité récente désigne mieux que le hasard, mais à peine mieux que la taille sur un des deux projets, et rien ne montre encore qu'elle éviterait un défaut.

**Trois pistes écartées après mesure réelle, le 24/12 (Claude Opus, 0 €).**

| Piste | Mesure | Décision |
|---|---|---|
| Envoyer la différence en texte plutôt qu'en JSON | 29 811 jetons au lieu de 30 412, soit 2 % | Écartée : gain trop faible |
| Dire au contrôleur de ne pas rouvrir les fichiers déjà reçus | Médiane de 29 942 jetons au lieu de 29 755, trois passages chacun | Écartée : aucun gain |
| Corriger les tests cassés avant le premier contrôle | Trois défauts dont un seul vu par les tests, un passage par ordre : 6 appels et 217 845 jetons au lieu de 5 et 149 796 ; livré et contrôle caché réussi dans les deux cas | Écartée : le contrôle regroupe les corrections. Rentable seulement si moins de 40 % environ des travaux aux tests cassés ont un autre défaut, ce que rien ne montre |

Ces six relectures réelles portaient sur la branche à trois défauts graves du banc : les trois ont été trouvés à chaque fois. Le coût restant vient surtout du nombre d'appels et d'échanges, environ 4 000 jetons fixes à chacun ; raccourcir encore les consignes n'est plus la bonne piste.

**Suite conseillée :** réunir de vraies missions (lot A). C'est la seule façon de mesurer ces effets.

## Asservissement continu supervisé — exigence du 28 décembre 2026

Consolidation du mécanisme adaptatif existant, rattachée à G3 et aux acquis G1/G2, sans nouveau moteur ni interruption de la mission G3 en cours. La fin d'une mission ne prouve pas l'atteinte de son objectif. Maintenir une convergence vers les objectifs autorisés, mesurée sur preuves, à trois échelles : correction intra-mission, progression du projet, amélioration du coordinateur lui-même. Une mission nouvelle, une intégration ou une publication restent soumises aux autorisations existantes.

- Observer les événements significatifs (résultat, intégration, changement de référentiel, échec, quota, nouvelle preuve) via les mécanismes locaux existants. Pas de scrutation IA permanente ni d'appel sans information nouvelle utile.
- Comparer l'état prouvé à la cible et aux critères d'acceptation ; distinguer inconnue, écart réel, réserve non bloquante et objectif atteint. Rattacher chaque écart à un identifiant stable, une cause étayée, une preuve, un responsable ou lot existant ; dédupliquer avec les travaux en cours et déjà intégrés.
- Choisir une action proportionnée à la valeur, au risque, à la criticité, aux dépendances, au coût marginal et aux ressources autorisées. Préférer calculs locaux, preuves réutilisables et travaux indépendants ; ne pas relancer une stratégie inefficace sans hypothèse nouvelle.
- Rechercher aussi les opportunités, sans incident préalable, et les suivre à part des écarts : une amélioration possible ne rend rien non conforme ([exigences I1–I10](EXCELLENCE_POST_V1.md#9-intelligence-proactive-critique-créative-et-innovante--décision-de-lutilisateur-du-28-décembre-2026)).
- Superviser les boucles elles-mêmes : détecter stagnation, oscillation, corrections contradictoires, régressions, saturation, dérive du périmètre, erreurs corrélées des agents, mesures biaisées, données périmées, conflits et répétitions. Appliquer temporisation, seuils de déclenchement distincts si utiles, arrêt local ou changement de stratégie justifié ; ne pas bloquer les autres travaux indépendants.
- Contrôler les améliorations sur les critères initiaux, avec comparaison avant/après et contrôle indépendant proportionné au risque. Ne pas faire d'un avis IA une preuve d'exécution. En cas d'incertitude, conserver l'état connu et expliciter la limite. Réviser ou retirer les apprentissages infirmés.
- Arrêter la boucle active lorsque la cible est prouvée, que le gain marginal ne justifie plus l'effort, ou qu'une contrainte réelle interdit la poursuite ; conserver la surveillance locale et réactiver sur un événement pertinent. Aucun assouplissement automatique des exigences, permissions, quotas ou protections. Les modifications de la régulation elle-même sont versionnées, réversibles et soumises aux arbitrages existants.
- Présenter à l'utilisateur une synthèse simple : objectif, état prouvé, écart restant, action effective, raison d'une attente ou d'un arrêt. Détails et historique en diagnostic ; intervention humaine uniquement lorsque nécessaire.

Qualification à rattacher aux scénarios et métriques existants, sans nouvelle campagne artificielle systématique : zéro action dupliquée sur un événement rejoué ; zéro appel IA sans changement pertinent dans le scénario stable ; zéro dépassement des autorisations ; aucune régression masquée ; convergence mesurée par critères satisfaits, récurrence des défauts, corrections, durée, jetons et interventions par résultat accepté. Comparer à des missions réelles comparables, documenter les limites des échantillons. Les seuils de stabilité et de rentabilité doivent être justifiés par les mesures, non imposés arbitrairement. État : exigence validée, réalisation et efficacité non attestées par cette inscription.

#### Cas pilote : mission 009, G2 (`b594affa`, 28 décembre 2026)

Relevés pour les lots existants, sans nouveau mécanisme. Preuve : enregistrements de la mission, code livré, fonctions rejouées sur une copie des données.

| Écart | Cause établie | État |
|---|---|---|
| Trois fichiers de tests modifiés jamais exécutés | Une commande personnelle limitée à `test_decision.py` remplaçait toute sélection | **Corrigé** : la commande reste telle quelle, les tests du changement s’y ajoutent et c’est dit. Rejoué sur G2 : les fichiers oubliés sont retrouvés |
| Choix automatique de 37 fichiers sur 42 pour le périmètre de G3 | Un module central atteint presque tout par imports indirects | **Corrigé** : 14 fichiers directement liés, limite déjà en usage ; suite entière gardée aux jalons et changements critiques, tests écartés annoncés |
| 20 échecs « déjà présents » dans `test_decision.py`, recomparés à chaque tour | L’enceinte : le même code passe hors enceinte (1280 réussis). Dans les cas déjà lus, Git ne peut pas y lancer son interpréteur ([validation V1](VALIDATION_V1.md)) | Moteur : garder la comparaison à l’origine pour tous les tours d’une mission |
| Corrections presque aussi coûteuses que la réalisation (4,5 M jetons lus contre 5,0 M) | Deux tours, chacun relisant le contexte ; une même demande revenue | Moteur : transmettre à la correction les constats et fichiers visés seulement |
| Approuvée avec deux critères « non vérifiés » | L’accord du contrôleur n’est pas distingué d’une preuve d’exécution | Structure l’affiche déjà « à vérifier » ; moteur : exécuter le contrôle manquant avant une correction ou l’accord |
| G2 réalisé sans G1, même affichage réécrit deux fois | Départ de `developpement` alors qu’un lot fini attendait sur sa branche | Base réunie ; moteur : signaler au cadrage une branche locale en avance sur les mêmes fichiers |
| Durée restante « Inconnue » en début de mission | Durées de tests trop dispersées, toutes portées confondues (rapport 7) | Moteur : comparer à portée de tests égale |
| Étape courante confiée à Opus | Trois refus successifs de Sonnet au contrôle | Observation unique, aucune règle tirée |

#### Cas pilote : mission 010, G3 (`5e6474f4`, 28 décembre 2026, relevé en cours de mission)

Faits lus dans les enregistrements, sans test relancé. Trois vérifications, dont la commande de quatre fichiers finit chaque fois sur 66 échecs et 6 erreurs.

- **Aucune régression relevée** aux deux passages terminés : les 72 tests échouent aussi sur la version d’origine, dans la même enceinte. Cause générale déjà établie en V1, non relue pour chacun des 72.
- **La boucle ne pouvait pas se fermer sur ce point.** Constats bloquants : 3, puis 1. Le dernier exige que les essais historiques réussissent, ce que l’enceinte interdit. Une correction payante (0,8 M jetons lus) a été demandée alors que ce seul critère bloquait ; les autres constats étaient mineurs.
- **Répétition :** la comparaison à l’origine, version inchangée, est refaite à chaque passage : environ 6 min 30 sur 14, soit 13 min évitables sur trois passages.
- **Commande sans effet :** `test_telemetrie.py test_reliability.py` s’arrête dès la collecte (module `ai_coordinator` introuvable selon l’ordre des fichiers) et n’exécute aucun test, à chaque passage.

| Situation à reconnaître | Traitement attendu, dans l’existant | Lot |
|---|---|---|
| Mêmes échecs déjà attribués à l’origine, même version de départ | Réutiliser la comparaison du passage précédent ; ne comparer que les échecs nouveaux (`_tell_apart`) | A, F |
| Seul critère bloquant impossible à prouver dans l’enceinte, aucun nouvel échec | Ne pas payer de correction : le dire non vérifiable ici, garder la réserve, demander la preuve hors enceinte (`_review`, `_deliver_all`) | A, D |
| Commande arrêtée à la collecte, sur l’origine aussi | Dire « aucun test exécuté », ne pas la relancer aux passages suivants | D, F |

Garde-fous : jamais pour un échec nouveau, instable ou absent de la comparaison ; une réserve n’est jamais présentée comme une réussite. Qualification : rejouer cette mission et G2 avec leurs enregistrements ; mêmes verdicts sur les vraies régressions.

**Réalisé sur la branche `lot/asservissement-verifications`, non installé.** Tout est dans `orchestrator.py`, sans mécanisme parallèle.

- `nature` classe chaque vérification : réussie, défaut du code, environnement, antérieur, non exécuté, à établir. Elle est donnée au contrôleur.
- La comparaison à l’origine est réutilisée si version, commande, interpréteur, paquets, Git, Windows et application sont identiques (`_setting`). Un nouvel échec est toujours relancé seul ; une origine non exécutée n’est jamais gardée comme preuve.
- Une commande de simples fichiers entièrement contenue dans une autre n’est pas lancée à part ; le journal le dit.
- Un critère de réussite de tests existants, refusé à cause d’un test nommé que l’enceinte bloque, n’entraîne plus de correction. Il reste une réserve qui **empêche la livraison automatique**. Un échec nouveau, instable, inexpliqué ou antérieur pour une autre raison garde le refus.
- Limite : une commande arrêtée au chargement est relancée après une correction, qui a pu la réparer (environ 2 s) ; seule sa comparaison est réutilisée.

Preuves : essais ciblés avec IA simulées, et règle rejouée sur les 22 missions enregistrées : un seul critère levé, celui de G3. Gain **calculé** sur les durées de G3, non mesuré en mission réelle : comparaisons des passages 2 et 3, environ 13 min 30 ; la seconde correction et tout ce qui la suit n’auraient pas eu lieu.

**Issue des deux critères refusés de la mission 010.** Essais historiques : les quatre fichiers concernés réussissent hors enceinte sur la version réunie (262 sur 262). Affichage dans Structure : refus fondé, un enseignement ancien n’avait pas de commande de retrait ; corrigé localement, sans nouvel appel IA de mission, avec trois défauts de lecture de `telemetrie.py` (paramètre contenant une liste, constats mal formés, version absente). Limite gardée : deux applications ouvertes ensemble pourraient perdre un retrait simultané.

#### Suite de G3 : demande prête à soumettre

À lancer par l’utilisateur depuis la version réunie, en trois missions courtes enchaînées, plutôt qu’une longue. Commande de tests : choix automatique. Chaque lot réutilise `telemetrie.lessons`, `experience`, `nature` et le journal existants ; aucun nouveau moteur.

1. **Écarts suivis et convergence (lot E, asservissement supervisé).** Donner à chaque écart un identifiant stable (constat, critère, test), sa cause, sa preuve et son état. Signaler stagnation, oscillation (un point corrigé qui revient) et corrections contradictoires. *Critères :* un événement rejoué ne crée aucun doublon ; situation stable, aucun appel IA ; les missions 009 et 010 rejouées retrouvent leurs causes ; Structure montre objectif, état prouvé, écart restant et raison d’un arrêt.
2. **Choix des IA appris des résultats (lot C).** Montrer, par type de travail, ce que les résultats acceptés disent de chaque IA, et l’employer entre IA de compétence suffisante. *Critères :* aucun changement sous l’effectif minimal ; raison dite ; aucune IA exclue par ce seul relevé ; aucune dépense nouvelle. *Arbitrage rendu le 28/12 par l’utilisateur :* dès le premier résultat, la réussite départage seulement des IA de compétence et de coût équivalents, avec un poids faible qui grandit ; quelques résultats n’écartent jamais une IA et ne la font pas monter de niveau. Les deux règles validées de `test_selection.py` restent.
3. **Enseignements transférables (lot E).** Proposer, d’un projet à l’autre, seulement des enseignements généraux, sans nom de fichier, de projet ni contenu. *Critères :* rien n’est transféré sans accord explicite ; retrait effectif partout ; un enseignement infirmé est retiré.

Complément du 28/12, à joindre au lot 2 : le registre distingue les opportunités des écarts et suit leurs états ([du constat à l'acquis](EXCELLENCE_POST_V1.md#du-constat-à-lacquis)). *Critères :* aucun doublon au rejeu ; aucune livraison bloquée par une opportunité ; une piste écartée ne revient pas sans fait nouveau.

Hors périmètre : modification autonome du moteur, envoi externe, assouplissement d’un critère, d’un quota ou d’une protection.

**Écart d’autonomie constaté, G1-CHAIN-01 (rattaché à G1, file et enchaînement).** Preuve : lecture du code de la 1.3.0rc3. Une demande donne un cadrage, puis une mission à plusieurs étapes ; ce qui dépasse est écrit comme « suite » dans le référentiel, sans devenir une mission. La file n’enchaîne que des missions déjà confirmées une à une. *Cible :* un accord unique sur un objectif global couvre ses missions successives ; l’application cadre et lance la suivante depuis les lignes « suite », dans ce périmètre, et s’arrête à toute nouveauté qui demande un arbitrage. *Critères :* aucune mission hors du périmètre accordé ; arrêt sur dépense, protection, intégration ou critère refusé ; reprise après fermeture ; aucun cadrage payé deux fois. *Réalisé le 1er janvier 2027, en simulation* (`tests/test_enchainement.py`) ; essai réel : [démonstration](DEMONSTRATION_AUTONOMIE.md).

**Premier essai réel de la file, 28/12 à 17 h 29.** L’objectif « G3-TRACE-01 puis lot 2 » a été cadré par Codex pendant la mission 012 (`a372bd93`, G3-RECON-01). Il a donné la mission 013 (`aab34d61`), en file derrière elle ; le lot 2 reste une « suite » à cadrer. Démarrage automatique : à constater. Deux écarts relevés :
- *Restitution (G3/G4) :* la mission en file affiche « Intervention requise : À démarrer » et propose « Reprendre », alors qu’elle attend la précédente et que rien n’est demandé. Attendu : « Démarre seule après la mission 012 ». Cause : `coordination.py`, action « À démarrer » pour toute mission en file.
- *Vérifications (G1) :* le choix automatique du Python du projet ne vérifie pas que ses modules nécessaires sont présents ; ici, `.venv` n’a pas PySide6. Un chemin explicite compense. Attendu : l’application retient un Python qui peut réellement exécuter les essais, ou dit ce qui manque.

**Mission 012 (`a372bd93`, G3-RECON-01), 28/12.** Construite en 1 h 07, arrêtée après deux corrections : un même point revenait. Le contrôle signalait à raison une résolution annoncée à tort. Repris par le superviseur sur une branche isolée, sans tour IA de plus dans l’application :
- un critère qui demande d’ajouter un test, ou qui parle de « mot de passe », n’est plus levé par une commande réussie ;
- un contrôle dont la version d’origine est perdue ne prouve rien ;
- une étape inachevée apparaît dans les écarts de Structure, et sa fin est vue sans attendre un autre changement ;
- la lecture de Git ne va jamais chercher d’objet à distance.

*Preuves.* Développé et simulé : suite complète hors enceinte, 1439 réussis, 2 ignorés, 0 échec. Réel, sur une copie des données : le travail de la mission 010 est reconnu dans le projet ; environ 2 s à la première lecture, 0,04 s ensuite. Non installé.

*Limites suivies.* La mission 010 garde 108 écarts à l’affichage : ses preuves obtenues hors de l’application ne sont pas encore importées (G3-EXT-01). Un travail repris sous d’autres commits reste « non vérifiable » si sa version d’origine n’existe que dans la copie privée.

Trois écarts d’autonomie révélés :
- *Régression invisible dans l’enceinte (G3) :* `test_a_mission_that_improves_is_not_called_stuck` échouait à cause du travail, mais il était déjà bloqué par l’enceinte avant la mission ; l’application l’a donc dit antérieur. Attendu : un essai bloqué avant et après est « non prouvé », puis vérifié hors enceinte par l’application avant toute livraison. Tant que cela manque, le superviseur le fait.
- *File bloquée (G1) :* une mission arrêtée dont le travail est intégré hors de l’application n’est pas close quand sa reprise automatique est active, ce qui est le cas par défaut (`settle`). La suivante attend sans fin. Constaté en réel à 18 h 55 : même close à la main (« Arrêter »), elle ne libère pas la file, car `resume_due` n’accepte que l’état « livrée » alors que le moteur accepte aussi une mission close ; la 013 a été lancée par « Reprendre » à 18 h 59. Attendu : clôture sur preuve de présence, puis départ de la suivante. Une mission arrêtée sans que son travail soit dans le projet ne doit pas libérer la file d’elle-même.
- *Codex sans lecture (G1) :* deux tentatives sur la 012, une sur la 011, sont revenues sans rien produire, faute de pouvoir lire les fichiers sans terminal. Coût : environ 4 min et un report sur Claude. **Cause établie et corrigée**, voir ci-dessous.

<a id="codex-sans-lecture"></a>
**Codex sans lecture : cause racine et correction (P0, G1/G3), 28/12.** Cette piste était notée depuis l’analyse des missions 004 à 006 sans avoir été corrigée ; elle a donc coûté encore.

*Constats réels* (journaux de l’application, lecture seule) :
- Sur 40 développements ou corrections confiés à Codex, 18 ont été refusés sans modification, soit 20 min 37. Dans 16 de ces 18 réponses, Codex dit ne pas pouvoir lire sans terminal. Les relais et les réductions en parties s’y ajoutent.
- Même modèle, mêmes fichiers, même enceinte : les tentatives réussies ont lu par des commandes PowerShell ; les autres n’en ont lancé aucune. `framing_sources.py` et `exigences.py` n’ont rien de particulier.
- Dans l’enceinte de Codex, sans appel à une IA : ces deux fichiers et `AGENTS.md` se lisent, la recherche aussi. Le fichier de connexion de Codex et le réseau y sont refusés. `rg`, Git et Python n’y fonctionnent pas.
- Les « 14 passages » de l’inventaire ne sont pas 14 échecs : la plupart sont des reprises arrêtées aussitôt, aucune IA n’étant disponible.

*Cause.* La consigne commune disait à toutes les IA « Tu n’as ni terminal ni accès réseau ». Codex n’a pas d’outil de lecture : il ne lit que par des commandes. Quand il suivait la consigne à la lettre, il ne lisait rien. Droits, chemins et enceinte ne sont pas en cause.

*Aggravation.* L’application prenait ce refus pour une étape trop grande (découpage inutile, trois fois sur la 013) et pour une incompétence de Codex (écarté, puis relais vers Claude).

*Correction*, dans le mécanisme existant, intégrée dans `developpement` le 28/12 (`4c3ca06`), **pas encore installée** :
- chaque IA reçoit ses vrais moyens de lecture ; pour Codex, les commandes de lecture sont permises, et une ancienne mention « lecture impossible » transmise par la reprise ne l’arrête plus ;
- une réponse rendue sans modification ni lecture est dite « Aucun fichier lu avant de répondre » : ni découpage, ni mauvaise note, ni attente trompeuse ;
- une reprise sans IA disponible ne compte plus comme une tentative.

L’enceinte, ses droits et ses interdictions sont inchangés : la protection ne dépend pas du texte.

*Preuves.* Développé et simulé : quatre essais ajoutés, suite complète : 1442 réussis, 2 ignorés, 1 échec sans lien avec la correction (ci-dessous). Réel : un seul appel à Codex, dans une copie jetable, avec un refus précédent transmis exprès ; il a lu `exigences.py`, puis fait la modification demandée en 31 s. **Non prouvé :** la disparition durable du défaut, qui était intermittent. À mesurer : refus sans lecture sur les 20 prochaines écritures de Codex, contre 16 sur 40 avant. Non installé : la 1.3.0rc3 garde l’ancienne consigne.

*Défaut antérieur révélé (G3, sans urgence).* `test_a_sleeping_computer_is_not_taken_for_a_silent_tool` a échoué une fois pendant la suite, puis réussi 5 fois sur 5 sur chaque version. Cause reproduite sur les deux : si la mise en veille tombe entre la mesure de la veille et le contrôle du délai, l’outil est arrêté à tort pour délai dépassé (`run_process`). Fenêtre infime en usage réel. Attendu : mesurer de nouveau la veille avant de conclure à un dépassement.

*Mission 013.* Préservée et laissée en marche : l’inventaire documentaire est acquis, seules les étapes restantes seront faites. La correction s’appliquera à elle dès l’installation, sans recommencer.


**Applicable dès maintenant :** faire partir une mission d’une base qui contient les lots finis ; dire au cadrage ce qui est reporté ; ne contrôler que sur un événement nouveau (résultat, échec, intégration, quota).

**Convergence G1, G2, G3 :** `convergence/g1-g2` réunit G1, G2 et cette documentation. G3 doit partir de cette base ; s’il part de `developpement`, `src/ai_coordinator_gui/services/coordination.py` est le point de contact à relire. Ensuite : essais des fichiers touchés par la réunion, une seule suite complète au jalon, puis intégration sur accord.

### Autocorrection opérationnelle immédiate — décision du 30 décembre 2026

**Priorité P0 dans les mécanismes existants G1/G3 et validation intelligente (S4)** : rendre la prochaine livraison utilisable sur des missions réelles avec les IA locales, sans attendre la totalité du programme post-V1. Ne pas interrompre les travaux actifs, ni créer un orchestrateur, registre, écran ou chantier parallèle. Auditer uniquement les écarts de couverture du code courant avant modification ; conserver les capacités et protections acquises.

**Boucle unique, événementielle :** observer → détecter → qualifier la cause → choisir le remède autorisé le moins coûteux → appliquer en isolation → vérifier sur preuve indépendante → reprendre au dernier acquis valide. Réutiliser les événements, états, journal, télémétrie, sélection, décomposition, reprise et validation existants. Précontrôles déterministes CPU avant appels IA ; aucune sollicitation IA en situation stable. Fonctionnement local et gratuit, sans API payante ni nouvelle dépendance imposée.

| Signal | Réponse attendue |
|---|---|
| Analyse incomplète, contradictoire, hors objectif ou sans preuve | Comparer au référentiel, identifier les informations manquantes, relire les sources pertinentes, décomposer ou faire contrôler le point précis ; ne pas assimiler une réponse plausible à une preuve |
| Contexte saturé, sortie tronquée, format invalide | Réduire et structurer le contexte sans perdre les exigences, récupérer les acquis, relancer uniquement le fragment manquant |
| Absence de progrès, répétition, oscillation | Distinguer travail lent, veille et blocage réel ; identifier la signature de l'échec, changer de stratégie ou de modèle autorisé, ne pas répéter une tentative identique sans fait nouveau |
| Outil, modèle, environnement ou dépendance indisponible | Vérifier les capacités réelles, chemins, permissions et prérequis ; employer une alternative autorisée, sans contourner les protections |
| Pression RAM/VRAM, délai, quota | Adapter contexte, concurrence et modèle aux mesures ; préserver les résultats partiels ; ne pas confondre indisponibilité et incompétence |
| Compilation, tests, CI ou contrôle en échec | Distinguer défaut nouveau, antérieur, environnemental et non vérifiable ; regrouper par cause, corriger sur branche isolée, relancer les contrôles impactés puis les contrôles globaux justifiés |
| Mission interrompue, dépendance bloquée | Reprendre au point durable, exploiter les acquis vérifiés et poursuivre les tâches indépendantes ; ne pas déclarer une dépendance satisfaite sans preuve |

**Convergence et sécurité.** Identifiant stable par incident, preuve, cause confirmée ou hypothétique, tentatives et résultat. Dédupliquer les événements ; limiter les tentatives et le temps selon le risque et les ressources, sans plafond arbitraire empêchant une stratégie réellement nouvelle. En cas d'échec, restaurer uniquement les modifications de la tentative isolée ; ne jamais effacer les acquis ni les travaux concurrents. Aucun changement automatique des protections, critères de réussite, autorisations, tests de référence pour masquer un défaut, dépenses, intégration ou publication non autorisée. Un refus de sécurité reste un refus. Les corrections du moteur lui-même passent par le processus de développement existant, jamais par modification de son exécutable en cours d'exécution. Escalader seulement les arbitrages indispensables ou l'épuisement démontré des alternatives ; expliquer la cause, les essais et l'action nécessaire.

**Livraison opérationnelle en un lot cohérent.** Couvrir d'abord les causes fréquentes et les blocages d'analyse, puis compléter les écarts réellement observés. Pas de refonte globale ni de nouvelle interface : afficher dans le suivi existant le blocage, l'action réelle et le résultat. Capitaliser seulement les remèdes vérifiés, avec contexte de validité et retrait possible.

**Critères de sortie :** rejouer les incidents historiques pertinents ; injecter sur une copie des défauts de contexte, réponse incohérente, outil absent, stagnation, échec de test et interruption ; vérifier détection, correction, reprise sans intervention pour les cas résolubles, absence de boucle et préservation des protections. Exécuter ensuite une mission réelle avec IA locales autorisées, comparer à une référence sans autocorrection (temps total, taux de résolution autonome, faux diagnostics, appels IA, interventions, couverture des tests, régressions). Exiger une amélioration mesurée sans perte de fiabilité ; distinguer simulations, intégration et usage réel. Conserver les preuves dans le suivi existant. Ne pas promettre la résolution de tous les blocages : ceux non résolubles doivent être identifiés et isolés sans arrêter les travaux indépendants.

**État : exigence validée par l'utilisateur, implémentation et qualification non démontrées par cette mise à jour documentaire.**
