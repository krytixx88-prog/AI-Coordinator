# Suivi opérationnel

**Référence globale mesurée :** `8214db5349e2e04769c4c947f29260762fb4d989` sur `developpement` (31 branches secondaires réconciliées puis retirées ; `main` inchangée). Suite Win11 native : **3 390 réussites, zéro échec/erreur, 4 exclusions Windows, 9 sous-tests réussis** ; +84 cas nets depuis `ca0b7c8`, mêmes verdicts sur 3 309 cas communs, un test paramétré en deux cas verts. 41 min 09 s au total, dépôt intact. Portable exact fabriqué, démarré et fermé normalement ; trois bases intègres sur profil fictif, relais réel non éprouvé. Qualification en enceinte et G5 distinctes : causes principales du banc sous enceinte localisées (Git/clone/enceintes imbriquées), preuves individuelles encore non vérifiées.

**Dernière base complète qualifiée techniquement (historique) :** candidat commun `441fede3269cb3baea0f1148492600936d1bd1d6` (fusion `d4e7675`, référentiel `877768f`, réparation du banc). Suite Windows : 2 865 réussis, 3 exclusions liées aux liens symboliques, 9 sous-tests réussis, 2 868 identifiants distincts ; zéro échec. Les ajustements UX ultérieurs ont passé la suite native actuelle ; les limites opérationnelles restent distinctes. RC10 reste installée séparément ; aucune nouvelle installation ni promotion de main ; publications developpement vérifiées.

**Sources de vérité :** [ROADMAP](docs/ROADMAP.md) = cinq axes et priorités ; [PLAN_COORDINATION](docs/PLAN_COORDINATION.md) = détail historique des lots, pas l'état courant ; [VALIDATION_V1](docs/VALIDATION_V1.md) = preuves et limites ; [UX_UI_V1](docs/UX_UI_V1.md) = rôles des pages. Aucun second référentiel.

## Travaux à traiter dans l'ordre

| Ordre | Travail | Condition pour clôturer |
|---|---|---|
| 1 | G1/G2 : rendre le vrai projet clair et utilisable | Version source actuelle ouverte en aperçu sur copie des 8 projets ; prochaine action explicite, arborescence source lisible, missions historiques distinctes et outils réellement compréhensibles. Diagnostic d'échec des tests dans l'enceinte identifié et corrigé sur preuve, sans suite complète automatique. |
| 2 | G1 : enchaîner des corrections utiles, par capacités G1.1-G1.8 ([ROADMAP](docs/ROADMAP.md)) | Publication automatique prouvée par application pour CSV `9c8449d` après validation superviseur ; cadrage/rejeu exact `b680805a` prouvés, contrôle avancé indépendant réel par Codex obtenu (3/3 critères, 0 €), candidat suspendu pour réserve Unicode reproduite et balayage non amélioré. Contrôle approfondi automatique implémenté/testé, déclenchement automatique réel restant. Reste chaîne réelle sans réserve manuelle et mode sans Claude/Codex (exigence conservée). |
| 3 | G3 : apprendre des corrections | Rappel mesuré sur une mission suivante, contexte valide et invalidation vérifiés. |
| 4 | G2/G4 : qualification technique et ergonomie de la version unique | S4 mesuré sur le PC, contrôles adaptés, relais Ollama/MXC empaqueté, interface utilisable ; une suite complète au jalon. |
| 5 | G5 : deux parcours réels Q-A à Q-I | 0/2 à ce jour. FICSIT AI prioritaire puis second objectif pertinent ; Skali ensuite. |

**Ne pas relancer :** M19 suspendue, les 31 anciennes branches réconciliées, les audits déjà faits et les enrichissements qui n'aident pas la démonstration. Voir [ROADMAP](docs/ROADMAP.md) pour les arbitrages et critères.

## Règles d'équipe

- Guillaume valide les besoins, arbitrages et résultats réels, pas chaque geste technique. Le point d'entrée doit rester l'agent conversationnel, qui transmet un objectif et restitue les preuves utiles ; l'orchestration demeure dans AI Coordinator.
- Une branche de travail `developpement`, un responsable par lot, une seule validation de la révision exacte. Claude et les autres IA n'écrivent pas simultanément dans les mêmes fichiers et ne lancent pas de tests concurrents sur le même banc. Préserver les ressources autorisées, les quotas, le niveau de contrôle indépendant et les projets d'origine.
- Réutiliser les mécanismes existants ; les outils rapides restent des actions directes et non des missions forcées. Traiter les contre-exemples réels avant d'ajouter des fonctions. Une décision, une preuve et un résultat ne sont pas un pourcentage arbitraire.
- Maintenir une synthèse courte ici et rattacher chaque nouveau résultat à la révision, aux preuves et au lot. Ne pas recopier le cahier des charges, le plan ou le détail des preuves. La voix et le futur dialogue relèvent de J1, sans deuxième moteur.

## Derniers résultats acquis — pas le verdict de la fusion

- S4 CI ciblee : import Windows du selecteur reproduit sur vrai Linux, isole dans module partage sans changer algorithme. 76 contrats Linux, 141 controles cibles Windows verts. Pas de suite globale ; selection de 1/139 en 1,98 s. Voir VALIDATION_V1.

- S4 CI : workflow cible auto distinct, reutilise choix S4 et refuse scope entier/vide/non etabli ; suite globale sous decision manuelle uniquement. 74 contrats CI, 90 tests du relais + 2 gardes verts. Mesure vraie selection 46/139 fichiers en 3,976 s ; portee globale non qualifiee, pas de nouveau run durant le lot. Voir VALIDATION_V1.

- Premiere mission reelle FICSIT integree sur copie `fcb1ec76` : auteur DeepSeek Free, Codex controle independant niveau 2 puis ticket automatique niveau 3, 3/3 et aucune reserve moteur, 42 tests cibles, 1 717 collectes, 0 EUR rapporte. Copie `0406046c`, Structure 15 chantiers conserves et integration reconnue apres reouverture. Cadrage reel reutilise ; G5 reste 0/2. Faux blocage visuel de collecte reproduit puis corrige ; synthese verte, preuve Structure reetablie, 32 controles cibles verts sans refaire la mission. Voir VALIDATION_V1.

- Run Windows #231, `141422c` : 43 echecs et 1 erreur ; causes communes reproduites et corrigees, 107 controles cibles verts en 22,29 s (pas de suite globale relancee). Reuse des preuves non affectees ; suite globale desormais uniquement sur decision explicite de Guillaume. Voir VALIDATION_V1.

- G1.6/G1.7 : perte du critere de collecte de la mission FICSIT reproduite sur le point d'entree, commande litterale approuvee conservee distinctement des tests executes. Deux reserves de consentement Codex reproduites/corrigees, 67 tests verts, dernier avis favorable ; vrai cadrage et preuve MXC reconnus, pas de nouveau verdict de mission. Voir VALIDATION_V1.

- 2 janvier, controle croise reel S4 : Claude `9de61da`, oracle sur Python installe/venv reellement presents, Codex relit puis deux reserves reproduites et corrigees ; 41 controles verts et dernier avis favorable. Collecte FICSIT exacte avant/apres dans MXC : 2 erreurs a zero, 1 717 collectes. Mission non integree faute de controleur avance distinct. Voir VALIDATION_V1. Trois appels Codex, 0 EUR rapporte ; pas de nouvelle qualification globale.

- Revue utilisateur du 2 janvier : `e18bee2` : 15/15 chantiers et 4/4 premières priorités retrouvés depuis les sources réelles de FICSIT, après réouverture ; cinq axes AI Coordinator documentés, quatre étapes confirmées inchangées. Projet à 960×640 : demande et priorité visibles ; outils locaux distincts, opérations sans Git orientées diagnostic/tri ; quotas inconnus et révisions des preuves explicités. Cadrage en panne et réserve de contrôle distingués. Voir VALIDATION_V1.
- Recette FICSIT réelle `ae50effd` sur copie : deux erreurs de collecte au départ, quatre appels gratuits locaux sans plan exploitable, faux arbitrage détecté puis corrigé ; Codex a cadré, relais locaux et deux corrections contrôlées, correction avancée finale `5be9fd4f` : renommage Git 100 %, blob identique, 1 717 tests collectés sans erreur lors du contrôle externe. Application : livrée sur sa branche de recette, non intégrée (contrôle final par un coauteur, 2/3 critères établis et un non vérifié dans son rapport). Coût rapporté 0 €, 5 appels de cadrage et 11 de mission. Contrôle avancé indépendant encore nécessaire ; G5 reste 0/2.

- 2 janvier, consolidation : code sans usage retiré (`orchestrator_schemas.py`, `comptes_texte`, `_compacter_python_ast`), ROADMAP seule référence active. Tests ciblés Windows 11 : 273 réussites, 1 exclusion. Contrôles GitHub rouges sur 2 tests depuis la nuit : chemin temporaire en nom court corrigé dans la fixture ; rejeu avant/après sous Windows Server encore à expliquer, message de diagnostic ajouté. `test_parcours_complet` échouait sur un PC lent (minuterie de 60 s) : test rendu indépendant de la vitesse, produit inchangé.

- Cadrages réels rapport `85035a3a`, `9fbdca8f`, `90243c44` : 14 appels, 11 rejetés, 206,37 s, 0 € rapporté, aucun lot ni lancement. Relais 7B→9B et consigne par lot corrigée effectivement appliqués ; les notes métier restent insuffisantes. Aucun nouvel essai identique ; ressource de niveau 2 plus compétente à coût actuel vérifié, et correction bornée du candidat tableaux avant recontrôle indépendant.

- Relais D66 local borné à une autre révision admissible de même niveau et aux lots rejetés si nécessaire : 22 tests ciblés, 257 voisins, 14 contrôles finaux ; deux relais réels observés sans abonnement, arrêt sûr, pas de cadrage livré. Consigne corrigée : 4 contradictions→0, six tests dédiés et 174 voisins verts, budget inchangé.

- Attribution anticipative gratuite strict : pour un lot simple testé, le choix réel simulé sur les offres observées laisse désormais DeepSeek Free niveau 1 écrire et Ollama niveau 2 contrôler indépendamment, plutôt que consommer le seul relecteur. 16 tests ciblés, 209 passages voisins ; aucune inférence ni preuve de mission livrée. La route est prouvée, pas la mission : le cadrage rapport s'arrête faute de notes suffisantes.

- Le 2 janvier, complément natif nominatif cache `a442f389` : mêmes 39 identifiants, 38 verts +1 KeyError en phase de test sur origine avec overlay exact, 39 verts candidat, 54,266 s copies comprises. Preuve complémentaire séparée ; reste non livré faute de contrôle avancé et preuves sous enceinte. Correction supervisée du faux fichier entier pytest stepwise, reprise réellement 2/3 tests, correction G3/S4 bornée (59 contrôles ciblés après revue). Voir VALIDATION_V1 ; le jalon global final exact a réussi.

- `54ca846` modèle/niveau réel du cadrage et participants, historique non inventé (89+21+10 tests). `3191a15` coût cumulé inconnu bloque nouvel engagement automatique (64 tests). `a6f49f0` opération non-Git strictement limitée aux anciens caches Python authentifiés, quarantaine/restauration, aucune suppression définitive, 26 tests natifs et scénario Qt fictif. Voir VALIDATION_V1 ; aucune qualification opérationnelle globale ni optimisation réelle du PC déclarée.


- `096fb8d` D66 relais (6 rouges puis 220+12 verts), `6b749c5` garde-fous contrôle automatique (86 passages), `256cf89` statut/retrait visible à 960×640 (15 tests). Mission réelle tableaux `b680805a` candidat `755257af` : cadrage Qwen→Sonnet réussi, 17/17 enceinte, rejeu exact par application 1 rouge +16 verts →17 verts, oracle 10/10 contre 3/10 avant. Aucun gain du balayage (quadratique) ; contrôle Codex niveau 3 réel après activation MXC : 3/3 critères atteints, 0 €, réserve Unicode confirmée par supervision. **Suspendue, non intégrée**, correction puis recontrôle indépendant à décider. Voir VALIDATION_V1.


- `5f1ac8c` contrôle avancé niveau3 exact distinct du niveau standard (286+26 tests) ; `a710384` opt-in automatique sans frais (20+13+31+42 contrôles et chaîne 3 missions simulées). Mesure S4 Win11 dd69ff7 : 79 identifiants identiques, 6 passages, gain médian total 3 %, pas de suite globale. Portable `7aae685` smoke complet, relais Ollama/MXC non prouvé (accord visuel expiré). Cadrage réel local `499afb0b` : deux sources exactes, 4 lots d'extraction, synthèse hors budget, aucun lancement. Voir VALIDATION_V1 ; aucune qualification G1/G3/G5 complète.


- `0fb6e19` contrôle approfondi programmé épinglé/révocable et niveau avancé imposé ; 2 tests moteur + contrôles natifs/Qt/persistance. `7aae685` D66 collecte exacte de deux sources explicites par lots (141 + 6 tests), aucun plan si incomplet. Reste preuve d'appel avancé indépendant, opt-in objectif et essai Qwen réel. Voir VALIDATION_V1.


- `5a2a772` publié : S4 rejeu exact de la mission CSV réelle (5 assertions rouges + 11 vertes sur origine, 16 vertes candidat même enceinte/IDs), 465 tests moteur. G3 capitalisation après intégration, rappel et invalidation prouvés sur chaîne synthétique, pas en mission réelle. D66 local `040f0c9e` encore partiel (test explicitement nommé hors budget), aucun lancement. Voir VALIDATION_V1.


- `7989016` collecte explicite D66 (229 tests) et `258f922` commande prévue transmise (3+207 tests) publiés. Portable `e030c2c` exact : 251 fichiers, vrai smoke 1,234 s/fermeture rc0/3 bases intègres, sélecteur Python frozen réel vérifié. Reste cadrage local en mission réelle et appel Ollama/MXC complet depuis le portable. Voir VALIDATION_V1.

- Mission CSV `7ab99816` : 16/16 en enceinte, même suite sur ancienne révision 5 échecs +11 réussites puis 16/16 sur candidat, oracle 4/4. **Intégration puis publication GitHub par AI Coordinator `9c8449d` vérifiée**, sans réserve de verrouillage ; contrôle applicatif non indépendant et preuve avant/après apportée par superviseur, pas G1/G5 complet. `c53cc03` outils directs 26/26, `551e660`/`d43abf5` diagnostic Git par nøud validé en AppContainer, 53+76 tests. D66 local : extraction initiale hors sujet faute sources code nommées, correction ciblée en cours.

- Mission cache documentaire vraie `a442f389` (candidat `a4435827`) : correction par AI Coordinator, 100 tests natifs + oracle indépendant 3/3 (2 défauts avant), mais contrôle app non indépendant/Git AppContainer : **attention, non livrée**. Diagnostic S4 : backend refs files, clone local MSYS et enceintes imbriquées incompatibles ; ne pas assimiler à un défaut produit. `80f887c` déferrals affichés, 223+48 tests ; `a21ae85` Structure et `4e1eb90` consentements publiés. Prochaine action : preuves individuelles du banc sans abaisser les garde-fous. Voir VALIDATION_V1.

- `2e15f98` : publication après intégration avec accord explicite projet/destination/branche, révision distante confirmée, reprise idempotente, contexte pytest conservé ; 203 + 132 tests Windows. `d72f3cf` : rappel FTS et comptage des corrections fiabilisés, 155 tests. `34ebe2a` : recette Outils/Agents/Gestion/Paramètres, 69 tests + 1 exclusion. Voir VALIDATION_V1 ; aucune qualification G1/G3/G5 complète.

- 2 janvier 2027, base `ab1ac76` publiée sur `developpement`, `main` intacte. Mission 1 `b756b74` : 24 tests ciblés natifs + 1 exclusion, défaut reproduit avant. Mission 2 `ab1ac76` : 25 ciblés + 1 exclusion, défaut reproduit avant ; Ollama a échoué, Claude a repris automatiquement. Erreur de cadrage `None.startswith` corrigée (`a630dac`, 3 tests), mission 2 créée automatiquement après redémarrage, sans recréation manuelle. Intégration avec réserves acceptées par intervention ; contrôles élargis sous enceinte non concluants (337 échecs/erreurs préexistants, non diagnostiqués). Ne qualifie ni G1 ni G5 : Q-A à I non démontré, interventions non nulles. Décisions à implémenter, non prouvées : publication automatique autorisée, contrôle approfondi automatique. Documentation seule, non testée.

- Recette du 1er janvier soir : `1e94692`, structure métier documentaire rapide, couverture séparée des travaux, 35 tests ciblés réussis et 1 exclusion attendue. `71d5f09` : bouton Vérifier les acquis direct, choix automatique de Python corrigé, 26 contrôles moteur et 11 contrôles communs réussis ; 2 901 tests collectés dans la vraie copie (pas exécutés à ce stade). `baba284` : anciennes mesures distinctes du verdict courant, 13 tests ciblés réussis ; à déployer après la mesure en cours. Aucun de ces résultats ne qualifie G1 ou G5 à lui seul. M19 reste suspendue.


- `66fda46` : 2 747 tests Windows réussis, deux exclusions attendues (2 749 identifiants vérifiés), 77 MXC réussis et deux exclusions attendues, aucune alerte Ruff/Gitleaks. Portable isolé démarré ; fermeture normale non testée.
- `d82e5e1` : six défauts d'usage reproduits (5/8 contre 4/7, projets compacts, aucun agent, import, prompt reprise, opération), 61/62 contrôles ciblés après correction, puis 8/8 après précision de formulation. Vocal `0520ddb` : 11/11 contrôles ciblés, synthèse française native vers WAV et clic Qt vers WAV réussis (aucune sortie sonore réelle). Gitleaks propre.
- `404cf2e` : S4 parallèle mesuré sur machines GitHub (2,1× dans l'enceinte, 1,7× hors enceinte), correctif base locale et compatibilité Node ; 747/2 407 essais échouent dans l'enceinte de la machine GitHub en raison de la création Git. Mesure native PC et garde-fous du candidat commun restent nécessaires. D65 a évité des relectures sur documents réels avec IA simulée.
- `d4e7675` : deux historiques réunis ; conflits limités à TASKS et aux imports du comparateur ; correctifs de sécurité des deux parents conservés à l'identique. Aucun test de cette révision commune à ce stade. Aucune fusion distante, installation ou nouvelle dépense.

## Historique complet

[Suivi intégral jusqu'au 1er janvier 2027](docs/archives/TASKS_JUSQU_AU_2027-01-01.md), copie exacte du fichier fusionné avant simplification. Révision d'origine : `d4e7675241035939f34350d3b584f81bd5cb0218`, SHA-256 du fichier de travail archivé : `e332a43a767decd45ad9490a289fb9540eb3be7653dcc5395675cfc93aa56201`. Les anciens numéros de ligne et liens relatifs se rapportent à cette révision ; les preuves et décisions sont conservées. Les archives ne sont pas un deuxième plan actif.
