# Interface et découverte du projet

> Archivé le 2 janvier 2027 : état et libellés du 23 décembre 2026, remplacés par [UX_UI_V1](../UX_UI_V1.md). Les règles de la section « Sécurité » restent valables et sont rappelées dans [ESPACE_PROJET](../ESPACE_PROJET.md).

## Direction validée
Conserver la sobriété de la V0.3 : graphite texturé discret, hiérarchie claire,
divulgation progressive, alignements et composants harmonisés. Prévoir une
identité graphique et une véritable icône Windows. Manrope reste à intégrer
avec sa licence. Le démarrage Windows est constaté, pas la validation complète.

## Ajout d'un projet
L'utilisateur sélectionne un dossier de travail. Aucun TOML à fournir.
Détecter le nom, permettre sa correction, puis proposer une découverte en
lecture seule. Déduire description et étiquettes des sources réellement
analysées, avec possibilité de correction. Ne pas inventer les informations
absentes. Supprimer le champ responsable de l'interface personnelle.
Préserver la compatibilité des configurations existantes.

## Sécurité
La découverte ne lance aucun code du projet et ne modifie aucun fichier.
Les configurations internes résident hors du dépôt. La sélection du dossier
ne vaut pas autorisation de lancer des tests, de synchroniser Git, d'exécuter
des agents ou d'activer une surveillance. Les commandes et autorisations
d'exécution restent soumises à validation explicite.
Pour un dossier sans Git, signaler la limite du moteur actuel sans initialiser
un dépôt automatiquement.

## Intégration
Finaliser l'audit, raccorder la découverte, simplifier l'ajout, puis finaliser
le logo et valider le parcours Windows avec FICSIT AI.
Distinguer préparation technique et avancement métier. Ne pas simuler
les capacités non raccordées.

## État implémenté (23/12/2026)
- Sélection d'un dossier de travail dans le dialogue Projets ; le nom est proposé puis modifiable.
- Découverte en lecture seule (`services/project_discovery.py`) : nom du dossier, description du README,
  étiquettes déduites des fichiers réellement présents (python, node, rust, go, dotnet, unreal, typescript,
  cmake, docker, tests, documentation, configuration, git), branche/commit/dépôt distant Git, configurations
  TOML présentes et nombre d'éléments inventoriés. Une information absente reste vide et est signalée.
- Dossier sans Git : signalé, aucun dépôt n'y est créé. Un historique privé est proposé à la première demande : [METHODE.md](../METHODE.md).
- Le champ responsable et la saisie manuelle d'un TOML disparaissent de l'interface ; un TOML trouvé dans le
  dossier est seulement proposé. Les anciens enregistrements (TOML + responsable) restent lisibles et
  modifiables sans perdre ces valeurs.
- Aucun fichier du dossier n'est créé ou modifié, aucun code n'est lancé, aucun agent démarré ;
  l'enregistrement reste explicite.
- Tests hors Qt : `tests/test_gui_project_discovery.py`.

## Corrections Windows (23/12/2026)
- Les informations Git détectées (branche, commit, dépôt distant) sont enregistrées avec le projet et
  affichées dans le tableau et les détails, même sans TOML.
- Un projet sans TOML n'est plus « Configuration invalide » : son statut est « Découverte seule ».
  La validité du projet et la disponibilité de l'exécuteur sont distinguées ; la découverte et l'analyse
  restent utilisables, l'exécution reste explicitement refusée sans configuration.
- La colonne Statut du tableau est dimensionnée sur le libellé réel du badge, plus de texte tronqué.
- Nom, description, étiquettes et informations Git sont relus depuis le registre après redémarrage ;
  une modification sans redécouverte les conserve.

## Configurations du projet et de l'exécuteur (23/12/2026)
- Seul `executor.toml` est proposé comme configuration de l'exécuteur ; tout autre `*.toml`
  (`pyproject.toml`, `ruff.toml`…) est classé configuration du projet et affiché comme information,
  jamais enregistré comme configuration de l'exécuteur.
- Un ancien enregistrement qui pointe vers un TOML sans aucune clé de l'exécuteur n'est plus
  « Configuration invalide » : il s'affiche « Découverte seule », avec le chemin conservé et sa nature
  précisée. Un TOML qui contient des clés de l'exécuteur reste une configuration invalide à corriger.
- Test de non-régression : `tests/test_gui_project_discovery.py` et l'intégration de `test_gui_services.py`.

## Accueil : dossier et vérifications applicables (23/12/2026)
- L'en-tête du projet actif affiche le dossier du projet (avec branche/commit détectés), jamais le chemin
  d'un TOML. Les détails techniques montrent le dossier et l'état de l'exécuteur, pas le TOML.
- Les vérifications techniques sont séparées : les étapes applicables au projet (dossier renseigné, dépôt
  Git lu) comptent dans le pourcentage affiché ; celles qui exigent un exécuteur configuré (configuration,
  vérification exécutée, dernier résultat conforme) sont listées à part et non comptées.
- Un projet sans TOML peut donc afficher une préparation projet complète tout en indiquant clairement que
  l'exécuteur n'est pas configuré.
