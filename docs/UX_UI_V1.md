# Référentiel maître UX/UI — AI Coordinator

**Consolidation du 29 décembre 2026** — spécification de référence pour les écrans, leur identité, leurs états, leurs interactions et leur validation. Réunit les décisions du 23 au 29 décembre et les références antérieures V0.3 ; les 12 maquettes originales sont conservées sans modification. Ce document remplace les prescriptions visuelles dispersées de FONDEMENTS_IHM et UX_CADRAGE_V1_0_1 : leurs chemins et ancres restent accessibles. Aucune refonte ni nouveau moteur ; ne pas assimiler cette consolidation à une validation de la version actuelle.

**Autorité et priorité :** décision utilisateur récente explicitement applicable > référence validée antérieure > convention technique actuelle du thème. Les dessins illustrent composition et identité, jamais les chiffres, exemples de projets, états ou marques fictifs. Toute modification substantielle de l'identité, navigation ou autorisations exige un arbitrage ; une harmonisation réversible dans la cible est autonome. Les règles métier restent dans [PILOTAGE_INTELLIGENT](PILOTAGE_INTELLIGENT.md), [METHODE](METHODE.md), [COORDINATION](COORDINATION.md), [PROTOCOLE_CADRAGE](PROTOCOLE_CADRAGE.md) et [CONTRAT_DE_CONFIANCE](CONTRAT_DE_CONFIANCE.md). La [feuille de route](ROADMAP.md) porte les priorités, [PLAN_COORDINATION](PLAN_COORDINATION.md) les lots et [VALIDATION_V1](VALIDATION_V1.md) les preuves datées. Ne pas recopier ces règles ou preuves dans de nouveaux documents, ni prendre les anciens états pour des consignes actuelles.

**Navigation dans ce référentiel :** [principes](#1-intention) · [écrans et maquettes](#3-maquettes-de-référence-schémas-desktop-non-données-réelles) · [design system](#5-design-commun) · [contrats UX1–UX10](#contrats-permanents) · [cadrage](#cadrage--demande-réflexion-accord-mission) · [aide cyan](#aide-pédagogique-cyan) · [paramètres](#page-paramètres) · [contrôle](#qualification-uxui--matrice-et-preuves).

## 1. Intention
Poste de pilotage intuitif pour non-technicien. Comprendre immédiatement le projet actif, sa composition, son état, les actions possibles et qui travaille. Densité maîtrisée : montrer les informations nécessaires au contexte, détails à la demande. Pas de doublons, compteurs décoratifs, jargon, cartes vides, badges inutiles ni panneaux techniques permanents. Ne pas cacher une décision, un blocage ou une limite importante.

## 2. Navigation permanente
Barre latérale graphite : Projet, Structure, Missions ; séparation ; Agents IA, Outils ; séparation ; Paramètres. « Outils » remplace « Catalogue » dans les libellés utilisateur (pas de renommage technique nécessaire). Projet actif commun aux trois espaces, changement explicite, aucune mission déplacée vers un autre projet. Agents IA = qui travaille ; Outils = avec quoi. Paramètres = configuration. Supprimer les libellés ambigus, notamment « découverte seule » si obsolète ; si restriction réelle, expliquer son effet et l'action possible.

## 3. Maquettes de référence (schémas desktop, non données réelles)
Les cinq références initiales et les sept références rc6 (six écrans + une palette) ont été relues visuellement. Le noir autour des images est hors application ; garder le graphite. Les précisions rc6 affinent les originales sans les remplacer. Les captures d'application sont des preuves historiques distinctes.

| Référence originale | Composition et règle à préserver |
|---|---|
| [01 Projet](design/reference/01_espace_projet.webp) | Sélecteur en haut, demande en encadré, huit cartes en grille, aperçu de mission en bas selon contexte. |
| [02 Structure](design/reference/02_structure_projet.webp) | Hiérarchie dépliable, états visibles, détail de l'élément et liens de preuve ; pourcentages illustratifs, pas de global si incomplet. |
| [03 Missions](design/reference/03_pilotage_missions.webp) | Compteurs utiles, carte de mission, étapes et agents, commandes en bas, activité récente. |
| [04 Ajout](design/reference/04_ajout_projet.webp) | Deux choix explicites et distincts, description de l'effet, bouton correspondant. |
| [05 Navigation](design/reference/05_navigation.webp) | Groupes Espace de travail / Ressources / Paramètres ; « Outils » prévaut sur « Catalogue ». |
| [rc6-01 Sélecteur](design/reference/rc6/01_selecteur_projet.png) | Actif encadré en bleu, liste et sélection pleine cochée ; aucun changement de projet implicite. |
| [rc6-02 Contrôle](design/reference/rc6/02_controle_mission.png) | Trois chiffres si pertinents, indépendance explicite, constats avec icônes, détails repliés. « 0 blocage » vert si confirmé ; orange de la maquette remplacé par jaune. |
| [rc6-03 Rapport](design/reference/rc6/03_rapport_final.png) | Synthèse, vigilance, chiffres utiles, sections modifications/tests/agents/traçabilité repliables, rapport Markdown accessible. |
| [rc6-04 Fondations](design/reference/rc6/04_fondations_proposees.png) | Catégories dépliables, une fiche par élément et lien vers source réelle ; couverture incomplète visible. |
| [rc6-05 Agents](design/reference/rc6/05_agents_ia.png) | Jauges de quota, renouvellement, état, type de ressource et observations ; D66 privilégie tableau compact avec détails. |
| [rc6-06 Outils](design/reference/rc6/06_outils.png) | Pertinence séparée de disponibilité et autorisation, sélection, recommandation contextualisée, outils non nécessaires et diagnostic repliés. |
| [rc6-07 Palette](design/reference/rc6/07_reference_chromatique.png) | Rôle sémantique unique par teinte ; appliquer le mapping de décembre 27, non les légendes obsolètes. |

Voir les [captures historiques et leurs limites](design/captures/README.md). La capture [13 cadrage](design/captures/13_cadrage.png) complète les références ; les captures [14 Structure](design/captures/14_structure_etats_texture.png) et [15 texture](design/captures/15_texture_graphite_detail.png) documentent le lot texture, pas une conformité visuelle générale (14 présente des glyphes manquants et des contrôles blancs hors thème lors du rendu offscreen).

### Projet — comprendre et agir
Voir [contrat Projet](#projet-et-gestion-des-projets) et maquette 01.

### Structure — composition et avancement
Voir [contrat Structure](#structure-et-fondations) et maquettes 02/rc6-04.

### Missions — exécution et interventions
Voir [contrat Missions](#missions-contrôle-qualité-et-rapports) et maquettes 03/rc6-02/rc6-03.

## 4. Ajouter un projet
Voir [contrat Projet et gestion des projets](#projet-et-gestion-des-projets), maquette 04 et captures d'import/création.

## 5. Design commun
Voir [design system : rôles, composants et interactions](#design-system--rôles-composants-et-interactions), palette rc6-07 et conventions exécutables du thème.

## 6. Exécution et clôture
Voir [qualification UX/UI](#qualification-uxui--matrice-et-preuves). Les critères fonctionnels, sécurité et autorisations restent inchangés.

## 7. Réalisation du 23 décembre 2026 (1.0.0)
Interface validée en l'état par l'utilisateur.

Captures des écrans finalisés : [design/captures/](design/captures/README.md).

Écarts assumés avec les maquettes :

| Maquette | Application | Raison |
|---|---|---|
| Cartes sur deux colonnes | Deux à quatre selon la largeur | Fenêtre Windows large |
| Arbre seul | Détail de l'élément choisi à droite | Détail sans allonger l'arbre |
| Pourcentage par phase | État en toutes lettres ; barre pour les étapes de la feuille de route | Aucune mesure fiable par phase |
| Commandes en fin de page | Toujours visibles en bas de Missions | Suspendre ou arrêter sans défiler |
| Contenu illustratif | Dossier, prochain point, avancement prouvé et version analysée | Informations réelles exigées en section 3 |

Cadrage : une synthèse courte, les décisions attendues, puis le raisonnement, les critères, les hypothèses et les sources en sections dépliables. Aucun champ n'est retiré.

Indicateur d'activité commun (`widgets/pulse.py`) : un arc qui tourne tant qu'une exécution réelle est constatée, dans Missions, Projet, Demande, Agents IA, Outils, Vérifications et Nettoyage. Il s'arrête en cas de suspension, de blocage, de silence de plus de 3 minutes ou de fin, et quand l'écran n'est pas visible. Aucun autre signe animé.

Projet : l'ordre suit la situation (mission ou blocage, projet nouveau, calme) avec les mêmes composants. « Description du projet » et « Fondations du projet » sont repliées ; les fondations ne montrent que des éléments trouvés, et un manque seulement s'il compte pour ce projet.

Structure : « Repris de vos documents » et « Validé par vous » ne se confondent jamais. Une rubrique remplie est « Renseignée », jamais réalisée. L'avancement précise s'il est déclaré par les documents ou vérifié par une mission. Feuille de route renvoie à Développement, seule liste des chantiers.

Missions : après livraison, une phrase dit si le rapport est fiable ; le détail se déplie.

## Contrats permanents

| ID | Exigence | Critère de contrôle |
|---|---|---|
| UX1 Simplicité | Absorber la complexité technique ; langage courant, parcours direct, détails à la demande ; aucune distribution manuelle des missions ni rédaction de prompts imposée. | Un non-technicien réalise une demande représentative sans aide technique ; mesurer actions et temps humain. |
| UX2 Anticipation | Déduire la prochaine action utile des états et preuves, préparer sans exécuter hors autorisation ; exploiter les attentes pour les travaux indépendants autorisés. | Actions pertinentes dans les états vide, actif, bloqué, suspendu, à tester et terminé ; aucune action non autorisée. |
| UX3 Contextualisation | Projet actif, élément sélectionné, droits et état déterminent informations et actions ; réutiliser les parcours propriétaires ; aucune action impossible ou redondante. | Changement de projet sans contamination, actions valides pour chaque état, contexte transmis au cadrage. |
| UX4 Liberté | Demande et réponse libres toujours accessibles ; choix contextualisés et recommandation motivée, explication sans validation ; conserver brouillons et décisions encore valides. | Réponse libre, alternative, révision, annulation et confirmation obsolète testées ; aucune acceptation implicite. |
| UX5 Hiérarchie | Résumé utile, action principale et blocages visibles ; détails techniques repliables sans perte d'information. Ne pas masquer risque, décision ou preuve manquante. | Revue de chaque écran : comprendre état, prochaine action et obstacle sans ouvrir les journaux. |
| UX6 Cohérence | Réutiliser composants, styles, tokens, libellés, mapping d'états et services ; une même action a le même comportement. | Comparaison inter-écrans, aucune divergence d'état ni source métier dupliquée. |
| UX7 Qualité visuelle | Identité graphite, Segoe UI, pictogrammes linéaires, bordures fines, espacements multiples de 8 px selon UX_UI_V1 ; alignements, tailles, proportions et densité cohérents. Références validées prioritaires ; texture initiale à restaurer seulement si retrouvée. | Captures Windows comparées aux références, taille normale/réduite et mise à l'échelle ; aucun chevauchement ni texte inaccessible. |
| UX8 Transparence | Afficher agent/modèle réellement actif, étape, preuve, limites ; coût si un service est facturé à l'usage (inconnu s'il n'est pas mesurable), ETA en fourchette si elle est fiable ; distinguer état, priorité, progression et validation. | Scénarios simulés et réels identifiés ; aucun indicateur fictif, aucune réussite sans preuve. |
| UX9 Fluidité | Éviter appels, confirmations et tests redondants sans sacrifier sécurité ; conserver saisie et sélection lors des actualisations ; état d'attente et annulation visibles. | Mesurer temps humain, latence et nombre d'interactions sur parcours comparables ; aucune double soumission. |
| UX10 Robustesse | États vide, chargement, erreur, indisponibilité, reprise et données partielles explicites ; clavier, focus, contraste, texte associé aux couleurs, redimensionnement et défilement maîtrisés. | Tests des états et transitions, essais Windows souris/clavier, fermeture/reprise et non-régression. |

Les contrats s'appliquent aux écrans actuels, à toute évolution et aux expériences prospectives autorisées. Le rendu et les états sont alimentés par les mêmes services, jamais par un deuxième moteur ou une copie du référentiel.

## Design system : rôles, composants et interactions

Les valeurs ci-dessous sont relevées dans [theme.py](../src/ai_coordinator_gui/theme.py) sur la base de l'audit, et donnent une référence d'implémentation, non une nouvelle décision utilisateur sur chaque pixel. Ne pas multiplier les définitions : le thème et ses composants restent la source exécutable. Harmoniser les écarts locaux uniquement sur preuve, en respectant les maquettes. La V0.3 mentionnait Manrope ; Segoe UI est la référence V1, aucune police nouvelle ni téléchargement requis.

| Groupe | Tokens du thème existant |
|---|---|
| Surfaces | canvas/window/sidebar #191C21 ; surface #242932 ; élevée #2B313C ; saisie #20242C ; sélection #354B65 |
| Filets / bordures | #363D49 / #434B58 ; bordure #3A414E, discrète #2E343E, forte #4C5563 ; piste #434956 |
| Texte / icônes | principal #F1F3F5, secondaire #C8CED6, discret #A1AAB8, actif #DCE8F7, icône #AFC3DE |
| Action | accent et focus #8DB5E5, primaire #43648B, survol #50749F, pressé #789FCE (accent), doux #2C3A4C, texte primaire sur bouton #F0F8FF |

| Sens commun | Texte / fond / cadre | Application |
|---|---|---|
| Gris neutre | #AEB6C2 / #2B313C / #434B58 | À venir, non nécessaire, inconnu, refus, attente/reprise autonome sans action ; pas de vert sur une information seulement déclarée. |
| Bleu activité | #8DB5E5 / #2C3A4C / #4A6585 | Travail effectivement en cours ; l'accent bleu sert aussi à sélectionner ou agir, sans signifier automatiquement une activité. |
| Vert réussite | #78C6A0 / #20322B / #3A5C4B | Réussite établie, contrôle conforme, décision résolue, zéro blocage confirmé. |
| Jaune vigilance | #D9AC63 / #332C20 / #5C4C2E | Risque ou réserve, vérification à faire, décision attendue, correction non bloquante. « Ambre » est le même jaune, pas une sixième couleur orange. |
| Rouge blocage | #E47878 / #35232A / #663D45 | Erreur/échec avéré de l'objet contrôlé ou blocage réel ; ne pas colorer tout le projet si une partie indépendante avance. |
| Cyan pédagogique | teinte douce à harmoniser et à valider | Aide seulement, jamais un statut, une action ou un risque. Ne pas inventer d'hexadécimal validé. |

Gris de texte secondaire et gris d'état ont des rôles différents. Couleurs associées à texte et icône accessibles ; sélectionner selon gravité et responsabilité, pas par seul nom du statut. Pas d'orange ou gris violet comme état additionnel. Une synthèse avec défaut et réussite ne devient pas automatiquement verte. Réutiliser `theme.presentation`, `sens_situation`, `etat_etape` ; le mapping métier précis demeure dans [PILOTAGE_INTELLIGENT §3](PILOTAGE_INTELLIGENT.md#3-états-preuves-et-progression).

| Composant | Contrat visuel et comportement |
|---|---|
| Fenêtre/header/sidebar | Logo et nom à gauche, version réelle à droite ; filets, sélection pleine, groupes stables ; fil Projet / Demande avec retour, projet actif unique. Pas de navigation ajoutée sans besoin. |
| Typographie | Segoe UI ; dans QSS courant, titre de page/hero 20px 600, section 15px 600, marque 17px 600, titre carte 14px 600, chiffre 24px 600, corps 13px, détail 12px. Monospace réservé aux commandes/preuves. Tailles logiques, pas de coordonnées absolues, ajuster via thème si DPI l'exige. |
| Marges et densité | Multiples de 8px pour l'organisation des blocs, micro-espacements internes existants admis ; cartes 10px, boutons 8px selon QSS actuel, filets fins. Éviter les conteneurs imbriqués décoratifs, préserver alignements et respiration. |
| Boutons | Une action principale pleine par contexte, secondaires à bord fin ou lien discret, danger réservé à action risquée ; survol/pressé/focus/désactivé distincts. Un bouton désactivé explique l'obstacle utile. Le choix n'exécute pas la mission. |
| Entrées et sélection | Champs graphite, bordure fine et focus visible ; texte éditable et brouillon conservé ; choix contextualisés sélectionnés visiblement avec coche et texte, retour à la ligne si nécessaire, pas de troncature. Pas de double soumission. |
| Cartes et listes | `widgets/action_card.py`, `widgets/sidebar.py`, lignes et fiches partagées ; picto cohérent, titre court et effet utile. Liste maîtresse/détail à droite si place, sans perte en largeur réduite. |
| Synthèse, chiffres et constat | Réutiliser `widgets/facts.py` : Synthese, chiffres, fiche, constat, jauge, poser_etat, pastille ; bordure fine et bord gauche teinté pour l'important. Pas de badge décoratif, pas d'indicateur inventé, pas de commande brute en synthèse. |
| Dépliables | `widgets/disclosure_row.py`, `collapsible_panel.py` ; libellé et nombre utile, état replié par défaut (sauf vraie gravité), contenu complet accessible et focus clavier stable. |
| Progression et activité | Barre fine uniquement pour une mesure explicable ; indicateur partagé `widgets/pulse.py` uniquement en activité attestée, stop si suspension, blocage, silence >3 min, fin ou écran invisible. Temps écoulé réel ; ETA en fourchette seulement si justifiée. |
| Dialogues | Accord ciblé, objet et effet lisibles, risques/réserves visibles, réponse par défaut Non pour actions sensibles ; une seule confirmation effective, pas de message final répétitif. Conserver les protections et l'annulation. |
| Texture et icônes | `widgets/graphite_canvas.py`, `widgets/icons.py` et assets existants. Micro-grain graphite mat, halo minéral et voiles organiques restaurés depuis 1bde5aa selon le lot T ; vérifier sur Windows avant retouche, pas de texture inventée ni fond noir. Identité rc15 validée : logo complet à partir de 256 px, symbole seul en dessous, symbole renforcé jusqu'à 48 px ; même identité pour en-tête, programme, fenêtre, barre des tâches, raccourcis et installateur. Ne pas reprendre l'ancien symbole de marque des maquettes V1 ; contrôler les petites tailles et le cache Windows, sans régénération implicite. Source : [décision logo rc15](VALIDATION_V1.md#rc15-sécurité-et-logo-26-décembre-2026), [PACKAGING_V1](PACKAGING_V1.md). |

## Cadrage — Demande, Réflexion, Accord, Mission

### Composition validée
```text
 Coordinateur · [agent réel]                     Décision requise
 ───────────────────────────────────────────────────────────────
 [Titre de la demande]
 [Résultat attendu, résumé court en langage courant]

 Travail proposé
 • [2 à 4 actions concrètes, selon besoin]

 Décision nécessaire
 [Question précise]
 Recommandation du coordinateur : [choix et raison courte]
 [✓ Accepter] [Conserver l'existant] [M'expliquer]

 ▸ Détails techniques et sources
 ───────────────────────────────────────────────────────────────
 [Répondez librement, apportez une précision ou une alternative…]
                                                    [Envoyer]
 ───────────────────────────────────────────────────────────────
 [Avis d'une autre IA]                  [Confirmer et lancer →]
```
Exemple FICSIT AI : vérification documentaire, actualiser les documents obsolètes, harmoniser les informations techniques, vérifier liens et cohérence. Question : remplacer la référence à l'application Windows par l'interface en jeu dans la phase 1 ? Recommandation motivée par décision du 22 décembre. Cet exemple ne constitue ni une décision réelle ni un texte codé en dur.
La composition de cette maquette reste une référence ; l'ordre de lecture, la politique IA et la classification des décisions sont précisés ci-dessous par les décisions ultérieures. Aucun bouton générique n'est imposé si son sens est inadapté.

**Contrat consolidé D61 / D66 / QF9 / 29 décembre.** Le même repère « Votre demande › Réflexion › Votre accord › Mission » reste visible. Saisie et politique IA sur Projet et Demande ; idée libre (limite actuelle 8 000 caractères, compteur, message français explicite et texte conservé), réponse libre sans cette limite, compacte au repos et extensible. Les huit cartes Projet préremplissent une demande éditable sans appel IA ; pictogramme, titre et description courte adaptés à la largeur (maquette 01, grille 2 à 4 colonnes selon largeur réelle). Conserver Auditer le projet, Contrôler le code, Vérifier les tests, Consolider le dépôt, Optimiser le projet, Vérifier la documentation, Nettoyer le projet, Rechercher des outils. N'afficher aucune action inapplicable comme exécutable. En réflexion, demande d'origine consultable, indicateur et chronomètre réels, « En ce moment » et « Ensuite » si les faits le permettent, annulation et conservation du texte. Pas d'activité inventée.

**Politique des IA** — sélecteur commun avant tout envoi, une seule source persistée, trois choix normatifs D66 A :
- Automatique (défaut) : IA compétente la plus économique ; abonnements possibles sans frais supplémentaires.
- Privilégier les IA gratuites : d'abord gratuit, repli vers abonnement autorisé expliqué si aucun gratuit adapté.
- IA gratuites exclusivement : aucune IA payante ni d'abonnement ; si aucune ressource compétente, la partie concernée attend, les travaux indépendants autorisés continuent.

Préférence libre peut renforcer la règle, jamais l'assouplir. Seul changement explicite de politique par l'utilisateur lève une restriction. Même règle pour complément, contrôle, relais, reprise, redémarrage et tous les formulaires. Pas de trois boutons redondants ou d'arbitrage artificiel. Explication avant envoi si préférence non réalisable ; exclusions techniques dans le diagnostic sauf si intervention indispensable. Voir [PROTOCOLE_CADRAGE](PROTOCOLE_CADRAGE.md) pour classification des décisions et [INTELLIGENCE_ADAPTATIVE](INTELLIGENCE_ADAPTATIVE_POST_V1.md#d66-a--sélecteur-de-politique-des-ia-décision-du-28-décembre-2026).

**Proposition avant accord**, ordre de lecture :
1. Titre court et complet, demande d'origine accessible, résultat attendu encadré légèrement teinté, une synthèse proportionnée.
2. Vraies décisions en premier si elles empêchent de poursuivre ; recommandation motivée, choix contextualisés (deux ou trois lorsque pertinent), effets/risques/coûts, réponse libre et éventuellement report de la partie bloquée. « M'expliquer » n'accepte rien ; un choix enregistré n'est pas une autorisation d'exécuter. Identifiant, état de chaque décision, conservation des réponses valides ; pas de question reformulée sans fait nouveau. Aucun choix préaccepté.
3. Travail proposé actionnable (lots et dépendances, étapes numérotées une seule fois), périmètre, risques significatifs et impact référentiel. Petites demandes en quelques lignes ; pas de plan vide recouvert d'une phrase générique. « Aucune décision supplémentaire » uniquement si vrai.
4. Distinction entre décisions nécessaires, « À vérifier par vous » (uniquement si impossible dans l'autorisation actuelle), « Vérifiable pendant la mission » et « Choisi pour vous ». Inconnues non classées dites « Non vérifié ». Déduire et faire seuls les choix réversibles ; les difficultés dépassant un rôle conduisent à décomposition, contrôle, réassignation et blocage local, pas à une question humaine par défaut.
5. Avant l'accord, estimation appels/jetons/temps et éventuelle dépense seulement si utile et mesurable, fourchette/incertitude, pas de plafond fictif. « Prêt à confirmer » seulement si conditions remplies. Bouton principal « Confirmer et lancer », ou action de réponse si blocage ; choix compacts, réponse libre accessible, « Avis d'une autre IA » secondaire si autorisé/disponible. Aucune nouvelle analyse sur acceptation de choix encore valides ; réviser si alternative change le plan. Confirmation liée à version exacte et verrou contre confirmation obsolète ou double envoi.
6. Détails repliables : raisonnement, vigilance, exclusions, hypothèses, critères, critique, étapes, exigences, fondations, outils, sources, tests. Commande de test technique accessible, jamais saisie obligatoire en usage courant (D64/TESTS P0). Le moteur sélectionne et vérifie les commandes ; ne pas cacher un risque significatif ni le coût. Aucun envoi de contenu hors droits.

Les actions IA sont des données structurées contrôlées, pas des commandes arbitraires. Options absentes ou invalides : réponse libre et protections restent utilisables. Ne jamais lancer une mission exploratoire sans autorisation initiale requise ; l'accord global couvre les sous-tâches prévues, réversibles et autorisées. Aucun choix « tout ignorer » ne peut autoriser dépense, accès, sécurité, intégration/publication ou autre changement fondamental. L'utilisateur ne distribue pas les rôles, ne rédige pas de prompts techniques et ne choisit pas les tests.

## Contrats détaillés par espace

### Projet et gestion des projets

Appliquer la maquette 01 et rc6-01. En premier, projet actif, objectif synthétique, état/contexte réellement connu et prochaine action utile ; ordre adapté : mission/blocage, nouveau projet ou usage calme. Description et fondations repliées ; afficher les éléments réellement trouvés et les manques utiles seulement. Carte mission = même titre, état, éventuelle action que Missions ; pas de duplication du mot « Suspendue ». Dossier affiché (pas chemin TOML), branche/commit quand pertinent. Le sélecteur liste explicitement projets, encadre l'actif, sélection pleine et coche ; ne pas déplacer les missions en changeant de projet.

Importer : dossier, nom détecté modifiable, description/étiquettes justifiées et corrigeables, lecture seule ; pas de champ responsable ni TOML à fournir ; seul executor.toml constitue candidat d'exécuteur, autres TOML = informations. Aucun code lancé, dépôt créé, Git synchronisé ni surveillance activée par sélection. Distinguer validité de projet, préparation technique applicable, exécuteur configuré, avancement métier. Préserver anciens enregistrements et données après redémarrage. Créer : dossier vide/idée, fondations proportionnées, pas de template imposé ni Git obligatoire (Git reste prérequis technique actuel, historique privé proposé avec accord si nécessaire). Voir [INTERFACE_DECOUVERTE_PROJET](INTERFACE_DECOUVERTE_PROJET.md) pour comportement et preuves historiques. Annulation sans perte, enregistrement explicite.

### Structure et fondations

Référentiel unique, sept perspectives non obligatoirement séquentielles, arbre dépliable et détail contextuel à droite. En tête : priorités, prochaine étape, couverture réelle et alertes de fraîcheur/omission indépendantes, date de lecture des sources et analyse distinctes. Si périmètre incomplet, « X étapes sur N répertoriées », ce qui manque ; **pas de pourcentage global trompeur**. Déclaré, à tester, vérifié par mission/en réel, intégré et intégré avec réserves distingués ; calcul sur unités non redondantes, sans compter parents/enfants deux fois. Pas de preuve = pas de faux zéro ou vert. Les valeurs 60 %/75 % des dessins sont fictives.

Parent : état principal + synthèse utile des enfants, ne pas écraser une branche indépendante. Titre court (64 caractères au plus dans la liste selon QF9), texte entier et raison accessibles ; incohérences détaillées repliées, avertissement significatif visible. Détail : statut, priorité si connue, résumé, prochaine étape, dépendances, blocages, exigences, source/date/preuve et missions liées. Une proposition de modification est « prévue » jusqu'à réalisation ; livraison non intégrée n'est pas un acquis du projet. Si livraison attend intégration, ne pas suggérer de recommencer le chantier. Fondations groupées par catégorie sur modèle rc6-04, compteur de proposition, couverture incomplète visible, éléments avec source consultable ; validation groupée avec exceptions et détails. « Repris de vos documents », « Validé par vous », « Renseignée » et « Réalisé » distincts.
Actualisation incrémentale automatique, sélection et dépliés conservés ; bouton facultatif, pas d'appel IA pour changements purement déterministes ni analyse répétée des sources inchangées. Actions contextuelles via cartes Projet (approfondir, analyser restant, vérifier acquis, examiner/actualiser, préparer validation/correction/reprise, voir mission), seulement si applicables. Une action prépare la demande avec identifiant, périmètre et preuves ; jamais de mission concurrente sur même périmètre sans contrôle. Voir [PILOTAGE_INTELLIGENT §2–5](PILOTAGE_INTELLIGENT.md) pour modèle et actualisation.

### Missions, contrôle qualité et rapports

Bandeau en cours prioritaire : étape courte, agent/modèle effectivement actif et rôle si utile, durée écoulée, dernière action observée ; dessous « Ensuite : … », agent seulement si attribution connue, « selon le résultat » si conditionnel. Temps restant en fourchette si démontrable. À la pause/attente, condition de reprise ; à l'arrêt ou fin, aucune animation ni promesse de lancement. Déroulement réel, étape active discriminée, réussites et échecs distincts, tests/validation séparés, activité récente et relais motivé. Les explications pédagogiques par étape fonctionnelle sont repliées par défaut (utilité, entrée/transformation/résultat, schéma simple si pertinent, pas de texte IA supplémentaire). Commandes suspendre/arrêter/reprendre accessibles au bon état, pas d'action impossible. Mini-table compteurs uniquement si utiles, jamais de progression fictive ; coût si facturation à l'usage, sinon télémétrie avancée. Rapport final : « En attente d'intégration » avant accord effectif, « Intégrée » après constat Git ; une réalisation déjà présente ailleurs est reconnue une fois, sans la compter comme démonstration de la mission. Une réalisation inachevée ne se clôt pas implicitement.

**Synthèse commune** Projet/Demande/Missions et rapport : conclusion et couleur selon preuves ; résultat utile en deux phrases au plus (exemple réel si possible), jusqu'à trois points importants (plus graves d'abord, reste compté), action attendue ou « Aucune action requise » si confirmé. Pas de commandes, noms techniques, branches dans ce bloc, pas de redite. Résultat/travail réalisé vs prévu, tests et critères séparés, indépendance réellement constatée, défauts/réserves, impact référentiel. Zéro blocage vert seulement si vérifié ; pas de vert si résultat inconnu. Ne jamais cacher une décision, un risque significatif, un défaut non corrigé, un test non lancé/échoué, un contrôle non indépendant, une hypothèse décisive, une action hors projet ou une dépense possible : visibilité en synthèse ou alerte distincte, sans multiplier les répétitions. Les détails intégralement accessibles. Voir la preuve historique [QF9 et D61](VALIDATION_V1.md#qf9--harmonisation-visuelle-et-compréhension-immédiate-retour-utilisateur-rc16) et [restitution](VALIDATION_V1.md#restitution-hiérarchisée-du-cadrage-et-des-rapports).

**Contrôle rc6-02** : chiffres utiles (tests réussis, défauts bloquants, remarques ; pas de nombre inventé), verdict avec indépendance, constats en langage courant. Tests détectés ≠ exécutés ; réussi, échec, ignoré, non lancé, simulé et réel différents. Conserver la compilation, les résultats mixtes et la distinction contrôle initial/ultérieur. Un problème indique origine nouvelle/préexistante/indéterminée, correction prévue/en cours/faite/non prévue, poursuite ou blocage et responsabilité. Ancienneté ne détermine pas gravité. Réserve à suivre automatiquement = pas d'action humaine fictive. Préserver preuves et responsabilité jusqu'à résolution.

**Rapport rc6-03** : adapter trois chiffres (étapes terminées, durée active, tests réussis) aux preuves réellement disponibles ; synthèse et vigilance visibles, modifications, tests/preuves, agents/ressources, traçabilité technique et rapport original dépliables. Un seul groupe « Anomalies et remarques », une phrase synthétique et une phrase intervention nécessaire, groupes à régler/en cours de correction/à vérifier/remarques/corrigé pendant la mission, historique des contrôles et détails repliés ; ouverture si problème grave. « Remarques » et « Corrigé pendant la mission » comme références ergonomiques. Référentiel concerné résumé et texte intégral accessible ; avis complet du contrôle structuré résultat/réserves/limites ; chronologie concise et raisons des vérifications. Un seul volet « Preuves et détails techniques » pour journaux, commandes, codes, fichiers, détails intégralement conservés, accès avancé et rapport MD. Ne pas afficher des commandes de tests brutes au premier regard.

Intégration et envoi distant : un accord contextualisé par opération, réserves et conséquences de la version précise, réponse Non par défaut, pas de seconde confirmation redondante ni message final répétitif. Refus n'intègre rien ; nouvelle preuve/risque invalide accord ancien. État post-intégration synchronisé entre écrans ; sécurité MXC, arrêt, coût, installation, accès et autorisations indispensables restent protégés.

### Agents IA et outils

Agents IA : conserver la hiérarchie rc6-05, D66 privilégie liste/tableau compact et actualisation automatique, détails repliés. Agent, fournisseur, modèle, type (local/gratuit/abonnement/facturé), activation, connexion, disponibilité, quota réel avec période/renouvellement/dernier relevé ou « non communiqué », compétence par opération selon preuves, nombre d'observations (ni note subjective ni aptitude déduite d'un test seul). Jauge proportionnelle à consommation observée (pas de jauge inventée), disponibilité en vert si effectivement attestée, quota épuisé en jaune si attente/repli, neutre si non activé ; blocage rouge si effectivement aucune voie autorisée et action requise. Local « sans quota fournisseur » distinct de VRAM/mémoire/concurrence et capacité mesurée. Modèle réellement choisi et raison utile avant appel ; détail des exclusions et échecs dans diagnostic avancé sauf nécessité d'intervention. Ne pas afficher de recours payant contraire à la politique ; bascule autorisée, choix expliqué si utile, aucune demande humaine si une alternative qualifiée existe. Une phrase et un bouton contextualisé si intervention impérative (connexion par exemple) ; rien de répétitif sinon. Les références aux modèles Aider/Ollama restent candidates tant que non qualifiées dans AI Coordinator ; aucune ligne « disponible » basée sur simple nom détecté.

Outils : rc6-06, déclinaisons globales et par projet ; chiffres/sections **déjà exploités**, **pertinents**, **à évaluer**, non nécessaires repliés. Ligne sélectionnée, nom/description courte, pertinence et disponibilité/téléservice distincts, autorisation et recommandation motivée, actions selon état ; présence/version automatiquement actualisée, essai autorisé sur copie si applicable et aucune mission concurrente en conflit, échec dit. GitHub Actions = service distant « Rien à installer » si applicable, analyse locale de pertinence, tests présents et workflows réellement lus, ni faux installé ni mission artificielle. Un outil simplement référencé n'est pas utilisable ; installation et autorisation restent explicites. Diagnostic avancé replié, catalogue unique, aucune nouvelle fenêtre ni doubles boutons de lancement.

## Aide pédagogique cyan
Exigence de l'utilisateur du 27 décembre 2026. **Objectif : se servir d'AI Coordinator seul, sans accompagnement extérieur.** Précise UX1, UX5 et UX6, ainsi que la règle de couleur déjà écrite sous [QF9](VALIDATION_V1.md#qf9--harmonisation-visuelle-et-compréhension-immédiate-retour-utilisateur-rc16). Réalisation après la qualification V1.

**Ce que dit une aide**, seulement ce qui est utile à cet endroit :
1. À quoi sert la fonction.
2. Pourquoi elle est utile.
3. Ce que l'application fait toute seule.
4. Ce que l'utilisateur doit faire, et pourquoi. S'il n'y a rien à faire, le dire.

**Règles**
- Une à trois phrases courtes, sans mot technique ; un mot inévitable est expliqué sur place.
- Le cyan est réservé à l'aide. Ambre : attention ; rouge : blocage ; bleu : action ou progression. Un risque ou une décision ne s'écrit jamais en cyan.
- Icône et titre avec la couleur, jamais la couleur seule. Même composant partout.
- Une aide par sujet et par écran, jamais une répétition de ce qui est visible. Elle se replie, reste repliée, et se rouvre au même endroit.
- Elle dépend de la situation : premier usage, attente, blocage, travail livré non intégré.

**Sujets à couvrir en premier**

| Écran | À expliquer |
|---|---|
| Projet | Ce qui se passe après l'envoi d'une demande ; rien n'est modifié avant votre accord |
| Demande | Pourquoi un accord est demandé ; différence entre une décision et un point que l'application vérifiera seule |
| Missions | « Livrée » : prête, pas encore dans votre projet. « Intégrée » : elle y est. Suspendue, réserve, contrôle indépendant |
| Structure | Différence entre prévu, à vérifier et prouvé |
| Agents IA | Quota, reprise automatique, repli sur une autre IA, aucun crédit payant |
| Outils | Présent, autorisé et utile sont trois choses différentes ; l'essai se fait sur une copie |
| Qualité et Paramètres | Ce que les tests montrent ; effet de chaque réglage ; à quoi sert l'enceinte de protection |

**Réussi si** : une personne débutante dit, devant chaque écran et sans aide extérieure, à quoi il sert et quoi faire ; aucune phrase en double sur un même écran ; aucune aide indispensable au seul survol ; à la plus petite fenêtre, l'action principale reste visible ; contraste vérifié.

## Page Paramètres
Exigence de l'utilisateur du 27 décembre 2026, **non bloquante, rattachée au lot ergonomique D66/G4 après qualification V1**. Trois catégories, sans refonte majeure, sans complexité ajoutée et sans perte de fonction.

| Catégorie | Fonctions actuelles à y ranger, lues dans le code le 27/12 |
|---|---|
| **Gestion** | Projets enregistrés ; Données de l'application |
| **Sécurité et automatisation** | Protection MXC ; Vérifications automatiques |
| **Maintenance avancée** | Diagnostic avancé et rapports ; Détails techniques du projet actif ; version de l'application |

- **Protection MXC** : « Activée » ou « Désactivée » se lit dès l'ouverture de la page, avec le changement prévu ou l'obstacle s'il y en a un. Aujourd'hui, l'état est caché dans une section repliée. Conditions et explications restent à un clic.
- **Diagnostics et détails techniques** : repliés par défaut, comme aujourd'hui.
- **Configuration automatique** : l'application règle elle-même ce qui ne demande ni accord, ni dépense, ni baisse de protection, et dit ce qu'elle a fait. L'activation de MXC garde l'accord explicite de l'utilisateur, car elle envoie des informations techniques à Microsoft.
- **Aide** : règles de l'[aide pédagogique cyan](#aide-pédagogique-cyan), une par catégorie au plus.

**Réussi si** : chaque fonction actuelle reste présente et testée ; l'état de MXC est compris sans clic ; aucun détail technique visible à l'ouverture.

### Sous-écrans, dialogues et vérifications existants

- Gestion des projets : liste, ouvrir, ajouter, modifier, retirer, vérifications automatiques ; nom/dossier et état réel lisibles, retrait du registre distingué d'une suppression de fichiers. Dialogue projet : parcourir, découvrir, enregistrer ou annuler ; aucune autorisation implicite de lancer le projet. Aucun nouveau menu.
- Vérifications automatiques/Qualité (depuis les parcours actuels) : tests applicables, état réel et derniers résultats, progression/arrêt si exécution autorisée, historique maître-détail et onglets Résumé / Détails techniques / JSON brut en diagnostic avancé. Ancien moteur de vérification uniquement en lecture seule depuis la rc15 ; ne pas réactiver les commandes retirées pour des raisons de sécurité. Les commandes de tests courants sont choisies par le moteur autorisé (D64) ; les paramètres et preuves techniques restent consultables.
- Nettoyage local : inventaire et taille, raison, protection et effet de chaque élément ; proposition explicite, sélection ligne par ligne, nouvelle vérification avant opération, quarantaine réversible hors projet, restauration et suppression définitive distinctes avec accord adéquat. Ne jamais présenter le volume mis en quarantaine comme espace récupéré avant la suppression. Les fichiers suivis passent par une mission sur branche dédiée, pas par nettoyage direct. Les fichiers d'usage inconnu ou protégés ne doivent pas apparaître comme sûrs. Contrôler progrès réel, fin, échec et annulation. Voir [ESPACE_PROJET](ESPACE_PROJET.md) pour les règles métier. Aucun nouveau contrôle ne doit contourner les permissions.
- Dialogue intégration, publication distante, installation, connexion, coût, MXC, arrêt ou restauration : décision liée à l'objet exact et à son effet, caractère destructif ou irréversible visible, annulation sûre. L'action préconisée ne vaut pas accord ; séparer l'information et la décision. Respecter les politiques de maintenance explicitement acceptées et révocables.
- Fenêtre et installation Windows : identité rc15 conservée, version réellement installée, état et diagnostics clairs ; procédure de déploiement, reprise et restauration rattachée à [MAINTENANCE_INTELLIGENTE](MAINTENANCE_INTELLIGENTE.md), pas à un nouveau moteur graphique.

## Expériences futures et limites

Les écrans futurs mobile/voix (JARVIS) sont des orientations prospectives, pas des fonctionnalités réalisées ni des maquettes validées. Préserver la simplicité, le contrôle du PC, les mêmes preuves et politiques ; [compagnon mobile](INTELLIGENCE_ADAPTATIVE_POST_V1.md#compagnon-mobile-de-supervision-et-de-pilotage-26-décembre-2026) et [assistant personnel](INTELLIGENCE_ADAPTATIVE_POST_V1.md#assistant-personnel-intelligent--vision-jarvis-et-amélioration-continue-26-décembre-2026) font autorité pour leur périmètre, sécurité, conditions et validation. Aucun écran supplémentaire ni priorité détournée par ce référentiel. Le projet PC-Optimizer reste distinct.

## Qualification UX/UI — matrice et preuves

Consolider dans G3/G4, R5/R6, D66 A et B, QF9 et G5 existants, sans nouveau chantier. Avant modification : lire les références, relever code réel et données non sensibles, réutiliser preuves valides, qualifier CONSERVÉ / À CORRIGER / NON PROUVÉ. Les retours QF9 de la rc23 ont été validés historiquement sous réserves levées le 27/12 ; une version ultérieure n'hérite pas automatiquement d'une conformité complète. La rc9 des captures du 29/12 montre encore des questions répétées, travail proposé vide, et possible bascule de politique après réponse ; reproduire avant de conclure. Distinguer version installée et source.

| Contrôle | Parcours/états à couvrir | Preuve |
|---|---|---|
| U01 identité | Tous les écrans, navigation, dialogues, thème, texture, états et composants ; comparaison maquettes 01–05 + rc6-01–07 | Captures même état/échelle, contrôle de couleur et typographie, absence variation locale injustifiée |
| U02 ajout/Projet | Vide, import existant avec/sans Git/TOML, création, sélection, brouillon, mission active/suspendue/livrée | Pas écriture avant accord, état persistant, 8 actions préparées sans appel, pas contamination interprojet |
| U03 cadrage | Demande simple/complexe, réflexion annulée, pas de question, vraie question, plusieurs, explication, option libre, révision, erreur, plan incomplet, avis indisponible | Pas question technique évitable, zéro plan fictif, accord obsolète bloqué, données complètes, actions et règle de coût conservées |
| U04 coût/agents | Trois politiques, deux formulaires, texte plus strict/assouplissant, retrait de modèle avant appel, quota, relais, reprise, redémarrage | Politique persistée, aucun appel interdit, choix et données réels, jauges et date fiables |
| U05 Structure | Incomplète, source changée/omise, historique déclaré, preuves réelles, attente intégration/réserves, erreur, actualisation | Pas de global trompeur, distinction des états, source consultable, pas de redemande ni réanalyse inutile |
| U06 Missions | En cours, prochaine étape conditionnelle, lots parallèles, échec préexistant/nouveau/indéterminé, correction, pause/relais, arrêt, reprise, livré/intégré ailleurs | Même état et action dans Projet/Structure/Missions ; animation seulement réelle, aucune fausse réussite, blocage local, décision correcte |
| U07 contrôle/rapport | Tests détectés/exécutés/échoués/non lancés, contrôle non indépendant, réserves, corrigé pendant mission, rapport incomplet | Résumé vrai, risques visibles, détails et rapport intégraux, aucune commande imposée, une seule confirmation effective |
| U08 outils/paramètres | Présent/non installé, pertinent/non nécessaire/à évaluer, service distant, MXC activé/désactivé, autorisation, maintenance avancée, nettoyage/quarantaine/restauration, historique qualité | Versions et actions observables, pas d'installation implicite, état protection visible, diagnostics accessibles |
| U09 accessibilité | Fenêtre normale/minimale, DPI 100/150/225 %, clavier seul, focus, contraste, texte long/français, défilement, écran occupé et dialogue modal | Pas de texte essentiel coupé, glyphes manquants, chevauchement ni action inaccessible ; état compréhensible sans couleur |
| U10 cohérence/efficacité | Demande→Structure→Projet ; Agents→Demande→Missions ; arrêt→reprise→intégration externe ; Paramètres→Agents→Outils | Zéro contradiction de politique/état/version/recommandation ; aucune notification répétée, latence comparée (retards >500 ms à analyser, pas de seuil de clôture arbitraire) ; aucun nouvel appel IA seulement pour reformuler |

Procédure : valider inventaire avant/après, lancer tests Qt ciblés avec QT_QPA_PLATFORM=offscreen puis suite selon risque et règle du dépôt ; vérifier Windows souris/clavier **réel** avec copies autorisées, captures version/commit/état/échelle et preuves. Les contrôles de rendu hors écran ne prouvent pas le graphisme Windows ; toute réserve est suivie avec responsable et preuve. Vérifier notamment lisibilité des titres, couleurs, taille réduite et comparaison historique, dans une demande courte, moyenne et complexe. Repère ergonomique QF9 : comprendre en quelques secondes (~5 s) objectif, action attendue et résultat ; ne pas convertir ce repère en seuil artificiel. Temps humain à mesurer si utile à l'amélioration, sans réintroduire l'ancienne condition V1 QF10 supprimée. Qualifier zéro intervention évitable Q-H sur parcours réels ; mesures, tests et preuves dans VALIDATION_V1/TASKS, pas dans les spécifications. Les changements fondamentaux soumis à accord utilisateur ; pas de refonte pour simple imperfection.

## Traçabilité de la consolidation

| Source | Exigences reprises / destination |
|---|---|
| [V0.3 historique](INTERFACE_WINDOWS_V0_3.md), [Découverte](INTERFACE_DECOUVERTE_PROJET.md) | Identité historique, texture, découverte, honnêteté métier, persistance → design system et Projet |
| [UX_UI_V1 avant consolidation](https://github.com/krytixx88-prog/AI-Coordinator/blob/e40cd4397c8bae6184992a5c1bbb4ef05ab6b744/docs/UX_UI_V1.md), [maquettes originales et rc6](design/reference/README.md) | Intention, six entrées, huit actions, 12 références, structure, missions, ajouts, preuves historiques → sections 1–7 |
| [FONDEMENTS_IHM avant consolidation](https://github.com/krytixx88-prog/AI-Coordinator/blob/e40cd4397c8bae6184992a5c1bbb4ef05ab6b744/docs/FONDEMENTS_IHM.md) | UX1–UX10, aide cyan, catégories Paramètres, validation → contrats permanents, espaces et matrice |
| [UX_CADRAGE_V1_0_1 avant consolidation](https://github.com/krytixx88-prog/AI-Coordinator/blob/e40cd4397c8bae6184992a5c1bbb4ef05ab6b744/docs/UX_CADRAGE_V1_0_1.md) | Maquette interactive, choix, explication, libre, validation, persistance → Cadrage et U03/U04 |
| [PILOTAGE_INTELLIGENT](PILOTAGE_INTELLIGENT.md), [METHODE](METHODE.md), [PROTOCOLE_CADRAGE](PROTOCOLE_CADRAGE.md) | États/progression, sources et actions, décisions autonomes ; règles métier inchangées |
| [VALIDATION_V1](VALIDATION_V1.md), [PLAN_COORDINATION](PLAN_COORDINATION.md), [TASKS](../TASKS.md), [PACKAGING_V1](PACKAGING_V1.md) | D50/D56/D60/D61/D63/D64/D66/D67, QF9/QF10, texture, rapports, historiques et état des livraisons ; preuves conservées dans leurs sources |
| [INTELLIGENCE_ADAPTATIVE_POST_V1](INTELLIGENCE_ADAPTATIVE_POST_V1.md) et [EXCELLENCE_POST_V1](EXCELLENCE_POST_V1.md) | D66 A/B, trois politiques, tableau agents, restitution essentielle G3/G4, compréhension des étapes, cohérence/accessibilité, perspectives mobile/voix |
| Retours utilisateur des 29 décembre et captures rc9 fournies dans la conversation | Deux questions de difficulté/critique auxquelles le coordinateur doit répondre seul, choix contextuels et libre uniquement si vrai arbitrage, minimiser demandes, politique stricte et plan actionnable ; cadrage/U03/U04 |

Les 41 fichiers Markdown de la base ont été inventoriés et leur texte récupéré ; les prescriptions et historiques UX/UI pertinents ont été recoupés, les 12 références visuelles ouvertes et les captures 13–15 examinées. Les autres captures rc3 restent indexées. Aucun original supprimé ; aucun nouveau dessin déclaré validé. Le recoupement couvre les décisions retrouvées dans le dépôt et les échanges disponibles, non les éventuels échanges/maquettes absents de ces sources. Le code, les essais Windows et QF9 de la version actuelle ne sont pas modifiés ni déclarés qualifiés par ce document.
