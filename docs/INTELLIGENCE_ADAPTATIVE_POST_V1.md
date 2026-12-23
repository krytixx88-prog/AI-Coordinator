# Intelligence adaptative — Post-V1
Statut : orientations validées par l'utilisateur le 23 décembre 2026 ; conception détaillée et réalisation différées. Ne pas ouvrir de chantier avant livraison et validation de la V1, puis accord explicite. Aucun changement de code demandé maintenant.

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
