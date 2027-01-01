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
   Des lots simples et compatibles sont ensuite réunis dans un même appel, sans perdre leur suivi :
   [limites et mesures](PLAN_COORDINATION.md).
4. **Réalisation.** Dans un clone privé. Deux étapes sans fichier commun peuvent avancer ensemble ; un
   conflit fait refaire l'étape à la suite. Les fichiers sensibles (`.env`, `.git`, workflows GitHub)
   et les liens (symboliques ou jonctions Windows) sont refusés. Avant chaque remise à zéro, un lien qui sort du dossier
   de mission est retiré sans être suivi : Git effacerait sinon les fichiers qu'il désigne.
5. **Tests**, avant et après, sur une copie propre, par l'exécuteur Windows existant.
6. **Contrôle** par un autre agent si possible ; sinon l'écran et le rapport disent qu'il n'est pas indépendant.
7. **Corrections**, deux au maximum, suivies à chaque fois de nouveaux tests et d'un nouveau contrôle.
8. **Livraison.** Une branche `ai-coordinator/…` apparaît dans le projet, avec un rapport : résumé et anomalies d’abord, preuves dans des volets. « Ouvrir le rapport » en affiche une page lisible (`.html`, refaite à chaque ouverture à côté du `.md`, qui reste la référence). Sur demande, elle seule est envoyée au dépôt distant, sans force, avec une demande de fusion si `gh` est connecté. La branche
   courante et les fichiers ne changent que si l'utilisateur choisit « Intégrer au projet », qui
   n'accepte qu'une avance rapide sans perte. Sans Git, ce même bouton ajoute le résultat au dossier, ou
   refuse sans rien changer si vos modifications touchent les mêmes lignes.

## Contrôle renforcé
- Le contrôleur suit le code en amont et en aval avant de signaler un défaut, et cite ce qu'il a lu.
- Un défaut « bloquant » sans preuve, ou dans un fichier inexistant, devient une simple remarque.
- Un critère que le contrôle a oublié est affiché « non vérifié », jamais réussi.
- L'application mesure et lui signale les tests supprimés ou désormais ignorés.
- Il reçoit les comptes rendus entiers des agents et reprend chaque contradiction qu'ils n'ont pas réglée. Une coupe est toujours dite.
- Un petit défaut prouvé et sans risque est corrigé une seule fois, puis testé et contrôlé de nouveau. Si aucune IA n'est disponible, le résultat déjà contrôlé est livré.
- **Fiabilité du rapport** : à la livraison puis avant l'intégration, `fiabilite.py` confronte les affirmations aux différences Git, aux tests, aux appels et aux critères, sur le PC et sans IA. Chaque point est confirmé, à lire ou critique ; aucune note. Un point critique bloque l'intégration : branche modifiée depuis le contrôle, tests d'une autre version, fichier dit intact mais modifié, défaut non résolu.
- **Approfondir le contrôle** (facultatif) : relecture par une autre IA que celles qui ont réalisé le travail. Si aucune n'est disponible, rien n'est lancé. Un échec garde le contrôle précédent ; un défaut trouvé rouvre la correction ordinaire.

## Outils du catalogue
Les règles sont appliquées par le programme, pas laissées à l'appréciation de l'IA :

| Décision dans le catalogue | Effet |
|---|---|
| Autorisé et présent sur ce poste | Lancé si la mission modifie des fichiers qu'il sait contrôler, sauf si le coordinateur l'écarte avec une raison |
| Autorisé mais absent, ou pas encore décidé | Peut seulement être proposé |
| Refusé | Écarté du cadrage. S'il est ajouté aux dépendances, la mission doit le retirer |

Une décision modifiée après le cadrage est relue au lancement. Un outil qui échoue après les changements,
mais réussissait avant, déclenche une correction. Quatre contrôles sont connus : compileall, Ruff, Bandit et
Gitleaks. Leurs commandes sont écrites dans `toolbox.py` ; rien de lu sur Internet ne devient une commande.
Seul compileall, fourni avec Python, est autorisé d'office. Installer demande un accord et se fait hors du projet. Un outil qui
signalait déjà des points avant la mission ne la bloque que s'il en signale davantage après. Les autres outils orientent la
réflexion : les adopter passe par une mission.

## Sélection et repli
**Principe fondamental : le développement continue malgré l'indisponibilité d'une IA** (utilisateur, 27 décembre 2026).
- Aucune attente de renouvellement tant qu'une autre IA autorisée, disponible et assez compétente peut prendre l'étape. L'application choisit et bascule seule.
- La mission n'attend que s'il ne reste personne. Elle reprend dès qu'une IA suffisante revient, sans attendre le forfait de la première, application ouverte.
- Sans seconde IA pour contrôler, la mission continue et le contrôle est annoncé non indépendant. QF3 reste alors ouvert.
- La continuité ne passe jamais avant la sécurité, le niveau exigé ou l'absence de dépense. Avec des crédits payants actifs ou d'état inconnu, aucun nouvel appel à Claude ou Codex dès 90 % du forfait. Un appel déjà parti peut dépasser ce point : une dépense constatée chez Claude l'arrête ensuite.

Chaque étape reçoit un niveau minimal, puis va au plus petit modèle suffisant. Aucune IA n'est appelée
pour choisir. Le modèle et la raison du choix sont enregistrés, affichés dans Missions et repris dans le rapport.

| Travail | Niveau minimal |
|---|---|
| Cadrage, planification | avancé |
| Lot `simple` avec des tests | économique ; sans test : courant |
| Lot `standard`, ou lot unique repris du cadrage | courant |
| Lot `complex`, ou sujet sensible (sécurité, migration, concurrence, paiement, suppression de données) | avancé |
| Contrôle | un niveau au-dessus de l'auteur, au plus avancé |
| Correction | un niveau au-dessus du travail refusé |

**Raisonnement.** L'effort est fixé par modèle dans `ressources_ia.json`, lecture et écriture à part, et imposé à chaque appel : les réglages personnels des outils n'y changent rien.
Claude Opus : élevé pour cadrer et contrôler, moyen pour écrire, ou pour toute l'étape si la demande est simple et la relecture légère. Sonnet et Haiku : moyen. Codex : élevé avec son modèle principal,
moyen avec le modèle courant. Le changement de modèle suit la difficulté ; l'effort, lui, ne varie pas encore selon les résultats observés.

Parmi les agents autorisés, disponibles et d'un niveau suffisant, l'ordre est : pas d'échecs répétés pour ce
type de travail, autre agent que l'auteur pour un contrôle, agent déjà au travail pour une première correction,
niveau le plus proche du besoin, coordinateur choisi, réussite nettement meilleure pour ce type de travail (dix
résultats chacun, 50 points d'écart au moins), forfait utilisé à moins de 80 %, gratuit, puis le plus rapide si
chacun a au moins trois mesures. Réussite et vitesse comparent lecture avec lecture, écriture avec écriture. Seul le coordinateur choisi par l'utilisateur peut être sous le niveau.

**Bascule.** Forfait, compte ou panne écartent l'agent entier pour l'étape. Un travail inutilisable n'écarte que
le modèle fautif : un modèle plus fort du même compte peut reprendre. Chacun est appelé une fois au plus par étape.
Le suivant reçoit la cause du refus et, s'il y en a, la différence inachevée : 20 000 caractères au plus, sans
fichier protégé, signalée comme non vérifiée. Le dossier repart du dernier commit. S'il ne reste
personne, la mission attend avec sa raison : le niveau n'est jamais abaissé en silence.

**Observations.** Dix derniers résultats par modèle, lecture et écriture séparées. Un travail accepté puis réfuté par
les contrôles devient un échec, seulement si son auteur est certain. Deux échecs de suite en sept jours font passer
le modèle derrière les autres. Un résultat compte 60 jours, et ne compte plus si le modèle
derrière le même nom a changé ; il reste conservé. « Oublier les observations », dans le diagnostic avancé d'Agents IA, efface tout.

**Référentiel transmis.** Le cadrage reçoit jusqu'à 45 000 caractères du référentiel, une mission déjà cadrée 20 000 :
règles d'abord, puis ce qui touche sa demande, chaque élément avec ses parents et dépendances. Ce qui manque est dit.

| Erreur | Réaction |
|---|---|
| Quota / forfait épuisé | Repli immédiat ; sinon reprise automatique seulement au reset connu, avec la marge existante |
| Sortie trop volumineuse | Repli immédiat ; limite propre à cette demande, sans rendre l'agent indisponible pour les suivantes |
| Agent/modèle absent ou indisponible | Repli vers un agent autorisé ; sinon suspension avec le diagnostic |
| Authentification perdue | Repli vers un agent déjà autorisé ; sinon suspension, sans tentative de connexion |
| Panne temporaire ou timeout | Repli immédiat, un appel au plus par agent pour cette étape ; pas de longue attente ni de doublon. Si personne ne peut prendre le relais après une panne temporaire : un nouvel essai pendant la réflexion, trois reprises automatiques espacées (1, 2, 4 min) pour une mission |
| `Retry-After` / reset communiqué | Aucun nouvel appel à cet agent avant l'heure indiquée ; échéance conservée dans son état |
| Crédits payants ou coût détecté | Agent écarté ; aucune relance de cet agent |
| Annulation | Arrêt sans basculement ; le travail déjà validé reste conservé |

Une panne temporaire sans échéance communiquée impose une courte mise en indisponibilité locale
(15 s), puis une reprise explicite peut réévaluer l'agent. Une échéance `Retry-After` fournie par le
fournisseur remplace ce délai. Les agents désactivés, incompatibles avec la tâche et ceux déjà
essayés ne sont pas sondés à nouveau pendant la sélection. Aucun agent faible n'est substitué à un
coordinateur complexe ou à un avis indépendant. Un changement d'autorisation ou de coordinateur
invalide le cache de disponibilité de l'agent concerné.

Le cadrage réutilise le même snapshot, les mêmes sources et le même contexte pour son repli ; il ne
persiste le brouillon qu'après une réponse valide. L'orchestration repart du dernier commit enregistré :
les écritures partielles d'un appel raté sont retirées du dossier avant le repli, tandis que le plan et les étapes
terminées restent acquis. Le repli n'ajoute aucun fournisseur, moyen de facturation ou appel de
contrôle : il reste dans les agents déjà autorisés pour la tâche.

## Interruptions
**Reprise automatique.** Après un forfait épuisé dont l'heure de retour est connue, elle a lieu une minute
après, application ouverte. Le forfait est relu juste avant : s'il n'est pas revenu ou si des crédits payants
risquent d'être utilisés, rien ne démarre. Une mission arrêtée faute d'agent repart aussi dès qu'une IA autorisée et
assez compétente redevient disponible, même sans heure connue ; jamais si les agents ont échoué dans le travail lui-même. Ce qu'une IA annonce (heure de
retour, disponibilité) peut être faux ou absent : seules les reprises sans aucune étape terminée comptent, chacune deux fois plus
espacée que la précédente (10, 20, 40 min…). Après huit de suite, environ une journée, l'utilisateur est prévenu ; sa relance
remet le compte à zéro. Une heure déjà passée vaut heure inconnue. « Ne pas reprendre seule » la désactive pour la mission.

Une panne temporaire sans remplacement est retentée trois fois (1, 2, 4 min), après l'éventuel
`Retry-After`, puis suit le même espacement ; l'état de disponibilité est vérifié avant tout appel.
Un timeout bascule immédiatement ; s'il ne reste aucun remplacement, une seule reprise automatique
peut avoir lieu après une minute, puis l'utilisateur décide. Cette reprise ne se confond pas avec les
trois reprises réservées aux pannes temporaires.
**Dossier de relais.** Constitué à partir des faits enregistrés, jamais d'un dernier message de l'IA sortante : demande, décisions, plan et étapes terminées ; raisons d'arrêt de chaque IA précédente ; douze dernières actions vues ; travail commencé, signalé comme non vérifié. La consigne en porte 20 000 caractères, et 6 000 de chacun des deux travaux plus anciens ; le travail entier est lisible dans le dossier, jamais enregistré dans le projet, sans fichier protégé. L'empreinte de chaque partie est vérifiée avant la transmission ; ce qui manque (partie absente ou modifiée, fichier binaire ou protégé) est dit à l'IA suivante et dans l'historique. Une étape finie à côté d'une autre puis coupée avant leur réunion est retrouvée et réunie ; introuvable ou en conflit, elle est refaite. Un envoi ou une intégration coupés avant d'être notés sont vérifiés, pas répétés.

Suspendre, fermer l'application ou perdre le processus conserve les étapes terminées. La reprise repart
du dernier commit enregistré. Un verrou du système empêche deux exécutions de la même mission.
Un travail interne arrêté sans prévenir ou une erreur inattendue donne lieu à une seule relance automatique ; la suivante est montrée.
Claude écrit en continu : dix minutes sans aucun signe l'interrompent et une autre IA autorisée prend le relais. Les autres
outils n'émettent pas toujours en continu : leur délai maximal de 20 minutes s'applique, et le silence est affiché dès 3 minutes.

## Tests d'une mission
Le coordinateur choisit, lance et interprète les tests ; l'utilisateur n'a pas à le faire. Avant toute IA, il vérifie que la commande
se lance ; sinon il la remplace par celle que le projet révèle, vérifiée. Après modification : tests liés aux fichiers changés, seulement s'ils peuvent faire gagner du temps,
puis suite entière. Chaque échec est rejoué sur la version d'origine puis seul, et classé nouveau, déjà présent ou
instable. Seul un nouvel échec déclenche une correction. Rien n'est masqué : les autres sont nommés à la livraison et dans
le rapport. Une commande qui échoue sans nommer de test est relancée une fois sur la même version : un incident passager ne coûte aucun
appel. Si elle échoue encore, échec déjà présent : réserve et décision.
La commande reste consultable et remplaçable dans « Diagnostic avancé ».

Si les vérifications ne sont pas concluantes, rien n'est livré sans décision de l'utilisateur.

## Affichage
Le bloc sous le titre dit ce qui se passe vraiment : étape, IA et modèle, dernière action communiquée par l'outil (lecture,
modification, recherche, rédaction, avancement des tests). Le point respire seulement si l'outil a donné signe de vie. Une attente
indique sa cause et son échéance ; suspension, relais, blocage et décision sont distincts. Aucun appel n'est fait pour cela.
La progression est la part d'étapes terminées. Le temps restant est une fourchette tirée des missions du même projet ; il
n'apparaît qu'avec cinq mesures par type d'étape, sans trop d'écart entre elles. Le coût n'apparaît que si un service est facturé à
l’usage ; le rapport de télémétrie le conserve toujours, avec le volume envoyé et produit par appel.
Une étape exécutée dont les tests échouent affiche « Échec constaté », jamais « Terminé ».

## Mesures locales du repli
Mesure du 23/12/2026, Windows, CPython 3.12.13, fournisseur factice : le cadrage complet (collecte
locale, snapshot temporaire, validation et stockage, réponse stub) a pris 1,478 s, 1,409 s et
1,401 s, médiane 1,409 s. Sur 101 sélections avec deux agents simulés, le temps entre la sélection
initiale, un échec synthétique et l'envoi au remplaçant était de 0,113 ms en médiane et 0,151 ms au
95e percentile. Aucun appel d'inférence n'a été exécuté ; ces mesures décrivent seulement le travail
local et le dispatch, pas une latence IA réelle. Les délais réseau, fournisseurs, quotas et qualité
des réponses réelles restent non mesurés.

## Données locales
Dans `%LOCALAPPDATA%\AI-Coordinator-GUI` : `coordinator.db` (cadrages, missions), `missions.db`
(exécutions), `agents.json` (autorisations), `quota-claude.json` (dernier quota communiqué), `refus-quota.json` (retour annoncé par une IA qui ne connaît sa limite qu'au refus), `verifications.json` (commandes approuvées), `travail\`
(clones temporaires), `rapports\`, `mesures.json` (derniers tests mesurés), `recherches.json` (outils trouvés), `quarantaine\`, `historiques\` (dossiers sans Git). Le catalogue est dans `%USERPROFILE%\.ai-coordinator\catalogue.db`. Les clones des missions arrêtées sont conservés.

**Dossiers de travail** (utilisateur, 27 décembre 2026) : aucune copie de projet dans Documents. L'application travaille déjà dans une copie privée et livre dans une branche : ouvrir le vrai projet suffit. Un essai qui exige une copie la crée sous `~/.ai-coordinator`, la note avec sa raison, et la retire une fois le résultat vérifié et sauvegardé dans Git. Ni travail non sauvegardé ni preuve utile ne sont supprimés.

## Limites connues
- Dans un projet Git, au moins un commit est nécessaire et les modifications non enregistrées ne sont pas vues. Sans Git, l'état du dossier est enregistré dans un historique privé avant chaque demande.
- Le programme Git doit être installé sur l'ordinateur, même pour un projet qui ne l'utilise pas.
- Les tests s'exécutent dans une enceinte Windows, sans réseau ni accès aux fichiers de l'utilisateur ; ceux qui en ont besoin sont signalés. Les outils des IA, eux, gardent leur propre barrière.
- Un clone n'a ni fichiers ignorés ni dépendances installées, sauf l'environnement Python et les paquets Node du projet, prêtés en lecture seule : certains projets exigent une commande adaptée.
- La reprise automatique exige que l'application soit ouverte.
