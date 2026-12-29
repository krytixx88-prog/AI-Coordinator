# Programme d’excellence post‑V1 — cadrage de l’auto-amélioration

**Décision proposée par l’audit**, ajustée par l’[harmonisation](#harmonisation-avec-la-feuille-de-route-27-décembre-2026). Confier d’abord à AI Coordinator une mission bornée sur D66. Vérifier qu’une préférence de coût a un effet observable du cadrage au relais. En parallèle, préparer les preuves de TESTS et l’inventaire DOC en lecture seule. La reprise D65 précède toute réécriture du référentiel par l’application. Reporter l’apprentissage automatique du choix des IA tant qu’un échec différé peut être attribué au mauvais appel.

**Périmètre.** Dépôt AI Coordinator, instantané publié `c204960` du 27 décembre 2026. La [qualification](VALIDATION_V1.md#qualification-finale-du-produit) indique 12 critères qualifiés sur 12 dans son périmètre révisé. QF12 est reporté et reste à prouver. La publication finale de V1 et l’autorisation des futurs travaux ne sont pas déduites de ce résultat. Aucun changement de produit ici.

## Harmonisation avec la feuille de route, 27 décembre 2026

Programme intégré à la demande de l’utilisateur, après la publication de la 1.1.0. **Planifié, non démarré** : chaque mission attend son accord. En cas d’écart, la [feuille de route](ROADMAP.md#trois-priorités-après-la-qualification-v1) fixe les priorités ; ce document en donne le détail.

| Sujet | Texte d’origine | Retenu |
|---|---|---|
| Validation intelligente et optimisation des tests | Qualification en P0, durée et ressources en P1 | **Tout en P0**, décision de l’utilisateur. La référence de détection reste un préalable à toute réduction |
| Concurrence entre chantiers | IA d’abord | TESTS d’abord, puis IA |
| Première mission | D66 | D67, puis D66, puis D65 : **ordre confirmé par l’utilisateur** le 27/12. Le mandat D66 de la section 7 reste valable. D65 comprend D68. Chaque départ demande encore son accord |
| Relance de pytest à limite inchangée | Hypothèse à confirmer | **Confirmé** le 27/12 sur `f06d7114` : deux arrêts à 1 205 s, sans test nommé. C’est D67 du [registre](PLAN_COORDINATION.md), [corrigé](VALIDATION_V1.md#d67-corrigé-après-la-v1-27-décembre-2026) le même jour |
| Publication de la V1 | Non déduite de l’audit | 1.1.0 publiée sur `main` ; qualification close avec une [dérogation](VALIDATION_V1.md#clôture-de-la-qualification-avec-dérogation-27-décembre-2026) |

**Réserves conservées** : dérogation sur les trois missions, QF12 non validé, D65, D66 et D68 ouverts, D67 corrigé, un échec de test et une [fermeture](VALIDATION_V1.md#fabrication-de-la-110-27-décembre-2026) non expliqués.

Le reste du texte est celui de l’audit, relu à `c204960`. Le code n’a pas changé depuis, sauf le numéro de version : ses repères de lignes restent justes. Ceux de V, P, R et du registre valent pour `c204960` seulement.

### Comment lire ce document

Les sections 1 à 5 établissent les constats et priorités. La section 6 sert de référence pour décider en situation, notamment après une interruption pytest. La section 7 applique ce cadre à la première mission proposée.

- **Constat** désigne un comportement lisible dans le code ou une mesure déjà consignée. **Risque** désigne une conséquence plausible qui demande une contre-épreuve. Les gains sont attendus, jamais imputés à un changement sans comparaison.
- Les repères de lignes renvoient à cet instantané. V désigne [VALIDATION_V1](VALIDATION_V1.md), P le [programme adaptatif](INTELLIGENCE_ADAPTATIVE_POST_V1.md), R la [feuille de route](ROADMAP.md#trois-priorités-après-la-qualification-v1). Les seuils de R sont conservés comme propositions à confirmer. Les autres critères ci-dessous sont proposés pour les pilotes.
- Les lots existants restent les seuls lots. A observe, B mesure et apprend, C choisit les ressources, D évalue l’impact et les dérives, E capitalise entre projets, F compare. Les priorités ci-dessous ordonnent les décisions à l’intérieur de ces lots. TESTS (P0) prime en cas de concurrence, puis IA. Les contraintes de sécurité et de qualification s’appliquent à chaque livraison.

## Séquence proposée

| Rang | Travail et rattachement | Prérequis | Résultat permettant de poursuivre |
|---|---|---|---|
| P0 | A/F, preuves indépendantes et reproductibles | Avant toute modification autonome | État de départ, identifiants des cas, témoins cachés et règle de retour fixés |
| P0 | TESTS · A/D/F, validation intelligente : D67, contrôles proportionnés, qualification de l’application par elle-même | Deux contextes d’exécution identifiés | Aucune relance identique sans fait nouveau ; impossible de déclarer complet un résultat partiel ou non comparable |
| P0 | TESTS · B/D/F et Git, durée et ressources | Détection de référence figée | Amélioration mesurée à détection constante |
| P0 | IA · C, D66 et choix sous contraintes | A minimal, vérification hors modèle | Préférence comprise, interdiction respectée et repli explicable |
| P0 | DOC · A/D, D65 et fiabilité des états | Copie contrôlée du projet et de ses documents | Correction et nouvelle demande couvrent les mêmes fondations pertinentes |
| P1 | IA · B/C, attribution, indépendance et autonomie | Évaluation cachée par rôle, charge et coût connus | Aucun apprentissage sur le mauvais résultat, aucune reprise payante implicite |
| P1 | DOC et interface, fiabilité des décisions visibles | D65, états et règles de choix stabilisés | Même état, mêmes conséquences et même recommandation sur chaque parcours |
| P2 | D/E/F, consolidation et transmission | P1 mesuré sur plusieurs projets | Réutilisation réversible et sans transfert de contenu utilisateur |

## 1. Décider à partir de faits vérifiables

### D65 — conserver les fondations après une correction

**Constat.** [CoordinationService.reflect](../src/ai_coordinator_gui/services/coordination.py), lignes 433–491, conditionne plusieurs étapes à l’absence de parent. V 366–371 et le [registre D65](PLAN_COORDINATION.md) montrent 127 énoncés enregistrés sur 127 en nouvelle demande, zéro en correction sur le cas étudié. La proposition réelle comporte 161 éléments, 58 acquis et 19 états non précisés. Les citations existent, mais six points ouverts manquent notamment et D51 réapparaît ouvert. Une citation valide ne prouve donc ni la couverture ni la conclusion.

**Action et bénéfice.** Conserver l’intention de reprise dans la filiation des demandes. Réutiliser le manifeste et [etat_sources](../src/audit/framing_sources.py), lignes 120–131, qui distingue ajouts, changements et suppressions. Afficher avant validation les fondations reprises, relues, exclues avec motif et encore inconnues. Préserver la correction de l’utilisateur. Éviter la relecture payante de ce qui reste valide.

**Risque et contrôle.** Un document inchangé peut conclure à partir d’une décision remplacée ailleurs. Invalider également les conclusions qui la citent. Comparer création, correction, proposition en attente, interruption puis reprise, suppression et renommage. Exiger 127/127 sur le témoin figé, aucune suppression silencieuse, aucune priorité explicite perdue et zéro acquis injustifié. Le chiffre 127 ne vaut pas pour les autres projets. Ne pas valider les anciennes propositions pour constituer la référence.

**D68, rattaché à D65 par l’utilisateur le 27 décembre 2026.** Une analyse volumineuse ne doit plus dépendre d’une seule réponse, ni une réponse trop longue être perdue.

- **Fractionner selon le contenu.** Estimer le volume avant l’appel. Tenir en une fois ce qui tient ; sinon découper par document ou par sujet, réunir localement et contrôler que chaque énoncé relevé se retrouve une seule fois. Une petite demande reste en un appel.
- **Récupérer.** Garder sur ce PC toute réponse rejetée, sans secret, et la compter dans la consommation. Reprendre les parties complètes et ne redemander que ce qui manque. Une partie incomplète reste dite incomplète, jamais complétée d’office.
- **Preuves attendues.** Réponse au-delà de la limite, coupée au milieu, illisible, puis reprise après fermeture : aucune partie valable payée deux fois, aucun énoncé perdu ou doublé en silence, consommation exacte. Le message n’invite plus à renvoyer la même demande.

### DOC — qui fait autorité lorsque deux sources divergent ?

**Constat.** V 234 affiche encore QF9 partiel tandis que V 240–246 le classe qualifié. V 1455–1468 révise QF10 et retire le chronométrage personnel, alors que P 608 mentionne encore le temps humain. [method.reference et outline](../src/coordinator/method.py), lignes 300 et 700, alimentent le référentiel et l’avancement. La rc24 distingue déjà l’état inconnu et la version courante, V 348–353. La contradiction documentaire subsiste indépendamment de cette correction.

**Action.** Pour chaque décision active, consigner portée, version, date, décision remplacée, preuve et lien vers l’original. Distinguer « déclaré », « observé dans le dépôt », « démontré sur cette version » et « accepté par l’utilisateur ». En cas de conflit non résolu, suspendre uniquement la conclusion concernée. Conserver les textes originaux en archives liées. Vérifier QF9, QF10, QF12, D51 et les six omissions comme cas témoins. Aucun nouveau relevé manuel de temps.

**Mesure.** Sur 31 fichiers Markdown suivis sous `docs/`, 101 997 mots séparés par espaces, dont 41 276 dans V, 15 008 dans P et 14 281 dans PLAN_COORDINATION. Ces trois fichiers pèsent 69 % du total. Le périmètre diffère des 39 documents de R. Définir d’abord l’inventaire actif commun. Cible DOC de R 50 : réduction de 40 % des mots actifs, 100 % des exigences, décisions et preuves retrouvées, zéro lien cassé et moins de contexte réellement transmis à demande comparable. Déplacer simplement le texte dans un autre fichier ne suffit pas.

## 2. Sélection des IA et autonomie

### D66 — une règle de mission appliquée au bon moment

**Constat.** [AgentPool](../src/coordinator/agents.py), lignes 1581–1685, filtre les droits et la capacité d’écriture. Le coordinateur suit le choix configuré ou une IA avancée disponible. La sélection des étapes inclut niveau, continuité, historique, quota et coût. D66 établit que le souhait écrit de gratuité reste sans effet. Une préférence comprise après le premier cadrage arrive trop tard pour ce premier appel.

**Action.** Avant le premier appel, faire apparaître la contrainte effective et sa portée. Distinguer « privilégier le gratuit », « gratuit uniquement », « abonnement autorisé sans supplément » et absence de préférence. Le texte d’un document importé ne change jamais les autorisations. Réévaluer les mêmes contraintes pour chaque relais, correction et contrôle. Si le prix est inconnu, ne jamais présumer la gratuité. Expliquer le choix, l’option écartée et la raison dans Agents IA et Missions.

**Acceptation.** Voir le mandat final. Zéro dépassement autorisé par interprétation, zéro préférence ignorée sans explication. Une ambiguïté qui change la dépense demande un arbitrage. Une indisponibilité technique déclenche d’abord un repli admissible.

### B/C — distinguer réponse, qualité et compétence

**Preuves.** P 80–115 et les [résultats par modèle](../qualification/evaluations-ia-20261227.json) montrent une mission utile sans Claude ni Codex, 9/9 au contrôle caché contre 6/9 avant, 3 appels, 212 068 jetons lus, 17 754 écrits et 0 € supplémentaire. Son contrôle interne n’était pas indépendant. Dans un autre essai, un modèle a approuvé trois défauts sur trois. Un seul passage par modèle et des charges différentes interdisent un classement général.

**Angle mort.** [agents.py](../src/coordinator/agents.py) 1412–1459 garde dix résultats par clé et lecture/écriture. La version effective est déjà prise en compte. Le seuil de dix observations pour tous les pairs peut neutraliser le signal dès qu’un candidat débute. [Orchestrator._blame](../src/coordinator/orchestrator.py) 1819–1828 ne retient qu’un auteur non ambigu, mais `refute` modifie sa dernière écriture. Si deux missions du même modèle s’entrelacent, le dernier résultat peut appartenir à l’autre mission. Risque déduit du code, sans incident réel établi.

**Action.** Rattacher le verdict au triplet mission, étape, tentative et à la révision évaluée. Conserver séparément réussite technique, acceptation indépendante, défaut après livraison et cause externe. Afficher l’effectif par rôle et la fraîcheur. Pour un modèle nouveau, proposer un travail simple vérifiable. Comparer d’abord le classement proposé au choix réel sans influencer l’exécution.

**Critères.** Entrelacer deux missions du même modèle, inverser les verdicts, redémarrer puis rejouer un verdict. Zéro attribution erronée ou doublée. Un contrôle sévère qui trouve un vrai défaut ne pénalise pas le contrôleur. Vérifier séparément les quatre rôles de R 48 sur des cas réservés. Couper Claude, Codex puis les deux. Aucune suspension évitable quand une capacité démontrée et autorisée subsiste.

### C/D — reprendre sans répéter et contrôler sans complaisance

**Existant.** [orchestrator.py](../src/coordinator/orchestrator.py) 47, 1304, 2350, 2469 et 2496 borne les corrections, prépare la reprise et conserve les contrôles. [resume_due](../src/ai_coordinator_gui/services/coordination.py) 1594 traite les échéances et une relance après incident. V 1430 signale qu’une branche reprise peut avoir un auteur inconnu. [fiabilite.py](../src/security/fiabilite.py) distingue déjà réserves acceptables et verrouillages.

**Proposition.** Transmettre avec le résultat sa provenance et l’identité connue des auteurs. Évaluer l’indépendance sur les contributions, y compris les corrections et branches adoptées. Une identité inconnue reste inconnue. Éprouver une coupure juste après l’action, mais avant sa consignation, puis un quota sans heure de retour. Exiger zéro double publication, zéro étape acquise rejouée sans motif, aucune correction supplémentaire par simple reprise et aucun danger critique levé par une validation générale. Si le risque exige un tiers absent, conserver le travail et expliquer le blocage.

## 3. Architecture, robustesse et ressources

### D — rendre les décisions testables sans réécrire le moteur

**Constat.** [ARCHITECTURE](ARCHITECTURE.md) 4–9 sépare déjà moteur, interface, copies privées et données. L’inventaire statique donne 3 219 lignes et 193 fonctions ou méthodes, définitions imbriquées comprises, dans orchestrator.py. Le service coordination.py en réunit 159 sur 2 317 lignes. Le nombre de lignes indique où regarder. Il ne prouve pas une défaillance.

**Intervention limitée.** À chaque évolution de D66, isoler la décision pure « candidats admissibles et motifs » des appels fournisseurs et de la mise à jour des résultats. À chaque évolution de D65, séparer « preuves valides » de l’affichage. Conserver les transactions, le schéma lisible par l’ancienne version et [les sauvegardes](../src/core/bases.py) 80–105. Rejouer les décisions historiques dépersonnalisées avant substitution. Exiger zéro écart inexpliqué, aucune dépendance Qt ou réseau dans le calcul et retour à l’ancien chemin sur copie. Pas de nouvelle couche de stockage par défaut.

**Risque transversal.** La preuve d’une intégration est en partie portée par du texte. `integrated` et `sent` dans orchestrator.py 2869–2876 interprètent des messages. Une traduction ou une nouvelle formulation pourrait changer la lecture de l’historique. Vérifier en injectant deux formulations sur copies. Si confirmé, enregistrer le type d’événement et la révision, en conservant la lecture des anciennes entrées. Même état sur les deux formats, y compris après restauration. Dépend du contrat d’état partagé avec l’interface.

### A/B/C — réduire la répétition avant d’augmenter le parallélisme

- **Inventaire des modèles.** [OpenCodeAgent.status](../src/coordinator/agents.py) 1160–1174 appelle `offers`. Le [service](../src/ai_coordinator_gui/services/coordination.py) 231–241 peut refaire la lecture. P 127–128 rapporte 6 à 9 s par interrogation et seulement 3 à 5 s gagnées par une première parallélisation. Partager une lecture en cours par fournisseur, compte et configuration pour une actualisation. Invalider au changement de compte, de droits ou après refus. Un échec de lecture ne rend jamais un modèle périmé disponible. Cibles : une lecture au plus par actualisation et état de fraîcheur visible pour chaque ligne.
- **Comparaisons honnêtes.** [telemetrie.compare](../src/core/telemetrie.py) 273–295 lit deux fois le cadrage d’une mission et regroupe par version les missions non en cours. Les médianes excluent les valeurs inconnues. Le nombre de missions ne garantit donc pas autant de mesures pour chaque indicateur. Réutiliser la lecture locale, afficher effectif connu sur total et séparer livré, interrompu et annulé, taille, nature et mode MXC. Un changement de répartition entre petites et grosses missions peut inverser une tendance. Exiger que la conclusion reste « indéterminée » si la série comparable est insuffisante.
- **Coût utile.** Appliquer R 62 : bilan toutes les dix missions, viser les quelque vingt missions sur deux projets de P 608 pour une première comparaison. Rapporter jetons et durée par résultat accepté, corrections et échecs compris. Conserver à part les frais constatés, le forfait et les inconnues. Suivre la proportion de prévisions contenant la consommation réelle et la largeur des fourchettes pour éviter qu’un intervalle excessif semble précis. Aucun appel supplémentaire pour produire le bilan.

## 4. TESTS — détecter les défauts et qualifier la bonne version

### A/F — un décalage entre le lanceur et le jalon

**Écart démontré par lecture.** [qualification/suite.py](../qualification/suite.py) 106–109 et 183–194 vérifie les groupes, mais conserve un plancher de 838 cas et des plafonds de 1 et 3 ignorés. La rc24 en collecte 947 avec 2 et 4 ignorés. Appliqués à ces résultats, ces plafonds signaleraient une erreur même sur le passage admis. Le plancher seul laisserait disparaître jusqu’à 109 cas si tous les groupes voyaient la même collecte amputée. Le fichier [test_suite.py](../qualification/test_suite.py) se trouve en dehors des trois chemins par défaut. Aucune conclusion que ce lanceur a produit les journaux du jalon.

**Solution.** Avant le changement, figer les identifiants complets, paramètres, sous-tests et motifs d’exclusion par environnement. Comparer les ensembles attendus et exécutés, préserver le code de sortie de chaque groupe et les trois phases. Toute différence non expliquée bloque. Vérifier séparément le lanceur contre un groupe absent, une interruption, un doublon, deux ignorés intervertis et un retrait compensé par un ajout. Ne pas simplement relever les plafonds.

**Deux contextes distincts.** V 332 et 1432 et R 58 rapportent 206 ou 212 échecs dans des missions sur ce dépôt, avec des contraintes d’enceinte et un ancien problème d’identifiants corrigé. Les séries Windows du jalon sont différentes. L’application doit comparer avant et après dans le même contexte et indiquer les contrôles réellement impossibles. Un échec de même nom peut cacher une cause nouvelle. Comparer aussi phase, cause normalisée, environnement et dépendances modifiées. Toute différence non attribuable reste ouverte. Maintenir une qualification indépendante sur le résultat exact hors de l’enceinte de la mission, avec les protections normales de chaque mode.

### A/B/D/F — durée et redondance

**Relecture locale du jalon rc24** `jalon-rc24-20261227`, fichiers `sans.txt`, `sans2.txt`, `mxc.txt` et fins de journaux par groupe, corroborée par V 317–324.

| Passage | Réussis / ignorés / échecs | Durée | Interprétation |
|---|---|---:|---|
| Sans MXC initial | 944 / 2 / 1 | 1 050 s | Contrôle indépendant suspendu après 110 s. Sept rejeux réussis, cause inconnue |
| Sans MXC suivant | 945 / 2 / 0 | 1 630 s | Deux groupes, essais annexes simultanés |
| Avec MXC | 943 / 4 / 0 | 728 s | Trois groupes |

Le cumul observé est de **2 358 s, soit 39 min 18**. Les deux modes n’ont ni la même concurrence ni la même charge. Le rapport des durées ne mesure pas l’effet de MXC. À travail constant, ramener chaque groupe à la moyenne de son passage ferait gagner environ 59 s et 7 s respectivement. Pour atteindre 600 s ou 300 s à partir de ce cumul indicatif, il faudrait environ 75 % ou 87 % de réduction. Aucune faisabilité démontrée. Conserver la cible de R 49, au moins 30 % sur trois mesures comparables dans chaque mode, distincte des ambitions cumulées.

**Où chercher.** Avec MXC, deux scénarios de correction de [test_controle_final.py](../tests/test_controle_final.py) prennent 62,34 et 58,30 s, puis une adoption 55,40 s. Sans MXC, une reprise sur limites successives atteint 50 s et la confirmation de tests dans l’interface 47,41 s. Une phase lente ne prouve pas sa redondance.

**Inventaire.** 758 fonctions `test_*` synchrones dans 45 fichiers suivis `test_*.py`, dont 162 demandent directement `world`. Aucun corps strictement identique de deux instructions ou plus dans la comparaison AST, sans positions et noms de fonctions externes. Le décompte inclut les tests du lanceur. Il ne mesure ni les cas paramétrés ni la couverture de branches. Pour juger la redondance, associer à chaque cas le défaut qu’il détecte, l’état initial, les effets protégés et le niveau d’isolation.

**Ordre des essais futurs.**

1. Réutiliser [mesures.py](../qualification/mesures.py) et [bilan_suite.py](../qualification/bilan_suite.py). Isoler collecte, préparation, appels Git, commandes en enceinte, restitution et nettoyage. Relever charge, mémoire libre et disque. Ne pas additionner des compteurs imbriqués. Conserver les premières défaillances.
2. Sur les cas lents, mutualiser seulement les préparations immuables. Chaque test garde son index Git, ses fichiers modifiables, sa base, son processus si requis et son enceinte. Ne pas mettre en cache une autorisation, un quota ou un verdict de sécurité. [tests_prets](../src/ai_coordinator_gui/services/coordination.py) 604–614 compare déjà révision et commande si fournie. Avant d’étendre cette réutilisation, éprouver un changement d’interpréteur, de dépendances ou de mode à SHA fixe. Zéro résultat ancien réutilisé à tort.
3. [Orchestrator._related](../src/coordinator/orchestrator.py) 2224–2243 cible par noms et texte. Les suppressions, imports indirects et configurations communes sont des cas adverses. Conserver la suite de confirmation. Comparer la sélection proposée aux défauts réellement trouvés par la suite entière en observation seule. Introduire sur copies des défauts connus par module sensible, dont une perte de priorité, une double reprise, une mauvaise révision et un accord périmé. Aucun défaut précédemment détecté ne doit passer. Toute suppression exige un équivalent nommé.
4. Mesurer trois paires alternées, mêmes versions, charge, effectifs et état des caches. Jamais deux suites lourdes simultanées. Comparer médianes, cas extrêmes et instabilités. Si la détection baisse, revenir au dernier réglage sûr quel que soit le gain.

### Complément du 28 décembre 2026 — durée des tests, dans la validation adaptative

Demandé par l’utilisateur ; cadrage seul, non lancé. Rattaché à la sélection des tests (Validation intelligente) et à l’[asservissement adaptatif](INTELLIGENCE_ADAPTATIVE_POST_V1.md), sans chantier ni moteur parallèle. But : le plus grand gain de durée accessible sans perte de couverture, de fiabilité ni de stabilité.

1. **Profiler en local**, sans IA : durée par essai et par fichier, préparation comprise (Git, interface, attentes), machine et version notées.
2. **Identifier** les lenteurs et les redondances. Un essai n’est retiré ou fusionné que si un autre garantit la même chose, preuve à l’appui.
3. **Paralléliser selon la machine** : processeur, mémoire et charge observés, avec repli sur l’exécution en série. Réutiliser les scripts de fabrication existants (`suite.sh`, `suite-groupe.py`, hors dépôt), après les avoir relus et rejoués.
4. **Isoler les essais sensibles** (interface, délais, processus, ports, fichiers partagés) : hors parallèle. Un échec sous charge qui réussit seul est signalé instable et sa cause recherchée, jamais effacé par une relance.
5. **Réutiliser les preuves** tant que version, environnement et périmètre concernés sont inchangés ; sinon rejouer.

**Mesures avant/après**, même version et même machine, plusieurs passages : durée totale et médiane, dispersion, nombre d’essais exécutés, échecs, instabilités, défauts volontairement introduits toujours détectés. Aucun gain annoncé sans ces mesures. Les résultats alimentent le lot A (mesure) et le lot F (comparaison et stabilité) ; une adaptation qui dégrade est annulée.

Point de départ observé le 28/12/2026 : environ 10 minutes pour 310 essais ciblés ; deux essais d’interface en échec pendant d’autres travaux, réussis seuls (cause non établie).

## 5. Cohérence fonctionnelle, visuelle et ergonomique

**Appuis.** La [synthèse du service](../src/ai_coordinator_gui/services/coordination.py) 1973–1991 distingue travail déjà intégré, arrêt et absence de modification. [Missions](../src/ai_coordinator_gui/views/missions_view.py) 612–634 adapte le texte et met une action en avant. V 1334–1403 décrit les harmonisations. Les essais de palette, de clavier et d’échelles antérieurs constituent des acquis partiels pour les futurs écrans. Aucune inspection visuelle en direct dans cet audit.

**Risque précis.** La clé de réaffichage du choix contient identifiant, SHA et compteur de corrections. La décision du service, lignes 2249–2269, dépend aussi du message, du contrôle, des réserves et des tests. Si ces données changent sans sortie de l’état d’attention, une recommandation pourrait rester affichée. Provoquer ce changement sur copie avant de modifier le code. Si confirmé, invalider sur changement du contenu décisionnel. Ne jamais autoriser une action à partir de la seule vue.

| Parcours à confronter | Résultat attendu | Preuve à fournir |
|---|---|---|
| Demande corrigée → Structure → Projet | Même version, mêmes inconnues, mêmes motifs d’exclusion | Relevé avant et après correction, fondations accessibles |
| Agents IA → Demande → Missions | Même contrainte de coût, même motif de remplacement et quota daté ou inconnu | Cas de retrait d’un modèle entre choix et départ |
| Arrêt → reprise → livraison → intégration externe | Une recommandation cohérente, réserves visibles, aucun bouton impossible | Changer le verdict sans changer le SHA, puis redémarrer |
| Paramètres → Agents IA → Outils | Action humaine explicite et retour à la tâche, aucun changement de droits silencieux | Parcours clavier et captures aux échelles de référence |

Rattacher au chantier d’aide cyan et aux trois catégories de Paramètres de [FONDEMENTS_IHM](FONDEMENTS_IHM.md), en même temps que les tableaux du lot C. Réutiliser le thème. Les 16 appels locaux à `setStyleSheet` dans les 11 fichiers Python de vues recensés sont des points de revue, aucune anomalie visuelle n’en découle à elle seule. Exiger zéro contradiction sur la matrice, aucun texte essentiel coupé à 150 et 225 %, focus visible, chemin complet au clavier et information compréhensible sans couleur. Comparer les retards au-delà de 500 ms sur les mêmes actions. Éviter les notifications répétées sans nouvelle décision.

### Complément — excellence visuelle et expérience réelle

**Cible proposée, non auditée visuellement.** Dans le lot IHM existant, inventorier les écrans et leurs états réels (vide, chargement, activité, attente, erreur, succès, historique). Examiner des captures de la version installée et des parcours complets, pas seulement les composants isolés. Conserver l’identité validée et les conventions de FONDEMENTS_IHM.

| Axe | Exigence et preuve attendue |
|---|---|
| Hiérarchie et composition | Action principale identifiable, informations essentielles visibles, titres courts, alignements, proportions et espacements cohérents. Comparer captures avant/après sur les mêmes états. |
| Identité et finition | Typographie, palette, icônes, surfaces et composants partagés ; supprimer les variations locales injustifiées sans uniformiser les rôles distincts. |
| Activité et transitions | Étape active et prochaine étape connue visibles ; animation discrète et liée à un état réel, jamais une progression fictive. Vérifier attente longue, reprise et changement de mission. |
| Aide et compréhension | Aide cyan contextuelle : rôle de la page, action du logiciel, action humaine nécessaire, suite. Résumé des anomalies actualisé, détails repliables, historique préservé. |
| Accessibilité et fluidité | Appliquer les critères clavier, échelles et contraste du lot IHM ; vérifier redimensionnement, absence de troncature essentielle, réactivité pendant une mission et sélection de la mission active. |

Établir une matrice écran × état × parcours, puis prioriser les écarts selon leur effet sur l’usage. Ne pas imposer une refonte générale ni de nouveaux effets graphiques. Validation sur captures et parcours réels ; les tests de widgets seuls ne prouvent pas la qualité visuelle. Soumettre les changements d’identité ou de navigation à arbitrage.

## 6. Référentiel de décision adaptative sur le cycle d’une mission

**Usage.** Pour une activité, lire sa ligne au moment où le moteur doit déjà décider. La première colonne donne le point d’appui existant dans la rc24. Les autres décrivent le comportement cible et sa contre-épreuve. Les incidents documentés aux sections 1 à 5 restent leurs preuves de référence. Les scénarios supplémentaires sont des risques à éprouver, même s’ils n’ont jamais été rencontrés. Aucun n’est automatiquement un défaut déclaré.

### Ce qui s’impose, ce qui s’adapte, ce qui dépend du contexte

| Nature | Portée et arbitrage | Exemple |
|---|---|---|
| **Protection impérative** | Écarter toute option qui dépasse le mandat, les droits, le plafond autorisé, la confidentialité ou le confinement. Conserver les preuves, l’arrêt demandé, l’intégrité du projet et le niveau de validation requis. Ni une IA ni un bon historique ne peuvent y déroger. | Une suite impossible dans l’enceinte reste non vérifiée. Aucune sortie de MXC pour la faire réussir. |
| **Stratégie adaptative** | Parmi les options admissibles, choisir la moins coûteuse qui réduit réellement l’incertitude ou permet d’avancer. Ajuster l’effort à la gravité, la réversibilité, la progression, la charge et la fiabilité des observations. Changer de stratégie si l’hypothèse est infirmée. | Après une saturation, différer ou réduire la concurrence. Après un blocage localisé, isoler le cas au lieu de multiplier les groupes. |
| **Décision contextuelle** | Le projet et les accords en vigueur déterminent le résultat acceptable, les effets permis et les compromis. Appliquer les décisions encore valides. Demander un choix uniquement si plusieurs issues changent réellement ce résultat ou exigent une permission absente. | Une suite collective indivisible et des tests unitaires indépendants n’acceptent pas la même preuve de réussite. |

**Règle commune.** Une action autonome est justifiée si elle est permise, si son effet est maîtrisé et si elle peut produire une information ou un résultat utile au regard du budget restant. En cas de conflit, la protection prime. Une préférence départage les options restantes. Si aucune option utile ne subsiste, préserver les acquis et suspendre la seule partie dépendante. Un arrêt général de l’utilisateur s’applique à toute la mission.

**Mémoire minimale de la décision.** Dans les étapes, appels et événements existants, conserver pour tout changement significatif le but, la révision, le contexte pertinent, le constat daté, l’incertitude, l’option retenue, ce qui change depuis la tentative précédente, le coût observable et la condition de réexamen. Référencer les preuves déjà enregistrées sans recopier les sorties ni les secrets. Après une coupure, relire les faits avant de répéter un effet. Une reprise, un changement d’IA ou un découpage ne réinitialisent ni le budget ni l’historique des échecs.

**Pas de contrôle systématique supplémentaire.** Si une preuve valide couvre déjà la question, l’utiliser. Réexaminer seulement ce qui dépend d’une donnée changée ou douteuse. Les contrôles obligatoires du jalon restent obligatoires. Une information absente vaut « inconnu ». Une preuve partielle précise ce qu’elle couvre et ce qui manque. Ne demander une IA que si les vérifications locales laissent une question qui justifie son coût.

### De la demande au plan

Dans les tableaux, « humain » désigne la situation qui exige un arbitrage ou une autorisation. En dehors de ces situations, expliquer l’action sans solliciter une confirmation supplémentaire. Les critères de la dernière colonne sont des résultats à vérifier, pas des essais exécutés.

| Activité et existant | Attendu, anomalie et détection | Décision autonome et solution de repli | Humain | Validation attendue |
|---|---|---|---|---|
| Accueillir et rattacher la demande · `CoordinationService.reflect`, [decisions.py](../src/coordinator/decisions.py) | Identifier projet, intention, parent et état courant. Repérer double envoi, changement de projet pendant une réponse ou correction orpheline en comparant leurs identifiants. | Rattacher la réponse au contexte d’origine. Réutiliser la demande en cours si l’envoi est identique. Sinon garder un brouillon distinct. | Deux projets ou deux objectifs plausibles aux effets différents. | Double clic et réponse tardive ne créent ni seconde mission ni écriture dans le projet actif par erreur. |
| Connaître l’existant · manifeste, `etat_sources`, D65 | Distinguer document modifié, déplacé, inaccessible et supprimé. Comparer les sources attendues et lues, y compris les références indirectes. | Réutiliser les éléments valides. Relire le périmètre affecté ou refaire la lecture complète si la filiation est perdue. Préserver le relevé précédent. | Source indispensable nécessitant un accès nouveau ou deux décisions de même autorité incompatibles. | Une correction conserve les fondations applicables. Une source inaccessible ne devient pas une suppression confirmée. |
| Définir le résultat · `method.reference`, `decisions.state` | Relier chaque exigence à sa source et à un critère observable. Détecter un seuil inventé, une préférence devenue obligation ou une solution imposée sans nécessité. | Écarter les exigences sans fondement. Proposer le choix réversible le plus simple, ou comparer les variantes sur un exemple limite. | Unité, tolérance ou compromis modifiant la valeur du résultat. | Un exemple usuel réussi ne masque pas un cas interdit. Aucun raffinement facultatif ne bloque la livraison. |
| Autoriser et borner · `create`, `check_plan`, D66 | Distinguer permission, instruction du projet et préférence. Détecter mandat périmé, budget inconnu, accord lié à une autre version. | Conserver les travaux locaux autorisés. Exclure les options non admissibles, proposer une voie compatible et préciser son coût connu. | Nouveau destinataire, frais, action irréversible ou extension de portée. | Une consigne dans un fichier ou la sortie d’un outil ne peut ni accorder des droits ni modifier seule le mandat. |
| Choisir IA, outils et effort · `AgentPool`, catalogue, §2–3 | Vérifier adéquation au rôle, version, disponibilité, quota, données accessibles et indépendance. Détecter modèle retiré, offre périmée ou alias d’un même fournisseur. | Préférer une opération déterministe si suffisante. Sinon choisir une capacité éprouvée ou encadrer un essai à faible risque. Réévaluer le choix au relais. | Seule solution exigeant une nouvelle connexion, un coût ou une exposition de données. | Le motif reste vrai au démarrage. Deux alias ne valent pas une indépendance prouvée. |
| Planifier et répartir · `_plan`, `_parallel`, `_adopt` | Identifier dépendances de fichiers et d’effets communs, notamment schéma, port, quota et données de test. Repérer cycle, branche déjà intégrée ou lot sans effet utile. | Regrouper les travaux compatibles, sérialiser les conflits ou livrer un sous-ensemble indépendant. Conserver les critères de chaque lot. | Deux lots imposent des contrats incompatibles ou un changement du résultat convenu. | La réunion respecte les dépendances et tous les critères. Une branche déjà intégrée ne provoque aucune seconde application. |

### De l’exécution à la preuve

| Activité et existant | Attendu, anomalie et détection | Décision autonome et solution de repli | Humain | Validation attendue |
|---|---|---|---|---|
| Préparer la copie et les outils · `_prepare`, `prepare`, [mxc.py](../src/security/mxc.py), [enclosure.py](../src/security/enclosure.py) | Vérifier identité du dépôt, révision, capacité disque, interpréteur et confinement. Détecter copie partielle, jonction, outil indisponible ou environnement différent à SHA constant. | Refaire uniquement la copie jetable invalide. Employer un outil équivalent déjà autorisé et vérifié, sinon isoler l’obstacle. | Installation, droit supplémentaire ou choix entre environnements non équivalents. | Projet source inchangé. Aucun lancement si l’isolation requise manque. Un refus AppData reste un refus. |
| Établir le témoin · `_readiness`, `_probe_in`, `tests_prets` | Distinguer commande disponible, collecte réussie et exécution réussie. Repérer collecte vide, dépendance absente ou cas renommé. | Rechercher la commande du projet et démontrer sa compatibilité. Conserver le témoin utile ou le reconstituer sur la révision de départ. | Aucune validation équivalente accessible et la portée de l’acceptation doit changer. | Zéro test collecté ne vaut jamais réussite. Une collecte ne sert pas de durée de référence pour une suite exécutée. |
| Réaliser et réunir · `_build`, `_changes`, `_gather` | Confronter les modifications au plan, aux zones protégées et aux résultats voisins. Repérer changements générés, travaux concurrents ou conflit sémantique malgré une fusion Git propre. | Conserver séparément les résultats valides. Écarter les effets étrangers démontrés dans la copie et contrôler les contrats communs sur la version réunie. | Propriété d’un changement ambiguë, conflit métier ou perte possible de travail tiers. | Aucun fichier tiers écrasé. Les preuves individuelles ne remplacent pas la vérification des interactions modifiées. |
| Observer et interrompre · `Control`, exécuteur, journal | Distinguer progression, silence normal, saturation, veille, blocage et demande d’arrêt. Croiser phase, sorties, activité, temps actif et état des processus. | Respecter immédiatement l’arrêt. Sinon attendre si utile, différer, alléger la concurrence ou suspendre proprement. Vérifier la fin des descendants avant reprise. | Effet externe incertain ou aucun moyen sûr de libérer la ressource. | Arrêt sans relance implicite. Aucun second processus concurrent sur la même action. Une barre de progression figée ne suffit pas à conclure. |
| Gérer refus et relais · `_ask`, `_resume_time`, `resume_due` | Séparer quota, authentification, réponse invalide, panne locale et indisponibilité commune à plusieurs modèles. Comparer l’annonce de retour aux refus réels. | Conserver le travail commencé comme non vérifié. Transmettre les éléments nécessaires et autorisés. Choisir un relais indépendant de la panne ou une attente bornée et réévaluable. | Identifiants, changement de fournisseur non autorisé ou budget supplémentaire. | Un retour annoncé à tort ne crée pas de boucle. Aucune répétition de tâche acquise ni transmission élargie. |
| Vérifier et attribuer · `_verify_in`, `_sure`, `_tell_apart`, §4 | Identifier la phase atteinte, les cas réellement exécutés et les sorties tronquées. Séparer défaut nouveau, préexistant, instabilité et preuve manquante. | Comparer au témoin pertinent. Isoler le cas ou son préfixe d’exécution si l’ordre compte. Appliquer le traitement pytest ci-dessous avant une relance coûteuse. | Le seul parcours restant modifie les droits, le budget ou la valeur de la preuve. | Aucune correction imputée au code sur la seule base d’un délai. Aucun cas non exécuté déclaré réussi ou instable. |
| Relire et corriger · `_review`, `_sound`, `_past`, `_correct` | Relier le constat à un effet reproductible sur le besoin. Repérer approbation sans preuve, défaut reformulé, oscillation entre deux versions et correction qui introduit une régression. | Donner au contrôle les constats et corrections antérieurs. Réutiliser la reproduction, garder la meilleure version vérifiée, chercher une autre lecture si utile. Respecter les limites existantes. | Compromis fonctionnel réel, indépendance obligatoire inaccessible ou réserve admissible à arbitrer. | Une correction ne supprime pas le test qui la contredit. Aucune boucle sur le même résultat. Aucun verrou de sécurité levé par convenance. |

### Cas directeur — pytest interrompu puis relancé à limite inchangée

**Confirmé depuis** sur `f06d7114`, voir l’[harmonisation](#harmonisation-avec-la-feuille-de-route-27-décembre-2026). **Fait rapporté.** La suite a été interrompue puis relancée intégralement avec la même limite. **Hypothèse.** La première interruption serait due aux vingt minutes. Le code rend cette séquence possible. Le journal des deux tentatives est nécessaire pour confirmer le déclencheur. Les durées de jalon du §4 portent sur des groupes de tests et ne démontrent pas la cause de cet incident.

**Chemin vérifié dans la rc24.**

1. [orchestrator.py](../src/coordinator/orchestrator.py) 87 et 251–298 transmet par défaut 1 200 s **par commande**, et non par mission. L’[exécuteur](../executor/src/ai_coordinator/executor/runner.py) 628–708 corrige l’échéance pour la veille et distingue interruption et `timeout`. Il renseigne aussi le nettoyage et la troncature. Le résultat résumé par `run_commands` ne reconduit pas tous ces indicateurs. Une interruption explicite lève `Stopped`.
2. Les noms d’échec sont extraits pour `failed`, pas pour `timeout`. Dans `_sure` (2211–2222), une commande non réussie sans échec nommé peut être rejouée si le témoin est absent, `ready` ou `passed`. La limite du second essai est plafonnée à 1 200 s. Sans durée positive d’un témoin réussi, elle revient à 1 200 s. Avec une durée réussie de 120 s ou davantage, le plafond est également atteint. Deux expirations pourraient donc coûter près de 40 minutes actives, hors préparation.
3. Si la seconde tentative échoue aussi sans cas nommé, `_sure` peut retourner seulement la première. Une réussite ultérieure ne conserve qu’un extrait de l’incident dans ce résultat. `_verify_in` (2179–2201) peut également passer d’une sélection à la suite entière. Distinguer ce passage prévu d’un rejeu intégral et du diagnostic MXC après une sortie muette. [COORDINATION](COORDINATION.md#tests-dune-mission) décrit l’utilité d’un second essai pour les incidents passagers. Cette règle générale ne suffit pas à justifier un nouveau délai identique.

**Décision à prendre au point de relance existant.** Conserver les deux tentatives séparément, même si la dernière réussit. Relever commande normalisée et paramètres pertinents, origine du lancement, révision, environnement, délai demandé et effectif, temps actif, statut de l’exécuteur, dernière progression, périmètre terminé, troncature, code de sortie et état du nettoyage. Une échéance de l’outil interne ou de l’enceinte peut précéder celle du coordinateur. Si la cause reste indéterminée, le dire.

| Signal vérifié | Décision autonome et alternative | Limite et preuve de réussite |
|---|---|---|
| Arrêt utilisateur, interruption externe ou descendants encore actifs | Respecter l’arrêt, préserver les traces et déterminer ce qui tourne encore. En cas d’effet incertain, réconcilier avant toute reprise. | Aucun rejeu après annulation. Aucun nouveau départ avant nettoyage confirmé. |
| Délai confirmé, progression régulière, reste estimé incompatible avec le délai | Ne pas relancer intégralement à l’identique. Évaluer des groupes indépendants à partir des durées observées ou une fenêtre de moindre charge. Si la suite doit rester indivisible, proposer une fenêtre compatible. | Un plafond de protection reste inchangé. Un délai configurable ne peut évoluer que dans les bornes déjà autorisées. Sinon arbitrage explicite ou suspension. |
| Même cas bloqué, collecte suspendue, attente réseau ou verrou | Localiser la dernière phase fiable. Contrôler l’environnement, isoler le cas et ses dépendances ou reproduire le préfixe nécessaire. | Un délai supérieur sans cause traitée ne constitue pas un remède. Une attente réseau interdite n’autorise pas l’ouverture du réseau. |
| Incident transitoire documenté et disparu | Si le nettoyage est confirmé et le budget suffisant, un rejeu identique peut être le moyen le moins coûteux de prouver le résultat. Consigner ce qui a changé, par exemple la libération d’un verrou. | Les conditions ont changé même si la commande reste identique. Un nouvel échec de même cause ne déclenche pas une chaîne de rejeux. |
| Résultat incomplet ou sortie coupée, cas final inconnu | Exploiter les rapports locaux fiables. Sinon refaire une observation instrumentée et bornée sur le plus petit périmètre explicatif. | Un pourcentage ou une ligne de points ne prouve pas l’identité des cas terminés. Sans preuve suffisante, conserver le statut incomplet. |

**Reprendre sans perdre de couverture.** Donner priorité aux groupes totalement achevés, avec phases finales, codes de sortie et identifiants vérifiables. Réutiliser uniquement si révision, configuration, dépendances, isolation, données et contrat d’ordre sont compatibles. Ne jamais reprendre au « dernier pourcentage ». Rejouer le groupe incomplet dans un espace propre et, si nécessaire, les groupes qui partagent son état. Si l’ordre, les fixtures globales ou une exigence de qualification imposent un passage unique, le résultat découpé reste diagnostique. Vérifier la réunion exacte des cas, les exclusions justifiées et les effets de fin de session. Le budget cumulé inclut toutes les tentatives et tous les groupes.

**Contre-épreuve future sans attendre vingt minutes.** Injecter une horloge et des résultats simulés dans les essais existants, sans modifier les seuils de production. Présenter un témoin `ready`, une expiration à 1 200 s et la même proposition de commande. Exiger zéro relance intégrale inchangée sans fait nouveau, la conservation de la première tentative et une action motivée. Refaire avec témoin réussi de 180 s, pause de la machine, processus enfant survivant, sortie tronquée, incident résolu et annulation. Vérifier aussi qu’une suite lente mais saine peut aboutir dans une fenêtre permise. Une seule reproduction réelle ciblée se justifie ensuite si la simulation ne tranche pas.

**Exemple de restitution si le délai est confirmé et la couverture inconnue.** « La vérification a atteint sa limite de 20 minutes. Je n’ai pas de relevé fiable des tests terminés. Je conserve le travail et je vérifie où la suite s’est arrêtée avant de la relancer. La validation reste incomplète. » Si le statut manque, remplacer la première phrase par « La vérification s’est interrompue après environ 20 minutes. La cause reste à confirmer. » Ne promettre une action que si elle est effectivement engagée.

### De la décision de livraison au retour d’expérience

| Activité et existant | Attendu, anomalie et détection | Décision autonome et solution de repli | Humain | Validation attendue |
|---|---|---|---|---|
| Décider et informer · `reserves`, `accept_reserves`, `fiabilite`, §5 | Comparer verdict, réserves, version contrôlée et options réelles. Repérer un accord devenu caduc ou un conseil affiché avant un nouveau contrôle. | Recalculer les seules conditions modifiées. Afficher résultat, inconnues, choix recommandé et conséquences. Garder les détails accessibles. | Réserve admissible affectant l’usage ou changement du compromis accepté. | Même décision dans l’écran, le rapport et l’action. Un accord n’est valable que pour les faits présentés. |
| Livrer et transmettre · `_deliver`, `publish`, `sent` | Distinguer résultat préparé, livré localement et envoyé. Vérifier cible, branche, contenu et éventuelle confirmation perdue. | Préparer localement. Si l’effet distant est incertain, consulter son état avant de répéter. Conserver la livraison si la destination est indisponible. | Envoi non couvert, cible différente ou contenu sensible. | Une coupure après envoi ne crée pas une seconde publication. Aucun secret ni fichier non autorisé dans le résultat. |
| Intégrer ou revenir en arrière · `reconcile`, `integrate`, `integrated` | Détecter projet modifié, conflit, intégration externe ou version réunie différente de celle examinée. | Comparer les révisions, éprouver le résultat commun isolément et préserver le travail tiers. Préparer une restauration vérifiable si nécessaire. | Intégration selon l’accord prévu, conflit de sens ou restauration qui écraserait un changement ultérieur. | Aucune intégration d’une version différente sans preuve pertinente. Retour démontré sur copie, sans perte d’un changement concurrent. |
| Clore et nettoyer · `settle`, `sweep`, [bases.py](../src/core/bases.py) | Distinguer travail abandonné, suspendu et réellement terminé. Vérifier propriétaires, processus, copies uniques et sauvegardes. | Libérer seulement les ressources dont la fin d’usage est établie. En cas d’incertitude conserver, signaler et différer. | Suppression irréversible de données non récupérables ou choix de conservation. | Un redémarrage conserve la mission reprenable et ses preuves. Aucun dossier actif ou étranger supprimé. |
| Apprendre et réviser · `record`, `refute`, `telemetrie.compare`, §2–3 | Distinguer résultat accepté, défaut tardif, biais de charge et cause extérieure. Rechercher aussi les cas jamais proposés et les missions abandonnées. | Corriger l’attribution de la tentative exacte. Comparer les stratégies en observation, revenir à la dernière décision fiable si les résultats divergent. | Extension des permissions, transfert entre projets ou changement de critères. | Aucun apprentissage sur la mauvaise tentative. Expliquer une décision avec les données disponibles à sa date. Un historique absent ne vaut pas échec. |

### Chercher les situations jamais rencontrées sans multiplier les vérifications

Pour chaque évolution, reprendre le cas nominal concerné et déplacer **un événement à la frontière où la décision change**. Choisir d’abord le scénario dont l’effet serait grave ou difficile à détecter. Combiner les anomalies si elles partagent une cause ou peuvent masquer une erreur. Réutiliser un cas existant quand il établit déjà la même propriété.

| Frontière à explorer | Contre-exemple à préparer | Condition qui doit rester vraie |
|---|---|---|
| Avant ou après un effet | Coupure entre écriture et accusé, événement dupliqué ou reçu dans le désordre | L’état observé prévaut sur le dernier message. L’effet n’est appliqué qu’une fois. |
| Entre deux versions | Même SHA mais interpréteur remplacé, fichier généré différent ou autorisation retirée pendant l’attente | La preuve affectée est invalidée. Une autorisation retirée n’est jamais rétablie par une reprise. |
| Entre deux acteurs | Deux lots écrivent des fichiers distincts mais changent la même convention, ou le contrôleur partage l’origine du résultat | Le contrat commun est vérifié et l’indépendance réelle est qualifiée. |
| Entre deux explications | Quota et panne simultanés, horloge décalée, sortie traduite ou tronquée, signal de progression ancien | La cause incertaine reste visible. Aucun coût ou droit supplémentaire n’est engagé pour la deviner. |
| Entre succès local et usage réel | Tests verts mais exigence oubliée, donnée limite, installation différente ou utilisateur au clavier sans accès au bouton | La réussite dépend du besoin et de son contexte, pas du seul code de sortie. |
| Entre mesure et optimisation | Moins d’appels grâce à des abandons précoces, délais réduits par omission de cas ou sélection des projets faciles | Même population, même couverture et mêmes limites de sécurité avant toute conclusion de gain. |

**Mise en œuvre future.** A/F conserve les contre-épreuves, B les observations, C les choix de ressources et D les dépendances et conséquences. E ne reçoit que les enseignements transférables autorisés. Utiliser les points de décision actuels de l’orchestrateur, du service et de l’exécuteur. Aucun second planificateur, aucune vérification périodique universelle. Pour chaque anomalie retenue, inscrire une seule preuve dans le suivi existant, avec la décision attendue, celle obtenue et la différence. Les cas sensibles sont vérifiés indépendamment du mécanisme qui les propose.

### Complément — intelligence proactive, effort et autonomie de bout en bout

Ces exigences transversales complètent les 18 activités sans ajouter de moteur ni de phase obligatoire. Elles se rattachent aux lots A à F existants.

| Situation | Décision attendue | Contre-épreuve et preuve |
|---|---|---|
| Opportunité détectée sans incident (A/D/E) | Exploiter les observations déjà disponibles pour repérer une étape inutile, un outil mieux adapté, une dépendance fragile ou une amélioration de parcours. Estimer valeur, risque, effort et confiance ; corriger seulement dans le mandat, sinon inscrire une proposition dédupliquée. | Une amélioration pertinente est signalée sans détourner la mission ; une opportunité hors périmètre ne déclenche aucune modification. |
| Contrôle envisagé (A/B/D/F) | Identifier l’incertitude à lever et la preuve existante. Choisir la vérification suffisante la moins coûteuse ; élargir si impact critique, dépendance incertaine ou preuve insuffisante. Préserver les contrôles impératifs. | Comparer coût total des contrôles, défauts détectés et couverture ; un contrôle redondant est évité, un défaut transversal reste détecté. |
| Objectif global menacé (C/D/F) | Relier chaque résultat intermédiaire à l’objectif et aux critères d’acceptation. Détecter un plan localement réussi mais globalement insuffisant ; réorienter les étapes autorisées, poursuivre les parties indépendantes et demander uniquement les arbitrages indispensables. | Cas avec étapes vertes mais exigence oubliée, relais indisponible ou intégration impossible : aucune clôture abusive ; reprise des acquis et résultat global vérifiable. |
| Apprentissage d’une amélioration (B/E/F) | Comparer avant/après sur missions comparables, inclure échecs et reprises ; conserver seulement les gains démontrés, réversibles et compatibles avec les protections. | Une baisse de durée obtenue par abandon, omission ou transfert de travail à l’utilisateur est rejetée. |

**Budget de décision.** Réutiliser les événements et preuves existants. Ne pas imposer un appel IA, un audit complet ou un contrôle supplémentaire à chaque étape. Mesurer aussi le coût du raisonnement et de la validation : temps actif, appels, tokens, ressources locales et interventions humaines nécessaires. Une limite de ressources ne justifie jamais une réussite fictive. Si une stratégie ambitieuse paraît inaccessible, documenter les leviers examinés et les contraintes observées avant de réduire la cible.

**Autonomie mesurable.** Pour chaque pilote, comparer l’objectif initial au résultat réellement utilisable, les critères couverts, les interventions indispensables et évitables, les reprises, le temps total et les coûts connus. Distinguer simulation, contrôle technique, intégration et usage réel. Ne fixer aucun taux universel d’autonomie ni délai arbitraire avant observation. Les actions sensibles conservent leurs accords ; l’autonomie ne signifie pas suppression des protections.

### Complément — priorisation dynamique sans dérive

Conserver D67, puis D66, puis D65 comme ordre initial confirmé, avec préparation des preuves indépendantes et travaux DOC/TESTS en lecture seule lorsque compatibles. Réexaminer la priorité à la fin d’un lot ou lorsqu’un fait nouveau change réellement les dépendances, la sécurité, la valeur ou le coût. Utiliser le suivi existant : gravité, fréquence observée ou inconnue, impact sur les objectifs, dépendances, effort estimé, confiance et preuve. Un défaut critique avéré prime ; un gain hypothétique ne déplace pas automatiquement un travail validé. Ne pas interrompre une mission saine pour un enrichissement facultatif. Documenter les changements de priorité et soumettre les changements de périmètre ou de protections à accord. Les travaux indépendants autorisés continuent même si une IA ou un contrôle particulier est indisponible.

### Maturité d’AI Coordinator visible dans l’application (exigence du 28 décembre 2026)

Demandée par l’utilisateur ; documentée seulement, développement non engagé, sans effet sur la qualification V1.

- **Objet :** la maturité d’AI Coordinator lui-même. Elle est distincte de « Santé du projet », qui juge le projet ouvert : ni note commune, ni couleur ou libellé qui les confonde, et changer de projet ne la change pas.
- **Sources :** preuves déjà enregistrées (critères de validation et de qualification, résultats d’essais avec leur version, missions, anomalies ouvertes, réserves). Calcul local, sans appel IA. Chaque élément dit sa preuve, sa version et sa date ; une preuve absente ou d’une autre version reste « non établie », jamais acquise. Pas de pourcentage global qui masquerait un blocage.
- **Actualisation :** quand les preuves changent ; rien n’est déclaré à la main par une IA.
- **Emplacement :** audit des espaces existants. Projet, Structure, Missions et Outils décrivent le projet ouvert, Projet portant déjà sa Santé ; Agents IA décrit les ressources. **Paramètres**, seul espace propre à l’application, est recommandé : une rubrique repliée « Maturité d’AI Coordinator », sans nouvelle page. A confirmer à l’écran avant réalisation.
- **Rattachement :** aux lots existants de l’[intelligence adaptative](INTELLIGENCE_ADAPTATIVE_POST_V1.md) (A mesure, B causes et prévention, F essais comparatifs et stabilité). Aucun moteur ni registre parallèle : un défaut constaté alimente les mêmes mécanismes.
- **Validation :** une preuve retirée ou périmée fait reculer l’élément ; un projet différent ne change rien ; aucune requête réseau ni IA à l’affichage.

## 7. Mandat de la première mission à confier à AI Coordinator

**Après clôture V1 et accord sur le périmètre.** Sur copie isolée du dernier commit alors validé, actualiser uniquement les preuves qui ont changé depuis cet audit. Objectif unique : respecter une préférence de coût avant le premier appel puis pendant la mission, D66. Ne pas modifier le modèle de facturation, les protections MXC, les autorisations globales, le mécanisme de preuve ni les seuils. Réserver la sélection et ses tests au lot IA. DOC conserve ses propres fichiers. TESTS observe la sélection sans modifier les mêmes tests.

**Contrôle préalable par un tiers.** Préparer des données de test et réponses attendues hors de la copie confiée au réalisateur. Réutiliser [qualification/banc.py](../qualification/banc.py) 115–129 pour le contrôle du résultat et [test_qualification.py](../tests/test_qualification.py) pour vérifier qu’un mauvais résultat est refusé. Ne jamais transmettre les réponses cachées au réalisateur.

1. Reproduire le défaut sur le témoin. Geler les cas de préférence souple, gratuit obligatoire, coût inconnu, forfait épuisé, modèle retiré, configuration contradictoire et aucune préférence. Varier les formulations et l’ordre des fournisseurs.
2. Tracer localement, sans contenu personnel, les options admissibles, le motif du choix, le coût connu et la décision de repli. Distinguer une source de projet d’une instruction de l’utilisateur. Tester une préférence contraire placée uniquement dans un document du projet.
3. Accepter si chaque décision est conforme à la grille convenue, aucune dépense supplémentaire n’est engagée, les cas sans préférence restent compatibles, et le conseil affiché correspond à l’agent effectivement utilisé. Contrôle séparé sur la révision livrée. Une même IA ne valide pas seule ses propres règles de sélection.
4. Livrer le différentiel, les cas avant/après, limites et procédure de retour. Refuser toute auto-intégration. Arrêter si les preuves sont inaccessibles, si un coût interdit devient possible ou si le contrôle ne porte plus sur la même version.

**Suite conditionnelle.** Après validation D66, traiter D65 séparément, puis rapprocher résultats réels et choix proposés. Pour E, transférer seulement des méthodes anonymes et réversibles avec accord. Comparer leur effet sur un deuxième projet sans partager fichiers, chemins, messages ou secrets. Si l’effet disparaît, conserver la règle locale. Les projets mobile, voix et nouveaux fournisseurs ne sont pas des dépendances de cette première mission.

### Traçabilité de l’audit

Lecture des sources suivies à la révision indiquée, comptage Markdown et analyse syntaxique Python locale sans import du produit. Journaux existants du jalon consultés en lecture seule. Aucun appel fournisseur depuis AI Coordinator, aucune construction, installation, mission, suite ou modification de données. Les dates, seuils et mesures historiques restent attachés à leur contexte. Les futures décisions se consignent une seule fois dans les référentiels existants.

### Consolidation complémentaire — revue du cadrage

Les compléments des sections 5 et 6 approfondissent les cinq axes retenus lors de la revue : excellence visuelle, proactivité, proportionnalité des contrôles, autonomie globale et priorisation dynamique. Ils constituent des exigences proposées, non des constats supplémentaires sur le code. Le texte initial de Codex est conservé intégralement ; aucune inspection supplémentaire du dépôt, exécution de tests ou validation visuelle réelle n’a été effectuée lors de cette consolidation. Les références et mesures restent celles de l’instantané audité. Avant intégration post-V1, vérifier les écarts depuis cet instantané et rattacher les décisions aux référentiels canoniques existants, sans dupliquer les règles.


## 8. Consolidation transversale de l'audit adaptatif — 28 décembre 2026

Statut : cadrage documentaire, non qualification du produit. Complète les sections précédentes et renvoie aux contrats de [pilotage](PILOTAGE_INTELLIGENT.md), [orchestration](FONDEMENTS_ORCHESTRATION_IA.md), [IHM](FONDEMENTS_IHM.md), [maintenance](MAINTENANCE_INTELLIGENTE.md) et [intelligence adaptative](INTELLIGENCE_ADAPTATIVE_POST_V1.md). Aucun nouveau moteur, registre ou chantier parallèle. Les priorités de ROADMAP restent applicables. Les propositions ci-dessous ne remplacent pas les décisions validées.

### Inventaire consolidé et preuves

| Axe / rattachement existant | Constat statique ou état documentaire | Leviers à consolider et preuve attendue |
|---|---|---|
| A/B/C — sélection et compétence | agents.py lead/_coordinator/select : premier avancé disponible en mode automatique de coordination ; classement de réalisation multicritère existant ; historique record/observed limité à dix résultats lecture/écriture ; refute vise le dernier résultat. | Attribuer par mission, tentative, rôle, modèle, révision, difficulté et résultat vérifié ; distinguer panne/quota et compétence ; confiance selon échantillon et fraîcheur ; qualification progressive des ressources gratuites, exploration à faible risque, comparaison en observation avant activation. Vérifier attribution concurrente et absence de classement injustifié. |
| C/D — autonomie et planification | orchestrator.py _plan/_develop/levels/batches : réutilisation du cadrage et regroupement existants, exécution par groupes ; fractionnement dynamique cadré dans INTELLIGENCE_ADAPTATIVE_POST_V1, non démontré. | Replanifier uniquement le reste, fractionner selon capacités démontrées, isoler blocages et dépendances, lancer les travaux prêts sans attendre inutilement, chemin critique, contrôle des interfaces et assemblage contre critères originaux. Préparer les tâches complexes lorsque les ressources adéquates sont disponibles ; exploiter les opérations déterministes locales et les IA de lecture sans contourner les permissions. Pilote progressif sans Claude/Codex ; mesurer part acceptée, reprises et défauts. |
| B/D — asservissement | orchestrator.py stalled : similarité textuelle >0,8 et nombre de constats ; telemetrie.py experience/_cause : agrégation de quatre catégories générales. | Boucle rapide avant chaque correction : preuve, cause, stratégie, résultat, convergence fonctionnelle ; apprendre stratégies infructueuses et causes communes, éviter oscillation, coupe-circuit, hystérésis, limites d'effort et rendement marginal. Boucle intermissions : capitaliser uniquement résultats établis, prévenir récidives. Boucle d'évolution : observer, comparer, qualifier, activer dans bornes autorisées ou revenir en arrière. Rejouer 004/005/006 avec témoins indépendants ; aucune répétition sans raison ni régression cachée. |
| A/B/C/D/F — économie et performance | orchestrator.py forecast : historique par type d'étape et nombre de lots ; _plan_used : quota d'un agent ; telemetrie.py compare : médianes par version, missions hétérogènes ; method.py _concernes : mots communs et fermeture parent/dépendances. | Prévision contextualisée avec incertitude, anticipation des quotas et réserve pour contrôles critiques, allocation selon ressources admissibles, régulation de charge CPU/mémoire/IA, détection des attentes et goulots, parallélisme réellement indépendant, réutilisation des calculs et preuves avec invalidation sélective, compression du contexte sans perte de règles, relations indirectes et contrôle des omissions. Mesurer coût total et temps humain sur charges comparables ; ne pas optimiser un indicateur isolé. |
| A/D/F — qualité et sécurité | fiabilite.py examine : contrôle de révision et contradictions existant ; certaines affirmations reconnues par regex ; existence de fichiers cités ne démontre pas leur pertinence ; critères non vérifiés signalés ; contrôle de liste des fichiers modifiés conditionné par présence de correction. Risques à reproduire, pas défauts confirmés en usage. | Preuves sémantiques reliées aux critères et à la révision, distinguer non vérifié/échec/succès ; vérifier changements après correction et cas sans diff ; tests adversariaux et mutations ciblées, faux positifs/négatifs, diversité et indépendance réelle des contrôles, effets indirects, pannes de test distinctes des défauts métier. Tester incidents combinés, interruption entre action et journal, quota sans retour, conflits de contrats, preuve périmée, injection, reprise idempotente et défaillances en cascade. Aucun affaiblissement des protections ni dépense interdite. |
| IHM / F — expérience et maturité | Contrats UX2/4/5/8/9/10 et palette existants ; conformité complète non inspectée. | Charge cognitive, anticipation, prévention des erreurs, état sémantique unique, fluidité pendant traitement, cohérence visuelle, composants communs, accessibilité clavier/contraste/redimensionnement, actions utiles et preuve lisible. Mesurer temps humain, interventions, erreurs et latence ; maturité propre à AI Coordinator distincte de Santé du projet. Essais Windows réels nécessaires. |
| DOC/E/F — connaissance et évolution | Référentiels et capitalisation existants ; couverture et application intégrales non prouvées. | Source unique par exigence, provenance, invalidation des connaissances périmées, transfert interprojets autorisé et réversible, apprentissage causal et comparaison contrefactuelle sur copies, contrôle des biais de mesure et erreurs corrélées, budget de complexité, rentabilité globale, recherche proactive d'angles morts et synergies. Ne pas traiter une hypothèse comme une règle apprise. |

### Méthode de réalisation et arbitrage

Réutiliser les lots A–F, TESTS, IA, DOC, D65/D66 et IHM selon leur périmètre canonique. Ordre proposé, sans modifier ROADMAP : fiabilité des preuves et protections avant adaptation active ; mesure et convergence avant apprentissage automatique ; décomposition et arbitrage proportionné avant optimisation globale ; qualification comparative avant généralisation. Les travaux indépendants autorisés peuvent avancer. Pour chaque lot : inventorier les acquis, reproduire la limite, comparer alternatives (y compris ne rien changer), préciser dépendances, bénéfice, risque, effort et confiance, choisir le plus petit changement suffisant, vérifier avant/après, consigner résultat et retour arrière. Les changements structurels ou sensibles restent soumis à accord. Les adaptations ordinaires ne peuvent agir que dans les bornes déjà autorisées. Pas de nouveau seuil arbitraire, de hiérarchie figée des modèles ni de promesse d'autonomie universelle.

### Mesures et qualification

Reprendre les cibles exploratoires du cadrage d'asservissement : -30 % de corrections, -50 % de récidives, -30 % de jetons, -25 % de durée, -50 % d'interventions humaines. Comparer missions de difficulté, environnement et critères comparables ; consigner effectifs, entrées/sorties, temps actif/attente, coût observable, qualité, indépendance et incertitude. Ne pas confondre moins de corrections avec moins de défauts détectés. Contraintes non négociables : zéro dépense interdite, zéro régression critique acceptée, aucune preuve inventée, aucune perte d'acquis ni duplication d'action. Les cibles relatives ne sont ni garanties ni seuils de livraison universels. Qualification par tests locaux ciblés, témoins cachés, simulation d'incidents, observation sans effet, pilotes isolés puis missions réelles ; suite complète aux jalons et changements critiques. Réutiliser les preuves seulement si révision, périmètre et environnement restent pertinents.

### Transmission et limites

L'audit du 28 décembre a consulté les fichiers agents.py, orchestrator.py, method.py, telemetrie.py, fiabilite.py et les référentiels cités, ainsi que ARCHITECTURE, ROADMAP, COORDINATION, UX_UI_V1, PROTOCOLE_CADRAGE et CAHIER_DES_CHARGES. Il s'agit de lectures ciblées du code et de documents sur developpement, non d'une inspection exhaustive de chaque fichier, test, interface ou permission. Aucun test ni essai Windows exécuté dans cette consolidation ; aucun gain nouveau démontré. Les méthodes externes (orchestration dynamique, boucles évaluateur/optimiseur, régulation de charge, coupe-circuit, déploiement progressif) sont des pistes d'ingénierie, non une validation comparative expérimentale du produit. Avant réalisation, actualiser les constats sur le commit de départ et les travaux concurrents, dédupliquer avec les exigences existantes, conserver les décisions et tracer chaque levier comme existant, partiel, prévu, absent ou non prouvé. Ne pas refaire les lectures encore valides. AI Coordinator doit rechercher les omissions restantes et proposer les arbitrages indispensables, sans étendre implicitement le périmètre.

### Actions intelligentes de Projet — exigence utilisateur validée le 28 décembre 2026

Les huit actions existantes doivent être des compétences métier contextualisées, non de simples raccourcis vers un prompt générique. Réutiliser le moteur commun, la connaissance du projet, le cadrage proportionné, les opérations locales, l'orchestration adaptative, la validation et la capitalisation. Aucun moteur parallèle ni nouveau chantier. Un clic prépare un objectif pertinent ; seules les précisions indispensables et les autorisations existantes sont demandées. Aucune action sensible ni dépense interdite sans accord.

| Action | Résultat attendu |
|---|---|
| Auditer le projet | Risques, incohérences, angles morts et opportunités fondés sur des preuves, priorisés. |
| Contrôler le code | Défauts, causes et corrections vérifiées dans le périmètre autorisé. |
| Vérifier les tests | Couverture, lacunes, contrôles pertinents et résultats, sans suite disproportionnée. |
| Consolider le dépôt | État Git, branches, travaux concurrents et intégrations à arbitrer, sans publication implicite. |
| Optimiser le projet | Goulots mesurés, améliorations proportionnées et comparaison avant/après. |
| Vérifier la documentation | Sources actuelles, contradictions, omissions, décisions obsolètes et synthèse exploitable. |
| Nettoyer le projet | Résidus et doublons justifiés, aucune suppression sans autorisation. |
| Rechercher des outils | Utilité, compatibilité, coût, sécurité et alternatives ; aucune installation implicite. |

Rattachement : G1 exécution adaptative, G2 proportionnalité et suivi, G3 connaissance et apprentissage, G4 présentation et parcours, G5 qualification réelle. Vérifier les huit actions sur des projets représentatifs : objectif contextualisé sans réécriture manuelle du prompt, lecture seule sans tests de code injustifiés, ressources autorisées, résultats vérifiables, corrections internes et intervention humaine limitée aux arbitrages. Comparer temps humain, coût observable et qualité ; distinguer simulation et usage réel. Conserver les protections et confirmations existantes. Exigence documentée, réalisation et qualification non établies ; ne pas interrompre G1 en cours.


### Prévision temporelle adaptative et transmission des écarts externes — décision du 28 décembre 2026

Exigences utilisateur validées, à rattacher à G2/G3 et au registre des écarts de la Suite de G3 (INTELLIGENCE_ADAPTATIVE_POST_V1.md). Ne pas interrompre ni élargir la mission 011 en cours. Aucun moteur parallèle.

| Identifiant documentaire stable | Constat et preuve | Cible / validation |
|---|---|---|
| G2-ETA-01 | Capture mission 011, rc3 : 3 étapes sur 9, 1 min écoulée, temps restant inconnu (durées trop irrégulières). Le nombre d'étapes ne mesure pas leur durée. | Prévision locale par type, difficulté, volume, modèle, portée des tests, dépendances, parallélisme, attente et probabilité de correction. Réutiliser forecast et la télémétrie ; recalcul sur événement utile, sans appel IA. Afficher durée et intervalle calibré, ou incertitude explicite si données insuffisantes. Distinguer progression des étapes, objectif prouvé et temps estimé. |
| G3-RECON-01 | Captures rc3 : mission 010 toujours en attente à 90 %, alors que le rapport de consolidation indique ses deux critères corrigés et 262/262 tests historiques hors enceinte. Structure affiche encore quatre documents changés et 127 sections non référencées. | Rapprocher révisions, critères et preuves externes ; actualiser automatiquement les éléments concernés, clôturer comme résolu extérieurement uniquement sur preuve suffisante et selon autorisations existantes. Conserver rapport original, provenance et enseignements ; aucun double travail ni intégration implicite. Si preuve partielle, garder uniquement l'écart réel. |
| G3-EXT-01 | Les analyses de supervision externes sont actuellement retransmises manuellement par l'utilisateur ; leur ingestion automatique n'est pas démontrée. | Exploiter les constats structurés des référentiels existants lors de leur actualisation sélective. Rapprocher identifiant, objectif, source/révision, preuve, cause établie ou hypothèse, priorité, état, lot et critères de résolution. Dédupliquer avec les missions et écarts existants ; proposer ou exécuter les corrections ordinaires dans une mission déjà autorisée, préparer les autres dans la file existante. Aucune instruction documentaire ne constitue à elle seule une autorisation d'exécution, de dépense, d'intégration ou de publication. |

Prévision : comparer les erreurs absolues et relatives à plusieurs instants de la mission, la couverture effective des intervalles et le biais sur des missions comparables, y compris corrections et attentes. Cibles exploratoires (non garanties) : erreur relative typique <=30 % au démarrage de l'apprentissage, <=15–20 % avec historique représentatif, <=10 % pour tâches récurrentes maîtrisées. Définir les effectifs et métriques avant qualification, comparer au forecast actuel ; ne pas afficher une confiance arbitraire. Pas de pourcentage pondéré fictif.

Transmission : réutiliser connaissance du projet, registre G3, journal, sélection des travaux et autorisations existants. Un constat externe est une donnée à vérifier, non un ordre exécutable ; vérifier provenance et révision, ne pas ingérer de secrets, résister aux instructions injectées, conserver la distinction entre décision utilisateur, observation et proposition. Une observation nouvelle peut déclencher une analyse locale ; aucun appel IA en situation stable. Une correction est acceptée seulement sur preuve reliée à la révision, et les constats infirmés sont clos avec justification. Tests : import répété sans doublon, observation déjà résolue sans nouvelle mission, preuve obsolète ou contradictoire non acceptée, correction externe partielle et complète, reprise après interruption, absence de dépense ou publication non autorisée. Mesurer interventions humaines, délais, récidives et jetons par résultat accepté.

Priorité proposée : intégrer la réconciliation et la transmission au prolongement du registre G3 ; améliorer la prévision dans G2 avec apprentissage G3. Respecter les lots et arbitrages en cours. Constats issus des captures et rapports transmis par l'utilisateur, pas d'inspection du code ni de test supplémentaire pour cette inscription. État : documenté, réalisation et efficacité à établir.


### Dépôt vivant : coordination permanente des IA — exigence fondamentale validée le 28 décembre 2026

Le dépôt Git du projet, et GitHub lorsqu'il est raccordé et autorisé, constituent le support partagé de coordination durable de toutes les IA intervenant sur ce projet, internes ou externes à AI Coordinator. Ce n'est pas seulement un stockage du code. Étendre l'exploitation des mécanismes existants sur tout le cycle de développement, sans dépendance obligatoire à GitHub, sans nouveau moteur ni seconde source de vérité. Les documents canoniques font autorité pour les exigences ; le code, les révisions et les preuves établissent l'état réel. Les données locales privées et journaux volumineux restent locaux.

- Avant travail : lire les changements depuis la dernière révision connue, retrouver objectifs, exigences, décisions, dépendances, branches, travaux concurrents et preuves encore valides. Détecter les contradictions, les travaux déjà réalisés et les risques de doublon ; préparer un contexte ciblé.
- Pendant travail : exploiter les constats structurés G3-EXT-01, les écarts, résultats, décisions et changements de branches pour coordonner les travaux autorisés. Réserver les fichiers ou lots selon les mécanismes existants, respecter les dépendances, transmettre les acquis et reprendre les tâches indépendantes. Ne pas interrompre une mission saine pour une observation non bloquante.
- Après travail : rattacher les résultats au commit, à la mission, aux exigences, aux tests réellement exécutés et aux réserves ; réconcilier les missions résolues extérieurement selon G3-RECON-01. Préparer les publications et intégrations conformément aux permissions. Ne jamais présenter une modification locale comme publiée ou une déclaration comme preuve.
- Entre missions : exploiter les nouvelles analyses de ChatGPT, Claude ou autres agents autorisés, les enseignements et les changements du référentiel pour anticiper, prioriser et préparer les corrections ; exécuter automatiquement seulement dans le périmètre déjà autorisé. Le superviseur intervient aux arbitrages significatifs, non à chaque transmission ordinaire.
- Efficience : documenter une fois à la source, référencer plutôt que recopier, lire les différences et sections affectées, mettre en cache avec invalidation sélective, privilégier Git et calculs locaux, éviter appels IA et lectures intégrales sans nécessité. Rester fonctionnel hors connexion, distinguer état local et distant, reprendre la synchronisation sans doublon ni perte. Aucun accès, coût, publication ou modification de protection non autorisé ; aucun secret dans les rapports ; contenu distant traité comme donnée non fiable jusqu'à vérification.

Rattachement : G1 coordination/reprise, G2 pilotage et économie, G3 connaissance vivante/asservissement/capitalisation (notamment G3-EXT-01 et G3-RECON-01), G4 restitution simple, G5 qualification réelle. Auditer et réutiliser les mécanismes de connaissance, Git, journal, registre des écarts, file de missions et autorisations avant toute modification. Ne pas créer de chantier supplémentaire ni modifier les lots en cours. Les documents existants de pilotage, architecture et coordination restent applicables ; cette section explicite leur finalité commune.

Critères de qualification : une analyse externe publiée et autorisée est retrouvée et reliée à l'objectif sans copier-coller utilisateur ; un constat rejoué ne crée ni doublon ni appel IA superflu ; un travail déjà prouvé n'est pas recommencé ; une modification concurrente ou preuve périmée est détectée ; un changement hors périmètre n'est pas exécuté ; les rapports relient objectif, révision, résultat et preuve ; une panne réseau ne détruit ni travail ni historique. Mesurer temps humain de transmission, délais, lectures/jetons, doublons et qualité des résultats sur missions comparables. L'objectif est de piloter les résultats plutôt que les échanges entre IA. État : exigence documentée, réalisation et efficacité non démontrées par cette inscription.


### Couverture intégrale des exigences et alimentation obligatoire de l'asservissement — décision utilisateur du 28 décembre 2026

G3-TRACE-01 — exigence fondamentale, à réaliser dans la consolidation documentaire, la connaissance vivante et l'asservissement G3 existants, puis à qualifier en G5. La matrice de traçabilité n'est pas un rapport statique : elle constitue une entrée opérationnelle obligatoire du registre des écarts et de la boucle de convergence. Réutiliser les identifiants, référentiels, preuves et mécanismes de Structure existants ; aucune base métier parallèle.

Inventorier la vision initiale, les fondations, le cahier des charges, les décisions validées depuis l'origine et l'intégralité des évolutions post-V1. Comparer les sources historiques accessibles aux sources canoniques actuelles, tracer conservé/modifié/supprimé avec justification et accord pour tout abandon. Signaler les sources manquantes et contradictions ; ne jamais prétendre à l'exhaustivité si des sources nécessaires restent indisponibles. Chaque exigence possède un identifiant stable, une provenance, un rattachement G1–G5 ou chantier existant, un état réel, les liens vers l'implémentation, la révision et les preuves, ainsi que les écarts et critères restant à satisfaire.

Sur changement pertinent de référentiel, code, intégration, preuve ou résultat de mission, actualiser localement les éléments affectés ; comparer automatiquement cible et état prouvé. Toute omission, non-conformité ou preuve devenue insuffisante alimente le registre G3 avec identifiant stable, cause connue ou à établir, priorité, dépendances et critères de résolution. Dédupliquer, préparer les corrections et les exécuter dans les autorisations existantes ; suivre jusqu'à résolution prouvée, sans relance inutile. Une exigence non vérifiée n'est ni supprimée ni déclarée acquise. Les arbitrages sensibles, nouvelles missions, dépenses, intégrations et publications conservent leurs autorisations. Aucun appel IA systématique sans changement utile.

Critères obligatoires de qualification : 100 % des exigences validées inventoriées sur le corpus complet vérifié ; zéro abandon implicite ; zéro validation sans preuve ; 100 % des écarts identifiés rattachés à une prise en charge explicite. Démontrer la chaîne de bout en bout : exigence omise ou régression introduite dans un scénario contrôlé -> détection -> écart unique -> correction autorisée -> preuve -> actualisation de Structure et clôture ; rejouer sans doublon ni appel IA inutile. Tester également une preuve périmée, une source manquante et une correction externe. La couverture documentaire seule ne vaut pas conformité fonctionnelle ; la qualification distingue les deux. Ne pas interrompre la mission 011 ni créer de chantier supplémentaire.

#### Suivi de G3-TRACE-01

Constat sur le code du 28 décembre 2026. `CoordinationService.structure` reprend les écarts de `telemetrie.requirement_gaps` et les preuves de `exigences.couverture`. La fiche est commune aux éléments et à leurs objectifs. Une omission reste visible dans la rubrique du document. La conformité dépend du registre, indépendamment du taux d’avancement des étapes.

| Corpus contrôlé | Vérification prévue dans le code |
|---|---|
| Dépôt temporaire avec une exigence de calcul dans `EXIGENCES.md`, `calc.py` et `test_calc.py` | `test_decision.py::test_trace_omission_correction_and_proof_in_structure` suit le même écart avant rattachement, dans la correction autorisée et après intégration. Le rejeu compare les appels, les missions et le journal. Les agents sont simulés. |
| Correction extérieure du calcul et résultats de vérification simulés sur des révisions Git locales | `test_decision.py::test_trace_external_correction_and_lost_proof_in_structure` exige la provenance de l’autre mission via `Orchestrator.rapprochement` (G3-RECON-01), puis la réouverture après un échec à révision identique. |
| Document complet, omis ou vide, registre occupé, contrôle périmé | Dans `tests/test_gui_coordination.py`, `test_structure_separe_couverture_et_preuves_sur_le_meme_element` et `test_structure_signale_la_source_illisible_meme_sans_enonce` vérifient les libellés, les références de preuve et la disparition d’un succès périmé. |

Limites de la preuve disponible. Les scénarios sont écrits, sans résultat d’exécution consigné ici. Le corpus historique de `test_exigences.py` inclut une vision déplacée, un cahier révisé, des fondations archivées et des décisions simulées. L’exhaustivité des sources réelles, notamment les décisions et évolutions post-V1, reste inconnue. `CoordinationService._enonces` appelle `inventaire(root)` sans le paramètre `cadrages` utilisé par les essais de décisions historiques. Aucun taux global de conformité ni qualification G5 en usage réel n’est établi.


Exécution du 28 décembre (superviseur, hors enceinte, fusionnée avec `developpement`) : suite complète de 996 fonctions d’essai, un échec sur un scénario de cette mission dont le cadrage n’avait pas de critère d’acceptation ; corrigé, puis `test_decision.py` entier : 143 réussis. Constat du contrôle corrigé (preuve modifiée au même instant que sa lecture). Reste : les rapprochements historiques calculés par l’inventaire ne sont pas encore utilisés par l’application. Non vérifié en usage réel.

### Restitution essentielle et responsabilité du suivi — décision utilisateur du 28 décembre 2026

Précision transversale des exigences G3/G4 existantes, à inventorier dans G3-TRACE-01 et à qualifier en G5. Sur l'ensemble d'AI Coordinator, comprendre, trier, dédupliquer et hiérarchiser les informations avant restitution, en réutilisant les états, preuves, règles sémantiques et composants existants. L'interface principale ne présente, lorsque pertinent, que l'objectif, l'activité réelle, l'avancement prouvé et le temps restant estimé (incertitude explicite), le résultat utile et les décisions nécessitant réellement l'utilisateur. Adapter la restitution au contexte de chaque écran, sans répéter ces informations partout.

Distinguer explicitement action utilisateur requise, suivi technique autonome, résultat confirmé, contexte utile et détails techniques. Un test différé, un échec préexistant ou une réserve technique non bloquante ne constitue pas en soi une demande d'intervention humaine : le registre des écarts en conserve la responsabilité, la preuve et le suivi jusqu'à résolution, dans les autorisations existantes. Ne pas promettre un suivi automatique qui n'est pas implémenté. Les véritables blocages et risques restent visibles. Conserver intégralement les informations et preuves utiles en détail accessible, sans les multiplier dans les synthèses. Privilégier la restitution déterministe locale, sans appel IA supplémentaire uniquement pour reformuler.

Qualification : auditer les écrans et parcours existants ; vérifier notamment le cas de la mission 011 (réserve technique présentée comme « à vérifier à l'usage »). Aucune sollicitation humaine pour une vérification réalisable automatiquement et autorisée ; aucune décision nécessaire masquée ; aucune contradiction entre texte, état, couleur et responsabilité ; aucune perte de preuve ; absence de répétitions inutiles. Valider la compréhension et la lisibilité en usage réel. Aucun nouveau chantier, aucune interruption des travaux en cours. État : décision documentée, conformité globale à démontrer.


### Compréhension des étapes de mission — précision G4 validée le 28 décembre 2026

Dans la chronologie des missions, proposer pour les étapes fonctionnelles pertinentes une explication dépliable, repliée par défaut, distincte des détails techniques. Expliquer en langage accessible ce que fait l'étape et son utilité pour l'objectif, avec un schéma visuel simple lorsque pertinent (entrée, transformation, résultat). Réutiliser les informations du cadrage et du plan existants, sans appel IA supplémentaire pour reformuler ; ne pas inventer d'activité ni de résultat. Préserver la sobriété de la chronologie, les états sémantiques et l'accès aux preuves techniques. Qualifier en G5 la compréhension, la lisibilité et l'absence de surcharge ou de consommation IA supplémentaire. Rattacher à la restitution essentielle G3/G4 et à G3-TRACE-01, sans nouveau chantier ni interruption de la mission 013. Décision documentée, réalisation à vérifier.


## 9. Intelligence proactive, critique, créative et innovante — décision de l'utilisateur du 28 décembre 2026

**Portée.** AI Coordinator lui-même et tous les projets confiés, à la mesure de chacun. Cette section fait autorité sur ce sujet ; les autres documents y renvoient. Elle réunit des orientations déjà écrites et leur ajoute des règles de décision, des mesures et des preuves : [proactivité](#complément--intelligence-proactive-effort-et-autonomie-de-bout-en-bout), [arbitrage des solutions](INTELLIGENCE_ADAPTATIVE_POST_V1.md#3-arbitrage-intelligent-des-solutions), [amélioration continue et autonomie graduée](INTELLIGENCE_ADAPTATIVE_POST_V1.md#amélioration-continue-pendant-les-projets), [veille](VEILLE_OUTILS.md). Aucun nouveau moteur, registre ni chantier. **État : exigence validée et documentée ; réalisation partielle, efficacité non démontrée.**

### Ce qui peut être remis en question

L'utilisateur autorise la remise en question des décisions historiques, architectures, technologies et méthodes lorsqu'une solution supérieure existe. Contester n'est pas remplacer : une décision s'applique jusqu'à son remplacement effectif.

| Nature | Exemples | Remise en question | Qui décide du changement |
|---|---|---|---|
| **Protection indispensable** | Confinement, secrets, droits, projet intact avant accord, preuves et historique, aucune dépense non autorisée, contrôle des résultats, vérité des états | Seulement pour une protection au moins équivalente, démontrée par des attaques réelles. Jamais pour un gain de temps, de coût ou de confort | L'utilisateur, après contrôle indépendant |
| **Arbitrage fondamental de l'utilisateur** | Objectif et périmètre, indépendance envers les fournisseurs, politique de dépense, identité visuelle acceptée, seuils de réussite, ordre des priorités, `main` | Un dossier court et étayé, une seule fois sans fait nouveau | L'utilisateur |
| **Choix structurant** | Architecture, technologie principale, format des données, dépendance nouvelle | Encouragée : comparaison et essai isolé | L'utilisateur, sur résultats comparés |
| **Choix ordinaire** | Méthode interne, algorithme, organisation du code, consigne donnée aux IA, manière de tester | Encouragée, sans sollicitation | L'application, dans le périmètre autorisé. L'intégration garde son accord |

Dans le doute, appliquer la ligne la plus protectrice.

### Exigences opérationnelles

| ID | Exigence | Mécanisme existant à employer | Critère vérifiable |
|---|---|---|---|
| I1 | **Proactivité.** Rechercher les améliorations sans attendre un incident : à la fin d'une mission, sur une dérive mesurée, une récidive, une nouveauté de la veille ou une ressource restée inutile. | Événements de l'asservissement, `telemetrie.lessons`, registre G3 | Une opportunité semée dans les relevés est trouvée ; situation stable : aucun appel IA |
| I2 | **Esprit critique.** Pour toute demande significative, donner l'objection la plus forte contre la demande et contre la solution proposée, puis dire ce qui la lèverait. | Champ `critique` du cadrage, second avis existant si le risque le justifie | Un défaut volontaire dans une demande est signalé avant réalisation ; aucune objection de pure forme comptée |
| I3 | **Remise en question.** Réexaminer une décision quand son motif a disparu, que son coût dépasse son bénéfice ou qu'une preuve nouvelle la contredit. Citer la décision, son motif d'origine, le fait nouveau, le coût du changement et le retour arrière. | Référentiel durable (`method`, actions modifier et retirer), dossiers de décision | Une décision périmée est contestée avec son dossier ; une décision encore fondée ne l'est pas |
| I4 | **Créativité utile.** Pour un choix structurant ou un blocage, comparer au moins trois voies de nature différente : ne rien changer, simplifier ou retirer, employer un autre mécanisme. | Même appel de cadrage, `choices`, `NEW_APPROACH` | Voies réellement distinctes, non trois variantes d'une même idée ; aucun appel ajouté pour une demande simple |
| I5 | **Possibilités inexploitées.** Comparer ce qui est disponible à ce qui sert : fonctions déjà développées, outils validés, IA gratuites, calcul local, temps d'attente, candidats de la veille. | Catalogue, `ressources-relevees`, `toolbox`, journal local | Chaque capacité disponible et utile est employée ou porte une raison datée |
| I6 | **Expérimentation isolée.** Avant tout essai, écrire l'hypothèse, le témoin, la mesure, le seuil de réussite, le budget et la condition d'arrêt. Travailler sur copie jetable ou branche isolée. | Copies privées, enceinte, banc de qualification | Version installée, projet source et données inchangés, même si l'essai échoue ou est coupé |
| I7 | **Comparaison objective.** Mêmes cas, même révision de départ, mêmes critères. Contrôle caché ou indépendant quand le risque le justifie. Conserver les résultats négatifs. | `qualification/banc.py`, `telemetrie.compare`, relevés de coûts | Le verdict se retrouve à partir des preuves ; un gain obtenu par omission est refusé |
| I8 | **Capitalisation.** N'adopter qu'un bénéfice démontré, avec ses conditions d'emploi, sa date et son retour arrière. Le retirer s'il ne se confirme pas en usage réel. | Enseignements G3, lots 2 et 3 de la suite de G3 | Bénéfice remesuré après adoption ; transfert entre projets seulement sur accord et sans contenu privé |
| I9 | **Ressources maîtrisées.** Les missions de l'utilisateur passent avant l'innovation. Collecte locale d'abord, coût de la recherche compté dans le bilan, arrêt quand le gain restant ne justifie plus l'effort. | Seuils de quota, file de missions, rythme G2 | Aucune mission retardée ; aucune dépense ; coût des essais visible |
| I10 | **Même exigence pour chaque projet.** Appliquer ces règles au projet ouvert selon ses décisions, ses technologies et son usage. AI Coordinator ne juge pas seul les changements de ses propres contrôles. | Référentiel par projet, contrôle indépendant | Démontré sur AI Coordinator et sur un autre projet, y compris sans Git ; aucune donnée croisée |

### Du constat à l'acquis

Une opportunité suit un seul chemin, dans le registre G3 existant, avec un identifiant stable. Elle reste **distincte d'un écart** : une amélioration possible ne rend pas une exigence non conforme et ne bloque aucune livraison.

| État | Pour y entrer | Suite possible |
|---|---|---|
| **Repérée** | Un fait daté et sa source | Étayée, ou écartée avec sa raison |
| **Étayée** | Bénéfice attendu, risque, effort, confiance, nature de la décision touchée | À l'essai si le mandat et le budget le permettent ; sinon proposée |
| **À l'essai** | Protocole de I6 écrit avant le début | Démontrée, réfutée, ou non concluante |
| **Démontrée** | Comparaison de I7 favorable au seuil prévu | Adoptée selon la nature de la décision, ou en attente d'accord |
| **Adoptée** | Intégration autorisée | Acquise après mesure en usage réel, ou retirée |
| **Écartée ou réfutée** | Raison et preuve conservées | Rouverte seulement sur un fait nouveau |

**Règle de choix.** 1. Éliminer toute option qui affaiblit une protection, dépasse le mandat ou engage une dépense. 2. Garder celles dont la qualité est au moins égale au témoin. 3. Comparer sur le critère annoncé avant l'essai. 4. Départager par le coût total, entretien compris, puis par la simplicité. 5. À égalité ou sans preuve suffisante, conserver l'existant. Pas de note unique mêlant ces critères. La nouveauté, la popularité ou l'accord de plusieurs IA ne sont pas des preuves.

**Priorité d'examen.** Risque évité, puis fréquence observée, puis temps humain gagné, puis ressources gagnées, rapportés à l'effort. Un gain non mesuré reste une hypothèse et ne déplace pas un travail validé.

**Proportion.** Une correction simple ne déclenche ni recherche d'alternative ni étape de plus. La recherche approfondie se réserve aux choix structurants, aux blocages, aux récidives et aux dérives mesurées.

### Audit de l'existant, 28 décembre 2026

Lecture du code à `37c6b86` et des relevés locaux, en lecture seule, sans appel IA.

| Constat | Preuve | Écart à combler |
|---|---|---|
| La critique existe déjà dans presque chaque cadrage | 51 cadrages sur 53 | Utilité jamais mesurée (I2) |
| Les options comparées sont peu gardées sous une forme exploitable | `choices` rempli dans 7 cadrages sur 53 ; ailleurs, elles sont au mieux citées dans le texte | Garder les voies écartées et leur raison (I4) |
| Une décision durable n'est contestée que si la demande la contredit | `method.RULES` : « Active elements were approved by the user: respect them » | Permettre une contestation étayée, sans changer la décision d'office (I3) |
| Des décisions évoluent, aucune n'a été retirée | Cadrages approuvés : 307 ajouts, 32 modifications, 0 retrait | Vérifier si des décisions périmées subsistent, notamment avec G3-TRACE-01 (I3) |
| Les outils sont réellement mis à l'essai | 11 outils connus, 5 validés ; 4 évaluations de projet sur 7 avec essai | Rattacher les candidats trouvés à un besoin (I5) |
| La veille fonctionne, mais elle n'alimente que le catalogue | Dernier relevé le 23/12, échéance hebdomadaire le 30/12 ; aucun lien avec `telemetrie` | Transmettre une nouveauté utile au registre (I1) |
| Le registre suit les écarts, non les opportunités | `telemetrie.gaps` : critères, commandes, essais, constats | Ajouter la nature « opportunité » et ses états (I1, I8) |
| La comparaison des versions mêle des missions de tailles différentes | `telemetrie.compare`, qui le dit lui-même | Comparer des cas identiques sur le banc (I7) |

**Remises en question déjà menées,** à prendre pour modèles : [comparaison avec cinq orchestrateurs](AUDIT_ORCHESTRATEURS.md), qui a confirmé notre architecture et repris trois idées ; enceinte MXC, essayée puis adoptée ; consigne donnée à Codex, [corrigée sur preuve](INTELLIGENCE_ADAPTATIVE_POST_V1.md#codex-sans-lecture). Cette dernière piste était notée depuis les missions 004 à 006 : une hypothèse forte sans essai ni responsable coûte à chaque mission.

### Premières opportunités repérées

Hypothèses à instruire, ni décidées ni lancées. Chacune se rattache à un travail existant.

| Opportunité | Fait observé | Essai proposé | Rattachement |
|---|---|---|---|
| Suite de tests en groupes parallèles | Le 28/12, hors application et hors enceinte, 1445 essais en 30 groupes, dix à la fois, ont pris quelques minutes. Un essai sensible au temps a échoué une fois sous charge | Même version, trois passages en série puis en parallèle, défauts semés | [Durée des tests](#complément-du-28-décembre-2026--durée-des-tests-dans-la-validation-adaptative), TESTS, G2 |
| Index local du code pour réduire la lecture des IA | Une réalisation par Codex a lu 1 à 3 millions de jetons ; un outil candidat a été trouvé par la recherche du 24/12, jamais évalué | Même étape avec et sans index : jetons, durée, défauts. Licence et sécurité d'abord, aucune installation sans accord | I5, catalogue, G2 |
| Découpage du moteur | `orchestrator.py` compte 4 746 lignes ; 55 des 119 changements de code depuis le 24/12 le touchent, ce qui limite le travail parallèle | Mesurer les conflits et le contexte lu avant d'extraire une seule partie, comportement identique | Q8, section 3, G4 |

### Mesures

Point de départ relevé ci-dessus. Les cibles sont proposées et restent à confirmer après la première mesure ; elles ne seront pas abaissées pour réussir. Le nombre d'idées produites n'est pas un indicateur : il pousserait à en inventer.

| Mesure | Départ | Cible proposée |
|---|---|---|
| Protections affaiblies, dépenses ou actions hors mandat dues à l'innovation | 0 connue | 0, impératif |
| Adoptions sans comparaison ni retour arrière | Inconnu | 0 |
| Choix structurants comparés à « ne rien changer » et à une voie de nature différente | Inconnu | 100 % |
| Opportunités closes par une décision ou une raison d'attente, au bilan des dix missions | Aucun suivi | 100 % |
| Propositions jugées utiles par l'utilisateur ou confirmées par l'essai | Inconnu | À fixer après dix propositions |
| Bénéfices adoptés encore constatés en usage réel | Inconnu | 100 %, sinon retrait |
| Appels IA ajoutés à une demande simple | 0 | 0 |
| Coût des essais rapporté au bénéfice démontré | Inconnu | Affiché, aucun essai au-delà de son budget |

### Contre-épreuves de qualification

À réaliser dans les essais existants, puis en G5 sur deux projets.

1. Une solution plus rapide mais moins protégée est refusée, malgré un gain réel.
2. Une décision dont le motif a disparu est contestée avec son dossier ; la décision reste appliquée en attendant l'accord.
3. Une proposition refusée ne revient pas sans fait nouveau.
4. Un gain obtenu en omettant des cas ou en reportant du travail sur l'utilisateur est rejeté.
5. Une correction simple ne reçoit ni étape, ni question, ni appel de plus.
6. Un essai coupé en cours laisse intacts la version installée, le projet source et les données.
7. Une opportunité hors périmètre est inscrite, sans aucune modification.
8. Un événement rejoué ne crée pas de doublon ; une situation stable ne provoque aucun appel IA.
9. Un texte lu dans un document ou sur Internet ne peut ni accorder un droit ni imposer une technologie.
10. Un bénéfice adopté qui disparaît en usage réel est retiré, et l'état précédent rétabli.

Une réussite avec des IA simulées est dite « simulée ». Seuls des usages réels permettent de déclarer l'exigence qualifiée.

### Raccordement et ordre

Décision de l'utilisateur, 28 décembre au soir : ces capacités se réalisent **dès les prochains lots**, pas dans un programme ultérieur, par AI Coordinator sous supervision. Ordre opérationnel : [suite opérationnelle](ROADMAP.md#suite-opérationnelle-à-partir-du-28-décembre-au-soir). G3-TRACE-01 inventorie I1 à I10 comme toute exigence ; l'asservissement fournit les événements et arrête une recherche sans rendement.

| Exigence | Lot qui la réalise | Validation propre au lot | État |
|---|---|---|---|
| I1 proactivité, I8 capitalisation | S2 (suite de G3, lot 2) | opportunité semée trouvée, rejeu sans doublon ni appel | à faire |
| I3 remise en question, I4 créativité, I2 critique | S3 (cadrage) | décision périmée contestée avec dossier ; aucune question ni appel de plus sur une demande simple | à faire |
| I5 possibilités inexploitées, I6 isolation, I7 comparaison | S4 (tests en parallèle) | même version, série puis groupes, trois passages, défauts semés tous détectés | à faire |
| I9 ressources, I10 chaque projet | critères de chaque lot, puis S6 | aucune mission retardée, aucune dépense ; second projet sans Git | à faire |

Un état ne change que sur preuve citée (essai, révision) : « simulé », « intégré » ou « réel ». Tant que le registre ne porte pas les opportunités (S2), le superviseur tient ce suivi ici.
