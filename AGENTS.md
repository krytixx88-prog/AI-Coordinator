# Règles d'architecture et discipline IA — AI Coordinator

## Carte d'architecture rapide
- `src/coordinator/` : Orchestration multi-agents, sélection des modèles (`catalogue.py`), appels LLM (`ai_provider.py`), boucle de réflexion (`reflection.py`).
- `src/audit/` : Découpage des tâches (`audit_segments.py`), planification (`audit_plan.py`), exécution (`audit_runner.py`), cadrage (`framing*.py`).
- `src/security/` : **ZONE PROTÉGÉE** (`mxc.py`, `enclosure.py`, `enclosure_start.py`, `fiabilite.py`, `health.py`). **Interdiction stricte** de toute modification automatique sans validation humaine explicite.
- `src/core/` : Outils (`toolbox.py`), télémétrie (`telemetrie.py`), historique (`local_history.py`), espace de travail (`workspace.py`).
- `src/ai_coordinator_gui/` : Interface graphique Windows (PySide6/Qt). Toujours tester avec `QT_QPA_PLATFORM=offscreen`.
- `tests/` : Suite de tests unitaires miroir (`pytest`).

## Discipline stricte obligatoire pour tout agent IA
1. **Racine protégée :** Ne jamais créer de fichiers `.py`, de tests ou de scripts temporaires à la racine du dépôt. Tout nouveau code va dans `src/<domaine>/` et son test dans `tests/`.
2. **Preuve exécutable requise :** Aucune tâche n'est considérée comme terminée sans un retour `0` de `python -m pytest` (avec `QT_QPA_PLATFORM=offscreen`).
3. **Branches courtes :** Travailler uniquement sur une branche dédiée (`feat/...` ou `fix/...`), jamais directement sur `main` ou `developpement`.

---
# Règles
Lire docs/CAHIER_DES_CHARGES.md, docs/ARCHITECTURE.md, docs/ROADMAP.md et TASKS.md. Travailler sur developpement ; main réservé aux versions validées. Ne pas élargir le périmètre, ne pas inventer de résultats. Ajouter les chemins explicitement, jamais git add . ; exclure secrets et fichiers locaux. Tests ciblés, commits explicites, suivi des limites. Ne pas modifier FICSIT AI depuis ce dépôt sans autorisation.

## Cadrage intelligent obligatoire
Appliquer [docs/PROTOCOLE_CADRAGE.md](docs/PROTOCOLE_CADRAGE.md) à chaque idée ou consigne, proportionnellement à sa complexité. Consulter les sources de vérité, consolider les exigences, signaler les hypothèses et risques, demander uniquement les arbitrages nécessaires et définir les critères de validation avant exécution. Consulter [docs/VEILLE_OUTILS.md](docs/VEILLE_OUTILS.md) lorsque la réutilisation d'outils est pertinente. Préserver les quotas et les décisions validées.

## Pilotage intelligent — règle obligatoire
Lire [docs/PILOTAGE_INTELLIGENT.md](docs/PILOTAGE_INTELLIGENT.md) avant toute intervention. Appliquer son raisonnement centré utilisateur à chaque écran, fonction et interaction ; anticiper les incohérences, préserver les acquis, mesurer l'utilité et la rapidité réelles. Ce référentiel gouverne la mise en conformité R1–R6 ; ne pas ajouter de chantier hors périmètre. Distinguer cible documentée et réalisation prouvée.

## Socle permanent et efficacité du développement
Avant toute modification de l'IHM, consulter le [référentiel maître UX/UI](docs/UX_UI_V1.md), les maquettes concernées et la matrice écran/état/parcours. Les anciens référentiels UX redirigent vers lui ; ne pas créer de spécification visuelle concurrente ni de variante graphique locale sans justification.
Appliquer les trois référentiels selon le périmètre de chaque intervention : [F1–F10](docs/FONDEMENTS_ORCHESTRATION_IA.md), [UX1–UX10 et référentiel maître UX/UI](docs/UX_UI_V1.md), [Q1–Q10](docs/FONDEMENTS_QUALITE_LOGICIELLE.md). Aucun nouvel audit global à chaque tâche : réutiliser les constats et preuves existants, vérifier leur validité au commit courant et ne réexaminer que les écarts ou dépendances concernés. Une correction simple reste simple.
Avant intervention, vérifier branche, HEAD, état local et travaux concurrents ; lire le lot actif dans PLAN_COORDINATION et TASKS. Définir les fichiers concernés et éviter toute écriture concurrente ; paralléliser uniquement les lots indépendants et autorisés. Exploiter les attentes pour ces lots sans élargir le périmètre.
Privilégier collecte déterministe et commandes locales, puis agent/modèle compétent le moins coûteux autorisé ; contexte minimal suffisant, consignes compactes, pas de répétition des sources ni d'appels redondants. Réutiliser les résultats de tests et compilations si commit, environnement et périmètre restent compatibles ; tests ciblés après changement, suite globale aux jalons et lorsque le risque l'exige. Ne jamais omettre un contrôle nécessaire pour économiser du quota.
Transmission entre agents/sessions : objectif et lot, branche/commit, fichiers modifiés ou réservés, décisions, preuves (commande, résultat, environnement), limites/blocages et prochaine action. Consigner une seule fois dans le suivi existant et transmettre le lien ou la référence ; ne pas recopier des rapports entiers. Mesurer temps, appels et quota seulement si observables ; signaler les inconnus. Préserver les travaux concurrents et ne pas créer de nouveau chantier méthodologique.
Pour l'avancement des neuf lots, PLAN_COORDINATION est la référence courante ; TASKS conserve le suivi historique et renvoie au plan sans dupliquer les états. Actualiser les preuves à la livraison.

## Supervision d'un développement autonome — règles durables de l'utilisateur (28 décembre 2026)
AI Coordinator est l'acteur principal de son propre développement ; les autres IA le supervisent. Compléments aux référentiels ci-dessus, sans les répéter :
- **Objectifs globaux.** Confier des objectifs, pas une suite de petites missions manuelles. Employer la décomposition, les dépendances, la file et la reprise de l'application. Une capacité absente est un écart à décrire et à rattacher au chantier existant, jamais une charge rendue à l'utilisateur.
- **Aucune opération technique à l'utilisateur** si elle est automatisable et autorisée ; en particulier, choix, lancement et adaptation des tests relèvent de l'application.
- **Décisions autonomes.** Appliquer le [protocole de cadrage](docs/PROTOCOLE_CADRAGE.md#autonomie-décisionnelle-et-réponses-humaines--décision-utilisateur-du-29-décembre-2026) : résoudre les choix réversibles, scinder les difficultés, proposer des réponses contextuelles et une réponse libre uniquement pour les arbitrages indispensables, ne pas redemander une décision acquise ni modifier la politique de coût sans accord.
- **Interruptions réservées** aux blocages réels et aux arbitrages indispensables : dépense, accès, protection, intégration, publication, `main`. Une imperfection non bloquante est consignée et suivie, sans arrêter le chantier.
- **Écarts jusqu'à la preuve.** Comparer aux exigences validées, chercher la cause profonde, suivre jusqu'à résolution prouvée ([asservissement](docs/INTELLIGENCE_ADAPTATIVE_POST_V1.md#asservissement-continu-supervisé--exigence-du-28-décembre-2026), [traçabilité et dépôt vivant](docs/EXCELLENCE_POST_V1.md)). Lire les nouveautés du dépôt distant avant d'agir : l'utilisateur n'a pas à transmettre les analyses des autres IA.
- **Esprit critique.** Vérifier la cohérence d'une demande et proposer mieux si nécessaire ; signaler les angles morts, sans prudence arbitraire ni élargissement inutile. Rechercher les améliorations et contester, sur preuve, décisions passées, architectures, technologies et méthodes ; essayer en isolation, n'adopter que le démontré, sans toucher aux protections ni aux arbitrages fondamentaux ([I1–I10](docs/EXCELLENCE_POST_V1.md#9-intelligence-proactive-critique-créative-et-innovante--décision-de-lutilisateur-du-28-décembre-2026)). Préserver toutes les ambitions validées, V1 et post-V1.
- **Dire vrai.** Distinguer développé, simulé, intégré et validé en réel.
- **Restitution.** Objectif, activité réelle, avancement, durée estimée, résultat, décision nécessaire ; le reste en détail accessible.

