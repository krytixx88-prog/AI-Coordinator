# Interface et découverte du projet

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

## ?tat impl?ment? (23/12/2026)
- S?lection d'un dossier de travail dans le dialogue Projets ; le nom est propos? puis modifiable.
- D?couverte en lecture seule (`services/project_discovery.py`) : nom du dossier, description du README,
  ?tiquettes d?duites des fichiers r?ellement pr?sents (python, node, rust, go, dotnet, unreal, typescript,
  cmake, docker, tests, documentation, configuration, git), branche/commit/d?p?t distant Git, configurations
  TOML pr?sentes et nombre d'?l?ments inventori?s. Une information absente reste vide et est signal?e.
- Dossier sans Git : la limite du moteur est affich?e, aucun d?p?t n'est initialis?.
- Le champ responsable et la saisie manuelle d'un TOML disparaissent de l'interface ; un TOML trouv? dans le
  dossier est seulement propos?. Les anciens enregistrements (TOML + responsable) restent lisibles et
  modifiables sans perdre ces valeurs.
- Aucun fichier du dossier n'est cr?? ou modifi?, aucun code n'est lanc?, aucun agent d?marr? ;
  l'enregistrement reste explicite.
- Tests hors Qt : `tests/test_gui_project_discovery.py`.

## Corrections Windows (23/12/2026)
- Les informations Git d?tect?es (branche, commit, d?p?t distant) sont enregistr?es avec le projet et
  affich?es dans le tableau et les d?tails, m?me sans TOML.
- Un projet sans TOML n'est plus ? Configuration invalide ? : son statut est ? D?couverte seule ?.
  La validit? du projet et la disponibilit? de l'ex?cuteur sont distingu?es ; la d?couverte et l'analyse
  restent utilisables, l'ex?cution reste explicitement refus?e sans configuration.
- La colonne Statut du tableau est dimensionn?e sur le libell? r?el du badge, plus de texte tronqu?.
- Nom, description, ?tiquettes et informations Git sont relus depuis le registre apr?s red?marrage ;
  une modification sans red?couverte les conserve.

## Configurations du projet et de l'ex?cuteur (23/12/2026)
- Seul `executor.toml` est propos? comme configuration de l'ex?cuteur ; tout autre `*.toml`
  (`pyproject.toml`, `ruff.toml`?) est class? configuration du projet et affich? comme information,
  jamais enregistr? comme configuration de l'ex?cuteur.
- Un ancien enregistrement qui pointe vers un TOML sans aucune cl? de l'ex?cuteur n'est plus
  ? Configuration invalide ? : il s'affiche ? D?couverte seule ?, avec le chemin conserv? et sa nature
  pr?cis?e. Un TOML qui contient des cl?s de l'ex?cuteur reste une configuration invalide ? corriger.
- Test de non-r?gression : `tests/test_gui_project_discovery.py` et l'int?gration de `test_gui_services.py`.

## Accueil : dossier et v?rifications applicables (23/12/2026)
- L'en-t?te du projet actif affiche le dossier du projet (avec branche/commit d?tect?s), jamais le chemin
  d'un TOML. Les d?tails techniques montrent le dossier et l'?tat de l'ex?cuteur, pas le TOML.
- Les v?rifications techniques sont s?par?es : les ?tapes applicables au projet (dossier renseign?, d?p?t
  Git lu) comptent dans le pourcentage affich? ; celles qui exigent un ex?cuteur configur? (configuration,
  v?rification ex?cut?e, dernier r?sultat conforme) sont list?es ? part et non compt?es.
- Un projet sans TOML peut donc afficher une pr?paration projet compl?te tout en indiquant clairement que
  l'ex?cuteur n'est pas configur?.
