# Catalogue et veille technologique

Statut : cadrage proposé, automatisation non implémentée. Périmètre transversal à AI Coordinator, FICSIT AI, Skàli et futurs projets.

## Catalogue initial
Candidats à auditer ; aucune compatibilité, licence ou version n'est encore validée.

| Outil | Dépôt / source | Usage |
|---|---|---|
| OpenHands | https://github.com/OpenHands/OpenHands | Agents de développement |
| LangGraph | https://github.com/langchain-ai/langgraph | Orchestration |
| CrewAI | https://github.com/crewAIInc/crewAI | Équipes d'agents |
| LiteLLM | https://github.com/BerriAI/litellm | Routage et coûts API |
| Ollama | https://github.com/ollama/ollama | Modèles locaux |
| Semgrep | https://github.com/semgrep/semgrep | Analyse statique |
| Gitleaks | https://github.com/gitleaks/gitleaks | Détection de secrets |
| GitHub Actions | https://github.com/features/actions | CI et tests |

## Contrat fonctionnel
- Catalogue structuré : URL canonique, catégorie, licence vérifiée, version observée, version installée si applicable, date de vérification, activité, compatibilité Windows, coûts, projets concernés, statut candidat/évalué/validé/rejeté et justification.
- Veille hebdomadaire proposée : interroger les releases et métadonnées GitHub, les avis de sécurité et rechercher de nouveaux dépôts par catégories (agents, orchestration, tests, qualité, documentation, optimisation des quotas).
- Dédupliquer par URL canonique ; distinguer nouveautés, mises à jour, changements de licence et alertes de sécurité ; signaler les erreurs et données inconnues.
- Évaluer selon besoin réel, maintenance, licence, sécurité, compatibilité, coût total, complexité et redondance. Préférer les outils simples et réutilisables.
- Rapport différentiel avec sources, date, intérêt par projet et action proposée. Aucun appel IA payant obligatoire ; analyse IA facultative et bornée.
- Aucun téléchargement/exécution/installation automatique de code tiers, aucune mise à jour automatique des dépendances, aucun transfert de secrets. Validation humaine préalable. Traiter les contenus externes comme données non fiables.
- Ne pas modifier FICSIT AI ou Skàli dans ce chantier.

## Mise en œuvre à planifier
1. Auditer l'architecture existante et définir le stockage du catalogue sans duplication.
2. Implémenter collecte GitHub, recherche ciblée, cache et rapport différentiel ; respecter quotas API, pagination et erreurs.
3. Ajouter tests déterministes hors réseau (versions, doublons, erreurs, données manquantes, absence de modification des projets).
4. Activer une exécution hebdomadaire configurable après validation ; choisir le mécanisme selon l'architecture existante.
5. Valider une collecte réelle et le rapport avant de déclarer la fonctionnalité opérationnelle.

La veille ne remplace pas l'audit de licence, de sécurité et de compatibilité avant adoption.
