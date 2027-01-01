# Suivi opérationnel

**Référence de développement :** `040b87c` est le candidat consolidé et publié sur `developpement` (31 branches secondaires intégrées ou réconciliées puis retirées ; `main` inchangée). G1 : 70 tests techniques sur `71d5f09`, chaîne réelle encore à prouver. Suite lancée depuis la version d'essai `bfc5b0d` dans son enceinte : 1 984 réussites, 291 échecs, 613 erreurs, 13 exclusions, droits signalés ; diagnostic à établir, pas de qualification globale de la version actuelle. Les résultats anciens restent datés dans VALIDATION_V1.

**Dernière base complète qualifiée techniquement (historique) :** candidat commun `441fede3269cb3baea0f1148492600936d1bd1d6` (fusion `d4e7675`, référentiel `877768f`, réparation du banc). Suite Windows : 2 865 réussis, 3 exclusions liées aux liens symboliques, 9 sous-tests réussis, 2 868 identifiants distincts ; zéro échec. Les nouveaux ajustements UX ne sont pas encore qualifiés. RC10 reste installée séparément ; aucune publication ni installation nouvelle.

**Sources de vérité :** [ROADMAP](docs/ROADMAP.md) = cinq axes et priorités ; [PLAN_COORDINATION](docs/PLAN_COORDINATION.md) = lots ; [VALIDATION_V1](docs/VALIDATION_V1.md) = preuves et limites ; [UX_UI_V1](docs/UX_UI_V1.md) = rôles des pages. Aucun second référentiel.

## Travaux à traiter dans l'ordre

| Ordre | Travail | Condition pour clôturer |
|---|---|---|
| 1 | Recadrage Projet/Structure et reprise de l'ancien profil | Dot : branches et versions lisibles, écarts explicites avant action, réel classement des demandes historiques sans perte ni faux achèvement. M19 reste suspendue à la demande de Guillaume. Tests ciblés et captures sur copie. |
| 2 | Paramètres et autres écrans | Claude : `e89e9de`, lot Paramètres isolé, contrôle et intégration à faire ; Dot : Missions puis Agents IA/Outils, cartes utiles et actions explicites, diagnostic à la demande. Vérifier les interactions, pas de refonte. |
| 3 | Défaut Ollama sous MXC en version installée, bilan vocal | Reproduire et corriger le relais empaqueté sans affaiblir l'enceinte ; démontrer sur copie portable. Bilan vocal du projet par le mécanisme J1 existant, données factuelles, lecture à la demande. |
| 4 | Consolidation et livraison commune | Audit Codex reçu : relire les preuves/branches divergentes utiles sans fusion en bloc, mettre à jour les statuts, intégrer les lots, qualifier un SHA, demander accord de publication, avancer developpement et dossier principal. Main reste stable. Nettoyer seulement après accord et contre archive vérifiée. |
| 5 | Qualification opérationnelle G5 | Deux parcours réels Q-A à Q-I (0/2). FICSIT AI en priorité, raccord mural 27/27 sur copie non intégré et non validé en jeu, contrôle avancé restant ; puis autre projet ou opération, Skali ensuite. S4 natif et G3 restent dans G2/G3. |

## Règles d'équipe

- Guillaume valide les besoins, arbitrages et résultats réels, pas chaque geste technique. Le point d'entrée doit rester l'agent conversationnel, qui transmet un objectif et restitue les preuves utiles ; l'orchestration demeure dans AI Coordinator.
- Une branche de recette commune à la fois, un responsable par lot, une seule validation de la révision exacte. Claude et les autres IA n'écrivent pas simultanément dans les mêmes fichiers et ne lancent pas de tests concurrents sur le même banc. Préserver les ressources autorisées, les quotas, le niveau de contrôle indépendant et les projets d'origine.
- Réutiliser les mécanismes existants ; les outils rapides restent des actions directes et non des missions forcées. Traiter les contre-exemples réels avant d'ajouter des fonctions. Une décision, une preuve et un résultat ne sont pas un pourcentage arbitraire.
- Maintenir une synthèse courte ici et rattacher chaque nouveau résultat à la révision, aux preuves et au lot. Ne pas recopier le cahier des charges, le plan ou le détail des preuves. La voix et le futur dialogue relèvent de J1, sans deuxième moteur.

## Derniers résultats acquis — pas le verdict de la fusion

- Recette du 1er janvier soir : `1e94692`, structure métier documentaire rapide, couverture séparée des travaux, 35 tests ciblés réussis et 1 exclusion attendue. `71d5f09` : bouton Vérifier les acquis direct, choix automatique de Python corrigé, 26 contrôles moteur et 11 contrôles communs réussis ; 2 901 tests collectés dans la vraie copie (pas exécutés à ce stade). `baba284` : anciennes mesures distinctes du verdict courant, 13 tests ciblés réussis ; à déployer après la mesure en cours. Aucun de ces résultats ne qualifie G1 ou G5 à lui seul. M19 reste suspendue.


- `66fda46` : 2 747 tests Windows réussis, deux exclusions attendues (2 749 identifiants vérifiés), 77 MXC réussis et deux exclusions attendues, aucune alerte Ruff/Gitleaks. Portable isolé démarré ; fermeture normale non testée.
- `d82e5e1` : six défauts d'usage reproduits (5/8 contre 4/7, projets compacts, aucun agent, import, prompt reprise, opération), 61/62 contrôles ciblés après correction, puis 8/8 après précision de formulation. Vocal `0520ddb` : 11/11 contrôles ciblés, synthèse française native vers WAV et clic Qt vers WAV réussis (aucune sortie sonore réelle). Gitleaks propre.
- `404cf2e` : S4 parallèle mesuré sur machines GitHub (2,1× dans l'enceinte, 1,7× hors enceinte), correctif base locale et compatibilité Node ; 747/2 407 essais échouent dans l'enceinte de la machine GitHub en raison de la création Git. Mesure native PC et garde-fous du candidat commun restent nécessaires. D65 a évité des relectures sur documents réels avec IA simulée.
- `d4e7675` : deux historiques réunis ; conflits limités à TASKS et aux imports du comparateur ; correctifs de sécurité des deux parents conservés à l'identique. Aucun test de cette révision commune à ce stade. Aucune fusion distante, installation ou nouvelle dépense.

## Historique complet

[Suivi intégral jusqu'au 1er janvier 2027](docs/archives/TASKS_JUSQU_AU_2027-01-01.md), copie exacte du fichier fusionné avant simplification. Révision d'origine : `d4e7675241035939f34350d3b584f81bd5cb0218`, SHA-256 du fichier de travail archivé : `e332a43a767decd45ad9490a289fb9540eb3be7653dcc5395675cfc93aa56201`. Les anciens numéros de ligne et liens relatifs se rapportent à cette révision ; les preuves et décisions sont conservées. Les archives ne sont pas un deuxième plan actif.
