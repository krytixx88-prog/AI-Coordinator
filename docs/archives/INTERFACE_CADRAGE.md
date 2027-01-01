# Interface Cadrage et missions

> Archive historique : ne constitue pas un chantier actif ni la spécification actuelle. Voir [ROADMAP](../ROADMAP.md) et [TASKS](../../TASKS.md).


## Parcours
1. **Demande.** L'utilisateur écrit librement. Le dossier du projet doit être un dépôt Git.
2. **Réflexion.** Le coordinateur lit une copie du dernier commit. Un chronomètre tourne et l'appel peut
   être annulé. En cas d'échec, le texte saisi est conservé.
3. **Proposition.** Objectif, solution, points de vigilance, travail prévu, critères de réussite et
   décisions attendues. Le reste est replié dans les détails.
4. **Échange.** Répondre, « Approfondir » ou demander l'« Avis d'une autre IA ». Chaque réponse est
   enregistrée comme demande de correction (`Store.decide_framing`) et produit une version reliée.
5. **Confirmation.** « Confirmer et lancer » approuve le cadrage et les tests affichés, crée les missions
   et ouvre le suivi. Le bouton reste inactif tant qu'une décision est attendue.

## Règle de fils d'exécution
Tout calcul passe par `workers.TaskRunner`. Ses résultats sont reçus par des slots d'un objet vivant dans
le fil de l'interface. Cause de l'ancien plantage : des fonctions Python étaient connectées directement au
signal du fil secondaire, où Qt les exécutait. Ne jamais reproduire cette connexion directe.

## Persistance
`coordinator.db` garde cadrages, décisions et missions. Le registre des projets ne garde que
`coordination_id`. Voir [COORDINATION.md](../COORDINATION.md) pour l'exécution et les limites.
