# Raccorder ChatGPT conversationnel à AI Coordinator

Étude du 24 décembre 2026. **Rien n'est implémenté ni essayé.** Les faits viennent des pages officielles
d'OpenAI lues ce jour ; « non précisé » signifie que la page ne tranche pas.

## Conclusion
La voie à retenir est **l'application ChatGPT pour ordinateur reliée à un petit serveur MCP local** fourni
par AI Coordinator. Elle reste sur le PC, sans tunnel, sans clé API et sans facture séparée. OpenAI
documente ces serveurs locaux et les indique disponibles avec Plus. Il reste à le prouver sur ce compte.

ChatGPT sur le web n'est pas retenu : sa page d'aide réserve les serveurs personnalisés aux offres
Business et Enterprise/Edu.

## Les voies possibles avec ChatGPT Plus

| Voie | Compatible avec Plus | Coût séparé | Verdict |
|---|---|---|---|
| Application ChatGPT pour ordinateur + serveur MCP local (STDIO) | Oui d'après la [grille des offres](https://learn.chatgpt.com/docs/pricing) et la [page MCP](https://learn.chatgpt.com/docs/extend/mcp) ; à prouver ici | Aucun annoncé ; l'usage est pris sur le forfait partagé avec Codex | **Retenue** |
| Codex en ligne de commande, déjà raccordé | Oui, connexion constatée | Aucun, mêmes gardes qu'aujourd'hui | Conservée : AI Coordinator l'appelle, ce n'est pas une conversation ChatGPT |
| ChatGPT web + serveur MCP personnalisé | **Non d'après l'[aide](https://help.openai.com/en/articles/12584461)** ; la [documentation technique](https://developers.openai.com/api/docs/guides/custom-mcp-server) ne cite aucune offre | Non précisé pour le tunnel | Écartée tant que l'aide n'inclut pas Plus |
| [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) | Offre non précisée ; exige une organisation Platform et une clé | Non précisé | Écartée : clé API et coût non garantis |
| [API Responses](https://developers.openai.com/api/docs/guides/tools-connectors-mcp) | Sans rapport avec Plus | **Facturée** | Exclue par vos règles |
| Piloter la fenêtre ou le site de ChatGPT à votre place | — | — | Exclue : ce n'est pas une interface officielle |

## Ce que chaque besoin deviendrait

| Besoin | Possible par la voie retenue | Limite |
|---|---|---|
| Transmettre une mission | Oui, dans un sens : vous écrivez dans ChatGPT, il dépose une **demande** dans AI Coordinator | La demande attend votre accord dans AI Coordinator ; ChatGPT ne lance rien |
| Consulter les états | Oui, en lecture : projets, structure, missions, étapes | Seulement quand vous posez la question |
| Récupérer les résultats | Oui, en lecture : résumé, tests, contrôle, branche | Texte borné, secrets retirés |
| Continuer les échanges | En partie : AI Coordinator garde demandes et décisions, ChatGPT les relit par l'identifiant du projet | AI Coordinator ne lit pas vos conversations ChatGPT |
| Prévenir ChatGPT quand une mission finit | **Non en local** | Les [événements MCP](https://developers.openai.com/plugins/build/mcp-events) exigent une adresse web et le travail dans le cloud |
| AI Coordinator interroge ChatGPT de lui-même | **Non** | Seul Codex le permet, avec le même abonnement |

## Conception proposée
Elle reprend le [cadrage du pont](https://github.com/krytixx88-prog/AI-Coordinator/blob/feature/local-agent-bridge/docs/AGENT_BRIDGE_ARCHITECTURE.md),
réduit à l'utile : son lot B1 (lecture) plus un dépôt de demande. Ni serveur réseau, ni tunnel, ni jeton.

- Outils en lecture, déclarés comme tels : `lister_projets`, `etat_projet`, `etat_mission`, `lire_resultat`.
- Un seul outil d'écriture : `deposer_demande(projet, texte)`. Il crée un brouillon, sans réflexion, sans
  mission et sans dépense. ChatGPT demande par défaut une confirmation avant une écriture.
- Aucun outil n'accepte de commande, de chemin ni d'adresse. Les projets autorisés se choisissent dans AI Coordinator.
- Il lit les mêmes registres que l'application, par les services existants : aucun second moteur.

Ce que ChatGPT lit part chez OpenAI. Il faut donc votre accord projet par projet, FICSIT AI compris.
Un document piégé pourrait aussi tenter de détourner ChatGPT ; d'où la lecture seule et votre accord final.

## Conditions de validation
Dans cet ordre, sur un projet jetable. Un échec arrête l'essai et se note tel quel.

1. Votre application ChatGPT, connectée avec Plus, affiche bien **Paramètres > Serveurs MCP** (vous présent).
2. Le serveur passe ses essais automatiques sans ChatGPT : lecture seule réelle, refus de tout projet non autorisé.
3. ChatGPT liste les outils, lit l'état d'une mission réelle et ne se trompe sur aucun fait.
4. Une demande déposée depuis ChatGPT apparaît dans AI Coordinator et rien ne démarre sans votre accord.
5. Une nouvelle conversation retrouve l'état et le résultat de la mission.
6. Le compte ne montre ni crédit acheté ni facture. Le forfait consommé est relevé avant et après.

Le forfait Plus est partagé avec Codex. Il était épuisé jusqu'au 26/12 à 23 h 39 au dernier relevé : les essais
3 à 5 attendent cette date, sauf s'ils passent par les réponses instantanées, qu'OpenAI dit ne pas décompter
(leur accès aux serveurs MCP n'est pas précisé).

## Codex : prêt à essayer après le 26/12 à 23 h 39
Le raccordement existe ; aucune réponse d'IA n'a encore été obtenue. Aucun appel n'a été fait pour cette étude.

1. Relever l'état dans **Agents** : lecture du forfait seulement, sans appel à un modèle.
2. Sur un projet jetable, une réflexion courte avec Codex coordinateur : réponse structurée valide, durée, forfait avant et après.
3. Une petite mission écrite par Codex et contrôlée par un autre agent, puis l'inverse.
4. Vérifier avec un fichier témoin que Codex ne lit ni n'écrit hors du dossier de la mission.
5. Couper Codex en cours de mission : un autre agent reprend sans perdre le plan.

Codex n'est déclaré opérationnel que si les cinq réussissent.
