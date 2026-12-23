# AI Coordinator

Application Windows qui transforme une demande libre en travail réalisé, testé et contrôlé par plusieurs
agents IA, avec vos abonnements existants et sans dépense supplémentaire.

## Démarrer
1. Lancez l'installateur `AI-Coordinator-…-Installation.exe`, puis ouvrez **AI Coordinator** depuis le Bureau.
   Git doit être installé. Pour le développement : `Lancer AI Coordinator.cmd` ou `installer.ps1`.
2. Dans **Agents**, vérifiez qu'un agent avancé est disponible. Claude : `claude auth login`.
   Codex : connexion dans l'application Codex.
3. Dans **Projets**, ajoutez le dossier de votre projet, avec ou sans Git.
4. Dans **Cadrage**, décrivez ce que vous voulez, répondez, puis confirmez. L'**Accueil** propose aussi
   huit demandes prêtes à l'emploi, la méthode du projet, le choix des outils et le nettoyage local réversible.
5. Suivez la mission et récupérez le résultat dans **Missions**.

Votre projet ne change pas avant la livraison : le résultat arrive dans une branche séparée, ou reste en
attente de votre accord si le projet n'utilise pas Git.

## Documentation
[Coordination](docs/COORDINATION.md) · [Connexions aux agents](docs/CONNEXIONS_AGENTS.md) ·
[Cahier des charges](docs/CAHIER_DES_CHARGES.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Espace projet](docs/ESPACE_PROJET.md) · [Méthode](docs/METHODE.md) · [Validation V1](docs/VALIDATION_V1.md) · [Livraison Windows](docs/PACKAGING_V1.md) ·
[Feuille de route](docs/ROADMAP.md) · [Suivi](TASKS.md) · [Mentions de tiers](THIRD_PARTY_NOTICES.md)

## Tests
```powershell
$env:PYTHONPATH = "src;executor\src;."; $env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -q
```
