# AI Coordinator

Application Windows pour piloter un projet, préparer et réaliser des interventions testées et contrôlées
par des agents IA, ou utiliser directement des outils de diagnostic et d'opération. Elle exploite
les ressources locales, gratuites et les abonnements que vous autorisez, sans dépense supplémentaire
autorisée par défaut. Une livraison n'est pas déclarée validée lorsque les preuves exigées manquent.

## Démarrer
1. Lancez l'installateur `AI-Coordinator-…-Installation.exe`, puis ouvrez **AI Coordinator** depuis le Bureau.
   Git est nécessaire aux interventions de développement utilisant un dépôt, pas à la définition de tout projet.
   Pour le développement d’AI Coordinator : `Lancer AI Coordinator.cmd` ou `installer.ps1`.
   Pour essayer les changements du dépôt sans réinstaller : `Lancer AI Coordinator - apercu.cmd` ouvre la version source sur la copie de profil prévue dans `.local/mode-developpement-actuel`, avec les reprises et essais automatiques suspendus. Fermer puis rouvrir l’aperçu pour charger une nouvelle révision ; l’installation et le profil d’origine restent séparés.
2. Dans **Agents IA**, vérifiez les ressources autorisées disponibles. Claude : `claude auth login` ;
   Codex : connexion dans l'application Codex. Un contrôle avancé indépendant reste exigé pour les travaux
   standards, complexes ou sensibles ; une réparation simple, bornée et prouvée peut suivre le contrôle limité prévu, avec réserve.
   Si le niveau requis manque, le résultat reste consultable mais suspendu avant livraison.
3. Dans **Projet**, cliquez sur **Ajouter** : importez le dossier exact du projet existant, avec ou sans Git,
   ou créez un projet selon le type de résultat (logiciel, livrable ou opération réelle).
   Évitez un dossier parent contenant des projets distincts, clés ou sauvegardes.
4. Décrivez le résultat attendu pour préparer une intervention à confirmer. Les outils rapides ouvrent directement leurs écrans et leurs résultats, sans créer de mission automatique.
   Pour faire contrôler puis livrer un travail déjà fait dans une branche Git, écrivez « Reprends la branche … ».
5. Suivez les interventions dans **Missions** et les étapes, preuves et travaux restants dans **Structure**. **Outils** réunit les outils du projet et la veille.
6. Dans **Gérer**, déclarez le projet terminé pour sa version actuelle, avec son résultat et ses réserves éventuelles. Archivez-le sans supprimer ses fichiers ni ses historiques ; retrouvez-le dans **Archives** et rouvrez-le pour une évolution ultérieure.

Pour une intervention de développement, le travail reste dans une copie isolée ; la livraison et
l'intégration dans le projet de référence sont distinctes. Les réserves ou preuves manquantes sont
visibles avant la décision. Les outils directs ont leur propre périmètre et annoncent ou prévisualisent
les opérations qui nécessitent un accord avant action.

L'avancement distingue les étapes déclarées dans vos documents, les preuves réelles, les travaux à
réaliser, à vérifier, à clarifier ou bloqués. Un pourcentage n'est affiché que si le périmètre recensé
est complet. Voir [état de qualification et preuves](docs/VALIDATION_V1.md) pour les limites mesurées.

## Documentation

Pour suivre le projet sans relire tout son historique : [Feuille de route et cinq axes](docs/ROADMAP.md#référence-commune-et-priorités--1er-janvier-2027), [travaux en cours](TASKS.md), [preuves et réserves](docs/VALIDATION_V1.md). La feuille de route est la référence de pilotage ; le plan de coordination détaille les lots, le cahier des charges et les documents UX/qualité conservent les exigences. Les anciennes preuves se consultent dans les archives, sans les confondre avec l'état courant.

[Coordination](docs/COORDINATION.md) · [Connexions aux agents](docs/CONNEXIONS_AGENTS.md) ·
[Cahier des charges](docs/CAHIER_DES_CHARGES.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Ergonomie](docs/UX_UI_V1.md) · [Espace projet](docs/ESPACE_PROJET.md) · [Méthode](docs/METHODE.md) · [Validation V1](docs/VALIDATION_V1.md) · [Livraison Windows](docs/PACKAGING_V1.md) ·
[Feuille de route](docs/ROADMAP.md) · [Suivi](TASKS.md) · [Mentions de tiers](THIRD_PARTY_NOTICES.md)

## Tests
```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -q --import-mode=importlib tests executor/tests qualification
```
