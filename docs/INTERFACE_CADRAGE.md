# Interface Cadrage et missions

## Parcours raccordé
La vue Cadrage de l'interface V0.3 relie le projet actif aux moteurs existants :

1. **Projet actif et brouillon** : le projet actif vient du registre GUI, le brouillon d'intention
   enregistré est relu et modifiable ; il reste stocké localement.
2. **Sources réelles** : `framing_sources.collect_sources` lit les objets Git du HEAD local du dossier
   du projet. Aucun code du projet n'est exécuté, aucun fichier n'est modifié.
3. **Génération** : `framing.analyze` reçoit un fournisseur IA réel (`ai_provider.py`, configuré par
   variables d'environnement). Le calcul tourne dans un fil séparé : l'interface n'est pas bloquée.
   Une seule réparation de forme est possible, jamais de relance automatique.
4. **Affichage** : objectif, exigences, risques, questions, sources citées et critères de validation ;
   hypothèses, exclusions, dépendances, lots et sources manquantes dans les détails.
5. **Décision** : approbation, rejet ou demande de correction via `Store.decide_framing`, avec une
   raison obligatoire. Une approbation exige l'absence de questions et de sources manquantes, et des
   critères de validation.
6. **Missions** : `Store.create_framing_missions` n'est appelé que sur clic explicite, après
   approbation. Les missions sont créées en attente, une seule fois.

## Persistance et identité
- Les cadrages et décisions vivent dans le Store de cadrage (`coordinator.db`), à côté du registre GUI
  mais dans un fichier séparé, hors de tout dépôt.
- Le registre GUI ne garde qu'un identifiant `coordination_id` vers le projet du Store : aucune
  duplication des noms, missions ou décisions.
- Le projet du Store est créé une seule fois, à la première génération, puis réutilisé.

## Sécurité
- Les contenus des sources sont traités comme des données non fiables, jamais comme des instructions.
- Aucun agent n'est lancé, aucune mission n'est créée sans approbation explicite du joueur.
- Le fournisseur IA ne reçoit que les sources choisies et les règles de cadrage ; la clé éventuelle
  reste dans l'environnement.

## Limites réelles
- Le fournisseur IA doit être configuré (`AI_COORDINATOR_MODEL`, éventuellement `AI_COORDINATOR_BASE_URL`
  et `AI_COORDINATOR_API_KEY`) ; sans configuration, l'erreur est affichée et rien n'est généré.
- La lecture des sources exige un dossier Git ; un dossier sans Git est refusé avec sa raison.
- L'analyse sémantique dépend du modèle choisi ; elle n'est pas validée en jeu.
- L'interface Qt n'est pas couverte par les tests hors Qt dans cet environnement.
