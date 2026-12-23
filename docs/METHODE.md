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
- Projet existant : les éléments sont tirés des documents et du code lus, sans inventer d'intention.
- Proportion : aucun changement pour une petite correction, 5 à 10 éléments pour un petit projet, 25 au
  plus pour un projet complexe. Un document existant est cité, jamais recopié.
- Tests d'un projet vide : la commande `auto` cherche, après la réalisation, les tests créés. Elle vient
  de l'application, jamais d'une IA.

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
