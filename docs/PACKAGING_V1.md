# Exécutable et installateur Windows — critères de livraison finale V1

**Statut : exigé par l'utilisateur le 23 décembre 2026, à réaliser en phase de finalisation, après la validation fonctionnelle. Non commencé.**

## Critères de livraison
| Critère | Preuve attendue |
|---|---|
| Véritable exécutable Windows | `AI Coordinator.exe` s'ouvre par double-clic, sans terminal |
| Installateur autonome | Installation sur un compte sans Python ni dossier de développement |
| Indépendance | Fonctionne alors que les anciens dossiers et environnements Python du Bureau sont inaccessibles |
| Persistance | Projets, brouillons, missions, catalogue et réglages retrouvés après redémarrage et mise à jour |
| Connexions aux agents | Claude et Codex détectés depuis l'exécutable, état et quota lus, un appel réel réussi |
| Mise à jour | Une version plus récente remplace l'ancienne sans perdre de données |
| Désinstallation | Programme et raccourcis retirés ; données conservées, sauf choix explicite |
| Logo original | Cohérent avec l'identité graphite de l'application, **validé par l'utilisateur avant intégration** |
| Coût | Aucun |

## Solution pressentie, à confirmer au début de la phase
- **PyInstaller** pour l'exécutable : gratuit, éprouvé, prend en charge PySide6. Mode dossier plutôt que fichier unique : lancement plus rapide.
- **Inno Setup** pour l'installateur : raccourcis, mise à jour et désinstallation, installation par utilisateur sans droits d'administrateur. Conditions de licence à relire avant usage.

Rien n'est installé : ces outils demanderont un accord explicite. `installer.ps1` reste la solution de développement ; elle exige Python et ne remplit pas ces critères.

## Points connus à traiter
- `app.py`, `agents.py` et `catalogue.py` cherchent des fichiers à côté du code source : à rendre compatibles avec l'exécutable.
- `Lancer AI Coordinator.cmd` dépend encore de l'environnement Python de `AI-Coordinator-GUI`, sur le Bureau.
- Les tests d'un projet utilisent le Python de ce projet, jamais celui de l'application : à vérifier depuis l'exécutable.
- Sans signature payante, Windows peut afficher un avertissement au premier lancement : à constater et à documenter.
