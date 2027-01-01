# Audit final des performances des tests rc17

> Archive historique : ne constitue pas un chantier actif ni la spécification actuelle. Voir [ROADMAP](../ROADMAP.md) et [TASKS](../../TASKS.md).


**Décision proposée — ne pas intégrer en l’état.** Le refus attendu sous AppData reste en échec sur la rc17 témoin et sur cette branche. Les objectifs de 600 s puis de 300 s cumulées ne sont pas démontrés. Aucune rc18, fusion ou installation.

Base publiée `fdce905`, branche `perf/tests-rc17`, worktree dédié. Les commits suivants jusqu’à `c488cdf` ne changent que la documentation. Mesures Windows avec le Python 3.12.10 de qualification, pytest 9.2.0 et Qt hors écran. Les tests emploient des agents simulés et les vrais processus de contrôle.

## Confinement à traiter en priorité

Le test `test_mxc.py::test_a_folder_the_enclosure_cannot_examine_is_the_walls_fault_and_starts_nothing` force MXC, même pendant la suite sans MXC. L’assertion de la ligne 159 attend une AgentError. Le processus démarre et écrit lance.txt dans son répertoire temporaire. Reproduit isolément avec Git standard et pytest direct sur une exportation intacte de fdce905 puis sur la branche, sans le lanceur. Reproduit à nouveau avec MXC actif lors du dernier rejeu.

Le répertoire de travail est explicitement autorisé en écriture. Avant de lancer le programme, relay.unreadable remonte ses parents avec os.lstat. Le test suppose un parent non consultable sous AppData. Ce refus ne survient pas dans le contexte mesuré. La différence de comportement Windows avec la qualification initiale reste inexpliquée. Cette écriture n’établit pas une sortie de l’enceinte. Les contrôles de portée en lecture et écriture, de séparation des commandes et de refus du moteur inconnu passent. Aucune protection, assertion ou limite de temps assouplie.

Pour lever la réserve, comparer sur le poste de référence le premier parent non consultable, l’identité Windows, la localisation du temporaire et les droits effectifs du processus isolé avec ceux du poste de qualification. Maintenir le refus et vérifier l’absence de création du témoin avant qualification.

## Mesures

| Passage | Résultat | Durée |
|---|---|---:|
| rc17 publiée, quatre groupes, d’après VALIDATION_V1 | Sans MXC 837 réussites, 1 ignoré. Avec MXC 834 réussites, 3 ignorés, 1 échec temporel | environ 26 min par mode |
| Premier passage complet de cette branche sans MXC, quatre groupes et dix cas isolés avant eux | 838 terminés, 824 réussis, 13 échecs, 1 ignoré, sortie 1 | 763,32 s |
| Reprise sans MXC, un groupe et phase isolée | 15/15, dont les 12 anciens échecs graphiques et les deux tests qui les précédaient | 105,58 s |
| Reprise avec MXC, un groupe | 8/9, seul AppData échoue | 31,89 s |
| Tests indépendants du lanceur | 9/9 | 0,35 s |

Les rejeux sont ciblés et ne remplacent pas le résultat complet. Les échecs précoces et la charge différente empêchent d’attribuer l’écart apparent de 51 % à l’optimisation. Sur quatre scénarios MXC, le premier essai est même passé de 73,96 à 89,66 s dans pytest. La suite intégrale avec MXC et le nouveau passage intégral sans MXC après corrections restent à faire après traitement du blocage. Aucun gain cumulé certifié.

### Coûts observés sans MXC

- 15 609 commandes Git, 1 488,48 s cumulées, soit 95 ms en moyenne. Les clones représentent 208 s. Les 370 commandes en enceinte prennent 538,03 s. Les compteurs de copies, processus et ouvertures se recouvrent.
- Les groupes parallèles cumulent 619 à 668 s chacun. Leur maximum dépasse la moyenne de 27,21 s. À travail identique, la répartition seule ne suffit pas. Même parfaitement réparties sur quatre groupes, les phases mesurées demanderaient environ 713 s avec les 72 s isolées, hors collecte.
- Les cas les plus lents concernent l’adoption d’une branche à réparer (49 s) et les contrôles avec corrections successives (48 et 47 s). Le test d’arrêt sur deux fichiers de 3 Go passe de 36,22 à 21,49 s après demande de fichiers creux NTFS. Une observation par configuration, tailles réelles vérifiées et assertions inchangées.

## Correctifs et portée

1. Un même processus exécutant le test de choix MXC puis celui des détails Git reproduit le code 128 avec les deux exécutables Git. Une restauration globale par patch.dict(os.environ) supprime sous Windows une valeur vide et Git signale « missing config value GIT_CONFIG_VALUE_0 ». Les deux tests concernés restaurent uniquement leur propre variable. Le rejeu ordonné réussit. Git standard reste le choix par défaut.
2. Les lectures Git compatibles sont réunies, le SHA du commit vient directement de la création et les fins de ligne déjà normalisées ne sont pas retraitées. Le dépôt de départ synthétique est copié par test depuis une préparation par processus. Les index, bases et dossiers d’écriture restent privés. Pas de cache de verdicts, de permissions ou d’enceintes actives.
3. Le lanceur répartit selon les coûts précédents du même mode ou une estimation initiale. Il vérifie la collecte commune, les phases uniques, les sorties et les résultats. Un groupe vide peut retourner 5 uniquement si aucun cas ne lui est attribué. Les processus Python et les commandes en enceinte sont mesurés. Leur remplacement par des simulations n’a pas été retenu.

## Preuves et validation restante

[Mesures complètes sans MXC](../../qualification/rc17-sans.json) et [résultats ciblés](../../qualification/rc17-rejeux.json). Les journaux détaillés sont dans les dossiers voisins du worktree portant les mêmes noms. Les erreurs initiales sont conservées.

Après levée du blocage, exécuter séquentiellement depuis la racine, avec le Python de qualification et des dossiers de sortie neufs. Adapter le nombre de groupes à la mémoire libre. Aucune mission, fabrication ou autre suite en parallèle.

~~~text
python -m pytest -q -p no:cacheprovider qualification/test_suite.py
python qualification/suite.py ../mesure-sans --mode sans --jobs 4
python qualification/suite.py ../mesure-mxc --mode mxc --jobs 4
python qualification/bilan_suite.py ../mesure-sans
python qualification/bilan_suite.py ../mesure-mxc
~~~

Comparer les mêmes identifiants, les motifs des ignorés, la couverture et les seuils de la rc17. Exiger zéro échec, aucune omission ni double exécution et les contrôles de sécurité inchangés. Pour conclure sur les performances, comparer les médianes de trois paires de passages comparables, en distinguant démarrage froid et chaud, avec et sans historique de répartition.

## Reprise et validation, 27 décembre 2026

- **Suite MXC de Codex** : 823 réussis, 3 ignorés, 12 échecs. Onze essais travaillaient sous AppData, refusé par la protection : neuf corrigés par Codex dans `test_agents.py`, deux autres dans `test_selection.py` et `test_ressources.py`. La protection est inchangée. `test_agents.py` : 53 sur 53 dans les deux modes.
- **Délai sur gros fichier** : 3,6 s pour 1 s admise. La cause est l'essai. `truncate` de Python écrit chaque zéro, même dans un fichier creux ; Windows met ensuite 3,2 à 3,4 s à ouvrir le second fichier de 3 Go tout neuf, et aucun programme ne peut interrompre cette ouverture. Avec un fichier réellement creux, elle prend moins de 20 ms. Taille et lectures réelles, seuil de 1 s inchangé.
- **Délai du relevé de nettoyage** : la mesure comptait Git, lancé avant l'arrêt. Elle part maintenant de l'arrêt, avec 1 s admise au lieu de 3. Six passages simultanés réussis.
- **Limite** : ouvrir un très gros fichier que Windows vient d'écrire peut retarder un arrêt de quelques secondes.

Suite complète, réunie à D60 à D62. Sans MXC : 861 essais, 860 réussis, 1 ignoré, aucun échec, 16 min 12 s. Avec MXC : 861 essais, 858 réussis, 3 ignorés, aucun échec, 13 min 31 s. Un seul passage par mode : aucune conclusion sur les médianes.
