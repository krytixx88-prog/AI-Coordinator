# Chantier cadrage intelligent et veille

> Archive historique : ne constitue pas un chantier actif ni la spécification actuelle. Voir [ROADMAP](../ROADMAP.md) et [TASKS](../../TASKS.md).

Audit initial du 23 décembre 2026, référence 2ee2dfe77db6622fc14475de7dc5de063e10238a.
Ce découpage transversal ne remplace pas les sept phases de ROADMAP.md.

| Lot | Périmètre | État estimatif initial |
|---|---|---|
| 0 | Audit initial du dépôt | 100 % |
| 1 | Consolidation du socle existant | 40 % |
| 2 | Cadrage intelligent avant attribution | 0 % |
| 3 | Catalogue structuré des outils | 0 % |
| 4 | Collecte et rapport de veille | 0 % |
| 5 | Intégration et validation sur projet pilote | 0 % |

Pourcentages indicatifs, non issus de mesures de couverture. Les validations réelles restent distinctes.

## Audit initial
- coordinator.py : Store SQLite WAL, projets, missions, transitions conditionnelles, reprise explicite par suspension.
- test_coordinator.py : six tests présents ; non exécutés pendant cet audit.
- Pas de migration versionnée, de journal des transitions ni de gestion des workers dans le code examiné.
- Aucun adaptateur agent ni moteur de cadrage/veille dans l'arborescence.
- La reprise exige actuellement que l'appelant confirme l'arrêt des anciens workers ; aucun mécanisme ne vérifie cette condition.
- LOT1.md atteste quatre tests historiques hors Windows, pas les six tests actuels.

## Critères de sortie
1. Migrations préservant les données existantes, journal atomique, reprise contrôlée, tests de régression et validation Windows/Python 3.12. Ne pas simuler l'arrêt de workers absents ; traiter leur cycle de vie lors de leur introduction.
2. Contrat de cadrage conforme à PROTOCOLE_CADRAGE.md, traçabilité, validation humaine et absence d'attribution prématurée. Adaptateurs réels nécessaires pour la validation IA.
3. Catalogue conforme à VEILLE_OUTILS.md, déduplication et décisions traçables.
4. Collecte bornée, cache, erreurs explicites, rapport différentiel, tests hors réseau puis collecte réelle ; planification après validation.
5. Essai sur FICSIT AI sans modification de son dépôt non autorisée ; vérifier résultats, quotas et continuité.

Prochaine action : migrations et journalisation du socle, avec tests ciblés. Aucun changement de code pendant le lot 0.
