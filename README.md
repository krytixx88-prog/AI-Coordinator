# AI Coordinator

Application Windows qui transforme une demande libre en travail réalisé, testé et contrôlé par plusieurs
agents IA, avec vos abonnements existants et sans dépense supplémentaire.

## Démarrer
1. Lancez l'installateur `AI-Coordinator-…-Installation.exe`, puis ouvrez **AI Coordinator** depuis le Bureau.
   Git doit être installé. Pour le développement : `Lancer AI Coordinator.cmd` ou `installer.ps1`.
2. Dans **Agents IA**, vérifiez qu'un agent avancé est disponible. Claude : `claude auth login`.
   Codex : connexion dans l'application Codex.
3. Dans **Projet**, cliquez sur **Ajouter** : importez un dossier existant, avec ou sans Git, ou créez un projet.
4. Décrivez ce que vous voulez, ou choisissez une des huit actions, puis envoyez. Répondez aux questions et
   confirmez : rien ne commence avant.
   Pour faire contrôler puis livrer un travail déjà fait dans une branche Git, écrivez « Reprends la branche … ».
5. Suivez la mission et récupérez le résultat dans **Missions** ; l'avancement prouvé est dans **Structure**.
   **Outils** réunit les outils du projet et la veille.

Votre projet ne change pas avant la livraison : le résultat arrive dans une branche séparée, ou reste en
attente de votre accord si le projet n'utilise pas Git.

## Documentation
[Coordination](docs/COORDINATION.md) · [Connexions aux agents](docs/CONNEXIONS_AGENTS.md) ·
[Cahier des charges](docs/CAHIER_DES_CHARGES.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Ergonomie](docs/UX_UI_V1.md) · [Espace projet](docs/ESPACE_PROJET.md) · [Méthode](docs/METHODE.md) · [Validation V1](docs/VALIDATION_V1.md) · [Livraison Windows](docs/PACKAGING_V1.md) ·
[Feuille de route](docs/ROADMAP.md) · [Suivi](TASKS.md) · [Mentions de tiers](THIRD_PARTY_NOTICES.md)

## Tests
```powershell
$env:PYTHONPATH = "src;executor\src;."; $env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -q
```
