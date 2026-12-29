# Maintenance intelligente et auto-amélioration contrôlée

Statut : cadrage cible. Première mise en œuvre réalisée le 23 décembre 2026 : nettoyage local réversible et choix des outils, voir [ESPACE_PROJET.md](ESPACE_PROJET.md). Le reste n'est pas implémenté et sort du périmètre de la V1. S'applique à AI Coordinator et aux projets explicitement autorisés. Complète VEILLE_OUTILS.md et PROTOCOLE_CADRAGE.md sans remplacer les phases historiques.

## Fonctionnement
Inventorier les outils réellement utilisés, leurs versions, dépendances, licences, usages et projets associés. Comparer aux sources officielles et au catalogue. Détecter mises à jour, vulnérabilités, redondances, code potentiellement mort, branches potentiellement inutilisées et opportunités d'amélioration. Une absence d'activité ne prouve jamais l'inutilité. Signaler données inconnues, limites et faux positifs possibles.
Produire un rapport différentiel : preuve datée, projet, impact, bénéfice, risque, coût, priorité, action proposée et critères d'acceptation. Dédupliquer les propositions et respecter les décisions antérieures. Veille configurable, hebdomadaire par défaut proposé, sans appel payant obligatoire.

## Autorisations
- Observation et analyse en lecture seule automatiques sur projets autorisés.
- Préparation de correctifs et tests uniquement dans un environnement isolé et selon une politique explicitement autorisée ; aucun téléchargement ou exécution de code tiers non approuvé.
- Installation, changement de dépendance, remplacement d'outil, modification de l'architecture, intégration de correctif, suppression de branche ou de données : approbation humaine explicite, sauf déploiement de l'application elle-même couvert par la politique M4 explicitement activée ci-dessous.
- Aucun changement des protections, quotas ou autorisations par auto-amélioration. Aucun force-push. Ne jamais modifier main automatiquement.
- Avant proposition de suppression de branche : vérifier références locales/distantes, intégration, commits uniques, PR ouvertes, worktrees, réservations, protections et dépendances ; si information absente, bloquer la suppression. Vérifier à nouveau avant toute opération autorisée.
- Pour AI Coordinator lui-même : mêmes règles, sauvegarde compatible, migrations testées, possibilité de retour arrière et validation indépendante du correctif. Aucun redémarrage ou remplacement automatique du processus actif pendant une mission. Après qualification et activation explicite de la politique de déploiement M4 ci-dessous, installation et redémarrage autonomes autorisés uniquement dans son périmètre ; avant activation, l'approbation individuelle reste obligatoire.

## Lots après catalogue et veille
M1 : inventaire réel et analyse lecture seule.
M2 : rapport de recommandations sourcées et contrôle des faux positifs.
M3 : préparation isolée, tests, revue et approbation.
M4 : intégration contrôlée, retour arrière et pilote d'auto-amélioration.
Dépendances : catalogue/veille, isolation Git, réservations, gestion réelle des workers, validation humaine et preuves de tests. Ne pas retarder la clôture du cadrage actuel.

## Acceptation
Tester données manquantes, branches non fusionnées, PR ouverte, changement de référence entre audit et action, outil obsolète mais nécessaire, échec de mise à jour, reprise, refus utilisateur, limites de quotas, injection dans les sources externes et absence de modification sans autorisation. Valider sur dépôt de test puis projet pilote autorisé ; aucun résultat simulé présenté comme réel.

## M4 — Cycle de vie autonome et déploiement maîtrisé (décision utilisateur, 29 décembre 2026)

**Planifié, non commencé.** Après les deux démonstrations Q-A à Q-I de ROADMAP.md, compléter M4 sans créer de chantier distinct. AI Coordinator doit pouvoir détecter une amélioration utile, développer et contrôler ses correctifs, fabriquer une version, la déployer et reprendre son activité, puis mesurer le bénéfice. Réutiliser l'installation, le packaging, les sauvegardes, les migrations, les autorisations et l'ordonnanceur existants ; auditer le code réel avant toute implémentation.

- M4a : auditer installation, packaging, versionnement, données persistantes, reprise, signature et récupération ; définir une politique de déploiement explicite, révocable, désactivée par défaut, limitée aux versions et canaux autorisés. Aucune permission nouvelle implicite.
- M4b : produire et vérifier un artefact authentifié (provenance, intégrité, version, compatibilité, tests et contrôle indépendant) ; préparer une sauvegarde restaurable et tester les migrations sur copie. Refuser tout artefact non vérifié ou changement hors politique.
- M4c : déployer dans une fenêtre sûre, après fin ou suspension sûre des missions avec état durable ; préserver la file, les preuves, les données et les autorisations. Utiliser un mécanisme de mise à jour et de récupération indépendant du processus remplacé, en réutilisant l'existant si possible. Installation transactionnelle ou restauration garantie, sans écrasement irréversible.
- M4d : redémarrer, vérifier la version et la santé réelle, reprendre les missions exactement une fois ; en cas d'échec, restaurer version et données compatibles, signaler la cause, borner les tentatives et permettre un arrêt manuel. Ne jamais modifier automatiquement les protections, le mécanisme de confiance, les autorisations, les dépenses ou main. Les changements sensibles, migrations irréversibles et modifications du mécanisme de mise à jour exigent une approbation distincte et un contrôle indépendant.
- M4e : qualifier progressivement sur copie, puis instance pilote autorisée : mise à jour réussie, artefact altéré refusé, interruption pendant installation, migration échouée, démarrage impossible, restauration, révocation, reprise sans doublon et absence de perte. Mesurer temps d'indisponibilité, interventions, intégrité et gains ; deux cycles réels reproductibles avant activation courante.

La politique permanente ne dispense pas de validation ni des autorisations distinctes d'intégration et de publication. Elle permet seulement d'éviter les confirmations répétitives d'installation pour les versions conformes à son périmètre explicite. Aucun travail M4 ne doit interrompre la qualification opérationnelle actuelle ; aucun déploiement autonome n'est autorisé par cette seule décision de planification.
