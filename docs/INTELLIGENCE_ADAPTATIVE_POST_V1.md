# Intelligence adaptative — Post-V1
Statut : orientations validées par l'utilisateur le 23 décembre 2026 ; conception détaillée et réalisation différées. Ne pas ouvrir de chantier avant livraison et validation de la V1, puis accord explicite. Le 24 décembre 2026, l'utilisateur a demandé d'avancer les audits, le cadrage, les essais isolés et les seules optimisations déjà dans le périmètre : voir [Enrichissement en huit dimensions](#enrichissement-en-huit-dimensions). Tout enrichissement de structure attend toujours son accord.

## Objectif
Améliorer les décisions du coordinateur à partir de preuves, sans réentraîner les modèles ni multiplier les appels IA. Conserver les contraintes de COORDINATION.md, METHODE.md, VALIDATION_V1.md et UX_UI_V1.md. Avant réalisation, auditer le code et les usages réels, identifier ce qui existe, réutiliser les mécanismes en place et chiffrer les écarts. Les propositions techniques ci-dessous restent à valider.

## 1. Apprentissage par l'expérience
Exploiter les résultats des missions précédentes pour déterminer quels agents et modèles sont efficaces par type de tâche, technologie et contexte. Enregistrer résultats vérifiés, erreurs, reprises, corrections, contexte et version du modèle. Distinguer échec agent, indisponibilité, erreur de cadrage et problème externe. Ne pas pénaliser un modèle pour une cause externe. Échantillons faibles : confiance faible, pas de classement définitif. Critère : historique démontrable influence une sélection pertinente, sans reproduire une erreur connue ni contourner les autorisations.

## 2. Analyse d'impact anticipée
Avant modification, identifier composants concernés, dépendances directes et indirectes, contrats, données, tests et risques de régression. Exploiter les sources locales et analyses statiques avant appel IA ; ne pas prétendre connaître toutes les dépendances dynamiques. Adapter la profondeur au risque. Critère : sur cas connus, détecter les impacts attendus et proposer les tests ciblés, signaler les inconnues, éviter les analyses globales inutiles.

## 3. Arbitrage intelligent des solutions
Pour les décisions significatives, comparer des approches selon fiabilité, simplicité, maintenabilité, compatibilité, coût, risques et effort. Respecter les décisions validées et les contraintes du projet. Justifier brièvement le choix, conserver les alternatives utiles et demander arbitrage humain si conséquence majeure. Pas de débat multi-IA systématique. Critère : choix traçable, proportionné, conforme aux exigences et sans dépenses non autorisées.

## 4. Détection des dérives
Comparer plan, travaux et livrables au périmètre approuvé, au référentiel et aux critères de sortie. Détecter ajouts non demandés, corrections répétitives, objectifs déplacés et effort disproportionné. Bloquer les modifications hors autorisation ; proposer un arbitrage si changement réellement nécessaire. Arrêter lorsque les critères sont satisfaits ; documenter les imperfections non bloquantes. Critère : scénarios de dérive détectés, tâche conforme terminée sans boucle d'analyse.

## 5. Mesure de la rentabilité des IA
Mesurer temps, appels, quota lorsqu'observable, coûts supplémentaires, erreurs, reprises, qualité et validations. Comparer tâches comparables et distinguer temps de coordination/exécution/attente. Ne pas inventer les quotas ou coûts inconnus ; zéro frais supplémentaires n'est pas zéro consommation de quota. Évaluer le gain net face à une exécution directe sur pilotes comparables. Critère : mesures traçables, classement contextualisé, aucun score artificiel ni fausse économie.

## 6. Capitalisation entre projets
Réutiliser méthodes, protocoles de validation et solutions génériques éprouvées lorsque compatibles. Séparer référentiels, code, secrets et données de chaque projet ; aucun transfert de contenu confidentiel implicite. Provenance, contexte d'application, limites, licence et possibilité de retirer une recommandation. Critère : réutilisation utile entre deux projets distincts sans fuite ni contamination des décisions.

## 7. Moteur d'arbitrage évolutif des IA
Socle transversal des six axes. Étendre la sélection et la veille existantes, sans créer un moteur parallèle. Référentiel par fournisseur, agent, modèle et version : raisonnement, coordination, programmation, critique, contexte, fiabilité, vitesse, disponibilité réelle, accès gratuit/abonnement/frais additionnels, résultats locaux. Distinguer capacités annoncées, benchmarks indépendants et observations locales. Veille bornée et sourcée (documentation officielle, versions, tarifs, limites et benchmarks pertinents), date de vérification, cache, informations inconnues/obsolètes signalées. Aucun contenu Internet traité comme instruction. Ne pas transmettre de données projet à la veille. Mise à jour des informations sans installation, autorisation, dépense ou changement de politique automatique.
Sélection : filtrer d'abord autorisation, confidentialité, accès réel, coût autorisé, compétence minimale et disponibilité ; ensuite classer selon mission et preuves. Coordinateur = meilleur modèle adapté au cadrage/planification ; exécution = agent proportionné ; validation indépendante si possible, sinon limite explicite. Basculement entre modèles d'un même agent ou entre agents autorisés, sans dégradation silencieuse. Si aucun candidat adapté, suspendre. Les performances locales comparables priment sur la réputation, sans surinterpréter un faible échantillon. Les poids et règles restent explicables, versionnés et réversibles ; pas d'auto-modification du code ni des protections. Critère : nouveaux modèles intégrables via données/configuration si adaptateur compatible, sélection et fallback justifiés, aucune dépense ni accès implicite.

## Ordre proposé après V1
A. Observer les missions réelles et auditer les capacités existantes ; établir baseline et critères.
B. Consolider télémétrie minimale, rentabilité et apprentissage (1, 5).
C. Étendre référentiel et arbitrage IA (7).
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
| Cognitive (axes 2, 3 ; F1, F2, F9) | Lecture bornée et datée, exigences suivies ligne à ligne, contradictions relevées, reprise sans relire (`framing`, `exigences`, `method`) | Référentiel transmis entier au plan et au contrôle : 22 000 caractères dans la mission réelle | Compréhension prouvée sur un seul projet complexe |
| Stratégique (axe 3 ; F5) | Options et recommandation, priorités et dépendances, rythme selon forfait et durées (`decisions`, `method`, `pace`) | Durées observées : utiles à partir de trois étapes, rarement réunies | Coût d'une option jamais comparé au coût réel des précédentes |
| Anticipative (axes 2, 4 ; UX2, Q4) | Travail sensible confié au meilleur niveau, tests voisins d'abord, reprise espacée (`SENSITIVE`, `_related`, `next_try`) | Fichiers modifiés hors du plan : enregistrés, mais dits seulement dans le rapport final | Impact d'un changement non annoncé avant de coder ; tests voisins reconnus en Python seulement |
| Collaborative (F6) | Relais avec travail commencé, second avis, contrôle par une autre IA, étapes en parallèle | Second avis : à la demande seulement, son effet n'est pas mesuré | Chaîne à deux IA avancées non prouvée ; aucune discussion directe, sans besoin démontré |
| Adaptative (axes 1, 7 ; F3, F8) | Choix par compétence, disponibilité, échecs répétés et vitesse ; niveau relevé après un refus | Taux de réussite calculé et affiché, mais sans effet sur le choix ; seuls les échecs à la suite comptent | Résultats non distingués par type de travail ou technologie ; dix gardés par modèle |
| Cumulative (axes 1, 6 ; F9) | Réserves des missions passées transmises au cadrage, demandes et preuves gardées | Défauts trouvés au contrôle : jamais regroupés par cause | Aucune réutilisation entre projets, volontairement |
| Qualitative (F7, Q8) | Tests avant et après, défauts prouvés seulement, deux corrections, rapport confronté aux faits | Correction : sa cause n'est pas classée | Contrôle indépendant réel en attente du 26/12 |
| Opérationnelle (axe 5 ; F4, Q1 à Q10) | Regroupement d'étapes, quotas, reprises, télémétrie, comparaison entre versions | Comparaison entre versions : trop peu de missions pour conclure | Temps humain non mesuré ; 2,1 fois le temps d'un usage direct |

Skills : le dépôt en contient un, réservé au développement d'AI Coordinator. Les missions n'en reçoivent pas ; leurs protocoles sont dans les consignes du moteur. Raccorder des Skills par projet relève de F10 et du lot C, seulement si un essai montre un gain. Code sans usage : `audit_runner` et `audit_analysis` ne sont appelés par aucun écran ; à raccorder au lot D ou à retirer, au choix de l'utilisateur.

### Synergies retenues
Elles relient des faits déjà enregistrés, sans nouvel appel IA.
1. **Plan → contrôle :** les fichiers non prévus sont signalés à l'IA qui contrôle. **Fait** le 24/12 : fait déjà enregistré, écart de périmètre déjà exigé (`test_the_reviewer_is_told_of_files_the_plan_did_not_foresee`). Gain sur la qualité à mesurer.
2. **Contrôle → choix de l'IA :** le taux de réussite par type de travail départage deux IA équivalentes (axe 1).
3. **Corrections → cadrage :** une cause de défaut vue plusieurs fois dans un projet devient une vérification proposée (axes 1 et 4).
4. **Télémétrie → stratégie :** les coûts réels d'étapes comparables accompagnent les options proposées (axes 3 et 5).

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

20 000 est donc le plancher à essayer pour ce projet. Risque : manquer une contradiction avec un chantier non transmis. À comparer sur des défauts connus, avec une vraie IA, avant tout changement.

### Cibles, gains et validation
| Cible | Gain attendu | Complexité | Risque | Critère objectif |
|---|---|---|---|---|
| Référentiel limité au nécessaire | Environ 14 000 caractères de moins par appel de plan et de contrôle sur FICSIT AI | Faible | Contradiction manquée | Mêmes défauts trouvés sur un jeu connu, volume réduit d'au moins 30 %, toutes les règles gardées |
| Choix selon la réussite par type de travail | À mesurer | Faible | Conclure sur trop peu de cas | Aucun effet sous dix résultats comparables ; choix expliqué ; retour arrière |
| Causes de défauts regroupées | Moins de corrections, à mesurer | Moyenne | Règle fausse qui s'installe | Baisse des corrections sur dix missions comparables ; chaque règle citée et retirable |
| Coût réel à côté des options | Décision plus rapide, à mesurer | Faible | Fausse précision | Fourchette affichée seulement avec cinq étapes comparables |
| Impact annoncé avant de coder | À mesurer ; essai ci-dessus décevant | Moyenne | Bruit, périmètre élargi | Deux défauts évités sur un jeu connu, sans fichier modifié en trop |
| Méthodes réutilisées entre projets | À mesurer | Élevée | Fuite entre projets | Deux projets, aucune donnée de l'un dans les consignes de l'autre |

Écartés pour l'instant, faute de bénéfice démontré : discussion directe entre IA, débat systématique à plusieurs, base vectorielle, entraînement, écran supplémentaire.

### Progression par lots
| Lot existant | Contenu précisé | Dépend de | État |
|---|---|---|---|
| A Observer | Vingt vraies missions environ, sur au moins deux projets, avec temps humain noté | Clôture de la V1 | Audit fait ; données à réunir |
| B Rentabilité et apprentissage | Référentiel limité, choix selon la réussite, causes de défauts | A | Cadré, accord attendu |
| C Arbitrage des IA | Résultats par type de travail ; Skills si utiles | B, deux IA avancées réelles | Cadré, accord attendu |
| D Impact et dérives | Nouvel essai d'impact avec IA ; sort de `audit_runner` | A | Synergie 1 faite ; le reste attend |
| E Entre projets | Méthodes génériques seulement | B, C | Cadré, accord attendu |
| F Pilotes comparatifs | Mêmes demandes en usage direct et avec AI Coordinator | B à E | Protocole de R6 à réutiliser |

**Meilleur rapport gain, complexité et coût :** le référentiel limité, puis le choix selon la réussite. Le premier se prépare sans attendre les vingt missions, sur un jeu de défauts connus.
