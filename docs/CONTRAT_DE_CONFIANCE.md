# Contrat de confiance — AI Coordinator
Statut : référence permanente validée dans son principe par l'utilisateur le 23 décembre 2026. Clôture du cadrage des idées avant livraison V1. Ce contrat formalise des garanties, pas une nouvelle liste de fonctionnalités à développer avant livraison.

## Responsabilités
- Les IA comprennent, raisonnent, anticipent, conçoivent, exécutent et contrôlent selon leurs compétences.
- AI Coordinator garantit le cadre : contexte, sélection, orchestration, autorisations, isolation, preuves, ressources et arrêt.
- L'utilisateur conserve la vision, les objectifs, les arbitrages majeurs et la validation finale.
Le logiciel ne prétend pas remplacer l'intelligence des modèles ni garantir leur infaillibilité.

## Garanties permanentes
| Garantie | Obligation | Preuve attendue |
|---|---|---|
| Intelligence | Choisir un agent/modèle autorisé, disponible et adapté à la tâche ; suspendre si aucun ne convient. | Choix motivé, tests de sélection et basculement réel lorsque possible. |
| Cohérence | Respecter le référentiel, les décisions et le périmètre approuvé ; transmettre le contexte utile ; contrôler les écarts. | Exigences reliées aux livrables et contrôle indépendant lorsque possible, sinon limite explicite. |
| Traçabilité | Conserver décisions, sources, agents/modèles, actions, résultats et raisons des arbitrages significatifs. | Historique consultable, daté, attribuable, sans secrets. |
| Véracité | Ne jamais inventer résultat, test, coût, quota, progression ou ETA ; distinguer codé, testé hors environnement cible et validé en réel. | Rapports et preuves reproductibles ; inconnues affichées ; absence de test jamais assimilée à une réussite. |
| Autonomie | Résoudre les difficultés ordinaires dans le cadre autorisé, limiter les sollicitations aux décisions nécessaires. | Reprises et corrections bornées ; suspension motivée si blocage. |
| Ressources | Proportionner agents, contexte et appels à la complexité ; aucun frais additionnel sans accord explicite. | Mesures disponibles, limites signalées, pas de contournement de quotas ni dégradation silencieuse. |
| Protection | Isoler les travaux, préserver les fichiers utilisateur et secrets, contrôler les accès et les transferts. | Tests de non-écrasement, isolation et refus des opérations non autorisées ; limites de sécurité explicites. |
| Réversibilité | Permettre reprise, arrêt et restauration selon les mécanismes existants ; aucune suppression irréversible implicite. | Essais d'interruption, reprise, quarantaine/restauration et intégration contrôlée. |
| Actualisation | Dater et sourcer les connaissances ; distinguer annonces, mesures et inconnues. | Sources et dates vérifiables ; veille non assimilée à autorisation d'installation, accès ou dépense. |
| Qualité | Exiger les preuves correspondant aux critères approuvés ; vérifier code, tests et documentation. | Résultats avant/après, contrôle et réserves ; pas de validation finale sur déclaration d'une IA seule. |
| Convergence | Terminer lorsque les critères de sortie sont satisfaits ; borner les corrections et éviter les analyses redondantes. | Critères vérifiés, limites non bloquantes documentées, arrêt ou livraison explicite. |
| Transparence | Expliquer les blocages, restrictions, risques et limites sans jargon inutile. | Interface et rapports cohérents avec l'état réel ; aucune garantie absolue non démontrable. |

## Application et sources de vérité
Ce contrat synthétise les règles existantes sans les remplacer : COORDINATION.md, METHODE.md, ESPACE_PROJET.md, UX_UI_V1.md, VALIDATION_V1.md, PACKAGING_V1.md. En cas d'écart, le signaler et demander arbitrage plutôt que modifier implicitement une décision. INTELLIGENCE_ADAPTATIVE_POST_V1.md décrit les évolutions différées (apprentissage, arbitrage dynamique, veille IA, analyse d'impact, rentabilité, dérives, capitalisation). Leur absence ne constitue pas un défaut V1 si elles ne sont pas exigées par son périmètre validé.

## Clôture V1
Claude : lors de la validation finale déjà prévue, rapprocher chaque garantie des preuves existantes dans VALIDATION_V1.md et TASKS.md. Distinguer implémenté, testé, validé en réel, manquant ou non applicable ; citer preuves et limites. Réutiliser les validations acquises, ne pas refaire un audit global ni ouvrir un moteur parallèle. Corriger uniquement les écarts bloquants au périmètre V1, documenter les autres. Ne pas modifier FICSIT AI sans accord. Préserver les quotas, publier sur developpement, aucune fusion main ni tag avant validation utilisateur.

## Gel des idées
La priorité est désormais la livraison et l'utilisation réelle de la V1. Aucun élargissement fonctionnel avant celle-ci. Les idées post-V1 restent dans leur document dédié, sans lancement automatique. Toute évolution ultérieure part d'un besoin observé, d'un périmètre explicite et d'un accord utilisateur. La confiance se démontre par les preuves et les usages, pas par l'accumulation de fonctionnalités.


## Principe transversal de conception centrée utilisateur
Règle permanente pour Claude, GPT et tout agent intervenant sur AI Coordinator. Pour chaque écran, fonction ou interaction, anticiper les besoins et examiner : pertinence des informations, simplicité du parcours, actions contextuelles utiles, automatisation des opérations autorisées, liberté de réponse et de décision, cohérence globale et fiabilité vérifiable. Absorber la complexité dans le logiciel et les IA plutôt que la transférer à l'utilisateur. Présenter l'essentiel et les décisions nécessaires par défaut, détails et preuves accessibles à la demande ; conserver les alertes bloquantes visibles. Ne pas attendre un retour utilisateur pour identifier un défaut prévisible. Les actions proposées doivent être réellement exécutables, contrôlées et proportionnées ; préserver les confirmations et autorisations existantes. Avant livraison de chaque évolution, vérifier le parcours réel, la compréhension, les états vides, erreurs et reprises pertinents, ainsi que la non-régression. Appliquer ce principe dans le périmètre du lot autorisé : aucune refonte générale ni fonctionnalité supplémentaire implicite. La maquette et le contrat UX_CADRAGE_V1_0_1.md illustrent ce principe sans imposer leur disposition à tous les écrans. Toute amélioration hors périmètre est signalée séparément pour arbitrage.
