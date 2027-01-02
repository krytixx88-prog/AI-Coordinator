# Matrice de conformité V1

## Lire d'abord : ce qui vaut aujourd'hui (2 janvier 2027)

Les sections suivantes sont des preuves datées, chacune pour sa révision : une preuve ancienne ne décrit pas l'état courant. Priorités et avancement : [ROADMAP](ROADMAP.md).

| Sujet | Dernière preuve | Limite |
|---|---|---|
| Suite native Windows 11 | `8214db5` : 3 390 réussites, 0 échec, 4 exclusions | Ne qualifie ni l'enceinte ni l'autonomie |
| Contrôles GitHub (Windows Server) | `8214db5` : 2 échecs, absents sous Windows 11 | 1 : `TEMP` en nom court Windows, refusé par la protection du nettoyage ; fixture corrigée. 2 : rejeu avant/après sans preuve, cause à établir |
| Publication par l'application | Mission `7ab99816`, `9c8449d` | Après validation par un superviseur |
| Contrôle avancé indépendant | Codex sur `b680805a`, candidat `755257af` : 3 critères sur 3, 0 € | Lancé sous supervision, pas automatiquement ; erreur de casse Unicode à corriger, mission suspendue |
| Ollama sous MXC dans la version installable | Non prouvé | Démarrage seul vérifié |
| Revue utilisateur (source) | `e18bee2` : 15/15 chantiers FICSIT et cinq axes AI Coordinator, parcours Qt réel rejoué à 960×640 et 1240×800 | Pas de portable refabriqué ni de G5 qualifié |
| Démonstrations Q-A à Q-I | 0 sur 2 | G5 non qualifié |

## 2 janvier 2027 - revue utilisateur et recette réelle, `e18bee2`

- Usage Windows Qt : import du projet FICSIT réel à `3f923d33`, 13/15 avant et 15/15 chantiers écrits retrouvés après correction, quatre premières priorités exactes, affichage et réouverture testés, aucune étape auto-validée. AI Coordinator : cinq axes G1–G5, sources et quatre étapes confirmées préservées. Demande et actions accessibles à 960×640, alertes redondantes supprimées, vraie priorité documentaire à confirmer et lien source. Données utilisateur copiées pour la recette ; aucun projet réel modifié.
- Cadrage et missions : rapport réel `90243c44` (sources locales non analysées) = analyse à reprendre, pas de renseignement à inventer ; tableaux `b680805a` = contrôle approfondi obtenu, réserve explicite, retrait d'accord maintenu, pas d'intégration ni de correction supposée. La fausse question de comparaison `656b8526` réellement observée sur FICSIT est désormais un blocage interne sans abaisser le niveau ni lever le verrou ; relance réelle vérifiée sur un modèle local distinct.
- Outils : audit, code, optimisation, documentation et dépôt livrent des observations distinctes bornées, limites et prochaine action ; projet opérationnel sans Git neutre, aucun diagnostic PC effectivement lancé. Quotas utilisés/restants séparés et datés ; valeur non communiquée sans jauge, coût non présumé nul ; résultats de tests et preuves de révision/périmètre contrôlés. Paramètres > Maturité expose les preuves documentaires existantes, version exécutée non attestée distincte, limites avant résultat, aucun score global.
- Contrôles sur copies exactes puis composition : 189 réussites/1 exclusion (lots 1–3), 215 réussites (lots 3–4 et interactions), 26 (maturité finale), 274 (cadrage, comparaison, décisions, coûts), 12 parcours voisins. Cohortes chevauchantes, pas de total artificiel. Recette finale aux deux dimensions sur copies du profil réel ; 31 fichiers de code/tests indexés identiques à la copie testée ; Gitleaks sans fuite. Révision globale native `8214db5` reste une preuve distincte. La fabrication portable n'a pas été refaite : PyInstaller absent du cache hors ligne ; aucune installation ni téléchargement.
- Recette véritable `ae50effd` sur copie Git sans distant de FICSIT. Commande exacte avant : 1 679 tests collectés, 2 erreurs, code 2. Cadrages Ollama Qwen3:8B puis Qwen2.5-coder7B : quatre appels, 0 € rapporté, comparaison non établie ; après correction interface la demande ne transfère plus cet arbitrage à l'utilisateur. Quota Codex relevé avant cadrage : 98 % restant sur 5 h, 96 % semaine, usage ordinaire autorisé, crédits payants absents. Codex niveau 2 cadre un lot exact ; aucun lancement sur les propositions incomplètes.
- La mission produit d'abord `38cf75d` (classe renommée à tort, deux erreurs de collecte indépendantes confirmées) ; contrôle Codex niveau 2 demande correction ; local `ca79b26` restaure sans résoudre ; contrôle niveau 3 demande changement d'approche ; correction Codex niveau 3 `5be9fd4f` : seul renommage Git R100, SHA blob identique `116281c4d63c61b4cec89c3ba44432d31ccc26d3`, collecte exacte indépendante **1 717 tests, zéro erreur, code 0**. Suite réelle de l'application : un test gateway déjà en échec sur origine, reproduit séparément ; aucune régression nouvelle établie. Frais rapportés : 0 € (5 appels de cadrage, 11 d'exécution). Relecture finale Codex niveau 3 favorable, **non indépendante** car coauteur, 2/3 critères établis par le rapport et collecte seule non vérifiée par lui. Mission livrée sur branche locale de recette, **non intégrée**, aucune modification FICSIT réel. Oracle superviseur séparé ne remplace pas le contrôle avancé indépendant ; actualisation post-intégration non démontrée. Aucun accès Claude sans supplément établi. G5 demeure 0/2 ; pas de diagnostic réel du PC sans accord explicite.

### Complement de recette, 2 janvier 2027 - collecte exacte MXC et controle croise S4

- FICSIT, meme commande litterale demandee `python -m pytest --collect-only -q` avec l'interpreteur reel du projet, deux archives exactes dans l'enceinte MXC active : origine `3f923d33` code 2, 1 679 collectes et 2 erreurs, 21,375 s ; candidat `5be9fd4f` code 0, 1 717 collectes et zero erreur, 5,938 s. Preuve `preuve-collecte-mxc.json` SHA256 `ab22a0e7718b34fe1257e42c3a4fc0abcf76281bb7f16f204984f63c1696da54`. Mesure separee par le superviseur via le moteur de verification, **pas** un nouveau verdict enregistre dans la mission ; livraison toujours non integree et controleur avance distinct encore requis. Aucun frais, aucun changement de FICSIT d'origine.
- S4 : Claude a corrige dans `9de61da` l'empreinte de paquets du Python Windows installe directement, qui restait vide et empechait le rejeu avant/apres. Meme test sur les deux versions : 1 rouge + 1 vert avant, 2 verts apres ; sur les deux vrais interpreteurs du PC, empreinte du venv inchangee et celle du Python direct renseignee. Codex Sol niveau 2/reflexion moyenne, revue statique en enceinte : favorable, reserve sur disposition atypique.
- Reserve reproduite puis corrigee : bin et dossier personnalise avec `pyvenv.cfg`, 2 rouges + 2 verts puis 39 controles verts dont rejeu. Recontrole Codex : nouvelle reserve, Python directement installe sous bin ou Scripts avec son propre site-packages et celui du parent. Reproduite (2 rouges), corrigee (priorite aux propres paquets), recontrolee : **41 verts**, dernier avis Codex : deux reserves levees. Limite preexistante des dispositions ambigues sans paquets locaux conservee ; aucune qualification generale S4 ni GitHub Server pretendue. Trois appels Codex lecture seule, 0 EUR rapporte, quota officiel utilise 5 h 9 % a 12 %, semaine 5 % a 6 %, aucun credit payant actif. Claude : commit existant, aucun nouvel appel sans verification de son forfait. Preuves exactes et patch SHA256 `b867bc2aa79027f69ecd9ace363bf0e54c2b1208cdcDF1DBA1A92891E89409DB` dans `.local/revue-utilisateur-20270102-0940/recette-corrigee/`.
- Aucun portable refabrique, aucune suite globale de cette revision. G5 reste 0/2. Les preuves individuelles restent separees de la validation de la fusion.

### Conservation de la commande de collecte expresse (G1.6/G1.7)

La mission FICSIT `ae50effd` a montre une perte du critere de collecte explicite entre cadrage confirme et verification. Reproduction sur point d'entree entier : une seule ligne de verification au lieu de deux. Le moteur conserve maintenant le cas borne d'une commande litterale Python pytest de collecte uniquement, demandee dans les propres mots et nommee dans un critere confirme positif ; elle n'est ni substituee a la suite du projet, ni consideree comme tests executes. Aucun shell ni commande arbitraire, politique et enceinte existantes conservees. Absence, ambiguite, refus dans la demande, tout critere ou exclusion : aucun ajout automatique. Cette reconnaissance volontairement bornee du texte ne constitue pas un analyseur universel de consentement.

Relecture Codex Sol niveau 2/reflexion moyenne : deux reserves bloquantes successives reproduites sur le refus explicite puis sur son emplacement dans un autre critere ; corrections et recontroles. 67 tests verts dans le lot final, avis statique final favorable avec les deux reserves levees. Le vrai cadrage `0b652e1d` retrouve la commande exacte, la preuve MXC enregistrant 1 717 collectes code 0 contre code 2 a l'origine est reconnue comme collecte seulement. Rejeu du mecanisme sur les donnees reelles, pas nouvelle mission FICSIT ni modification de son verdict historique. Trois appels Codex lecture seule, cout rapporte 0 EUR, usage 5 h 12 % a 13 %, semaine 6 % stable, absence de credit payant verifiee. Patch SHA256 `74988e33dd8b407c5f5ddc7344fd886f532ce3afcf5d33c4dad3a9c5f1e421ae` et rapports dans les preuves locales de la revue. Mission toujours non integree et G5 0/2 ; pas de suite globale ni de portable de cette revision.

### Run Windows #231 (2 janvier) et correction ciblee

Revision publiee `141422c` : 3 491 IDs, 3 435 reussites, 43 echecs, 1 erreur, 12 exclusions (9 sous-tests reussis a part). Groupe shard-1 1 456 verts, 23 min 15 s ; shard-2 1 417 verts/40 rouges, 20 min 29 s ; GUI 366 verts/3 rouges/1 erreur, 10 min 36 s ; isolation 196 verts/12 exclus, 3 min 04 s. Run GitHub 53291711588 en echec, jamais qualifie.

4 rouges reproduits sur archive exacte : source de cadrage absente dans moteur partiellement initialise (40 IDs affectes), import moteur dans la vue Parametres (2), ancien resume de tests sans argv/code (1). Correction : aucun controle supplementaire si source indisponible, lecture/redaction de maturite dans services, ancien decompte presente comme resume enregistre uniquement, pas nouvelle preuve d'execution. Test GUI publication en erreur de delai sur serveur : reussit localement sans allonger delai ni modifier le test. Recontrole cible **107 verts en 22,29 s**, meme point d'entree pytest importlib, dont 40 IDs rouges et contrats directement concernes, aucun nouveau run global ni resultats distants pretendus sur le correctif. Preuve `correction-ci-231.json` et patch SHA256 `d8ce85aab2106dd65310d24d3dc0229aa2e8d06a46b40397f3c79c3a548a9107` dans les preuves locales de la revue. Les resultats de la revision precedente restent a leur revision. Ligne directrice du proprietaire : suite complete uniquement sur sa decision ; reutiliser preuves valides, rejouer uniquement les controles impactes, rendre les preuves non etablies explicites.

### Premiere mission reelle FICSIT de bout en bout sur copie - 2 janvier 2027

Source AI Coordinator exacte `96532f1bcdcc8e1a27f61dda2a2a78e47427c4c6`, MXC actif, profil isole. Mission `fcb1ec76-3225-4ee6-a8b3-cf45a8b4bc74` : reprise du cadrage reel deja controle `0b652e1d` sur la meme revision FICSIT `3f923d33ae08ef9e9f7580066105866b68208548` ; nouveau cadrage identique `4f1f7239` enregistre par superviseur (pas de seconde inference de cadrage). Une autorisation de mission et de controle automatique, commande ciblee explicite `python -m pytest -q tests/test_terrain.py`. Projet local sans distant, branche de copie seulement.

- Auteur OpenCode DeepSeek V4.1 Flash Free, niveau 1, selectionnee gratuitement, un seul developpement sans correction : commit `0406046cae003c8d269fc79cd5c7f331c8ab5828`, seul R100 du fichier tests/planner/test_terrain.py, blob Git identique `116281c4d63c61b4cec89c3ba44432d31ccc26d3`. Controle initial Codex Sol niveau 2, 3/3 criteres, aucun constat, independant (n'a pas ecrit). La mission a ete livree en 166 s, cout rapporte 0 EUR, aucun cout inconnu. 28 tests du fichier initial et 14 du renomme (42 executes sur les deux controles cibles), compileall code 0, commande explicite de collecte globale seulement : 1 717 collectes code 0, 3,56 s, aucune suite complete executee.
- Controle approfondi : ticket automatique issu de l'accord de mission existant pour ce SHA, service de planification normal appele par le superviseur dans le banc ; Codex niveau 3 independant, 3/3 et aucune reserve, 46,812 s, etat automatique completed. Ce n'est pas une nouvelle autorisation manuelle de controle ; l'appel du tick dans le banc est explicite, pas la preuve du minuteur non surveille. Quota officiel Codex et absence de credit payant verifies avant appels, 0 EUR rapporte ; aucun nouvel appel Claude.
- Integration volontaire par le superviseur via service normal sur copie, fast-forward exact de `3f923d33` vers `0406046c`, aucun distant, aucune reserve moteur acceptee ou forcee. Structure : mission_presence false puis true et apres reouverture true ; 15 chantiers documentaires TASKS.md lignes 96-108,110,112 conserves, 0 avancement invente. Projet FICSIT original intact. La capture actuelle a revele un faux blocage visuel de la collecte pourtant reussie (affichage et preuve Structure corriges par rejeu des memes donnees reelles : 32 controles cibles verts en 0,41 s, synthese verte et aucun blocage ; collecte distinguee des tests executes, aucune nouvelle mission ni inference).
- Preuves : `.local/revue-utilisateur-20270102-0940/autonomie-96532f1/`, resultat.json SHA256 `aa2999cf691d692d4cb077b49ec9e969ab2d139be04b0f874ce2b81e0225e787` ; controle-auto-resultat.json `dd9ea3adcaf13257f6eea7553c279cdd6301aab864257fbc1698a81ef0b7260d` ; integration.json `cf42cdbc0f0a69a80a8ca7fcf1220c4ce99ad5ea4390a66c0597271e7970079d` ; structure-reopen-proof.json `9dcb29ee24df810cf89871c0c8ed5c27d5d025fab1ff5dab0df65b2cbc5b094d`. Preuve reelle d'une mission simple, du choix gratuit, de la collecte explicite, du controle automatique distinct et de l'integration/actualisation de Structure. G5 reste 0/2 : pas d'objectif global multi-missions, enchainement/reprise apres fermeture ni incident traite sur cette execution, et controle Codex utilise. Pas de validation en jeu ni de portable declare qualifie.

### S4 - CI ciblee automatique sans suite globale (2 janvier)

Suite globale deja verrouillee sur declenchement manuel `96532f1` : 67 contrats verts, tentatives automatiques vides refusees avant plan. Le lot suivant reutilise le selecteur S4 existant dans un workflow push/PR distinct de la validation globale : diff exact des revisions, choix borne, groupes compatibles Qt/isolation/standard, rapport JUnit limite a la selection. Portee vide, totale, critique ou inconnue sans test concerne : aucun runner Windows automatique, resultat non qualifie et decision de suite globale reservee a Guillaume. Le relais local refuse lui aussi le repli automatique en suite entiere. Empreinte de contexte CI descriptive archivee, aucune preuve ancienne fusionnee comme preuve de la version courante. La reutilisation inter-SHA CI authentifiee reste a prouver ; conservation S4 locale existante maintenue.

Sur archive `96532f1` : 74 contrats CI verts en 1,576 s, 90 tests relais en 28,42 s, deux gardes de frontiere apres correction en 0,85 s. Mesure selection S4 reelle sur orchestrator.py + test_explicit_collection.py : 46 fichiers sur 139 en 3,976 s, 93 indirects non qualifies ; changement des outils CI : jalon_requis, aucun runner Windows, 1,847 s. Ce ne sont pas des gains de duree CI encore mesures ; ne jamais revendiquer la qualification globale. Le vrai import du selecteur sur Linux devra etre observe lors du premier push auto, refus securise si impossible. Aucun run CI lance durant ce developpement. Patch SHA256 `b0b54b451844daf30075f625f49a38ad99ccd34c0656936c7fc0af5f93713cb0` et preuve `.local/revue-utilisateur-20270102-0940/ci-ciblage-96532f1/ci-targeted-auto-proof.json`.

### S4 - portabilite reelle de la planification ciblee

Push `8b4cc74` : run cible 53297103488, plan Ubuntu non qualifie, zero runner Windows (aucune suite globale). Reproduction exacte Linux x86_64 Python 3.12.16 : orchestrator -> agents -> mxc -> relay importe PipeClient/PipeConnection indisponibles sous Linux. Corrige par extraction a l'identique du selecteur existant dans selection_s4.py, partage entre moteur et CI, sans double algorithme ni choix de tests moins contraignant. Linux, Python -I -S, 76 contrats verts en 3,058 s, selection reelle d'un fichier sur 139 en 1,98 s ; absence d'import orchestrator/agents/MXC/UI. Windows 76 contrats + 39 tests decision/impact + 26 tests selection (141 controles cibles), tous verts. Preuve `.local/revue-utilisateur-20270102-0940/ci-portabilite-8b4cc74/`, patch SHA256 `5f96c755ceca0d06916c32b96f0205821cb3f538055e957532970e782cd4ef90` (seule ligne vide finale retiree a l'integration). Pas de suite globale ni nouveau run declenche par la recette. Portee globale toujours non qualifiee ; prochain push cible observe.

## 2 janvier 2027 - sources D66, vérifications et portable G4

- `7989016` : diagnostic du cadrage local `4908dbac` (1 appel Qwen2.5-coder7B, 20,86 s, 0 EUR) : les documents génériques apportaient les sources S, les deux fichiers Python nommés n'y figuraient pas ; synthèse de référentiel hors budget, lot vide refusé. Correction de la collecte ciblée Git épinglée pour réparation de fichiers existants, maintien des règles, limites, refus de fichiers non admissibles, absence non inventée, pas de changement du contrat de création. Cinq nouveaux cas et 229 tests Windows au total, 24,57 s. La preuve porte sur les entrées du cadrage, pas encore sur un résultat réel Qwen réussi.
- `258f922` : le développeur reçoit la description bornée des vérifications déjà prévues, sans chemins absolus, arguments arbitraires ni affirmation de résultat. La distinction avec le cacheprovider demeure (témoin : 1 test réussi avec plugin, 1 échec sans). Compileall global n'est pas une preuve par fichier ; aucune commande de validation retirée. 3 tests ciblés puis 207 voisins Windows réussis.
- Portable exact `e030c2ccad84c6ab5de98344bf0b3c1327a0fdc9` fabriqué sur archive Git jetable avec PyInstaller 6.22.3 existant, 42,222 s, 251 fichiers, 123115833 octets. Exécutable SHA256 `aeed628e5e9283d48ccd6c0d01354b45decc34c30afa1bf96b7b4c4b709f74b3`, pont `95a9c640ccf0a22f02bbf7395af97c662608fd71ceefdb764d95b4572bd80d6c`, MXC `99d697f3a29b16432ed6e53b339302acb554cf7750526a9815416e4311bc1bb5` concordant. Vraie fenêtre native Qt, profil fictif et PATH Windows seul, tableau de bord 1,234 s, fermeture normale rc0 et trois SQLite intègres, 0 mission/cadrage. Sonde du bytecode de `_relay_python` extrait du PYZ (SHA256 `c2e3a2f476e4088a5776828d61a048720f527b18355640f5e627acc378def0a3`) identique au code archivé, choix de Python v3.12.10 hors bundle et exécution réelle -I -S -B, rejets interpréteur projet/alias/venv, aucun appel en l'absence de candidat. **Sélecteur frozen vérifié, pas encore relais Ollama/MXC complet depuis le portable.** Aucun appel IA, installateur ou installation, aucune donnée utilisateur. Copie temporaire supprimée après vérification. Pas la révision de code finale 258f922.

## 2 janvier 2027 - mission CSV et publication automatique réelle (preuve G1.8)

Mission `7ab99816-60c2-42ce-a7a6-c15b4902f69b`, base `d43abf5`, candidat `9c8449d6a6d1b4a03294d65b7ae8f0fdd30fff26`, deux fichiers `src/core/tableaux.py` et `tests/test_tableaux.py`. Cadrage local `4908dbac` Qwen2.5-coder7B : 20,86 s, 44,1 s total, aucun lot exploitable : refus, aucun travail lancé. Reprise `d3b43f23` Claude 97,8 s : conforme. Mission lancée puis livrée en 123,2 s. 16 tests réussis dans l'enceinte, compileall vert. Revue app non indépendante (2/3 critères non vérifiés, preuve originale manquante) ; aucune autre IA avancée prête, Codex attend MXC non activée sur ce profil. Aucun changement de protection.

Contrôle superviseur indépendant : oracle de quatre demandes calculées (trois contre-exemples sur la base, 4/4 candidat). Rejeu même fichier de tests candidat sur base `d43abf5` : 5 échecs attendus, 11 réussites ; sur candidat : **16/16**. Diff exact deux fichiers et aucun verrou/réserve nécessitant accord supplémentaire. Intégration supervisée par `integrate_and_publish` : **le service a publié automatiquement sur GitHub, statut published, SHA distant 9c8449d confirmé, main 09406bd intacte**. C'est une preuve réelle G1.8 avec consentement de destination, pas une démonstration Q-A–Q-I complète ni une preuve de reprise sans superviseur.

- `551e660` et `d43abf5` : diagnostic JSON Git d'une fixture et sonde indépendante même SID, isolée `-I -B`, chemin Git absolu hors dossier courant. 53 tests ciblés puis 76 voisins ; hook 116 tests agent. AppContainer réel : une assertion en échec et une erreur setup Git, seule seconde non vérifiée ; les deux non passants conservés. Expérience distincte reftable processus seul sur a4435827 : 99/100 tests réussis, un échec reflection.snapshot ; backend réel et verdict initial inchangés.
- `c53cc03` : sept contre-exemples de confirmations/outils directs (Entrée, contexte/sélection/dossier) reproduits et corrigés. 26 tests Qt Windows dont huit routes Projet. Aucun diagnostic PC, IA ni suppression réels dans ce banc fictif.

## 2 janvier 2027 - mission réelle cache documentaire (G1/G2), non intégrée

Mission `a442f389-1359-4990-a8e8-bc0396a33943`, cadrage `0f579f06-16ce-4137-b9a7-7b78a7b43e6a`. Base `80f887c`, candidat `a44358273d8b2979b027d2f1864c3749e7234851` (deux fichiers autorisés uniquement). Cadrage 144,5 s, Claude Opus 5.5 (112,08 s, 0 EUR enregistré), développement 97,14 s, revue non indépendante Claude. Conclusion de l'application : **attention, aucune livraison ni publication** ; correction non lancée jusqu'au bout, pas d'écriture validée dans la mémoire. Accord de publication automatique enregistré pour origin/developpement, jamais utilisé sans livraison.

- Collecte 99 cas et compileall réussis dans l'application. Après développement, 61 réussites + 39 erreurs de préparation Git ; compléments 561 réussites, 45 échecs + 29 erreurs non vérifiés au banc ; compileall réussi. Le nouveau test demandé par l'agent a échoué au setup Git, pas sur l'assertion de concurrence. La revue a correctement marqué les trois critères non vérifiés.
- Contrôle superviseur sur le candidat exact revu : **100 tests natifs Windows réussis** (12,69 s), commande `python -m pytest -q --import-mode=importlib -p no:cacheprovider tests/test_framing_sources.py tests/test_exigences.py`. Même nouveau test injecté sur le module de base `80f887c` : **1 échec KeyError attendu**, 34 désélectionnés. Oracle indépendant réalisé sur quatre/six objets Git fictifs : 2 échecs avant et 3/3 après, conservation de l'objet tronqué refusé. Ces preuves externes ne sont pas un contrôle indépendant automatisé de l'application. La branche de mission locale reste intacte ; aucun contournement du verdict.

### Diagnostic S4 du banc AppContainer

Les deux missions antérieures ont le même profil (169 échecs + 168 erreurs, 362 réussites), empreinte AppContainer natif et non MXC. Reproduction minimale dans l'enceinte : Python accès temporaire et Qt offscreen fonctionnent, lecture Git de copie existante fonctionne. Git 2.56.1.windows.2 et 2.56.0.windows.4 : 6/6 init backend files/défaut échouent sur verrou HEAD, 3/3 reftable réussissent ; témoin hôte 9/9. Reftable limité au processus : init/add/commit/branch/switch/status réussissent 7/7, clone local échoue encore, y compris chemin relatif ou destination précréée ; clone hôte 4/4. Une enceinte imbriquée refuse ses droits. Ne pas modifier le format réel ni contourner les protections. Les tests de structure sans Git imbriqué passent 20/20 + 1 exclusion.

`80f887c` : 7 défauts de portée/exclusions réparés, 223 tests Windows puis 48 ciblés. Exclusions historiques explicites non exécutées, aucune preuve inventée ni relance inutile. Cause Git/enceinte imbriquée localisée ; qualification hôte distincte et diagnostic individuel encore nécessaires. `a21ae85` : 3 anomalies Structure, 26 + 7 tests et captures Qt Windows 960/1240 ; `4e1eb90` : 6 anomalies de consentement et retours asynchrones, 17/17 tests. Les trois commits publiés sur developpement, main intacte.

## 2 janvier 2027 - G1.8 et G3, preuves ciblées

- `2e15f98` : publication après intégration autorisée, consentement par projet/remote/branche, refus branche stable/divergence/destination changée, push normal, confirmation du SHA distant et reprise idempotente après perte de confirmation. Dépôts Git locaux réels et Qt : 203 tests ciblés moteur/sélection, 132 voisins GUI, aucun échec. Les commandes de complément et de comparaison avant/après gardent import-mode et cache ; les droits et limitations du banc restent à diagnostiquer. Publication distante de ce code par superviseur vérifiée, pas encore publication depuis application vers le vrai dépôt GitHub.
- `d72f3cf` : 4 défauts reproduits puis corrigés (recherche FTS opérateurs/accents/répétitions, double comptage corrections). 155 tests natifs, 25,68 s. Lecture locale des deux missions réelles b46029ae/1a7c46a2 : aucune étape correction exécutée, avis non indépendants, critères non vérifiés ; absence justifiée de souvenir validé. Rappel et invalidation sur une vraie correction restent à prouver ; aucun relâchement des garde-fous.

## 2 janvier 2027 - recette ciblée de l'interface (G2/G4)

- `2797d94` : restitution des missions et maintien de la feuille de route documentaire après approbation d'une mission ; 520 tests ciblés réussis, dont correction des actions de reprise et 32 réussites/1 exclusion sur le contexte. `325d364` : intitulés métier des huit capacités G1, 26 réussites/1 exclusion.
- `1fd2898`, `f148614`, `507f809` : navigation contextuelle Projet/Structure, verdict courant distinct des mesures historiques, envoi et annulation de la demande.
- `34ebe2a` : tests Qt Windows des actions Outils/Agents (3 cas réussis), absence de sélection Gestion, confirmation d'archivage explicite et message MXC lorsque le moteur est indisponible (3 défauts reproduits, 10 tests réussis après correction avec les cas de contexte). 59 tests voisins réussis, 1 exclusion. Pas d'appel IA ni action sur un profil réel. Gitleaks sans alerte, `developpement` distant vérifié, `main` intacte. Recette ciblée Qt, non qualification exhaustive des boutons sur un projet réel.

## 2 janvier 2027 — deux missions réelles successives (G1, preuve partielle)

Base `ab1ac76` publiée sur `developpement` ; `main` intacte. `b756b74` : 24 tests ciblés natifs + 1 exclusion, défaut reproduit avant correction. `ab1ac76` : 25 ciblés + 1 exclusion, défaut reproduit avant. Ollama a échoué, Claude a repris automatiquement. `a630dac` : erreur `None.startswith` du cadrage corrigée, 3 tests ; mission 2 créée automatiquement après redémarrage, sans recréation manuelle. Missions intégrées avec réserves acceptées par intervention ; contrôles élargis sous enceinte non concluants (337 échecs/erreurs préexistants, causes non établies). **Limites :** Q-A à Q-I non démontrés, interventions non nulles, aucune mission sans Claude/Codex. Publication automatique autorisée et contrôle approfondi automatique : décisions, non implémentées. Détail par capacité : [ROADMAP](ROADMAP.md#g1-détaillé-par-capacités--2-janvier-2027).

## 1er janvier 2027 — qualification du candidat commun (avant recadrage UX)

- `877768f` (produit identique à `441fede`) : 370 tests ciblés réussis, 1 exclusion Windows de lien symbolique ; protections 73/73 Windows et 71 réussis sous MXC, 2 exclusions attendues (outils prêtés par MXC). Aucun échec.
- `441fede3269cb3baea0f1148492600936d1bd1d6` : correctif du banc uniquement (chemins d'exécution et mode importlib, deux suites homonymes). 82 tests sur le vrai lanceur, aucun échec ; suite intégrale `tests executor/tests qualification --import-mode=importlib` : **2 865 réussis, 3 exclusions (liens symboliques Windows non autorisés), 9 sous-tests réussis, 2 868 identifiants distincts, exit 0**, 1 967,06 s. XML individuel contrôlé sans doublon. Première collecte avait échoué ; aucun test supprimé. Preuves locales `qualification-commune-877768f/global-v2.*`, `protection-windows.*`, `protection-mxc.*`, `cibles.*`, `homonymes-v2/summary.json`.
- RC10 installée et démarrée séparément, mais révision source non attestée par l'installation. Retour utilisateur : erreur relais Ollama PyInstaller, ancienne décision M19 et anciennes missions encombrantes, densité des pages. Correctifs UX en cours, non qualifiés ; contrôle portable et G5 restent indispensables. Aucune présentation des 2 865 tests comme preuve d'un résultat opérationnel complet.


## Consolidation complémentaire — 1er janvier 2027, 16 h–18 h

Candidat de code gelé : `66fda466a63aa436c55c4d90a450c58f89108854`. Le candidat précédent cd95891 et son dossier portable restent intacts. Convergence locale des PR 18 / 19 ; aucune intégration distante ni installation. Les deux erreurs historiques d'AppContainer sous Windows Server (Python processus/fichiers temporaires ; Node sans package.json) sont identiques dans les runs PR18 53141473347 et PR19 53155476195. Les autres shards, dont GUI, sont verts. Le banc natif Win11 est distinct.

- **Retrait d'accord :** le retrait après la dernière lecture pouvait créer une mission suivante et enregistrer une approbation automatique injustifiée. Verrou local, relecture exacte de l'accord et conservation du retrait ; quatre contre-exemples échouaient auparavant et réussissent après. 63 identifiants Linux comparés (35 échecs natifs inchangés), puis contrôles Windows. Suite ciblée 269 : 260 réussites, 9 défauts du banc (Qt absent dans la mauvaise venv et constructeur de fixture non appelé) ; recontrôle 17/17 dans la venv qualifiée.
- **Cadrage :** séparation de la mission courante avant lecture et synthèse, suite explicitement nommée conservée textuellement, pas de route IA non autorisée, fichiers futurs et immuables contrôlés. Comparaisons facultatives non bloquantes uniquement pour un lot ordinaire vérifié, niveau non abaissé. Réparation bornée réutilisant le mécanisme de couverture : seuls les identifiants manquants peuvent être redemandés ; contradictions, niveaux complexes, questions et périmètre incohérent restent bloquants. Correction déterministe de la confusion entre stock.py et test_stock.py (noms complets, ponctuation et guillemets). Suites ciblées distinctes : 265/265, 76/76, 91/91, 91/91. Les cas simulés ne sont pas des preuves d'autonomie d'un modèle.
- **D65 :** les réponses de lecture de fondations encore valides sont réutilisées lors d'une correction ; 10 tests natifs réussis. Une décision modifiée ou document modifié impose une relecture. IA simulées ; le témoin documentaire historique reste à éprouver réellement.
- **Hygiène :** Ruff E9,F : 16 alertes corrigées (imports, variables, fixtures, export compatible gardé), 0 restante sur src/tests/qualification/executor ; 157 tests réussis, une exclusion attendue (symlinks Windows). Gitleaks : 105 commits depuis 6408c1b, historique et arbre suivis sans alerte, diff check propre.
- **Outil local :** sur un projet fictif, deux caches représentant 7 Mio (7 340 032 octets) sont mis en quarantaine puis restaurés octet pour octet ; fichier protégé refusé. Zéro suppression, espace disque libéré 0, zéro mission, zéro IA, branche témoin intacte. Dialogue Qt réel vérifié, aucun choix par défaut, éléments protégés non cochables, actions inactives sans sélection, risque complet disponible au survol. 16 tests réussis ; preuve GUI sur le code exact 66fda46. Ce n'est pas un nettoyage réel du PC ni une recette G5 intégrale.

### Démonstrations réelles : limites

Sur des données exclusivement fictives et des copies distinctes, 13 appels gratuits (12 Qwen3.5:9b, 1 Qwen2.5-coder:7b), zéro dépense supplémentaire. Les améliorations ont permis une première mission correctement séparée et une suite exacte annoncée, mais aucun de ces sept cadrages finaux n'a été validé pour le lancement : comparaison facultative, couverture manquante ou contradictoire, ou tentative du modèle alternatif de modifier le test déclaré immuable. Les arrêts sont légitimes ; aucun lancement erroné, aucun changement de projet de référence. Aucun niveau avancé indépendant n'est revendiqué à partir de ces essais. Le quota Claude/Codex n'était pas établi dans les limites autorisées, donc aucun appel payant ni de consommation incertaine.

Preuves précédentes préservées : une mission fictive livrée, deuxième développée et reprise seule mais suspendue ; défaut de raccord mural FICSIT AI corrigé sur copie et 27/27 tests verts (dont oracle indépendant 8) sans livraison ni intégration, pas de preuve en jeu. **G5 : 0/2 démonstrations Q-A à Q-I intégrales.** La priorité suivante après cette qualification reste FICSIT AI, puis Skali.

### Qualification du candidat gelé

- **Windows standard (code exact 66fda46) :** reprise complète dans un nouveau banc, démarrée à 17 h 31 et terminée à 18 h 04, sortie 0, 2 001,436 s. Comparaison des identifiants collectés avec chaque élément JUnit : 2 749 attendus et 2 749 présents, tous uniques, aucun manquant ni inattendu ; 2 747 réussites, 0 échec/erreur, 2 exclusions attendues (liens symboliques refusés par Windows). Le compteur agrégé de l'en-tête XML indique 2 758, soit neuf de plus que les éléments testcase ; seul le décompte nominatif fait foi. La première tentative avait été interrompue par une coupure de connexion à 49 %, sans JUnit final ; elle ne compte pas comme un succès. Le candidat intermédiaire f86ad0c avait également obtenu la sortie 0 : 2 738 éléments testcase, 2 736 réussites et deux exclusions (en-tête agrégé 2 747, même écart de neuf). Preuves : gate.txt, exitcode.txt, junit.xml, identites.json, pytest.log conservés sur le banc.
- **MXC natif (code exact 66fda46) :** 79 cas : 77 réussites, 0 échec/erreur, 2 exclusions attendues (les outils sont prêtés directement par MXC), 114,198 s, sortie 0. Moteur existant 1.3.0, Git, Node/npm et barrières testés. Aucun appel IA ; ne vaut pas qualification G5.
- **Portable de recette (code exact 66fda46) :** fabrication et essai de démarrage réussis, tableau de bord actif en 0,91 s, 251 fichiers, trois bases intègres, profil fictif et zéro mission. SHA-256 exécutable `333b0a115c6d8b07f2913f93bf022fc924df3da94df0597c516be0a4102455bf` ; moteur MXC identique à la référence. Le banc a arrêté le processus de force ; fermeture normale non testée. Lancer via le script isolé fourni ; aucun remplacement d'installation ni accès aux projets utilisateur. Recette utilisateur réelle restant à effectuer.
- **Verdict :** qualification technique locale du candidat réussie, qualification opérationnelle G5 incomplète. Aucun envoi ni fusion distante de ce candidat, aucune installation, aucun coût additionnel. Les références personnelles sont intactes. L'édition documentaire suivante ne change pas le code testé.


## Situation du candidat local — 1er janvier 2027, 15 h 26

Candidat code `cd95891b2a690267081247d8179272e8612ff9b8`, branche de recette isolée. L'état technique ne vaut pas qualification opérationnelle.

| Axe | Preuve obtenue | Limite actuelle |
|---|---|---|
| Qualification Windows standard | 2 711 entrées JUnit : 2 709 réussites, 0 échec, 0 erreur, 2 exclusions attendues (liens symboliques, privilège Win11 absent), 1 888,058 s, sortie 0. Révision exacte cd95891. Le candidat df34067 précédent : 2 707 réussites et 2 exclusions, 1 900,139 s, sortie 0. | Suite automatique locale ; elle ne qualifie pas seule une IA ni le comportement en jeu. |
| MXC natif (Win11) | Code exact cd95891, moteur MXC 1.3.0 déjà épinglé, Python 3.12.10 ; 79 entrées : 77 réussites, 0 échec/erreur, 2 exclusions attendues (MXC prête directement les outils, sans miroir AppContainer), 111,316 s, sortie 0. | Git, Node/npm, confinement, barrières et arrêt des descendants éprouvés ; aucune génération IA. Ce contrôle natif ne remplace pas la qualification opérationnelle G5. |
| Reprise et continuité | PR 9, 10, 12, 15 et convergences : 399, 372 et 164 tests ciblés réussis. Reprise des parties acceptées, reprise de mission après réouverture, retour des IA, conservation de tous les auteurs. | Les incidents de la suite complète Q-A–Q-I restent à démontrer ensemble en réel ; ne jamais confondre simulation et preuve réelle. |
| Cadrage local | 192 tests sur la partie approuvée, 113 tests de couverture partielle, et un essai Ollama Qwen3.5:9B réel sous MXC : 13,125 s, 1 019/175 jetons, 0 €, six exigences manquantes correctement associées sans réécrire R7. | Fixture de métadonnées reconstruite par le superviseur, pas un replay brut ni une mission livrée. Cadrage initial global par IA locale encore non démontré. |
| Autonomie de mission | Objectif-Cadre : deux missions enchaînées sur un accord initial, première livrée, deuxième développée et reprise seule après fermeture, tests et deux oracles privés verts, 5 vrais appels gratuits. Objectif-Mécanique : première livrée, seconde arrêtée au cadrage incomplet, 4 appels gratuits, oracle et référence intacts. | Cadre initial fourni par le superviseur. Deuxième livraison indisponible : contrôle avancé indépendant pour Objectif-Cadre, cadrage incomplet pour Objectif-Mécanique. **G5 : 0/2 démonstrations complètes**. Aucun statut de livraison forcé. |
| FICSIT AI | Défaut réel de raccord mural corrigé sur copie, 27/27 tests (19 du projet + 8 oracle indépendant), un appel Qwen9b gratuit, reprise au même commit, seul fichier raccord_mural.py modifié. | Contrôle indépendant avancé non disponible ; livraison suspendue, aucun changement de la référence et aucune validation en jeu. |
| Ergonomie | Rapports D66 : 378 tests de convergence, 26 tests ciblés sur indicateurs et lisibilité ; deux rapports provenant de la vraie recette fictive revus visuellement avant/après, quatre volets, distinction livraison / intégration / suspension et contrôle manquant. | Non installé ; recette utilisateur complète reste nécessaire. |
| Hygiène | Gitleaks (code cd95891) : 88 commits depuis l’amont 6408c1b, historique et archive de l’arbre suivi, 0 alerte, sorties 0 ; diff --check propre. Recontrôle après document 42f46d3 : 89 commits, 0 alerte historique et arbre. Un dernier recontrôle accompagne la présente preuve MXC. | Aucun push ni fusion distante de ce nouveau candidat. Le candidat 9faafc2 précédemment autorisé reste sur sa branche isolée. |
| Portable | Fabriqué à partir du code cd95891, démarrage du tableau de bord en 0,69 s sur profil fictif, 251 fichiers, trois bases intègres, moteur MXC identique, aucune mission ni appel IA. Processus arrêté par le banc (fermeture normale non testée). SHA-256 exe 3e5efc0a1cf831e29c178dc7a125608e532af402c962ae7d9d929ec6f758d79f. | Qualification de démarrage sur profil fictif distinct, pas d'installation ni accès aux projets utilisateur. |

### Preuves techniques et limites datées

- `f8a5f4e` : PR10/12, 372/372 tests, 541,152 s ; `1936e6b` : cadrage de suite, 192/192, 233,633 s ; `3a323e0` : rapports et qualification, 378/378, 363,049 s ; `e1dbcb5` : indicateurs et résumé, 26/26, 119,506 s ; `d8c879b` : reprise de parties et multi-auteurs, 164/164, 80,134 s ; `a715ba1` : réparation de couverture partielle, 113/113, 10,581 s. Aucun échec ni exclusion sur ces lots. Résultats ciblés, non additionnés comme un nombre de tests différents.
- Rejeu pytest d'origine `535be29` : 104 tests verts, dont vrai Git/pytest avant/après ; une seule tentative de preuve sur le commit de départ, restauration du bon head, aucune promotion d'un contrôle non qualifié.
- Objectif-Cadre, code `f8a5f4e`, run `8c941b88` livré `ead3d1b`, deuxième `c712a170` enchaînée sur ce commit, correction `d0b335d` conservée et reprise seule ; deux tests et compileall verts, oracle privé des deux comportements vert, tests d'origine inchangés (blob Git identique malgré CRLF). Aucun résultat intégré. Relevé corrigé : Q-B, Q-C, Q-I prouvés pour ce scénario ; Q-A, Q-D, Q-E, Q-F, Q-G non prouvés, Q-H à constater. 5 appels réels (12 121/1 757 jetons), coût 0 €. La réalité est attestée par le journal externe, pas par les noms d'adaptateurs.
- Objectif-Mécanique, code `d8c879b`, run `82cb425a`, base `f6e720e`, résultat `74c9629`. Premier lot : 1 test rouge sur 2 avant, 2/2 après, 1/1 oracle privé, code stock.py uniquement. Deuxième cadrage partiel, 6 exigences non reliées, aucun départ. 4 vrais appels, 0 €, référence et oracle intacts. Candidat gardé et non forcé.
- Correction `a715ba1` : une seule réponse structurée pour les IDs manquants d'une suite approuvée strictement nommée ; les assignations valides restent fixes, contradiction refusée, périmètre et niveau standard conservés. Une lecture Ollama réelle sur fixture synthétique reconstruite à partir de la proposition précédente (R7 fixé par superviseur) valide tous les neuf contrôles, aucune écriture de code ni nouvelle mission. Ce n'est pas une nouvelle preuve G5.
- Références de projet d'origine vérifiées intactes : AI Coordinator `09406bd`, FICSIT AI `3f923d3` (trois commits locaux préexistants). Aucun coût supplémentaire, aucune installation.

### Convergence, sélection locale et qualification finale (14 h 22–15 h 24)

- `a715ba1` : première suite globale Windows, 2 699 entrées, 2 687 réussites, dix échecs, deux exclusions attendues. Les dix échecs ont la même cause : l'affichage du rapport demandait un niveau de compétence inutile et absent des anciennes étapes de tests. Le lot n'est pas déclaré qualifié. `df34067` corrige l'affichage sans modifier les tests ni les niveaux réels des auteurs ; 32/32 tests de sélection et rapport, dont les dix précédemment en échec, et 343/343 tests de non-régression des modèles, relai, cadrage, enchaînement et parties conservées. Résultats ciblés (1,162 s et 341,668 s respectivement).
- `ed8c25b` : niveau et capacités du modèle répertorié Qwen3:8b respectés : économique, lecture seulement. Ses succès de lecture ne remplacent pas une requalification. L'inventaire reste disponible si le modèle par défaut n'est pas installé. Quatre régressions reproduites puis corrigées, reprises dans les 343 tests.
- `77378d6` : convergence PR 17 ; un fichier manquant n'est pas un incident réseau. Le relevé Q-G distingue l'échec antérieur réellement constaté (preuve nominative exacte sur version d'origine ou baseline exécutée) d'un nouvel échec, d'un défaut non vérifié ou d'une partie non lancée. Les tests échoués avant la mission ne sont jamais déclarés réussis. Aucun contrôle indépendant ni critère final supprimé.
- `cd95891` : priorité des révisions Ollama exactes dont les tâches bornées ont été éprouvées, plutôt que le tri alphabétique des noms ou un simple nombre de paramètres. Un modèle personnalisé reste disponible ; révision modifiée ou ambiguë non assimilée à la preuve historique. L'exclusion volontaire et le relais après des échecs répétés restent possibles. Deux régressions reproduites, deux tests mini corrigés, contrôle large et suite globale : 306/306 réussites, 95,254 s, zéro échec/erreur/exclusion ; suite Windows exacte cd95891 également verte.
- Inventaire réel (aucun appel de génération, profil fictif distinct) : les dix modèles sont découverts avant et après correction. Avant, un modèle spécialisé FICSIT non qualifié pour le travail général était choisi par ordre alphabétique au niveau courant. Après, les révisions exactes Qwen2.5-coder:7b et Qwen3.5:9b sont reconnues ; lecture économique Qwen3:8b, lecture et écriture courantes Qwen2.5-coder:7b. En écriture économique sans modèle éprouvé, le modèle courant peut être sélectionné mais reste courant et ne réduit jamais l'exigence de contrôle. Ce relevé de sélection n'est pas une nouvelle preuve de réussite d'une mission.

## Historique du candidat local — 1er janvier 2027, 10 h 54

Les résultats distinguent validation technique, essais réels des ressources IA
et aboutissement opérationnel. Les sections datées ci-dessous constituent
l'historique, pas l'état courant. Candidat code `7d110c81facb558435c9240766498977a364f2cb`, isolé.

| Axe | Preuve obtenue | Limite actuelle |
|---|---|---|
| Qualification globale Windows | 2593 entrées JUnit : 2591 réussites, 0 échec, 0 erreur, 2 exclusions prévues de liens symboliques, 1545,886 s, sortie 0. Contexte Python, diagnostic SEARCH, pilotage de mission réelle renforcés. | Suite Windows standard ; pas une preuve d'autonomie complète. |
| Pilotage, ergonomie et cycle de vie | 220 contrôles ciblés des repères ; captures réelles Projet/Structure sur copie FICSIT, sources/lignes et prochaine action visibles avant cadrage, sans faux pourcentage. Cycle de vie réel déjà éprouvé sur profil fictif. | Cadrage à confirmer ; recette utilisateur complète et installation non effectuées. |
| IA locale et gratuite | Ollama qualifié sur cinq capacités bornées ; TDD réel Qwen : 11,45 s, 4 tests et 56 vérifications d'oracle. DeepSeek gratuit : contrôle de défauts semés et réels sur bancs bornés. | Aucun contrôleur qualifié avancé ; pas d'assouplissement pour travail complexe/sensible. |
| Reprise documentaire locale | Sur copie FICSIT : 327 éléments repérés, 24 hors budget, douze appels Qwen 9B en deux séances, trois troncatures, neuf réponses valides persistées (quatre reprises sans répétition, cinq nouvelles). Coût additionnel nul. | Suspension volontaire au plafond de six appels par séance ; cadrage complet non obtenu, aucune mission créée. |
| Autonomie de bout en bout | Deux petits travaux successifs livrés et intégrés sur projet fictif avec réserve acceptée dans le scénario et oracle indépendant ; relais gratuit et Qwen local. | G5 : deux démonstrations Q-A-I complètes encore non prouvées (0/2). Pas de revendication d'autonomie complexe, ni de livraison réelle FICSIT. Mission raccord mural FICSIT : 27/27 tests réussis après amélioration du contexte et un unique appel Qwen local, reprise au même commit ; livraison suspendue au contrôle indépendant avancé. |
| Qualité des tests | Contre-épreuves réelles de trois défauts sur la caisse : 2/3 détectés, puis 3/3 après ajout d'un test Unicode sur une copie d'oracle. | Preuve bornée ; aucune livraison automatique de la caisse. |
| Opération PC | Diagnostic réel en lecture seule : 16 domaines, 48 constats, 3 analyses bloquées. | Résultat partiel, aucun nettoyage réel. |
| Propreté de livraison | Candidat précédent 9faafc2 publié sur branche isolée avec accord, Gitleaks arbre suivi et 201 commits (fusions incluses), zéro résultat. Convergence locale avec 70fb681 (PR 8), arbre identique au candidat précédent avant les nouveaux correctifs. | Aucune publication de ce nouveau lot ni fusion ; hygiène finale à revérifier. |

Candidat actuel isolé, sans publication nouvelle ni installation. Les projets
FICSIT AI et Skàli de référence restent intacts. Les preuves historiques
c446fd8 (2479 réussites, 2 exclusions, 9 sous-tests, 1527,03 s),
46fbfe1 (2455 réussites), 106eb83 (2449 réussites), et 9f0f0d7
(2573 réussites, 2 exclusions) restent acquises pour leurs révisions.
Le portable du code 0d10868 démarre sur profil fictif (0,94 s, trois bases
intègres, moteur MXC identique) ; la reprise du point documentaire est
prouvée, mais la livraison autonome de développement reste à éprouver. La décision P0 de la PR 5
est restituée sans changement de code dans INTELLIGENCE_ADAPTATIVE_POST_V1.md.

## Contexte, correction et pilotage sur mission FICSIT reale - 1er janvier 2027, 12 h

- Convergence locale : `b2fa5a7` conserve exactement l'arbre de `9faafc2` et rattache `70fb681` (PR 8). Aucun changement de la branche distante.
- `550c6d5` : contexte de fichier Python existant et declarations approuvees (AST, sans execution), compactage des seuls diagnostics strictement identiques avec tous les identifiants. Deux echecs reproduits, dix tests cibles reussis. Sur le vrai fichier FICSIT : contexte de declarations 0 a 2533 caracteres ; quatre traces identiques 12000 a 313 caracteres. Rejeu reel : 21/26 tests contre 14/26, un appel local contre cinq. Le correctif comparait encore les mauvais objets ; cinq echecs d'oracle et suspension, pas de livraison.
- `df3c5d5` : un extrait Python explicite peut conserver 6000 caracteres si le budget le permet, sinon debut/fin et marque d'omission ; diagnostic exact de SEARCH absent/ambigu ou syntaxe invalide pour le relais. Deux echecs reproduits, dix tests cibles reussis. Le fichier reel de 4171 octets contient desormais la fin utile a budget 3000 et l'ensemble a budget 6500. Refus de patch et rollback conserves.
- Banc OrientationMural-CodeExact-20270101, run 3f23463e-6b2b-4350-9e57-e9b8574e487d, version AI Coordinator df3c5d5 : copie FICSIT base 16b1066 avec test de regression visible pre-ecrit, oracle prive fixe SHA-256 d490e7c900dcb72ec8007aae5d79a047bf1571a0cdfa0aee524db76b029ae0db. Baseline independante : six echecs sur neuf tests (dont le test visible). Qwen3.5:9B produit d39a4fd en 21,70 s, un appel, cout additionnel nul. Seul raccord_mural.py modifie. Suspension apres commit puis reouverture du service : meme execution, meme commit, pas de reecriture. 19 tests du projet reussis (18 existants et un visible) et 8 d'oracle independant, soit 27/27, zero echec/erreur/exclusion. L'ancien banc 18/18 sur source sans test rouge a ete confirme separement. Interpreteur FICSIT fourni explicitement. Les references/oracle restent intacts. Controle independant avance indisponible : mission suspendue, aucun resultat integre, aucune validation en jeu. Ni G5 complet ni generalisation a tout developpement.
- `7d110c8` : deux defauts UX reproduits puis corriges, cinq tests cibles verts. Dashboard et Missions indiquent les tests de la copie et le controle independant restant, distincts des verifications directes du projet. Captures Qt hors ecran (960x640, 1240x800, 1440x900), neuf avant et neuf apres sur profil fictif et copies des DB de mission, aucune IA ou mission supplementaire. 19 tests du projet affiches, mission suspendue non integree, 62 % du parcours mission (5/8 etapes), aucun pourcentage global invente. Rapport des bancs UX-MissionReelle et UX-MissionReelle-Claire.
- Windows standard sequentiel exact 7d110c81facb558435c9240766498977a364f2cb : 2593 entrees JUnit, 2591 reussites, zero echec/erreur, deux exclusions attendues (liens symboliques), 1545,886 s, code 0. Preuves locales `.local/recette-globale-7d110c8-sequentielle`. Pas d'assimilation a la qualification avancee ou a la livraison en jeu.

## Démonstrations complémentaires du 31 décembre 2026

- Cycle de vie réel du candidat 106eb83 : projet fictif avec trois assertions locales réussies, clôture par les vrais dialogues Qt (note obligatoire), modification bloquée après clôture, annulation puis confirmation de l'archivage, fermeture normale, relance dans un deuxième processus et réouverture pour évolution. Identité, référence de coordination, notes, brouillon et fichiers préservés ; aucune mission créée. Trois bases SQLite intègres après chacune des deux fermetures. Pas de mission historique exécutée dans ce scénario. Rapports du banc isolé de cycle de vie (archive.json, reopen.json).
- Reconnaissance Android/Kotlin et Java/Maven : quatre échecs reproduits sur des dépôts fictifs, correction en lecture seule. La découverte identifie désormais Gradle, Kotlin, les fichiers de tests et le manifeste Android sans assimiler tout Gradle à Android. Le contrôle direct signale explicitement que les tests Gradle/Maven ne sont pas encore automatiquement qualifiés (cinquième échec reproduit puis corrigé). 194 tests ciblés réussis, 1 ignoré, zéro échec. Avant/après sur le même dépôt Android fictif : fichiers intacts.
- Contextes Android de l'IA locale : deux échecs reproduits (fichiers Kotlin/Gradle/XML ignorés), puis correction limitée aux fichiers explicitement nommés, caches Gradle/Kotlin/IDE exclus et périmètre inchangé. 99 tests de régression réussis. Une lecture réelle Qwen3.5:9B sous MXC, 12,14 s, coût nul, restitue exactement les trois faits indépendamment vérifiés (fonction total, compileSdk 35, libellé Recette), sources intactes. Cela qualifie uniquement cette lecture, pas un build ou une livraison Android. Rapport local preuve-lecture-android-ollama.
- Faisabilité Gradle/MXC : Gradle 8.13 et JDK 17 existants démarrent hors réseau dans l'enceinte avec prêt en lecture seule des deux distributions. Compilation Java principale possible, compilation des tests séparés échouée. Diagnostic indépendant : classe compilée lisible, chargement de classe possible, mais résolution Java de chemin réel refusée dans MXC (AccessDeniedException). Une variante JAR exécute trois assertions mais javac signale encore cette exception malgré son code de sortie nul ; ce n'est pas une validation complète. Ne pas assouplir les protections ni déclarer qualifiés Gradle, Android ou Maven. Aucun SDK/téléchargement, installation, coût supplémentaire ou projet réel modifié. Rapports locaux : preuve-gradle-mxc, preuve-gradle-mxc-diagnostic, preuve-javac-classpath, preuve-javac-jar.

## Recette de missions successives simples - 31 décembre 2026, 20 h

- Premier scénario sur le candidat 46fbfe1 : Qwen3.5:9B local (22,42 s, coût nul) extrait correctement la demande mais les contraintes de contexte entraînent une synthèse locale sans lot exécutable. Aucune mission lancée. Budget VRAM libre mesuré localement à 0,3 Go ; conserver la limite de sécurité de 4096 tokens.
- Variante contrôlée, même correction fictive, consigne plus concise et coordinateur gratuit distant : DeepSeek gratuit réel obtient un lot sans question (60,84 s, 0), Qwen3.5:9B réalise la seule modification double.py (11,34 s, 0). Le test initial échoue, le test après correction et compileall réussissent, puis l'oracle caché préconstruit réussit sur six entrées sur une copie de la version 43f460d. Le contrôle final reste suspendu faute de niveau avancé, aucun résultat livré/intégré et seconde mission non déclenchée. L'original fictif reste intact.
- Cause supplémentaire reproduite : le contrôle borné rejetait même compileall approuvé réussi avant et après, pourtant complémentaire aux vrais tests comportementaux. Correction : ne considérer que les tests réels dans la preuve de régression et autoriser uniquement ce contrôle syntaxique standard comme supplément avec preuve d'exécution exacte, succès avant/après et aucune réserve. Outil inconnu, non autorisé, incomplet, en échec, preuve primaire absente ou critères trop nombreux : contrôle borné refusé. Le cadrage invite à regrouper les critères redondants pour une petite correction sans supprimer d'exigences ; le plafond du contrôle borné et sa réserve d'acceptation restent inchangés. 247 tests ciblés réussis. Une nouvelle démonstration réelle du parcours est nécessaire ; ces tests ne prouvent pas à eux seuls la livraison autonome.
- Recontrôle réel du candidat proportionné 20241ba (mêmes modèles et demande) : DeepSeek gratuit cadre un lot et trois critères, Qwen3.5:9B corrige, preuve comportementale et contrôle indépendant borné gratuits réussis. L'oracle caché préexistant confirme six cas ; la première mission dc5030f est livrée puis intégrée sur le projet fictif, après acceptation de la seule réserve par le scénario. La deuxième demande prend exactement la version intégrée avec un nouveau test pré-écrit. Elle est cadrée et le modèle propose la bonne expression, mais le patch refuse une présentation en une ligne de la fonction existante à deux lignes. La seconde mission est suspendue ; la livraison autonome de bout en bout n'est pas prouvée.
- Correctif de représentation Python : rapprochement lexical unique, exclusivement d'une fonction de premier niveau à une instruction return (deux lignes source, une ligne dans la proposition), même en-tête exact, aucune ambiguïté ou remarque/commentaire masqué, conservation des fins de ligne et de l'indentation. Les remplacements non uniques, signatures modifiées, fonctions décorées/imbriquées ou expressions différentes avant correction restent refusés. 175 tests ciblés réussis, puis 93 tests d'application de patch après durcissement des lignes physiques et test Unicode. Le JSON exact rejeté par la deuxième mission a été rejoué sans appel IA, sur une autre copie de c16a2cb. Seul triple.py modifié (39deb13), deux tests existants, compileall et deux tests de l'oracle privé réussis sous MXC. Mission originale inchangée et toujours suspendue, aucun faux statut livré/intégré. Rapport local preuve-patch-rejoue-stage2/rapport.json.
- Preuves locales (bancs isolés) : demonstration-missions-successives-46fbfe1, demonstration-missions-successives-relais-46fbfe1/ (dont oracle-suspension.json), validation-controle-preuves. Aucun coût supplémentaire, aucune publication ni projet utilisateur modifié.

## Qualification Ollama réelle du 29 décembre 2026

| Capacité | Modèle | Résultat | Preuve |
|---|---|---|---|
| Lecture | `qwen3.5:9b` | Réel, validé sous MXC | Défaut identifié sur fixture: soustraction au lieu d'addition; 3,479 s; 93 tokens lus, 83 produits |
| Développement | `qwen2.5-coder:7b` | Réel, validé sous MXC | Patch proposé `return a + b`; 8,522 s; coût 0 |
| Correction | `qwen2.5-coder:7b` | Réel, validé sous MXC | Correction proposée exacte; 1,451 s; coût 0 |
| Contrôle | `qwen3.5:9b` | Réel, validé sous MXC | Verdict approved, aucune issue; 11,137 s; coût 0 |
| Lecture économique | `qwen3.5:4b` | Réel, non qualifié | Défaut non identifié sur le premier fixture; aucune conclusion générale |

Configuration testée : RTX 4060 Laptop 8 Go, i9-13980HX, 16 Go RAM, Ollama 0.40.26, contexte 4096, num_predict borné. Le trafic Ollama passe par MXC avec une route loopback unique. Aucun Claude, Codex, appel facturé ou changement FICSIT AI. Mesures détaillées : `.local/qualification-ollama-20261229.json`.

**Référence historique : [qualification finale](#qualification-finale-du-produit)**, 25 décembre 2026, mise à jour le 26, version 1.1.0rc15. Suite : [programme de clôture](#essais-de-lutilisateur-pour-la-v1).

## Consolidation du 29 décembre 2026

| Contrôle | Résultat | Limite |
|---|---|---|
| Socle vérifié | `developpement` au commit `6fc670e`, worktree isolée `consolidation/final-20261229` | Aucun changement sur `main` |
| Références sauvegardées | Pointeurs locaux/distants sous `refs/archive/pre-consolidation-20261229-final/` | Les worktrees restent séparés |
| Acquis déjà intégrés | universelles IA, D66, perf rc17 et cadrage consolidés | Pas de refonte globale |
| Travaux conservés | R123, R2, M4, qualification IA locale, docs et performance | Modifications concurrentes non écrasées |
| Tests ciblés | 89 tests réussis en 25,35 s | Cadrage, exigences, sources et réflexion uniquement |
| Compilation | `py_compile` réussi; `git diff --check` réussi | |
| Suite complète | Non conclue | `PySide6` absent; conflit de collecte entre deux modules homonymes `test_ressources.py` |
| IA réelle/dépense | Aucun appel | Résultats exclusivement locaux/simulés |

Les lots ci-dessous gardent l'état du 23 décembre 2026, version 1.0.0, livrée sur décision de l'utilisateur avec des validations différées.

| Signe | Sens |
|---|---|
| **Réel** | Constaté avec une vraie IA, un vrai service ou un vrai projet |
| **Testé** | Tests automatisés réussis, avec des agents simulés si nécessaire |
| **Codé** | Écrit, sans preuve suffisante |
| **Différé** | Pas encore validé en réel ; reporté après la livraison par l'utilisateur |

Une ligne « Testé » n'est pas une validation réelle.

## Lot 1 — Espace projet et huit actions
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Demande libre, missions, résultats et outils au même endroit | Testé | `test_parcours_complet`, écran contrôlé sur une copie des données de l'utilisateur | `dashboard_view.py`, `main_window.py` | |
| Huit actions qui préparent une demande, sans IA avant l'envoi | Testé | `test_une_action_prepare_la_demande_sans_appeler_d_ia` | `workspace.py`, `scoping_view.py` | |
| Faits réunis sans IA et transmis | Réel | Les huit actions ont tourné avec Claude : deux sur de vrais projets, six sur un projet jetable ; constats exacts, projet intact ; `test_the_remote_default_pointer_is_not_a_branch` | `workspace.py`, `reflection.py` | Cadrages observés ; les missions proposées n'ont pas été lancées |
| Tests mesurés avant la demande, après accord | Réel | Programme installé, à la souris : 1 réussi et 1 ignoré, transmis à Claude ; `test_les_tests_sont_mesures_avant_la_demande` | `orchestrator.py`, `coordination.py` | |
| Aucun parcours d'exécution parallèle | Testé | Même cadrage et même confirmation que la demande libre | `coordination.py` | |

## Lot 2 — Catalogue actif et recherche d'outils
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Le catalogue influence le raisonnement | Réel | Claude a écarté Ruff, refusé au catalogue, alors que la demande le réclamait | `toolbox.py`, `framing.py` | |
| Un refus s'impose jusqu'à la livraison | Réel | Mission du 23/12 : Ruff absent du résultat ; `test_catalogue_tools_really_run_and_refused_ones_are_corrected` | `orchestrator.py` | |
| Un outil validé est réellement lancé | Réel | compileall lancé avant et après deux missions réelles ; `test_a_validated_local_program_becomes_a_real_command` | `toolbox.py` | Quatre contrôles connus seulement |
| Choix selon technologies, autorisations et présence sur le poste | Testé | `test_offers_only_relevant_tools` | `toolbox.py` | |
| Recherche publique gratuite, mots généraux seulement | Réel | Recherche GitHub : cinq candidats, aucune erreur | `veille.py` | |
| Licence, sécurité, maturité, maintenance vérifiées | Réel | Même recherche | `veille.py`, `workspace_dialogs.py` | |
| Coût et compatibilité Windows vérifiés avant proposition | Codé | Affichés « inconnu » tant que personne ne les a vérifiés | `toolbox.py` | L'API GitHub ne les fournit pas |
| Aucune installation automatique | Testé | Aucune commande d'installation dans le code | `toolbox.py` | |

## Lot 3 — Nettoyage sécurisé et réversible
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Analyse en lecture seule | Réel | FICSIT AI analysé en 4,9 s, non modifié | `cleanup.py` | |
| Travail récent, secrets et environnements protégés | Testé | `test_doubt_protects` ; défaut trouvé sur FICSIT AI puis corrigé | `cleanup.py` | |
| Choix ligne par ligne, quarantaine, restauration à l'identique | Testé | `test_quarantine_never_claims_more_than_it_did`, `test_quarantine_restores_identically_and_deletes_only_on_second_decision` ; dossier de 6 Mo, cache et branche isolés puis rendus sur le projet jetable | `cleanup.py` | |
| Contenu d'un dossier protégé jugé élément par élément | Réel | FICSIT AI : 19 sauvegardes de compilation repérées, 1,2 Go ; `test_a_secret_protects_its_folder_but_not_everything_beside_it` | `cleanup.py` | |
| Élément modifié, utilisé ou protégé laissé en place | Testé | `test_changed_protected_or_tracked_elements_are_left_alone`, `test_an_element_in_use_stays_in_place` | `cleanup.py` | |
| Branches : preuve d'intégration exigée, retour possible | Testé | `test_branches_need_proof_and_come_back` | `cleanup.py` | |
| Nettoyage d'un projet réel | Différé | | | Choix de l'utilisateur, ligne par ligne, dans « Nettoyage local » |

## Lot 4 — Fondations méthodologiques
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Sept phases communes, état calculé et jamais déclaré | Testé | `test_phases_are_measured_not_declared` | `method.py`, `dashboard_view.py` | |
| Projet nouveau initialisé intelligemment | Réel | Dossier vide devenu un projet testé : huit éléments de référentiel ; `test_an_empty_folder_without_git_becomes_a_tested_project` | `method.py`, `framing.py` | |
| Projet existant pris en charge | Réel | FICSIT AI : sept éléments tirés de sa feuille de route et de ses règles | `method.py` | Éléments proposés pour FICSIT AI, à confirmer par l’utilisateur |
| Architecture, technologies et documentation proportionnées | Réel | Règles données au coordinateur | `method.py` | Jugement de l'IA, à confirmer par l'usage |
| Git et GitHub facultatifs, fonctionnement local | Réel | `test_private_history_excludes_secrets_and_large_files_and_never_loses_work` | `local_history.py` | Le programme Git doit être installé |
| Dossier de l'utilisateur intact | Réel | Dossier sans Git de 924 fichiers : contenus identiques après enregistrement | `local_history.py` | |
| Décisions datées, motivées, remplacements conservés | Testé | `test_requirements_change_only_with_a_trace_and_steps_need_a_proof` | `method.py` | |
| Continuité entre missions | Réel | Seconde demande réelle : exigence M4 modifiée, étapes 3 à 5 ajoutées à la suite | `coordination.py`, `method.py` | |
| Critères de livraison prouvés par une mission contrôlée | Testé | Même test | `method.py` | |

## Lot 5 — Reprise, erreurs et contrôle qualité
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Reprise automatique sans frais | Testé | `test_resume_waits_for_the_plan_and_never_spends` | `orchestrator.py` | Épuisement réel d'un forfait non observé |
| Reprise bornée et désactivable | Testé | `test_a_limit_met_again_at_once_or_a_refusal_stops_the_automatic_resume` | `orchestrator.py`, `missions_view.py` | |
| Suspension, fermeture et reprise | Réel | Mission avec Claude reprise après réouverture | `orchestrator.py` | |
| Quota, limite de sortie, indisponibilité, authentification, panne temporaire et timeout distingués ; délais Retry-After/reset respectés | Testé | `test_failures_are_told_apart`, `test_failure_classification_keeps_provider_retry_and_quota_reset`, `test_process_output_limit_is_typed_even_when_the_child_exits_quickly`, `test_transient_failure_fails_over_without_waiting_or_retrying_same_agent` | `agents.py`, `ai_provider.py` | Fournisseurs réels non retestés |
| Corrections bornées | Réel | Échec provoqué, corrigé par Claude en 22 s | `orchestrator.py` | |
| Défaut sans preuve non bloquant, critère oublié signalé | Testé | `test_an_unproven_defect_does_not_block_and_a_forgotten_criterion_is_said` | `orchestrator.py` | |
| Tests supprimés ou ignorés signalés | Testé | `test_reviewer_is_told_that_a_test_disappeared` | `orchestrator.py` | |

**Failover cadrage/orchestration — testé** : les agents factices couvrent la sélection autorisée et compétente, la reprise après délai fournisseur, l'absence de double appel, la conservation du plan, du contexte et de la demande, la suspension et l'absence de brouillon partiel. Après fusion sans conflit des changements disponibles sur `developpement` (`06d62e7`, `f360e7e`, `a626109`), suite complète Windows/Python 3.12.13, PySide6 6.12.1, pytest 9.2.0 : **390 réussis, 1 ignoré, 9 sous-tests réussis en 280,20 s**. Aucun appel d'inférence n'a été exécuté ; ces tests ne prouvent ni l'interopérabilité réelle des fournisseurs ni la qualité/latence d'une IA.

## Ressources universelles IA — reprise Antigravity, 29 décembre 2026
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Inventaire fournisseurs/modèles/agents/interfaces | Testé | Référentiel étendu : 46 accès, 39 fournisseurs, 46 agents, 13 modèles ; `ressources.verifier()` | `ressources_ia.json`, `ressources.py` | Preuves individuelles toujours datées |
| Découverte/déduplication dynamique | Testé | `discover_models`, déduplication endpoint/modèle, relevé des nouvelles offres | `openai_gateway.py`, `ressources.py` | Sondage périodique non relié à une mission |
| Capacités et délégation qualifiées | Codé/Testé | Déclarations de capacités, quota partagé, pont conservant capacités/délégation | `ressources.py`, `gateway_agent_bridge.py` | Activation individuelle par capacité et MCP/A2A non éprouvées |
| Gratuité et maîtrise des coûts | Testé | Boucle loopback, HTTPS distant, :free OpenRouter, refus payant, plafond explicite | `openai_gateway.py`, `gateway_agent_bridge.py` | Compteur global/cumul réel hors preuve |
| Quotas partagés propagés | Testé | `test_shared_quota_blocks_each_peer_without_probing` | `agents.py` | Quotas découverts automatiquement non reliés |
| Raccordement AgentPool | Testé | `attach_gateways()` avec modèle dédupliqué, status and run read-only | `gateway_agent_bridge.py` | Enregistrement opt-in ; pas d'enregistrement automatique implicite |
| MXC Windows Antigravity/OpenCode/Ollama | Non prouvé | Script local préparé ; aucun essai réel | `scripts/qualifier-agents.ps1` | Essai Windows autorisé à effectuer |
| Mission utile sans Claude/Codex | Non prouvé | Exécution locale simulée uniquement | `orchestrator.py`, passerelle | Besoin d'une IA gratuite qualifiée réellement |

Suite ciblée après reprise : **32 réussis** (`test_ressources.py`, `test_ressources_universelles.py`, `test_quota_failover.py`, tests ciblés AgentPool). Aucun appel d'inférence, aucune dépense. Voir [ARCHITECTURE_RESSOURCES_UNIVERSELLE.md](ARCHITECTURE_RESSOURCES_UNIVERSELLE.md).

### Qualification opérationnelle Q-A–Q-I — état de la branche isolée

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Inventaire OpenCode des offres gratuites et agents configurés | Codé/Testé | `opencode models` reste la source des modèles proposés; `opencode debug agents` fournit un inventaire JSON. Seuls identifiant, mode, modèle et capacités déduites des permissions `allow` sont conservés; instructions, descriptions libres et requêtes sont exclus. | `agents.py`, `test_agents.py`, `scripts/qualifier-agents.ps1` | Binaire OpenCode absent ici; compatibilité de la version réellement installée non éprouvée. Les permissions décrivent une configuration, pas une compétence prouvée. |
| Qualification par nature de tâche | Codé/Testé simulé | Relevé séparé lecture, cadrage, écriture, correction et contrôle; validation structurée, vérification exacte du fichier et analyse AST sans exécuter le code généré. Un résultat ne qualifie que si l'essai est réel, MXC disponible/activée, contrôle réussi et coût explicitement égal à zéro. | `qualification/ressources.py`, `qualification/test_ressources.py`, `scripts/qualifier-agents.ps1` | Pas de résultat réel; les essais de qualification restent facultatifs (`-RunLive`) et n'ont pas été lancés. |
| Retour d'une ressource OpenCode indisponible | Testé simulé | `test_opencode_rediscovers_a_model_after_it_returns`; `AgentPool` expire l'état après 120 s au plus, ou à l'échéance annoncée. | `agents.py`, `test_agents.py` | Fenêtre maximale de re-détection selon le cache; retour fournisseur non observé dans cette session. |
| Exécution bornée et contrôle du résultat | Codé/Testé simulé | Épreuves préparées dans un projet temporaire; chaque appel a un délai de 120 s; vérification de contenu, schéma ou AST avant de marquer une nature qualifiée. | `scripts/qualifier-agents.ps1`, `qualification/ressources.py` | Aucun modèle n'a été appelé. La qualification individuelle n'est pas raccordée à l'arbitrage S2, qui reste inchangé. |

Suite ciblée de la reprise : **69 réussis en 12,11 s** (`test_agents.py`, `qualification/test_ressources.py`, Windows/Python 3.14, pytest 9.2.0); fournisseurs factices uniquement. Syntaxe PowerShell, Python embarqué et `py_compile` vérifiés. Aucun appel IA ni coût supplémentaire. Ces résultats ne valident pas Q-A à Q-I : le protocole exige une démonstration réelle reproductible, et l'usage automatique des agents découverts reste à intégrer dans le périmètre S2 autorisé.

### Audit de simplification — observations et timeout
`CoordinationService.agents()` partage maintenant le même snapshot `AgentPool.observed` entre l'affichage des modèles et la preuve : **2 à 1 lectures par agent**. Mesure avec agent factice, 11 lectures de page (la première exclue de la latence chaude) : médiane observée 1,046 ms avant et 0,870 ms après ; c'est un micro-mesurage local court, pas une promesse de gain utilisateur. La latence d'une lecture observée était 0,065 ms médiane dans les deux cas. Le timeout a été suivi dans l'orchestration : repli immédiat, une reprise automatique unique après une minute si elle est activée et qu'aucun remplaçant n'existe, puis décision utilisateur ; les trois reprises 1/2/4 min restent propres aux pannes temporaires. Test simulé, sans inférence ni dépense réelle.

### Finalisation universelle — OpenCode réel sous MXC
Le 29 décembre 2026, `scripts/qualifier-agents.ps1 -Agents opencode -RunLive -RunTests` a réalisé cinq tâches bornées sous MXC : lecture (13,76 s), cadrage structuré (12,65 s), contrôle (10,24 s), petite écriture (6,06 s) et correction AST contrôlée (8,18 s). Toutes ont réussi; chaque `cost` rapporté est `0.0`, transmis au contrat de qualification par nature. `-RunTests` a exécuté 117 tests ciblés Windows/Python 3.14 avec succès. Résultat réel de ressource alternative; aucun coût payant.

Le pont `gateway_agent_bridge.py` refuse les hôtes distants inconnus, les modes payants sans plafond explicite et les plafonds sans autorisation d'appel; les modèles gratuits vérifiés/locaux transmettent un coût nul. L'attachement aux modèles d'une passerelle donne un identifiant distinct par modèle, active explicitement l'accès dans `AgentPool` et conserve les gardes de gratuité. `test_a_complete_mission_can_run_with_only_a_free_alternative` vérifie qu'une mission peut être livrée avec une seule alternative libre; c'est une mission simulée, pas une validation Q-E réelle.

Inventaire réel sans appel IA : Ollama est installé mais son serveur n'est pas démarré; Antigravity est installé mais le quota gratuit est épuisé jusqu'au 04/01/2027; OpenCode est installé via son exécutable Desktop, expose plusieurs modèles gratuits, sept agents déclarés et ses capacités. Claude/Codex n'ont pas été appelés pour cette qualification. Une mission utilisateur réelle sans eux reste nécessaire pour Q-E.

## Lot 6 — Agents, coordination et pilote FICSIT AI
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Claude : réflexion, plan, écriture, contrôle, correction | Réel | CONNEXIONS_AGENTS.md | `agents.py` | |
| Codex : appel réel | Différé | Connexion et quota lus, aucune réponse obtenue | `agents.py` | Forfait épuisé jusqu'au 26/12 à 23 h 39 ; essai par l'utilisateur |
| SubQ, modèle gratuit | Réel | Mission complète sur un projet jetable | `agents.py` | Désactivé par défaut : service tiers |
| Repli quand le coordinateur est épuisé | Réel | Codex choisi mais épuisé : Claude a pris le relais ; `test_quota_moves_to_another_agent_then_suspends_and_resumes` | `agents.py`, `orchestrator.py` | |
| Deux IA différentes dans une même mission | Réel | SubQ a écrit deux modules, Claude a planifié et contrôlé | `orchestrator.py` | |
| Étapes en parallèle avec de vraies IA | Réel | Deux modules écrits en même temps par Claude, en 33 s ; `test_independent_lots_run_together_and_merge` | `orchestrator.py` | |
| Contrôle par une autre IA que l'auteur | Réel | Même mission : contrôle indépendant, approuvé | `orchestrator.py` | |
| Aucune dépense supplémentaire | Réel | `isUsingOverage: false`, 0 € constaté ; clés API retirées | `agents.py` | Codex : à constater |
| Pilote FICSIT AI de bout en bout | Différé | Cadrage révisé avec la réponse de l'utilisateur (aucune limitation automatique) : une seule modification, projet inchangé | | Confirmation du cadrage par l'utilisateur |
| Gain de temps constaté | Différé | | | Se mesure sur le pilote |

## Lots T, M, V — mise en conformité R1–R6 (commit 06d62e7, developpement)

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Texture graphite restaurée (lot T) | Testé | `test_gui_v0_3` : QSS transparent, palette sémantique, canvas instancié et texture non nulle (smoke offscreen) ; capture `14_structure_etats_texture.png` | `graphite_canvas.py`, `main_window.py`, `theme.py` | Essai réel souris/clavier : à l'utilisateur |
| Palette sémantique complète (R5) | Testé | Couleurs #75B99A/#D76B73/#D5AE65/#DF9259/#92909B correspondant aux six états PILOTAGE_INTELLIGENT section 3 | `theme.py`, `structure_view.py` | Cohérence Missions/Agents : non re-vérifiée, aucune régression constatée |
| Priorités et dépendances par chantier (lot M) | Testé | `test_priorities_and_dependencies_come_from_the_sources` : priorité, dépendance, tri, restitution, absence d'invention, rétrocompatibilité | `method.py`, `coordination.py` | Essai IA réel (R6) : sources à annoter, mesure à faire |
| Prochaine étape triée par priorité (R5) | Testé | Même test + `test_gui_coordination.py` : prochaine étape affichée selon priorité déclarée | `method.py`, `coordination.py` | |
| Cartes contextuelles Structure (R5) | Testé | `test_structure_propose_des_cartes_contextuelles_sans_ia` : ActionCard, contexte transmis, zéro appel IA avant envoi | `structure_view.py` | Essais réels souris/clavier : à l'utilisateur |
| Validation réelle R6 partielle | Différé | Rappel chantiers ~27 %, priorités ~25 % avant lot M ; lots C et S (DeepSeek, Copilot) en cours | | Lots C/S + mesure post-intégration |

**Tests au commit 06d62e7, Windows, Python 3.12.10 : 367 réussis, 1 ignoré, 9 sous-tests.**

## Lots T, M, V — détail des travaux (Kiro, 23 décembre 2026)
Travaux conduits en parallèle de DeepSeek (lots C/S), Goose (R6) et Copilot (performances). Le commit `cdc46a6` (critère de coordination multi-agents, PILOTAGE_INTELLIGENT) intégré sans conflit.

**Lot T — texture graphite restaurée.** `graphite_canvas.py` rétabli à l'identique du commit `1bde5aa` (micro-grain procédural, halo minéral, voiles organiques, zéro asset). Surface centrale remplacée par `GraphiteCanvas` ; QSS `#Canvas` → `transparent`. Palette sémantique : `status_fix` #DF9259, `status_hold` #92909B, `status_alert` #D76B73, `status_wait` #D5AE65 selon PILOTAGE_INTELLIGENT section 3.

**Lot M — priorités et dépendances rétrocompatibles.** `method.py` : `priorite_de`, `dependances_de`, `next_step`. Chaque étape porte `priority` (entier ou None) et `depends` (tuple d'ids), lus dans le texte libre à la création/modification — sans migration. `outline` restitue Priorité et Dépend de dans le détail Structure ; dépendance vers id inconnu jamais montrée. Prochaine étape triée par priorité déclarée, puis ordre du référentiel.

**Lot V ergonomique — cartes contextuelles Structure.** `structure_view.py` : `_actions_pour` retourne des dicts `ActionCard` (icône, titre, description, action) ; signal `action_requested(str, str)` porte le contexte de l'élément ; `_notice` accepte un `tone` coloré ; TONES étendu (fix, blocked, hold). Aucun appel IA avant envoi, parcours cadrage existant réutilisé.

Défauts résiduels : essais réels souris/clavier non faits dans cette session ; fidélité sémantique R6 après intégration lots C/S ; capture texture offscreen produite, comparaison souris différée.

## Ergonomie définitive
Référence : [UX_UI_V1.md](UX_UI_V1.md) et ses maquettes. « Rendu » : image produite sur ce poste, sans souris.

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Navigation Projet, Structure, Missions, Agents IA, Outils, Paramètres | Réel | Parcourue à la souris dans le programme installé, tailles normale et réduite | `sidebar.py`, `main_window.py` | Agents IA et Missions en taille réduite : rendu |
| Projet actif commun, brouillon propre à chaque projet | Réel | Changement au clavier dans la liste ; `test_gui_coordination.py` | `dashboard_view.py`, `main_window.py` | Conservation du brouillon : testée |
| Huit actions accessibles, sans IA avant l'envoi | Réel | « Contrôler le code » prépare une demande modifiable, rien n'est envoyé ; les huit testées | `action_card.py`, `scoping_view.py` | |
| Structure fidèle aux preuves | Réel | Sept phases, 3 étapes prouvées sur 4 sur le projet d'essai, comme dans ses missions | `method.py`, `structure_view.py` | |
| Missions : état, durée, coût, commandes selon l'état | Réel | Mission livrée consultée ; une intégration déjà faite n'est plus proposée | `missions_view.py` | Suspendre, reprendre, arrêter : testés, pas refaits à la souris |
| Importer un projet | Réel | Dossier choisi, synthèse sans IA affichée, annulation sans ajout ; fondations détectées ajoutées en 1.0.1, testées | `add_project.py` | Enregistrement après import : testé |
| Créer un projet | Réel | Projet d'essai créé, demande de fondations préparée en moins d'une seconde, non envoyée | `add_project.py` | |
| Aucun texte coupé en taille réduite | Réel | Projet, Structure, Outils et Paramètres à la souris, les autres en rendu | `theme.py` | |
| Cadrage interactif (1.0.1) | Réel | Une analyse réelle de Claude sur le projet jetable : 2 questions, 7 choix et 2 explications valides. Dans le programme fabriqué : explication sans choix, alternative qui bloque, recommandations qui débloquent, choix relus. Clavier, révision, plusieurs questions, données malformées, avis indisponible : testés | `scoping_view.py`, `decisions.py` | Mission lancée après un choix, et révision après une alternative : testées avec une IA simulée. Clics par l'accessibilité Windows, pas à la souris |
| Reprise d'un projet existant (1.0.1) | Réel | FICSIT AI, sur une copie des données : fondations détectées en 0,2 s sans IA ; une analyse réelle de 3 min, 22 éléments sourcés dont 2 déjà réalisés, aucune mission | `workspace.py`, `method.py`, `structure_view.py` | Validation des fondations dans les vraies données : à l'utilisateur |
| Tests existants repris (1.0.1) | Réel | FICSIT AI : commandes affichées comme configurées, puis lancées sur une copie : 1 703 réussis, 10 ignorés, 8 min | `quality_view.py` | |
| Conformité aux maquettes | Réel | Captures comparées aux cinq références, écarts justifiés dans UX_UI_V1.md | `docs/design/reference/`, `docs/design/captures/` | Interface validée par l'utilisateur |

## Lot 7 — Exécutable, installateur et logo
Critères détaillés : [PACKAGING_V1.md](PACKAGING_V1.md).

| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Véritable exécutable Windows | Réel | `AI Coordinator.exe` 1.0.0, ouvert sans console ; `test_aucun_programme_n_ouvre_de_console` | `packaging/ai_coordinator.spec`, `packaging/lancement.py` | Non signé : avertissement Windows possible |
| Installateur autonome et raccourcis | Réel | Installé sans droits d'administrateur ; raccourcis Bureau et menu Démarrer créés, le premier ouvert | `packaging/installateur.iss` | Non essayé sur un autre PC |
| Mise à jour | Réel | Refusée tant que le programme est ouvert, sans le couper ; réussie ensuite, anciens fichiers retirés | `packaging/installateur.iss` | |
| Désinstallation | Réel | Programme, raccourcis et inscription Windows retirés ; données conservées | `packaging/installateur.iss` | |
| Indépendance des dossiers et environnements du Bureau | Réel | Ouvert avec un PATH réduit à Windows ; aucune bibliothèque chargée hors du programme et de Windows ; aucun chemin du Bureau dans les fichiers livrés | `packaging/ai_coordinator.spec` | Compte sans Python non essayé |
| Persistance des données | Réel | Fichiers identiques avant et après installation, mise à jour, désinstallation et réinstallation | `app.py` | |
| Agents détectés depuis l'exécutable | Réel | Claude, SubQ et Ollama disponibles, Codex épuisé jusqu'au 26/12 ; un cadrage réel de Claude réussi | `app.py`, `agents.py` | Mission complète depuis l'exécutable : à constater sur le pilote |
| Logo original | Différé | Proposition A choisie, intégrée à la fenêtre, aux raccourcis et à l'installateur, lisible jusqu'à 16 pixels | `packaging/logo/icone.py`, `packaging/logo/proposition-a.svg` | Logo A livré ; choix définitif après le 26 décembre |

## Lot 8 — Documentation, nettoyage et audit de clôture
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Documents cohérents avec le code | Testé | Liens vérifiés, états périmés corrigés, accents perdus restaurés | `docs/`, `README.md`, `TASKS.md` | |
| Branches contrôlées | Réel | Sept intégrées ; `audit/orchestration` et `feature/local-agent-bridge` ont des commits propres | | Suppression à décider par l'utilisateur |
| Nettoyage du Bureau | Réel | Six copies de travail retirées, trois dossiers archivés | TASKS.md | `AI-Coordinator-GUI` ne sert plus qu'au développement ; retrait à décider par l'utilisateur |
| `main` inchangé avant validation | Réel | Aucun envoi sur `main` | | |
| Audit de clôture | Réel | Action « Auditer le projet » lancée sur AI Coordinator : trois défauts démontrés et corrigés ; un quatrième trouvé pendant la validation des actions | TASKS.md | Pilote et Codex à ajouter |

## Exigences permanentes
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Demande libre reformulée, questions utiles, une confirmation | Réel | Validation avec Claude dans la fenêtre Windows | `reflection.py`, `scoping_view.py` | |
| Coordinateur interchangeable | Testé | `test_selection_respects_permissions_competence_and_economy` | `agents.py` | Codex à constater |
| Aucune baisse de qualité silencieuse | Testé | `test_complex_work_is_never_silently_given_to_a_weak_agent` | `orchestrator.py` | |
| Copie isolée, projet intact avant la livraison | Réel | Projets jetables comparés avant et après | `orchestrator.py` | |
| Une intégration n'écrase aucun fichier personnel | Testé | `test_integration_never_replaces_an_ignored_file`, `test_integration_refuses_to_lose_local_work` | `orchestrator.py`, `local_history.py` | |
| Dépense ou absence de test toujours dite | Testé | `test_a_paid_answer_is_never_shown_as_free`, `test_without_command_the_report_says_untested` | `orchestrator.py` | |
| Aucune progression fictive | Testé | `test_un_echec_n_est_jamais_affiche_comme_une_reussite`, `test_home_summary_empty_state_is_strictly_honest` | `missions_view.py`, `dashboard_view.py` | |
| Temps restant | Testé | `test_plan_order_and_estimate` | `orchestrator.py` | « Inconnu » avant trois mesures |
| Interface existante préservée | Réel | Parcours complet à la souris et au clavier | `src/ai_coordinator_gui/` | Remplacée par l'ergonomie définitive, ci-dessus |
| Reprise après interruption, missions persistantes | Testé | `test_suspend_stop_and_recovery` | `orchestrator.py`, `coordinator.py` | |

## Contrat de confiance
Rapprochement de [CONTRAT_DE_CONFIANCE.md](CONTRAT_DE_CONFIANCE.md) avec les preuves ci-dessus, sans nouvel audit.

| Garantie | État | Preuve | Limite |
|---|---|---|---|
| Intelligence | Réel | Sélection testée ; relais de Codex épuisé vers Claude | Codex jamais appelé |
| Cohérence | Réel | Référentiel relié aux missions, avis indépendant obtenu | Contrôle par la même IA quand une seule est disponible : dit à l'écran |
| Traçabilité | Réel | Historique, rapport de mission, auteur de chaque étape | |
| Véracité | Testé | Échec, dépense et absence de test toujours affichés ; inconnues dites | |
| Autonomie | Testé | Reprises et corrections bornées, suspension motivée | Correction réelle par une IA à observer |
| Ressources | Réel | 0 € constaté, quotas lus | Quota de SubQ non communiqué par le service |
| Protection | Réel | Travail sur copie, fichiers ignorés jamais écrasés | |
| Réversibilité | Testé | Arrêt, reprise, quarantaine et restauration | Nettoyage d'un projet réel différé |
| Actualisation | Réel | Veille datée et sourcée ; aucune installation automatique | |
| Qualité | Réel | Tests avant et après, critères relus un par un | |
| Convergence | Testé | Corrections limitées, livraison quand les critères sont atteints | |
| Transparence | Réel | Blocages et limites affichés, cadrage court avec détails dépliables | |

## Lots T, M, V — mise en conformité R1–R6, 23 décembre 2026 (suite de la session)

Référentiel indépendant FICSIT AI (`efe570b`) et mesure de la reprise du 23/12 par Claude, antérieure à R1–R6 : 9 chantiers sur 20, 9 sous-chantiers sur 34, 3 priorités sur 6 distincts ou cités. **R6 non atteinte** ; effet de R1 à R4 non mesuré avec une IA avancée. Détail, défauts reproduits et suite : [PLAN_COORDINATION.md](PLAN_COORDINATION.md).

Restent les essais réels à la souris et au clavier (R5).


## Validations différées
Liste du 23 décembre, remplacée par la [qualification finale](#qualification-finale-du-produit). Aucune n'est présentée comme acquise.
1. **Codex** : premier appel réel, par l'utilisateur, après le 26 décembre à 23 h 39.
2. **FICSIT AI** : le pilote se poursuit en utilisation réelle. Il mesurera le temps gagné et la mission complète depuis le programme installé. Le projet n'a pas été modifié.
3. **Logo définitif** : après le 26 décembre.
4. **Nettoyage d'un projet réel** et retrait des anciens dossiers du Bureau : au choix de l'utilisateur.
5. **Autre PC, ou compte sans Python** : installation non essayée.
6. **Validation de la 1.0.1 par l'utilisateur** : `main` et `v1.0.0` restent inchangés jusque-là.

## Reprise fidèle d'un projet — 24 décembre 2026
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Reprendre FICSIT AI fidèlement | Réel | [Mesure R6](PLAN_COORDINATION.md#mesure-r6-du-24-décembre) : 20 chantiers sur 20, 262 s, aucune invention vue | `framing_sources.py`, `method.py`, `reflection.py` | Un seul projet mesuré ; durée variable ; pas encore dans la version installée |
| Ne rien relire quand rien n'a changé | Réel | 0,1 s, aucun appel | `coordination.py` | |
| Ne traiter que les lignes modifiées | Réel | Deux lignes changées : 35 s, trois modifications exactes | `framing_sources.py` | |
| Dire ce qui a été écarté ou oublié | Réel | 31 lignes écartées avec raison, 11 documents incomplets nommés | `method.py` | |

## Coordination — 24 décembre 2026
| Exigence | État | Preuves | Fichiers | Reste ou blocage |
|---|---|---|---|---|
| Une correction simple reste simple | Réel | 3 appels, 90 s ; `test_a_simple_correction_takes_three_calls_at_most` | `orchestrator.py` | 4 fois plus long que Claude seul |
| Contrôler et livrer une branche existante | Réel | Branche cassée refusée, branche saine livrée ; `test_adoption.py` | `orchestrator.py`, `coordination.py` | Demande à écrire : « Reprends la branche X » |
| Basculer vers une autre IA | Réel | Deux échecs réels d'Ollama repris par Claude | `orchestrator.py` | |
| Reprendre après un forfait épuisé | Testé | Panne injectée, vraie IA ensuite | `orchestrator.py` | Vraie coupure non observée |
| Agent en échec répété placé après les autres | Testé | `test_an_agent_that_keeps_failing_comes_after_the_others` | `agents.py` | |
| Refaire une chaîne avec deux IA avancées | Différé | Démontrée le 23/12 avec SubQ, retiré depuis ; une seule IA avancée disponible le 24/12 | | Codex, ou un autre modèle gratuit avec accord |

## Qualification finale du produit (rc1?rc15)

Les preuves chronologiques d?taill?es des candidates `rc1` ? `rc15` sont conserv?es dans [archives/VALIDATION_V1_QUALIFICATION_FINALE.md](archives/VALIDATION_V1_QUALIFICATION_FINALE.md).

## Retour d'usage rc16 — consolidation du référentiel (26 décembre 2026)

QF1 / QF9 : sur Convoyeur, Structure affiche deux occurrences de `exemple-reseau.json` cité mais absent du dépôt, alors que la mission correspondante est livrée mais non intégrée (intégration bloquée, D55). Le bouton « Consolider » ouvre une demande technique préremplie à envoyer à une IA. Aucun envoi effectué. L'absence du fichier dans le projet courant est réelle ; l'hypothèse à vérifier est que l'alerte ne tient pas suffisamment compte de la livraison en attente. Avant clôture V1, vérifier le rapprochement avec les missions et leurs états : expliquer une absence attendue, regrouper les constats redondants, recommander l'intégration lorsque autorisée ou indiquer son blocage, sans contourner les protections. Pour un écart réellement indépendant, présenter le constat, sa cause connue ou supposée et l'action proposée ; solliciter une IA seulement si nécessaire. Rejouer le cas avant/après intégration et un véritable écart documentaire sans mission associée. Réutiliser les mécanismes existants ; aucune refonte ni nouveau critère. Retour utilisateur à examiner avec D55/D56, sans interrompre le travail rc17 en cours.


### QF9 — Harmonisation visuelle et compréhension immédiate (retour utilisateur rc16)

Direction validée par l'utilisateur : conserver l'identité sombre actuelle et l'organisation des écrans, mais renforcer la hiérarchie visuelle avec des encadrés légers, des cartes compactes et des nuances de couleur également appliquées au texte lorsque cela aide à distinguer les informations. Réutiliser les composants et styles communs ; pas de refonte ni de nouvelle fonctionnalité.

- Premier regard : rendre immédiatement identifiables le résultat, l'état réel, les problèmes importants, la décision attendue et l'action pertinente. Synthèse courte avant les détails ; ne pas répéter les mêmes constats.
- Typographie : hiérarchie stable entre titres, indicateurs chiffrés, texte courant et métadonnées ; détails secondaires plus discrets mais lisibles. Harmoniser espacements, alignements, bordures fines, rayons et densité entre écrans.
- Couleurs sémantiques cohérentes : vert nuancé pour réussite confirmée, ambre pour réserve/attention, rouge pour véritable blocage, bleu pour action ou progression, cyan doux pour aide contextuelle et information pédagogique, neutre pour information secondaire. Fonds légèrement teintés et bordures discrètes si utiles, texte coloré avec contraste suffisant ; ne jamais dépendre de la couleur seule (libellé/icône). Éviter les aplats saturés et la multiplication de cartes décoratives.
- Aide contextuelle cyan : réutiliser les encadrés informatifs existants si disponibles ; fond très légèrement teinté, bordure fine, icône information et titre cyan doux, texte court et contrasté. Expliquer au bon endroit le fonctionnement, les conséquences d'une action ou une distinction utile (par exemple livraison versus intégration). Afficher seulement lorsque pertinent, sans répéter les informations visibles ni confondre aide, action et avertissement. Harmoniser sur les écrans concernés ; vérifier la lisibilité et la compréhension réelle dans QF9. Les nuances exactes restent à harmoniser avec le thème existant.
- Missions : synthèse du résultat, tests et critères distincts, contrôle indépendant et limites, réserves acceptées ou non, intégration effective ou en attente ; ne pas confondre 100 % d'exécution et réussite complète. Montrer la cause réelle d'un blocage et les conséquences des boutons. Conserver les preuves, détails techniques, consommation et historique accessibles dans des sections repliables, sans masquer les risques significatifs.
- Structure : conserver l'arborescence et le panneau contextuel ; hiérarchiser état, synthèse et action avant les détails. Ne pas proposer « Poursuivre ce chantier » comme action prioritaire si une livraison correspondante attend son intégration ; expliquer le blocage éventuel. Tenir compte des réserves explicitement acceptées sans les transformer en contrôle sans réserve.
- Validation : examiner les écrans réels dans les états réussi, en cours, en attente, livré avec réserves, bloqué et intégré ; vérifier lisibilité, contraste, cohérence des couleurs et libellés, navigation clavier, absence de troncature et de régression fonctionnelle. Mesurer la compréhension sans aide et le temps humain selon QF9/QF10 existants. Aucune modification des seuils ni suppression de preuves.

Traiter proportionnellement avec les corrections ergonomiques déjà prévues, notamment D56 ; ne pas interrompre le lot rc17 en cours ni imposer une refonte globale avant qualification. Les valeurs exactes de couleurs, tailles et espacements restent à harmoniser à partir des styles existants et à valider visuellement.

#### D61 — Comprendre la proposition avant de la lancer

Retour du 27 décembre 2026 sur deux captures du cadrage D60 en rc17. À traiter dans QF9 avec les messages de mission, sans modifier le lot D60 en cours. Les captures montrent un titre tronqué, une double puce « • 1. », deux boutons bleus concurrents et des hypothèses de code mêlées aux décisions. Ces constats portent sur la présentation. Ils ne prouvent aucun défaut du calcul de D60.

**Ordre de lecture souhaité**

1. Donner un titre court et complet, par exemple « Afficher les étapes intégrées avec réserves ». Garder la demande d’origine consultable. Résumer le résultat attendu dans un encadré légèrement teinté. Conserver la navigation et le thème actuels.
2. Présenter le travail en étapes courtes, numérotées une seule fois. Expliquer l’effet des changements annoncés, notamment ce que recouvrent les « 6 changements » des fondations. Replier les exclusions secondaires et les détails techniques. Garder visible toute limite qui change la portée de l’accord.
3. Distinguer les choix de l’utilisateur, les risques et les vérifications prévues. Signaler chaque risque significatif par sa conséquence, sa gravité en toutes lettres et un pictogramme. Réserver l’ambre aux avertissements. Afficher « Aucune décision supplémentaire » uniquement si aucun arbitrage ne reste ouvert.
4. Près de la confirmation, rendre lisible l’estimation des appels et des jetons. Distinguer valeur habituelle, fourchette et incertitude. Préciser qu’il ne s’agit pas d’un plafond. Afficher le risque de dépense s’il existe.
5. Mettre en évidence « Prêt à confirmer » dans un badge vert avec texte si les conditions sont réunies. Donner la priorité visuelle à « Confirmer et lancer ». Garder la réponse libre, compacte au repos et extensible à la saisie. Donner moins de poids à « Envoyer » et à « Avis d’une autre IA ». Si une réponse est indispensable, la question et son action passent au premier plan.
6. Rendre les explications complètes accessibles au clavier, sans texte coupé, dans « Détails techniques ». Y regrouper les fonctions, variables, choix internes, hypothèses et preuves.

**Règle commune aux écrans.** L’application et les agents vérifient eux-mêmes ce qui peut l’être dans le périmètre autorisé, en privilégiant les contrôles locaux. Si une vérification reste impossible, expliquer la limite et son effet. Ne demander un arbitrage que pour un choix réel de portée, de risque, de coût ou d’autorisation. Ne jamais présenter une hypothèse comme vérifiée ni masquer un blocage. Conserver les accords requis.

**Exemple D60.** Présenter les risques en langage courant. Un accord ancien pourrait masquer une nouvelle livraison, la progression pourrait être surestimée et l’affichage pourrait ralentir sur un grand projet. Annoncer séparément les contrôles prévus sur Projet et Structure, les réserves et la non-régression. Garder `base_sha`, `_proven` et `reserves(run)` dans le détail. Un effet attendu comme la reprise du même libellé dans « À consolider » relève du résultat proposé.

**Vérification QF9 à réaliser.** Rejouer localement les cas prêt, question ouverte et blocage avec des textes longs. Vérifier les actions, le défilement, le clavier et l’accès aux informations complètes. En usage réel, observer si l’utilisateur repère en cinq secondes l’objectif, la décision attendue et l’action principale, puis retrouve les risques et l’estimation sans aide. Ce repère ergonomique ne change aucun seuil de qualification. Aucun appel supplémentaire à une IA pour reformuler l’écran.

#### D61 — Missions en cours et étape suivante

Retour QF9 du 27 décembre 2026 sur la rc17. Conserver l’indicateur animé apprécié par l’utilisateur. Le bandeau doit permettre de voir sans défiler qui travaille, sur quoi et ce qui est prévu ensuite.

- **En cours** — Dans un encadré légèrement bleuté, afficher le nom court de l’étape, l’agent ou l’outil, la dernière action observée et le temps écoulé. Animer l’indicateur uniquement lorsque l’activité est attestée. Conserver la barre de progression, le pourcentage et le déroulement détaillé en dessous.
- **Étape suivante** — Juste sous l’activité, afficher une flèche et un libellé plus discret, par exemple « Tests et vérifications ». Nommer l’agent seulement si l’attribution est connue. Indiquer un lancement automatique uniquement s’il est prévu sans décision préalable.
- Déduire la suite du plan et de l’état réel de la mission, localement et sans appel IA. Actualiser le bandeau après échec, correction, relais ou reprise. Si le résultat conditionne la suite, indiquer « Selon le résultat des tests ». En attente ou en pause, afficher la condition de reprise. Après arrêt ou fin, retirer l’animation et toute annonce de lancement.

**À vérifier dans QF9.** Rejouer ces transitions localement avec des agents simulés. Vérifier la concordance du bandeau et du déroulement détaillé, y compris lorsqu’une étape est sautée ou qu’un agent change en cours d’étape. Confirmer la lisibilité sur la prochaine mission utile.

#### D61 — Comprendre un échec avant de lire les journaux

Retour QF9 du 27 décembre 2026, mission D60 sur rc17. Pour chaque étape concernée, remplacer le seul libellé « Échec constaté » par une synthèse visible sans ouvrir « Détails ». Répondre en langage courant à quatre questions à partir de l’état réel de la mission, sans appel IA supplémentaire.

1. **Le problème est-il nouveau ?** Distinguer anomalie préexistante, nouvelle ou d’origine indéterminée. Comparer les mêmes contrôles avant et après. Une remarque déjà présente ne suffit pas à classer toutes les autres.
2. **Une correction automatique est-elle prévue ?** Préciser si elle est prévue, en cours, terminée ou non prévue. Si la décision dépend encore du diagnostic, le dire.
3. **La mission peut-elle continuer ?** Indiquer si elle continue, attend une vérification ou reste bloquée, avec la raison et la prochaine étape connue.
4. **Dois-je intervenir ?** Afficher « Aucune action requise » quand c’est établi. Sinon, préciser le choix attendu et ses conséquences, avec l’action correspondante.

Distinguer par un libellé et une icône les réussites, avertissements non bloquants, blocages, contrôles en cours et contrôles non effectués. Ne pas déduire la gravité de l’ancienneté. Afficher séparément « Voir les anomalies » et « Journaux techniques » dans des volets repliés par défaut. Conserver les commandes, résultats et codes de sortie accessibles. Appliquer ce principe à toutes les étapes sans modifier les règles de validation.

**Cas à rejouer localement sans IA.** Les captures montrent d’abord 26 tests détectés, puis 37 tests fonctionnels et 2 tests d’interface ciblés réussis. La compilation réussit. L’exécution complète de `test_method.py` et Ruff échouent. Une remarque Ruff est signalée comme préexistante. L’origine des autres échecs reste à établir. Vérifier que la synthèse distingue détection et exécution, conserve les résultats mixtes et n’annonce ni correction ni blocage sans preuve. Vérifier aussi les transitions vers une correction automatique, une poursuite avec avertissement et une décision requise.


### Consolidation sur le témoin 40c2928

- **Q-I, cadrage direct.** Deux régressions reproduites sur le témoin avec des fournisseurs simulés. Le fournisseur dont le coût changeait recevait la tentative de réparation. Après réouverture de la base, un fournisseur sans coût connu recevait la demande malgré l’interdiction enregistrée. Sur 08a298e, les deux appels sont refusés avant envoi et les 19 essais de cadrage passent (4,42 s).
- **Q-C/F/G, essais techniques.** Six cas ciblés passent (15,24 s) pour les lots indépendants, la réouverture, l’attente dans la file et le rapport de mission sans commande. Le rapport Markdown garde le verdict visible et regroupe les étapes, fichiers et résumés dans une section dépliable. Le clic dans la version installée reste à qualifier.
- **S2c, branche Copilot.** Sur 11 lectures de la vue Agents avec un agent simulé, le même essai compte 22 lectures d’observations sur 63e3e60, contre 11 sur 6798029. Durée médiane à chaud du service sur ce PC (10 lectures) de 1,427 à 1,204 ms. Trois contrôles de réutilisation et de reprise passent sur 6798029 (9,40 s). Aucun gain de durée de mission mesuré.
- **M4, branche Claude.** Les 14 cas du contrôle préalable passent sur e227cf8 (0,07 s). La mise à jour, la restauration et la reprise après installation restent à démontrer ensemble.
- **Qualification opérationnelle.** Les preuves ci-dessus sont techniques. La démonstration Q-A à Q-I exige encore un objectif réellement enchaîné, un relais réel, une livraison sans Claude ni Codex et le relevé des gestes et consommations sur la même exécution.


### P0 — file, reprise et choix des tests sur la base ec867a1

| Situation reproduite | Avant | Après |
|---|---|---|
| Deux cadrages ajoutés en même temps derrière une mission active du même projet | Les deux désignaient le même prédécesseur | La transaction qui inscrit la mission choisit aussi le prédécesseur. Une seule des deux attend directement la mission active. |
| Mission terminée entre la lecture de la liste et la récupération du verrou | Le redémarrage la remettait en pause | L’état est relu sous verrou. La livraison reste acquise. Une mission préparée qui n’a jamais démarré conserve également son état. |
| Liste prévisionnelle vide, révision Git illisible ou arbres réellement identiques | Une liste vide pouvait passer pour une preuve. Un diff vide provoquait une nouvelle lecture du projet. | Une prévision vide ou une comparaison impossible impose la suite entière en mode automatique. Seul le diff Git réussi et vide, ou l’identité de révision, établit l’absence de modification. |
| Arbre inchangé après une interruption ou un changement d’environnement | La reprise demandée ou l’empreinte périmée pouvait être ignorée au moment de lancer la validation | Le lanceur exécute la reprise ou renouvelle la preuve. Une mesure initiale avec une empreinte devenue invalide est également écartée. |

**Mesure locale.** Même arbre du dépôt, sélection conservée, comparaison par Git du commit avec son propre arbre. Après un échauffement, cinq passages de la préparation réelle du lanceur sur chaque version. Médiane de 128,2 ms sur ed80069 (123,3 à 134,1 ms) et 89,4 ms sur c30153a (81,0 à 95,3 ms). Le scan supplémentaire passe de un à zéro. Le gain de 38,8 ms concerne cette préparation. La durée d’une mission complète reste à mesurer.

**Contrôles.** Les 13 témoins P0 de Claude passent, dont le cas de prévision vide auparavant en échec. Les essais du dépôt couvrent la file dans l’interface, la reprise sur la version livrée mais non intégrée, le travail indépendant pendant une attente et la conservation des résultats S4 encore valides. Git et SQLite ont été exécutés sur de vrais dossiers temporaires. Les agents sont simulés. Aucune qualification sur l’application installée n’est revendiquée.

### QF9 / R5 — conformité UX/UI, 31 décembre 2026

Branche isolée `fix/ux-ui-conformite-20261231`, issue de `c8060fe` (qualification nocturne). Référentiels : `UX_UI_V1.md`, `PILOTAGE_INTELLIGENT.md`, exigences QF9/R5 existantes. Sans refonte, changement de palette métier ni nouvel appel IA.

| Lot | Écart corrigé et contrôle ciblé |
|---|---|
| U1 | Rapport de santé strictement lié au projet sélectionné et à son dossier ; génération obsolète ignorée, aucun 100 % trompeur, action indisponible faute de preuve. 5 nouveaux témoins. |
| U2 | Synthèse Projet réunissant progression justifiée, missions, blocages, décision/intégration et prochaine action ; état inconnu explicite. 2 témoins. |
| U3 | Hiérarchie visuelle responsive, une seule présentation des états, action prioritaire visible et huit actions existantes accessibles, outils exploités/disponibles/candidats distingués. 1 témoin. |
| U4 | Aide contextuelle cyan repliable et mémorisée, cohérence des écrans, Agents adapté à la largeur, Outils défilable sans chevauchement, Paramètres structurés et état MXC effectif, Structure lisible. 5 témoins. |
| U5 | Résultats de tests par révision, preuves complètes distinctes d'une simple collecte ou d'une mesure périmée/incomplète ; aucune conformité déduite d'un indicateur partiel. 2 témoins. |

**Preuves techniques comparatives.** Même sélection de dix fichiers de tests GUI, santé et référentiel ; Linux, Qt hors écran, adaptation d'import Windows limitée au banc (hors dépôt). 544 identifiants avant (522 réussis, 19 échecs, 3 ignorés), 559 après (537 réussis, 19 échecs, 3 ignorés). Les 15 témoins ajoutés réussissent ; aucun identifiant ancien perdu ni changement négatif de statut. Les échecs préexistants ne sont pas déclarés résolus. Captures Qt aux tailles 1240 × 800 et 960 × 640, projets fictifs, démonstration de la disposition, pas preuve d'usage réel. Le contrôle Windows ciblé, l'essai sur la version installée (souris/clavier, données réelles) et l'appréciation utilisateur restent nécessaires. QF9/R5 ne sont pas clôturés. `developpement`, `main` et G3 non modifiés.

**Recontrôle du 31/12 — disposition des réglages Agents.** Windows nº134 sur 8cd263a : 558/559 réussis, zéro erreur/ignoré, couverture exacte 559/559. Le seul échec suppose une disposition en ligne à une largeur de 1 050 px ; les assertions à largeur réduite ont réussi et les deux réglages sont restés empilés (centres Y64 et Y101, écart 37 px), sans chevauchement constaté. Le seuil dépend des dimensions minimales réelles de Qt, de la police, des marges et des espacements, pas seulement de la largeur. Reproduction Linux hors écran : seuil 912 px avec libellés ordinaires, 1 144 px avec libellés agrandis à 24 px ; à 1 050 px, la seconde configuration reste légitimement empilée. Corriger le témoin, pas la disposition du produit : contrôler les quatre widgets (visibilité, limites, dimensions minimales, aucun recouvrement, ordre), les deux dispositions selon place nécessaire, et le retour à la largeur réduite. Conserver les géométries dans JUnit. Les 5 témoins UX réussissent aux facteurs Qt 1, 1,25 et 1,5 sous Linux ; deux mutations hors dépôt imposant toujours la même disposition (empilée ou en ligne) sont détectées en échec. Aucun code produit changé. Un contrôle Windows de ce fichier reste requis ; preuve de géométrie native distincte d'un essai visuel installé.

**Windows nº135 — défaut de largeur établi.** 4/5 cas réussis, 5/5 identifiants, zéro erreur/ignoré. Le témoin renforcé a mesuré les quatre minima natifs 286/364/299/226 px. À 700 px, le sélecteur principal n'avait que 349 px au lieu de 364 (15 px manquants). Ce nouvel échec est distinct de la première assertion à 1 050 px. Reproduction sur le code précédent sous Qt Linux avec ces mêmes contraintes : 349/364, échec identique. Correction limitée à Agents : trois dispositions réellement adaptatives (une ligne, deux couples, ou libellés au-dessus des champs lorsque deux colonnes ne tiennent pas), minima de colonnes indépendants et réserve de 8 px pour permettre le retour à une taille réduite. Test renforcé : géométrie des quatre contrôles et minima, absence de chevauchement, ordre des trois dispositions, retour réduit, stress avec les minima natifs mesurés. Après correction sous Qt Linux : 660 px pour chacun des champs à 700 px en disposition compacte, deux couples à 1 050 px, quatre contrôles sur une ligne à 1 379 px ; 5/5 témoins à chacun des trois facteurs Qt 1 / 1,25 / 1,5, 25/25 contrôles voisins (services/GUI V0.3/UX) et 1/1 test quota. Captures Linux de démonstration ; nouveau contrôle Windows ciblé requis. Rien d'autre modifié dans le produit.

**Windows nº136 — validation ciblée réussie.** SHA testé `a5ebe2dc97f0edbe1dc496e55d3bac0e90cbd390`, [run 136](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52940413550), 25/25 réussis, zéro échec/erreur/ignoré, couverture par identifiant exacte 25/25. Le JUnit natif (`windows-junit-targeted`, SHA-256 `67b67fbff0d1afe83345589601fecb8782e8b675582f27010705c6dd1f365371`) a été relu : minima 286/364/299/226 px ; à 700 px, deux sélecteurs de 660 px sans recouvrement, à 1050 px deux couples, à 1379 px une ligne avec 364 et 354 px pour les sélecteurs, retour à 700 px sans perte de visibilité. Cas normal et stress réussis. Le défaut de disposition identifié est donc vérifié sur Windows CI. Les 559 cas du run 134 n'ont pas tous été rejoués sur ce SHA : seul le périmètre affecté a été recontrôlé. Pas de nouvelle suite globale, pas de fusion ; qualification visuelle sur PC utilisateur et chantiers de la revue finale distincte restent ouverts.

### QF9 / R5 — lot de confiance de la revue finale, A1–A5 (31 décembre)

Base `e4b6e53` (preuve Windows nº136 : 25/25, disposition Agents vérifiée), même branche isolée `fix/ux-ui-conformite-20261231`. Périmètre : ne pas ouvrir de nouveau moteur ni fusionner. Revues et contre-exemples sur copies jetables.

- **A1** : seuls les huit identifiants des compétences autorisent la voie directe. Reprendre/établir les fondations préparent une demande, sans appel IA, sans mission ni écriture du projet avant les accords applicables, y compris depuis Projet. Préserver Structure, ajout, refus de recherche et historique privé. Deux vrais clics de Projet auparavant en échec, 2/2 après ; 9/9 voisins Qt Linux.
- **A2/A5** : verdict de preuve partagé par Projet, Santé, Vérifications, fondations et contexte de cadrage ; résultat vide, collecte seule, code contradictoire, périmètre incomplet et commande modifiée distincts de réussite. La mesure mémorise commandes exactes et dossier, séparée par projet logique et checkout ; historique ancien sans portée conservé mais non présenté comme preuve actuelle. Ne pas remplacer un choix de commande plus récent pendant une mesure. Résultat et activité manuelle de A ne s'affichent pas dans B ; arrêt réservé à la mesure active du bon projet, brouillons préservés. 12/12 témoins nouveaux réussis (12 échecs de critères avant). Tests sur les méthodes/entrées Qt et doubles ; pas d'IA réelle.
- **A3/A4** : listes, retours asynchrones et actions d'Outils liés à l'identité, au dossier et à la génération active ; garde y compris essais automatiques, décisions, intégration et installation. A→B→A, erreur, retour tardif et changement depuis MainWindow. Autorisation/refus/reconsidération du catalogue aujourd'hui globaux : effet désormais visible avant choix, sans migration ni élargissement de l'autorisation ; pertinence/essai et intégration restent contextualisés. **Écart normatif ouvert : PILOTAGE_INTELLIGENT §5 mentionne autorisation par projet, alors que le statut de catalogue existant est global ; arbitrer avant migration des accords historiques.** 4/10 avant, 10/10 après, 2/3 tests historiques voisins identiques avant/après (essai compileall non établi en Linux de substitution).
- Contrôle cumulé des groupes GUI qualité/catalogue/santé/UX/services/V0.3 et Santé : 85 réussis, deux ignorés et un échec Linux préexistant (mesure du gain de regroupement Git, même identifiant et cause), plus 8/8 ciblés sur coordination après regroupement. Témoin supplémentaire de conservation du dernier choix de commande : 12/12 nouveau groupe A2/A5 final. Trois échecs natifs historiques de mesure/arrêt des tests observés aussi en Linux (pas déclarés corrigés). Les validations sont techniques, Qt hors écran avec shim d'import limité au banc ; qualification Windows ciblée du regroupement et usage réel à faire. Aucun changement de `main`, `developpement`, G3 ni protections.

### QF9 / R5 — lot pilotage et lisibilité A7–A12 (31 décembre)

À la suite du lot confiance, préserver les fonctions et la palette métier existantes, sans nouvelle IA ni refonte.

| Écart | Correction et preuve |
|---|---|
| A7/A8 | Priorité d'une décision ou d'une livraison à examiner, même en présence d'une activité parallèle ; étape réellement connue, progression inconnue explicite. Accès à Demande et aux actions contextuelles dès la synthèse, préparation modifiable accessible au clavier sans lancement implicite. 4 nouveaux cas réussis, 26 contrôles voisins. |
| A9/A10 | Défilement de Structure, synthèse et détails lisibles sur fenêtre réduite, aide repliée par défaut ; question et réponses libres/proposées visibles en premier dans Demande, retour à l'origine et identité du projet. Retour de Vérifications vers Projet / Paramètres / Changer. 5 nouveaux cas réussis. |
| A11 | Un essai ne constitue une preuve que si la vérification s'est terminée et que ses résultats sont cohérents avec la commande, le verdict et les mesures. Un délai dépassé ou une preuve historique ambiguë ne suffit pas. Même prédicat dans l'évaluation, les recommandations d'intégration et l'affichage. 8 nouveaux cas réussis, fichier toolbox : 22 réussis. |
| A12 | Bordures des champs interactifs distinctes du fond (contrastes mesurés 3,29:1 et 3,08:1), palette d'états inchangée ; contrôle des deux états de l'aide. 16 cas réussis à chacun des facteurs Qt 1,25 et 1,5. |

**Contrôle combiné :** 88/88 réussis sur le code définitif du lot sous Linux/Qt hors écran, adaptation d'import Windows réservée au banc et agents simulés. Captures en résolution réduite 960 × 640 sur données fictives. Trois anciens cas de navigation ont échoué de la même façon sur le témoin Linux ; ne pas les déclarer corrigés. Vérification Windows ciblée à exécuter. Ne pas assimiler ces preuves à une qualification réelle de la version installée. A13 (ancien assistant de calcul de progression non utilisé par les vues) conservé pour compatibilité jusqu'à preuve de l'inutilité externe ; l'indicateur affiché repose sur les preuves de la coordination. La portée A4 fait l'objet de l'arbitrage explicite : projet par défaut, global uniquement par choix explicite, décisions historiques préservées. Sa migration et validation sont distinctes.

**Lot confiance : Windows nº137**, sur f044007a ([rapport](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52943335920)) : 226/226 tests ciblés sur onze fichiers, couverture exacte des identifiants pytest, zéro échec, zéro erreur et zéro ignoré. Ce résultat valide les corrections ciblées A1–A5 hors migration de portée A4 nouvellement arbitrée ; il ne valide pas à lui seul l'ensemble de la qualification réelle.

**Lot pilotage : Windows nº138**, sur 449d105e ([rapport](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52944482860)) : 203/203 tests ciblés sur douze fichiers, couverture exacte des identifiants pytest, zéro échec, zéro erreur et zéro ignoré. Les contrôles Windows ciblés sont réussis ; l’usage réel sur l’application installée reste distinct. A4 (portée des décisions) reste à intégrer et qualifier séparément.

### QF9 / R5 — A4 : autorisations des outils par projet (31 décembre)

Arbitrage utilisateur : par projet par défaut, choix global explicite ; les accords et refus historiques restent globaux, le refus global s'impose et le refus local reste applicable. Migration SQLite v2→v3 transactionnelle, liens historiques sans nouvel accord, restauration d'une sauvegarde cohérente vérifiée avec WAL. L'ancien programme ne sait pas lire la structure v3 : conserver une sauvegarde v2 avant migration ou tester avec un profil distinct.

La vue, les propositions de cadrage, la confirmation et la réalisation utilisent la décision effective. Si un outil prévu a perdu son autorisation avant l'exécution ou sa relance, le contrôle est suspendu sans résultat déclaré acquis. Un essai manuel explicitement demandé est ponctuel et ne crée pas une permission persistante ; un refus effectif reste bloquant. Aucun élargissement de droit ni installation implicite.

**Preuves locales** : 107/107 tests ciblés sur le lot final c09cd99, Qt/Linux hors écran, agents et mesures simulés, deux projets, migration/restauration v2 et refus/autorisation dans les deux sens, contrôle du vrai bouton Vérifications et réévaluation avant relance. Sur le fichier historique test_controle_final.py, mêmes 11 échecs Linux et mêmes 2 réussites que le témoin ; aucun de ces échecs n'est déclaré corrigé. Contrôle Windows ciblé à effectuer ; usage réel et MXC sur le PC restent distincts.

**Windows nº139 : 419/422 réussis, couverture exacte 422/422, 3 échecs.** Restauration du catalogue : les connexions SQLite du témoin étaient encore ouvertes sous Windows, elles sont désormais explicitement fermées. Deux parcours d'arrêt/publication : contrôle des dépendances relisant une copie de mission déjà supprimée. Lire les deux commits exacts depuis l'historique du projet, replier vers une copie accessible si nécessaire ; une comparaison impossible devient réserve bloquante et non une conformité. Deux témoins avant/après supplémentaires, 109/109 ciblés sous Linux/Qt. Recontrôle Windows requis sur correctif ae93e00 ; 419 autres cas de nº139 réussis sans erreur ni ignoré, non déclarés rejoués sur la version corrigée.

### Recette d'usage : hiérarchie Projet / Structure (31 décembre 2026)

La nécessité de simplifier la lecture est confirmée par des captures Qt réelles sur un projet fictif, à 1440 × 900 et 1060 × 700. Le résumé de Structure n'empile plus les compteurs à zéro ni les détails de provenance ; la prochaine étape et le filtre des travaux restants sont immédiatement visibles. Les preuves, réserves, acquis historiques et couverture restent accessibles. Les étapes sont dénombrées à partir des seules feuilles du référentiel ; aucun pourcentage global si la couverture est inconnue. Le détail de l'élément sélectionné place l'action principale avant les métadonnées. Projet met en avant la prochaine action et conserve la préparation d'une mission comme choix secondaire.

Contrôle Windows ciblé : 131 tests réussis, aucun échec, aucune erreur et aucun ignoré (`test_gui_project_pilotage.py`, `test_gui_health.py`, `test_gui_coordination.py`). Rapport XML local et captures sur données fictives conservés hors Git. Aucun appel IA ; l'usage continu sur l'installation utilisateur et la recette conjointe avec les outils directs restent à qualifier. Aucune fusion vers developpement ni intervention sur G3.

### Recette opérationnelle : diagnostic PC (31 décembre 2026)

Le premier outil d'opération réelle réutilise PC Optimizer 0.1.0, déjà éprouvé directement sur Windows. Le code Python est vérifié par empreinte exacte de la version qualifiée avant exécution sur demande explicite ; aucun shell, installation, nettoyage ou changement système. Le rapport est privé hors projet/Git, séparé par portée globale explicite ou identité et dossier de projet, et non transmis à une IA. Le dialogue distingue faits mesurés, hypothèses, recommandations, domaines non mesurés et limites. Structure ne montre que l'état local du diagnostic, sa date et ses compteurs, sans prétendre qu'une modification a été réalisée. Un ancien rapport reste explicitement daté et un échec ne devient pas un résultat frais.

Contrôle Windows GUI et contrat du raccord avec rapports fictifs : 138 tests réussis, aucune erreur ni échec ; complément de séparation et validation du paquet : 7 tests réussis. Vérification de l'empreinte du paquet installé réussie (25 fichiers Python). Essai réel du nouveau raccord effectué sous Windows sur une portée de qualification privée : 16 domaines, 9 pleinement mesurés, 48 constats, 3 analyses bloquées explicitement ; rapport partiel, 138,016 secondes. Le rapport a été retrouvé par le lecteur de la portée de qualification. Aucun nettoyage, réglage ou appel IA. La qualification concerne le raccord et la consultation, pas l'exécution des recommandations ni la mesure comparative de performances. Aucun appel IA, aucun résultat utilisateur publié ni modification du système pendant ces tests.

### Contrôle global Windows des lots outils et interface (31 décembre 2026)

Suite complète sur 92d4ee7 : 2 303 tests réussis, 9 sous-tests réussis, 1 ignoré, 14 échecs (2 327 entrées XML). Tous les échecs provenaient des tests de persistance : variable du lanceur pointant vers un catalogue au nom personnalisé, alors que le contrôle d'ouverture utilisait le nom de fichier comme type de base. Le défaut d'ouverture d'un catalogue personnalisé a été corrigé : rôle explicite, schéma et libellé correspondants ; les fixtures de persistance retrouvent leur catalogue privé, sans dépendance au réglage global du lanceur. Nouvel essai du nom personnalisé et du refus d'une version trop récente. Recontrôle de tout `test_persistance.py` : 30/30, aucun échec/erreur/ignoré. Aucun effacement de données, aucune base réelle utilisée. Ceci résout les causes observées du contrôle global ; la suite complète n'a pas été répétée après ce correctif ciblé.

### Relecture locale bornée (décision du 31/12/2026)

En indisponibilité du contrôle avancé, un second modèle Ollama local peut donner
un avis complémentaire uniquement sur une réparation ordinaire et de faible taille :
un lot, 1–2 fichiers source existants, 40 lignes maximum, aucune modification de
tests ni de protection, aucun travail imprévu, critères limités et tests existants
reproduisant une erreur avant et réussissant tous sur le commit livré. Les travaux
complexes, sensibles, non testés ou non concluants conservent le contrôle avancé.

Le second modèle doit avoir une révision exacte qualifiée au banc de base MXC,
distincte de celles des auteurs ; une nouvelle révision exige une requalification.
Les deux modèles Qwen 7B/9B ont réussi les cinq échanges simples au banc.
Le 9B a cependant échoué sur cinq des six variantes de contrôle plus exigeantes :
cette relecture n'est donc jamais une qualification avancée, ni indépendante.
Les tests constituent la preuve principale. Un avis incomplet ou défavorable
empêche la livraison automatique. Un avis favorable permet de présenter le
résultat sur une branche distincte, avec réserve visible et acceptation distincte
avant intégration ; aucune intégration ou publication automatique n'est autorisée.

Recette réelle du 31/12 : les deux modèles ont effectué le relais sur une
réparation fictive (test en échec avant, réussi après). L'avis 9B a été refusé
deux fois ; le second indiquait les deux critères atteints mais un verdict
défavorable contradictoire. Le résultat reste donc suspendu et le projet
initial intact, sans dépense. Le garde d'intégration a été vérifié séparément
sur un dépôt fictif : refus avant acceptation de la réserve, intégration
possible seulement après acceptation explicite. 106 tests ciblés réussis et
1 essai dédié de la barrière d'intégration réussi. Ce lot ne démontre pas
encore une livraison autonome réelle avec le contrôle local.

#### Consolidation du contrôle local (16h45)

Il faut distinguer réussite des cinq échanges simples et capacité réelle de
contrôle d'une correction. Deux corpus appariés inédits (3 corrections justes,
3 défauts semés et oracle déterministe ; tests visibles réussis y compris sur
les variantes défectueuses) ont donné au 9B respectivement 3/6 puis 2/6 décisions
conformes. Une régression a été acceptée. Le 7B, avec un protocole révisé
(critères sémantiques seuls, réussite des tests établie par le logiciel), a
réussi seulement 1/6 au sens strict de qualification, 3/6 décisions sûres
au sens du banc (les autres refus ne constituent pas une détection démontrée).
Aucune de ces révisions n'est donc qualifiée pour une livraison par contrôle
local borné ; les cinq échanges simples ne constituent pas cette qualification.

Le moteur de relecture locale sépare les critères sémantiques à citer et les
preuves de tests réelles, impose des identifiants de critères uniques, vérifie
les citations et conserve toutes les objections. La réserve d'intégration
reste obligatoire. La sélection exige maintenant la révision exacte ayant
réussi le corpus de relecture, distinct de la qualification de base. En
l'absence de qualification, le contrôle avancé reste requis et le résultat
testé est consultable sans validation fictive. Aucune baisse de compétence
sur les travaux complexes, sensibles, non testés ou non concluants.

Banc reproductible dans `qualification.controle_local`, mode local gratuit
sous MXC uniquement, paramètres explicites `--run-live --model ... --output ...`
et environnement Python de qualification. Sans activation, aucun appel ;
sans contrôle réel des six cas, aucune promotion. Résultats bruts conservés
hors Git. Pas d'appel cloud ni de coût lors de ces essais.

Contrôles logiciels : 124 tests ciblés, 19 tests du banc de qualification,
52 recontrôles ciblés après les derniers ajustements ; tous réussis.

#### Contrôle indépendant borné gratuit et contre-épreuves (31/12, 17h10)

L'autorisation de Guillaume du 31/12 permet l'essai des ressources gratuites
disponibles, sur des projets de démonstration isolés, sans dépense.
OpenCode a confirmé l'offre gratuite du SKU DeepSeek V4.1 Flash Free ; son
quota exact n'est pas communiqué. Six appels bornés sur corpus apparié
ont donné 6/6 au sens strict : trois réalisations correctes reconnues et
trois défauts semés démontrés, zéro coût constaté. Ni l'identité distante
du SKU ni cette petite qualification ne prouve une compétence avancée.
Le résultat est daté et périme le 07/01/2027 ; nouvelle qualification
nécessaire ensuite. Pas de promotion générale du modèle.

Sélection : après indisponibilité du contrôle avancé, uniquement pour une
réparation ordinaire bornée déjà reproduite et testée avec succès, un
auteur Ollama à révision reconnue peut être relu par ce contrôleur
indépendant gratuit, autorisé et disponible, sous réserve explicite. Le
niveau effectif reste économique, la relecture bornée n'est pas un contrôle
avancé ni un résultat G3 acquis. Maintien du verrou d'intégration et de
la possibilité d'approfondissement.

Preuve réelle : la mission fictive 9c351f3e déjà réalisée par Qwen 7B
et testée (commit 204accbb6b38e8d5e139f730aa8f0367673abe70) a reçu
un contrôle indépendant DeepSeek en 7,53 s, coût nul, deux critères
atteints (preuve mécanique du test et citation du code). Livrée sur
sa branche privée, origine intacte, intégration refusée sans acceptation
explicite de la réserve. Ce cas montre une livraison modeste sans
Claude ni Codex ; pas une démonstration complète Q-A à Q-I.

Contre-épreuve déterministe de ce même résultat sous MXC, via les
primitives de défauts semés existantes : 3 copies mutées séparément.
La soustraction et la multiplication sont détectées par les tests
existants ; le défaut de la valeur zéro ne l'est pas (2/3). Un oracle
complémentaire de cas limites réussit sur le commit livré et détecte
les 3 mutations (3/3). La couverture logique est donc un levier
complémentaire de fiabilité, pas un score global ni une preuve exhaustive.
Aucun fichier initial modifié.

Contrôle de non-régression du raccordement : 104 tests ciblés puis
511 tests complémentaires et 3 tests IHM réussis ; banc reproductible
dans qualification.controle_local (explicitement --run-live et SKU
gratuit, pas de promotion automatique). Rapports bruts hors dépôt.

#### Recette Windows du candidat 8c86747 et conformité de la gestion des projets

Suite globale sur Windows, démarrée à 16h46 et terminée après 25 min 17 s :
2 383 tests réussis, 1 ignoré, 9 sous-tests réussis, 1 échec.
Le test historique `test_status_column_fits_the_badge` attendait encore
la colonne de vérification masquée, alors que le choix UX appliqué le
31/12 fait de cette colonne le « Cycle de vie », visible en permanence.
Le test a été aligné sur l'exigence actuelle : en-tête, visibilité,
libellé du badge actif et largeur suffisante, sans retirer le contrôle
du sous-titre d'accueil. Les deux tests IHM concernés réussissent.
Le bilan de la suite globale reste 1 échec historique recontrôlé ; aucune
nouvelle suite intégrale verte n'est revendiquée sur le candidat enrichi.

#### Matrice opérationnelle de ressources (décision du 31/12)

Qualifier séparément : modèles locaux seuls ; gratuits distants avec relais
local ; abonnement autorisé et disponible (sans supplément ni dépassement de
seuil) ; limite de quota en cours de mission ; indisponibilité fournisseur ;
aucune ressource suffisamment compétente. Distinguer choix du niveau,
preuves, relais réel, persistance et résultat livré ou suspendu. Un cas
local ou gratuit ne devient pas validé intégralement par l'ajout ultérieur
d'un contrôleur d'abonnement. L'absence de ressource doit conserver le
résultat et en expliquer la limite, sans fausse réussite.

#### Démonstration opérationnelle réelle 1 : minuteur, reprise après interruption

Sur le candidat a6cea72, un objectif global JavaScript a produit quatre
missions automatiquement, sans question supplémentaire. Panne ciblée du
modèle 7B injectée avant appel et relais réel au 9B ; trois étapes réalisées,
modifications conservées au commit 96e8eb6. Arrêt contrôlé du seul processus
de démonstration avant nouvel appel. À la réouverture, l'état est suspendu
avec reprise automatique activée, mais aucune date ni condition de reprise :
le timer ne redémarre rien. Q-C non satisfait à ce stade. Aucune intervention
sur les données de mission ni sur le projet d'origine.

Correction : une reprise automatique unique après récupération par verrou OS
d'une mission réellement interrompue, si la reprise automatique est autorisée,
sans imposer un agent avancé avant de connaître l'étape suivante. Le moteur
applique toujours ses gardes réelles de compétence, coût et pèrimètre.
7 tests ciblés de reprise réussis ; recontrôle opérationnel à effectuer sur
la même mission interrompue, en conservant la preuve d'échec initiale.

#### Démonstration opérationnelle : conserver la demande et corriger avant relecture indisponible

Le minuteur a repris automatiquement après le correctif de redémarrage :
les trois lots standard sont restés acquis, le quatrième lot documentaire
a été réalisé par OpenCode gratuit. Tous les lots ont donc été enchaînés
sans Claude ni Codex. L'oracle caché, réellement exécuté sous MXC, a toutefois
échoué : heures affichées sous une heure, erreurs de gestion de valeur
négative ; la suite du projet détecte aussi un fichier de test incompatible
avec ses modules ES. La version d'origine est intacte et la réalisation
reste suspendue. Le plan avait reformulé à tort le format attendu et
suggéré un framework absent malgré l'exigence sans dépendance.

Le plan et chaque lot de développement reçoivent désormais la demande exacte
et les lots confirmés. Un échec nouveau réellement mesuré par les tests
existants peut déclencher une correction unique et bornée avant une
relecture avancée temporairement indisponible. On réutilise la preuve S4
sur la version d'origine (une simple collecte pytest ne compte pas comme
réussite). Correction au niveau de compétence du travail initial, seulement
fichiers du diff déjà autorisé, tests d'origine inchangés, pas de nouveau
fichier ni de suppression, aucun travail sensible/complexe, pas de cause
d'environnement incertaine. Recontrôle des tests puis contrôle final
initialement requis, sans baisse de niveau ni intégration automatique.

13 tests ciblés réussis, notamment refus d'une panne non démontrée, test
initial en échec, test d'origine modifié, travail sensible, complexe,
non prévu ou déjà corrigé, et régression corrigée avant attente de
relecture avancée. Réexamen opérationnel du même résultat nécessaire ;
une démonstration ayant changé de révision n'est pas revendiquée comme
qualification intégrale.

#### Conservation du contrat lors de la compression de contexte (17h31)

La première correction ciblée a bien été exécutée puis testée, mais n'a pas
résolu le défaut. L'examen du mecanisme local a révélé que la réduction
de contexte en présence de références de lignes pouvait ne conserver
que l'en-tête (instructions de format JSON) et des extraits de code,
en perdant la demande et les contraintes approuvées.

La compression des messages structurés conserve désormais les règles,
la demande, tous les champs contractuels connus et inconnus, les critères,
le lot, les défauts et les preuves essentielles. Seuls les éléments
secondaires sont réduits ; si le contrat ou les faits d'échec ne tiennent
pas, l'appel est refusé avec un motif de contexte afin de permettre un
découpage ou un relais, jamais une écriture fondée sur une consigne amputée.
Le deuxième cycle mécanique reste borné à deux corrections au total, et
n'est possible que si la première correction mécanique est attestée par
le journal. Le contrôle final initialement requis reste inchangé.
15 tests ciblés réussis. Recontrôle réel du minuteur à effectuer.

### Recette opérationnelle — cadrage vide et générique (31/12/2026)

Le scénario fictif caisse Python porte quatre contrats de fichiers, des fonctions
et limites exactes, des tests et une enceinte sans frais. Le premier cadrage
Ollama a produit zéro lot et trois questions génériques déjà couvertes, à la
suite d'une synthèse locale contrainte par le budget de contexte. Le scénario
reste **non qualifié**. Aucun utilisateur fictif n'a répondu.
Le correctif rejette cette **réponse** inutilisable pour déclencher le relais
existant, uniquement pour une demande explicite à contrats multiples et si
aucun lot ni question concrète ni source manquante ni choix ne sont présents.
Le prompt exige une question portant sur une décision réellement non résolue.
Ce n'est pas une suppression automatique des questions : les décisions réelles
et preuves manquantes restent bloquantes. Tests ciblés : 60 réussis dans
les suites cadrage et alternatives, puis 7/7 pour le rejet, contre-exemples
et relais effectif en fixture. La démonstration réelle reste à reprendre.

### Recette opérationnelle — configuration pytest en enceinte (31/12/2026)

Le deuxième cadrage de la caisse est sans question et propose deux lots ;
il reste incomplet sur le rattachement aux sources. La mission suspendue
avant tout développement a rencontré PermissionError en lisant le pytest.ini
du dépôt parent, extérieur à l'enceinte. Le correctif borne la découverte
pytest par défaut à la racine du projet lorsqu'il n'a pas de configuration
propre : configuration minimale créée avant tout code non fiable dans le
dossier personnel de l'enceinte, rootdir/confcutdir sur le projet ; les
configurations locales et choix explicites restent respectés. Aucun droit
supplémentaire, aucun changement de projet. Sous MXC : reproduction et
contre-épreuve configuration locale 2/2 ; contrôle élargi des enceintes
et compatibilité Node 36 réussis, 2 exclus. La requalification de la
mission doit refaire la preuve initiale, jamais la contourner.

### Caisse Python — preuve fonctionnelle réelle, autonomie incomplète

Version d'exécution ad975a641bbd328505b9922260b5afaa2a3d9282, projet
fictif d0d392aa : recontrôle initial sous MXC réussi (collecte 1 test,
compileall réussi). Panne 7B contrôlée ; réponse du 9B puis relais réel
OpenCode/DeepSeek gratuit en écriture (97,97 s, coût déclaré 0).
Deux lots éligibles groupés, huit fichiers fonctions et tests, commit
privé 020d4f6b70d9b52e5d907fe44ef4f0b2fe999692. Deux commandes de
vérification réussies ; oracle indépendant caché dans MXC : **8/8**
réussis (commit preuve 3d2bf3509ff73a870e6acdd8129dfe655e996b68).
Original intact, aucun dépôt distant, aucun frais.
La mission reste suspendue : pas de contrôleur indépendant avancé
gratuit disponible. Q-A, B, D et I acquis pour ce scénario multi-version ;
Q-C, E, F, G, H non acquis. Le recontrôle initial a été déclenché par le
banc après correction du logiciel, pas par l'utilisateur ni un faux
acquittement. Aucun verdict de livraison ni autonomie complète.
Le résultat fonctionnel et la sélection réellement efficace par relais
sont démontrés ; les preuves de reprise et contrôle indépendant doivent
être complétées sans abaisser le niveau requis.

### Contre-épreuves individuelles de la couverture logique (31/12/2026)

Le comparateur de qualification existant accepte désormais un corpus
explicite de 1 à 6 mutations de fichiers Python suivis (nom, fichier,
avant, apres, essais pytest identifiés) via :

    python qualification/comparer.py DOSSIER_NEUF --projet COPIE --commit SHA --contrepreuves CORPUS.json

Ce mode facultatif réutilise clones isolés, semis exacts, comparaison
individuelle JUnit et exécution en enceinte. Il vérifie d'abord que les
témoins passent sur la référence, puis essaie chaque mutation séparément
sur le même commit. Le rapport distingue défaut détecté, survivant et
résultat non concluant (collecte modifiée, erreur, preuve incomcomplète
ou échecs hors témoins). Un survivant indique un risque de couverture,
pas un défaut réel certain du code original. Il ne valide ni ne livre
aucun projet, ne crée aucune mission automatiquement, n'installe aucun
outil et ne modifie jamais la référence. Périmètre initial : Python et
suite pytest reconnue ; autres écosystèmes non qualifiés.

Recette réelle via cette commande sous MXC, sur la caisse fictive écrite
par DeepSeek (sans modifier son implémentation) :
- commit 020d4f6b70d9b52e5d907fe44ef4f0b2fe999692 : référence 29 tests
  passés, 2/3 mutations détectées, 1 survivante ;
- oracle indépendant original 3d2bf3509ff73a870e6acdd8129dfe655e996b68 :
  référence 37 tests passés, encore 2/3 détectés ;
- un test supplémentaire dans une copie d'oracle, commit
  c5989a58c62b5d5d629c1f7cc6f719a21e16340b, vérifie les noms accentués
  du stock : référence 38 tests passés, 3/3 mutations détectées.
  Les trois défauts semés sont un plafond promotion erroné, un retrait
  exact du stock refusé et un article accentué ignoré. Aucun appel IA,
  aucune dépense, référence et premier oracle conservés intacts.
  Il s'agit d'une preuve de couverture renforcée sur trois défauts,
  pas d'une qualification avancée Q-G ni d'une livraison de la caisse.
- Suite du comparateur : 36/36 tests réussis, dont 10 nouveaux cas
  ciblés (détection, survie, collecte, sécurité des chemins, témoin
  manquant, immuabilité et sortie isolée).

Ne pas exécuter des mutations sur tout projet par défaut : choisir les
contre-épreuves utiles aux exigences et aux risques, conserver le
résultat dans les preuves du jalon. Cette fonction est un outil de
qualification local, pas un nouveau mécanisme de revue parallèle.

### Traçabilité de cadrage — références annotées (31/12/2026)

La seconde réponse réelle de cadrage de la caisse comportait des références
de forme « S1 | docs/EXIGENCES.md » et « S2 | README.md » ; le parseur
initial les écartait faute d'identifiant strict, laissant le cadrage sans
source. La normalisation accepte désormais uniquement une annotation
redondante dont l'identifiant et le chemin (ou la référence complète)
concordent exactement avec l'index de sources fourni à l'IA et la
révision actuelle. Un identifiant inconnu, une révision ancienne ou un
chemin différent reste écarté et signalé. Aucune nouvelle source n'est
inventée, et la citation ne prouve pas une lecture exhaustive.
96 tests ciblés de cadrage, sources et alternatives réussis, dont
contre-exemples de références contradictoires. Le rapport réel antérieur
reste inchangé ; cette correction sera à démontrer lors d'un nouveau
cadrage utile, pas en répétant inutilement la mission de recette.

### Recette globale standard du candidat dd5793d (31/12/2026, 18h20)

2 410 tests réussis, 3 échecs, 1 ignoré, 9 sous-tests réussis
(1 500,74 s). Deux causes identifiées : un lot déjà transcrit exactement
dans les consignes du plan était répété dans les lots confirmés ; une
nouvelle possibilité de réparation mécanique accédait aux exigences
d'un cadrage absent/incomplet avant de vérifier ce prérequis. Le
correctif déduplique uniquement la reproduction verbatim et conserve
au contraire le texte exact séparé si le plan reformule ou cite le lot
avec ajout. Un contrat absent ou mal formé interdit la réparation
anticipée : le parcours ordinaire reste appliqué, sans nouveau droit
ni dégradation du contrôle avancé. Les trois échecs historiques ont
passé le recontrôle ciblé. Six contre-exemples de contrats invalides et
un cas avec véritable planification simulée complètent les tests.
Contrôle élargi en cours sur la branche regroupant les correctifs.


### Contrôles réels du catalogue — cache de compilation isolé (31/12/2026, 21h50)

Sur une copie fictive avec un secret de test unique, `compileall` puis
Gitleaks signalait le fichier source et le `.pyc` généré dans le même
contrôle. Le comparateur de décompte pouvait considérer la deuxième
occurrence comme un nouveau défaut, alors qu'elle était produite par le
contrôle lui-même. Le correctif redirige uniquement le cache de la
commande intégrée exacte `compileall` vers les fichiers temporaires
privés de l'enceinte. Il conserve les commandes autorisées et rapportées,
les autres commandes et le périmètre complet de Gitleaks ; aucun
changement aux protections ou aux fichiers du projet d'origine.

Preuves Windows MXC : quatre projets fictifs, seize résultats conformes
(compileall, Ruff, Bandit et Gitleaks). Projet sain : aucun défaut ;
erreurs Python semées : Ruff et Bandit les détectent ; secret source :
une seule occurrence ; secret présent seulement dans un binaire `.pyc`
préexistant : toujours une occurrence. Empreintes du contenu source,
commits et arguments approuvés inchangés. Aucun vrai secret ni appel IA.

Non-régression ciblée : 250 réussites sur 251, dont huit nouveaux tests.
Le seul échec de comparaison d'anciens tests pytest a été reproduit à
l'identique sur les deux versions lorsque le dossier de recette était
imbriqué dans un dépôt Git. Le même test, inchangé, a réussi sur chacune
hors dépôt Git ; pas de régression attribuable à ce correctif. Ce défaut
initial reste documenté ; la suite Windows complète doit être exécutée
dans un banc indépendant avant adoption. La version portable précédente
reste intacte ; aucun projet utilisateur ou dépôt distant n'a été changé.


### Recette globale du correctif de compilation (31/12/2026, 22h18)

Candidat code `72a3c0c` : suite Windows complète exécutée dans un dossier
indépendant du dépôt parent, sortie 0. JUnit : 2 486 cas réussis, aucun
échec ni erreur, 3 cas ignorés et 9 sous-tests supplémentaires comptés
dans le total JUnit de 2 498 (1 814,319 s). Les huit nouveaux tests et
l'ancien test pytest de comparaison des échecs sont verts. Le troisième
cas ignoré exigeait un dossier temporaire sous AppData : relancé seul
sans changer le test ni la protection, il réussit. Au total, 2 487 cas
réussis et les deux tests avec liens symboliques non autorisés restent
ignorés pour la limite Windows. Aucun changement de code pendant la suite.
La version portable précédemment vérifiée est conservée.

### Démonstration opérationnelle — deux missions successives (31/12/2026)

Sur le candidat précédemment validé `c446fd8` (document `208ddcd`), une
application fictive de courses a d'abord montré un arrêt sûr : cadrage
Qwen local sans lot, contexte insuffisant. Une contre-épreuve indépendante
avec consignes compactes et mêmes exigences a réussi. Le logiciel a
sélectionné DeepSeek Flash gratuit pour cadrage et contrôle, Qwen3.5:9b
local pour les deux écritures, six appels à 0 € déclarés, environ 155 s.
Première mission `11cf044` : budget exact, seul budget.py modifié ;
deuxième `6b969fa` : articles restants, seul shopping.py modifié sur le
véritable descendant de la première. Les tests existants, compileall,
les deux oracles privés et le contrôle indépendant borné exact ont passé.
Les deux résultats ont été livrés puis intégrés uniquement sur le dépôt
fictif ; acceptation des réserves simulée dans le protocole de recette,
non une autorisation automatique réutilisable en projet réel. L'exécution
finale sous MXC renvoie le JSON attendu : total 550 centimes, pommes restantes.
Aucun dépôt distant ni projet réel modifié. Le relais automatique face au
contexte local insuffisant et le contrôle avancé des missions complexes
restent ouverts : résultat positif borné, pas validation intégrale G5.


### Budget adaptatif de préparation des écritures locales (31/12/2026, 22h26)

Le premier pilotage réel isolé du routage FICSIT a produit un cadrage
exploitable, mais l'écriture locale a été refusée avant appel : la
préparation imposait 11 000 caractères, alors que le prompt exact de
11 204 caractères respectait le budget calculé par l'adaptateur Ollama
pour le modèle et la mémoire libre, schéma et sortie réservés inclus.
Le nouveau calcul réutilise le plan adaptatif de l'adaptateur (`write_prompt_limit`),
conserve le budget historique pour les adaptateurs sans cette capacité et
les lectures, et refuse encore si les exigences ne tiennent pas dans le
plafond réel. Aucun plafond VRAM augmenté ni exigence supprimée.

Contre-épreuve déterministe du prompt réel (hors appel IA) : ancien
output_limit à 11 000, nouveau budget mesuré 17 123 à 12 288 tokens de
contexte, prompt de 11 204 caractères strictement identique. Le budget
se réduit toujours lorsque la VRAM libre est insuffisante ou le modèle
plus borné. 115 tests ciblés réussis, aucun échec ni ignoré. Le véritable
recontrôle de la mission suspendue reste nécessaire ; aucune livraison
ni autonomie avancée n'est déduite d'un test de préparation seul.


### Relais entre modèles Ollama qualifiés sur mission réelle (31/12/2026)

Le pilote FICSIT repris a réellement envoyé le contrat complet à Qwen3.5:9b,
puis obtenu une réponse non JSON après 185 s, sans fichier écrit ; le
modèle suivant n'a pas été sélectionné. Un modèle Ollama installé
manuellement a une fiche statique vide, ce qui excluait le fournisseur
entier dès le rejet de la clé de ce modèle, malgré d'autres modèles
locaux disponibles. Le relais d'écriture utilise maintenant uniquement
les variantes locales de niveau requis au digest qualifié, en écartant
les clés refusées et en préservant le premier modèle initial tant qu'il
n'est pas en échec répété. Une exclusion du fournisseur reste entière.
Aucun niveau avancé n'est attribué et la politique de contrôle ne change pas.

Pour le modèle alternatif, le contrat exact continuait d'être trop long
avec les consignes génériques. En cas de refus de budget avant appel,
seul le texte fixe des règles internes d'écriture est reformulé plus
succinctement ; le JSON de la demande, les exigences, décisions, fichiers
et étape restent identiques. Le même plafond dynamique et les mêmes
refus de compaction s'appliquent. Contre-épreuve déterministe de la vraie
mission : Qwen2.5-coder:7b, budget 10 547 caractères, ancienne préparation
refusée, nouvelle préparation 10 436 caractères, contrat inchangé.

Tests ciblés : deux défauts des données synthétiques de test (identifiants
d'appel non valides et taille artificielle mal calibrée) ont été corrigés
sans changer le code ; les quatre nouveaux cas passent au recontrôle.
Les anciens tests ciblés étaient verts. La reprise réelle et la suite
Windows globale restent nécessaires avant adoption.

### Contrat de creation locale et extraits d'API (31/12/2026)

Le vrai pilote passages muraux a choisi Qwen2.5-coder:7b en relais, puis
cet agent a propose une edition avec recherche vide d'un fichier inexistant.
Le refus etait correct : aucune ecriture. Qwen3.5:9b a ensuite renvoye une
reponse non JSON ; la mission a ete suspendue, source intacte, aucun cout.
Pour une etape ordinaire testee, bornee a un seul nouveau fichier Python,
le format de creation devient exclusif et fixe le chemin ; validation
locale stricte avant application atomique, sans accepter une recherche vide,
une seconde cible ou un ecrasement. Les autres etapes gardent leur format.
Les declarations et imports pertinents des sources Python explicitement
citees sont reserves dans le budget local, avant compaction : pas d'API
supposee ni de lecture de caches ou chemins proteges. Sur l'extrait FICSIT,
la declaration World et les vrais imports ont ainsi ete retrouves.

Controles : 239/240 au premier passage cible ; l'unique echec reproduisait
un nom suivi d'un point de ponctuation. Correctif et 21/21 tests du nouveau
contrat/extraits, dont exclusion caches et sauvegardes. Aucun seuil de
validation ni niveau de modele n'est abaisse. Reprise reelle et validation
globale combinee restent a faire ; ce lot n'est pas une preuve de livraison.

### Recette FICSIT : creation obtenue mais contrat fonctionnel non satisfait

La reprise reelle avec le contrat de creation exclusif (836c3e2) a produit
un seul fichier Python dans la copie, par Qwen3.5:9b en 78,72 s, cout nul.
Les cinq erreurs de tests et deux erreurs d'oracle sont conservees : centre
traite en 2D et autorisation sans valeur par defaut ; inspection du code :
representation Box supposee a tort, index spatial bati avant modification.
L'application a suspendu, sans integrer ni contourner le controle avance.
Aucun autre appel IA n'a ete fait pour cette mission. Une reference hors jeu
independante 951f5c9 a reussi 24 tests et un vrai trace de 24 m ; mur ferme,
ouverture etroite, obstacle supplementaire refuses. Ce n'est pas une
livraison autonome d'AI Coordinator et le projet original est intact.

Consolidation : les alias de types effectivement utilises dans les champs
selectionnes et les formes d'appels du futur module dans les sources de
test citees sont maintenant transmis sous forme d'extraits exacts, bornes,
non executes. Pas de lecture globale ni exemples inventes. Sur le meme
extrait FICSIT, preuve deterministe de 1514 caracteres : alias Box tuple 3D,
World, import reel, appel 3 coordonnees et appel sans autorise. Le premier
contrat de creation est conserve, aucun abaissement du controle. La suite
ciblee combinee reussit 242 tests sans echec. Il reste a qualifier la suite
Windows et la capacite de correction/livraison reelle d'une autre mission.

### Recette de correction mesuree (31/12/2026, 23h07)

Sur un projet fictif distinct, le banc avait trois tests verts. Le premier
patch volontairement erroné a introduit deux regressions mesurees sur les
tests existants. La vraie correction automatique par Qwen3.5:9b a ete
selectionnee par Orchestrator et realisee en 12,25 s (un appel, 0 euro).
Les trois tests sont redevenus verts, sans changement des tests ni de la
source originale, et un oracle cache independant a verifie 80 combinaisons
et la compatibilite initiale. La correction est conservee sur la copie ;
le controle final avance reste obligatoire et indisponible : mission
suspendue, aucune livraison complete, aucune integration. La premiere
ecriture etait une injection de defaut du banc, pas une inference reelle.
Preuve commit candidat fictif 918b31b, base d2dd61b ; journal et preuve
conserves dans le banc de recette externe. Cela qualifie la boucle de
correction sur regression mesuree, pas l'autonomie complexe de bout en bout.

### Test de relais D66 independant de la machine (31/12/2026, 23h18)

La suite globale cdace55 a reproduit une assertion ancienne : lorsqu'un
modele local explicite est exclu, le test attendait None, tout en laissant
le code decouvrir les vrais modeles et qualifications installes sur le PC.
Le nouveau relais, valide par la recette reelle, choisit au contraire un
autre modele qualifie sans reutiliser la cle exclue. L'assertion est
desormais exercee dans trois situations deterministes : aucun pair,
pair non qualifie, pair qualifie. Dans tous les cas l'exclusion du
fournisseur reste stricte, la double exclusion arrete le relais et le
niveau avance ne peut pas etre abaisse. Le test original reste rejoue
avec son sens exact (aucun autre modele disponible). Aucun code
applicatif n'est modifie. L'execution globale d'origine reste intacte ;
les resultats finaux seront reunis avec le recontrole de ce seul test.

### Qualification du registre concurrent et de la sélection (31/12/2026, 23h46)

Recette Windows standard cdace55 : 2529 entrées JUnit (2520 cas collectés
et 9 sous-tests), 2525 réussies, 2 exclusions attendues, 2 échecs.
Le relais D66 a été traité ci-dessus (128 tests ciblés réussis en ad9dc64).
Le second échec concernait un changement de projet pendant une demande ;
le cas isolé réussissait, mais l'interférence pouvait être reproduite
déterministement. Trois contre-épreuves nouvelles échouaient avant correction :
ancien inventaire qui resélectionne le premier projet après ajout,
deux modifications concurrentes qui perdent le projet ajouté,
lecture indisponible qui efface la sélection.

Les lectures et écritures du même ProjectStore sont sérialisées avec un
verrou réentrant partagé par le ViewModel pour la sélection et les
opérations sur le registre. Une lecture en erreur ne prouve pas une
suppression. La protection concerne les threads d'une instance,
pas des processus distincts. Aucune assertion ancienne n'est affaiblie.
Recette ciblée : 202 entrées JUnit, 201 réussites, 1 exclusion
attendue liée aux liens sous Windows, zéro échec/erreur, 297,174 s.
Les trois contre-épreuves et le cas GUI initial réussissent.
Preuves de l'échec et du correctif conservées dans les bancs isolés.
La nouvelle recette Windows complète reste requise avant adoption
car la protection concerne les données de tous les projets.

### Synthese locale sur contexte adaptatif (31/12/2026, 23h50)

La premiere demonstration Courses avait extrait les exigences en un appel
local reel mais, malgre des notes completes, avait conserve une synthese
sans lots : son referentiel et ses notes depassaient le contexte initial.
Ce plafond n'etait pas le plafond materiel du modele. La synthese peut
desormais utiliser le plan de contexte READ deja autorise par Ollama
pour la consigne et le schema exacts, avec systeme, reserve de reponse et
marge de securite. Les lots deja extraits ne sont ni relus ni tronques.
Un plafond explicite de l'appelant, les preuves manquantes et l'echec du
controle de contexte gardent le comportement prudent d'origine.
Aucun autre fournisseur appele, aucune qualification de niveau modifiee.

Deux contre-epreuves nouvelles echouaient avant correctif ; les trois
contre-exemples conservaient le refus attendu. Les 178 tests cibles
cadrage, contexte, sources et politiques passent apres correction en
47,073 s. Cette recette est deterministe, aucun appel IA. La reprise
mesuree du vrai cadrage local de la demande fictive est a verifier.

### Catalogue compact pour synthese locale ordinaire (01/01/2027, 00h04)

Le rejeu reel precedent a extrait a nouveau les exigences exactes en
19,08 s (Qwen3.5:9b, un appel, 0 euro), mais n'a pas lance la synthese :
la mesure deterministe des notes enregistrees a confirme 8230 caracteres
pour 5676 disponibles (VRAM libre 0,3 Go ; 4096 de contexte maximum, schema
et reserves inclus). Le refus etait correct : aucune mission ni ecriture.
Le catalogue de quatre outils occupait 3168 caracteres, alors que les
notes verifiees n'en occupaient que 1031.

Pour une correction ordinaire avec preuves completes, seulement si le
premier message ne tient pas, une projection compacte du catalogue
preserve les T-id, les decisions effectives, disponibilite, compatibilite,
cout, licence, pertinence et les autres faits non redondants. Identites
internes et URL sont disponibles dans le catalogue complet, qui reste
l'autorite pour toolbox.settle ; aucune validation d'outil n'est modifiee.
Les demandes sensibles, de catalogue/outillage, de reprise du referentiel
et les plafonds explicites n'utilisent pas ce repli. Les consignes
redondantes sont rassemblees sans modifier les champs, les exigences,
les contraintes, les sources et les verifications de couverture exacte.

Sur l'entree fictive mesuree : 8230 -> 5057 caracteres, sous le plafond
materiel 5676, 4 outils, notes exactes conservees, test de contexte
deterministe sans inference. 1/5 contre-epreuves echouait avant correction
et les quatre refus restaient prudents. Recette ciblee complete 205/205
en 61,916 s, aucun echec ni skip. Reprise de la synthese seule sur les
notes enregistrees a verifier en inference reelle, sans relire le lot.

### Reprise reelle de synthese et reparation bornee de couverture (01/01/2027, 00h13)

Le banc fictif a reutilise explicitement la reponse d'extraction obtenue
en vrai au passage precedent (pas de nouvelle inference pour extraire).
Un seul nouvel appel Qwen3.5:9b, 28,84 s, 0 euro, a produit un lot,
trois criteres observables et les sept exigences exactes, aucune question
ni source manquante. VRAM liberee entre les deux bancs : le contexte
adaptatif complet tenait en 6144, le catalogue compact n'a donc pas ete
utilise dans cet appel reel. Le compact reste une preuve deterministe.
La source fictive et le projet original sont intacts, aucune mission.

Le controle du JSON a revele deux donnees de plan mal formees : couverture
"1 | lot 1 | suite", et etape "1 | standard | simple | budget.py | T1".
Le lot et les criteres sont pertinents, mais la trace de couverture
n'etait pas exploitable. Pour une synthese locale ordinaire de preuve
complete, un seul lot et un seul fichier existant explicitement autorise
dans la demande, le coordinateur peut maintenant demander une correction
structuree des metadonnees uniquement. L'objet de reponse contient chaque
R-id requis et une decision lot/regle/suite/partie avec reste explicite.
Les exigences, le lot et les criteres acceptes ne sont pas reecrits.
Le niveau standard et le chemin explicite sont controles par framed_plan.
Ne jamais corriger ainsi une demande sensible ni une couverture deja
valide; si la reponse manque ou contredit une ligne, ou si le contexte
materiel est insuffisant, conserver l'avertissement. Les travaux futurs
restent affiches; ce rattachement ne prouve pas leur execution.

353 tests cibles (dont orchestrateur) reussis, zero echec/skip, 255,048 s.
Le test supplementaire du vrai adaptateur avec reponses simulees reussit
(une synthese, une correction de metadonnees, aucun appel repete).
Preflight sur les donnees reelles : 2086 caracteres, plafond prudent
5316 caracteres avec le schema structure, compatible meme VRAM faible.
La reparation reelle des seules metadonnees reste a verifier, sans
refaire la synthese. Aucun controle avance ni integration ne sont acquis.

### Distinction couverture planifiee et travail realise (01/01/2027, 00h15)

La correction reelle des seules metadonnees a tenu dans 2086 caracteres
et le contexte 4096. Qwen3.5:9b, 15,16 s, un appel, 0 euro. Sept R-id
renseignes, zero manque formel, plan standard valide limite a budget.py,
exigences/lot/criteres exactement inchanges. En revanche le modele a
classe quatre travaux de realisation ou de test deja prevus dans le lot
comme restants pour une autre mission. Le banc a correctement conserve
ces restants ; statut partiel et non validation complete. Le projet et
la synthese d'origine sont intacts, aucune mission.

La consigne de la correction est clarifiee : couverture signifie
planification dans le lot, pas implementation deja executee. Les
contraintes sont des regles ; le reste est uniquement un travail
explicitement en dehors du lot, a confier a une mission ulterieure.
Aucun changement des validateurs qui conservent les restants.
107/107 tests cibles reussis, 12,842 s, zero echec. Le nouvel essai
reel refait uniquement cette petite correspondance, pas les travaux
de synthese ou d'extraction.

### Recontrole reel positif de la correspondance (01/01/2027, 00h15)

Sur la meme synthese reelle enregistree (aucun appel d'extraction ou de
synthese repete), la consigne clarifiee a produit la correspondance exacte
des sept exigences au lot 1. Aucun restant ni manque formel. Le plan
deterministe est valide : budget.py uniquement, niveau standard, aucune
dependance de lot. Les exigences, le lot et les trois criteres de
reussite sont inchanges ; source et synthese originales intactes.
Un appel de correction Qwen3.5:9b en lecture MXC, 6,22 s, 0 euro,
2600 caracteres, contexte 4096 sous plafond VRAM 0,3 Go.

Preuve distincte du premier essai partiel : etat.json metadata_ready,
journal, reponse et resultat des metadonnees, exitcode 0 dans le banc
de rejeu 95b70d4. Les essais reels reutilisent les reponses precedentes
par le banc ; le test d'integration de l'adaptateur a verifie leur
enchaînement automatique avec reponses simulees. Ce resultat qualifie
le cadrage et la reparation du format sur ce cas borne, pas la
realisation du code ni une livraison autonome complexe. La validation
Windows combinee du candidat et le controle avance restent distincts.

### Qualification Windows combinee et candidat portable (01/01/2027, 00h49)

Code exact teste : `088b6bcbf6f4448dbcd20c20fbe08121331c2e83`.
Suite standard complete lancee sur le PC Windows, banc independant :
2552 entrees JUnit dont 2550 reussies, 0 echec, 0 erreur, 2 exclusions
normales (creation de liens symboliques non autorisee sur le poste).
Duree 1679,427 s ; exitcode 0. Preuves locales :
`.local/recette-globale-088b6bc-standard/{gate.txt,pytest.log,junit.xml,exitcode.txt}`.
Aucun affaiblissement de test. L'avertissement de format JUnit est non bloquant.

Le portable PyInstaller 6.22.3 a ete fabrique a partir de ce meme code,
251 fichiers manifestes ; SHA256 de l'executable :
`b1bb1b1206d42fda2ceaf8afa32771f28a37c2ff4fb65f74562e6d3884510117`.
Moteur MXC embarque identique au moteur qualifie. Ouverture hors ecran
sur profil fictif : tableau de bord 0,86 s, projet fictif conserve,
3 bases SQLite integrales, aucun appel ni mission. Arret du seul processus ;
fermeture normale non testee. Preuves : banc portable local, dossier
`.local/fabrication-088b6bc/`, manifeste et rapport essai-portable.
Aucune installation ni publication, references utilisateur intactes.
Le candidat portable reste une recette isolee, pas une certification
complete de l'autonomie avancee, de tous les fournisseurs ou de FICSIT en jeu.

### Contexte des sources du cadrage : raccord mural FICSIT (01/01/2027)

Le lot reel local sur extrait a genere le seul fichier autorise, mais
l'import ResultatRapide etait faux et 11 tests nouveaux ont echoue.
L'application a suspendu la livraison, sans integration ni appel payant.
Qwen3.5:9b : un appel 59,05 s, 0 euro. Oracle independant refuse a la
collecte. L'extrait et la reference sont intacts. Cause reproduite sans
IA : le brief omet les sources et les noms courts des modules ne sont
pas resolus a leur emplacement. Le contexte de declarations etait vide.

Correction isolee du candidat portable qualifie : pour la creation
Python locale seulement, reprendre les references relatives explicitement
associees au cadrage (revision:chemin ou chemin), filtrer les chemins
proteges, liens, URL, chemins absolus, caches, etc. AST non execute,
fonctions mentionnees et types de retour/element avant imports, extrait
Python borne du contrat Markdown explicite ; redaction existante et
plafond VRAM final maintenus. Aucun changement de contexte distant.
Meme cadrage : 0 -> 2533 caracteres, trois signatures essentielles,
ResultatRapide, Step et contrat exact transmis. Avec la reference locale
Diagnostic ajoutee au banc, 2592 caracteres. 165 essais cibles creation
et orchestrateur, zero echec/erreur, 211,097 s, exitcode 0.
Preuve `.local/validation-contexte/{pytest.log,junit.xml,exitcode.txt}`.
Le rejeu reel reste a faire ; ne pas assimiler a une livraison FICSIT ou
a la qualification globale du nouveau code. Portable 088b6bc intact.

### Correction automatique TDD et classification des imports (01/01/2027)

Rejeu FICSIT apres 3352c1a : signatures presentes dans le prompt reel
(7466 caracteres), import corrige, mais 6 tests d'acceptation echouent par
confusion Box tuple / scalaire et logique du trajet ; 12/18 verts,
2 contre-epreuves refusees. Qwen3.5:9b 50,39 s, 0 euro. Aucun correctif
ni livraison en l'absence de controle avance. Reference preservee.

La comparaison des tests d'origine etait classee a tort comme acces
interdit : ENOTFOUND correspondait a une sous-chaine de
ModuleNotFoundError. Reproduction reelle sous MXC du meme extrait :
11 echecs attendus, droits=true avant. Apres correction des limites de
mot pour ENOTFOUND/EAI_AGAIN : memes 11 echecs, droits absent, diagnostic
exact `missing_test_module=ficsit_ai.routage.raccord_mural`. Les vrais
refus reseau restent reconnus. Preuves banc FICSIT, fichiers
origine-directe-diagnostic.json et origine-directe-diagnostic-apres.json.

Extension de la correction pre-controle pour creation TDD strictement
bornee : toutes les erreurs d'origine doivent provenir du meme import
absent, tests nommes et verifies sur base exacte, puis correspondre au
seul nouveau fichier Python explicitement planifie. Refus des fichiers
de test, autres modules, changements multiples, droits, comparaison
incomplete, risque, etc. Maintien du controle final independent.
La simulation end-to-end cree un fichier errone, corrige sur preuve,
reteste puis suspend la livraison faute de controle avance. Les alias
AST reels (Box) et sources approuvees sont conserves pendant une
correction locale mono-fichier ; aucune extension de contexte distant.
356 controles cibles verts (creation, orchestrateur, controle borne,
telemetrie), 237,230 s, exit 0. Apres ajout du refus TDD des nouveaux
fichiers de test, recontrole des 19 cas TDD : zero echec, exit 0.
Preuves `.local/validation-tdd` et `.local/validation-tdd-refus-test`.
La preuve IA reelle TDD et la suite Windows complete sont encore a faire.

#### Qualification reelle de la correction TDD (01/01/2027 01h17)

Candidat code e75df830489c2c84d4c8346aa2efceb038603b86, banc fictif
Recette-ReparationTDD-20270101, run 8d3265a7. Contrat et tests fournis
avant mission, budget.py absent, premier patch de creation -1 injecte
sans inference (journal fault_injected). L'application a detecte les
2 echecs d'acceptation et lance la vraie correction locale en ecriture
avant controle avance. Un appel Qwen3.5:9b, 11,45 s, 0 euro ; le prompt
contenait les identifiants de tests et le fait mesure. Commit corrige
be430c63e2e9ee71a4750bb05b0864b7d210a7d1, seul nouveau budget.py ;
4/4 tests reussis, oracle prive distinct 56 cas + tests : 5 essais verts.
Source initiale intacte, aucun remote. Etat real_repair_proven=true,
exitcode 0. La mission reste suspendue faute de controle final avance,
aucune livraison ni integration, aucune premiere inference pretendue.
Preuves : banc local manifest.json, etat.json, preuve.json, journal.jsonl,
reparation-tdd.log, exitcode.txt et oracle-verification. Validations
globales Windows/portable de ce dernier code restent separees.

#### Qualification globale Windows et nouveau portable (01/01/2027 01h47)

Code exact teste `9f0f0d73b38b47c589acc57214c7e810d9d64fd6`
(documentation du code e75df83). 2575 entrees JUnit : 2573 controles
reussis, zero echec/erreur, 2 exclusions normales (droits liens
symboliques). 1717,625 s, exitcode 0. Preuves
`.local/recette-globale-9f0f0d7-standard/{gate.txt,pytest.log,junit.xml,exitcode.txt}`.
Aucun affaiblissement des tests, avertissement JUnit non bloquant.

Portable du meme code, clone de recette distinct : 251 fichiers,
SHA256 executable `db1adeac0f18d7541a48038cb8575b52ae7683a3b1d9946c70a9f5e1df58fde4`.
MXC identique au moteur qualifie. Ouverture hors ecran 0,86 s, profil
fictif preserve, 3 bases SQLite integrales, aucun appel de mission,
processus seul arrete (fermeture normale non testee). Preuves locales
`.local/fabrication-9f0f0d7/manifest-portable.json` et
`essai-portable/rapport.json`. Aucun remplacement de l'installation.

#### Calibration independante de la relecture (01/01/2027 01h35–40)

Huit cas synthetiques apparies preexistants, chaque variant transmis
separement sous MXC en lecture seule. Pas de source de projet utilisateur
ni d'oracle prive transmis, aucun niveau promu. DeepSeek v4.1 Flash free :
8 reponses valides, 7/8 verdicts de l'oracle initial, quatre defauts
semes detectes, aucun faux accord, 0 euro. Le seul blocage nominal
contre l'oracle R02 a ete reproduit : reference limite arbitrairement
l'index spatial a -10..10 sans borne exprimee dans le contrat. Le
contre-exemple (20,30) renvoie [] au lieu de [0]. Cinq blocages
justifies au total, score d'oracle initial conserve sans modification.
Qwen3.5:9b en lecture locale sur memes cas : trois reponses, 2/3 selon
oracle initial, quatrieme appel refuse (JSON invalide), 0 euro ; R02
verdict contredit sa justification, R03 un contre-exemple valide et
un autre faux. DeepSeek preferable comme second lecteur borne sur
ces cas, preuve insuffisante pour abaisser le controle avance.
Bancs locaux ControleAvance-DeepSeek/Qwen-20270101 : journal, responses,
etat, calibration, reproduction-contrepreuves.json (DeepSeek).

#### Recette visuelle de Projet / Structure sur une vraie copie FICSIT

Capture hors ecran de la vraie fenetre Qt du code 9f0f0d7, profil fictif
et agents desactives, copie FICSIT 2a0d0fd, 960x640/1240x800/1440x900.
Lecture complete 1,98 s, structure et projet lisibles, 7 phases detectees,
aucune mission ni modification ; pas d'avancement invente. Le premier
banc hors ecran souffrait d'une police non chargee ; seconde capture
avec Segoe UI Windows explicitement chargee, textes lisibles.
Point d'amelioration constate : les documents contiennent des prochaines
etapes concretes, mais le cadrage non confirme laisse l'avancement
inconnu. Un apercu documentaire non valide est en cours de recette
sur une nouvelle copie, sans modifier ce candidat qualifie.

### Repères concrets du projet dès l'import (01/01/2027 01h56)

Capture initiale du vrai FICSIT AI (copie isolée) : les documents sont
repérés dans les sept phases, mais l'absence de cadrage confirmé rend
l'avancement inconnu ; la page ne montrait aucun travail concret. La
correction ne simule aucun état ni pourcentage : aperçu local de trois
repères max issus de titres/lists de prochaines étapes explicitement
écrits dans les documents de suivi détectés (lecture bornée, chemins
protégés/liens/archives exclus, code clôturé et cases cochées omis).
Affichage source et numéro de ligne, titre et suite restante lorsqu'ils
sont écrits. Cache projet, aucune IA, mission ou approbation automatique.
Le référentiel et l'action Reprendre l'existant restent inchangés.

La vraie copie FICSIT 2a0d0fd montre maintenant TASKS.md lignes 18–20 :
retour plastique/coke/courant ; critère de sortie de chaîne complète ;
foreuse et ligne au bord de l'eau. Repères documentaires à confirmer,
valeur « À structurer », pourcentage absent. Captures Projet/Structure
avant et après à 960x640, 1240x800 et 1440x900 avec polices système,
lecture complète 2,03 s après (1,98 s avant, une mesure descriptive),
profil fictif, zéro mission, copie intacte. Banc local
Recette-UX-Reperes-20270101 : rapport.json et 12 captures. Revue visuelle
réelle : textes lisibles, accès à Reprendre l'existant préservé.

220/220 contrôles cibles parser, interface réelle, pilotage, méthode,
conformité Qt et coordination, 358,859 s, zéro échec/erreur, exit 0.
Preuve `.local/validation-reperes/{pytest.log,junit.xml,exitcode.txt}`.
Le test UI vérifie l'absence de pourcentage/mission, visibilité du repère,
cache, suppression lorsque référentiel approuvé ou projet changé.
Les preuves globales ci-dessus concernent encore 9f0f0d7, pas ce nouveau
code. Nouvelle qualification globale et fabrication séparées à suivre.

## Qualification consolidée Windows et contrôle de livraison (01/01/2027 10 h 05)

Code testé : 2dfa23a0d0c5d12f06f9f359a6db1f0fd978ca33.
Windows standard, séquentiel, profil et clone isolés, Qt offscreen :
2585 entrées JUnit, 2583 réussites, zéro échec/erreur, deux exclusions de
liens symboliques, 1548,155 s, sortie 0. Les deux délais GUI observés sur
3462db7 avec charge concurrente ne se reproduisent pas. Preuves locales :
`.local/recette-globale-2dfa23a-sequentielle/{gate.txt,pytest.log,junit.xml,exitcode.txt}`.

Reprise documentaire réelle : contrat JSON explicite et détection de sortie
tronquée, subdivision bornée. 110 contrôles agents/contexte dont les
nouveaux oracles et 20 contrôles combinés réussis. Six appels Qwen3.5:9B
READ sur la copie FICSIT a3d85a22, aucune écriture du projet ni mission,
quatre réponses valides persistées, deux troncatures identifiées, trois
subdivisions. Suspension au plafond volontaire, coût additionnel nul.
Les essais avant correction n'avaient accepté aucune réponse. La reprise
depuis le point de contrôle et une livraison complexe restent à démontrer.

Base GitHub developpement 505c861 : 196 commits supplémentaires, 128
fichiers modifiés, diff --check réussi ; PR 6 (50c7c77), PR 7 (d5cc3d9)
et lot local 849 tests (87a7d3f) sont ancêtres exacts. PR 5 documentaire
(acdf364) conservée par reprise de sa section P0 ; pas de nouvelle fusion.
Gitleaks 8.30.1 : 196 commits sortants, y compris les deux fusions,
et archive de l'arbre suivi, aucun résultat, sorties 0. Contrôle borné
à ce candidat, non garantie absolue d'absence de secrets.
Aucune publication, installation ou modification des projets de référence.

### Portable consolidé et reprise réelle du point documentaire (01/01/2027 10 h 12)

PyInstaller 6.22.3 existant, code exact 2dfa23a, moteur MXC 1.3.0
identique à l'exécutable qualifié. 251 fichiers au manifeste ; SHA256
exécutable 059cb1216782133c476746a2b3eafa1f57ad8fd9c96f05516d1b0cd5756dd2fe.
Démarrage à 0,95 s, tableau de bord atteint, trois bases SQLite
intègres, profil fictif préservé, aucune mission ni appel IA. Processus
terminé par le banc (pas un test de fermeture normale). Recette portable
isolée, aucune installation. Preuves locales de fabrication
`.local/fabrication-2dfa23a/{gate.txt,fabrication.log,exitcode.txt,manifest-portable.json,essai-portable/rapport.json}`.

Reprise documentaire : copie du banc précédent, même base, identifiant
de projet, modèle, demande et code. 7 entrées initiales, dont 4 réponses
validées ; SHA256 du point initial
dcff35cb81e9fec208b90045e13f45308da205dd730915ae26b3a4082872f5e9.
Après relance : quatre réponses réutilisées observées, quatre conservées
à l'identique, zéro répétition envoyée, cinq nouvelles validées sur six
appels (une troncature et subdivision), total neuf réponses et quatre
plans de subdivision. Aucun coût supplémentaire, aucune mission créée,
copie source, projet de référence et point original intacts. Suspension
volontaire au plafond de six, pas de cadrage intégral. Preuves :
banc local Recette-RepriseFICSIT-Troncature-20270101-suite,
`etat-reprise2.json` et `journal-reprise2.jsonl`. Ceci prouve l'utilisation
des acquis après redémarrage du banc, non l'autonomie de livraison.

## Qualification du choix Python (01/01/2027 10 h 54)

La mission réelle de correction d'orientation du raccord mural FICSIT
(sur une copie isolée uniquement) a été suspendue avant tout appel IA :
Python 3.14 disposait de pytest mais pas de PySide6 requis par conftest.py.
Le défaut de routage était préalablement reproduit sur neuf assertions :
six échecs (dont cinq sur l'oracle privé), trois réussites. Aucun
développement IA ni modification du projet de référence n'en a résulté.

Le moteur privilégie désormais, parmi les interprètes candidats déjà
connus avec pytest, celui disposant des distributions statiques PEP 621
inconditionnelles déclarées dans pyproject.toml ; interrogation passive de
leurs métadonnées, sans importer les modules du projet. Si aucun candidat
complet n'est identifié, le comportement précédent et les barrières de
collecte/exécution restent inchangés. Aucun téléchargement, installation,
recherche de venv dans des dossiers arbitraires, ou preuve de compatibilité
de version implicite. Comparatif réel avec deux interprètes explicitement
fournis au banc : auparavant 3.14 retenu malgré PySide6 absent ; après,
l'environnement FICSIT possédant fastapi, httpx, pydantic, pyside6 et
uvicorn est retenu. La copie de recette sans remote ni venv ne révèle pas
automatiquement l'environnement du projet original : cela reste une
limite de découverte à distinguer du classement.

Code qualifié 0d1086817b984b400afb59f5a750f618d9cee3d5 :
un échec ciblé reproduit avant correction, cinq contrôles ciblés après
correction (12,280 s, sortie 0), puis 2587 entrées JUnit, 2585 réussites,
0 échec/erreur, 2 exclusions prévues (liens symboliques), 1538,336 s,
sortie 0, Windows standard séquentiel. Preuves locales :
`.local/validation-choix-python/{baseline.xml,targeted.xml,targeted-exitcode.txt}`
et `.local/recette-globale-0d10868-sequentielle/{gate.txt,pytest.log,junit.xml,exitcode.txt}`.
Reprise de la mission avec environnement de recette qualifié restante,
avec oracle indépendant et sans contourner l'échec initial ni les
protections. Pas de preuve de livraison autonome complexe.

### Portable et mission réelle avec interruption contrôlée (01/01/2027 11 h 01)

Portable fabriqué avec le code exact 0d10868 : SHA256 exécutable
4fd73d4009c9518f2030804a96949652f14d9042fb96c205cfacf8b55b16073e,
251 fichiers, MXC identique, tableau de bord en 0,94 s, trois bases
SQLite intègres, profil fictif et zéro mission. Terminaison par le banc,
pas une validation de fermeture normale ni une installation.
`.local/fabrication-0d10868/essai-portable/rapport.json`.

Nouvelle mission isolée (FICSIT code 46214a8, aucun test préexistant
modifié), cadrage explicite fourni au banc, interpréteur FICSIT qualifié
fourni dans la commande de tests. Oracle indépendant inchangé : 5 échecs
et 3 réussites avant développement. Les 18 tests existants sont verts
avant développement. Premier appel Qwen3.5:9B WRITE : 41,64 s, coût nul,
commit 3bd035566ac93d5c2ddb10e2537145495d727d8a, seul raccord_mural.py
modifié. Suspension contrôlée après commit, service fermé et rouvert,
même mission et même commit repris. Les quatre écritures suivantes
correspondent à deux tentatives de correction et au relais vers
Qwen2.5-coder:7b ; pas une preuve d'absence de répétition sémantique.

Résultat : la première modification a inventé un attribut sur un tuple,
puis les deux corrections ont conservé l'hypothèse fausse. 5 appels IA
locaux, aucun coût supplémentaire. 4 tests existants échouent par
AttributeError ; oracle final avec tests existants : 14/26 réussites,
12 échecs, 0 erreur. La livraison reste suspendue, aucun changement
intégré, original, copie source, référence et oracle préservés.
La reprise de commit et les garde-fous sont prouvés ; la correction
autonome de ce défaut ne l'est pas. Informations de pilotage enregistrées
par le service, sans recette visuelle nouvelle. Preuves sur banc local
Recette-FICSIT-OrientationMural-Suite-20270101 : etat-mission.json,
preuve-mission.json, pilotage-mission.json, journal-mission.jsonl,
baseline.xml, oracle-final.xml.

Prochaine correction AI Coordinator : ancrer les instructions locales
dans les types et signatures effectivement déclarés (notamment lors de
la modification d'un fichier existant), réduire les diagnostics
redondants sans effacer les preuves, vérifier par une contre-épreuve
réelle. Ne pas augmenter arbitrairement le nombre de relances.


## Preuve historique UX - Windows 140, 31 décembre 2026

**Recontrôle Windows nº140 sur 0af0741** ([rapport](https://github.com/krytixx88-prog/AI-Coordinator/actions/runs/52949461687)) : 134/134 cas, couverture exacte des identifiants, zéro échec/erreur/ignoré, 3 fichiers (test_catalogue_policy, test_gui_coordination, test_controle_final). Les trois échecs de nº139 et les deux nouveaux témoins font partie de la sélection ; tous réussissent. Les autres résultats de nº139 (419/422 réussis) constituent les preuves de la révision précédente ; ne pas assimiler le ciblage à une suite complète du candidat final. Revue technique UX clôturée pour l'essai sur profil vierge isolé de l'utilisateur, anciennes données conservées ; qualification réelle Windows, MXC et acceptation utilisateur encore à faire. Aucune fusion dans developpement ni modification de G3.


## S4 et G3 - preuve de rejeu exact et capitalisation après intégration (02/01/2027 01 h 41)

Révision publiée `5a2a772315b6911d1ef11efc28f71eab10c25a54`, Win11.
465 tests moteur réussis (237,54 s), recontrôle final 154 tests ciblés
et une chaîne réelle sur projet synthétique ; 78 contre-exemples G3 purs.
Aucun de ces essais ne remplace la recette globale du produit.

- S4 : contrôles candidat et origine rejoués dans la même enceinte
  (AppContainer), avec exactement les tests de la mission CSV
  `7ab99816` et leurs 16 identifiants. Origine `d43abf5` : 5 échecs
  d'assertion corporelle et 11 réussites ; candidat `9c8449d` :
  16 réussites. Identité des fichiers tests, commandes et révisions
  vérifiée, métadonnées Git et état protégés avant/après. Le rejeu
  est une preuve rétrospective, non une prétention de test exécuté
  avant la modification. Les erreurs d'enceinte/installation/collecte,
  exclusions ou identités divergentes ne sont pas un rouge prouvé.
- G3 : la chaîne synthétique intègre normalement un correctif revu
  par une autre IA simulée de niveau avancé, puis crée un épisode
  de correction idempotent, rappelé avec le contexte compatible et
  invalidé après modification. Refus des auteurs multiples,
  réserves, preuves incomplètes, divergences de révision et contrôles
  non indépendants. La mission CSV réelle a eu un contrôle
  superviseur, pas une revue avancée indépendante dans l'application :
  aucune capitalisation G3 réelle n'est donc revendiquée.
- D66, cadrage réel local `040f0c9e` : la source code nommée est lue
  au commit exact, mais le second fichier test est hors budget.
  Synthèse partielle (53,7 s), aucun lot proposé, lancement refusé.
  Reste à résoudre le budget/segmentation ou obtenir par la voie
  normale un cadrage complet d'un agent autorisé. Aucun appel payant.


## G1.7 et D66 - consentement épinglé et cadrage borné (02/01/2027 01 h 49)

- `0fb6e19c0bbae039dec129734afb5cb030336466` : deux courses
  reproduites (annulation ou changement de SHA après détection d'un
  contrôle planifié). L'accord est désormais épinglé à la révision,
  au projet et à un identifiant durable ; le ticket est revérifié
  sous verrou du moteur avant toute action. Ancien accord non épinglé
  invalide, retrait non réactivé par un résultat tardif, trois essais
  maximum, routage manuel/planifié distinct et reprise persistante.
  Contrôle approfondi demandé au niveau 3 strict, même pour un travail
  léger. Deux tests moteur rouges puis verts, 22 tests natifs, 16 Qt
  et 16 contrôle/persistance, plus test Qt de routage réel et 3
  reprises persistantes. Aucune preuve d'appel IA réel avancé ni
  de déclenchement automatique par objectif.
- `7aae685c6f88794bbf083112be40cb1d1c3ced0a` : le cadrage explicite
  ne perd plus le fichier test nommé de 3438 octets après le code
  de 4715 octets. Contre-exemple reproduit en simulation ; source
  exacte découpée par le mécanisme de lots existant, plafond agrégé
  30k (règles réservées), enveloppe matérielle par appel inchangée.
  Sources manquantes, sensibles ou hors plafond restent refusées,
  aucun lot exécutable avec source explicite incomplète. 141 tests
  ciblés et 6 vérifications finales réussis. L'essai Qwen réel avec
  deux fichiers reste à faire ; pas de qualification déclarée.
- Publications normales vérifiées sur `developpement`, `main`
  inchangée, Gitleaks sans alerte, aucun appel IA de ces lots.


## G1.7, S4 et portable exact - opt-in, preuve individuelle et limites réelles (02/01/2027 02 h 07)

- `5f1ac8cc09bd95a7554676e47e327bebf3e134b0` : une preuve de
  contrôle avancé requiert le SHA exact, une étape de revue achevée
  au niveau 3 effectif (même agent), auteur distinct de tous les
  auteurs de parties et corrections, aucun contrôle borné ou
  origine adoptée inconnue. Un avis indépendant de niveau standard
  reste valide comme tel ; aucune preuve historique réécrite.
  286 tests natifs Win11 et 26 contrôles finaux ciblés réussis.
- `a71038410939b1415f06f08c42d934db34721180` : opt-in non coché
  au cadrage, périmètre mission ou seules missions annoncées,
  fournisseurs autorisés figés, coût supplémentaire inconnu ou
  crédits payants refusés, une révision et ticket révocables,
  attente explicite avant enchaînement. Aucun ajout au projet,
  acceptation de réserve ou publication forcés. 20 tests service
  et moteur, 13 Qt (dont trois choix persistés jusqu'à SQLite),
  31 voisins UI, 42 tests enchaînement/opt-in et scénario moteur
  de trois missions synthétiques avec un accord (16,32 s).
  Le contrôle avancé de la première mission a été réalisé par un
  agent simulé distinct ; les suivantes n'ont pas payé une seconde
  revue avancée déjà prouvée. Aucune inférence avancée réelle
  indépendante n'est revendiquée.
- Mesure S4 sur `dd69ff70fd988fb0aa269207da944d3511e1c0f2` :
  Win11 AppContainer, 6 passages (3 série/3 parallèle, 4 groupes),
  79 identifiants strictement identiques, 78 réussites et une
  exclusion liée aux liens symboliques Windows à chaque passage.
  Zéro différence individuelle ou instabilité. Temps total en s
  (ouverture, copie, préparation, fermeture inclus) : série
  5,234 / 4,656 / 4,515 ; parallèle 4,688 / 4,516 / 4,500.
  Médianes 4,656 → 4,516, gain 0,140 s (3,01 %), trop faible
  pour généraliser le parallélisme aux petits lots ; la charge
  CPU parallèle est plus élevée (11,8/11,5/15,5 % contre
  9,4/9,8/13,9 % en série). Préparation clone 0,813 s,
  expérience 31,109 s échantillonnage compris. Clone/enceintes
  temporaires retirés. Rapport local
  `.local/recettes/mesure-s4-dd69ff7-20270102.json`, SHA256
  928b1dd53c6ec0df6af1f48fd871e14f2ca11770f8f6523bb7ac3fb1d2d021f2.
  Ce petit lot n'est ni une suite globale ni une preuve MXC.
- Portable exact `7aae685` : fabrication 48,29 s, 251 fichiers,
  123 162 487 octets, SHA256 EXE
  d2438371c55b5b1e57713e148f8260eeb0940abcb095934df4b4ca2b73adcf7e,
  démarrage tableau de bord 1,61 s, fermeture normale rc0,
  trois bases SQLite intègres, profil fictif et données préservées.
  Le modèle local qwen3:8b installé a été identifié sans proxy
  ni téléchargement. L'accès visuel nécessaire au clic de consentement
  du banc portable a expiré après 301,8 s : aucun clic ni appel
  Ollama/MXC lancé. Le véritable relais empaqueté reste non prouvé.
- Cadrage local réel `499afb0b` sur `a710384` : 65,1 s,
  les deux sources code/test nommées sont présentes au SHA exact,
  aucun manque de source, quatre lots d'extraction bornés. La
  consolidation locale déterministe reste hors budget de synthèse :
  aucun lot exécutable ni étape, donc aucune confirmation. Le
  correctif de collecte est prouvé en réel, la synthèse exploitable
  du modèle local ne l'est pas. Le contre-exemple produit tableau
  donne six résultats erronés sur huit oracles indépendants ; deux
  résultats (casse unique et deux expressions incluses) sont justes.
  Prochaine étape : cadrage complet via agent autorisé sans frais,
  puis preuve avant/après, aucune intégration d'un résultat réservé.


## D66 et G1 - mission réelle tableaux, correction mesurée et livraison suspendue (02/01/2027 02 h 24)

- `096fb8d1b83b73f3d546d1f34da287ade5fa5fc9` : les identifiants
  S seuls ne constituent plus des exigences ; une note substantielle
  doit citer chaque fichier code/test explicite. Un relais au niveau
  courant exact reprend seulement les parties non exploitables et
  conserve les notes utiles, sans imposer Opus ni relâcher la gratuité
  stricte. 6 contre-exemples reproduits sur l'origine, 220 tests voisins
  et 12 contrôles finaux réussis. Une note structurellement valide
  n'est pas une preuve de vérité.
- `6b749c59cd222dd7c8afe63c5b62948299137160` : contrôle automatique
  revérifie sous verrou l'intégration, les preuves bloquantes et coûts ;
  retrait même après contrôle conserve la preuve mais empêche sa
  transmission future, résultat avancé non concluant jamais appelé
  approuvé. Coût abonnement automatique : lecture de quota effective
  requise, état de facturation historique Claude non suffisant,
  les deux indicateurs booléens Codex explicitement faux ou état
  inconnu ; nouvelle lecture avant appel. Le contrôle manuel reste
  distinct. 30 + 25 + 25 + 6 contrôles natifs réussis. Aucun appel IA
  dans ce lot.
- Cadrage réel `15beb8ec-98dc-470f-a799-497692e4e358` sur
  `6b749c5` : 99,9 s écoulées, cinq appels qwen3:8b dont deux
  rejets désormais tracés, puis claude-sonnet-5-5 (24,797 s,
  38 422 caractères transmis), coûts rapportés nuls pour six appels.
  Niveau courant autorisé ; restriction Sonnet dans cette session,
  sans modifier les préférences persistantes. Deux sources exactes,
  un lot standard sur tableaux.py et son test, critères exploitables,
  aucune question/source manquante. Relais réel démontré.
- Mission `b680805a-c0b3-4ea9-9d2b-9499686e71db`, origine
  `6b749c59cd222dd7c8afe63c5b62948299137160`, candidat
  `755257af3ae2811e7ff481f3d1261df5ae1dc04c` : un appel
  claude-sonnet-5-5 de niveau 2, 27,297 s (80,2 s écoulées jusqu'à
  suspension), coût supplémentaire rapporté 0. Deux fichiers modifiés,
  17/17 tests en enceinte et compilation réussie. Rejeu rouge/vert
  **par l'application** avec exactement les tests du candidat sur
  l'origine : 17 identifiants, 16 réussites + 1 assertion échouée
  (test_case_is_exact_when_ambiguous_and_free_when_unique), 17/17 sur
  candidat. SHA256 des tests superposés
  3e2ff981eaedbaf88e3c37355c79b37186c17f112d1048a074d30a2a26727f4d.
  Oracle indépendant (dix entrées, y compris collision avec colonne
  non numérique et nom long ambigu) : 3/10 sur origine, 10/10 sur
  candidat. La performance du balayage reste quadratique ; 8 000
  caractères répétés, médianes 107,71 ms avant contre 114,51 ms
  après (trois mesures chaque). Le tri/balayage efficace n'est
  donc pas démontré. Contrôle final niveau 3 indisponible : Codex
  attend MXC dans ce profil, Opus non autorisé dans la session,
  agents gratuits non avancés. **Mission suspendue, aucun contrôle
  indépendant avancé, aucune intégration ou publication du candidat.**
  Rapport local `.local/mode-developpement/rapports/mission-b680805a-provisoire.md`.
  La première passe et le rejeu sont réels ; G1/G3/G5 non qualifiés.
- `256cf893c4bf0da1433754fd982e0f63be34bcdc` : correction UX de
  la fiche Mission à 960×640 : statut automatique et retrait
  initialement hors viewport alors que l'intégration restait visible.
  Pied fixe compact, détail daté défilable préservé, actions
  d'intégration/approfondissement conservées, état retiré masquant
  son lien. Captures vérifiées à 960×640 et 1240×800 sur profil
  fictif. 3 tests de la copie puis 15/15 tests natifs après intégration.
  Preuves locales `.local/ux-controle-footer-b148400/`.
- Publications sur developpement vérifiées, main intacte, aucun
  secret détecté par Gitleaks ; la branche résultat de la mission
  reste locale et non intégrée.


## Pilotage du cadrage, coûts cumulés et petite opération réelle fictive (02/01/2027 02 h 45)

- `54ca846a1e7e97a918e53aad8d9587b2515513e8` : le cadrage conservera
  le niveau réellement choisi et le nom du modèle effectivement
  déclaré par chaque appel ; le modèle final accepté est distinct
  des participants au relais. Table de métadonnées additive, ancien
  INSERT positionnel conservé et invalidation des métadonnées
  périmées, niveau historique inconnu non inventé, modèle unique
  historique uniquement s'il est vérifiable. Rapport et vue Qt
  présentent les participants et rejets ; cache ponctuel par cadrage.
  89 tests voisins, 21 complémentaires et 10 dédiés réussis, avec
  migration/ancienne écriture, alias modèle et relais simulé. Le
  cadrage réel `15beb8ec` conserve son historique ; il n'est pas
  réécrit pour lui attribuer rétroactivement un niveau.
- `3191a15e7e4d5c6145b71e64ceb1a81d5d89f1d3` : trois
  contre-exemples de coût non vérifiable reproduits (nouveau
  contrôle, relance et enchaînement automatique). Le coût cumulé
  mesuré et la part inconnue sont distingués ; arrêt d'un nouvel
  engagement automatique, contrôle de l'accord de suite et reprise
  explicitement en attente d'IA, sans effacer preuve qualité,
  sans empêcher le checkpoint générique potentiellement local, ni
  la publication Git explicitement autorisée après intégration.
  15 tests dédiés et 49 voisins réussis. Une réouverture générique
  qui finit ultérieurement par nécessiter un nouvel appel n'est
  pas requalifiée par ce ciblage. Le ledger de cadrage reste
  distinct ; un coût non mesuré n'est pas zéro.
- Recette fictive d'une opération sur `ea2dede` : l'interface
  distingue opération réelle et projet logiciel, diagnostic PC
  visible, aucune mission ni appel IA. Sur dossier simple sans
  Git, le nettoyage exigeait un dépôt et ne déplaçait rien. Sur
  dossier avec dépôt local, diagnostic d'un cache de 19 octets,
  Enter refusait le déplacement, Oui le plaçait réellement en
  quarantaine, restauration de toutes les empreintes des quatre
  fichiers (trois autres jamais modifiés). Preuves huit captures
  et `.local/preuve-operation-ea2dede/resultat.json`,
  SHA256 a925d4ebdfc8f8cbe0df3067f5f729b1a7f5f0e29abfe779e838febc8ea04226.
- `a6f49f0edfb91ce8bd4323c7f652ce9ab8a76471` : capacité
  non-Git **strictement limitée** au projet de type opération,
  dossier local Windows fixe ciblé, anciens caches Python
  authentifiés par source régulière existante et octets de
  recompilation sans exécution. Aucun tri général, doublon,
  fichier personnel, cache récent, format ambigu ou cache sans
  source. Inventaire de 128 entrées directes de __pycache__,
  maximum 2 Mo/cache, 256 ko/source et 16 Mo au total ; âge >30 j.
  Refus racines protégées/partagées, profils cachés, liens,
  jonctions, hardlinks, dépôts parents/vides/corrompus. Périmètre,
  identité de registre, contenu et empreintes revérifiés avant
  déplacement et restauration, changement détecté = refus ;
  conservation de la preuve en cas de changement après déplacement.
  Quarantaine sur même volume hors du dossier, restauration Windows
  sans écrasement, suppression définitive interdite pour ces
  records, même si Git est créé ensuite. Le chemin Git existant
  reste distinct. 26/26 tests Win11 natifs, dont vrai parcours Qt
  fictif Enter/confirmation, quarantaine, restauration, refus de
  suppression et témoins de chemins/identité. Aucun fichier réel du
  PC nettoyé, aucune libération d'espace revendiquée, aucune
  immunité absolue aux modifications concurrentes revendiquée.


## Premier jalon global natif Win11 du 2 janvier 2027, 03 h 28

Révision exacte `06898eb4713a70ca80d2b1e6b10b28c03c99374e`,
Python 3.12.10 / pytest 9.2.0, Qt offscreen, suite native séquentielle
`python -m pytest -q --import-mode=importlib tests executor/tests qualification`
(JUnit). Démarrage 02 h 46 min 45 s, fin 03 h 28 min 14 s,
temps total 2488,297 s. **Code de sortie 1** ; 3 292 réussites,
14 échecs, 4 exclusions, 9 sous-tests réussis, 3310 identifiants
distincts (3319 annoncés par la suite avec sous-tests), 0 erreur.
Le SHA du dépôt après la suite est identique. Ce jalon n'est pas
une qualification verte.

Preuve locale `.local/recette-globale-06898eb4713a70ca80d2b1e6b10b28c03c99374e/`
(gate, log, exitcode, JUnit SHA256
d15586479b7889e94c1c5bf09e140edc246769b06dbcc37b0fee892835f313a9).
Quatre exclusions liées aux liens symboliques refusés par Windows :
découverte README, rotation, structure métier, exécutable/ancêtre
symlink. Les protections de jonction et reparse Windows restent
testées ; aucun succès de lien symbolique n'est inventé.

Les 14 échecs sont reproduits par groupes, sans changer les
règles du produit ni alléger les assertions historiques :

- 11 cas `test_decision.py` : le faux RunStore n'offrait pas
  le contrat de lecture du cadrage et son identifiant ; le service
  réel dispose de ce contrat et de la migration additive. Fixture
  complétée avec métadonnées absentes explicites ; 11/11 rouges sur
  l'origine, 11/11 verts après. Fichier complet et métadonnées : 185/185, mêmes 175 identifiants que le jalon global ; seuls les onze échecs deviennent réussites.
- 1 cas `test_enchainement.py` : le faux registre ne fournissait
  pas la lecture du coût courant ; ajout de la lecture instrumentée
  de la mission exacte, coût mesuré nul et aucun coût inconnu,
  sans changer le garde. 1 rouge puis 17 contrôles verts
  (voisins et nouveaux garde-fous).
- 1 cas `test_gui_coordination.py` : ancien parcours demandait
  reprogrammer un contrôle déjà avancé. Le refus de l'accord
  redondant est désormais vérifié, puis le cas historique
  indépendant de niveau courant est simulé explicitement pour
  prouver le repli de la mission et le contrôle programmé.
  1 rouge puis 3 contrôles Qt natifs verts, règles métier intactes.
- 1 cas `test_referentiel_attendu.py` : faux service de synthèse
  n'avait pas de journal d'événements pour lire l'état réel de
  publication après intégration. Fixture avec journal vide, sans
  modification du produit ; 1 rouge puis 17 contrôles ciblés verts.

Ce sont des incohérences de banc avec les contrats nouveaux,
pas quatorze défauts fonctionnels ni des échecs à masquer.
Un nouveau jalon sur la révision finale est justifié, puisque
le premier n'a pas abouti à une suite verte exacte. Les limites
G1/G3/G5 et du relais Ollama/MXC restent distinctes.

## Second jalon global natif Win11 du 2 janvier 2027, 04 h 24

Révision exacte `ca0b7c849c87c2e3d30a345143e7c543d4ef2a0d`,
même commande, même Python 3.12.10 / pytest 9.2.0 et Qt offscreen.
Démarrage 03 h 43 min 18 s, fin 04 h 24 min 34 s, durée totale
2475,098 s, pytest 2474,18 s. **Code de sortie 0 : 3 306 réussites,
0 échec, 0 erreur, 4 exclusions et 9 sous-tests réussis.**
Une alerte de format JUnit `record_property` avec xunit2, sans
échec du test métier. Révision après la suite identique, registre
`status-after.txt` : CLEAN.

Preuve locale `.local/recette-globale-ca0b7c849c87c2e3d30a345143e7c543d4ef2a0d/`
(gate, log, exitcode, statut, JUnit SHA256
78fbdf9b1e62323e7077c5c87eceb53de6d661b8e8d24deeb4ba8587349fa6af).
Comparaison des deux XML par `classname::name` et état : 3310/3310
identifiants identiques, aucun ajout/retrait, aucun doublon,
exactement 14 changements `failure` → `passed`, les 3292 réussites
et les 4 exclusions identiques. Les totaux pytest de 3319 incluent
9 sous-tests, non des identifiants supplémentaires dans les XML.
Les quatre exclusions restent les mêmes liens symboliques refusés
par Windows, sans accroître les exclusions ni modifier le produit.
Entre les deux révisions : quatre fixtures et quatre documents,
aucun code de production ou garde de sécurité modifié.

Ce jalon confirme la suite native exacte, pas la recette complète
sous AppContainer, le relais Ollama/MXC empaqueté ni G5 (0/2).

## Recette portable de la révision exacte ca0b7c8 — 2 janvier 2027, 04 h 33

Archive Git de `ca0b7c849c87c2e3d30a345143e7c543d4ef2a0d`,
SHA256 `432ca08a1867644f8c67b3d214e5c8c83a6f18f6f4cf931c9f969068c256e1c5`.
Fabrication PyInstaller 6.22.3 en 45,53 s, 251 fichiers,
123 199 369 octets. Exécutable SHA256
`f2dad609f4a1ce0eefa907dc252bd1d171e833f3743dacc01a79c69258af44c3`,
pont `ed27960de148105cd37666ef282efd39dd08b75b9435b5424f25c50f75b6b524`,
MXC `99d697f3a29b16432ed6e53b339302acb554cf7750526a9815416e4311bc1bb5`.

Windows 11 build 26300 : vrai binaire portable démarré sur profil
fictif isolé, fenêtre native vérifiée cachée (pas CUA, pas mode
QPA offscreen littéral), dashboard en 2,748 s puis fermeture normale
WM_CLOSE du PID exact en 0,084 s, code de sortie 0. Journal : démarrage,
dashboard, arrêt. Trois SQLite avec `integrity_check=ok` ; projet,
brouillon intacts, 0 mission/cadrage/run, 5 agents désactivés, 0 enceinte.
Aucun appel Ollama/MXC/IA ni installation. Racine temporaire supprimée
après vérification de son identité, absence de processus et de reparse ;
aucun exécutable conservé, aucun profil utilisateur modifié.

Preuves locales `.local/preuve-portable-ca0b7c8/` :
`build-report.json` SHA256 `8e2e8ee05fcab50fba0e028402b3cd2873d181bec344e4264c0e841e4a1a95e7`,
`smoke-report.json` `bdc4567e9d1775a2e8de886275d2083ddd205e5d703a489448bc45ba7bf33de4`,
`db-report.json` `0e58c19eb8a61cec278fda2df552f7db0c3a47c8d56cbc2d74c1b701b1732e57`,
`bilan.txt` `d2c012415124c83c60b96998962926af5fd25412ddca5df19a059c3ecd98414f`.
**Transport réel Ollama/MXC depuis le portable non éprouvé.**
Ce résultat ne vaut pas installation ni qualification G5.

## Complément natif nominatif des 39 tests de la mission cache — 2 janvier 2027, 04 h 36

Mission suspendue `a442f389-1359-4990-a8e8-bc0396a33943` : le registre
contenait 39 identifiants directs non vérifiés (33 framing_sources,
6 exigences), dont le test de concurrence, et 74 complémentaires
distincts. L'agrégat natif historique 100/100 ne conservait pas une preuve
nominative avant/après des 39. Le banc développeur séparé existant
`qualification/suite.py --mode sans --jobs 1 --tests <39 identifiants>`
a donc exécuté exactement ces 39, sans rejouer les 61 déjà verts ni
les 74 complémentaires. Aucun contrôle de mission n'a été exécuté hors
enceinte en substitution de son verdict.

Origine `80f887c3e4ba00c447d960f1c934f7bfb831a4d9`, seul overlay
`tests/test_framing_sources.py` exact candidat : 38 réussites, 1 échec
`test_concurrent_eviction_keeps_each_answer_complete_and_cache_bounded`
en phase call, KeyError `src/audit/framing_sources.py:76` (29,015 s).
Candidat `a44358273d8b2979b027d2f1864c3749e7234851` : 39/39 (22,625 s).
Les 39 états setup/call/teardown comparables, mêmes identifiants, seul
cet échec devient succès. Temps total copies comprises 54,266 s. SHA liste
`3e6f1932f0ee46027666f5a1a5e3c5be00314edce968080004db4241a6e4b568` ;
blob overlay `c273acb04de182cf5755430aa90c3ba2037f6b44`, SHA bytes Git
`4615cf289e088f0c7770e11b51fdd1e296f35e1e76424aa0a7d945fd90cf5f9d`,
SHA checkout commun `c7215b07d0157161f62ab39f98231b6752a071c2d0e4039ff59c0ff5303358c1`
(23802 octets CRLF). Deux copies jetables sans remote supprimées, aucun
profil/registre mission modifié. Preuves nominatives et journaux locaux
`.local/preuve-cache-39-a442f389/` (17 fichiers, 132394 octets),
`preuve.json` SHA256 `5a49f2b3794e366b315787b606ed3df30673ebb97331e7682201b4c9bf22d6e0`.
La seule alerte du scanner local était le SHA1 Git d'un blob fictif dans le
traceback, vérifié cryptographiquement, pas une clé.

**Le candidat n'est pas livré** : le contrôle avancé indépendant et les
preuves en enceinte restent non établis. La suite native ne remplace ni
les résultats de la mission ni les 74 vérifications complémentaires.

## Sélection pytest stepwise : preuve partielle et complément borné — 2 janvier 2027

Défaut reproduit sur `f047f5d` avec pytest 9.2.0 réel dans un dossier
fictif à trois tests : `--sw` s'arrête sur le deuxième (code 2,
1 échec, 1 réussite), puis, après résolution de ce défaut fictif,
reprend avec code 0, 2 réussites et **1 désélection** ; commande entière
3 réussites. Or `_whole_files` déclarait à tort un fichier complet
et `_uncovered` ne demandait pas son complément. Même défaut sur
`--stepwise`, `--sw-skip`, `--stepwise-skip` et reset+skip.

12 contrôles rouges puis verts ; 4 témoins positifs préservés (fichier
entier, reset seul, options usuelles). Les alias sont partagés dans
`check_scope.py`. Le rapprochement ne lève plus un critère fichier entier
sur cette reprise, mais conserve les preuves des tests individuels
réellement nommés/exécutés. Le complément ne change que pour une commande
stepwise simple reconnue par le parseur strict existant, sans copier ni
exécuter la sentinelle utilisée pour valider un argv sans chemin. La commande
originale, les contextes import/cache et les protections restent inchangés.
Le contrôle indépendant a reproduit 13 autres cas (sélections attachées,
configuration explicite, plugin, fichier d'arguments, terminaison `--`...),
puis vérifié que ces cas gardent leur ancien comportement : aucun test
explicitement exclu nouvellement relancé. Un autre contre-exemple de
configuration implicite imbriquée suivie est couvert : tout nouvel
élargissement stepwise y est désactivé, ainsi que si Git cote un chemin
et son identité est indéterminée. Les répertoires, chemins ambigus,
plus de trois fichiers ou configuration non reconnue préservent le
comportement historique ; pas d'affirmation de couverture générale des
options cachées ou de fichiers de configuration non suivis.

319 contrôles voisins (check_scope, telemetrie, decision) au premier patch,
59/59 contrôles du fichier ciblé dans le lot final. Preuve native partielle
corrigée sur dossier jetable `.local/preuve-stepwise-20270102.json`,
SHA256 `092ddedd17c7720d2733dce87f07eaefdafd88f9da7578db499433a4fb6a7da2`
(code après bornage argv, avant ajout du veto config imbriquée). Aucun
changement de `_replay_command`, de règle de preuve individuelle ou de
`src/security/` ; aucune comparaison de fichiers masquée.

Correction supervisée, pas mission autonome : les sources du moteur
et de la télémétrie dépassent le budget de sources entières de D66,
aucun cadrage incomplet n'a été forcé. Ce lot corrige un défaut concret
Q-G, ne qualifie pas G3 réel ni G5. Suite globale exacte à renouveler
au jalon final, le produit ayant changé depuis `ca0b7c8`.

## Attribution anticipative d’un contrôleur gratuit — 2 janvier 2027, 04 h 55

Blocage observé lors de la préparation de la correction du rapport des
coûts (0,004 € affiché 0,00 €). Diagnostic de sélection sans inférence,
à partir des offres réellement disponibles, des observations et refus
existants lus sans modification : politique gratuite stricte, cadrage
Ollama qwen2.5-coder:7b niveau 2 ; le choix naturel d'écriture niveau 1
était Ollama ficsit-agent:latest, alors que le seul contrôleur indépendant
niveau 2 possible après un autre auteur niveau 1 était Ollama. Après
l'auteur Ollama, aucune relecture indépendante de niveau 2 n'était
disponible. OpenCode proposait neuf SKU gratuits, dont DeepSeek V4.1
Flash Free ; aucun abonnement n'est nécessaire dans cette voie. Offres
ne signifient pas quota futur garanti. Claude Sonnet est écarté de cet
essai strict : crédits supplémentaires actuels non vérifiés.

Reproduction avec le vrai `AgentPool.select` et `review_level`, deux
adaptateurs gratuits fictifs + abonnement : choix auteur sans juge,
alternative gratuite même niveau qui laisse un juge distinct. Deux
contre-exemples rouges avant, 16/16 contrôles ciblés après correction.
209 tests voisins réussis (autonomie, coût et périmètre D66, contrôle
local borné ; première version du lot, puis 16/16 exacts après le dernier
garde AgentError). Relecture indépendante favorable.

Dans `_ask`, politique `exigence` et un seul lot simple testé, seule
une alternative normale, éligible et gratuite de niveau au moins égal,
peut être préférée si le choix initial ne laisse pas un contrôleur
distinct strict au niveau requis et que l'alternative en laisse un.
`review_level` est calculé sur le plan, tous les auteurs et leurs niveaux
réels ainsi que le choix prospectif, pas sur le niveau maximal annoncé.
Aucun affaiblissement du niveau ou de la politique de coût, aucune
réservation fictive : la revue ultérieure revalide tout. Un échec de
sonde spéculative ou aucune alternative adaptée laisse le choix normal.
Les autres politiques, lots multiples et `_spare` existant sont inchangés.
Réutilisation du sélecteur et de son cache normal, sans refresh forcé,
sans appel modèle ni quota abonnement. Un cache gratuit froid/périmé
peut naturellement relire les offres ou l'inventaire, non une inférence.

Rejeu du diagnostic réel en lecture seule après correction, mêmes offres
et historiques : écriture avant Ollama ficsit-agent:latest niveau 1,
après **OpenCode DeepSeek V4.1 Flash Free niveau 1** ; contrôle prospectif
**Ollama qwen2.5-coder:7b niveau 2**, indépendance par fournisseur, aucun
échec récent déclaré pour ces deux choix. Le cadrage reste Ollama niveau 2.
C'est la preuve du meilleur arbitrage dans ce contexte, pas encore une
mission livrée ; aucun appel de modèle, aucun changement de profil.

## Relais D66 entre révisions locales — 2 janvier 2027, 05 h 06

Cadrage réel `85035a3a-3134-41c6-b81e-85567765c832` sur `6ede8c9`,
profil de développement, gratuit obligatoire, demande de correction
rapport (coût positif sous un centime non arrondi à zéro, format usuel,
zéro et part inconnue distincte). 62,88 s, 4 appels Ollama
qwen2.5-coder:7b niveau 2, 3 rejetés et 1 checkpoint partiel, sorties
55/55/61/58 tokens, 0 € mesuré et aucune part inconnue, aucun abonnement.
Les sources exactes `HEAD:src/coordinator/rapport.py` et
`HEAD:tests/test_rapport.py` avaient été collectées et divisées dans les
lots 1–3 ; les réponses de 149 caractères ont été rejetées pour
`non_substantive_chunk_notes` (pas une absence de source ni un JSON
invalide). Le quatrième lot inventaire ne contenait pas de preuve utile.
Résultat : aucun lot, aucune étape, aucune référence exacte exploitable.
Aucun lancement de développement, aucune mutation du dépôt.

Deux défauts reproduits sans inférence par vrai `reflection.reflect`,
AgentPool/Ollama.variants et analyse des lots, avec inventaires simulés :
(1) le relais excluait le fournisseur Ollama entier même si une autre
révision locale connue de niveau 2 était éligible ; (2) le relais pouvait
refuser la demande entière par manque de contexte alors que les seuls
lots rejetés pouvaient tenir individuellement. Deux contre-exemples rouges.

Relais inter-fournisseur existant prioritaire et inchangé. Seulement
après rejet sémantique, politique stricte gratuite, Ollama réellement
disponible et aucun autre fournisseur admissible au niveau courant :
une seule autre révision locale de digest SHA256 connu distinct, inventaire
vérifié, alias/revision initiale exclus, niveau courant effectif.
Un changement/retrait de modèle, un budget inconnu, une construction ou
pré-vérification de contexte impossible ne lance pas cette alternative.
Si la demande entière tient, une seule tentative ; si elle a été envoyée
et rejetée, pas de nouveau rejeu en lots. Si elle ne tient pas avant appel,
seuls les lots sémantiquement rejetés sont relus ; notes valides et sources
exactes conservées, arrêt au premier nouvel échec, budget/cap MAX_CHUNKS
inchangés, synthèse bornée par le même modèle alternatif seulement si
elle tient. Aucun autre modèle essayé, aucun plan fabriqué si insuffisant.
Indépendance de la revue ultérieure, protections et règles de coût
inchangées. Ce digest est un inventaire observé, pas une garantie qu'un
tag ne pourra jamais changer pendant une génération.

22/22 contrôles ciblés finaux, 257/257 passages voisins D66 (51,28 s sur le
lot avant dernier garde de construction de contexte), 14/14 D66 directement
concernés sur source finale. Relecture indépendante favorable. Aucun appel
IA pour cette correction. Le cadrage partiel `85035a3a` est conservé tel
quel : une reprise identique aurait répété des échecs. Une nouvelle
révision justifie une tentative distincte si les ressources gratuites
restent disponibles. Pas de preuve de compétence réelle du second
modèle avant cette tentative, pas de qualification opérationnelle annoncée.

## Consigne exacte par lot D66 — 2 janvier 2027, 05 h 15

Nouveau cadrage réel distinct `9fbdca8f-2782-4cc3-bbb1-3e1e0d089ecb`
sur `c833020` : 71,30 s, 5 appels gratuits (4 rejetés). Ledger 30–33 :
Ollama qwen2.5-coder:7b niveau 2, trois refus et un inventaire ; ledger
34 : **relais réel qwen3.5:9b niveau 2**, 14,58 s, 3266 tokens lus,
68 tokens sortie, premier lot non substantiel rejeté. Arrêt borné
observé, 0 € mesuré et aucune part inconnue, aucun abonnement. Le relais
est donc éprouvé réellement, mais les notes ne sont toujours pas
exploitables. Aucun lot/plan/étape ni lancement ; cadrage initial intact.

Analyse causale circonscrite : le code envoyait la liste globale des IDs
nommés (S1, S2) à chaque lot, demandait une note pour chacun, tandis que
le schéma dynamique et les consignes limitaient les citations aux IDs
présents dans ce lot. En outre, la règle permettait toutes notes vides,
même pour une source de code explicitement demandée. Capture pure de la
vraie construction de prompt sur deux sources et cinq lots : quatre
contradictions, exactement 4/5. Les métadonnées des cadrages réels
(noms et lots des sources non analysées) permettent d'inférer cette
contradiction, pas de reconstituer un prompt ou JSON brut non conservé.
Aucun indice de dépassement syntaxique ou de plafond de sortie du client ;
le comportement du serveur et la compétence du modèle ne sont pas prouvés.

Correction : première extraction et relais demandent uniquement
`named_ids ∩ chunk_evidence.keys()`, avec note factuelle et citation
pour chaque ID nommé visible ou mention de source manquante. Les lots
non nommés peuvent être vides. Schéma, validation sémantique,
références, synthèse, découpage et budget conservés. Version de
checkpoint v2 pour les lots nommés seulement, sans réutiliser une note
v1 issue de la consigne contradictoire ; notes v2 valides préservées
et seuls manquants relus lors d'une reprise. Checkpoint ordinaire v1
inchangé. Mesure pure : cinq consignes initiales raccourcies de 139 à
143 caractères (environ 46–48 tokens estimés), trois de relais de
14 à 18 caractères, cinq lots inchangés.

Un test rouge (4 contradictions) puis six réussites dédiées ;
174/174 contrôles voisins natifs en 27,70 s. Faux répondant qui ne donne
une note que si la consigne est cohérente : plan exact simple niveau 1
et références exactes obtenus ; notes vides et références étrangères
restent refusées. Contrôle indépendant favorable. Aucun appel de modèle
pour ce lot. Une tentative réelle distincte sur la révision corrigée
est justifiée par ce défaut de consigne, sans garantir le résultat.

## Dernier cadrage réel rapport et limite des modèles locaux — 2 janvier 2027, 05 h 19

Tentative distincte `90243c44-d968-4db0-9a40-17b44f1c9e8b` sur
`8214db5349e2e04769c4c947f29260762fb4d989` : 72,19 s, cinq appels
(ledger 35–39), niveau 2 strict gratuit. Qwen2.5-coder:7b : trois notes
rejetées (62 tokens de sortie chacune) et un inventaire accepté (66).
Relais réel Qwen3.5:9b : premier lot rejeté, 18,84 s, 226 tokens de sortie.
4 rejets, 0 € mesuré et aucune part inconnue, aucun abonnement appelé.
La consigne corrigée a réellement été appliquée : 11 357 / 12 523 /
10 966 caractères pour trois prompts (-143 chacun), relais 11 357 au
lieu de 11 375 (-18). Les références exactes à la révision restent non
analysées : inventaire et informations IA seulement, plan/lots/étapes
vides, arrêt avant confirmation. Ni lancement, ni modification du
produit rapport, ni intégration.

Bilan des trois cadrages rapport : 14 appels, 11 rejetés, 206,37 s,
0 € rapporté. La sélection et le relais fonctionnent, la compétence
sémantique nécessaire n'est pas établie. Pas de nouvelle tentative
identique, de réduction du niveau ni de promotion artificielle des
observations gratuites : le score de lecture courant ne constitue pas
une preuve indépendante de compétence du modèle pour ce cadrage.
Le défaut d'affichage du montant sous-centime reste ouvert. Reprendre
avec un modèle de niveau 2 réellement autorisé et capable, sans frais
supplémentaires ; priorité au contrôle avancé indépendant du candidat
`b680805a`, avec consentement MXC et coût actuel vérifiés.

## Jalon global final Win11 natif — 2 janvier 2027, 06 h 00

Révision exacte `8214db5349e2e04769c4c947f29260762fb4d989`,
`developpement`, dépôt propre avant/après. Windows 11, Python 3.12.10,
pytest 9.2.0, Qt offscreen. Commande `python -m pytest -q
--import-mode=importlib --junitxml <rapport local> tests executor/tests
qualification` (natif séquentiel, pas tout en enceinte). Départ
05:18:56.159, fin 06:00:05.212, 2469,054 s total, pytest 2467,71 s.
**Code 0 : 3 390 réussites, 0 échec/erreur, 4 exclusions, 1 avertissement
xunit2/record_property inchangé et 9 sous-tests réussis**. 3 394 cas
XML distincts, 3 403 avec sous-tests. Rapport local
`.local/recette-globale-8214db5349e2e04769c4c947f29260762fb4d989/`,
JUnit SHA256 `915c9d6da44ab948c1d9e6b95817518f366f22523f8b6add18e0af299d34e943`.

Comparaison individuelle avec `ca0b7c8` : 3 309 IDs communs, **aucun
verdict modifié** ; seul l'ancien test
`test_personal_complement_preserves_real_command_and_named_proofs`
est désormais paramétré en deux cas verts (False conserve le cas
original, True couvre stepwise). 85 nouveaux IDs tous verts : 41
check_scope, 16 free_review_choice, 22 local_semantic_relay, 6
named_chunk_prompt, soit +84 nets sans suppression du cas initial.
Quatre exclusions Windows exactement identiques (trois tests de liens
documentaires/rotation et un test de liens exécutables/ancêtres),
jonctions contrôlées par les tests correspondants. Aucune nouvelle
exception. Cette suite prouve la stabilité technique native, pas les
preuves individuelles encore non vérifiées sous enceinte ni G5.

## Portable final exact 8214db5 — 2 janvier 2027, 06 h 04

Archive Git de la même révision, SHA256
`3d2b9803a965a20ec7cc0d5f9b1826969e96a76eaba7884ff4380d03ac87b375`,
PyInstaller 6.22.3, fabrication 44,928 s ; 251 fichiers, 123 204 564
octets. EXE SHA256
`38d5a073ab7c28f231e297ad3ba8b18449fb20c6bf46cba10caa2dbf54d9554c`,
pont `b4db995b4d1fb9f353828c3a55144d3060c8a0750d6f37156c8a7a335317bf7e`,
MXC `99d697f3a29b16432ed6e53b339302acb554cf7750526a9815416e4311bc1bb5`.

Windows 11 build 26300 : fenêtre native cachée vérifiée, PID exact,
tableau de bord 3,094 s, fermeture WM_CLOSE 0,096 s, code 0. Journal
démarrage/page/arrêt uniquement ; trois bases SQLite intégrité OK,
0 run/mission/cadrage, projet et brouillon fictifs intacts, cinq IA
désactivées, MXC inactif, aucune vérification ni enceinte. Preuves
locales `.local/preuve-portable-8214db5/` (ignorées Git) :
`build-report.json` SHA256
`13e0af904b7e6d67d5d9919e8610a521e45a3576b24cef05696f6efb7f117b07`,
`smoke-report.json`
`caca20074823d833470261d35df1ebafb159cd93ece5aac84d23c541f55985dd`,
`db-report.json`
`0e58c19eb8a61cec278fda2df552f7db0c3a47c8d56cbc2d74c1b701b1732e57`,
`journal.jsonl`
`6df07760bc9f1b9cb74586207a4ae91de960c85dbdb8bf8f6c2d52019b765916`.
Archive/temp/EXE supprimés après contrôle d'identité ; pas
d'installation, pas d'appel Ollama/MXC/IA ni CUA, pas de profil réel
modifié. Transport Ollama/MXC empaqueté encore non éprouvé. Pas de
qualification opérationnelle complète ni promotion de main.

## Premier contrôle avancé réellement indépendant — 2 janvier 2027, 09 h 36

Après accord explicite de Guillaume, protection MXC activée sur le profil
de développement par le service normal, puis réouverture et contrôle
d'intégrité du moteur ; prévol Codex sandbox réel et fermeture des modules
personnels réussis, aucun appel de modèle au prévol. Quota officiel reçu :
0 % utilisé sur 5 h, 4 % semaine, crédits hasCredits=false, unlimited=false,
ordinaryUsageAllowed=true, limite non atteinte.

Sur mission `b680805a-c0b3-4ea9-9d2b-9499686e71db`, candidat exact
`755257af3ae2811e7ff481f3d1261df5ae1dc04c` intact, contrôleur Codex seul
(développeur Sonnet distinct), niveau 3 effectif, modèle exact non communiqué,
réflexion élevée. Contrôle normal du moteur limité à l'agent autorisé, par
accord explicite et vérification de coût actualisée, sans relancer le
développement ni déclencher la correction. Appel réel id19, étape38
terminée, 76,812 s, 176 507 tokens entrée et 2 591 sortie, résultat ok,
coût enregistré **0,00 €**. Quota après 2 % sur 5 h, 4 % semaine, crédits
toujours absents.

**Avis favorable indépendant, 3/3 critères atteints**, 17 tests ciblés
réussis (preuve avant/après déjà consignée). Réserve mineure signalée par
Codex : différence entre équivalence de casse regex et casefold. Supervision
a reproduit directement sur le candidat exact, sans modification : CSV
`q;prix;Prix;PRİX / 2;5;50;500`, demande `q * PRIX` donne
`{'q * PRİX': '1000'}` au lieu du résultat ambigu vide ; sans dernière colonne
le résultat est vide. Montant erroné confirmé, à corriger plutôt qu'intégrer
tel quel. Aucune correction, intégration ni publication du candidat ; rapport
provisoire actualisé, contrôle réel sauvegardé, ancienne attente Codex levée.
Candidat toujours suspendu. Cette preuve couvre le contrôle avancé indépendant
G1.7 sur une révision réelle, pas son déclenchement automatique ni une chaîne
complète G1/G3/G5. Préserver Codex comme contrôleur distinct lors de la
correction, sous vérification de coût actuelle.

## Ecriture locale multi-fichiers : limite trouvee en recette FICSIT, 2 janvier 2027

Mission `8cc6ffaa-f544-4b93-bda1-2eded98f9ceb` sur extrait autorise sans captures privees, base AI Coordinator `555e378`. Quatre variantes locales refusees : trois pour contexte essentiel trop long ; Qwen3.5:9b a rendu un patch syntaxiquement invalide (transaction refusee). Codex a repris, mais la supervision a arrete la mission avant modification pour conserver son controle independant. Aucun resultat fonctionnel FICSIT acquis sur cette tentative. Les ecritures locales de plusieurs fichiers recevaient uniquement les noms de cibles sans ancres de code exactes. Correctif cible : petites ancres des seuls fichiers Python existants et prevus, budget total conserve, exclusions de chemins et de donnees sensibles, refus plutot que troncature du contrat. 40 tests cibles reussis (0,61 s) sur copie de patch ; rejeu exact du perimetre FICSIT, 1 037 caracteres d'ancres (dont les vrais corps de `_tourne` et `_cap`) sans appel IA, sans lecture des captures. Correctif technique demontre, nouvelle recette operationnelle a poursuivre ; ni qualification G5 ni preuve en jeu. Aucune suite globale.

## Compilation ciblee et cycle de correction, recette reelle FICSIT (2 janvier, 14 h)

Sur l'extrait isole sans captures, Claude Sonnet puis Opus ont realise le noyau vertical et les corrections ; Codex niveau 3 independant les a effectivement controles. Mission `e9d6d5fc` puis reprise supervisee `0b44e803` (interruption de la limite de duree de la recette, reprise du travail exact, sans le refaire) : 39 nouveaux tests et 13 du planificateur reussis, 2/3 criteres, 0 euro mesure. Aucune livraison forcee, aucun resultat en jeu. Deux derniers contre-exemples numeriques hors usage ordinaire reproduits sur `8a7a76c` et corriges par supervision sur `c09ff76` (quatre rejets et deux cas ordinaires verifiés, nouveau controle independant requis). Rien n'a ete integre au projet original.

La recette a revele que le choix approuve « compilation uniquement des fichiers concernes » et une commande ciblee deja lancee coexistaient avec le compileall catalogue du depot entier. Correctif AI Coordinator : baseline des seuls fichiers Python prevus et presents, resultat borne au diff Git reel, reutilisation uniquement d'une commande equivalente et attestee, aucun repli global, garde du cache MXC et du controle leger par preuve exacte. Une intention explicite de compilation integrale non assortie d'une commande personnelle approuvee est signalee et suspendue plutot que reduite en silence ; les commandes personnelles explicites restent intactes. 23 controles cibles et 1 controle du dernier ajustement reussis sur archive isolee, sans suite complete ni appel IA. La qualification de l'objectif multi-missions et G5 reste ouverte.


## Usage véritable sur les projets de Guillaume, le 2 janvier après-midi

Mission de reprise `857d34ba` : candidat exact `f8079217`, 48 nouveaux tests synthétiques et 13 du planificateur réussis, compilation des deux fichiers uniquement, 3/3 critères atteints par Codex niveau 3, auteur/corrections Claude et supervision tracés, coût mesuré nul. Livraison sur branche de l'extrait isolé. Quatre remarques mineures hors usage ordinaire subsistent ; aucun défaut verrouillant ni réserve à accepter selon le moteur. Cependant la preuve automatique d'auteur dérivée de l'adoption est volontairement non établie ; aucune intégration ni suite automatique forcée, G5 reste non qualifié.

Raccourci Bureau inspecté : il ouvrait encore l'installation RC10 datée du 1er janvier. Version source du dépôt ouverte réellement dans une seconde fenêtre via le lanceur corrigé `bc101e8`. Sauvegarde SQLite cohérente des 3 bases et copie des 8 projets (intégrité OK), historique initial préservé, aucune publication ni reprise automatique d'origine copiée, aucun remplacement de l'installation. Aperçu séparé, révision visible, reprises automatiques désactivées. Captures Projet/Structure/Missions 960×640 sur données copiées : 5 axes visibles après correction, priorité et formulaire simultanés. Exigence de Guillaume : juger désormais la clarté d'usage et non les seuls tests ou déplacements de blocs.

## Temps d'ouverture du vrai projet : calcul documentaire repetitif, 2 janvier 2027

Observation native : lecture `MainWindow._reread.work` 10,5–10,8 s sur apercu distinct. Mesure instrumentee du vrai projet sur copie SQLite, HEAD df5896d, reseau interdit : lecture complete 14,333 s, dont Structure 11,949 s ; inventaire exigeances 11,516 s, 866 appels enonces et 953 654 recherches regex. Pas un appel IA ni une attente distante. Memoire locale bornee aux calculs purs repetes dans une seule lecture (aucun cache persistant, cles contenu et options exactes, 8192 entrees max par cache, longs textes non conserves). Lecture instrumentee apres 8,160 s (-43,1 %, inclut temps de capture de l'oracle), Structure 5,077 s (-57,5 %), inventaire 4,488 s (-61 %). Oracle exact ancien moteur sur le meme corpus 1 047 entrees en memoire : inventaire entier, couverture et structure identiques hors callbacks/timing non semantiques ; 2 628 enonces actuels, 905 historiques, 855 manifestes, 15 contradictions, 0 sources manquantes ; 24 missions, 396 fichiers, 7 racines, 3 reperes. 8 controles cibles reussis. Aucun reseau, IA, mission ou suite globale. Il reste du temps de lecture locale a optimiser si l'usage le justifie ; aucune preuve supprimee.
