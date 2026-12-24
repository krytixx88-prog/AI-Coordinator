# Méthode commune à tous les projets

Un seul cadre, sept phases, adapté à la taille du projet. Il passe par le parcours existant :
demande, cadrage, une confirmation, réalisation, contrôle, livraison. Il n'ajoute aucun moteur.

| Phase | Contenu | Établie quand |
|---|---|---|
| Vision | But, utilisateur, limites | un élément est validé |
| Cahier des charges | Exigences | un élément est validé |
| Architecture | Dossiers, technologies, outils, avec leur raison | un élément est validé |
| Feuille de route | Étapes | un élément est validé |
| Développement | Missions livrées | toutes les étapes sont prouvées |
| Contrôle qualité | Règles, tests, contrôle | la dernière livraison est testée et contrôlée sans réserve |
| Livraison | Critères de livraison | tous les critères, étapes et contrôles sont prouvés |

L'état est calculé d'après les décisions et les missions. Personne ne peut le déclarer.

## Référentiel du projet (`method.py`)
- Chaque cadrage peut ajouter, modifier, retirer ou terminer un élément. Le changement est affiché
  dans le cadrage et n'existe qu'après la confirmation de l'utilisateur.
- Le référentiel n'est pas stocké à part : il est rejoué depuis les cadrages validés. Chaque élément
  garde donc son origine, sa date, sa raison et ses versions précédentes.
- Un élément n'est « terminé » que si la mission est livrée, testée et contrôlée sans réserve. Sinon,
  il est « à vérifier ».
- Le référentiel et les six dernières missions sont transmis à la réflexion suivante, puis au plan et
  au contrôle. C'est la continuité entre les missions.
- « Ouvrir le référentiel » produit un document lisible, rangé hors du projet.

## Projet nouveau ou existant
« Établir les fondations du projet » prépare la demande, sans envoi automatique.
- Projet nouveau : vision, exigences, architecture, étapes, règles et critères proposés ; le premier
  lot crée seulement une structure minimale qui fonctionne, avec ses tests.
- Projet existant : voir « Reprendre un projet existant ».
- Proportion : aucun changement pour une petite correction, 5 à 10 éléments pour un petit projet, 25 au
  plus pour un projet complexe. Un document existant est cité, jamais recopié.
- Tests d'un projet vide : la commande `auto` cherche, après la réalisation, les tests créés. Elle vient
  de l'application, jamais d'une IA.

## Reprendre un projet existant
Un projet jamais repris dans l'application n'est pas un projet sans fondations. Structure et Projet disent
donc, pour chaque phase :

| État | Sens | Source |
|---|---|---|
| Détecté | Des fichiers du projet en parlent, rien n'est encore repris | noms des fichiers suivis, sans IA ni lecture du contenu ; archives exclues |
| À confirmer | Une analyse propose des éléments, vous n'avez pas répondu | proposition en attente |
| Établie, Règles validées, En cours | Vous avez validé | référentiel |
| Absent | Ni fichier trouvé, ni proposition, ni élément validé | un document au nom inhabituel peut manquer |

« À établir » ne sert plus qu'à un projet vraiment vide.

1. Importer le dossier : phases détectées, phases sans trace et outil de tests reconnu, gratuitement.
2. « Reprendre l'existant » prépare la demande. Rien n'est envoyé d'office.
3. L'analyse cite la source de chaque élément. Ce qu'un document ou un test montre déjà réalisé porte la
   mention `acquis` : affiché « Déjà réalisé », jamais compté comme une preuve de mission.
4. « Valider les fondations » enregistre le référentiel sans mission et sans toucher au projet. Si la
   proposition contient aussi un travail, « Valider les fondations seulement » le laisse à lancer plus tard.

Tests du projet : Paramètres > Vérifications automatiques montre les commandes configurées, ou celles
détectées et à confirmer, avec le dernier résultat mesuré. Les contrôles programmés restent facultatifs. Le
fichier de contrôle de GitHub est signalé dans Structure ; ses commandes ne sont pas recopiées.

## Questions et choix (`decisions.py`)
Écran validé : [UX_CADRAGE_V1_0_1.md](UX_CADRAGE_V1_0_1.md). Le cadrage a deux champs facultatifs de plus : `etapes`, une ligne par étape (difficulté, fichiers, ordre) que l'application vérifie avant de s'en servir comme plan, et `choices` :
une ligne par choix, `Q1 | recommander | libellé | raison`, `alternative` ou `expliquer`.
- Une ligne qui ne correspond à aucune question, trop longue ou en double est écartée et signalée dans les
  hypothèses. Une question sans choix valable se traite par la réponse libre. Un libellé n'est jamais exécuté.
- La proposition est écrite pour les recommandations. Les suivre toutes permet de confirmer sans nouvelle
  analyse. Une alternative ou un texte libre passe par une révision : la confirmation attend la version à jour.
- « M'expliquer » affiche l'explication fournie par l'analyse, sans appel ni choix. Si elle manque, la question
  est préparée dans la réponse, jamais envoyée d'office.
- Les choix sont gardés par proposition (`choix.json`). À la confirmation, ils sont inscrits dans la décision,
  puis transmis au plan, à la réalisation, au contrôle et au rapport. La base refuse une décision manquante.

## Git et GitHub facultatifs (`local_history.py`)
- Un projet qui utilise Git garde son fonctionnement.
- Sinon, l'application propose un historique privé sur l'ordinateur, hors du dossier et sans compte.
  Elle ne le crée qu'avec un accord. Rien n'est écrit dans le dossier avant « Intégrer au projet ».
- L'état du dossier est enregistré avant chaque réflexion, confirmation et intégration.
- Exclus : fichiers de secrets courants, environnements, caches et fichiers de plus de 20 Mo. Un
  secret écrit dans un autre fichier n'est pas reconnu.
- Si vos changements touchent les mêmes lignes que la mission, l'intégration est refusée et rien
  n'est modifié.
- Le programme Git doit être présent sur l'ordinateur : c'est l'outil interne de copie et de retour
  en arrière, même quand le projet ne l'utilise pas.

## Mise en conformité de la reprise
La cible normative [PILOTAGE_INTELLIGENT.md](PILOTAGE_INTELLIGENT.md), sections 2–5, remplace les anciennes règles de reprise et de calcul d'avancement global lorsqu'elles divergent. Le compteur de missions reste distinct des acquis historiques. Les limites de collecte et de nombre d'éléments ne doivent pas masquer les omissions. Réalisation à vérifier par R1–R6.
