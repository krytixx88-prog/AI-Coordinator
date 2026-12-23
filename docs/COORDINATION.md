# Coordination automatique

De la demande libre au résultat livré. Complète [ARCHITECTURE.md](ARCHITECTURE.md).

| Module | Rôle |
|---|---|
| `agents.py` | Pilotage des CLI officielles, quotas, garde-fous de dépense, sélection |
| `reflection.py` | Cadrage par une IA qui lit une copie du dernier commit ; avis d'une autre IA |
| `framing.py`, `coordinator.py` | Contrat de cadrage, décisions, missions (existants, étendus) |
| `orchestrator.py` | Plan, réalisation, tests, contrôle, corrections, livraison, reprise |
| `toolbox.py` | Décisions du catalogue, appliquées au cadrage et aux missions |
| `workspace.py` | Huit actions : demande préparée et faits réunis sans IA |
| `method.py` | Sept phases et référentiel du projet, rejoués depuis les cadrages validés : [METHODE.md](METHODE.md) |
| `local_history.py` | Historique privé d'un dossier sans Git |
| `cleanup.py` | Nettoyage local : analyse, quarantaine, restauration, suppression |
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
   n'accepte qu'une avance rapide sans perte. Sans Git, ce même bouton ajoute le résultat au dossier, ou
   refuse sans rien changer si vos modifications touchent les mêmes lignes.

## Contrôle renforcé
- Le contrôleur suit le code en amont et en aval avant de signaler un défaut, et cite ce qu'il a lu.
- Un défaut « bloquant » sans preuve, ou dans un fichier inexistant, devient une simple remarque.
- Un critère que le contrôle a oublié est affiché « non vérifié », jamais réussi.
- L'application mesure et lui signale les tests supprimés ou désormais ignorés.

## Outils du catalogue
Les règles sont appliquées par le programme, pas laissées à l'appréciation de l'IA :

| Décision dans le catalogue | Effet |
|---|---|
| Validé et présent sur ce poste | Lancé avant et après les changements, sauf si le coordinateur l'écarte avec une raison |
| Validé mais absent, ou pas encore décidé | Peut seulement être proposé |
| Refusé | Écarté du cadrage. S'il est ajouté aux dépendances, la mission doit le retirer |

Une décision modifiée après le cadrage est relue au lancement. Un outil qui échoue après les changements,
mais réussissait avant, déclenche une correction. Quatre contrôles sont connus : compileall, Ruff, Bandit et
Gitleaks. Leurs commandes sont écrites dans `toolbox.py` ; rien de lu sur Internet ne devient une commande.
Seul compileall, fourni avec Python, est validé d'office. Rien n'est installé. Les autres outils du catalogue
orientent la réflexion, mais l'application ne sait pas les lancer.

## Sélection et repli
Une étape complexe va à un agent avancé, ou au coordinateur choisi par l'utilisateur. Une étape simple
va d'abord à un agent gratuit autorisé. Un échec ou un quota épuisé fait passer à un autre agent
compétent, chacun une seule fois par étape. S'il n'en reste aucun, la mission est suspendue avec sa
raison : la qualité n'est jamais abaissée en silence.

| Erreur | Réaction |
|---|---|
| Panne passagère (service saturé, réseau) | Trois nouveaux essais après 1, 2 et 4 min ; deux pendant la réflexion |
| Forfait épuisé | Autre agent compétent, sinon reprise automatique à l'heure annoncée |
| Crédits insuffisants, risque de dépense | Agent écarté, aucune reprise automatique |
| Connexion perdue, outil absent | Autre agent, sinon suspension |

## Interruptions
**Reprise automatique.** Elle n'a lieu qu'après un forfait épuisé dont l'heure de retour est connue, une minute
après, application ouverte. Le forfait est relu juste avant : s'il n'est pas revenu ou si des crédits payants
risquent d'être utilisés, rien ne démarre. Trois reprises au maximum ; une limite rencontrée de nouveau dans
les cinq minutes l'arrête. « Ne pas reprendre seule » la désactive pour la mission.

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
(clones temporaires), `rapports\`, `mesures.json` (derniers tests mesurés), `recherches.json` (outils trouvés), `quarantaine\`, `historiques\` (dossiers sans Git). Le catalogue est dans `%USERPROFILE%\.ai-coordinator\catalogue.db`. Les clones des missions arrêtées sont conservés.

## Limites connues
- Dans un projet Git, au moins un commit est nécessaire et les modifications non enregistrées ne sont pas vues. Sans Git, l'état du dossier est enregistré dans un historique privé avant chaque demande.
- Le programme Git doit être installé sur l'ordinateur, même pour un projet qui ne l'utilise pas.
- Les tests s'exécutent avec les droits Windows de l'utilisateur, sur du code écrit par une IA.
- Un clone n'a ni dépendances installées ni fichiers ignorés : certains projets exigent une commande adaptée.
- La reprise automatique exige que l'application soit ouverte.
