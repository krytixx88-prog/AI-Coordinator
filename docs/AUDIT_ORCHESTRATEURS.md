# Audit de cinq orchestrateurs open source, 23 décembre 2026

**Suite donnée le même jour, à la demande de l'utilisateur :** les trois reprises sont réalisées, avec des essais bornés et une reprise automatique désactivable. Règles : [COORDINATION.md](COORDINATION.md). Le vocabulaire des erreurs vient d'agetor : [mentions](../THIRD_PARTY_NOTICES.md). Le texte ci-dessous décrit l'état avant ces changements.

**Conclusion : garder notre architecture.** Aucun des cinq projets ne la remplace avec profit, mais trois petites pièces méritent d'être portées en Python après le premier essai sur FICSIT AI. Les deux premières corrigent des faiblesses réelles de notre code.

Méthode : lecture des sources aux versions indiquées, sans installation ni exécution. Les comportements décrits viennent du code et des documents des projets ; rien n'a été essayé ici. Seuls les fichiers utiles ont été lus, pas l'intégralité des dépôts. Aucun code n'a été repris à ce stade.

## Les cinq projets

| Projet (version lue) | Langage, licence | Maturité observée | Windows | Verdict |
|---|---|---|---|---|
| [ordewell](https://github.com/ordewell/ordewell) `746d07d` | TypeScript, Apache-2.0 | 5 mois, 237 étoiles, 39 contributeurs, très testé | Oui | **Meilleure source** : reprises, limites, conflits |
| [agetor](https://github.com/alamops/agetor) `2d0f109` | TypeScript, MIT | 7 mois, 147 étoiles, 11 contributeurs | Oui, Windows 11 | **Source utile** : quotas et classement des erreurs |
| [agent-orchestrator](https://github.com/OrchestratorInc/agent-orchestrator) `55f4de5` | Go et TypeScript, Apache-2.0 | 16 131 étoiles, 2 525 tickets et demandes ouverts | Oui | À observer : très vaste, difficile à découper |
| [maestro-orchestrate](https://github.com/josstei/maestro-orchestrate) `285aede` | JavaScript et consignes, Apache-2.0 | 495 étoiles, 4 contributeurs | Non vérifié | Une méthode de relecture à reprendre |
| [openorchestrator](https://github.com/gitpcl/openorchestrator) `1b485ae` | Python, MIT | 5 étoiles, 1 contributeur, inactif depuis août | Non : macOS et Linux déclarés, repose sur tmux | Écarté |

Quatre projets sur cinq ne sont pas en Python : il s'agit donc de **porter** une logique éprouvée et ses cas de test, pas de copier des fichiers. Le seul projet Python est le moins mûr et ne vise pas Windows.

## À reprendre, par priorité

### 1. Réessayer après une panne passagère, reprendre après un quota
- **Notre manque** : dans `orchestrator.py` (`_ask`), toute erreur écarte l'IA pour l'étape. Avec Claude seul, une simple coupure réseau suspend la mission. Après un quota épuisé, l'heure de retour est affichée mais la reprise reste manuelle.
- **Sources** : ordewell, `packages/core/src/services/TurnRetries.ts`, `LimitPauses.ts`, `runnerExit.ts` (`retryDelayMs`), avec `TurnRetries.test.ts` et `LimitPauses.test.ts`.
- **À retenir** : attente d'une minute, doublée jusqu'à 30 minutes ; reprise une minute après le retour du quota ; pas de nouvel essai automatique si la limite revient dans les 5 minutes.
- **Bénéfice** : missions longues sans surveillance. **Difficulté** : moyenne.
- **Risques** : consommer du quota en boucle. ordewell réessaie sans fin ; chez nous, le nombre d'essais doit être borné et la reprise automatique être un choix visible.

### 2. Mieux distinguer quota, panne et connexion
- **Notre manque** : `agents.py` (`_failure`) cherche quelques mots. Une surcharge du fournisseur qui mentionne « rate limit » est prise pour un quota épuisé et bloque l'IA 30 minutes.
- **Source** : agetor, `src/shared/harness-limits.ts` et `harness-limits.test.ts` (487 lignes de cas).
- **À retenir** : exclure d'abord les pannes, erreurs réseau et problèmes de connexion ; codes d'erreur de Codex ; lecture de l'heure de retour dans le message.
- **Bénéfice** : moins de blocages injustifiés ; c'est aussi le préalable de la pièce 1. **Difficulté** : faible.
- **Risques** : les messages changent avec les versions de Claude et de Codex. Toute erreur inconnue doit rester un échec signalé.

### 3. Relecture « suivre avant de signaler »
- **Notre manque** : `REVIEW_RULES` ne demande pas de vérifier qu'une protection existe déjà ailleurs. Une fausse alerte déclenche une correction inutile, donc du quota.
- **Source** : maestro-orchestrate, `src/agents/code-reviewer.md` (« Trace-Before-Report Protocol »).
- **Bénéfice** : moins de fausses alertes attendues, à mesurer. **Difficulté** : très faible, quelques lignes de consigne.
- **Risque** : une relecture un peu plus longue.

### Plus tard, si l'usage le justifie
| Pièce | Source | Pourquoi attendre |
|---|---|---|
| Réparer un conflit au lieu de refaire l'étape | ordewell, `Landing.ts`, `docs/adr/isolation/0015-conflict-repair.md` | Utile seulement avec un vrai parallélisme, non démontré chez nous. Notre reprise à la suite est plus coûteuse, mais sûre |
| Signaler une étape anormalement longue | ordewell, `RunningLong.ts` | Demande un historique. Seuils à retenir : 30 min au départ, puis 3 fois la médiane après 5 mesures |
| Afficher le quota Claude avant le premier appel | agetor, `src/bun/usage/claude-usage.ts` | Repose sur une fonction annoncée comme expérimentale. L'autre source, un cache dans `.claude.json`, est absente de ce poste |
| Quota Codex quand son service local ne répond pas | agetor, `src/bun/usage/codex-usage.ts` | Notre lecture directe existe ; ce repli peut être périmé |

## Ce que nous avons déjà

| Domaine | Constat |
|---|---|
| Raisonnement | Notre cadrage lit le projet réel, questionne et attend une confirmation. Rien de directement réutilisable de mieux trouvé |
| Adaptateurs IA | Claude, Codex, OpenCode et Ollama suffisent. Les dizaines d'adaptateurs d'agent-orchestrator ajouteraient surtout de l'entretien |
| Quotas | Même méthode qu'agetor pour Codex (`account/rateLimits/read`) et pour les événements de limite de Claude. Notre refus des crédits payants est à conserver |
| Parallélisme, coordination | Copies séparées et étapes ordonnées déjà en place |
| Persistance | SQLite, reprise après fermeture observée. Le verrou à battement d'ordewell (`sessionLease.ts`) n'apporte rien à une application à fenêtre unique |
| Vérifications, autocorrection | Tests avant et après, relecture, corrections bornées déjà en place |
| Durées | Aucun des composants lus ne calcule un temps restant plus fiable. Notre fourchette tirée de l'historique reste la bonne approche |
| Processus Windows | Nos « Job Objects » arrêtent déjà tout l'arbre, comme le fait ordewell (`windowsProbeSupervisor.ts`) |

## Licences, sécurité et coûts
- **Licences** : MIT et Apache-2.0 permettent ce portage. À faire : conserver les mentions d'auteur, joindre la licence, signaler les modifications et reprendre la notice d'ordewell. Son nom et ses logos sont exclus.
- **Frais** : aucun pour porter ces pièces. Installés tels quels, ordewell et d'autres acceptent aussi des clés facturées à l'usage, ce que nous refusons.
- **Données** : agent-orchestrator envoie par défaut des mesures d'usage avec un identifiant et le nom GitHub (désactivable). Raison de plus pour ne pas l'installer.
- **Sécurité** : openorchestrator propose de lancer Claude sans demande d'autorisation et exécute certaines commandes par l'interpréteur du système. À ne pas reprendre.

## Suite proposée
1. Faire d'abord le premier essai sur FICSIT AI, sans attendre ces reprises.
2. Ensuite, dans un seul lot : pièce 2, puis pièce 1, avec les cas de test portés.
3. Ajouter la pièce 3 et comparer le nombre de fausses alertes avant et après.
4. Réexaminer le reste après la validation avec Codex.
