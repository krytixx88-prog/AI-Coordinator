# Feuille de route — archive historique

> Archive : conserver la traçabilité, ne pas utiliser comme liste de tâches actives. Voir [feuille de route actuelle](../ROADMAP.md).

## Référence commune et priorités — 1er janvier 2027

**Objectif :** rendre AI Coordinator réellement utile, compréhensible et autonome pour des projets de développement (FICSIT AI, Skali), livrables et opérations pratiques ; interlocuteur conversationnel unique, outils et IA adaptés aux tâches, résultats prouvés et décisions essentielles visibles. La restitution vocale locale vient d'abord ; le dialogue vocal et l'assistant dans les projets relèvent de J1, sans moteur parallèle.

**Révision de référence commune :** `441fede` (fusion `d4e7675`, suivi `877768f`, réparation du banc). 2 865 réussites Windows sur 2 868 identifiants, aucun échec ; protections `877768f` : 73 Windows, 71 MXC et deux exclusions attendues. Code du produit identique entre `877768f` et `441fede`. Ajustements UX en cours, RC10 installée séparément, aucune intégration distante. La prochaine livraison est un candidat combinant Projet/Structure, Paramètres et les autres ajustements de présentation ; elle sera qualifiée avant publication.

| Axe permanent | Situation consolidée au 01/01 | Preuve / résultat attendu |
|---|---|---|
| G1 Autonomie intelligente | Mécanismes de découpage, validité des exigences, relais, reprise et enchaînement développés ; preuves réelles partielles. | Deux parcours complets, contrôles indépendants et livraison sans intervention non prévue ; IA gratuite/locale quand adéquate, aucun niveau abaissé. |
| G2 Pilotage et performance | Structure contextualisée, outils directs, indicateurs, sélection et mesure de tests implémentés par étapes. S4 parallèle mesuré sur GitHub, pas sur le PC. | Indicateurs et périmètre compréhensibles, mesures comparables natives, résultats prouvés et diagnostic des échecs. |
| G3 Intelligence cumulative | Mémoire de corrections, réutilisation et invalidation contextuelle testées ; D65 évite des lectures en simulation. | Réutilisation réelle entre projets/missions autorisés, amélioration mesurée, absence de transfert non autorisé. |
| G4 Excellence logicielle | Socles UX, qualité, sécurité et tests solides ; six défauts d'usage corrigés en candidat, restitution vocale locale testée ; revue utilisateur et qualification de fusion en attente. | Un même candidat testé Windows/MXC, UX et usage réel, contrôles de protection indépendants ; voix facultative. |
| G5 Qualification opérationnelle | Priorité de clôture : 0/2 parcours Q-A à Q-I complets. Les tests techniques et missions partielles ne valent pas une qualification opérationnelle. | FICSIT AI en priorité, puis deuxième projet ou opération réelle représentative selon les critères Q-A à Q-I ; Skali ensuite. |

**Ordre de travail commun :** clarifier Projet/Structure, Missions, Agents IA/Outils et Paramètres selon leurs responsabilités ; réconcilier le profil, vérifier le relais Ollama réellement fabriqué, réunir les contributions et actualiser les preuves ; qualifier une seule version puis synchroniser developpement après accord. G5 ensuite, FICSIT AI prioritaire. M19 reste suspendue. Pas de refonte globale, pas de tests concurrents, pas de changement des cinq axes.

La liste opérationnelle se trouve dans [TASKS](../../TASKS.md), les détails dans [PLAN_COORDINATION](../PLAN_COORDINATION.md) et les preuves datées dans [VALIDATION_V1](../VALIDATION_V1.md). La présente synthèse remplace les anciennes appréciations de maturité des cinq axes ; les exigences et lots détaillés ci-dessous restent applicables.


## G3 et S4 — réutiliser les corrections vérifiées (30 décembre 2026)

La qualification Q-A à Q-I garde la priorité. Ce complément précise les lots existants après la démonstration, sans modifier ses critères. Le diagnostic facultatif reste hors du parcours des missions. L’autocorrection en cours de mission relève de la [PR 5](https://github.com/krytixx88-prog/AI-Coordinator/pull/5).

| Proposition | Point de départ sur 09406bd | Preuve à obtenir dans le lot existant |
|---|---|---|
| Mémoire collective | G3, EpisodeStore et rappel local par projet | Enregistrement puis rappel automatique entre deux missions testés en simulation. Vérifier la réutilisation par un autre agent en usage réel. |
| Décomposition adaptative | G1/S2c, _split du moteur | Retirer une ressource en cours de lot : parties écrites gardées et fichiers oubliés signalés, simulé le 1er janvier. Reste : replanifier le reste selon l’IA disponible et vérifier la couverture des exigences après réunion. |
| Laboratoire autonome | S4, I5–I7 et qualification/comparer.py pour les tests | Transposer la comparaison à deux corrections en copies isolées, mêmes entrées et contrôles cachés. Conserver la référence si le gain est incertain. |
| Anticipation | G3, analyse d’impact du [plan adaptatif](../INTELLIGENCE_ADAPTATIVE_POST_V1.md) | Rejouer les alertes sur des versions antérieures et compter défauts manqués et fausses alertes avant tout effet sur le choix des tests. |
| Capitalisation des compétences | G3/S2d, diagnostic ci-dessous | Rattacher le cas à un outil existant ou proposer une procédure paramétrée. Vérifier préconditions, contre-exemples, version et retour arrière avant toute réutilisation autorisée. |
| Autoévaluation | G2/G3, telemetrie.compare et S2a | Comparer à difficulté et qualité égales temps total, gestes humains, appels et régressions. Conserver les mesures inconnues et retirer une méthode qui régresse. |
| Jumeau numérique | G3-TRACE-01, Structure, exigences et manifestes | Relier exigence, composant, dépendance et test sur un même instantané. Modifier une dépendance et vérifier que les preuves touchées sont invalidées, les autres conservées. |

### Alimentation automatique à la livraison

Le moteur principal enregistre la dernière correction après livraison normale, avec contrôle indépendant favorable et résultat pytest positif sur la même révision. La preuve repose sur un défaut bloquant du contrôle précédent lié au fichier ou une commande en échec sur le code puis réussie avec une seule cible hors tests. Les livraisons forcées suivent une autre voie. Les cas ambigus restent hors mémoire. Le parcours d’audit conserve son écriture explicite.

La base locale conserve la cible, la nature du défaut ou une empreinte des tests, les références Git avant/après et le modèle ou l’agent. Aucun code ni journal brut ajouté par ce parcours. Les variantes automatiques distinguent les révisions Git, même si deux solutions sont équivalentes. Une base indisponible entraîne un signalement sans bloquer la livraison. Aucun rejeu de code ni changement de notation des IA.

### Rappel automatique en développement

Pour chaque lot en écriture, consulter la mémoire du projet en lecture seule sur les 32 premiers chemins distincts prévus. Examiner les 16 correspondances récentes, vérifier au plus trois fichiers dans Git et retenir au plus deux rappels. La dernière modification du fichier dans la branche de travail doit correspondre à la correction et à son parent. Une modification ultérieure invalide le rappel. La consigne reçoit seulement le chemin prévu, la révision courte et un conseil prédéfini. Les anciennes réponses et le code restent locaux. Le contrôle indépendant ne reçoit pas ce rappel. En cas de manque de place, de base absente ou d’erreur de lecture, la mission continue sans rappel. Aucun appel IA ajouté.

Validation locale du rappel sur la base 865e8d4 dans les mêmes conditions que ci-dessous, 54 tests réussis. Deux missions avec Git et SQLite réels, agents et vérifications simulés. Rappel observé dans la demande au second développeur, puis invalidé après modification. Aucun gain de quota ou de durée mesuré.

### G3, S2c et S4 — adaptation locale

- Deux corrections successives de même signature sur un chemin, chacune reliée à sa révision Git et à son parent, ajoutent une procédure de vérification au rappel existant. Les répétitions d’une même livraison ne comptent pas. Il s’agit d’une consigne, sans exécution de script issu de la mémoire.
- Le graphe des imports Python du lot signale jusqu’à quatre appelants directs ou indirects par rappel. Les imports dynamiques et les fichiers hors lot peuvent échapper à cette analyse. Aucun test retiré sur cette base.
- Après une tentative inutilisable, si tous les auteurs admissibles sont locaux, le moteur peut éviter un appel au planificateur en regroupant les fichiers Python liés, cycles compris. Deux à quatre groupes, même niveau requis, contrôle du périmètre et retour en arrière en cas de sortie du groupe. Les lots sensibles ou incertains suivent le parcours existant. Le graphe est borné à 32 fichiers et au budget de lecture existant.
- Base 505c861, Linux Python 3.12, mêmes limites que le contrôle précédent. 58 tests ciblés réussis dont quatre cas dans test_g3_adaptation.py avec Git et SQLite réels et appels simulés. Gain réel et qualification Windows/MXC à confirmer.

### Diagnostic local de récurrence

Depuis les sources, lancer `python src/core/local_history.py "chemin du projet"`. La commande lit les épisodes du seul projet. Un historique absent ou illisible produit une erreur. Zéro épisode indique un manque de données. Le rapport affiche le total et les signatures présentes sur plusieurs chemins, par identifiant du premier épisode, sans texte de correction. Plusieurs variantes appellent une comparaison. Une valeur potentiellement tronquée exige un retour à la source. Une variante unique reste à tester en isolation. Deux chemins ne prouvent ni deux missions indépendantes ni la validité d’une solution. Aucun script généré, exécuté ou partagé.

Validation ciblée sur Linux Python 3.12, base 09406bd, avec les deux imports de canaux Windows remplacés par des sentinelles qui refusent tout appel. 51 cas réussis via pytest (test_episode_candidates, test_correction_memory, test_audit_runner, test_ollama_context et trois contrôles de reprise et de preuves de test_orchestrator). Git et SQLite réels, agents et résultats de vérification simulés pour la chaîne de livraison. Windows, MXC, gain de temps et données utilisateur restent à vérifier. La dernière [CI de la base](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52724061477) était en échec.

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
| 8. Espace projet, catalogue actif et fiabilité | Développé et testé : [ESPACE_PROJET.md](../ESPACE_PROJET.md) |
| 8 bis. Fondations méthodologiques | Développé et testé, à la demande de l'utilisateur : [METHODE.md](../METHODE.md) |
| 9. Exécutable et installateur Windows | Fabriqués et essayés, choix définitif du logo après le 26 décembre : [PACKAGING_V1.md](../PACKAGING_V1.md) |
| 10. Ergonomie définitive | Réalisée et essayée, validée par l'utilisateur : [UX_UI_V1.md](../UX_UI_V1.md) |

État détaillé et preuves : [VALIDATION_V1.md](../VALIDATION_V1.md). **V1 livrée le 23 décembre 2026 (`v1.0.0`)**, avec des validations différées. Suite éventuelle : [INTELLIGENCE_ADAPTATIVE_POST_V1.md](../INTELLIGENCE_ADAPTATIVE_POST_V1.md), seulement sur accord.

Le pont MCP de `feature/local-agent-bridge` n'est pas nécessaire à cette chaîne, où l'application pilote les agents. Il reste une option pour qu'une IA distante pilote l'application.

## Qualification finale et clôture
Les conditions pour clore le développement structurel et passer à l'amélioration continue, leur statut et l'ordre des preuves restantes sont dans la [grille de qualification](../VALIDATION_V1.md#qualification-finale-du-produit). Elle guide la suite des lots existants ; aucun chantier nouveau.

**Mise à jour du 27 décembre 2026, version [1.1.0](../PACKAGING_V1.md) installée.** Qualification V1 close avec une [dérogation](../VALIDATION_V1.md#clôture-de-la-qualification-avec-dérogation-27-décembre-2026) et ses réserves. La [qualification en usage réel](../VALIDATION_V1.md#qualification-en-usage-réel) guide les prochaines missions. Choisir un lot utile sur AI Coordinator lui-même ou sur FICSIT AI selon le besoin, le risque et le quota. Réserve AppData levée : refus avant tout accès, inclus dans la rc18. Prochaine mission, sur FICSIT AI : [machine isolée](../VALIDATION_V1.md#mission-machine-isolée-résultat-du-27-décembre-2026), livrée le 27 décembre, contrôle par Codex à faire. Les points suivants restent à suivre.
1. Reprise au retour d'un quota et relais avec un travail commencé, en réel (QF5).
2. Trois missions de clôture livrées ; la troisième n'a pas atteint QF3 ni QF4. Corrigé dans la rc16, installée ; [mission 4](../VALIDATION_V1.md#résultats-de-la-mission-de-clôture-4) menée par l'utilisateur : résultat juste, mais QF4 et QF9 non atteints (D54 à D57). Corrigé avec deux constats de l'audit de Codex dans la [rc17](../VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026), installée, mission 4 intégrée. [Mission 5](../VALIDATION_V1.md#mission-de-clôture-5-préparée-le-27-décembre-2026) arrêtée volontairement à 9 h 17, sans relance ni comparaison en double. Regrouper D60, D61 et les retours QF9 ; suite sur accord : [plan consolidé](../VALIDATION_V1.md#plan-consolidé-des-corrections-avant-la-clôture-v1).
3. Chaîne à deux IA avancées avec contrôle indépendant (QF3) : [faite le 27/12](../VALIDATION_V1.md#rotation-contrôlée-par-codex-qf3).
4. Performances : [conditions révisées par l'utilisateur le 27/12](../VALIDATION_V1.md#qf10-révisé-selon-lusage-réel-décision-du-27-décembre-2026), QF10 qualifié. Très grand projet réel : à mesurer quand il se présente.
5. Enfermer aussi les IA (D44) : MXC est intégré à l'essai, désactivé par défaut, avec Claude, OpenCode et Codex ([constats](../VALIDATION_V1.md#intégration-expérimentale-de-mxc-25-décembre-2026)). Activé par l'utilisateur le 26/12, canal NVIDIA fermé ; connecteurs de Codex fermés dans la [rc15](../VALIDATION_V1.md#rc15-sécurité-et-logo-26-décembre-2026).
6. Autre PC : [reporté après la V1](../VALIDATION_V1.md#qf12-reporté-après-la-v1-décision-du-27-décembre-2026), non validé. Redémarrage du PC : fait le 26/12.

Après la V1 : [enrichissement en huit dimensions](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#enrichissement-en-huit-dimensions), audité et cadré le 24/12. Contexte, choix des IA et expériences : mécanismes existants consolidés à la demande de l'utilisateur, livrés dans la prochaine version ; le reste demande son accord. **Exigence fondamentale depuis l'origine** : [fonctionner sans abonnement Claude ni Codex](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs), lot C, démontré par paliers ; sans effet sur la V1.

## Pilotage par grands objectifs (décision de l’utilisateur, 28 décembre 2026)

Les lots et référentiels existants sont regroupés en cinq objectifs, sans nouveau chantier. Les corrections ordinaires sont traitées à l’intérieur de l’objectif, sans sollicitation ; restent soumis à accord : périmètre, protections, dépense, installation, intégration et `main`. Une livraison est significative et dite avec sa preuve : **réel**, **simulé** ou **non commencé**.

| Objectif | Contenu | Référentiels et lots réutilisés | État au 28/12 |
|---|---|---|---|
| **G1** Autonomie intelligente | asservissement, fractionnement, replanification, relais, arbitrage des IA, seuils de quota, file de missions, enchaînement | [adaptatif](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#décomposition-dynamique-des-missions--consolidation-du-28-décembre-2026), lots A à D | en cours ; chaînes réelles partielles, G5 reste à prouver |
| **G2** Pilotage et performance | avancement vérifiable, estimation temporelle, grands objectifs, validation intelligente, ressources | [programme d’excellence](../EXCELLENCE_POST_V1.md), [validation adaptative](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#validation-adaptative-et-optimisation-des-suites-de-tests-26-décembre-2026), lots A, F | en cours ; pilotage et S4 partiellement démontrés, mesure PC à confirmer |
| **G3** Intelligence cumulative | connaissance, apprentissage, anticipation, auto-amélioration | lots B, C, E | socle et adaptations développés ; preuves réelles cumulatives à consolider |
| **G4** Excellence logicielle | ergonomie, esthétique, harmonisation, accessibilité, robustesse | [UX1–UX10](../FONDEMENTS_IHM.md), [Q1–Q10](../FONDEMENTS_QUALITE_LOGICIELLE.md), D66, D65 | en cours ; technique et UX avancées, qualification commune et recette utilisateur à terminer |
| **G5** Qualification opérationnelle | scénarios complets et projets réels | lot F, [validation V1](../VALIDATION_V1.md) | 0/2 démonstrations Q-A à Q-I intégrales ; preuves techniques et partielles seulement |

**Règle transversale aux cinq objectifs, 28/12 :** [intelligence proactive, critique, créative et innovante](../EXCELLENCE_POST_V1.md#9-intelligence-proactive-critique-créative-et-innovante--décision-de-lutilisateur-du-28-décembre-2026). G1 conteste et compare, G2 mesure et borne, G3 suit et capitalise, G4 profite des améliorations démontrées, G5 qualifie sur deux projets. Documentée ; première réalisation après l’intégration de la mission 013, sans nouveau chantier.

### Suite opérationnelle à partir du 28 décembre au soir

Décision de l'utilisateur : enchaîner sans attendre entre les lots, innovation incluse ([I1–I10](../EXCELLENCE_POST_V1.md#raccordement-et-ordre)). Priorités P0 inchangées (preuves fiables, TESTS, D66/D65) ; aucun chantier nouveau.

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
| S1b (développé le 01/01/2027, prouvé en simulation) | un accord couvre les missions « suite » nommées (G1-CHAIN-01) | S1 |
| S2a | résultats mesurés par IA et travail : contrôle réussi du premier coup, corrections réussies, durée, consommation si observable, sinon « inconnue » | S1 |
| S2b | ces résultats départagent des IA équivalentes en compétence et coût, sans exclure ni promouvoir sur peu de cas | S2a |
| S2c | toutes les ressources accessibles exploitées, découpage adapté, disponibilités actualisées, IA lente relayée (détail ci-dessous) | S2a, prioritaire |
| S2d | opportunités et blocages résiduels suivis dans le registre (I1, I8) | S1 |
| S3a | décision contestable sur preuve au cadrage (I2, I3) | S1 |
| S3b | voies écartées conservées avec leur raison (I4) | S3a |
| S4 (intégré le 29/12 ; gain mesuré sur GitHub le 01/01/2027, à refaire sur le PC) | validations plus rapides à fiabilité égale, détail ci-dessous (I5–I7) | S1 |
| S5 | D65 : fondations conservées après correction | S1 |
| S6 | qualification sur un second projet, sans Git (I9, I10) | S1b à S4, installation |

**Qualifier les autres IA** (Antigravity, OpenCode, Ollama) : sur des travaux utiles, d'abord lecture, vérification et documentation, puis écritures bornées à contrôle indépendant. Un niveau ne s'élève que sur résultats ; aujourd'hui rien ne prouve qu'elles font le travail avancé. Claude et Codex restent pour ce qui l'exige. Aucun appel ajouté uniquement pour mesurer.

#### S4 avant S2 et S3 (décision de l'utilisateur, 28 décembre, 22 h)

Leviers : sélection des tests selon les fichiers touchés, groupes parallèles, réutilisation d'une preuve dont la version, les entrées et l'environnement n'ont pas changé, suppression des passages redondants. La suite complète reste exigée aux jalons et changements critiques ; aucun essai désactivé ni seuil modifié.

Objectif : **5 minutes**, puis **2 minutes** seulement sans perte de fiabilité (non démontré). Comparaison sur les mêmes essais et la même version, trois passages, défauts semés tous détectés. Points de départ du 28 décembre, non comparables entre eux : 1 480 s dans l'application (vérification de S1, enceinte, série) ; 468 s hors enceinte, 996 fonctions d'essai, 30 groupes, 8 à la fois.

**Comparaison série et parallèle : mesurée le 1er janvier 2027 sur les machines gratuites de GitHub, à refaire sur le PC.** Quatre cœurs, quatre groupes, 2 407 essais, commande de l'application, rc10 plus les corrections ci-dessous. Chaque passage est une enceinte ou une copie neuve ; trois passages par mode dans l'enceinte et six hors enceinte, puis un ou deux par mode avec trois défauts semés ; gain calculé sur les médianes.

| Conditions | Série | Parallèle | Gain | Résultats identiques |
|---|---|---|---|---|
| Windows 11 ARM, dans l'enceinte | 311 à 316 s | 143 à 166 s | 2,1 fois | oui, identifiant par identifiant ; défauts tous vus |
| Windows Server 2022, hors enceinte | 2 275 à 2 787 s | 1 406 à 1 727 s | 1,7 fois | un essai échouait en série seulement, corrigé ensuite (confirmation : 53164065671) ; défauts tous vus |

Ce que ces chiffres ne disent pas :

- **Dans l'enceinte, 747 essais sur 2 407 échouent sur cette machine.** Au moins une partie parce que Git n'y crée pas de dépôt (`unable to create directory for …/.git/HEAD`) : la durée est donc sous-estimée. Le PC peut se comporter autrement ; à vérifier.
- **Objectif de 5 minutes : non atteint hors enceinte.** Les passages sous 300 s dans l'enceinte ne comptent pas, pour la raison ci-dessus. Sans répartition par durées connues, un groupe porte 1 382 à 1 694 s et un autre 564 à 719 s. Huit fichiers font les deux tiers du temps, et `test_enclosure.py` ou `test_reliability.py` dépassent seuls 300 s en série : ajouter des groupes ne suffira pas, il faut découper ou accélérer ces fichiers.
- **La limite de 1 200 s par commande est dépassée dans les deux modes sur Windows Server.** Elle a été levée pour cette mesure seulement ; `comparer.py` la garde et conclurait « non mesuré » sur une machine aussi lente.
- **Validation GitHub.** Huit machines au lieu de quatre : 12 minutes au lieu de 19, mêmes 2 504 essais, mêmes 2 échecs connus ([53163880111](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/53163880111)). Une mesure de chaque. Les groupes vont de 82 à 642 s : une meilleure répartition gagnerait encore. Le réglage par défaut reste à quatre.

**Ce que la mesure a fait trouver**, corrigé hors de `src/security/` :

1. `addopts = -q` dans `pytest.ini` masquait les identifiants : depuis le 29 décembre (`3fa1533`), l'application ne lançait jamais ses propres essais en parallèle.
2. Quatre noms d'essais ressemblaient à un secret et étaient masqués à la collecte : vérification dite incomplète, puis tout repris en série.
3. `comparer.py` ne pouvait pas conclure : un défaut semé n'était couvert par aucun essai lancé, et l'enceinte ne pouvait pas écrire dans le dossier du passage en série (Python 3.12.4 et suivants).
4. `EpisodeStore` laissait ses connexions au ramasse-miettes : le fichier était réécrit à un moment imprévisible. `test_truncated` échouait à chaque passage en série, jamais en parallèle.

Reste, avec accord car dans `src/security/groupes.py` : lire les identifiants collectés sans dépendre du `-q` du projet ni du masquage, pour que les points 1 et 2 ne touchent aucun autre projet.

Preuves : exécutions [53155220947](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/53155220947), [53158911164](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/53158911164) et [53164065671](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/53164065671) ; banc temporaire dans l'historique (`d399957`, `4eeb2c8`). Sur le PC, depuis la racine du dépôt (résumé dans `%USERPROFILE%\.ai-coordinator\qualification\comparaison-<date>\resume.json`) :

    python qualification/comparer.py --commit <commit>

Cet outil alterne trois passages de chaque mode, une enceinte par passage, puis un passage de chaque mode avec trois défauts semés dans le clone. L'objectif n'est dit « atteint » que si les trois passages parallèles durent chacun 300 s au plus et que la fiabilité est intacte. Avec `AI_COORDINATOR_ENCEINTE=mxc`, les groupes refusent ce mode : « non mesuré ».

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

Renforce l'[indépendance envers les fournisseurs](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs) ; aucune dépense ni contournement d'une limite de fournisseur.

| Attendu | Déjà dans le code | Manque | Lot et critère vérifiable |
|---|---|---|---|
| Basculer sur quota, panne, échec répété, inadéquation | relais entre IA et modèles, travail partiel transmis | coordinateur remplacé en cours de mission non éprouvé | S1 : coordinateur coupé, la mission continue avec un autre |
| Basculer sur lenteur excessive | arrêt après un long silence | relais d'une IA plus lente que d'habitude développé et simulé le 1er janvier, non éprouvé en réel | S2 : lenteur mesurée par type de travail, relais sans perdre le travail |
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

Une démonstration réussit si les neuf critères sont prouvés ; la reproductibilité exige une **deuxième réussite** sur un autre objectif. Chaque démonstration consigne dans [VALIDATION_V1](../VALIDATION_V1.md) : résultats, durées, consommations, interventions humaines, incidents et corrections. Un développement fait à la main par un superviseur ne compte pas comme preuve.

### État au 29 décembre, 1 h

Non démontrée. Constats : la file ne démarrait pas après une mission close (version antérieure), puis le redémarrage mettait en pause les missions en attente (corrigé, non installé) ; le relancement et l'installation ont demandé des gestes du superviseur ; sans Claude ni Codex, la sélection ne trouve personne pour un travail courant ou avancé ; aucune mission livrée sans eux.

### État au 1er janvier 2027

**Qualification opérationnelle G5 : 0/2.** La reprise et l'enchaînement ont été corrigés et prouvés en simulation. Sur le PC, des essais réels partiels ont livré une première mission fictive gratuite, cadré et lancé sa suite automatiquement puis repris cette suite après fermeture ; le second résultat est resté suspendu au contrôle indépendant avancé. Un vrai défaut FICSIT a été corrigé sur copie et les tests et l'oracle privé réussissent, sans livraison ni intégration. Le cadrage complet et deux démonstrations Q-A à Q-I sur des objectifs distincts restent à prouver. [Détails et preuves](../VALIDATION_V1.md), [protocole intégral](../DEMONSTRATION_AUTONOMIE.md). Les constats du 29 décembre restent historiques.

### Anomalies préexistantes, suivies jusqu'à leur résolution

| Anomalie | Cause établie | Résolution prouvée attendue |
|---|---|---|
| Gitleaks en échec | faux jeton écrit d'un seul tenant dans le test de masquage | contrôle réussi sur fichiers et historique ; une seule exception, pour ce commit. Revérifié le 01/01/2027 : aucune fuite, fichiers et historique complet |
| Ruff en échec (160 remarques) | 138 outils de test réimportés, 22 imports ou variables inutiles | zéro remarque, suite complète réussie. 18 remarques étaient revenues ; retour à zéro le 01/01/2027 (règles `E9,F` de l’application) |
| Rapport de mission peu lisible (D66) | détails techniques mêlés au résumé | résumé compréhensible, anomalies explicites, détails dépliables. Développé le 01/01/2027, prouvé sur missions simulées (`tests/test_rapport.py`) ; à confirmer sur une mission réelle |

### Déploiement autonome d'AI Coordinator — décision du 29 décembre 2026

Planifié après les deux démonstrations Q-A à Q-I, dans M4 existant : [cycle de vie autonome et déploiement maîtrisé](../MAINTENANCE_INTELLIGENTE.md#m4--cycle-de-vie-autonome-et-déploiement-maîtrisé-décision-utilisateur-29-décembre-2026). Audit et réutilisation de l'installation existante, artefacts vérifiés, politique explicite révocable, sauvegarde, installation en fenêtre sûre, redémarrage, reprise et restauration automatique. Aucun changement de priorité ni autorisation immédiate de déploiement. La politique M4, une fois explicitement activée, constitue l'exception bornée à l'approbation individuelle d'installation décrite dans les référentiels historiques ; toutes les autres protections restent applicables.

## Trois priorités après la qualification V1
**Décision de l'utilisateur, 27 décembre 2026 : planifié, non démarré.** **Complété le même jour : TESTS, avec l'intelligence de validation, est P0**, à la demande de l'utilisateur ; IA reste majeure. Aucun effet sur la qualification. **Détail et séquence : [programme d'excellence](../EXCELLENCE_POST_V1.md).** Ces priorités précisent les [lots A à F existants](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#ordre-proposé-après-v1), sans les remplacer : pour éviter la confusion des lettres, elles s'appellent ici DOC, TESTS et IA.

| Priorité | Contenu | Où c'est déjà décrit | Point de départ mesuré le 27/12 |
|---|---|---|---|
| **IA** (C de l'utilisateur), **majeure** ; D66 en P0 | Choisir selon compétence démontrée, disponibilité, coût, quota, rapidité et complémentarité ; supprimer toute dépendance évitable à un fournisseur. [Même logique pour les agents et les outils](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#même-logique-pour-les-agents-et-les-outils-spécialisés) | Lot C : [moteur d'arbitrage](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#7-moteur-darbitrage-évolutif-des-ia) et [indépendance](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#indépendance-vis-à-vis-des-fournisseurs) | Constat historique du 27/12 : niveau avancé réservé à Claude et Codex ; hors d'eux, seul OpenCode écrit ; compétence alors déclarative. Voir le suivi de simplification du 29/12 pour les mécanismes présents sur rc8, non encore qualifiés de bout en bout. |
| **TESTS** (B), **P0** : intelligence de validation et optimisation des tests | Choisir les contrôles selon le changement réel, réutiliser les preuves encore valables, dire pourquoi un test est relancé, ne plus relancer un dépassement avec la même limite ([D67, fait](../VALIDATION_V1.md#d67-corrigé-après-la-v1-27-décembre-2026)) ; auditer pertinence, couverture, redondance, structure, durée et détection réelle des régressions, puis optimiser ; supprimer la saisie manuelle de la commande de tests, l’application la trouvant et l’essayant elle-même (rattaché le 27/12, voir [D64](../PLAN_COORDINATION.md)) | Lots A, B, D et F : [validation adaptative](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#validation-adaptative-et-optimisation-des-suites-de-tests-26-décembre-2026) ; mesures : [PERF_RC17](../archives/PERF_RC17.md) | 755 fonctions de test, environ 14 000 lignes ; suite entière d'environ 26 min par mode à la rc17 ; couverture inconnue |
| **DOC** (A) ; D65 en P0 | Réduire les redondances, séparer référentiels actifs et archives, garder toutes les exigences, décisions et preuves | Nouveau ; règle « une seule fois » d'[AGENTS](../../AGENTS.md) | 39 documents, environ 101 000 mots, dont 38 000 dans VALIDATION_V1 et 14 000 dans PLAN_COORDINATION |

### Critères de réussite
Seuils proposés, à confirmer par l'utilisateur après la première mesure ; ils ne seront pas abaissés pour réussir.

| Priorité | Réussi si | Refusé si |
|---|---|---|
| **IA** | Pour chaque nature de travail (cadrage, réalisation, contrôle, correction), au moins une IA hors Claude et Codex réussit un contrôle caché ; une mission utile complète livrée sans eux ; Claude, puis Codex, puis les deux coupés : aucune mission bloquée si une autre IA démontrée est libre ; chaque choix expliqué ; chaque ressource compatible, accessible et autorisée est raccordée, ou l'intervention qui manque est affichée ; 0 € hors abonnements. Détail : [exigences du 27/12](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#exigences-de-lutilisateur-pour-le-lot-ia-27-décembre-2026) | Une IA est écartée seulement parce qu'elle est peu connue ; un travail à risque est livré sur le seul avis d'une IA peu connue ; baisse de qualité non dite ; protection contournée |
| **TESTS** | Défauts volontaires semés dans chaque module sensible : la suite optimisée en détecte au moins autant que l'actuelle ; durée de la suite entière réduite d'au moins 30 %, mesurée trois fois dans les mêmes conditions, avec et sans MXC ; chaque test retiré a un équivalent nommé | Un seul défaut n'est plus détecté ; test supprimé ou seuil abaissé pour gagner du temps |
| **DOC** | Inventaire des exigences, décisions et preuves fait avant : 100 % retrouvées après, dans un document actif ou une archive liée ; chaque sujet n'a qu'une référence active ; documents actifs réduits d'au moins 40 % en mots ; aucun lien cassé ; contexte lu par une mission de même nature en baisse | Une exigence, décision ou preuve perdue ou reformulée ; texte de l'utilisateur modifié |

### Réalisation
- **Par AI Coordinator lui-même**, en missions isolées sur son propre dépôt, avec contrôle caché écrit avant et contrôle par une IA qui n'a rien écrit lorsqu'elle est disponible. Intégration sur accord de l'utilisateur.
- **En parallèle** : les trois audits de départ, en lecture seule et indépendants. Ensuite, une mission par groupe de fichiers : DOC sur `docs/`, TESTS sur les fichiers de test, IA sur la sélection. IA livre avec ses propres tests ; TESTS ne touche pas ceux d'un module en cours de modification.
- **Ergonomie, après la V1** : [aide pédagogique cyan](../FONDEMENTS_IHM.md#aide-pédagogique-cyan) sur tous les écrans et [page Paramètres](../FONDEMENTS_IHM.md#page-paramètres) en trois catégories, avec les tableaux Agents IA et Outils du lot IA, pour ne pas reprendre deux fois les mêmes pages.
- **Exécution, après la V1** : [exploitation intelligente de Git](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#exploitation-intelligente-de-git-27-décembre-2026), rattachée aux lots A, B, D et F. Elle sert les trois priorités ci-dessus : IA pour choisir qui écrit et qui relit, TESTS pour ne pas rejouer inutilement.
- **Ordre en cas de concurrence** (quota, PC occupé, mêmes fichiers) : TESTS (P0) d'abord, puis IA. Missions : D67 (faite), puis D66, puis D65, ordre confirmé par l'utilisateur le 27/12 ; D65 comprend D68 (analyses volumineuses fractionnées, réponses incomplètes récupérées) ; chaque départ demande son accord. Jamais deux suites lourdes ensemble.
- **Limite connue** : dans l'enceinte, 212 tests d'AI Coordinator échouent déjà avant toute modification. TESTS devra traiter ce point, sinon ces missions ne valent que par comparaison.
- **Continuité, 28/12** : [décomposition dynamique des missions et capacités d'autonomie](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#décomposition-dynamique-des-missions--consolidation-du-28-décembre-2026), rattachées aux lots existants ; non démarré.
- **Première preuve de IA, acquise le 27/12** : [mission utile livrée sans Claude ni Codex](../INTELLIGENCE_ADAPTATIVE_POST_V1.md#première-mission-utile-sans-claude-ni-codex-27-décembre-2026).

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
[R1–R6 — référentiel de pilotage intelligent](../PILOTAGE_INTELLIGENT.md) : sélection des sources, manifeste, réutilisation, compréhension structurée, pilotage et états cohérents, validation réelle. Cible actée, réalisation non attestée. Suspendre les enrichissements post-V1 jusqu'à mesure de l'utilité ; conserver les validations différées et versions publiées.

## Consolidation des fondements IA
Appliquer la grille [F1–F10](../FONDEMENTS_ORCHESTRATION_IA.md) aux lots existants. R1–R6 restent prioritaires ; audit code/preuves avant attribution des écarts aux lots opérationnels ou post-V1 déjà prévus. Aucun nouveau chantier autonome ni validation implicite.

## Consolidation IHM
Appliquer [UX1–UX10](../FONDEMENTS_IHM.md) aux lots existants R5/R6 et à la clôture Windows de PLAN_COORDINATION. Audit des écarts avant correction, aucune refonte ni chantier concurrent.

## Consolidation qualité logicielle
Appliquer [Q1–Q10](../FONDEMENTS_QUALITE_LOGICIELLE.md) aux lots existants et à la clôture Windows de PLAN_COORDINATION. Auditer et mesurer avant correction ; aucun chantier concurrent ni refonte implicite. Stabiliser les trois socles F1–F10, UX1–UX10 et Q1–Q10.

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

### S4 — relais local sur attente GitHub Actions

Depuis les sources Windows du dépôt, lancer une surveillance ponctuelle avec `python qualification/comparer.py --relais-s4`. Elle identifie automatiquement la validation publique du HEAD local. Un identifiant peut suivre l’option. Aucun service permanent ni tâche au démarrage. Le mode de comparaison série/parallèle reste inchangé.

- GitHub est consulté par GET sans jeton, sans relance, annulation ni création de runner. Par défaut, la file est surveillée jusqu’à cinq minutes d’attente cumulée (objectif S4 repris comme seuil initial, réglable avec `--attente-s`). Une validation déjà démarrée garde la priorité. Un workflow « in_progress » peut néanmoins être en attente de machines : si le plan a réussi, tous les jobs Windows de la même tentative sont identifiés, encore en file et aucun n’a commencé, la surveillance mesure cette attente continue avant un éventuel relais ; une nouvelle tentative ou un changement des jobs remet le compteur à zéro. Si seul le plan est visible, la surveillance continue au plus cinq minutes sans compter ce temps comme attente des workers et sans autoriser de relais. Une liste incomplète ou un job Windows déjà commencé ne déclenche aucun relais. Un échec distant reste visible. Une réussite distante exige le rapport de couverture des identifiants. Une pull request exécutée par le workflow sans ref de checkout explicite vérifie la révision de fusion GitHub, pas nécessairement le HEAD local ; sa réussite reste visible mais la preuve du HEAD est non confirmée tant que la trace du checkout n’est pas rapprochée ([documentation GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)).
- En cas d’attente prolongée, vérifier la révision, le verrou local et les missions actives dans la base par défaut. Cloner le commit en temporaire, sélectionner les tests pytest du dernier changement avec le sélecteur existant et utiliser le confinement configuré. Le poste occupé ou une révision incompatible empêchent le départ. Aucune exécution sans enceinte. Un poste occupé au départ nécessite de relancer la surveillance à sa libération.
- Pendant le relais, vérifier chaque minute la reprise distante et les missions. Seul le processus facultatif du relais reçoit la demande d’arrêt. Un chevauchement reste possible entre deux lectures. Les mesures locales réutilisables sont conservées sous `~/.ai-coordinator/qualification/relais-s4` par révision, commandes et environnement. Une réussite locale ne valide ni le rapport Windows distant ni la fusion. Le relais rend le résultat local et quitte, GitHub poursuit son exécution.
- 93 tests ciblés réussis dont 20 pour le relais. Qualification de la branche sur Linux Python 3.12 avec sentinelles pour les imports Windows. Git temporaire et SQLite réels, états GitHub et exécution confinée simulés dans les tests de relais. Découverte réelle du run 52809617729 pour 505c861 en lecture seule. La qualification Windows/MXC et les gains de durée restent ouverts.
