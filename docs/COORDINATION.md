# Coordination automatique

De la demande libre au résultat livré. Complète [ARCHITECTURE.md](ARCHITECTURE.md).

| Module | Rôle |
|---|---|
| `agents.py` | Pilotage des CLI officielles, quotas, garde-fous de dépense, sélection |
| `reflection.py` | Cadrage par une IA qui lit une copie du dernier commit ; avis d'une autre IA |
| `framing.py`, `coordinator.py` | Contrat de cadrage, décisions, missions (existants, étendus) |
| `orchestrator.py` | Plan, réalisation, tests, contrôle, corrections, livraison, reprise |
| `src/ai_coordinator_gui/services/coordination.py` | Façade sans Qt pour l'interface |

## Parcours
1. **Cadrage.** Le coordinateur lit une copie temporaire du dernier commit. Les fichiers non suivis par
   Git (`.env`…) n'y figurent pas. Seuls leurs noms et leurs tailles sont transmis, avec les branches et copies de travail. Chaque réponse de l'utilisateur produit une nouvelle version reliée
   à la précédente, avec tout l'historique. Les sources citées sont vérifiées.
2. **Confirmation.** Un seul clic. Elle est impossible tant qu'une question ou une information
   indispensable reste ouverte. L'utilisateur voit et approuve les commandes de test.
   Ces tests sont d'abord lancés sur le projet non modifié, avant tout appel à une IA : s'ils échouent
   déjà, la mission se met en pause et propose de modifier la commande ou de continuer.
3. **Plan.** Une étape par lot validé : consigne complète, fichiers, dépendances, difficulté. Le plan est
   refusé s'il ne couvre pas exactement les lots ou contient une boucle.
4. **Réalisation.** Dans un clone privé. Deux étapes sans fichier commun peuvent avancer ensemble ; un
   conflit fait refaire l'étape à la suite. Les fichiers sensibles (`.env`, `.git`, workflows GitHub)
   et les liens symboliques sont refusés.
5. **Tests**, avant et après, sur une copie propre, par l'exécuteur Windows existant.
6. **Contrôle** par un autre agent si possible ; sinon l'écran et le rapport disent qu'il n'est pas indépendant.
7. **Corrections**, deux au maximum, suivies à chaque fois de nouveaux tests et d'un nouveau contrôle.
8. **Livraison.** Une branche `ai-coordinator/…` apparaît dans le projet, avec un rapport. La branche
   courante et les fichiers ne changent que si l'utilisateur choisit « Intégrer au projet », qui
   n'accepte qu'une avance rapide sans perte.

## Sélection et repli
Une étape complexe va à un agent avancé, ou au coordinateur choisi par l'utilisateur. Une étape simple
va d'abord à un agent gratuit autorisé. Un échec ou un quota épuisé fait passer à un autre agent
compétent, chacun une seule fois par étape. S'il n'en reste aucun, la mission est suspendue avec sa
raison : la qualité n'est jamais abaissée en silence.

## Interruptions
Suspendre, fermer l'application ou perdre le processus conserve les étapes terminées. La reprise repart
du dernier commit enregistré. Un verrou du système empêche deux exécutions de la même mission.
« Modifier les tests » remplace la commande d'une mission en pause, puis la reprend.
Si les vérifications ne sont pas concluantes, rien n'est livré sans décision de l'utilisateur.

## Affichage
La progression est la part d'étapes terminées. Le temps restant vient des durées observées et reste
« Inconnu » avec moins de trois mesures par type d'étape. Le coût est constaté ou dit non vérifiable.
Une étape exécutée dont les tests échouent affiche « Échec constaté », jamais « Terminé ».

## Données locales
Dans `%LOCALAPPDATA%\AI-Coordinator-GUI` : `coordinator.db` (cadrages, missions), `missions.db`
(exécutions), `agents.json` (autorisations), `quota-claude.json` (dernier quota communiqué), `verifications.json` (commandes approuvées), `travail\`
(clones temporaires), `rapports\`. Les clones des missions arrêtées sont conservés.

## Limites connues
- Projet Git avec au moins un commit obligatoire ; les modifications non enregistrées ne sont pas vues.
- Les tests s'exécutent avec les droits Windows de l'utilisateur, sur du code écrit par une IA.
- Un clone n'a ni dépendances installées ni fichiers ignorés : certains projets exigent une commande adaptée.
- Pas de reprise automatique à la remise à zéro d'un quota : il faut cliquer sur « Reprendre ».
