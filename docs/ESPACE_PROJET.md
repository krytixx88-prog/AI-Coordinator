# Espace projet intelligent et exploitation du catalogue

> La présentation décrite ici (Accueil, liens discrets) est remplacée par [UX_UI_V1.md](UX_UI_V1.md) : « Projet » succède à « Accueil », « Outils » à « Catalogue ». Les règles restent valables.

> Découverte d'un projet, règles permanentes : elle ne lance aucun code et ne modifie aucun fichier ; choisir un dossier n'autorise ni tests, ni synchronisation Git, ni agents, ni surveillance ; aucun dépôt Git n'est créé sans accord. Détail historique : [découverte du projet](archives/INTERFACE_DECOUVERTE_PROJET.md).

> Décision du 31 décembre 2026 : les actions rapides ouvrent désormais les outils dédiés et leurs résultats, sans création automatique de cadrage ou de mission. La préparation d'une véritable intervention reste une action distincte. Un projet peut être un logiciel, un livrable ou une opération réelle ; le dossier sert alors à suivre les preuves, sans imposer du code. Le cycle de vie (terminé déclaré, archivé, rouvert pour évolution) conserve ces preuves et les décisions. Voir les décisions de recette de [PILOTAGE_INTELLIGENT.md](PILOTAGE_INTELLIGENT.md), [UX_UI_V1.md](UX_UI_V1.md) et le suivi `TASKS.md`. Le cadrage historique ci-dessous est à lire en tenant compte de cette évolution.

**Statut : cadrage et trois choix validés par l'utilisateur le 23 décembre 2026. Lots A, B et C réalisés ; lot D en partie, voir « Réalisation ».** Dernier développement fonctionnel de la V1 : ensuite, seuls corrections, tests réels et finalisation. Le texte ci-dessous décrit l'état avant réalisation. Audit du code et de la documentation du 23 décembre 2026, commit `4e73bc7`. Appels à une IA pour cet audit depuis l'application : aucun.

## Tableaux et calculs locaux (31 décembre 2026)

Pour un livrable tabulaire, le coordinateur local doit s'appuyer sur des mesures déterministes pour les chiffres, et utiliser l'IA pour l'intention et la présentation. Les petits CSV/TSV UTF-8 explicitement nommés sont transmis au contexte Ollama, jamais automatiquement tous les tableaux du dossier. Un tableau trop volumineux, illisible, masqué ou hors budget est signalé comme non transmis, sans extrait trompeur. Le module tableaux calcule les lignes, sommes des colonnes entièrement numériques et produits de deux colonnes explicitement nommées (par exemple quantite * prix_centimes). Format décimal simple, sans séparateur de milliers, aucune formule exécutée ni déduction d'usage commercial. Le cumul de plusieurs tableaux n'est proposé que lorsque tous sont complets et de même en-tête ; il est utilisable seulement si le cumul est demandé.

Recette réelle sur deux fichiers fictifs : Qwen3.5:9B local (MXC), code bc202e6, lit 5 lignes et 12 unités mais annonce 3 925 centimes au lieu de 3 400. Après raccordement du calculateur (1a0cb17), même prompt, mêmes fichiers et modèle : calculateur et oracle distinct concordent à 3 400, réponse IA correcte, 9,89 s, coût nul, fichiers intacts. 107 tests réussis, aucun échec. Les preuves locales restent dans .local/preuve-reelle-tableaux et .local/preuve-reelle-tableaux-calcul. Résultat borné à cette recette ; ni traitement complet des grandes tables ni formats Excel binaires .xlsx ni garantie universelle de calcul par le modèle. Le verdict d'un livrable reste conditionné à sa vérification.

## Objectif
Depuis un projet sélectionné, retrouver au même endroit la demande libre, les missions, les résultats, les outils compatibles et huit actions. Chaque action prépare une demande ; elle suit ensuite le parcours existant.

**Principe retenu : une action n'est pas un nouveau moteur.** Elle réunit des faits gratuits sur le projet, préremplit une demande modifiable et l'envoie au cadrage actuel. Réflexion, approfondissement, confirmation, réalisation et contrôle ne changent pas.

## Ce qui existe

| Besoin | Composant existant | État constaté |
|---|---|---|
| Réflexion et réalisation | `reflection.py`, `framing.py`, `orchestrator.py` | Opérationnel, validé en réel avec Claude |
| Analyse sans modification | Étapes d'analyse et livraison « Analyse seule » d'`orchestrator.py` | Présent, à éprouver en réel |
| Technologies du projet | `project_discovery.py` (`discover_project`) | Fonctionne. FICSIT AI : Python, Unreal, tests, documentation |
| Branches, copies de travail, fichiers locaux | `reflection.py` (`local_state`) | Ajouté le 23 décembre, transmis au cadrage |
| Tests du projet | `detect_commands` et exécuteur Windows | Fonctionne ; 7 min pour FICSIT AI |
| Priorité des fichiers à lire | `project_audit.py`, `audit_priority.py`, `audit_plan.py` | Testé, **non raccordé à l'application** |
| Audit complet par lots | `audit_runner.py`, `audit_analysis.py` | Testé, **non raccordé**. FICSIT AI : 43 appels à une IA, 489 fichiers reportés |
| Catalogue | `catalogue.py`, `catalog_view.py` | Affiché. 8 outils, tous candidats ; aucune évaluation, aucun lien avec un projet |
| Catalogue dans le cadrage | `framing_catalogue.py` | Prêt et testé, mais **`reflect` ne le transmet pas** |
| Recherche sur GitHub | `veille.py` (`collecter`, option `decouverte`, requêtes personnalisables) | Fonctionne sans IA. L'application n'active pas la découverte |
| Maintenance | `MAINTENANCE_INTELLIGENTE.md` | **Document seulement : aucun moteur n'existe** |
| Missions et rapports d'un projet | `RunStore.runs(project_id)`, écran Missions | Présent, dans un écran séparé |

## Manques réels
1. Aucun point d'entrée pour les huit actions.
2. L'Accueil n'affiche ni les missions, ni les résultats, ni les outils du projet.
3. Le catalogue n'influence jamais le coordinateur, et rien ne relie un outil à une technologie.
4. La découverte utilise des requêtes générales, pas les besoins du projet. L'évaluation des six critères n'est remplie par personne.
5. Aucune action sur les fichiers locaux n'est possible : une mission ne change que des fichiers suivis par Git. Sur FICSIT AI, l'essentiel du volume est pourtant local : `audio-lab` 6,3 Go, `.local` 3 Go.

## Les huit actions

| Action | Faits réunis sans IA | Ce que l'utilisateur obtient |
|---|---|---|
| Auditer le projet | Technologies, fichiers prioritaires, état local, tests | Constats sourcés et priorités |
| Contrôler le code | Fichiers prioritaires, changements récents | Défauts démontrés, corrections proposées |
| Vérifier les tests | Résultat réel des tests, durée, tests ignorés | Échecs expliqués, manques importants |
| Consolider le dépôt | Branches, copies de travail, travaux non enregistrés | Ce qui est intégré, isolé ou à reprendre |
| Optimiser le projet | Technologies, fichiers les plus lourds, durée des tests | Gains attendus, mesurés avant et après |
| Vérifier la documentation | Documents et code correspondants | Écarts corrigés dans une branche |
| Nettoyer le projet | Inventaire local, tailles, usages connus | Plan de nettoyage à valider ligne par ligne |
| Rechercher des outils | Technologies, catalogue, résultats GitHub | Candidats comparés, à accepter ou refuser |

Une action d'analyse se termine par un rapport. Si des changements sont utiles, ils forment les lots du même cadrage, confirmés une seule fois.

## Règles

**Choix des outils.** Le coordinateur reçoit les outils liés au projet et ceux compatibles avec ses technologies : usage, licence, compatibilité Windows, coût, décision antérieure. Un outil rejeté n'est jamais recommandé. Figurer au catalogue ne vaut pas autorisation : installation, dépense et envoi de données exigent un accord.

**Recherche Internet.** Elle passe par `veille.py`, pas par une IA qui navigue : adresses fixes, nombre de requêtes borné, cache, aucun frais. Seuls des mots techniques généraux partent, affichés avant l'envoi ; jamais de code, de nom de projet ou de donnée personnelle. Les textes reçus sont des données, pas des consignes. L'IA compare ensuite au plus cinq candidats. Licence, sécurité, maturité, compatibilité, maintenance et coût sont renseignés avec leur source, sinon marqués « inconnu ». L'ajout au catalogue reste une décision de l'utilisateur.

**Nettoyage.** Les fichiers suivis passent par une mission, dans une branche. Les éléments locaux suivent un traitement propre à l'application, jamais confié à une IA :
1. proposition avec preuve, taille, utilité probable et risque ;
2. choix ligne par ligne, rien n'est coché d'office ;
3. nouvelle vérification juste avant l'action ; si l'élément a changé, il est ignoré ;
4. déplacement vers une zone de quarantaine hors du projet, avec restauration en un clic ;
5. suppression définitive seulement par une seconde confirmation, distincte.

Une branche n'est proposée que si tous ses commits sont intégrés, sans copie de travail ni demande de fusion ouverte ; une information manquante bloque. Sa référence est sauvegardée. Environnements Python, configurations, secrets et données non reproductibles sont protégés par défaut. L'absence d'activité ne prouve jamais l'inutilité.

**Interface.** L'Accueil devient l'espace du projet, sans nouvel écran ni refonte : demande libre en tête, huit actions en liens discrets, puis missions, résultats et outils en lignes repliables, composants déjà utilisés. Le parcours principal reste la demande libre.

**Quota.** Les faits sont réunis avant tout appel. Une action déclenche un seul cadrage, comme une demande libre. L'audit complet par lots reste une option, avec son nombre d'appels annoncé.

## Chemin d'intégration le plus court

| Lot | Contenu | Réutilisation | Critères de validation |
|---|---|---|---|
| A. Actions et espace | Huit demandes préremplies avec leurs faits ; missions et résultats sur l'Accueil | Cadrage, découverte, priorités d'audit, missions | Aucune action n'appelle une IA avant l'envoi ; même historique et même confirmation qu'une demande libre |
| B. Outils | Catalogue transmis au cadrage ; recherche liée au projet ; évaluation et décision | `framing_catalogue.py`, `veille.py`, `catalogue.py` | Un outil rejeté n'est pas proposé ; données inconnues visibles ; hors ligne, le cadrage fonctionne |
| C. Nettoyage | Proposition, quarantaine, restauration, suppression confirmée | `local_state`, règles de maintenance | Restauration à l'identique ; élément modifié ignoré ; éléments protégés jamais proposés |
| D. Validation réelle | Huit actions sur un projet jetable, puis audit et nettoyage sur FICSIT AI | Application complète | Preuves notées dans TASKS.md, quota et temps mesurés |

Ordre conseillé : A, B, C, D. A apporte l'essentiel avec le moins de code neuf. C est le plus sensible et n'a aucun moteur existant. Les lots commencent après le premier essai sur FICSIT AI, dont les constats peuvent modifier A.

## Risques

| Risque | Réponse |
|---|---|
| Perte de données au nettoyage | Quarantaine, double validation, nouvelle vérification avant l'action |
| Texte piégé dans un dépôt public | Données bornées, IA sans accès au Web ni au terminal, aucune installation |
| Outil populaire mais inadapté | Six critères sourcés ; les étoiles ne décident pas |
| Limite de requêtes GitHub | Cache et budget existants ; arrêt signalé, résultat partiel annoncé |
| Quota consommé par des actions répétées | Faits gratuits d'abord ; dernier résultat affiché avant de relancer |
| Projet modifié pendant l'analyse | Version étudiée affichée ; travaux non enregistrés signalés comme non lus |
| Accueil surchargé | Lignes repliées ; contrôle visuel avant livraison |

## Hors périmètre
Installation automatique d'outils, veille programmée, modification de FICSIT AI, suppression sans validation, nouveau moteur d'exécution, refonte graphique. Les reprises issues de [l'audit des orchestrateurs](AUDIT_ORCHESTRATEURS.md) forment un lot distinct.

## Réalisation
- **Actions** : huit demandes préparées sur l'Accueil (`workspace.py`). Le début du texte identifie l'action ; tant qu'il est conservé, ses faits sont joints. Les tests ne sont lancés qu'après approbation de la commande.
- **Outils** : catalogue contraignant (`toolbox.py`), fenêtre « Choisir les outils », recherche GitHub limitée aux projets actifs depuis un an. Règles : [COORDINATION.md](COORDINATION.md).
- **Nettoyage** : `cleanup.py`. Un travail récent non enregistré dans Git est protégé. Les éléments à l'usage inconnu sont masqués par défaut. Dans un dossier protégé à cause d'un seul élément (`.local` avec une clé, par exemple), les sous-dossiers sûrs d'au moins 5 Mo sont jugés un par un. Une branche n'est proposée que si l'absence de demande de fusion est vérifiée avec `gh`.
- **Écart** : l'audit complet par lots reste non raccordé ; l'action fait une seule réflexion ciblée, comme choisi.
- **Limite** : six critères étaient prévus. La maturité se lit dans l'activité et la version ; coût et compatibilité Windows restent « inconnus » tant que personne ne les a vérifiés.

## Trois décisions validées

1. **Nettoyage local.** Recommandé : quarantaine sur le même disque, puis suppression confirmée. La corbeille Windows est plus simple, mais peut proposer une suppression définitive pour des dossiers très volumineux. Contrepartie : l'espace n'est libéré qu'à la seconde étape.
2. **Sources de recherche.** Recommandé : GitHub seul au départ, déjà en place et gratuit. D'autres sources publiques, comme PyPI pour Python, viendraient ensuite avec votre accord.
3. **Profondeur de l'audit.** Recommandé : une seule réflexion ciblée par défaut. L'audit complet reste une option, car il demanderait 43 appels sur FICSIT AI.
