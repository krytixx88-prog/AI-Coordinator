# Cadrage interactif — V1.0.1
Réalisé le 23/12/2026, à valider par l'utilisateur. Fonctionnement : [METHODE.md](METHODE.md). Capture : [13_cadrage.png](design/captures/13_cadrage.png).

Référence visuelle validée par l'utilisateur le 23/12/2026. Additif ciblé à UX_UI_V1.md ; ne remplace que la présentation des réponses de cadrage. V1 publiée inchangée. Aucun autre écran à refondre.

## Composition validée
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
Style graphite, composants et couleurs de l'application existante ; boutons compacts côte à côte, retour à la ligne si nécessaire, état sélectionné visible, pas de grandes cartes d'action. Détails repliés par défaut. Zone de réponse libre multiligne toujours accessible. Confirmation distincte en bas, désactivée tant que les décisions nécessaires restent ouvertes.

## Contrat d'interaction
Évolution demandée le 26 décembre 2026, non réalisée : [restitution hiérarchisée](VALIDATION_V1.md#restitution-hiérarchisée-du-cadrage-et-des-rapports) du cadrage et des rapports.

L'IA fournit une synthèse concise, les travaux proposés, les questions nécessaires, une recommandation motivée et des choix contextualisés. Les libellés de choix s'adaptent au sens de la question (pas toujours accepter/refuser). Ne pas afficher de question artificielle. Plusieurs questions : choix associés à leur identifiant, état de résolution visible ; aucune réponse implicite. M'expliquer donne une explication ciblée sans valider le choix. Réponse libre envoyée au cadrage existant, peut nuancer ou réviser les choix ; conserver historique et décisions encore valides. Avis indépendant selon disponibilité et règles existantes. Conserver approfondissement et reformulation via parcours existant, sans encombrer l'écran.
Les actions IA sont des données structurées validées, jamais des commandes arbitraires. Réutiliser le contrat de cadrage actuel et ses contrôles ; extension minimale compatible si nécessaire. Options invalides/absentes : réponse libre et contrôles existants restent utilisables. Aucune exécution, installation, dépense ou modification du projet sur simple choix. Confirmation explicite du cadrage courant seulement ; empêcher confirmation obsolète après révision, double envoi ou décision manquante. Les choix ne sont pas préacceptés. Préserver les données et brouillons V1.
Conserver intégralement raisonnement, vigilance, travail détaillé, critères, fondations, outils, hypothèses, sources et commande de tests éditable avant confirmation dans les détails accessibles. Ne pas réduire la qualité de l'analyse pour alléger l'affichage. Ne pas masquer un risque bloquant dans les détails.

## Validation
Tester choix contextuels, plusieurs questions, absence de question, explication, réponse libre, révision, avis indépendant indisponible, données malformées, confirmation bloquée puis autorisée, persistance et absence d'exécution avant confirmation. Vérifier non-perte des champs V1, clavier, souris, taille normale/réduite, absence de chevauchement. Essai réel Windows sur projet jetable ; FICSIT AI inchangé sans accord. Actualiser TASKS et validation, reconstruire installateur après tests. Livrer sur developpement ; main et tag v1.0.0 intacts jusqu'à validation utilisateur de la nouvelle version. Aucun chantier post-V1 additionnel. Économiser les quotas.
