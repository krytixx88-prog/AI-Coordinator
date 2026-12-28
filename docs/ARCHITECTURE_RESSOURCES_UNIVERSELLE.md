# Architecture universelle et intelligente des ressources IA

Date de vérification des sources : **28 décembre 2026**.  
Branche d'implémentation : `feature/qualify-antigravity` (isolée de `developpement`, sans perturbation de S4, S2 et S3).

---

## 1. Audit synthétique de l'existant

| Domaine | Ce qui existe et fonctionne | Sous-exploité ou limité artificiellement | Manquant |
|---|---|---|---|
| **MXC / isolation / réseau** | Confinement Windows via `mxc.py` + `relay.py` (tuyau nommé, proxy local, domaines autorisés), clés API retirées de l'environnement agents. | `AntigravityAgent` bloqué par `unproven` tant qu'un essai MXC réel Windows n'est pas exécuté. | Preuve MXC réelle d'Antigravity (`scripts/qualifier-agents.ps1 -RunLive`). |
| **Connecteurs / agents** | 5 adaptateurs dans `agents.py` (`claude`, `codex`, `antigravity`, `opencode`, `ollama`) + client HTTP local `ai_provider.py`. | `ADAPTERS` figé à 5 outils spécifiques : tout serveur OpenAI-compatible exigeait une classe dédiée. | Branchement d'`openai_gateway.py` (générique, sans refonte moteur) dans la sélection. |
| **Registre / découverte** | Source unique `ressources_ia.json` (33 fournisseurs, 13 modèles, 39 agents, 39 accès), validée par `ressources.py`, suivi des offres par `Releve`. | `INTERFACES` limité à 4 types ; pas de déclaration de `capacites` ni de `quota_partage`. | Découverte unifiée multi-modèles via `GET /models` sur passerelle commune. |
| **Quotas / coûts / dispo** | Refus strict des accès `payant` en `raccordee` ; `refus-quota.json` persistant ; correctifs `5ca4694` (TTL plafonné à `reset_at`/`retry_at`, `earliest_reset` dans `_coordinator`). | Détection automatique de quotas partagés entre deux accès distincts (ex. Codex / ChatGPT App). | Champ `quota_partage` désormais supporté dans `ressources.py` ; à exploiter dans `AgentPool`. |
| **Cadrage / orchestration / basculement** | Cadrage, reprise, file, relais Codex → Claude constaté ; correctifs S5/D65 (`_est_reprise`) et D68 (`archive_rejected`, `on_rejected`). | S1b (accord unique sur missions « suite ») encore ouvert (dépendant de S4/orchestrateur). | Découpage adaptatif multi-appels D68 et pilotage par capacité validée. |
| **Validation / apprentissage** | Historique observé par modèle dans `AgentPool`, qualification hors jeu `qualifier-agents.ps1`. | Qualification encore globale par agent plutôt que par capacité. | Activation progressive par capacité validée (S2/S3). |

---

## 2. Modèle conceptuel unifié

```text
Fournisseur (entité, licence, confidentialité)
  └─ Modèle (capacités intrinsèques, contexte, coût intrinsèque)
       └─ Environnement agentique / Moteur d'inférence (CLI, serveur local, passerelle)
            └─ Agent / Sous-agent (droit d'écriture, outils natifs, autonomie)
                 └─ Interface d'accès (cli, api, local, application, mcp, a2a, gateway, sdk)
                      ├─ Capacités qualifiées (cadrage, lecture, planification, developpement,
                      │                        correction, controle, outils, delegation, multimodal, specialise)
                      └─ Groupe de quota partagé (`quota_partage`)
```

**Distinction stricte (règle permanente) :**
- *Logiciel gratuit* (ex. LiteLLM MIT, llama.cpp MIT, OpenCode) ≠ *modèle gratuit* (poids ouverts / variante `:free`) ≠ *service gratuit* (quota renouvelable sans carte bancaire, ex. OpenRouter `:free`, Cloudflare 10k neurons/jour, Antigravity gratuit).

---

## 3. Comparatif objectif des solutions de mutualisation (vérifié le 28/12/2026)

| Solution | Rôle | Couverture | Licence / Coût | Sécurité / Windows / MXC | Intérêt pour AI Coordinator | Source officielle |
|---|---|---|---|---|---|---|
| **API OpenAI-compatible** (`openai_gateway.py`) | Interface commune LLM | Ollama, LM Studio, llama-server, LiteLLM, OpenRouter, Groq, Cloudflare | Standard ouvert, stdlib Python seule | Loopback HTTP / HTTPS distant strict, pas de proxy auto ni redirection | **Priorité 1** : un seul adaptateur couvre tous les serveurs/passerelles | `openai_gateway.py` (ce dépôt) |
| **llama.cpp (`llama-server`)** | Moteur d'inférence local | Modèles GGUF CPU/GPU, JSON structuré | **MIT** ; 100 % local, 0 € quota | Aucune fuite réseau, loopback uniquement | **Priorité 1** : alternative locale fine à Ollama | [github.com/ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) |
| **LM Studio** | Serveur local bureau | Endpoints OpenAI (`/v1`) + Anthropic (`/v1/messages`), MCP | Logiciel gratuit (non open source) ; local 0 € | Loopback `localhost:1234` | **Priorité 2** : alternative locale ergonomique avec sorties structurées | [lmstudio.ai/docs/developer/openai-compat](https://lmstudio.ai/docs/developer/openai-compat) |
| **OpenRouter (`:free` / `openrouter/free`)** | Routeur cloud multi-modèles | Dizaines de modèles via une clé | Service gratuit **50 req/j** (< 10 $ crédits), **1 000 req/j** (≥ 10 $), **20 req/min** | HTTPS requis ; garde `free_only=True` bloque tout modèle non `:free` | **Priorité 2** : relais cloud gratuit multi-modèles ; quota vérifiable via `/api/v1/key` | [openrouter.ai/docs/guides/routing/routers/free-router](https://openrouter.ai/docs/guides/routing/routers/free-router) |
| **LiteLLM Proxy** | Passerelle auto-hébergée | 100+ fournisseurs, MCP, clés virtuelles, budgets, fallbacks | **MIT** (cœur) ; entreprise commercial. *Logiciel gratuit, APIs selon fournisseur* | Déploiement local possible ; dépendance Python lourde | **Priorité 3** : utile seulement si > 3 fournisseurs cloud hétérogènes à centraliser | [docs.litellm.ai/docs](https://docs.litellm.ai/docs/) |
| **Cloudflare Workers AI** | Inférence serverless edge | Modèles open source via REST / OpenAI-compat | **10 000 neurons/jour** gratuits (reset 00:00 UTC) ; certains modèles **payants** uniquement | HTTPS ; vigilance sur les modèles marqués payants | **Priorité 3** : quota quotidien gratuit prévisible pour tâches légères | [developers.cloudflare.com/workers-ai/platform/pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/) |
| **Groq** | Inférence cloud rapide | LLM rapides + STT | Free tier avec limites strictes par modèle (renforcées déc. 2026 — *à revérifier en console avant charge*) | HTTPS ; API compatible OpenAI | **Priorité 3** : complément ponctuel lecture/synthèse rapide | [console.groq.com/docs/rate-limits](https://console.groq.com/docs/rate-limits) |
| **MCP** | Protocole d'outils | Outils et données standardisés pour agents | Standard ouvert | Contrôle d'accès par serveur local/distant | **Complémentaire** : raccorder des outils déterministes sans connecteur ad hoc | [github.com/modelcontextprotocol](https://github.com/modelcontextprotocol/modelcontextprotocol) |
| **A2A** | Protocole inter-agents | Délégation entre agents hétérogènes | Standard ouvert Linux Foundation (AAIF, v1.0 mars 2026) | HTTP sécurisé, cartes d'agents | **À préparer** : cible naturelle pour fédérer agents externes futurs | [a2a-protocol.org/latest](https://a2a-protocol.org/latest/) |

---

## 4. Faits vérifiés vs hypothèses

- **Vérifiés** : architecture existante (`ressources.py`, `ressources_ia.json`, `agents.py`, `ai_provider.py`), garde-fous `openai_gateway.py` (tests HTTP loopback locaux), documentation officielle LiteLLM / OpenRouter / MCP / A2A / llama.cpp / LM Studio / Cloudflare / Groq (28/12/2026).
- **Hypothèses / à confirmer sur Windows** :
  - Disponibilité réelle et quota instantané d'Antigravity (`agy`), OpenCode et Ollama sur le poste Windows cible (`qualifier-agents.ps1 -RunLive`).
  - Limite quotidienne exacte actuelle de Groq Free Tier (des sources tierces signalent un plafond abaissé en décembre 2026 ; à confirmer dans la console Groq avant usage).

---

## 5. Matrice des critères de réussite

| Critère | État actuel | Preuve |
|---|---|---|
| Ajouter un nouveau fournisseur sans modifier le moteur central | **Démontré (Linux / local)** | `openai_gateway.from_sheet` + `test_ressources_universelles.py` |
| Découvrir plusieurs modèles via une même passerelle | **Démontré (Linux / serveur mock)** | `OpenAICompatibleAdapter.discover_models()` (`GET /models`) |
| Modéliser capacités partielles & quotas partagés | **Démontré (Linux)** | `ressources.par_capacite`, `ressources.groupes_quota`, `ressources.synthese` |
| Respect strict des coûts / permissions (refus `payant`, refus OpenRouter non `:free`, HTTPS distant) | **Démontré (Linux)** | Tests persistants `test_ressources_universelles.py` |
| Mission réelle répartie entre IA alternatives / sans Claude ni Codex | **À qualifier sur Windows** | Protocole prêt : `scripts/qualifier-agents.ps1 -RunLive` |
| Non-régression S4, S2, S3, S5 | **Préservé** | Aucun fichier de S4/S2/S3 modifié ; tests D65/D68 et quota failover verts |

---

## 6. Plan priorisé d'intégration (sans chevaucher S4/S2/S3)

1. **P0 — Windows (Claude / utilisateur)** : exécuter `.\scripts\qualifier-agents.ps1` puis `-RunLive -RunTests` pour qualifier Antigravity, OpenCode et Ollama dans MXC.
2. **P1 — Registre** : renseigner progressivement `capacites` et `quota_partage` vérifiés dans `ressources_ia.json` au fil des preuves réelles (jamais par hypothèse).
3. **P2 — Passerelle générique** : exposer `openai_gateway.py` dans la sélection `AgentPool` après stabilisation de **S2** et **S4** (sans casser les 5 adaptateurs existants).
4. **P3 — Local sans quota** : qualifier `llama-server` / LM Studio via `openai_gateway.py` comme renfort d'Ollama.
5. **P4 — Cloud gratuit encadré** : qualifier OpenRouter `:free` (`free_only=True`) et Cloudflare Workers AI (modèles gratuits uniquement) avec accord utilisateur pour toute clé stockée hors dépôt.
6. **P5 — Standardisation outils/agents** : évaluer MCP (outils locaux déterministes) et A2A (délégation inter-agents) en lot post-S4.
