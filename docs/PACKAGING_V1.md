# Exécutable et installateur Windows — critères de livraison finale V1

**Statut : fabriqué et essayé sur ce poste le 23 décembre 2026, version 1.0.0rc3. Logo A intégré ; choix définitif reporté après le 26 décembre.**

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

## Outils
- **PyInstaller 6.22.3** : dossier autonome, sans console. **Inno Setup 6.7.3** : installation par utilisateur, sans droits d'administrateur. Gratuits pour cet usage, installés avec l'accord de l'utilisateur.
- Environnement de fabrication à part : `%USERPROFILE%\.ai-coordinator\fabrication\venv`.

## Fabriquer
Changer la version dans `src/ai_coordinator_gui/__init__.py`, puis lancer `packaging/construire.ps1` avec `-Python` et `-InnoSetup`. Résultat dans `dist/`, hors Git. L'icône vient de `packaging/logo/icone.py`.

## Essais du 23 décembre 2026
| Essai | Résultat |
|---|---|
| Installation silencieuse | Réussie ; raccourcis Bureau et menu Démarrer |
| Ouverture par le raccourci, PATH réduit à Windows | 2,3 s, aucune bibliothèque extérieure |
| Mise à jour, programme ouvert | Refusée, programme laissé ouvert, version inchangée |
| Mise à jour, programme fermé | Réussie, anciens fichiers retirés |
| Désinstallation | Programme, raccourcis et inscription Windows retirés |
| Données | Identiques à chaque étape |
| Agents | Claude, SubQ, Ollama disponibles ; Codex épuisé, date de retour affichée |
| Tests d'un projet | Lancés avec le Python du poste, sur une copie |
| Cadrage réel avec Claude | Réussi |

Ces essais datent de la 1.0.0rc2. Refaits avec la 1.0.0rc3 : installation silencieuse par-dessus la précédente, données identiques, ouverture en 2,5 s, agents détectés, navigation à la souris. Désinstallation et PATH réduit non refaits : la recette de fabrication n'a pas changé.

Défauts vus dans le programme installé, puis corrigés : fenêtre noire de Git à chaque lecture d'un projet ; écran figé une à trois secondes à l'ouverture de Projet ou de Structure.

## Limites
- Sans signature payante, Windows peut avertir au premier lancement d'un installateur téléchargé. Non observé ici : fabriqué sur place.
- Non essayé sur un autre PC, ni sur un compte sans Python.
- Git reste nécessaire. Les tests d'un projet demandent l'outil de ce projet (Python pour un projet Python).
- Mission complète depuis le programme installé : à constater sur le pilote.
