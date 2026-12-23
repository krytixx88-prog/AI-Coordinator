# Maintenance intelligente et auto-amélioration contrôlée

Statut : cadrage cible. Première mise en œuvre réalisée le 23 décembre 2026 : nettoyage local réversible et choix des outils, voir [ESPACE_PROJET.md](ESPACE_PROJET.md). Le reste n'est pas implémenté et sort du périmètre de la V1. S'applique à AI Coordinator et aux projets explicitement autorisés. Complète VEILLE_OUTILS.md et PROTOCOLE_CADRAGE.md sans remplacer les phases historiques.

## Fonctionnement
Inventorier les outils réellement utilisés, leurs versions, dépendances, licences, usages et projets associés. Comparer aux sources officielles et au catalogue. Détecter mises à jour, vulnérabilités, redondances, code potentiellement mort, branches potentiellement inutilisées et opportunités d'amélioration. Une absence d'activité ne prouve jamais l'inutilité. Signaler données inconnues, limites et faux positifs possibles.
Produire un rapport différentiel : preuve datée, projet, impact, bénéfice, risque, coût, priorité, action proposée et critères d'acceptation. Dédupliquer les propositions et respecter les décisions antérieures. Veille configurable, hebdomadaire par défaut proposé, sans appel payant obligatoire.

## Autorisations
- Observation et analyse en lecture seule automatiques sur projets autorisés.
- Préparation de correctifs et tests uniquement dans un environnement isolé et selon une politique explicitement autorisée ; aucun téléchargement ou exécution de code tiers non approuvé.
- Installation, changement de dépendance, remplacement d'outil, modification de l'architecture, intégration de correctif, suppression de branche ou de données : approbation humaine explicite.
- Aucun changement des protections, quotas ou autorisations par auto-amélioration. Aucun force-push. Ne jamais modifier main automatiquement.
- Avant proposition de suppression de branche : vérifier références locales/distantes, intégration, commits uniques, PR ouvertes, worktrees, réservations, protections et dépendances ; si information absente, bloquer la suppression. Vérifier à nouveau avant toute opération autorisée.
- Pour AI Coordinator lui-même : mêmes règles, sauvegarde compatible, migrations testées, possibilité de retour arrière et validation indépendante du correctif. Aucun redémarrage ou remplacement automatique du processus actif.

## Lots après catalogue et veille
M1 : inventaire réel et analyse lecture seule.
M2 : rapport de recommandations sourcées et contrôle des faux positifs.
M3 : préparation isolée, tests, revue et approbation.
M4 : intégration contrôlée, retour arrière et pilote d'auto-amélioration.
Dépendances : catalogue/veille, isolation Git, réservations, gestion réelle des workers, validation humaine et preuves de tests. Ne pas retarder la clôture du cadrage actuel.

## Acceptation
Tester données manquantes, branches non fusionnées, PR ouverte, changement de référence entre audit et action, outil obsolète mais nécessaire, échec de mise à jour, reprise, refus utilisateur, limites de quotas, injection dans les sources externes et absence de modification sans autorisation. Valider sur dépôt de test puis projet pilote autorisé ; aucun résultat simulé présenté comme réel.
