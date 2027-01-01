# Suivi opérationnel

**Référence actuelle :** candidat commun local `d4e7675241035939f34350d3b584f81bd5cb0218` (fusion de `d82e5e1` et de la branche GitHub développement `404cf2e`). Cette révision commune n'a pas encore été testée ni installée. Les candidats et preuves antérieurs restent intacts.

**Une seule source de pilotage :** [Feuille de route](docs/ROADMAP.md#référence-commune-et-priorités--1er-janvier-2027) pour l'état des axes, critères et priorités ; [Plan de coordination](docs/PLAN_COORDINATION.md) pour le détail des lots ; [Validation V1](docs/VALIDATION_V1.md) pour les résultats et leurs limites.

## Travaux à traiter dans l'ordre

| Ordre | Travail | Condition pour clôturer |
|---|---|---|
| 1 | Synchroniser la version installée par Claude et le candidat commun | Confirmer la révision installée, laisser l'installation en cours finir. Aucun remplacement sans accord. Les deux historiques ont été fusionnés localement ; comparer la version commune à l'amont avant toute publication. |
| 2 | Qualifier le candidat commun, dont S4 et les protections Python/Node/MXC | Contrôles ciblés du comparateur S4, de l'isolation et des dépendances touchées, puis Windows et MXC sur la révision exacte. Comparer les résultats par identifiant ; ne pas assimiler les résultats des deux parents à ceux de la fusion. |
| 3 | Qualification opérationnelle G5 (G1/G2 avec G4) | Deux démonstrations réelles complètes Q-A à Q-I avec passage de relais, reprise, contrôles et livraison. **0/2 jusqu'à preuve.** FICSIT AI prioritaire : résultat raccord mural 27/27 sur copie, non intégré et non validé en jeu, contrôle indépendant avancé manquant. Puis opération locale ou deuxième projet cohérent et ensuite Skali. |
| 4 | Recette utilisateur UX/UI et restitution vocale | Les six défauts de clarté de la revue ont été reproduits puis corrigés sur d82e5e1 ; retester la version commune et essayer le portable avec l'utilisateur. Lecture à la demande : voix française locale, arrêt, aucun appel IA. La sortie haut-parleur et la version fabriquée n'ont pas encore été validées. |
| 5 | Optimiser S4 et consolider l'intelligence cumulative G3 | Mesurer sur le PC les groupes parallèles et les contre-épreuves, vérifier les corrections mémorisées entre missions, D65 en situation réelle. Ne pas considérer les simulations comme qualification d'un agent ni garantir un gain sans mesure. |

## Règles d'équipe

- Guillaume valide les besoins, arbitrages et résultats réels, pas chaque geste technique. Le point d'entrée doit rester l'agent conversationnel, qui transmet un objectif et restitue les preuves utiles ; l'orchestration demeure dans AI Coordinator.
- Une branche de recette commune à la fois, un responsable par lot, une seule validation de la révision exacte. Claude et les autres IA n'écrivent pas simultanément dans les mêmes fichiers et ne lancent pas de tests concurrents sur le même banc. Préserver les ressources autorisées, les quotas, le niveau de contrôle indépendant et les projets d'origine.
- Réutiliser les mécanismes existants ; les outils rapides restent des actions directes et non des missions forcées. Traiter les contre-exemples réels avant d'ajouter des fonctions. Une décision, une preuve et un résultat ne sont pas un pourcentage arbitraire.
- Maintenir une synthèse courte ici et rattacher chaque nouveau résultat à la révision, aux preuves et au lot. Ne pas recopier le cahier des charges, le plan ou le détail des preuves. La voix et le futur dialogue relèvent de J1, sans deuxième moteur.

## Derniers résultats acquis — pas le verdict de la fusion

- `66fda46` : 2 747 tests Windows réussis, deux exclusions attendues (2 749 identifiants vérifiés), 77 MXC réussis et deux exclusions attendues, aucune alerte Ruff/Gitleaks. Portable isolé démarré ; fermeture normale non testée.
- `d82e5e1` : six défauts d'usage reproduits (5/8 contre 4/7, projets compacts, aucun agent, import, prompt reprise, opération), 61/62 contrôles ciblés après correction, puis 8/8 après précision de formulation. Vocal `0520ddb` : 11/11 contrôles ciblés, synthèse française native vers WAV et clic Qt vers WAV réussis (aucune sortie sonore réelle). Gitleaks propre.
- `404cf2e` : S4 parallèle mesuré sur machines GitHub (2,1× dans l'enceinte, 1,7× hors enceinte), correctif base locale et compatibilité Node ; 747/2 407 essais échouent dans l'enceinte de la machine GitHub en raison de la création Git. Mesure native PC et garde-fous du candidat commun restent nécessaires. D65 a évité des relectures sur documents réels avec IA simulée.
- `d4e7675` : deux historiques réunis ; conflits limités à TASKS et aux imports du comparateur ; correctifs de sécurité des deux parents conservés à l'identique. Aucun test de cette révision commune à ce stade. Aucune fusion distante, installation ou nouvelle dépense.

## Historique complet

[Suivi intégral jusqu'au 1er janvier 2027](docs/archives/TASKS_JUSQU_AU_2027-01-01.md), copie exacte du fichier fusionné avant simplification. Révision d'origine : `d4e7675241035939f34350d3b584f81bd5cb0218`, SHA-256 du fichier de travail archivé : `e332a43a767decd45ad9490a289fb9540eb3be7653dcc5395675cfc93aa56201`. Les anciens numéros de ligne et liens relatifs se rapportent à cette révision ; les preuves et décisions sont conservées. Les archives ne sont pas un deuxième plan actif.
