# Suivi
## Nuit 31 décembre — lot P0-N6 : D66, admissibilité de coût et relais réellement local
- Parent N5 vérifié b4162a0. [Windows nº108](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52855504119) **381/381** réussites, couverture exacte 381/381, zéro erreur/ignoré : N2–N4 validés sur Server 2022 (D68, télémétrie, fiabilité, interface). La qualification MXC Windows 11 reste distincte.
- D66, contrat de sélection et reprise : un coût non établi (`subscription=None`) était pris pour gratuit lors du filtre, de la préférence et de l'annonce, voire appelé sans exigence stricte ; le repli sous le niveau requis remplaçait l'exigence de gratuité par une préférence et pouvait choisir un abonnement ou un agent distant. Il pouvait aussi réduire le niveau d'un contrôle en lecture. Dans `_ask`, un primaire redevenu disponible au moment du repli était ignoré et le préambule local polluait le prochain relais distant.
- Exclure une catégorie de coût indéterminée avant interrogation d'un candidat, expliquer la cause, conserver la garde au dernier appel (y compris les adaptateurs directs ; API de fonction simple inchangée hors consigne stricte). Repli inférieur uniquement pour une écriture bornée locale réellement gratuite ; préserver la politique choisie, annoncer explicitement le niveau inférieur et le besoin de contrôle, ne pas dégrader le lecteur/contrôleur. La récupération d'un primaire admissible n'est pas un repli dégradé et reste utilisable ; le préambule appartient uniquement à l'appel local choisi. Autorisations, seuils, G3 et confinement inchangés. Tester la distinction des candidats locaux/distant/abonnement/coût inconnu et les chemins réels de relais de `_ask`, sans appel à un fournisseur.
- Preuve comparative Linux déterministe : mêmes 150 identifiants (nouvelle suite D66, cadrage, sélection, test audit, D65/D68 et sélection agents) ; 119 réussites/30 échecs/1 erreur avant, **138 réussites/11 échecs/1 erreur après**, seules les 19 nouvelles régressions changent de statut, aucun nouvel échec. La nouvelle suite D66 comporte 20 cas réussis dont témoin positif. Les 12 défauts/erreurs Linux préexistants sur sélection/audit ne sont pas déclarés validés. Qualification Windows du lot N5/N6 à réaliser. Reste à empêcher tout repli inférieur sur un lot sensible ou sans preuve de test au point d'exécution, sans bloquer un primaire de niveau conforme ; contrôler ensuite le niveau de revue en fonction du risque initial, sans périmètre élargi.

## Nuit 30–31 décembre — lot P0-N5 : S4, priorité distante et réutilisation des preuves locales
- Parent N4 vérifié 15f5ab3 ; [Windows nº108](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52855504119) lancé sur N4 (six suites D68/fiabilité/télémétrie/GUI, runner unique) ; ne pas relancer. Exigence ROADMAP S4 : priorité au démarrage ou verdict GitHub, relais local borné et preuve réutilisée uniquement si révision, commandes et environnement valides. Ne pas modifier le workflow, l'enceinte ou G3.
- 9 contre-exemples reproduits : un passage local terminé avant le réveil du surveillant pouvait masquer un échec distant ; un cache lu après le clonage pouvait rendre un verdict périmé ; un lancement manuel ciblé n'était refusé qu'après son succès ; le diff d'un merge ne sélectionnait rien ; une empreinte modifiée pendant le passage restait admissible ; résumé incohérent (réussite mais échecs annoncés), échec de l'enceinte et échec dont des identifiants manquent pouvaient produire un cache ; un cache tronqué était réutilisé. Recontrôler l'état distant avant cache et après exécution, garder séparément la preuve locale isolée si l'issue distante prime, ne jamais la fusionner au verdict distant. Limiter le relais aux validations push/PR comme la découverte existante ; utiliser la différence réelle avec le premier parent d'un merge (ou le commit racine). Réutiliser l'empreinte `_print`, vérifier avant/après, nouvelle version de clé pour ne pas promouvoir les anciennes preuves sans cette vérification. Exiger comptes cohérents, échecs nommés exhaustifs et absence d'erreur d'enceinte avant cache ; une preuve illisible ou incomplète ne bloque pas une mesure ultérieure valide. Aucun changement de seuil, réseau, permissions ni des tests métier existants.
- Preuve comparative Linux déterministe : 29/29 tests du relais réussis. Mêmes 115 identifiants sur relais, sélection, groupes, comparateur, suite de qualification et outils CI : 95 réussites, 19 échecs, 1 erreur avant ; 104 réussites, 10 échecs, 1 erreur après ; les 9 nouveaux contre-exemples seuls changent de statut (0 régression). Les 11 échecs/erreurs restants de test_selection sont identiques sur les copies Linux de substitution, aucune validation Windows/MXC revendiquée. Git/clones/SQLite réels, appels distant et exécution locale simulés ; aucun appel fournisseur IA réel, 0 dépense. Fenêtre de chevauchement entre lectures conservée et rapport local jamais équivalent au rapport CI ; preuve de contexte limite la réutilisation plutôt que de prétendre exhaustive. Prochain : audit D66 et des autres conditions de sélection/validation réellement non couvertes ; ne pas relancer les mêmes CI sans changement ni preuve utile.

## Nuit 30–31 décembre — lot P0-N4 : D68, total accepté et filiation des cadrages
- Parent N3 vérifié 67a0882. Défaut reproduit dans l'usage de Structure/consommation : `accepted_costs` ignorait même les euros de cadrage nouvellement enregistrés, rangeait le cadrage sans mesure comme zéro dans le total et ne lisait que la dernière version de la proposition, oubliant les réponses/corrections qui l'avaient précédée.
- Récupérer uniquement les identifiants de filiation du projet (pas de corps de demande ni de réponse). Inclure les appels, jetons et euros observés des cadrages de chaque mission acceptée avant création de la mission, ancêtres inclus ; dédupliquer chaque cadrage dans l'ensemble retenu, préserver le coût de `runs.spent` des appels d'exécution sans le réintégrer une deuxième fois. Ajouter les durées mesurées des parents ; si auteur absent, utiliser la durée d'appel connue sans prétendre mesurer tout le parcours. Filiation cyclique ou parent hors du projet : refuser le calcul plutôt qu'attribuer des dépenses étrangères. Valeurs manquantes : inconnues, jamais zéro ; suivi des appels sans cadrage et archives de rejets reste séparé et non additionnable. Le rapport individuel historique et la comparaison de versions gardent leurs périmètres, pas de réécriture rétroactive d'un coût absent.
- Preuve comparative Linux déterministe : mêmes **258 identifiants** (D68, cadrage, sources, exigences, télémetrie, deux contrôles reprise/relais, consommation GUI et registre), 253 réussites + 5 échecs avant, **258 réussites après**, aucun autre changement. 5 contre-exemples : coûts connus/inconnus, deux missions avec ancêtre partagé (sans compter une troisième demande ou les appels non rattachés), ancien cadrage non mesuré, filiation invalide, parcours de consommation avec parent/correction réels dans le registre. Aucun appel IA externe ni dépense. N2–N4 à vérifier ensemble sur Windows dans les suites concernées ; qualification G3/MXC et validations sémantiques réelles restent distinctes. Prochaine priorité indépendante : examiner les P0 restant en S4/D66/autocorrection, sans redévelopper les preuves déjà publiées.

## Nuit 30–31 décembre — lot P0-N3 : D68, consommation préservée avant tout brouillon
- Parent N2 vérifié e60fa2b. [Windows nº107](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52853552764) **118/118** réussites, couverture 118/118, zéro erreur/ignoré : le lot N1 est validé sur Windows Server 2022 (interface et services). Ne pas assimiler cette validation à MXC Windows 11.
- D68 : `CoordinationService.reflect` ajoutait les mesures uniquement après création du brouillon ; une interruption après un lot réussi supprimait de la comptabilité des appels déjà effectués, même si les notes étaient récupérables. Le dernier test d'intégration contrôle que la mesure est déjà visible en rouvrant le service avant même l'interruption. Réutiliser `framing_calls` dans missions.db, migration additive compatible avec la version précédente : projet, identifiant de tentative, coût observé et indicateur de rejet. Insérer chaque mesure à son retour, avant l'appel suivant ; attacher les lignes de cette tentative au seul cadrage réel dans une transaction idempotente, sans les réinsérer. Les lignes sans cadrage restent visibles par projet après arrêt/réouverture ; les rejets mesurés sont identifiés par la ligne de l'appel exact, pas par l'heure. Aucun prompt ni corps de réponse conservé. Pas de nouveau registre ni déduction de coût inconnu.
- Structure/consommation : le suivi des appels sans cadrage rattaché indique nombre, rejets, temps, jetons et euros communiqués, avec valeurs inconnues distinctes ; suivi séparé explicitement non additionnable avec les archives de rejets (elles peuvent concerner les mêmes appels). Les anciens coûts inconnus ne deviennent pas zéro. Une tentative reprise ne réattribue pas en double un ancien appel : il reste visible sans cadrage, le brouillon final n'enregistre que ses nouveaux appels. Le total historique des missions acceptées n'a pas été modifié dans ce lot ; exploitation du coût de cadrage nouvellement enregistré dans ce total à traiter séparément. Arrêt brutal entre la réponse fournisseur et l'écriture SQLite, ou fournisseur qui n'émet aucune mesure : aucune garantie fictive d'exactitude ; les appels avant interruption testés sont ceux dont la mesure a été reçue et écrite.
- Contrôles comparatifs Linux/agents simulés même périmètre et **253 identifiants** (D68, cadrage, sources, exigences, télémetrie, deux contrôles de reprise/relais, consommation GUI et registre) : 248 réussites et 5 échecs avant, **253 réussites après**, aucun autre changement de statut. Cinq nouveaux tests : interruption pendant appel et réouverture avant brouillon, identité de lignes/rejets/projets et rattachement idempotent, migration d'ancienne table, adaptation réelle de lots avec annulation simulée, rejet marqué dans le registre et l'archive sans corps. Aucun appel IA réel, 0 dépense, aucune modification de G3 ni des protections. Qualification Windows du lot N2/N3 à lancer ciblée, sans refaire les suites natales N1. Prochain : faire apparaître les coûts réels de cadrage (y compris les inconnus) dans le total accepté et vérifier le périmètre des corrections/parents sans double compte.

## Nuit 30–31 décembre — lot P0-N2 : D68, preuve de conservation des notes de cadrage
- Parent N1 vérifié 77c6e35. [Windows nº107](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52853552764) lancé sur N1 seul, 1 runner, deux suites GUI ; ne pas relancer en double. Exigence D68 dans EXCELLENCE_POST_V1 : réunir tous les énoncés une seule fois, ne pas transformer une partie incomplète en plan validé. Reproduction : une synthèse JSON valide pouvait omettre n'importe quel champ d'un lot (y compris les exigences, risques, sources ou questions), dupliquer des exigences et perdre les chemins distingués uniquement par la casse ; une référence inventée détruisait la réponse entière ; une source manquante déclarée par un lot était considérée comme preuve réutilisable et pouvait disparaître dans la synthèse.
- Exiger la conservation textuelle des notes de chaque champ, sans perte de casse ni doublons exacts. La synthèse reste libre de proposer une approche, des critères et des lots, mais pas de reformuler à la place des éléments vérifiés. Si la couverture exacte n'est pas prouvée, tracer le refus et reprendre la consolidation locale déterministe sans lots exécutables ni appel répété ; ne pas ajouter après coup des exigences qui décaleraient leur couverture numérotée. Conserver les annotations locales sans dépendre de leur répétition par l'IA. Source manquante signalée par un lot : conserver les notes du brouillon, bloquer le plan et ne mémoriser comme achevés que les lots dont les preuves sont complètes. Lors d'une reprise identique, appeler uniquement la partie incomplète ; une synthèse utilisable complète libère le point de reprise comme avant. Aucune modification du confinement ni de G3.
- Preuve comparative Linux déterministe (agents simulés, sentinelles d'IPC Windows inutilisables) : mêmes 145 identifiants `test_d65_d68`, `test_ollama_context`, cadrage, sources, exigences, catalogue, schéma agent et reprise/relais ; 132 réussites + 13 échecs avant, **145 réussites après**, aucun autre changement de statut. 14 nouveaux cas dont 13 contre-exemples et 1 témoin positif : omissions dans 7 champs, doublons, casse, référence inconnue, source manquante, reprise et preuve locale non répétée. Les fournisseurs factices des tests historiques qui représentaient une synthèse complète renvoient à présent toutes les notes ; toutes leurs assertions métier restent. Deux appels de synthèse répétés interdits, aucun appel IA réel, 0 dépense. Limite : la conservation textuelle n'est pas une validation sémantique du plan ni de la complétude de l'extraction initiale ; qualification sur vrai fournisseur et Windows des nouvelles régressions à réaliser. Reste notamment la comptabilité des appels réussis avant interruption définitive sans brouillon (lot indépendant suivant).

## Nuit 30–31 décembre — lot P0-N1 : attribution des demandes au bon projet
- Base de nuit : `fix/nuit-p0-20261230` sur 7d9244a. [Windows nº105](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52850444209) **236/236** réussites, zéro erreur/ignoré et couverture 236/236 : les trois échecs du nº103 ont disparu. [Windows nº106](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52850893772) **100/101**, couverture 101/101, zéro erreur/ignoré : les trois échecs GUI du nº104 sont réparés ; échec restant `test_une_demande_annulee_ou_d_un_autre_projet` (attribution du bandeau). Reproduire et corriger la cause plutôt que masquer ce test.
- Contrat : sélection commune aux écrans, brouillon par projet, aucun transfert d'autorisation de mission entre projets. Cause : un inventaire de lecture asynchrone antérieur à l'ajout d'un projet pouvait remplacer la sélection active ; le résultat d'une réflexion terminée ou annulée après un changement de projet pouvait laisser le brouillon actif vide ou afficher le mauvais projet ; un lancement auto pouvait confirmer une proposition étrangère ou après annulation. Aucun changement de file, de G3 ni de protection.
- Écarter une lecture dont les enregistrements diffèrent du registre courant et planifier une relecture silencieuse (jamais sélectionner selon une lecture ancienne) ; `build_home_summary` ne réassigne plus le projet actif. Recharger le projet réellement actif au retour d'une réflexion, préserver son brouillon, ne jamais réutiliser l'autorisation de confirmation du projet initial ; la confirmation automatique est bloquée après annulation et l'autorisation transitoire est effacée sur échec. Conserver les assertions GUI historiques.
- Preuves Linux Python 3.12.16/pytest 9.2/PySide6 offscreen, agents simulés et sentinelles d'import IPC Windows qui lèvent une erreur à tout usage : 5 nouveaux contre-exemples échouent sur la base et passent après, 17 contrôles ciblés réussis. Comparaison exacte JUnit de `tests/test_gui_coordination.py tests/test_gui_services.py` avec les mêmes 118 identifiants avant/après : 96 → 101 réussites, 21 → 16 échecs, 1 ignoré inchangé, zéro nouvel échec ni changement de statut hors cinq corrections (112 s chacun). Les 16 échecs Linux préexistants ne sont pas déclarés validés ; Windows nº106 était passé sur ces scénarios. Le résultat de la nouvelle révision reste à éprouver sous Windows. Aucun appel IA externe. Durée de développement/contrôle de ce lot ~6 min ; preuves JUnit comparatives conservées localement. Prochain lot indépendant : D68, contrôle de conservation de toutes les notes structurées valides lors de la synthèse, avant toute nouvelle qualification G3/MXC.

## P0 — Actions contextuelles de Structure (30 décembre 2026)
- [Validation Windows nº 104](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52847796011) : 98/101 réussites, 3 échecs, 0 erreur/ignoré, couverture 101/101. Les trois échecs ont été reproduits dans Qt hors écran sous Linux. `METHODE.md` impose que « Reprendre l'existant » prépare la demande, sans envoi automatique ; le commentaire des cartes de Structure impose la même préparation. Le branchement commun des signaux avait étendu le lancement direct des huit compétences de Projet à Structure sans préserver ce contrat.
- Rétablir uniquement le branchement Structure vers la préparation modifiable ; garder le clic direct de Projet, son menu « Préparer sans lancer », ses mesures, sa fermeture et les consentements existants. Le test historique de préparation de Projet déclenche désormais le véritable QAction du menu plutôt que le clic direct ; les deux tests Structure restent inchangés sur leurs assertions, avec vérification supplémentaire de l'absence d'appel avant l'envoi de la reprise.
- Six contrôles GUI réussis après correction (les trois contre-exemples, lancement direct avec questions et fermeture, refus de recherche). Un contrôle additionnel de mesure native, réussi sur Windows nº 104, ne réussit pas dans l'environnement Linux de substitution qui ne reproduit pas l'enceinte Windows ; ne pas le masquer ni revendiquer une validation Windows de la nouvelle révision. Aucune IA réelle, aucun changement de protection. La suite GUI Windows reste à rejouer sur le correctif isolé.

## P0 — D65/D68 : reprendre les lots et mesurer les réponses refusées (30 décembre 2026)
- Base isolée 56dd34f (source de la candidate 085e237, documentation seule depuis), **aucune modification de G3 ni developpement**. Run Windows Server 2022 [52847714721](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52847714721) : 384/387 réussites, 3 échecs, 0 ignoré, couverture 387/387, temps global 698,9 s. Les 7 échecs de file/décision et celui de lecture documentaire sensible ont disparu. Deux tests de catalogue créaient involontairement une première mission fictive en file ; utiliser le paramètre existant `prepare=False` sans retirer les assertions métier ni modifier la file. Le troisième échec révèle une collision Windows : deux réponses rejetées au même tick de l’horloge monotone écrasaient le même JSON. Reproduit en gelant l’horloge, journal à nom unique et création exclusive.
- D68 : supprimer la coupe silencieuse des listes extraites pour faire tenir la synthèse (l'alias modifiait aussi les données du repli). Préserver les notes valides par consolidation locale si la synthèse est trop volumineuse, tronquée, invalide ou rejetée par l'adaptateur ; ne payer aucune reformulation identique. Valider chaque lot selon sa forme exacte ; signaler les sources/lots invalides ou omis, ne pas proposer de mission sur base incomplète. Le découpage après refus de contexte conserve aussi toutes les entrées courtes au lieu de prendre la première. Les refus de quota, droits, annulation et transport gardent leur circuit de relais.
- Reprise après interruption : utiliser l'écriture locale déjà employée par le registre des exigences, avec point de reprise des seuls lots structurés valides dans `reprises/<projet>/`, lié par empreinte à la demande complète, sources, version des règles, budget et politique. Masquer les secrets reconnaissables de la même façon que les autres journaux ; jamais de corps de réponse rejetée dans le point de reprise. Sur demande identique, seules les parties manquantes sont réappelées ; demande ou source modifiée invalide la preuve, sans assimilation à une suppression. Rejet ou interruption de la synthèse conserve les notes ; une synthèse valide et complète enregistrée libère le point de reprise. D65 : un brouillon avec sources manquantes ne doit jamais être repris comme preuve inchangée. Les usages mesurés d'un rejet de schéma côté adaptateur sont attachés à cet appel, pas au précédent ; si le fournisseur ne communique aucun chiffre, la consommation reste inconnue, jamais zéro.
- Validation locale Linux/Python 3.12.16/pytest, imports IPC Windows en sentinelles, agents factices : 118 anciens essais réussis sur la base ; 13 nouveaux contre-exemples échouent avant correction et réussissent après ; 131 réussites sur les suites concernées (D65/D68, Ollama contexte, framing, cadrage adaptatif, sources, exigences, catalogue, schéma agent et reprise/relai). Gel de l’horloge, annulation sans brouillon, réouverture et réutilisation des seuls lots valides, modification d’une source ou demande, refus de plan incomplet, mesure du rejet distincte vérifiés. Aucune IA réelle ou dépense. Les deux tests de catalogue et le journal Windows restent à rejouer sur CI ; la qualification sémantique complète des synthèses valides et la comptabilisation des appels valides déjà réalisés avant une interruption définitive sans brouillon restent à vérifier. Pas d'intégration ni de validation Windows/MXC revendiquée sur ce nouveau lot.

## P0 — Compatibilité Windows native isolée (30 décembre 2026)
- Parent candidat G3/P0 publié : 31c9b63. Diagnostic des trois échecs Windows historiques [52565118585](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52565118585) et [52724061477](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52724061477). Le prototype NUL hérité [52564603484](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52564603484) a réussi les cinq sondes Python/pytest, mais n'a pas réparé Git/Node/npm en qualification élargie ; ne pas le reprendre en aveugle.
- Node : [libuv Windows](https://github.com/libuv/libuv/blob/v1.x/src/win/process-stdio.c#L194-L213) ouvre le dispositif natif NUL pour les flux standard ignorés. L'adaptation Node utilisait justement « ignore » pour l'entrée du processus enfant. Autorisation explicite de l'utilisateur : remplacer ces descripteurs ignorés par des fichiers privés exclusifs dans le dossier temporaire déjà prévu, entrée vide (EOF), sortie jetée et nettoyage à la fermeture, sans changer l'identité AppContainer, les règles de processus, les ACL, les droits réseau ou MXC. Régression portable avec simulation ciblée de refus NUL : échec sur 31c9b63, réussite après modification. Les essais de démo bénigne Node et npm sous Linux passent ; cela ne valide pas leurs exécutions dans l'AppContainer Windows. Le npm bénin passait aussi avant correction, donc sa cause Windows n'est pas démontrée.
- Git natif : [initialisation Git](https://github.com/git/git/blob/master/common-init.c#L53-L59) et [sanitize_stdfds](https://github.com/git/git/blob/master/setup.c) ouvrent /dev/null en accès lecture/écriture au démarrage ; [Git Windows](https://github.com/git/git/blob/master/compat/mingw.c#L816-L819) l'associe à NUL. Un handle Python hérité seul ne règle pas cet accès natif. Aucun élargissement de droits ni remplacement du binaire Git. Comparer à l'identique AppContainer Windows Server 2022/2025 puis MXC local, sans déclarer un échec ancien corrigé. Sonde git --version en cas d'échec, jalons Node et diagnostics npm --version/node --version uniquement sur erreur ; les assertions originales restent requises.
- Linux : 79 tests ciblés réussis, 30 tests Windows ignorés par leur condition de plateforme existante, aucun appel IA. La qualification des trois défauts et des barrières réelles reste obligatoire. La branche candidate publiée 31c9b63 et G3 restent inchangées.

- Validation réelle Windows Server 2022 [52842803171](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52842803171), commit 4635c71 : 28 réussites, 3 échecs, 0 ignoré ; couverture 31/31, temps global 253,2 s. Git --version échoue sur NUL avant lecture du dépôt ; Node --version réussit, `node --test` dépasse encore 60 s ; npm --version/run build/test ne trouve pas `node_modules/npm/bin/npm-cli.js` sous Program Files. Le contrôle des parois réelles et la régression portable NUL passent. Ne pas conclure à une correction des trois échecs.
- Autorisation utilisateur du 30/12 à 22 h 34 : adaptation à périmètre strict du chargement Node/npm et de leurs flux, aucune modification des droits ni du confinement. L'enceinte réemploie le miroir en lecture seule RX existant pour l'exécutable Node et npm embarqué, pas les autres programmes/paquets globaux ni des liens sortants. Cache distinct, lancement Node et scripts npm/npx du même miroir, refus explicite si une entrée nécessaire manque. Pas de changement MXC ni des ACL, pas de binaire téléchargé. Les trois régressions de construction échouent sur 4635c71 puis passent ; tests supplémentaires du périmètre du miroir et de la sélection indirecte du moteur. Une sonde de progression inscrite dans la copie jetable permet de lire la dernière étape Node même si son runner ne produit pas de sortie avant le délai. Sonde native NUL sans adaptation Python uniquement après échec Git. Les assertions fonctionnelles et les seuils restent identiques.
- Source amont : [libuv #5181](https://github.com/libuv/libuv/pull/5181) ajoute le préfixe local des canaux AppContainer à libuv 1.53 ; [Node #66374](https://github.com/nodejs/node/issues/66374) documente le gel des anciennes versions et [#66282](https://github.com/nodejs/node/pull/66282) est encore ouverte à la date de consultation. Le blocage exact du test Node n'est pas encore confirmé ; aucun remplacement spéculatif de Node/Git, aucun assouplissement de l'isolation. Comparer sous Windows Server 2025, puis MXC local, avec rapport complet des tests et barrières ; la compatibilité Server 2022 reste ouverte même si 2025 réussit.
- Tests Linux de ce lot : 37 réussites, 30 tests Windows ignorés pour plateforme (Node/npm, confinement, groupes et S4), 15,29 s ; six contrôles Node/npm portables réussis inclus. Une exploration MXC additionnelle retrouve huit échecs Codex identiques sur 4635c71 et la candidate sous Linux (pas de qualification MXC). Aucune dépense ni appel IA externe. Qualification réelle Windows/MXC et intégration encore à effectuer.

- Validation Windows Server 2025 [52845198702](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52845198702), commit 085e237 : 34 réussites, 2 échecs, 0 ignoré ; couverture 36/36, temps global 270,8 s. Le vrai `npm run build` puis `npm test` et le contrôle de lecture seule des dépendances passent ; les contrôles de confinement passent. Git `--version` échoue encore, et l'ouverture native de NUL en lecture/écriture par Python sans adaptation (`-I -S`) confirme le refus au niveau du processus confiné. Node v22.24.0, libuv 1.51.0 : le fichier de test n'est jamais chargé avant le délai de 60 s ; la cause précise du blocage du runner reste à confirmer. Ce passage et celui sous 2022 changent à la fois l'OS et le code ; le correctif npm est validé sous 2025, pas encore sous 2022.
- Qualification MXC approuvée le 30/12 à 22 h 47. [Microsoft, version 1.3.0](https://github.com/microsoft/mxc/blob/v1.3.0/docs/backends/process-container/os-version-support.md) exige Windows 11 (24H2 build 26100.9278 ou 25H2 build 26200.9278 au minimum, autres versions selon tableau) ; [confirmation du mainteneur](https://github.com/microsoft/mxc/issues/1543) : Windows Server 2025 non pris en charge, ancien repli expérimental supprimé. Les runners GitHub x64 standards sont Windows Server ([GitHub Docs](https://docs.github.com/fr/actions/reference/runners/github-hosted-runners)). Pas de qualification MXC crédible sur ces runners ; Windows 11 ARM est une autre architecture et ne qualifie pas le moteur x64 épinglé, aucun changement de binaire ou de SHA autorisé. Aucun contournement des protections ni mode audit. Le PC Windows 11 x64 de l'utilisateur reste la cible réelle.
- Protocole local sans appel IA, sans installation ni changement de configuration : sur une copie Git jetable de 085e237 (ne pas toucher au dépôt de travail, à G3 ni aux paramètres), vérifier build Windows, Python 3.12+ avec pytest/PySide6, Git et Node/npm disponibles, et vérifier que le moteur MXC 1.3.0 installé possède le SHA-256 exact de `src/security/mxc.py`. Utiliser un dossier test neuf hors AppData pour `AI_COORDINATOR_ENCEINTES` et `AI_COORDINATOR_MIRRORS`, préserver les valeurs d'origine dans le parent. Lancer uniquement le banc existant : `python qualification/suite.py <rapport-neuf> --mode mxc --jobs 1 --tests tests/test_enclosure.py tests/test_enclosure_node_compat.py tests/test_mxc.py`. Premier passage sans `--native-git` (même installation que l'usage nominal) ; aucune IA réelle, aucun changement des seuils. Vérifier `summary.json`, identifiants individuels et logs, trois tests fonctionnels Git/Node/npm, refus des accès hors enceinte/réseau et arrêt des descendants. Un test de sécurité ou de compatibilité ignoré à cause du moteur absent n'est jamais une preuve. Les deux tests de miroir Python propres à AppContainer sont désactivés sous MXC par leur condition existante ; tout autre saut doit être justifié. Si moteur absent, build incompatible ou PC indisponible : non exécuté, pas échec fonctionnel. Pas d'intégration avant preuves.

## Candidat de qualification G3/P0 — 30 décembre 2026
- Copie isolée : base developpement 505c861, P0 consolidé ffb5b6c et G3 50c7c77. Fusion sans conflit. Relèvement des échecs du [passage Windows 52724061477](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52724061477).
- 8 échecs reproduits puis corrigés (7 de confirmation/provenance des commandes personnelles, 1 reprise documentaire sensible). Réutilisation des changements ciblés de 7b7d37f/103b6ea : mise en file sous transaction SQLite, suppression de la recherche de prédécesseur dupliquée dans l'IHM, repli vers le niveau avancé avant tout appel à l'IA de cadrage si une source sensible est découverte. Scénarios de file avant démarrage et confirmation directe avec commande personnelle ajoutés. Pas de fusion aveugle de la branche historique ni de modification des protections.
- Couverture S4 CI : la référence implicite pytest.ini omettait les répertoires executor/tests et qualification (79 identifiants manquants sur la copie actuelle). Réutilisation du correctif 7b7d37f ; preuve collecte Linux : 1 747 identifiants dans la référence et les quatre groupes, zéro manquant, inattendu, doublon ou erreur de collecte. 19 essais unitaires des outils CI réussis.
- Interface : les positions 47 et 52 du dernier journal GUI sont compatibles avec les deux tests reproduits sous Linux (pas de rapport Windows à la fin du groupe). Préserver le lancement direct et restaurer la préparation modifiable accessible depuis les actions Projet ; mesurer les tests avant cadrage si aucune preuve valable n'existe, garder la commande personnelle, conserver le consentement avant recherche GitHub. Fermeture : annulation et attente du worker direct, sans détruire un QThread actif. 6 contrôles GUI réussis, dont 4 autour des actions directes/préparées. Le test historique de mesure réelle sur Windows reste à rejouer.
- Régression : Linux Python 3.12.16/pytest 9.2/PySide6 offscreen, HOME isolé et sentinelles d'import IPC Windows, sans simulation d'enceinte. 294 tests ciblés P0/G3 réussis ; 12 essais de correction/file/décision réussis (recoupement possible). Comparaison sur quatre suites : 210 réussis, 70 échecs, 2 erreurs, 7 ignorés avant ; 220 réussis, 62 échecs, 2 erreurs, 7 ignorés après. Comparaison exacte des identifiants : 8 échecs supprimés, aucun nouvel échec ni erreur, les 64 échecs/erreurs restants sont antérieurs sur cet environnement ; ne pas assimiler à une validation Windows ou à une suite verte.
- Trois échecs natifs Windows restent ouverts : Git natif ne peut ouvrir /dev/null, Node sans package.json dépasse le délai, npm build/test échouent sans diagnostic complet dans le rapport. 133c730 active une adaptation Python de NUL déjà présente dans le code courant : aucun doublon ajouté, aucune preuve qu'elle résout Git natif. Réutilisation de la restitution complète npm en test provenant de 851ae66 (aucune protection modifiée). Rejouer les trois essais Windows puis la suite GUI et les tests ciblés ci-dessus, sous les protections habituelles. Pas de réduction des seuils ni des tests. La couverture, le gain S4 réel, G3 et les IA locales restent à qualifier sur Windows/MXC avant toute intégration.
- Aucun appel IA externe, aucune action GitHub Actions déclenchée et aucune modification des branches distantes pendant ces essais.

## P0 — Corrections sur fix/p0-controle-independant, 30 décembre 2026
- Base vérifiée : developpement 505c861 ; reprise de P0 0d635f8, D66 dd8c396 et relais S4 d5cc3d9, sans modifier leurs branches ni G3. Les quatre contre-exemples du contrôle indépendant sont reproduits puis corrigés.
- D66 : niveau maximal préservé sur la filiation de cadrage ; confirmations simples dont « OK go » sans surclassement, exigences nouvelles sensibles conservées. Rejet explicite d'une filiation incohérente. Autocorrection : écriture atomique par fichier avec vérification des octets attendus, restauration des fichiers déjà promus en cas d'échec ou d'interruption coopérative ; ne pas assimiler cette garantie à une transaction multi-fichiers résistante à une coupure électrique.
- S4 : preuve individuelle complète issue de la collecte et des rapports JUnit existants en série et parallèle, états comparés par identifiant (dont skip, xfail, xpass et erreur). Échecs nommés issus de la preuve structurée, indépendants du texte affiché. Information XPASS complétée par le résumé pytest ; preuve non exploitable si noms manquants ou ambigus. Seule la restitution opt-in de groupes.py a été modifiée avec l'accord de l'utilisateur, pas le confinement ni ses protections.
- D68 : réponses rejetées par le cadrage (incluant champs invalides) comptées depuis le journal existant ; durée, jetons et coût lorsqu'ils sont fournis, valeurs inconnues explicites. Indicateur distinct des missions acceptées pour éviter le double comptage des réponses corrigées. Aucun corps conservé par le flux de réflexion ; suivi des incidents fournisseurs distinct.
- Contrôles Linux Python 3.12.16, pytest 9.2.0, PySide6 offscreen, sentinelles d'import des API IPC Windows (aucun IPC simulé, agents de tests factices) : 290 tests ciblés réussis en 24,01 s ; 2 tests de consommation GUI réussis ; les 4 tests du contrôle indépendant réussis séparément (recoupement, ne pas additionner). Aucune validation Windows/MXC, qualification G3 ou mesure de gain réel. Intégration uniquement après qualification requise ; aucun lancement Actions ni appel IA externe.

## P0 — Suite sur fix/p0-autocorrection, 30 décembre 2026
- Preuves et corrections locales. Refus des blocs ambigus ou tronqués, vérification du lot avant écriture, restauration des fichiers déjà écrits en cas d'erreur si leur contenu reste celui proposé.
- S4. Le seuil de cinq minutes inclut désormais l'ouverture et la fermeture de l'enceinte par passage. Les mesures de commande restent disponibles. Un rapport incomplet ou des divergences de comptes ou d'échecs nommés sur défauts semés interdisent de conclure à fiabilité intacte. Reste à comparer tous les identifiants et états individuels, puis mesurer sur Windows/MXC.
- D65. Tests existants de filiation et de cycles réussis, reprise documentaire réelle à qualifier. D68. Réponses rejetées tracées depuis reflect avec motif, taille, limite et mesures disponibles, sans conserver le corps. Comptabilisation globale des appels refusés à vérifier. D66. Rendu et usage réel à vérifier séparément.
- Linux isolé, imports IPC Windows neutralisés, agents simulés, 126 tests réussis (test_p0_autocorrection, test_audit_runner, test_correction_memory, test_episode_candidates, test_ollama_context, qualification/test_comparer, qualification/test_suite, test_framing, test_d65_d68). Aucune validation Windows, qualification G3 ou intégration revendiquée.

## P0 — Autocorrection en isolation, 30 décembre 2026
Restauration à l’octet après preuve refusée ou interrompue, abandon si le contenu a changé, suppression JSON uniquement sur remplacement vide explicite. Tests locaux Linux hors ligne, imports IPC Windows simulés, sans qualification Windows/MXC. 63 tests réussis (test_p0_autocorrection, test_audit_runner, test_correction_memory, test_episode_candidates, test_ollama_context), dont 12 nouveaux. Aucune modification de G3.

## Restauration après rangement — 29 décembre 2026
Périmètre : `developpement` à partir de `6afe96dc`, sans modification de `main`.

- Comparaison intégrale des arbres Git : `93d3efa6` (272 fichiers) → `6afe96dc` (280) ; 191 fichiers inchangés au même chemin, 76 déplacements au contenu identique, 5 fichiers modifiés et 8 ajouts. Aucun fichier de la base sans correspondant.
- Correction des chemins/imports, lancement, installateur/PyInstaller, ressources, tests et qualification. Récupération des corrections de rapport S4 de la PR #4 fermée non fusionnée (`23004a19`), adaptées à la nouvelle structure : états individuels, identifiants complets, sous-tests et refus des relances ciblées non justifiées.
- Collecte locale sur Linux isolé (Python 3.12, PySide6, pytest ; sentinelle d'import pour les deux API de canaux nommés Windows, aucun canal simulé ni appel IA) : 1 639 identifiants uniques, 55 fichiers, 0 erreur, 0 doublon ; plan CI = périmètre collecté. 71 tests ciblés réussis (5 désélectionnés), autre passage 69 réussis et 1 ignoré ; 18 essais unitaires CI réussis. Les deux passages ciblés se recoupent, ne pas les additionner. Ce n'est pas une validation Windows/MXC.
- CI Windows : lancement source sans données utilisateur, tests S4 des outils avant planification et collecte/répartition exacte sur quatre runners. Validation Windows de cette correction à constater sur GitHub Actions ; fabrication de l'installateur avec MXC installé et essai réel à confirmer.
- Premier passage GitHub Actions (`4c5e5c0`, [preuve](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52574646151)) : collecte Windows, lancement source et plan réussis ; GUI 140/143, isolé 162 réussis/12 ignorés/14 échecs, shard-1 567 réussis/5 échecs. Le passage restant n'était pas terminé lors de ce relevé. Les erreurs d'encodage BOM, de chemin court Windows, d'identification d'une variable GitHub non secrète, de capacité CPU du fixture Ollama et de chemin d'import du test MXC sont traitées, avec les points d'entrée directs des outils. Le processus NVIDIA est lancé sans fenêtre sur Windows. Les erreurs AppContainer (accès à `nul`, WinError 5, délais) restent à établir ; aucun confinement ni test de sécurité désactivé. Image CI Windows Server 2022 choisie pour comparaison, Windows 2025 sélectionnable manuellement, caches séparés.
- Deuxième contrôle local ciblé : 108 réussis, 2 ignorés ; collecte 1 640 tests ; 18 essais CI réussis. Les preuves Windows de la nouvelle correction sont à relever sur le nouveau passage, sans présumer du résultat.
- Références historiques : les branches distantes sont désormais seulement `main` et `developpement`. PR #2 non fusionnée, pointe `7d610dd93755a25e28313104f3d947117ed54a6a` toujours lisible via GitHub ; ne pas intégrer hors périmètre. Aucun `refs/archive/` n'est visible côté distant ; les sauvegardes locales mentionnées ci-dessous et les pointes des autres anciennes branches ne sont pas vérifiables ici. Ne pas conclure à l'absence de perte de travaux locaux/non publiés sans vérifier ces archives.

## Correction Ollama réelle sous MXC — 29 décembre 2026
La branche `lot/qualification-ia-locale` est synchronisée avec `developpement` au commit `e9dfe7e`.

- Ajout d’un routage Ollama borné dans MXC vers `ollama.local:443`, routé uniquement vers `127.0.0.1:11434`; aucun accès réseau général ni écriture directe du modèle.
- Ajout de la découverte native des modèles, du contexte local borné à 8 000 caractères et de 3 fichiers, du contexte num_ctx adapté à la mémoire, de `think=false`, des compteurs de tokens et du modèle réel répondu.
- GPT/Claude/Codex ne sont pas utilisés pour cette qualification.
- Essais réels sous MXC sur RTX 4060 Laptop 8 Go, i9-13980HX, 16 Go RAM : lecture `qwen3.5:9b` validée en 3,479 s; développement `qwen2.5-coder:7b` validé en 8,522 s; correction `qwen2.5-coder:7b` validée en 1,451 s; contrôle `qwen3.5:9b` validé en 11,137 s. Coût 0 pour chaque appel, contexte num_ctx 4096.
- `qwen3.5:4b` n’a pas identifié le défaut du premier fixture réel; il n’est pas qualifié pour la lecture sur cette preuve.
- La mémoire Ollama finale charge `qwen3.5:9b` à 5 571 933 632 octets environ 7 467 Mo GPU; les mesures sont locales et ne constituent pas une qualification générale des capacités.
- Résultat local détaillé : `.local/qualification-ollama-20261229.json` (non suivi). Tests ciblés attendus après ajout des preuves.
## Consolidation finale du dépôt — 29 décembre 2026
État vérifié depuis `developpement` au commit `6fc670e`, dans une worktree isolée `consolidation/final-20261229`.
Références locales, distantes et worktrees sauvegardés sous `refs/archive/pre-consolidation-20261229-final/`.

- Acquis déjà intégrés : `feature/universal-ia-antigravity`, `perf/tests-rc17`, `lot/d66-ergonomie-restante` et la livraison documentaire du lot rc8.
- Acquis non intégrés conservés actifs : `feature/r123-consolidation`, `feature/r2-source-sections`, `lot/m4-mise-a-jour-autonome`, `lot/qualification-ia-locale`, la consolidation documentaire, l'excellence post-V1 et les essais de performance.
- `feature/local-agent-bridge` est une option documentaire unique mais redondante avec l'architecture actuelle ; elle reste conservée et non intégrée sans arbitrage.
- Les branches R123/R2 sont des PR/branches actives dont les diffs globaux reviennent à une base historique divergent; aucun cherry-pick massif ni écrasement n'a été effectué.
- Aucune simplification globale n'a été appliquée : la lecture et les mesures ne montrent pas de bénéfice démontré suffisant pour déplacer les modules encore utilisés; les modifications non commitées concurrentes restent intactes.

Validation ciblée sur `developpement` : 89 tests réussis en 25,35 s pour le cadrage adaptatif, les exigences, les sources et la réflexion. `py_compile` des modules concernés et `git diff --check` ont réussi. La suite complète a été tentée mais est bloquée par l’absence de `PySide6` dans l’environnement disponible et par un premier conflit de collecte de deux modules `test_ressources`; aucun environnement ni paquet n’a été installé. Aucun appel IA, fournisseur réel ou dépense n’a été engagé.

## Audit de simplification — branche `feature/universal-ia-antigravity`
Premier lot local : l'écran Agents IA lisait deux fois les mêmes observations par agent pour afficher les modèles puis leur preuve. Le snapshot est désormais partagé ; le test mesure une réduction de 2 à 1 lecture par agent, sans changement de statut ni de preuve. Mesure locale avec agent factice : médiane de la page chaude 1,046 ms avant / 0,870 ms après (un échantillon court, non généralisable). Aucun appel IA, dépense ou changement d'arbitrage. Le paragraphe sur les timeouts dans `docs/COORDINATION.md` est aligné sur le comportement existant et couvert en reprise simulée. Audit général non exhaustif : toute autre simplification exige un bénéfice démontré.

## Finalisation opérationnelle — ressources universelles
Qualification réelle OpenCode sous MXC le 29 décembre : lecture, cadrage, écriture, correction et contrôle validés sur fixture borné; coût transmis comme `0.0` pour chaque étape. Durées locales : 13,76 s; 12,65 s; 10,24 s; 6,06 s; 8,18 s. 117 tests cibles réussis dans le même passage. Ollama est installé mais arrêté; Antigravity est trouvé avec le quota gratuit épuisé jusqu'au 04/01/2027; OpenCode est absent du PATH mais trouvé via son exécutable Desktop, et sa découverte JSON est active.

Corrections : coût de qualification remonté du détail réel au contrat par nature; passerelle vérifie refus payant, risque inconnu, plafond explicite et coût transmis; plusieurs modèles sont enregistrés séparément et activés explicitement dans les paramètres du pool; la mission complète simulée sans Claude/Codex est testée. Aucun rattachement automatique implicite ou dépense. Mission réelle sans Claude/Codex toujours à faire avec un objectif réel.

## Qualification opérationnelle des ressources IA — branche `feature/universal-ia-antigravity`
La pointe publiée de `developpement` a été intégrée sans conflit; les critères Q-A à Q-I sont ceux de `docs/ROADMAP.md`. Dans le périmètre autorisé, l'inventaire OpenCode des agents/permissions déclarées et la qualification séparée par nature de tâche sont préparés et testés avec des fournisseurs factices. Le retour d'une offre OpenCode est réessayé par le mécanisme d'état existant; aucun arbitrage S2 ni code de passerelle n'a été modifié.

Reste non prouvé : compatibilité avec une installation OpenCode réelle, qualification réelle sous MXC, emploi automatique des agents découverts et mission complète sans Claude/Codex. Aucun appel d'inférence ni coût n'a été engagé. La sélection des ressources découvertes attend le lot d'intégration autorisé; les simulations ne comptent pas comme qualification.

## Prochains travaux : plan de compréhension et de coordination, 23 décembre 2026
[Plan en neuf lots](docs/PLAN_COORDINATION.md) : **référence courante de l'avancement et des preuves par lot**. Le constat suivant est historique (avant démarrage du plan), et non un état actuel. Référentiel indépendant de FICSIT AI établi au commit `efe570b` : 106 éléments, citations vérifiées. La reprise faite par Claude avant R1 à R4 retrouve 9 chantiers sur 20 : cibles R6 non atteintes. Trois défauts reproduits dans la reprise et le classement des pannes (A1 à A3), à corriger au lot 1. FICSIT AI n'a été que lu ; aucun appel à une IA depuis l'application.

### Nuit du 24 décembre 2026
Lots 1 à 6 terminés, lot 8 partiel, lot 9 préparé. Résultats, mesures et limites : [PLAN_COORDINATION](docs/PLAN_COORDINATION.md). FICSIT AI, `main` et la demande de fusion n° 1 inchangés.

Décisions prises depuis : modèle gratuit remplacé dans OpenCode ; cadrage et contrôle gardés malgré l'écart de durée, à accepter ou non à la clôture. Essais restants : [programme regroupé](docs/VALIDATION_V1.md#essais-de-lutilisateur-pour-la-v1).

## Fiabilité du cadrage et du basculement, 23 décembre 2026
Erreurs fournisseur distinguées (quota, limite de sortie, indisponibilité, authentification, panne temporaire et timeout), délais `Retry-After`/reset préservés, attentes répétées évitées et sélection limitée aux agents autorisés et compétents. Le cadrage bascule sans perdre le snapshot ni le contexte ; l'orchestration conserve ses checkpoints, suspend avec diagnostic lorsqu'aucun remplaçant n'est disponible et garde les protections de reprise sans dépense payante. Un changement utilisateur d'autorisation ou de coordinateur invalide le cache de disponibilité correspondant. Voir [COORDINATION.md](docs/COORDINATION.md).

Suite ciblée Windows/Python 3.12.13, agents factices : 117 réussis en 127,13 s. Le test GUI a aussi révélé qu'un sélecteur incorrect pouvait renvoyer le même coordinateur après échec ; `_call` arrête maintenant ce doublon, et `test_echec_conserve_la_demande` vérifie un unique appel et la conservation de la demande.

Après fusion sans conflit des derniers commits disponibles de `developpement` (`06d62e7`, `f360e7e`, `a626109`), suite complète Windows/Python 3.12.13, PySide6 6.12.1, pytest 9.2.0 : 390 réussis, 1 ignoré, 9 sous-tests réussis en 280,20 s. `py_compile` et `git diff --check` réussis. Les essais utilisent des fournisseurs factices : aucun appel d'inférence ni coût supplémentaire ; intégration aux fournisseurs réels et qualité IA non validées. Mesures locales : cadrage stub 1,478/1,409/1,401 s (médiane 1,409 s) ; dispatch de repli sur 101 sélections 0,113 ms médian, 0,151 ms au 95e percentile. Aucun changement de FICSIT AI.

## Exploitation universelle des ressources IA, reprise du 29 décembre 2026
La branche `feature/qualify-antigravity` et ses acquis publiés ont été fusionnés sans conflit dans une branche isolée dérivée du rc5 de `developpement`. Acquis confirmés : inventaire 46 accès/39 fournisseurs/46 agents/13 modèles, passerelle OpenAI-compatible pure stdlib, déduplication des modèles, limites locale/gratuite/HTTPS, registre des capacités et des quotas partagés, pont préparé pour `AgentPool`, relevé des modèles proposés.

Développements indépendants ajoutés sur cette branche : échéances `Retry-After` et reset conservées par la passerelle ; nouveaux modèles distingués des offres déjà connues ; quota partagé propagé aux accès du même groupe avant tout nouveau sondage ; pont raccordable explicitement à un `AgentPool` uniquement pour les modèles locaux, gratuits vérifiés ou explicitement plafonnés ; erreurs passerelle convertibles en erreurs typées pour le basculement.

Validation locale ciblée : 32 tests réussis sur les référentiels, passerelles, pont, quotas et cache. Aucun appel IA réel, aucune clé ni dépense supplémentaire. Restent non démontrés : qualification réelle MXC Windows d'Antigravity/OpenCode/Ollama, mission complète sans Claude/Codex, délégation MCP/A2A reliée à la planification, sondage périodique des passerelles, compteur cumulé des futurs crédits explicitement plafonnés.

Lot 1 : persistance projets/missions, transitions atomiques et récupération explicite implémentées. Six tests présents ; exécution à vérifier, aucun résultat attesté pour ce lot. Restent migrations, journal des transitions, validation Python 3.12/Windows et orchestration de l'arrêt des workers. Lots 2–7 à faire. Aucun agent connecté.

Cadrage intelligent : protocole documenté et obligatoire dans AGENTS.md ; automatisation, tests et validation réelle à faire. Voir docs/PROTOCOLE_CADRAGE.md.

Lot 1 — mise à jour : migration SQLite v0→v1, journal atomique création/transitions/reprise et confirmation explicite workers_stopped=True implémentés. Dix tests présents, non exécutés lors de cette livraison. Validation Windows/Python 3.12 et arrêt réel des workers restent ouverts ; aucun worker connecté. La confirmation est déclarative, pas une preuve d'arrêt. Commits 2b91d56 et 1705b5a.

Validation utilisateur du 23/12/2026 : Windows, environnement Python 3.14, pytest 9.2.0, 10 passed in 0.32s. SHA local non communiqué. Socle testé ; Python 3.12 et arrêt réel des workers restent à valider. L'arrêt des workers sera traité avec les adaptateurs réels.

Lot 2.1 : migration v2 et stockage des brouillons de cadrage isolés par projet, champs structurés et validation de forme. Aucune mission créée par le cadrage. Quatorze tests présents, exécution à confirmer. Les listes textuelles constituent un premier contrat de stockage, pas une analyse IA ni une traçabilité fine des exigences. Lots 2.2 (analyse et sources) et 2.3 (validation et délégation) restent à faire.

Validation lot 2.1 : utilisateur, Windows/Python 3.14, commit 816f7c0, 14 passed in 0.22s. Stockage et migration validés sur cet environnement ; analyse IA et délégation non implémentées.

Lot 2.2 partiel : framing.py orchestre un appel fournisseur injecté, budget caractères entrée/sortie, références contrôlées, sources manquantes conservées, aucune relance automatique ni mission. Sept tests supplémentaires (21 au total), non exécutés. Collecte réelle des sources, adaptateur IA réel, délai d'exécution et validation sémantique restent ouverts ; les limites caractères ne garantissent pas un quota tokens. Aucun accès automatique au dépôt cible.

Validation utilisateur lot 2.2 partiel : Windows/Python 3.14, commit b42d7fe, 21 passed in 0.31s. Contrat et garde-fous testés avec fournisseurs simulés ; collecte réelle et analyse sémantique réelle non validées.

Lot 2.2 collecte : framing_sources.py lit les objets Git du HEAD local figé, références SHA:chemin, budget borné et absences explicites. Aucun fetch, changement de branche ou exécution de code projet. Sélection des chemins par appelant, vérification de l'alignement distant et pertinence sémantique encore nécessaires. Six tests supplémentaires (27 au total), non exécutés. Adaptateur IA réel à traiter séparément.

Validation utilisateur : commit c556cfc, Windows/Python 3.14, 27 passed in 1.44s. Collecteur Git testé sur dépôt temporaire ; actualité distante, sélection sémantique et fournisseur réel restent ouverts.

Lot 2.2 adaptateur IA : ai_provider.py implémente le contrat provider (HTTP OpenAI-compatible, stdlib seule, Ollama local gratuit par défaut ; URL, modèle et clé par variables d'environnement uniquement). Une requête bornée sans relance, délai 1–300 s, plafonds entrée/sortie, erreurs fournisseur sans secret, sortie JSON objet contrôlée, aucune mission créée. 19 tests ajoutés (46 au total) : Windows/Python 3.14, 46 passed in 4.37s. Essai IA réel local réussi le 23/12/2026 avec qwen3:1.7b (34 s, JSON valide). Limites : pas de streaming ni de relance, plafonds demandés mais pas un quota mesuré, essai hors mission réelle et interface distante non validée.

Validation utilisateur Windows : 49 passed in 2.06s après pull à jour. Lot 2.3 : décisions immuables et conversion explicite idempotente en missions pending, migration v3 testée. Audit ai_provider.py : paramètres directs à borner, délai HTTP non global, transport distant HTTP avec clé à interdire. Filiation des corrections et essai de cadrage complet restent ouverts. Le SHA local exact n'a pas été communiqué.

Chantier transversal de maintenance intelligente et auto-amélioration contrôlée : voir docs/MAINTENANCE_INTELLIGENTE.md. Cadrage documenté, implémentation à planifier après catalogue/veille et prérequis d'isolation et de validation. Les phases existantes restent inchangées.

Durcissement adaptateur : paramètres directs bornés, HTTP limité à loopback, HTTPS distant obligatoire, query/fragment et redirections refusés, proxy automatique désactivé. 13 cas supplémentaires, 62 tests attendus non exécutés. Le délai reste un timeout d'opération socket, pas une échéance globale ; prévoir isolation et arrêt effectif avec lifecycle workers avant usage autonome. Filiation et essai de bout en bout restent ouverts.

Validation utilisateur Windows : commit e6d9bc4, 62 passed in 2.78s. Durcissement fournisseur testé sans régression détectée. Échéance absolue et arrêt effectif restent ouverts, ainsi que filiation des corrections et essai réel de cadrage complet.

Lot 2.3 : migration v4, filiation linéaire des brouillons corrigés, décisions consultables, isolation projet et refus de révision multiple directe. Validation utilisateur Windows : commit 3db1086, 65 passed in 2.16s. Essai réel de bout en bout avec Ollama et raccordement du parcours de correction au fournisseur restent à valider. Échéance absolue et arrêt effectif des agents restent ouverts avant autonomie.

Lot 3 catalogue : catalogue.py ajoute un stockage SQLite complémentaire (catalogue.db, migration v1) sans toucher coordinator.py ni dupliquer les données métier (références project_id seules). CRUD, déduplication par URL canonique, association projets, évaluations par six critères avec moyenne indicative non pondérée, statuts avec justification obligatoire pour valider/rejeter, import des candidats documentés de VEILLE_OUTILS.md sans caractéristique inventée. Aucune collecte Internet, aucun téléchargement. 18 tests ajoutés (83 au total) : Windows/Python 3.14, 83 passed in 5.40s. Limites : pas de collecte automatique (lot 4), pas de rapport différentiel, pas d'interface graphique.

Lot 3 durcissement : catalogue.py exige une justification à toute création ou modification vers valide/rejete et refuse son effacement tant que ce statut dure ; les notes NULL comptent comme critères manquants ; la déduplication est atomique (BEGIN IMMEDIATE, reprise sur conflit) et éprouvée par un test concurrent ; verificateur_projets(store) contrôle les références projet en lecture seule via la base du Store, sans modifier coordinator.py ni dupliquer ses données. 3 tests ajoutés (86 au total) : Windows/Python 3.14, 86 passed in 4.41s.

Validation utilisateur Windows du lot 3 durci : 86 passed in 2.24s, commit de livraison annoncé 3009c32 (HEAD local non affiché). Lot 3 prêt pour intégration ; activer systématiquement le vérificateur de projets à l'intégration. Collecte et rapport différentiel restent au lot 4.

Lot 4 veille : veille.py interroge l'API REST GitHub officielle (stdlib, jeton facultatif GITHUB_TOKEN jamais journalisé) pour les métadonnées, la dernière release et les avis de sécurité, avec cache ETag, budget de requêtes, arrêt sur quota épuisé, découverte bornée par catégories et rapport différentiel enregistré. catalogue.py passe en migration v2 additive (cache, journal des changements, collectes) sans toucher coordinator.py. Collecte réelle de 3 requêtes sur Ollama réussie le 23/12/2026 (quota restant 57, 1,02 s). 13 tests ajoutés (101 au total) : Windows/Python 3.14, 101 passed in 4.98s. Limites : pas d'exécution hebdomadaire planifiée ni d'interface, découverte non validée en réel, alertes limitées aux avis publiés par le dépôt, compatibilité Windows et coûts non déductibles de l'API.

Lot 4 vérification Windows : le rapport 87 passed / 1 failed (user_version attendu 1) correspond à un état antérieur au lot 4 (88 tests) ; sur developpement le schéma attendu est 2. La migration v1→v2 est rejouée sur une vraie base v1 (schéma d'origine, outil, lien projet, évaluation) : données conservées et user_version=2. 101 passed in 5.03s.


## Validation du 23 décembre 2026
- Cadrage : 107 tests réussis sous Windows au commit 6370941 ; essai Ollama qwen3.5:4b réel, amélioration de la prise en compte de l'existant, qualité sémantique encore à consolider. Aucun lot vide ne crée de mission.
- Exécuteur local V2.5.2 intégré sous executor/ au commit 0507d44. Validation utilisateur Windows : 37 passed, 1 skipped (privilège symlink absent ; jonction NTFS testée), 71.73 s. Non-régression globale : 144 passed, 1 skipped, 64.34 s. V2.5.1 : essai réel passed puis skipped_already_tested sur 6370941. V2.5.2 : essai opérationnel final encore requis. Voir executor/docs/EXECUTOR_LOCAL_WINDOWS.md.
- Configuration personnelle et rapports hors dépôt. Exécuteur lancé depuis une installation séparée du dépôt cible ; pas de sandbox, code testé exécuté avec les droits utilisateur. Surveillance continue non activée ; autorisation explicite et audit de sécurité requis. Python 3.12, découverte réelle et pilote FICSIT AI en lecture seule restent à valider.

Audit orchestration (branche audit/orchestration) : verrou inter-processus Windows/POSIX (msvcrt/flock sur fichier annexe, libéré par l'OS après interruption ou arrêt brutal) autour de run_audit ; journal d'erreurs enrichi de l'étape (analyse/enregistrement) et d'un diagnostic borné à 300 caractères, secrets masqués, sans prompt ni réponse IA. Tests ajoutés : exclusivité, libération après exception et après kill, refus d'un checkpoint verrouillé, migration du journal, assainissement. Suite complète : 184 réussis, 1 ignoré, 9 sous-tests en 118,81 s.
Interface projet (branche feature/gui-project-discovery) : sélection d'un dossier, découverte en lecture seule (Git, README, étiquettes, TOML présents), présentation avant enregistrement ; suppression de l'obligation de TOML manuel et du champ responsable ; compatibilité des anciens registres conservée. Tests GUI : 20 réussis, 2 ignorés (PySide6 absent du venv partagé). Aucune validation en jeu. Correction Windows : statut « Découverte seule » sans TOML, branche Git persistée et affichée, colonne Statut non tronquée ; 22 tests GUI réussis, 3 ignorés (Qt absent du venv partagé).
Correction Windows 23/12/2026 : `pyproject.toml` n'est plus jamais pris pour la configuration de l'exécuteur ; les anciens enregistrements pointant vers un TOML sans clé de l'exécuteur affichent « Découverte seule » sans perdre le chemin. GUI : 25 réussis, 3 ignorés (Qt absent du venv partagé).
Accueil 23/12/2026 : dossier du projet affiché à la place du chemin TOML ; vérifications du projet comptées séparément de celles qui exigent un exécuteur configuré. GUI : 26 réussis, 3 ignorés (Qt absent du venv partagé).

Interface Cadrage (branche feature/gui-scoping-integration) : ScopingView raccordée au projet actif, au brouillon, à framing_sources et à framing.analyze avec ai_provider dans un fil séparé ; affichage objectif/exigences/risques/questions/sources/critères, décision explicite et missions créées seulement après approbation. Le registre GUI ne garde qu'un coordination_id vers le Store. 8 tests ajoutés (34 GUI réussis, 3 ignorés sans Qt). Limites : fournisseur IA à configurer, sources Git obligatoires, interface Qt non exécutée ici.

## Finalisation opérationnelle, 23 décembre 2026
Livré sur `developpement`, non publié : agents réels (`agents.py`), réflexion (`reflection.py`), chaîne automatique (`orchestrator.py`), écrans Cadrage, Missions et Agents, lanceur et installeur. Voir docs/COORDINATION.md et docs/CONNEXIONS_AGENTS.md.

Corrigé : fermeture de l'application pendant le Cadrage. Les retours de calcul s'exécutaient dans le fil secondaire ; `TaskRunner` les rend dans le fil de l'interface (test de régression).

Tests, Windows, Python 3.12.10, PySide6 6.12.1 : 236 réussis (moteurs et interface) et 9 sous-tests ; exécuteur 37 réussis, 1 ignoré. Total 273 réussis, 1 ignoré.

Essai réel de bout en bout, moteur seul, SubQ gratuit, projet jetable « liste de courses » de 3 fichiers :
- demande : « quand j'ajoute deux fois la même chose ça fait des doublons c'est pénible, et j'aimerais pouvoir enlever un truc quand je l'ai acheté » ;
- cadrage en 79 s avec 2 questions, une réponse, plan en 124 s, deux lots en 24 s et 31 s, tests réussis, contrôle en 87 s, livraison ; mission de 4,5 min, coût annoncé 0 ;
- vérifié ensuite à la main sur la branche livrée : comportement conforme, 15 tests réussis, projet d'origine inchangé.

Non démontré :
(État avant la validation avec Claude, voir la section suivante.)
- aucune réponse d'IA obtenue de Claude (non connecté) ni de Codex (quota épuisé jusqu'au 26/12 à 23 h 39) ;
- contrôle réellement indépendant : l'essai n'avait qu'un agent, le rapport le signale ;
- correction automatique, parallélisme et repli entre agents : testés avec des agents simulés, pas encore observés avec une vraie IA ;
- parcours dans l'interface avec une vraie IA : l'interface a été testée avec des agents simulés ;
- `installer.ps1` : syntaxe vérifiée, non exécuté ;
- pilote FICSIT AI : non commencé, accord explicite requis. Gain de temps réel à mesurer à cette occasion.

Inventaire pour nettoyage (réalisé depuis, voir « Préparation du premier essai utilisateur ») : worktrees `-Catalog`, `-GUI-Integration`, `-gui-project-discovery`, `-gui-scoping` intégrés et propres ; `-audit-orchestration` a trois commits non fusionnés mais son moteur (`audit_checkpoint.py`, `audit_runner.py` et leurs tests) est identique ; `-local-agent-bridge` contient un document non intégré. `AI-Coordinator-Executor-V2.5.2` et `-GUI-V03` : sources identiques au dépôt. `AI-Coordinator-GUI\.venv` reste nécessaire tant que `installer.ps1` n'a pas été exécuté.

## Validation réelle avec Claude dans l'interface Windows, 23 décembre 2026
Application ouverte par `Lancer AI Coordinator.cmd`, pilotée à la souris et au clavier dans sa vraie fenêtre. Données de test séparées, projet jetable « bibliothèque » (3 fichiers, 2 tests). Claude Pro, Opus. FICSIT AI non ouvert.

| Vérifié | Preuve observée |
|---|---|
| Aucune facturation | `isUsingOverage: false` sur les appels examinés, crédits désactivés sur le compte, 0,00 € affiché |
| Demande libre | 63 s ; une question utile, confirmation bloquée tant qu'elle est ouverte |
| Reformulation | 90 s ; prend en compte 28 jours au lieu des 21 de la notice, et le signale |
| Approfondissement | 124 s ; trois oublis réels trouvés et intégrés |
| Mission 1 | plan 102 s, lots 68 s et 62 s, tests, contrôle 47 s, livraison ; 4,7 min actives |
| Suspension, fermeture, reprise | aucun processus restant, projet intact, reprise après réouverture |
| Intégration | avance rapide de `main` après confirmation |
| Mission 2 avec échec provoqué | contrôle externe inconnu de Claude en échec, correction en 22 s, tests puis contrôle réussis |
| Blocages | mauvaise commande de test, aucune IA disponible, avis indépendant impossible : raison claire, aucun appel |

Résultats livrés essayés à la main, cas limites compris : conformes (36 puis 56 tests réussis dans le projet jetable).

Quota : la fenêtre de 5 h est passée de 41 % à 64 % pour les quatre cadrages, les deux missions, les essais d'isolation et la session de développement elle-même ; la part exacte de l'application n'est pas isolée.

Défauts trouvés par cet essai et corrigés : `pytest` proposé à un projet `unittest` ; tests mesurés après le plan ; commande de test non modifiable ; titre de mission trop long ; échec affiché « Terminé » ; contrôle dit « indépendant » à tort ; état périmé dans la liste ; agent désactivé mal expliqué ; choix du coordinateur tronqué ; boutons en anglais ; quota perdu au redémarrage. L'affichage « Échec constaté » et le quota conservé sont couverts par des tests automatiques, pas encore observés dans la fenêtre réelle.

Tests : 281 réussis, 1 ignoré, 9 sous-tests (Windows, Python 3.12.10).

Reste non démontré : Codex (quota épuisé jusqu'au 26/12 à 23 h 39), contrôle et avis réellement indépendants, repli entre deux IA et parallélisme avec de vraies IA, épuisement réel du quota Claude, `installer.ps1`, estimation du temps restant (pas assez de mesures), pilote FICSIT AI et gain de temps.

## Préparation du premier essai utilisateur sur FICSIT AI, 23 décembre 2026
FICSIT AI n'a pas été modifié : lecture seule et mesures sur une copie jetable.

Défauts trouvés et corrigés avant l'essai :
- les contrôles pouvaient vérifier l'ancien code : l'environnement Python de FICSIT AI pointe vers le dossier d'origine. La copie passe désormais en premier ; le test de régression échoue sans la correction ;
- la commande de tests proposée échouait : deux fichiers nommés `test_terrain.py`. Ils sont maintenant lancés séparément ;
- le cadrage ne voyait que les fichiers suivis par Git. Il reçoit un inventaire en lecture seule des branches, copies de travail et fichiers locaux (noms et tailles, jamais le contenu). Une mission ne supprime rien de local : ces actions restent des recommandations.

Exception de test enregistrée pour FICSIT AI, visible avant confirmation : `test_register_tells_the_mod_where_the_gateway_is` exige un dossier `.venv` absent d'une copie. Il réussit dans le dossier d'origine. Mesure par le moteur de l'application, sur une copie : toutes les commandes réussissent en 7 min environ, jeu ouvert. Elles sont lancées avant la mission et après chaque série de changements.

Tests d'AI Coordinator : 284 réussis, 1 ignoré, 9 sous-tests. Lancement réel : fenêtre ouverte en 3,4 s, projet et brouillon retrouvés. Claude connecté par abonnement, crédits supplémentaires désactivés, aucune clé API définie.

Nettoyage : six worktrees propres et publiés retirés, toutes les branches conservées. `AI-Coordinator-GUI-V02`, `-GUI-V03` et `-Executor-V2.5.2` archivés dans `%USERPROFILE%\.ai-coordinator\archives` (contenu relu à l'identique), puis mis à la corbeille. Conservés : `AI-Coordinator-GUI` (son `.venv` lance l'application), le worktree de Kilo, `%USERPROFILE%\.ai-coordinator`. Non intégrés mais publiés : `audit/orchestration` (3 commits), `feature/local-agent-bridge` (1 document).

Audit de cinq orchestrateurs : [docs/AUDIT_ORCHESTRATEURS.md](docs/AUDIT_ORCHESTRATEURS.md). Aucun code repris. Limite confirmée chez nous : avec une seule IA, une panne passagère suspend la mission ; la reprise est manuelle.

## Finalisation des huit lots, 23 décembre 2026
Matrice complète des exigences, preuves et blocages : [docs/VALIDATION_V1.md](docs/VALIDATION_V1.md).

Livré : espace projet et catalogue contraignant, fondations méthodologiques ([docs/METHODE.md](docs/METHODE.md)), historique privé pour les projets sans Git, recette de fabrication Windows et trois propositions de logo.

| Essai réel | Résultat |
|---|---|
| Mission sur un projet jetable Git, Claude | Demande à livraison en 2 min ; Ruff, refusé au catalogue, absent du résultat ; `requirements.txt` et projet intacts ; 0 € |
| Dossier vide sans Git, Codex choisi mais épuisé | Claude prend le relais ; référentiel de huit éléments ; SubQ écrit, Claude contrôle, avis réellement indépendant ; dossier inchangé jusqu'à l'intégration ; 0 € |
| Seconde demande sur ce même projet | Exigence existante modifiée, étapes à la suite ; deux modules écrits en même temps par Claude ; livré et contrôlé en 4 min ; fichier ajouté à la main conservé ; 3 étapes sur 4 prouvées ; 0 € |
| Dossier utilisateur sans Git, 924 fichiers | Historique créé dans un espace d'essai en 7 s, contenus du dossier identiques |
| Cadrage de la demande FICSIT AI de l'utilisateur | 3 min, projet inchangé, une question à trancher ; cadrage visible dans l'application |
| Audit de clôture d'AI Coordinator par sa propre action « Auditer le projet » | 5 min 19 s ; trois défauts démontrés dans le code, tous corrigés |

Défauts trouvés par ces essais et corrigés : textes superposés à l'actualisation ; sous-projets écartés de l'historique sans le dire ; dépendance inventée entre deux lots indépendants ; étape réalisée par la mission qui la crée restée « ouverte » ; dossier `.local` de FICSIT AI entièrement protégé à cause d'un seul élément ; commandes manuelles conseillées au lieu du nettoyage réversible de l'application.

Défauts trouvés par l'audit de clôture et corrigés, un test chacun : une intégration pouvait écraser un fichier ignoré par Git ; une quarantaine incomplète pouvait se dire « restaurée » ; une branche refusée par Git restait inscrite en quarantaine ; une dépense payante détectée apparaissait à 0 € ; une livraison sans test ne le disait pas dans son message principal ; un élément retiré du référentiel pouvait revenir ; un dossier `env` sans environnement Python était écarté.

Tests, Windows, Python 3.12.10 : 330 réussis, 1 ignoré, 9 sous-tests. Quota Claude de la fenêtre de 5 h : 2 % avant les essais, 27 % à la fin, développement et audit compris.

Reste, avec les blocages exacts : voir la fin de la matrice.

## Packaging et six actions restantes, 23 décembre 2026
Logo A intégré, exécutable et installateur fabriqués et essayés : voir [PACKAGING_V1.md](docs/PACKAGING_V1.md).

| Action essayée avec Claude, projet jetable | Durée | Constat exact |
|---|---|---|
| Consolider le dépôt | 92 s | Branche terminée reconnue, travail non intégré repéré |
| Vérifier la documentation | 73 s | Deux fonctions décrites mais absentes du code |
| Nettoyer le projet | 77 s | Ancienne copie du code repérée ; éléments locaux renvoyés vers Nettoyage local |
| Optimiser le projet | 88 s | Double boucle repérée, mesure avant et après proposée |
| Rechercher des outils | 82 s | Cinq outils publics hors sujet écartés, un seul conseillé |
| Vérifier les tests, depuis le programme installé | environ 1 min | Un seul test actif sur deux, comportements non vérifiés listés |

Défaut trouvé et corrigé : le pointeur `origin/HEAD` était présenté à l'IA comme une branche nommée « origin ». Le cadrage FICSIT AI révisé en garde la trace : cette branche n'existe pas, sans effet sur la mission proposée.

Tests : 331 réussis, 1 ignoré, 9 sous-tests. Forfait Claude, fenêtre de 5 h : 27 % au début, 41 % après les six actions et la révision FICSIT AI.

## Ergonomie définitive, 23 décembre 2026
[docs/UX_UI_V1.md](docs/UX_UI_V1.md) et les cinq maquettes validées sont appliqués, version 1.0.0rc3 : navigation, Projet, Structure, Missions, ajout de projet, et mêmes composants sur les autres écrans. Aucun moteur ajouté.

Défauts trouvés à la souris dans le programme installé et corrigés :
- Git ouvrait une fenêtre noire à chaque lecture d'un projet (test de régression) ;
- l'écran se figeait à l'ouverture de Projet et de Structure, le dossier étant relu à chaque fois (test de régression) ;
- « Intégrer au projet » restait proposé après une intégration réussie (test de régression) ;
- le fondu entre les pages est retiré, faute d'utilité.

Tests, Windows, Python 3.12.10 : 339 réussis, 1 ignoré, 9 sous-tests. Aucun appel à une IA pour ces essais ; données de l'utilisateur et FICSIT AI inchangés.

Reste : accord visuel de l'utilisateur, puis les points de la fin de la [matrice](docs/VALIDATION_V1.md).

## Livraison de la V1, 23 décembre 2026
Décision de l'utilisateur : interface validée, Codex et pilote FICSIT AI non bloquants, publication sur `main` avec l'étiquette `v1.0.0`.

Dernier changement : le cadrage affiche d'abord une synthèse courte et les décisions attendues ; tout le reste se déplie. L'analyse demandée à l'IA, les preuves et les critères sont inchangés.

Tests, Windows, Python 3.12.10 : 340 réussis, 1 ignoré, 9 sous-tests.

Validations différées : fin de la [matrice](docs/VALIDATION_V1.md).

## Version 1.0.1, 23 décembre 2026
Publiée sur `developpement`, en attente de validation. `main` et `v1.0.0` inchangés.
- Cadrage interactif : [spécification](docs/UX_CADRAGE_V1_0_1.md). La maquette en image n'a pas été reçue : la composition écrite a servi de référence.
- Reprise d'un projet existant : détecté, à confirmer, absent ; fondations validées sans mission ; tests existants repris ([METHODE.md](docs/METHODE.md)).
- Correction : « Ouvrir la proposition » restait sur un écran vide après « Nouvelle demande ».

Tests, Windows, Python 3.12.10 : 355 réussis, 1 ignoré, 9 sous-tests. Deux analyses réelles de Claude au total. FICSIT AI n'a été que lu.

Reprise de projet existant, plan R1–R6 (23/12/2026) : framing_sources.py sélectionne génériquement les documents de l'instantané Git (documents d'état et de route d'abord, puis gouvernance, contrats, reste), lit progressivement avec un manifeste de segments, et réutilise un manifeste antérieur pour ne relire que les documents modifiés ; sans changement, l'actualisation est locale (aucun appel IA). Mesures réelles sur FICSIT AI, lecture seule (efe570b) : sélection et lecture 0,61 s, 4 documents, 29 047 caractères, TASKS.md lu en entier (14 935) ; contrôle sans changement 0,18 s (inchange) ; couverture 5,1 % des 566 Ko de documents texte, plafond du contrat d'entrée. Validation IA réelle avec qwen3.5:9b local (59,7 s, source TASKS.md) : cadrage structuré, constats exacts, aucune invention manifeste, rappel partiel des chantiers (cible 100 % non atteinte). Détection d'incohérences ajoutée (source citée absente, étape terminée sans mission livrée, modifications locales) et affichée dans Structure avec action de consolidation ; avancement qualifié « prouvé par AI Coordinator », distinct des réalisations historiques. Suite : 332 réussis, 30 ignorés, 9 sous-tests en 280,16 s. Limites : hiérarchie réelle des sous-chantiers non modélisée (préfixes seulement), rappel sémantique partiel, interface Qt non exécutée dans ce venv, FICSIT AI non modifié.

Pilotage intelligent R1–R6, suite (23/12/2026) : hiérarchie réelle des chantiers/sous-chantiers par cible parente (M3), synthèse des états enfants sur le parent sans écraser leur état, avancement du projet explicite sur les étapes feuilles avec acquis historiques justifiés et compteur séparé des missions AI Coordinator, actions contextuelles dans le détail Structure. Validation FICSIT AI en lecture seule (efe570b) : sources 0,61 s, 4 documents, 29 047 caractères, TASKS.md entier ; sans changement 0,18 s sans IA ; couverture 5,1 % des 566 Ko de documents texte. Essai IA réel qwen3.5:9b : 1 appel, 59,7 s, 14 935 caractères ; faits cités exacts et aucune invention manifeste, mais rappel des chantiers majeurs ~4/15 (27 %) et des priorités ~25 % : cibles R6 (80 %/100 %) NON atteintes. Suite : 334 réussis, 30 ignorés (29 tests Qt sans PySide6 dans le venv partagé + 1 lien symbolique sans privilège Windows), 9 sous-tests en 233,36 s. Limites restantes : découpage par sections (R2), code et tests pertinents non transmis (R1), maquette Structure et essais Windows réels (R5), fidélité sémantique (R6). FICSIT AI non modifié.

Reprise intelligente, conformité R1–R6 suite (23/12/2026) : hiérarchie réelle parent/enfant, états imbriqués résumés sans écrasement, avancement projet sur périmètre explicite incluant les acquis historiques et compteur de missions séparé, actions contextuelles vérifiées sous PySide6. Essais IA réels sur FICSIT AI en lecture seule (modèle gratuit qwen3.5:9b) : 3 tentatives, 1 appel chacune, 59,7 s (sans structure), 76,8 s (refusée : référence de source non vérifiée), 181,8 s (sans structure). Sélection après correctifs : TASKS.md entier + ROADMAP + documents de chantier dans 30 000 caractères ; sans changement 0,18 s. Fidélité mesurée sur l'unique sortie valide : 4/15 chantiers majeurs (27 %), 1/4 priorités (25 %) : cibles R6 non atteintes, lot NON PROUVÉ. Rapidité : première reprise ~3 min (cible 5 min), actualisation inchangée < 1 s. Tests Qt réellement exécutés avec PySide6 6.12.1 / Python 3.12.10 : 44 réussis en 81,83 s, les 29 ignorés auparavant inclus. Suite complète : 334 réussis, 30 ignorés (29 Qt sans PySide6 dans le venv partagé + 1 lien symbolique sans privilège Windows), 9 sous-tests en 244,58 s. Limites : sortie structurée du modèle local insuffisante, découpage par sections, code et tests non transmis, maquette non comparée visuellement. FICSIT AI non modifié.

Reprise intelligente, extraction déterministe (23/12/2026) : framing_sources.extraire_structure() relève sans IA les titres, lignes de tableaux et listes (bornés, numérotés par ligne, blocs de code ignorés) et les transmet comme source synthétique à la réflexion : la structure documentaire n'est plus à retrouver par le modèle. Mécanisme générique, sans règle propre à FICSIT AI. Comparaison de modèles et fidélité contre le jeu de référence de Goose NON réalisées : ce jeu n'est pas disponible dans le dépôt, et aucun modèle gratuit plus capable que qwen3.5:9b n'est disponible ni scriptable ici (modèles locaux à 9B ; Claude par abonnement payant, Codex épuisé, OpenCode est la session courante). Aucune nouvelle tentative 9b. Suite complète : 336 réussis, 30 ignorés, 9 sous-tests en 239,53 s. R6 NON PROUVÉ.

Lots T/M/V - mise en conformite R1-R6 (Kiro, 23/12/2026) : commit 06d62e7, developpement.

Lot T - texture graphite restauree : graphite_canvas.py retabli identique au commit 1bde5aa (micro-grain procedural, halo mineral, voiles organiques, zero asset externe). Surface centrale main_window.py utilise GraphiteCanvas ; QSS #Canvas passe a transparent pour ne pas masquer le fond peint. Palette semantique complete : status_fix #DF9259, status_hold #92909B, status_alert #D76B73, status_wait #D5AE65 conformement a PILOTAGE_INTELLIGENT section 3. Tests : palette verifiee, QSS transparent prouve, canvas instancie et texture non nulle (smoke offscreen). Essai reel souris/clavier : a l'utilisateur.

Lot M - priorites et dependances par chantier, retrocompatible sans migration : method.py expose priorite_de(), dependances_de(), next_step(). Chaque etape porte priority (entier ou None) et depends (tuple d'ids), lus dans le texte libre a la creation/modification. outline() restitue Priorite et Depend de dans le detail Structure ; dependance vers id inconnu jamais montree. Prochaine etape triee par priorite declaree, puis ordre du referentiel. coordination.py utilise method.next_step(). Couvert par test_priorities_and_dependencies_come_from_the_sources et test_structure_propose_des_cartes_contextuelles_sans_ia.

Lot V ergonomique - cartes contextuelles Structure : structure_view.py remplace les boutons simples par des ActionCard (icone, titre, description) conformes aux huit cartes Projet. Signal action_requested(str, str) transmet le contexte de l'element ; main_window.py et dashboard_view.py compatibles sans changement (signature action_id: str, idea: str = ""). _notice() accepte un tone colore. TONES etendu (fix, blocked, hold). Aucun appel IA avant envoi.

Coordination parallele preservee : commit cdc46a6 (critere de coordination multi-agents, PILOTAGE_INTELLIGENT section complementaire) integre sans conflit. Lots C/S (DeepSeek), R6 (Goose), performances (Copilot) : non concurrents, hors perimetre de ce lot.

Tests, Windows, Python 3.12.10, PySide6 6.12.1 : 367 reussis, 1 ignore, 9 sous-tests en 312 s. FICSIT AI non modifie. R6 : fidelite semantique non remesuree apres lot M (lots C/S non integres).

Orchestration et bascule intelligentes, SW1–SW6 (24/12/2026) : états, preuves et limites dans [PLAN_COORDINATION](docs/PLAN_COORDINATION.md#chantier-sw1sw6--sélection-et-bascule-24-décembre). Suite : 447 réussis, 1 ignoré.

## Relais du 28 décembre 2026 — continuer sans Claude ni Codex

**État.** Intégré dans `developpement` le 28/12 (code de c37a4ed, suite complète réussie à ce code) : D66 A, D66 B et choix des tests réunis, version 1.2.0rc1. Suite complète : 1267 réussis, 2 ignorés. Installateur `dist/AI-Coordinator-1.2.0rc1-Installation.exe` (empreinte SHA-256 commençant par f29a6a72d5433ee5), installé et essayé le 28/12 ([résultats et réserves](docs/INTELLIGENCE_ADAPTATIVE_POST_V1.md)) ; intégré dans `developpement`, `main` inchangé. D66 A sans relecture indépendante ; reprise, relais et quota épuisé non essayés en réel. Branches sources conservées : `ai-coordinator/0b6ed7be`, `ai-coordinator/6ce432b5`, `correction/d66a-reprise`.

**Reste.** `main` seulement après validation de publication. Priorités validées : sélecteur financier, cadrage proportionné, puis finitions.

**Limites à connaître.** D66 A : commencé par Codex, terminé et contrôlé par Claude, qui est aussi l’auteur des contrôles cachés : relecture non indépendante. Deux phrases sont lues « exigence » au lieu du résultat attendu par le contrôle c (plus prudent). « Préserve mon abonnement » reste non compris. Missions n’affiche pas « non vérifiable » dans toutes ses entrées.

**Ressources sans Claude ni Codex** (constaté, pas supposé) :

| Ressource | Peut reprendre | Ne peut pas | Preuve |
|---|---|---|---|
| Traitements locaux, sans IA | essais, Ruff, Bandit, Gitleaks, fusion, construction | écrire ou juger du code | cette livraison |
| OpenCode gratuit | petite retouche bornée, relecture simple ; le contenu utile part vers un tiers | chantier complexe ; limite gratuite vite atteinte | missions de qualification (réalisation contrôlée par Claude), un refus observé |
| Ollama local | lecture et analyse simples, sans envoi | écrire | 4 relectures justes sur 5 ; deux échecs réels repris par Claude |
| Antigravity (compte gratuit) | lecture et contrôle | écrire ; inutilisable avec la protection MXC | aucune mission récente |

**Conséquence.** Sans Claude ni Codex, AI Coordinator ne peut pas mener un chantier avancé ni offrir un contrôle aussi fiable : il faut attendre leur retour, ou découper en retouches simples avec essais locaux comme juge. Le basculement et la reprise automatique existants suffisent ; laisser le coordinateur sur « Automatique ».

**Pour l’IA suivante :** lire ce paragraphe et `AGENTS.md`, partir de `developpement`, ne rien rejouer de ce qui est prouvé à ce commit.

## Lot sélecteur et cadrage proportionné, 28 décembre 2026 (1.2.0rc2, qualifiée en réel et intégrée)

Intégré dans `developpement` le 28/12 sur accord de l’utilisateur ; `main` inchangé.

**Installateur.** `dist/AI-Coordinator-1.2.0rc2-Installation.exe` (SHA-256 commençant par 29bb84026c6fcece), non installé. Le programme fabriqué démarre sur des données d’essai séparées. Passage et retour sans perte : `~/.ai-coordinator/fabrication/bascule-1.2.0rc2.py`.

**Réalisé.**
- Sélecteur « Politique des IA » (Automatique, Privilégier les IA gratuites, IA gratuites exclusivement) sur la page Projet et l'écran Demande ; il remplace les trois boutons. Une phrase peut durcir le choix, jamais l'assouplir ; la contrainte enregistrée et la garde avant appel sont inchangées.
- Niveau de cadrage selon la demande : économique (très petite, fichier nommé), courant (courte et précise), avancé (sensible, large, longue ou préparée). Le niveau des étapes de mission est inchangé.
- IA gratuite économique admise au niveau courant, en lecture seule, après 10 réponses récentes dont 8 utilisables sur 10. « Utilisable » ne prouve pas la qualité.

**Essais, IA simulées.** Fichiers liés au changement : 621 réussis, 1 ignoré, 2 échecs sur des attentes devenues fausses (niveau avancé pour « Corrige add. », texte renvoyant aux anciens boutons), ajustées ; puis 330 et 32 réussis sur les fichiers concernés. Suite complète non relancée : prochain jalon. Formulaires vus en image depuis le code, pas dans l'application installée. Aucune relecture indépendante.

**À valider en réel avant intégration.**
1. Page Projet et écran Demande : sélecteur visible, conséquence affichée pour chacun des trois choix.
2. « Gratuit exclusivement » sur un projet d'essai : aucune IA payante dans les appels de la mission.
3. Petite demande en « Automatique » : niveau de cadrage annoncé et appel plus léger qu'avec la 1.2.0rc1.

**Limites.** L'évaluation d'un outil, le classement de documents hors d'une demande et l'essai de connexion d'Agents IA n'ont pas de sélecteur. Reprise, relais et quota épuisé non essayés en réel.

**Installation, 28 décembre.** Sur accord de l’utilisateur : sauvegarde vérifiée (`avant-1.2.0rc2`, 217 fichiers ; programme rc1, 250 fichiers), rc2 installée, données intactes à l’installation. Retour : `bascule-1.2.0rc2.py retour`. Qualification réelle à mener étape par étape.

**Qualification réelle, 28 décembre** (projet d’essai jetable, enregistrements relus).
1. Sélecteur sur la page Projet et l’écran Demande : validé par l’utilisateur.
2. « Gratuit exclusivement » (mission `0cd5dbb7`) : cadrage, réalisation et contrôle par OpenCode, aucun appel Claude ni Codex, 0 €, livrée et intégrée au projet d’essai. A exigé de choisir OpenCode comme coordinateur à la main ; contrôle non indépendant, annoncé.
3. « Automatique », petite demande : cadrage par OpenCode, 7 869 jetons lus contre 36 013 par Claude à la 1.2.0rc1 (demande différente, comparaison indicative).

Imperfection non bloquante : le modèle du cadrage n’est pas enregistré.

**Réserves conservées** (intégration décidée par l’utilisateur ; à lever avant `main`).
1. Seuils choisis sans mesure : moins de 300 caractères avec un fichier nommé ; 8 réponses utilisables sur 10. Contraires à « pas de nouveau seuil arbitraire » ([programme d’excellence](docs/EXCELLENCE_POST_V1.md)) et, pour le second, au poids progressif demandé le 27/12.
2. Transmission aux fournisseurs gratuits : les cinq IA sont activées, coordinateur automatique. Simulation sur une copie des réglages, sans appel d’IA : protection MXC active, une très petite demande va à OpenCode, une demande courante à Claude ; sans MXC, la demande courante irait à Antigravity (Google). Autorisation donnée par IA dans Agents, sans annonce de cet envoi avant le cadrage : à vérifier.

**Reprise sans Claude ni Codex.** Essais : `tests/test_gui_coordination.py`, `test_cadrage_adaptatif.py`, `test_referentiel_attendu.py`. À la portée démontrée d'une IA gratuite : un libellé ou une conséquence dans `views/politique_ia.py`, avec son essai. Hors de cette portée : tout ce qui touche la garde avant appel (`agents.py`, `reflection.py`).

## Autonomie adaptative, premier lot, 28 décembre 2026 (non intégré)

Branche locale `lot/autonomie-adaptative`, à partir de la 1.2.0rc2 et du [programme d’excellence](docs/EXCELLENCE_POST_V1.md).

- Contrôle au niveau économique quand aucune IA autorisée de niveau courant n’est disponible, seulement pour un travail modeste, non sensible et dont les tests passent ; annoncé, jamais silencieux.
- Une étape en attente d’une IA ne bloque plus les étapes qui n’en dépendent pas ; copie de travail non propre ou autre cause : arrêt immédiat comme avant.
- Quand un même point revient, la correction suivante demande la cause commune et un essai qui la reproduit.

- Seuil de quota choisi dans Agents IA (50, 70 ou 90 %) : au-delà, l’abonnement n’est plus appelé ; une consommation inconnue n’est jamais devinée.
- Une étape que personne ne réussit d’un coup est reprise fichier par fichier, une fois, au même niveau et sous les mêmes contrôles ; tout ou rien.

Essais avec IA simulées : 340 réussis avant ces deux ajouts ; ensuite moteur, agents, sélection, fiabilité, contrôle final et interface : 264 réussis et 2 échecs dus à une erreur d’affichage d’Agents IA, corrigée ; 76 réussis sur le fichier concerné. Suite complète non lancée. Aucun essai réel.

**Restent.** Replanification par une IA des tâches restantes ; file de missions et enchaînement ; sélection selon résultats vérifiés par rôle et difficulté ; effort et prévision ; cadrage en gratuit exclusivement d’une demande courante.

## G1 et G2 — candidate 1.3.0rc1 (28 décembre 2026)

- Étape trop grande : découpée par un planificateur (2 à 4 parties plus petites, même périmètre, contrôlé sans IA), sinon fichier par fichier ; tout ou rien. Personne du niveau et aucun retour annoncé : seule une étape standard et non sensible peut être découpée en parties économiques.
- File : une mission confirmée pendant qu'une autre du même projet travaille attend et démarre seule après sa livraison.
- Enchaînement : elle part du résultat précédent, intégré ou non ; son intégration exige celle de la précédente.
- G2 : affichages remplacés par ceux de la mission 009, plus précis (voir la convergence).
- Non fait : poids progressif des résultats dans le choix des IA. Deux règles validées (test_selection) exigent un nombre minimal de résultats ; arbitrage à rendre avant de les changer.
- Preuves (IA simulées) : suite complète, 1286 réussis, 8 échecs, 2 ignorés. Les 8 venaient de ces ajouts : lecture de la file depuis le service, et appel de découpage pour une étape d’un seul fichier. Code corrigé, essais concernés inchangés ; revérification ciblée après correction : 367 réussis (décision, fiabilité, autonomie, moteur, interface). Suite complète non relancée sur le code corrigé.
- Installateur `dist/AI-Coordinator-1.3.0rc1-Installation.exe`, SHA-256 `ff67edb3b01373160e99715dd7101872e719ec2c5a5d7b04b32ffa4638443583`. Installée le 28 décembre ; la mission 009 a tourné dessus et y a déclenché le changement d’approche. File, enchaînement, découpage et seuil : aucun essai réel. Aucune relecture indépendante.

## G3, lot 1 : écarts suivis et convergence (mission `a72ec4d1`, 28 décembre 2026)

Branche `lot/g3-ecarts`, issue de 07beb54. Premier passage réel sur la 1.3.0rc3 : 36 min, aucune correction, contrôle indépendant favorable.

- Preuves : dans l’enceinte, 793 réussis, 14 ignorés, 189 bloqués comme sur l’origine ; ces 189 réussissent tous hors enceinte. Registre rejoué en lecture seule sur les 23 missions enregistrées : causes de 010 retrouvées (72 échecs d’environnement, point revenu), relecture identique sans doublon.
- Ajout local : échecs déjà connus regroupés en une ligne dans Structure, au lieu d’une ligne par test.
- Limites : la réutilisation des comparaisons n’a pas servi, faute de second passage. Un avis de contrôle reste « inconnu » après correction. Un outil déjà en échec avant la mission est dit « à établir ». Non installé.

## Version réunie G1, G2, G3 — 1.3.0rc3 (28 décembre 2026)

Branche `convergence/g1-g2-g3` : `developpement` 6ccfdb1, corrections d’asservissement, premier socle G3 (mission `5e6474f4`, version 149e458 relue sans modifier la mission). Réunion sans conflit. `main` inchangé.

- [Constats, corrections, limites et suite de G3](docs/INTELLIGENCE_ADAPTATIVE_POST_V1.md#cas-pilote--mission-010-g3-5e6474f4-28-décembre-2026-relevé-en-cours-de-mission).
- Preuves hors enceinte, IA simulées : suite complète du jalon, 1366 réussis, 2 ignorés, aucun échec. Aucune relecture indépendante de la version réunie.
- La 1.3.0rc2 fabriquée n’a pas été installée ; la 1.3.0rc3 la remplace. Installée le 28/12 (sha256 785fe495…) après sauvegarde vérifiée, données identiques ; retour possible à la 1.3.0rc1. Restent à essayer en réel : file et enchaînement, seuil de quota, redécoupage, IA gratuites exclusivement, réutilisation des comparaisons.

## Convergence G1 et G2 — base pour G3 (28 décembre 2026)

Branche `convergence/g1-g2` : G1, G2 (`b594affa`) et la documentation de `developpement` (69bf785). `main` et `developpement` inchangés.

- Un conflit, `missions_view.py` : affichage de la durée restante réécrit deux fois, version de G2 gardée. Fichiers propres à chaque lot identiques à l’original.
- Sélection des tests : une commande personnelle ne masque plus les tests du changement ; le choix automatique ne lance plus presque toute la suite pour un module central.
- Preuves hors enceinte (IA simulées) : réunion, 146 réussis (moteur, télémétrie, interface) ; après la correction de sélection, 565 réussis (moteur, autonomie, fiabilité, décision, documents, contrôle final). Suite complète non lancée, prévue au jalon G1-G2-G3. Aucun essai réel de la version réunie ni relecture indépendante.
- L’application installée (1.3.0rc1) ne contient ni G2 ni la correction de sélection.
- [Causes des écarts et suites](docs/INTELLIGENCE_ADAPTATIVE_POST_V1.md#cas-pilote--mission-009-g2-b594affa-28-décembre-2026).

## G3-TRACE-01 — Structure et parcours contrôlé (28 décembre 2026)

Mission `aab34d61`, après l’inventaire (`5035b243`), le rapprochement des preuves (`67ce02fc`) et le registre G3 (`18d8d6ef`).
Le lot 4 relie les exigences aux éléments de Structure. Le lot 5 ajoute les scénarios de correction, de rejeu et de réouverture.
[Corpus, preuves disponibles et limites](docs/EXCELLENCE_POST_V1.md#suivi-de-g3-trace-01). Qualification G5 ouverte.

## Consolidation rc8 vers developpement — 29 décembre 2026

Base vérifiée : `developpement` est un ancêtre de `livraison/autonomie-rc8`; rc8 ajoute 17 commits, dont les ressources universelles. L'intégration de `audit/orchestration` n'a produit aucun écart de code net sur rc8; ses tests ciblés (`test_audit_analysis.py`, `test_audit_checkpoint.py`, `test_audit_plan.py`, `test_audit_runner.py`) passent : 28 réussis et 9 sous-tests réussis. La suite complète n'a pas été lancée.

Le lot de cadrage adaptatif de `krytixx88-prog-simplification-decisionnelle-lot-1` est intégré après le scénario de reprise documentaire libre, avec agents économiques simulés, refus sensible et couverture suivie. Après intégration sur rc8 : `test_exigences.py`, `test_cadrage_adaptatif.py`, `test_framing.py`, `test_framing_sources.py` — 77 réussis. Aucun appel IA réel ni dépense; suite complète et qualification réelle non effectuées.

Le lot D66, déjà documenté comme clôturé, est intégré après vérification des vues modifiées : tests ciblés `-k "d66 or markdown"` sur `test_referentiel_attendu.py`, `tests/test_gui_coordination.py` et `tests/test_gui_v0_3.py` — 83 réussis avec PySide6 6.12.1. La sélection GUI élargie des trois fichiers a ensuite réussi : 383 tests. Le test de publication vers son dépôt bare temporaire autorise explicitement ce seul accès avec `safe.bareRepository=all` pour contourner la politique Git locale `explicit`; aucun paramètre global ni garde de l’application n’a été changé.
