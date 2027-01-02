# Référence UX/UI finale — V1
Décisions utilisateur du 23 décembre 2026. Cible validée avant gel. Ce document remplace uniquement les anciennes prescriptions de présentation de ESPACE_PROJET.md (liens discrets, absence de nouvel écran) ; toutes les règles métier, sécurité et confirmation restent applicables. METHODE.md, COORDINATION.md, VALIDATION_V1.md et PACKAGING_V1.md restent sources de vérité. Aucun nouveau moteur.

## Choix du périmètre de projet (31 décembre 2026)

Si un dossier sans Git propre contient directement un ou plusieurs dépôts Git, l'import ou le changement de dossier présente ces sous-dossiers avant toute lecture de contenu. Aucun choix silencieux : le parent entier reste une option explicite, notamment pour une opération. Les jonctions ne sont pas suivies pour proposer les projets ; la détection ne prétend pas couvrir tous les projets sans Git. Un dossier Git ou worktree choisi reste un seul projet. Une saisie effacée annule la découverte précédente ; un nouveau dossier ne récupère jamais par défaut les références Git et la configuration de l'ancien. Les brouillons et fichiers ne sont pas effacés. La découverte du README est bornée et les liens vers l'extérieur exclus.

Recette locale Windows : cinq contre-exemples reproduits avant correction ; 170 tests réussis, 0 échec, 1 ignoré (création de liens symboliques non autorisée sur le compte de test). Jonction Windows réelle ignorée sur fixture, dialogue Qt hors écran 385 x 148 px, sous-dossier sélectionné sans changement de périmètre implicite. Aucun appel IA. Branche isolée, pas d'installation ni publication. Ce contrôle ne remplace pas le confinement MXC.

## 1. Intention
Poste de pilotage intuitif pour non-technicien. Comprendre immédiatement le projet actif, sa composition, son état, les actions possibles et qui travaille. Densité maîtrisée : montrer les informations nécessaires au contexte, détails à la demande. Pas de doublons, compteurs décoratifs, jargon, cartes vides, badges inutiles ni panneaux techniques permanents. Ne pas cacher une décision, un blocage ou une limite importante.

## 1 bis. Recadrage utilisateur du 1er janvier 2027

Conserver le moteur, les parcours éprouvés et l'identité graphite ; simplifier les responsabilités, les doublons et les actions, pas une refonte. Essentiel d'abord, détails et raisons à la demande. Une action répond à un besoin identifiable, annonce son effet et restitue un résultat ; pas de compteur ou texte décoratif. Préserver les vraies décisions et limites.

**Règle transversale précisée pendant la recette :** chaque écran présente d'abord ce que l'action fait, ce qui a réellement été vérifié ou obtenu, puis la prochaine action utile. Cartes sobres, phrases courtes ; les commandes, sources et journaux restent consultables. Un résultat historique ou incomplet ne décrit pas l'état courant : gris pour non vérifié ou ancien, orange pour vigilance, rouge pour défaut actuel prouvé, vert pour résultat vérifié. Les indicateurs restent calculés depuis les preuves et le périmètre réel, jamais codés en dur. Structure garde les indicateurs propres à l'arborescence et à ses sources ; Projet porte la santé globale. Un contrôle de tests générique ne prouve pas à lui seul un chantier métier.

| Espace | Rôle et critère de recette |
|---|---|
| Projet | Objectif, état réel, progression prouvée, blocage et prochaine action utiles ; gestion du projet, branche/version et dernier contrôle accessible dans les fondations. Ne pas répéter les archives. |
| Structure | Composition hiérarchique, grands composants/axes et étapes, état compréhensible ; ajouter une idée et la cadrer au bon endroit, sans lancer un développement sans accord. Les écarts précis se consultent avant de préparer une consolidation ; une livraison non intégrée ouvre son examen. |
| Missions | Travail en cours, étapes réellement réalisées, résultat, décisions et reprises ; historique et preuves consultables, pas de pseudo-achèvement. |
| Agents IA | Ressources réellement prêtes, adéquation et limites ; raccordement/configuration quand faisable, prérequis, consentement et coût. Actualiser les connexions explicitement. Réinitialiser l'expérience uniquement en maintenance avancée après confirmation. |
| Outils | Cartes sobres : nom, utilité et pertinence pour le projet ; état si action requise, pas de badge « disponible » de routine. Fiche au clic : capacités, compatibilité, autorisations projet/globales, qualification, coût et dernière veille. Sélection automatique en mission des outils adaptés et autorisés, sans IA inutile. Veille existante : évolution utile signalée, commande manuelle discrète. |
| Paramètres | Configuration globale : Automatisation, Sécurité, Données, Maintenance avancée. Pas de gestion des projets ou détails projet actif en double. Contrôles : quoi, quand, effet. Dossier interne et rapports en dépannage. Protections et décisions explicites intactes. |

Le bilan vocal à la demande (J1) restitue les faits du projet, travaux terminés, blocages et suite ; réutiliser la voix locale des missions, ne pas transformer chaque page en rapport ni inventer d'état. Le dialogue est une évolution séparée. Recette : projet ancien réconcilié + projet neuf, tests ciblés avant/après, captures à tailles 960×640 et 1240×800, navigation et périmètre, conservation des preuves, une seule validation globale au jalon.

## 2. Navigation permanente
Barre latérale graphite : Projet, Structure, Missions ; séparation ; Agents IA, Outils ; séparation ; Paramètres. « Outils » remplace « Catalogue » dans les libellés utilisateur (pas de renommage technique nécessaire). Projet actif commun aux trois espaces, changement explicite, aucune mission déplacée vers un autre projet. Agents IA = qui travaille ; Outils = avec quoi. Paramètres = configuration. Supprimer les libellés ambigus, notamment « découverte seule » si obsolète ; si restriction réelle, expliquer son effet et l'action possible.

## 3. Maquettes de référence (schémas desktop, non données réelles)
Références visuelles validées par l'utilisateur, originaux conservés dans [design/reference/](design/reference/README.md) : [espace projet](design/reference/01_espace_projet.webp), [structure](design/reference/02_structure_projet.webp), [missions](design/reference/03_pilotage_missions.webp), [ajout d'un projet](design/reference/04_ajout_projet.webp), [navigation](design/reference/05_navigation.webp). Elles priment pour l'identité graphique, la hiérarchie et les composants. « Outils » y remplace « Catalogue » ; leurs noms, états et pourcentages sont illustratifs.

### Projet — comprendre et agir
```text
 AI Coordinator                       Projet actif : FICSIT AI ▾
 ┌──────────────┬─────────────────────────────────────────────────┐
 │ Projet       │ FICSIT AI                     Changer / Ajouter │
 │ Structure    │ Synthèse : objectif, état, branche si pertinente │
 │ Missions     │ Avancement prouvé · prochain point important    │
 │              │ ┌─────────────────────────────────────────────┐ │
 │ Agents IA    │ │ Que souhaitez-vous réaliser ?               │ │
 │ Outils       │ │ Décrivez librement votre objectif…  Envoyer │ │
 │              │ └─────────────────────────────────────────────┘ │
 │ Paramètres   │ Actions intelligentes                           │
 │              │ [Auditer le projet]   [Contrôler le code]       │
 │              │ [Vérifier les tests]  [Consolider le dépôt]     │
 │              │ [Optimiser le projet] [Vérifier la documentation]│
 │              │ [Nettoyer le projet]  [Rechercher des outils]   │
 │              │ Mission active : état, progression → Missions   │
 └──────────────┴─────────────────────────────────────────────────┘
```
Cartes compactes avec pictogramme et description courte ; grille responsive selon largeur. La synthèse montre les détails utiles d'un coup d'œil sans reproduire l'arbre complet. Les actions rapides exécutent leur outil adapté et montrent son résultat sans créer de mission ni de prompt générique. Une évolution qui nécessite du développement utilise le cadrage existant, avec accord seulement quand nécessaire. Résultats et outils liés accessibles sans encombrer. Pas de Git affiché comme obligatoire.

### Structure — composition et avancement
```text
 ┌──────────────┬─────────────────────────────────────────────────┐
 │ Projet       │ Structure du projet · FICSIT AI                 │
 │ Structure ●  │ Avancement prouvé / estimé / inconnu            │
 │ Missions     │ Référentiel                     Tout déplier    │
 │              │ ▸ Vision                         état           │
 │ Agents IA    │ ▸ Cahier des charges             état           │
 │ Outils       │ ▸ Architecture                   état           │
 │              │ ▸ Feuille de route               état           │
 │ Paramètres   │ ▾ Développement                  état           │
 │              │   ├ Drone compagnon              état           │
 │              │   ├ Diagnostic industriel        état           │
 │              │   └ Moteur de routage             état           │
 │              │ ▸ Contrôle qualité               état           │
 │              │ ▸ Livraison                      état           │
 │              │ Détail sélectionné : exigences, preuves,        │
 │              │ dépendances, missions, prochaine validation    │
 └──────────────┴─────────────────────────────────────────────────┘
```
Arbre dépliable, modules/sous-modules adaptés au projet, pas un arbre de fichiers ni un organigramme encombrant. Réutiliser method.py et les missions ; aucune deuxième source de vérité. Les sept phases sont conservées. Les modules FICSIT sont des exemples, jamais des valeurs codées en dur. Distinguer phase établie, exigence validée, étape réalisée, test automatisé, validation réelle. Afficher pourcentage seulement si calcul explicable à partir d'un périmètre et de preuves ; sinon état ou inconnu. Ne pas transformer une phase « établie » en 100 % de réalisation. Détail à la sélection, sources et dates, dépendances uniquement connues, liens vers missions. Référentiel incomplet explicitement signalé. Actualisation après décision/livraison sans inventer ni réécrire les décisions.

### Missions — exécution et interventions
```text
 ┌──────────────┬─────────────────────────────────────────────────┐
 │ Projet       │ Missions · FICSIT AI                            │
 │ Structure    │ En cours 1 | En attente 0 | Terminées 4         │
 │ Missions ●   │ Consolidation du moteur de routage   En cours   │
 │              │ Progression mesurée · étapes terminées         │
 │ Agents IA    │ Temps écoulé | restant estimé | coût constaté   │
 │ Outils       │ Intervention nécessaire : aucune                │
 │              │ ✓ Cadrage                 Claude                │
 │ Paramètres   │ ✓ Planification           Claude                │
 │              │ ✓ Lot 1                   DeepSeek              │
 │              │ ✓ Lot 2                   SubQ                  │
 │              │ … Tests et contrôle       Claude                │
 │              │ ○ Documentation/livraison À attribuer          │
 │              │ [Suspendre] [Arrêter] (Reprendre si suspendue)  │
 │              │ Activité récente : changement IA, résultats     │
 └──────────────┴─────────────────────────────────────────────────┘
```
Exemples fictifs de noms et états. Afficher agents/modèles réellement mobilisés, rôle, raison du basculement, blocages, actions disponibles selon état. Pertinence (décision du 24/12) : une information n'apparaît que si elle apprend quelque chose. Coût : seulement si un service facturé à l'usage est mobilisé, « Inconnu » s'il n'est pas mesurable ; sinon il reste dans la télémétrie. Temps restant : fourchette, seulement avec assez de mesures concordantes du même projet. Pas de valeur nulle, « Aucune » ou en double ; aucune fausse réussite. Détails et journaux repliables, historique filtré par projet. Conserver les confirmations, rapports et intégration existants.

## 4. Ajouter un projet
Deux cartes explicites :
- Importer un projet existant : sélectionner dossier, découverte locale gratuite en lecture seule, synthèse technologies/documents/état et limites ; fondations détectées ou sans trace ; bouton « Analyser le projet », qui prépare « Reprendre l'existant » (METHODE.md), pour analyse approfondie volontaire via cadrage existant. Proposer référentiel initial sourcé, distinguer acquis prouvés et inconnus ; confirmation avant enregistrement des décisions. Aucun appel payant ni modification implicite. Ne pas relancer une analyse coûteuse à chaque ouverture ; montrer date/version analysée.
- Créer un nouveau projet : dossier vide et idée libre, proposer « Établir les fondations du projet » via parcours existant. Vision, exigences, architecture, feuille de route, règles qualité et critères de livraison proportionnés ; structure minimale seulement après confirmation. Pas de template imposé ni Git/GitHub obligatoire. Historique privé avec accord selon METHODE.md ; programme Git reste prérequis technique actuel.
Ne pas confondre découverte technique et analyse intelligente. Annulation sans perte de données.

## 5. Design commun

### Recadrage visuel du 2 janvier 2027 — lisibilité et différenciation

Guillaume juge la version encore trop monotone, mal structurée, trop petite et difficile à lire ; il demande de s'inspirer des bons logiciels existants. La cible visuelle antérieure n'est donc pas une excuse pour conserver le rendu inchangé. Le moteur, les protections, les critères métier et les sources sont inchangés.

- Une hiérarchie visuelle perceptible : titre de page fort (environ 24–26 px logiques), sections 17–19 px, texte courant 14–15 px et texte secondaire 12–13 px lisible. Le poids, l'espacement et le contraste indiquent l'importance, pas une succession de cadres identiques. Respect de l'échelle Windows et du clavier.
- Graphite évolué vers des nuances ardoise/bleu nuit, surfaces et navigation distinctes, un accent sobre pour l'action principale. Le code couleur métier (neutre, actif, réussi, vigilance, défaut) reste identique dans son sens et accompagné de mots. Les contrastes des textes utiles sur surfaces visent au moins 4,5:1 (repère de conception, pas une certification WCAG de l'application native).
- Projet : un objectif courant et une action évidente, suivi des missions historiques distinct ; formulaire et accès aux outils restent accessibles sans chercher. Structure : arborescence et libellés lisibles prioritaires, état documentaire commun annoncé une fois, preuves et détails accessibles à la demande. Missions : état, raison, vraie action et progrès contextualisé. Agents IA : identité, disponibilité et quota sourcé, détails à un clic. Outils/vérifications : chaque carte indique son utilité et une action réelle ; laisser les commandes techniques dans le diagnostic.
- Recette sur copie des vrais projets, à 960×640 et 1240×800 : lisibilité du premier écran, pas de défilement horizontal, pas de texte critique coupé, action principale et détails accessibles, comparaison des captures avant/après. Juger le ressenti et la compréhension réelle de Guillaume, pas seulement la géométrie des widgets ou le nombre de tests. Une nouvelle suite complète ne part que sur sa décision explicite.

Sources d'inspiration (principes, sans reproduction de marque) : [Fluent 2 — typographie](https://fluent2.microsoft.design/typography), [Fluent 2 — disposition](https://fluent2.microsoft.design/layout), [Linear — aperçu de projet et jalons](https://linear.app/docs/projects), [W3C — contraste](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum).

La référence graphite initiale ci-dessous reste le point de départ historique ; la palette et les tailles peuvent évoluer dans ce cadre de lisibilité, sans changer les règles métier.

Graphite : fond #191C21, surfaces #242932 / #2B313C, bordures #3A414E, sélection #354B65, accent #8DB5E5, validation #78C6A0. Segoe UI, pictogrammes linéaires cohérents, bordures fines, arrondis discrets, espacements multiples de 8 px. Couleurs d'état accompagnées de texte. Navigation latérale stable, contenu aéré mais compact, redimensionnement Windows sans texte tronqué ni chevauchement, défilement maîtrisé, clavier/focus lisibles. Pas de refonte de moteur ni d'effets décoratifs. Logo définitif différé après le 26 décembre ; ne bloque pas les essais ergonomiques.

## 6. Exécution et clôture
Claude : relire branche active et code réel (dashboard_view.py, main_window.py, scoping_view.py, missions_view.py, workspace.py, method.py, project_discovery.py, catalog_view.py et équivalents actuels). Réutiliser composants, modèles et services. Identifier les écarts puis livrer en lots ciblés : navigation et style ; Projet et ajout ; Structure ; Missions et libellés ; validation. Préserver les données existantes, décisions, sécurité, nettoyage réversible, agents, quotas, catalogue contraignant et parcours de confirmation. Ne pas modifier FICSIT AI. Ne pas refaire les validations déjà acquises sauf régression concernée.
Critères : navigation sans ambiguïté ; sélection commune ; import et nouveau projet testés ; arbre fidèle aux preuves ; huit actions accessibles et sans IA avant envoi ; missions et commandes réellement raccordées ; aucun écran cassé à taille normale/réduite ; tests de non-régression et essais réels Windows à la souris/clavier ; captures des trois écrans et de l'ajout de projet ; actualiser VALIDATION_V1.md et TASKS.md. Publier sur developpement uniquement, sans fusion main ni tag avant accord. Ne pas ajouter de fonctionnalités hors périmètre. Les imperfections non bloquantes sont documentées, pas transformées en nouveau chantier.

## 7. Réalisation du 23 décembre 2026 (1.0.0)
Interface validée en l'état par l'utilisateur.

Captures des écrans finalisés : [design/captures/](design/captures/README.md).

Écarts assumés avec les maquettes :

| Maquette | Application | Raison |
|---|---|---|
| Cartes sur deux colonnes | Deux à quatre selon la largeur | Fenêtre Windows large |
| Arbre seul | Détail de l'élément choisi à droite | Détail sans allonger l'arbre |
| Pourcentage par phase | État en toutes lettres ; barre pour les étapes de la feuille de route | Aucune mesure fiable par phase |
| Commandes en fin de page | Toujours visibles en bas de Missions | Suspendre ou arrêter sans défiler |
| Contenu illustratif | Dossier, prochain point, avancement prouvé et version analysée | Informations réelles exigées en section 3 |

Cadrage : une synthèse courte, les décisions attendues, puis le raisonnement, les critères, les hypothèses et les sources en sections dépliables. Aucun champ n'est retiré.

Indicateur d'activité commun (`widgets/pulse.py`) : un arc qui tourne tant qu'une exécution réelle est constatée, dans Missions, Projet, Demande, Agents IA, Outils, Vérifications et Nettoyage. Il s'arrête en cas de suspension, de blocage, de silence de plus de 3 minutes ou de fin, et quand l'écran n'est pas visible. Aucun autre signe animé.

Projet : l'ordre suit la situation (mission ou blocage, projet nouveau, calme) avec les mêmes composants. « Description du projet » et « Fondations du projet » sont repliées ; les fondations ne montrent que des éléments trouvés, et un manque seulement s'il compte pour ce projet.

Structure : « Repris de vos documents » et « Validé par vous » ne se confondent jamais. Une rubrique remplie est « Renseignée », jamais réalisée. L'avancement précise s'il est déclaré par les documents ou vérifié par une mission. Feuille de route renvoie à Développement, seule liste des chantiers.

Missions : après livraison, une phrase dit si le rapport est fiable ; le détail se déplie.

## Additif normatif — pilotage depuis Structure
Appliquer [PILOTAGE_INTELLIGENT.md](PILOTAGE_INTELLIGENT.md), sections 3, 5 et 6 : palette sémantique commune, états de travail et validation distincts, arborescence et progression sourcées, cartes d'actions contextuelles conformes à Projet, détail et prochaine étape. Les anciennes captures restent des références graphiques, pas une preuve de conformité fonctionnelle. Cible à réaliser et valider.

## Fondements permanents
Appliquer [UX1–UX10](FONDEMENTS_IHM.md) à toute évolution et revue de conformité ; identité graphite et références validées conservées.

## Additif UX — 31 décembre : outils opérationnels et projets polyvalents

La clarification utilisateur dans [PILOTAGE_INTELLIGENT](PILOTAGE_INTELLIGENT.md) prime sur les descriptions antérieures du clic direct. Les cartes d'actions rapides ouvrent des outils à rôle/portée précis, pas une mission automatique. Réutiliser les vues dédiées existantes (tests, nettoyage, catalogue) et les mécanismes d'analyse/rapport ; adapter le contenu du résultat à l'outil : contrôles mesurés et échecs pour Tests, éléments et aperçu des actions pour Nettoyage, état et décisions pour Dépôt, constats sourcés et limites pour Audit/Code/Documentation, mesures et hypothèses pour Optimisation, pertinence et autorisations pour Recherche d'outils. Une action globale sur le PC est explicitement distinguée de l'action sur le projet ; l'aperçu et les consentements existants restent obligatoires.

Structure reste le centre de pilotage d'un objectif, quel que soit son type. Une vue filtrée ne masque pas un état inconnu ni la couverture incomplète. Les idées se formulent en langage naturel, avec rattachement proposé et décision avant modification. Le résultat d'analyse se lit directement dans l'écran et demeure consultable depuis Structure ; n'afficher aucune réussite des conclusions lorsque seul le code préexistant a été testé. Préserver le design graphique, les composants et les états, sans nouveau moteur parallèle.

### Cycle de vie du projet : clôturer, archiver, rouvrir (décision du 31 décembre 2026)

- **Terminer** est une décision explicite de l'utilisateur sur le résultat de la version actuelle, avec une note obligatoire et l'état des preuves disponibles. Ce n'est pas un pourcentage calculé ni une preuve automatique de conformité. Les missions actives ou suspendues, propositions sans réponse et contrôles complémentaires prévus doivent être traités au préalable ; les travaux ou réserves restants peuvent être explicitement consignés, sans disparaître du référentiel.
- **Archiver** masque le projet des projets suivis et des compteurs courants, sans effacer l'entrée, les dossiers, les rapports, les brouillons, les missions ou l'historique. Aucun scan automatique du dossier archivé pour la liste de gestion. Les archives restent accessibles même sans projet actif.
- **Rouvrir pour évolution** réactive la même identité et le référentiel existant. Une note décrit le nouveau besoin si souhaité. La réouverture ne crée ni ne lance une mission, et n'efface pas les décisions antérieures. Les opérations de modification, intégration et publication exigent de rouvrir le projet.
- Les états de cycle de vie sont visibles et distincts des statuts techniques ; l'historique des décisions reste consultable dans Gérer. La clôture ne doit jamais peindre en vert une qualification absente.

### Indicateurs opérationnels d'un projet (31 décembre)

Projet et Structure partagent le même périmètre et les mêmes compteurs :
étapes feuilles de la version courante, acquises déclarées, vérifiées par une
mission, intégrées avec réserves, à vérifier ou intégrer, autres ouvertes et
état non précisé. Les travaux déclarés réalisés uniquement en simulation
ou hors essai réel restent **à vérifier** : ils ne gonflent pas l'avancement
et sont accessibles dans les filtres À vérifier et Restant. L'historique
importé est conservé sans le réécrire. Un pourcentage est affiché seulement
si le périmètre documentaire est complet, avec un nombre séparé d'étapes
prouvées par une mission sur celles recensées. Le registre d'exigences indique
explicitement sa portée ; ce n'est pas la conformité globale du logiciel.
La prochaine étape privilégie les travaux actuels, puis les vérifications
historiques nécessaires, avant une version future. Cette mesure projet
n'est pas la qualification du logiciel AI Coordinator lui-même.

Contrôles du lot local : 200/201 tests méthode/GUI réussis en suite élargie ; le seul échec de libellé (« sur 2 ») corrigé dans les deux écrans, puis les six tests ciblés réussis. Une nouvelle suite intégrale et une recette visuelle interactive restent nécessaires avant installation.


Historique : la consolidation UX du 29 décembre (`04acfd6`) conserve ses maquettes et prescriptions dans Git ; les règles actives ci-dessus et [FONDEMENTS_IHM](FONDEMENTS_IHM.md) priment lorsque les retours du 1er janvier les ont précisées.
