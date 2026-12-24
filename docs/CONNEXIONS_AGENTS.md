# Connexions réelles aux agents

Relevé du 23 décembre 2026 sur le poste de l'utilisateur. « Constaté » signifie qu'un appel réel
a été effectué ; le reste vient de la documentation officielle ou de l'aide des outils.

| Agent | Accès | État constaté | Rôle dans AI Coordinator |
|---|---|---|---|
| Codex 0.166 | Abonnement ChatGPT | Connecté. Quota hebdomadaire épuisé jusqu'au 26/12 à 23 h 39 : le service refuse l'appel, aucune réponse d'IA obtenue | Coordinateur, réalisation, contrôle |
| Claude Code 2.1.353 | Abonnement Claude Pro | Connecté. Réflexion, plan, écriture, contrôle et correction constatés, sans facturation supplémentaire | Coordinateur, réalisation, contrôle |
| SubQ Savant 1.4 | Modèle gratuit d'OpenCode 2.6 | Réponses, JSON structuré, lecture et modification de fichiers constatés, coût annoncé 0 | **Retiré par OpenCode, constaté le 24/12** : l'application l'affiche indisponible. Tout autre modèle gratuit demande votre accord |
| Ollama 0.40 | Modèles locaux | Service et modèles détectés | Analyses simples, sans modification |
| Antigravity (`agy` 1.1.7) | Compte Google | Installé, non connecté | Non raccordé |
| Kilo Code 7.11 | Compte Kilo | Connecté, aucun modèle identifié comme gratuit | Exclu : dépense possible |
| Application ChatGPT | Abonnement ChatGPT | Serveurs MCP locaux documentés par OpenAI, y compris avec Plus ; non raccordé, non essayé : [étude](ETUDE_CHATGPT.md) | Représenté par Codex, même abonnement |

## Garantie « aucune dépense supplémentaire »
- Les clés API et jetons sont retirés de l'environnement transmis aux agents.
- Codex : le quota et les crédits sont lus par `account/rateLimits/read` du serveur local
  `codex app-server`, sans appel à un modèle. Un forfait épuisé est refusé. Si le compte possède des
  crédits payants, ou si cette information manque, l'agent est suspendu dès 90 % d'utilisation.
  La consommation d'un appel en cours n'est pas plafonnée : la marge réduit ce risque sans l'annuler.
- Claude : une connexion par clé API est refusée. Chaque réponse contient un `rate_limit_event` avec le
  quota réel et `isUsingOverage`. L'application compte 0 € seulement si ce champ vaut `false`, arrête
  l'agent s'il vaut `true` et affiche « non vérifiable » s'il manque. Constaté le 23/12/2026 :
  `isUsingOverage: false`, `overageStatus: rejected`, crédits d'utilisation désactivés sur le compte.
  Si les crédits payants étaient activés, l'agent serait suspendu dès 90 % de quota ; un appel en cours
  n'est pas plafonné. Gardez l'option désactivée dans claude.ai > Settings > Usage.
- Claude utilise l'alias `opus` : réflexion élevée pour cadrer, planifier et contrôler, moyenne pour
  écrire. Le modèle qui a réellement répondu est inscrit au journal (`claude-opus-5-5` lors de l'essai).
- OpenCode : seuls les modèles dont le nom finit par `-free` sont acceptés ; tout coût non nul arrête l'agent.

## Droits des agents
Un agent lit, et modifie si l'étape l'exige, un dossier isolé. Il n'a ni terminal ni accès réseau par
ses outils. Codex utilise son bac à sable `read-only` ou `workspace-write`, qui peut lancer des
commandes confinées. Les agents tournent avec les droits Windows de l'utilisateur : ces restrictions
sont celles de chaque outil, pas une isolation par le système.

SubQ : l'écriture dans le dossier a réussi, l'accès hors du dossier et le terminal ont été refusés
(constaté). Claude : lecture et écriture hors du dossier refusées par `--restricted`, ni terminal ni web
(constaté avec des fichiers témoins). Pour Codex, le même essai reste à faire.

Sources : [Claude Code sans interface](https://code.claude.com/docs/en/headless),
[authentification Claude](https://code.claude.com/docs/en/authentication),
[tarifs Codex](https://learn.chatgpt.com/docs/pricing).

## Modèles retenus
« Annoncé » reprend le fournisseur ; « vérifié » vient d'un appel réel ici. Le reste est inconnu.

| Agent, modèle | Niveau | Annoncé (24/12/2026) | Vérifié ici |
|---|---|---|---|
| Claude, `haiku` | économique | tâches rapides et nombreuses | écriture de deux modules testés |
| Claude, `sonnet` | courant | équilibre vitesse et intelligence | corrections, relecture |
| Claude, `opus` | avancé | code et travaux longs | cadrage, plan, écriture, relecture |
| Codex, `gpt-6.2-sol` | courant | rapide, travail courant | nom présent dans sa liste, jamais appelé |
| Codex, modèle par défaut | avancé | le plus capable | jamais appelé dans une mission |
| Ollama, `qwen3.5:9b` | économique, lecture seule | — | relecture en échec, cadrage médiocre |

Sources : platform.claude.com/docs et `model/list` de Codex. Les trois modèles Claude passent par le même abonnement,
sans supplément constaté.
