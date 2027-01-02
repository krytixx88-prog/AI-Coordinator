# Démonstration d'autonomie Q-A à Q-I

Critères : [ROADMAP](ROADMAP.md#qualification-opérationnelle--priorité-absolue-décision-de-lutilisateur-29-décembre-2026). Préparée le 1er janvier 2027. **Les deux démonstrations intégrales ci-dessous restent non exécutées (G5 : 0/2).** Des démonstrations réelles partielles sur copies ont été réalisées ; voir [VALIDATION_V1](VALIDATION_V1.md). Les mesures ci-dessous viennent d'une copie Linux de FICSIT AI, `developpement` `08a3904` : à relire sur le PC avant le départ.

## Objectif 1 : une suite de tests qui dit la vérité

Constat mesuré : `python -m pytest -q`, la commande de `test.bat`, s'arrête avant le premier test. Deux fichiers s'appellent `test_terrain.py` (`tests/` et `tests/planner/`), d'où deux erreurs de collecte. Par ailleurs, `docs/CAHIER_DES_CHARGES_DRONE.md` cite `src/ficsit_ai/factory_blueprint.py`, qui n'existe pas.

Demande à saisir telle quelle, projet FICSIT AI, case « Enchaîner aussi les missions suivantes annoncées » cochée :

> La commande `python -m pytest -q` de FICSIT AI s'arrête avant le premier test. Rends la suite complète de nouveau utilisable sans supprimer ni désactiver aucun test. Ajoute ensuite un contrôle automatique qui empêche ce problème de revenir et qui signale tout chemin de fichier cité dans la documentation active mais absent du dépôt. Termine en corrigeant la documentation et TASKS.md pour qu'ils décrivent l'état réel. Découpe toi-même ce travail en missions successives, chacune livrable et vérifiable seule.

La demande n'impose pas d'IA gratuite. Ce cadrage est classé au niveau avancé, qu'aucune IA gratuite n'a : avec cette exigence, l'application refuserait avant tout appel. Claude ou Codex cadre donc l'objectif, et Q-E se prouve sur une mission suivante. Sans eux, seule une mission dont tous les lots sont « simple » et testés peut être livrée, avec deux IA gratuites distinctes : OpenCode est nécessaire en plus d'Ollama.

L'application propose d'elle-même une commande en deux parties qui contourne le doublon, donc ses propres tests démarrent avant la mission. Le défaut visé reste celui de la commande simple, à contrôler à la main sur le résultat final.

Aucune action dans le jeu, aucune modification du mod. L'existant à ne pas refaire à l'aveugle : la branche `ai-coordinator/31111c0a`, non intégrée, contient déjà un contrôle des chemins.

Contrôles tenus hors de la demande, appliqués au résultat final par le superviseur :

| Contrôle | Attendu |
|---|---|
| Collecte complète | aucune erreur, au moins 1 715 tests (1 677 et 2 erreurs avant) |
| Tests présents avant | tous encore là, aucun nouveau test ignoré |
| Défaut semé 1 : copier `tests/test_route.py` dans `tests/planner/` | le contrôle ajouté échoue et nomme le fichier |
| Défaut semé 2 : citer `src/ficsit_ai/absent.py` dans `TASKS.md` | le contrôle ajouté échoue et nomme le chemin |
| Fichiers du mod (`bridge/`) | inchangés |

## Objectif 2 : reproductibilité, sur un vrai défaut du moteur

Constat mesuré : sur trois campagnes de 200 cas (graines 20261222, 7 et 99), 6 tracés en terrain bosselé sont refusés faute de temps avec leur budget de 0,2 s. Les 6 réussissent en 1,6 s environ quand on leur laisse 10 s. Le moteur est donc trop lent sur ces cas, pas bloqué.

> Le moteur de routage refuse faute de temps des tracés possibles en terrain bosselé. Rends-les réalisables dans leur budget de temps actuel, sans augmenter aucune limite ni dégrader les autres tracés. Ajoute un test de non-régression et mets à jour la documentation de ce moteur. Découpe toi-même ce travail en missions successives, chacune livrable et vérifiable seule.

Contrôles tenus hors de la demande : les 6 cas réussissent, aucun cas réussi avant ne devient refusé sur les trois graines ni sur deux graines tirées au moment du contrôle, et aucune valeur de `limite_s` n'a augmenté. La partie documentaire doit pouvoir être livrée sans Claude ni Codex pour que Q-E soit aussi prouvé ici.

Ces contrôles sont automatisés et ont été essayés sur une copie réelle de FICSIT AI. Objectif 1 : une réparation écrite à la main est acceptée, la version de départ et un résultat qui perd des essais sont refusés. Objectif 2 : la version de départ et un moteur qui dépasse son budget sont refusés ; aucune vraie accélération n'a encore été essayée.

## Déroulement

1. Installer la version 1.3.0rc10 ou plus récente, relever son commit, vérifier l'isolation, lancer Ollama et vérifier qu'OpenCode répond.
2. Relever l'état de FICSIT AI (branche, commit, fichiers modifiés) et le quota affiché de chaque IA.
3. Saisir la demande, répondre aux questions éventuelles, cocher la case, confirmer. Noter l'heure : ce sont les seuls gestes prévus (Q-H).
4. Pendant la deuxième mission, avec Claude et Codex disponibles : fermer l'application, puis la rouvrir sans rien cliquer (Q-C). Arrêter ensuite Ollama, ou l'IA gratuite en cours, pendant une étape qu'elle exécute (Q-D et Q-F).
5. Relancer cette IA dès que la deuxième mission est livrée.
6. Pendant la troisième mission entière, cadrage compris, rendre Claude et Codex indisponibles, avec Ollama et OpenCode en marche, puis les rétablir (Q-E).
7. Lire le relevé, qui n'écrit rien et n'appelle aucune IA : `python qualification/demonstration.py "%LOCALAPPDATA%\AI-Coordinator-GUI"`.
8. Lire le dernier résultat dans l'application, puis lui appliquer les contrôles ci-dessus, objectif par objectif :
   `python qualification/controles_demonstration.py <dossier FICSIT AI> <branche du dernier résultat> --objectif 1 --depart <commit relevé à l'étape 2> --python <dossier FICSIT AI>\.venv\Scripts\python.exe`.
   Ce script travaille sur une copie temporaire, mais y exécute le code livré hors de l'enceinte.
9. Compléter les gestes et consigner le tout dans [VALIDATION_V1](VALIDATION_V1.md).

Ces incidents sont **provoqués**, à consigner comme tels ; un quota ou une panne réels les remplacent. Leur ordre compte : si une IA gratuite tombe pendant que Claude et Codex sont absents, celle qui reste écrit puis contrôle son propre travail, et Q-G échoue. Il faut donc au moins trois missions. Ce déroulé est répété avec des IA simulées dans `tests/test_sans_ia_avancee.py` : tous les critères y sont prouvés ensemble, sauf Q-H, qui se constate à la main.

Réussite : les neuf critères prouvés sur la même exécution et tous les contrôles satisfaits. Le relevé écrit « à constater » pour Q-H, et pour Q-I si une IA ne donne pas son coût : ces deux lignes se complètent à la main. Un critère manquant laisse la démonstration non réussie ; il n'est pas compensé par les autres.

## État de chaque critère après les essais partiels du 1er janvier

Les preuves ci-dessous ne forment pas une démonstration Q-A à Q-I complète sur un même objectif. Les deux objectifs de qualification restent à exécuter entièrement.

| Critère | Mécanisme | Preuve actuelle |
|---|---|---|
| Q-A | accord et objectif complet | trois missions simulées ; un accord réel pour deux missions fictives, seconde non livrée ; non prouvé en intégralité |
| Q-B | enchaînement dépendant | réel, seconde mission cadrée et lancée automatiquement sur le résultat de la première (cadre initial fourni par superviseur) |
| Q-C | reprise après fermeture | réel, reprise seule de la seconde mission sur même commit ; aucune livraison complète du scénario |
| Q-D | relais sur quota, panne ou échec | relais Codex vers Claude le 28/12 et relais locaux sur scénarios bornés ; incident complet non prouvé sur les deux objectifs |
| Q-E | IA gratuites | premières missions fictives réellement livrées sans Claude/Codex ; pas de suite entièrement cadrée et livrée sans eux sur le scénario complet |
| Q-F | reprise, correction, partie isolée | reprises et corrections réelles isolées, état des parties conservé par le code ; objectif complet non prouvé |
| Q-G | tests et controle independant | FICSIT fcb1ec76 : 42 tests cibles, collecte 1717, OpenCode auteur, Codex niveau 3 independant par ticket automatique, 3/3, integration sur copie ; preuve reelle d'une mission simple distincte du raccord mural non livre. Qualification de l'objectif global multi-missions restant a faire. |
| Q-H | relevé des gestes | à constater sur l'exécution intégrale ; cadre initial superviseur identifié |
| Q-I | refus de tout coût non autorisé | coût additionnel nul sur les scénarios réels gratuits ; coût inconnu à constater, jamais assimilé à zéro |

Le relevé automatique distingue les noms d'adaptateurs identifiés de l'attestation de leurs appels réels. Le contrôle final de chaque objectif reste celui décrit ci-dessus ; aucun résultat partiel ne compense un critère absent.
