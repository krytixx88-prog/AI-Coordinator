# Exécutable et installateur Windows — critères de livraison finale V1

**Statut : fabriqué et essayé sur ce poste le 23 décembre 2026, version 1.0.0. Logo A intégré ; choix définitif reporté après le 26 décembre.**

## À chaque nouvelle version
Condition de l'[accord sur QF8](VALIDATION_V1.md#risques-restants-de-mxc-acceptés-qf8) : refaire la mesure des canaux (`~/.ai-coordinator/qualification/cloture-v1/qf8/canaux.py`, sans IA) ; rejouer les attaques si MXC ou une grande version de Windows a changé.

## Critères de livraison
| Critère | Preuve attendue |
|---|---|
| Véritable exécutable Windows | `AI Coordinator.exe` s'ouvre par double-clic, sans terminal |
| Installateur autonome | Installation sur un compte sans Python ni dossier de développement |
| Indépendance | Fonctionne alors que les anciens dossiers et environnements Python du Bureau sont inaccessibles |
| Persistance | Projets, brouillons, missions, catalogue et réglages retrouvés après redémarrage et mise à jour |
| Connexions aux agents | Claude et Codex détectés depuis l'exécutable, état et quota lus, un appel réel réussi |
| Mise à jour | Une version plus récente remplace l'ancienne sans perdre de données |
| Désinstallation | Programme et raccourcis retirés ; données conservées, sauf choix explicite |
| Logo original | Cohérent avec l'identité graphite de l'application, **validé par l'utilisateur avant intégration** |
| Coût | Aucun |

## Outils
- **PyInstaller 6.22.3** : dossier autonome, sans console. **Inno Setup 6.7.3** : installation par utilisateur, sans droits d'administrateur. Gratuits pour cet usage, installés avec l'accord de l'utilisateur.
- Environnement de fabrication à part : `%USERPROFILE%\.ai-coordinator\fabrication\venv`. Les tests s'y ajoutent dans `fabrication\tests`, un environnement qui réutilise PySide6 de `venv` et pytest du `.venv` du dépôt, sans rien télécharger.

## Fabriquer
Changer la version dans `src/ai_coordinator_gui/__init__.py`, puis lancer `packaging/construire.ps1` avec `-Python` et `-InnoSetup`. Résultat dans `dist/`, hors Git. L'icône, ses déclinaisons PNG et les images de l'installateur viennent de `packaging/logo/icone.py`, à partir de `original.webp` et `symbole.svg`.

## Essais du 23 décembre 2026
| Essai | Résultat |
|---|---|
| Installation silencieuse | Réussie ; raccourcis Bureau et menu Démarrer |
| Ouverture par le raccourci, PATH réduit à Windows | 2,3 s, aucune bibliothèque extérieure |
| Mise à jour, programme ouvert | Refusée, programme laissé ouvert, version inchangée |
| Mise à jour, programme fermé | Réussie, anciens fichiers retirés |
| Désinstallation | Programme, raccourcis et inscription Windows retirés |
| Données | Identiques à chaque étape |
| Agents | Claude, SubQ, Ollama disponibles ; Codex épuisé, date de retour affichée |
| Tests d'un projet | Lancés avec le Python du poste, sur une copie |
| Cadrage réel avec Claude | Réussi |

Ces essais datent de la 1.0.0rc2. Refaits avec la 1.0.0rc3 : installation silencieuse par-dessus la précédente, données identiques, ouverture en 2,5 s, agents détectés et navigation à la souris (1.0.0rc3). Désinstallation et PATH réduit non refaits : la recette de fabrication n'a pas changé.

Version 1.0.0 : installateur fabriqué par la même recette ; programme ouvert depuis le dossier de fabrication, sans bibliothèque extérieure. L'installation a été refusée parce que l'application était en cours d'utilisation, comme prévu ; mise à jour à faire par l'utilisateur une fois l'application fermée. Empreinte SHA-256 de l'installateur : `967632886f965dddb1711e1f77cb15974e8c2c3d4b047ccda70f4f919336ec5c`.

Version 1.0.1 : même recette ; programme ouvert depuis le dossier de fabrication et piloté par l'accessibilité Windows sur un projet jetable. Installée par-dessus la version précédente le 23 décembre 2026 : données identiques. Empreinte SHA-256 : `85a715d1db1fd810fcf22e6e15bf15f4ad345c748612b18e0d892bf52e9e3fbb`.

Version 1.1.0rc1, candidate du 24 décembre 2026 : même recette. Ouverte depuis le dossier de fabrication sur une copie des données de l'utilisateur : fenêtre en 2 s, aucune bibliothèque extérieure, fermeture normale, projets et cadrages retrouvés. Installée par-dessus la 1.0.1 le 24 décembre 2026 : 243 fichiers conformes, données identiques après installation ; à la première ouverture (3 s), seule la date du projet ouvert a changé. Essai à la souris non fait. Empreinte SHA-256 : `9b23ef4abd4b749377423261f66f3d88c2451eac2d21bdcf669c0ec8dbbdd7cc`.

Version 1.1.0rc2, candidate du 24 décembre 2026 : même recette. Ajoute le suivi de la demande en cours dans Projet. Ouverte sur une copie des données : 8,5 s à la toute première ouverture après fabrication, aucune bibliothèque extérieure, fermeture normale. Installée par-dessus la rc1 le même jour : 243 fichiers conformes, données identiques, première ouverture 7,6 s. Empreinte SHA-256 : `6f1cce2251d8f522b2e9d330deb156bc77c47793dd4c9ed865c852423ba608ea`.

Version 1.1.0rc3, candidate du 24 décembre 2026 : même recette. Ajoute la sélection et la bascule par modèle. Ouverte sur une copie des données : fenêtre en 2,2 s, base des missions passée de la version 2 à la 3 sans perte, fermeture normale. Installée par-dessus la rc2 le même jour : 243 fichiers conformes, données identiques, première ouverture 6,9 s. Revenir à la rc2 demande la sauvegarde faite juste avant, `.ai-coordinator\sauvegardes\avant-1.1.0rc3`. Empreinte SHA-256 : `1e12eac9ad7852d16b50bdc7e8c78292432da327a1cca8d5171c960697cafd5c`.

Version 1.1.0rc4, candidate du 24 décembre 2026 : même recette. Missions suivies en direct, tests pilotés, référentiel des IA, outils justifiés, télémétrie locale. Ouverte sur une copie des données : fenêtre en 1,8 s, 123 Mo, aucune bibliothèque extérieure, fermeture normale. Installée par-dessus la rc3 le même jour : 244 fichiers conformes, missions, cadrages et catalogue identiques, base des missions passée de la version 3 à la 4, première ouverture 1,6 s. Revenir à la rc3 demande la sauvegarde `.ai-coordinator\sauvegardes\avant-1.1.0rc4`. Empreinte SHA-256 : `d18c039e47639b17830a0a9d87d7fd4fd9f25fad5a72479ca45d323fd3eeef45`.

Version 1.1.0rc5, candidate du 24 décembre 2026 : même recette (`53d478c`). Corrige la perte de données possible par une jonction ; rapport contrôlé, page Projet et Structure consolidées. Ouverte sur une copie des données : fenêtre en 3 s, 125 Mo, aucune bibliothèque extérieure, fermeture normale, missions converties en version 5 sans perte (la rc4 ne peut plus les ouvrir : revenir en arrière demande la sauvegarde). SHA-256 de l'installateur : `6e83739efede69cc71b74afacd9bc32c012b5560c557391cd8d8456941dd9442`. Installée par-dessus la rc4 le même jour : 244 fichiers conformes, toutes les tables des trois bases identiques, contrôle d'intégrité réussi, base des missions passée de la version 4 à la 5, FICSIT AI inchangé, fenêtre en 2,5 s. Revenir à la rc4 demande la sauvegarde `.ai-coordinator\sauvegardes\avant-1.1.0rc5`. Défaut connu : écran figé 1,5 à 2 s au démarrage, réduit dans la version suivante.

Version 1.1.0rc6, candidate du 24 décembre 2026 : même recette (`6c6b9f5`). Grands projets, étapes regroupées, lectures en arrière-plan, fermeture fiable. Ouverte deux fois sur une copie des données : 127 Mo, aucune bibliothèque extérieure, fermeture normale ; premier lancement, fenêtre en 4,9 s et écran figé 0,9 s ; second, aucun ralentissement relevé. SHA-256 de l'installateur : `595a08c5209e77d0c6df6e9cfe6aff029ef8bf5ee8719c26207006ae570f1452`. Installée par-dessus la rc5 le même jour : 244 fichiers conformes, toutes les tables des trois bases identiques, contrôle d'intégrité réussi, FICSIT AI inchangé, fenêtre en 1,3 s, 130 Mo. Sauvegarde : `.ai-coordinator\sauvegardes\avant-1.1.0rc6`.

Version 1.1.0rc7, candidate du 24 décembre 2026 : même recette (`3d0f206`). Lecture exhaustive des documents, missions adaptatives, écrans conformes à l'audit rc6. Ouverte sur une copie des données : fenêtre en 1,2 s, 139 Mo, aucune bibliothèque extérieure, fermeture normale. SHA-256 de l'installateur : `ede946916fda62421d448dc06b479ba091ca319a4fb29a352642a378f58af79d`. Installée par-dessus la rc6 le même jour : sauvegarde de 26 fichiers vérifiée par empreinte, 245 fichiers conformes, toutes les tables des trois bases identiques, contrôle d'intégrité réussi, FICSIT AI inchangé, fenêtre en 1,1 s, 137 Mo. Sauvegarde : `.ai-coordinator\sauvegardes\avant-1.1.0rc7`.

Version 1.1.0rc8, candidate du 24 décembre 2026 : même recette (`6877b6c`). Missions plus courtes, temps et jetons par étape. Ouverte quatre fois sur une copie des données : fenêtre en 1,9 à 5,8 s ; la rc7, relancée au même moment sur les mêmes données, met 4,6 et 4,9 s : pas de ralentissement attribuable à la version. 137 Mo, aucune bibliothèque extérieure, fermeture normale. Les bases gardent leur version : la rc7 peut encore les ouvrir. SHA-256 de l'installateur : `4f1ac075160421059952674d2d233533015148bdc16001f33d28f0e68ffc2be2`. Installée par-dessus la rc7 le même jour : 245 fichiers conformes, 26 tables identiques, FICSIT AI inchangé, fenêtre en 5,7 s, fermeture normale. Sauvegarde : `.ai-coordinator\sauvegardes\avant-1.1.0rc8`.

Version 1.1.0rc9, candidate du 24 décembre 2026 : même recette (`0776aed`). Retours de la rc7, extraction sans perte, Git et GitHub, écran d'accueil sans gel. Ouverte six fois sur une copie des données : aucun ralentissement relevé par la télémétrie, 137 Mo, aucune bibliothèque extérieure, fermeture en 0,1 s à chaque fois ; la rc8 et une première rc9 avaient dépassé 10 s une fois sur deux. Bases de même version : la rc8 peut encore les ouvrir. SHA-256 de l'installateur : `e15ce18c3b1b1fc959fb5a02e20e0124e0c9b59d186d42db5c00f7702219ae38`. **Installée le 24 décembre 2026** : sauvegarde de 23 fichiers sans écart, 245 fichiers installés conformes, contenu des trois bases identique avant et après, programme installé ouvert puis fermé normalement (134 Mo).

Version 1.1.0rc10, candidate du 24 décembre 2026 : même recette (`1308607`). Huit corrections issues de l'utilisation réelle et continuité des missions entre IA. Ouverte six fois sur une copie des données : aucun ralentissement relevé, 136 Mo, aucune bibliothèque extérieure, fermeture en 0,1 s. SHA-256 de l'installateur : `08a685a8567537f0ba0faebee2ded12d8368b68842aba527ea51922767076754`. **Installée le 24 décembre 2026 à 18 h 08**, à distance : sauvegarde de 29 fichiers sans écart, programme rc9 et son installateur gardés (`~/.ai-coordinator/sauvegardes/programme-1.1.0rc9`), 245 fichiers conformes, 26 tables identiques, fenêtre en 0,9 s, 129 Mo. Écrans vérifiés sur une copie des données seulement (session Windows verrouillée).

Version 1.1.0rc11, candidate du 24 décembre 2026 : même recette (`4f906e8`). Annonces fausses des fournisseurs, réseau coupé, contrôle prévu conservé après un refus sans heure (D16 à D27). Ouverte six fois sur une copie des données : 130 Mo, aucune bibliothèque extérieure, fermeture en 0,1 s. Sur une copie, 33 éléments comparés sans écart, relus ensuite par la rc10 : retour arrière possible. SHA-256 de l'installateur : `7d64e1e703a372c242bc86d88a32486972688d150b0d2d78b765a5ebbe30e4c4`. **Installée le 24 décembre 2026 à 21 h 01**, à distance : application fermée normalement, sauvegarde de 25 fichiers sans écart, programme rc10, son installateur et le catalogue d'outils gardés (`~/.ai-coordinator/sauvegardes/programme-1.1.0rc10`), 245 fichiers conformes, 26 relevés de tables identiques, réglages inchangés, contrôle du 26/12 à 23 h 40 conservé, fenêtre en 0,9 s, 129 Mo. Écrans non vus dans la version installée (session Windows verrouillée).

Version 1.1.0rc12, candidate du 24 décembre 2026 : même recette (`60e0ea6`). Contexte allégé, choix des IA à travail égal, cause des corrections gardée, réponse inutilisable redemandée une fois, veille du PC, tâches de fond séparées (D28 à D34). 627 tests réussis, 1 ignoré ; dix essais du banc sur dix et une minute de coupures au hasard, IA simulées. Ouverte six fois sur une copie des données : 130 Mo, aucune bibliothèque extérieure, aucun ralentissement ni erreur relevés, fermeture en 0,1 s. Bases de même version que la rc11. SHA-256 de l'installateur : `0cf8070f07b9e333563e5986969b855dc88179dbff7f803013ed8647d19150fd`. **Installée le 24 décembre à 21 h 36**, avec accord : 25 fichiers de données et le programme rc11 (247 fichiers) sauvegardés, 245 fichiers conformes, 26 tables relues identiques, contrôle du 26/12 à 23 h 40 gardé, fenêtre en 1,1 s. Ce contrôle a été répété sur une copie des données après l'installation, IA simulées : parti à l'heure, gardé après un refus, abouti au second essai. Retour arrière : `~/.ai-coordinator/sauvegardes/programme-1.1.0rc11`.

Version 1.1.0rc13, version d'essai du 25 décembre 2026 : MXC 1.3.0 livré avec son empreinte vérifiée à la fabrication, désactivé par défaut, et un petit programme `pont.exe` pour les IA enfermées. Installateur de 33 Mo, SHA-256 `93c151cf417b3bb6ce92ab5e982a2a61470063bf9f626f5b8fecb8ccaab383d8`. Bases de même version que la rc12. Essais : [VALIDATION_V1](VALIDATION_V1.md#version-dessai-110rc13-avec-mxc-25-décembre-2026).

**Installée le 25 décembre 2026 après 14 h 06**, à distance, sur accord : rc12 fermée normalement ; 25 fichiers de données, 247 du programme, le catalogue d'outils et l'installateur rc12 sauvegardés (`~/.ai-coordinator/sauvegardes`, `avant-1.1.0rc13`, `avant-1.1.0rc13-complements` et `programme-1.1.0rc12`) ; programme conforme au fichier près ; 24 relevés de tables identiques après ouverture, réglages inchangés, contrôle du 26/12 à 23 h 40 gardé ; droits Windows de 304 éléments identiques avant et après. Première fenêtre en 4,6 s, 133 Mo. Écrans non vus (session Windows verrouillée).

Version 1.1.0rc14, **version de qualification de la V1, figée**, 25 décembre 2026 : même recette (`4cb5b75`), corrections seulement ([contenu et essais](VALIDATION_V1.md#rc14-et-endurance-25-décembre-2026)). Installateur de 33 162 376 octets, SHA-256 `524a6dbb9f7e33828b503e6b0b6d714b7c5ef6ee4fdaefbb3ce4166c11505633`. Bases de même version que la rc13.

**Installée le 25 décembre 2026 à 22 h 16**, à distance, sur accord, après l'essai de sept heures : rc13 fermée normalement en 1,2 s ; 29 fichiers de données, 251 du programme, le catalogue d'outils et l'installateur rc13 sauvegardés (`~/.ai-coordinator/sauvegardes`, `avant-1.1.0rc14`, `avant-1.1.0rc14-complements` et `programme-1.1.0rc13`) ; 249 fichiers conformes à la fabrication ; 23 relevés identiques avant et après ouverture, réglages inchangés, contrôle du 26/12 à 23 h 40 gardé, MXC désactivé ; droits Windows de 106 éléments identiques ; 85 Mo. Un retard d'écran de 0,78 s relevé à l'ouverture. Première sauvegarde quotidienne des bases faite une minute après. Écrans non vus (session Windows verrouillée).

Version 1.1.0rc15, **version de qualification de la V1, figée**, 26 décembre 2026 : même recette (`a98e61d`), cinq défauts de sécurité corrigés et nouveau logo ([contenu et essais](VALIDATION_V1.md#rc15-sécurité-et-logo-26-décembre-2026)). Installateur de 33 743 010 octets, SHA-256 `90415bab415ca0cc1fb3418a33502c9e4dbe8122ea2d66625090f76827914749`. Bases de même version que la rc14. Passage et retour essayés avant sur une copie des données : 18 contrôles sur 18.

**Installée le 26 décembre 2026 vers 17 h**, sur accord : rc14 fermée normalement en 0,5 s ; 30 fichiers de données, 251 du programme, le catalogue d'outils et l'installateur rc14 sauvegardés (`~/.ai-coordinator/sauvegardes`, `avant-1.1.0rc15`, `avant-1.1.0rc15-complements` et `programme-1.1.0rc14`) ; 248 fichiers conformes à la fabrication ; 21 tables et les réglages identiques, MXC toujours activé, réglages personnels des IA inchangés ; droits Windows comparés au relevé du 25 décembre : 291 éléments identiques, aucun différent, 12 disparus depuis et un nouveau fichier de Codex ; fenêtre en 2,9 s, 71 Mo. Nouvelle icône relevée sur les raccourcis, le programme, l'installateur et la fenêtre ouverte. Barre des tâches et pages de l'installateur non regardées à l'écran.

Version 1.1.0rc16, **version de qualification de la V1**, 26 décembre 2026 : même recette, lots 1 à 5 du plan de clôture ([contenu et essais](VALIDATION_V1.md#rc16-corrections-avant-la-clôture-26-décembre-2026)). 33 685 834 octets, SHA-256 `0513eea3f11e2526d5b249059d9a615838010f3c1b5da73fae0ddf2f1f837072`. Pour y passer et en revenir : `~/.ai-coordinator/fabrication/bascule-rc16.py`, mêmes commandes que pour la rc15.

Version 1.1.0rc17, 26 décembre 2026, **installée le 26 décembre à 23 h 52** : même recette, D54 à D59 ([contenu et essais](VALIDATION_V1.md#rc17-arrêt-expliqué-accord-et-consommation-26-décembre-2026)). 33 735 008 octets, SHA-256 `21f4018960cdd93f7fee0dd69567d7fdf8cddf99f19f4fcc2b79010e5cb67630`. Pour en revenir : `~/.ai-coordinator/fabrication/bascule-rc17.py`, mêmes commandes.

Version 1.1.0rc18, 27 décembre 2026, **installée le 27 décembre vers 11 h**, sur accord : même recette, D60 à D62 ([contenu et essais](VALIDATION_V1.md#mission-d60-résultat-et-livraison-regroupée-27-décembre-2026)). 33 737 377 octets, SHA-256 `6f3d939a080d6f58b686c07b6db543f0af9ad46aa7f2cbe5a8af61ea5a5e3c82`. Avant : 138 fichiers de données, 250 du programme, le catalogue et l'installateur rc17 sauvegardés (`avant-1.1.0rc18`, `programme-1.1.0rc17`) ; aller et retour éprouvés sous une identité d'essai, 18 sur 18. Après : 248 fichiers sur 248 conformes, fenêtre en 5,3 s à la première ouverture, fermeture normale, bases intègres, missions, projets et réglages identiques ; seule la date de dernière ouverture a changé. MXC toujours actif. Réglages de Codex inchangés. Retour à la rc17 : `~/.ai-coordinator/fabrication/bascule-rc18.py retour`, application fermée.

Version 1.1.0rc19, 27 décembre 2026, **installée le 27 décembre vers 11 h 53**, sur accord : même recette, D61, D63 et D64 ([contenu](VALIDATION_V1.md#rc19-observations-qf9-et-tests-préparés-27-décembre-2026)). 33 757 397 octets, SHA-256 `862db53edd8ac54dd66d5cecffdb03efecc236d180570277a73be541dd70004d`. Aller et retour éprouvés sous une identité d'essai, 18 sur 18. Avant : 139 fichiers de données, 250 du programme, le catalogue et l'installateur rc18 gardés (`avant-1.1.0rc19`, `programme-1.1.0rc18`). Après : 248 fichiers sur 248 conformes, fenêtre en 1,3 s, bases intègres, missions et réglages identiques, MXC actif. Retour à la rc18 : `~/.ai-coordinator/fabrication/bascule-rc19.py retour`, application fermée.

**Installée le 26 décembre 2026 à 20 h 54**, sur accord, application fermée par l'utilisateur : 97 fichiers de données, 250 du programme, le catalogue d'outils et l'installateur rc15 sauvegardés (`~/.ai-coordinator/sauvegardes`, `avant-1.1.0rc16`, `avant-1.1.0rc16-complements` et `programme-1.1.0rc15`) ; 248 fichiers conformes à la fabrication. Quatre missions, projets, réglages, autorisations des IA et contrôle prévu identiques avant l'installation, après, et après ouverture ; bases intègres. Accord MXC toujours valable et actif ; onze essais d'attaque sans IA réussis avec le moteur et le pont installés. Nouveau logo vu dans la fenêtre ; raccourci du bureau à constater par l'utilisateur. Le fichier de réglages de Codex a changé d'une ligne pendant l'ouverture : l'application ChatGPT, lancée au même moment, y renouvelle son adresse de connexion ; AI Coordinator n'y a pas écrit.

**Versions gardées depuis le 26 décembre 2026** : installateurs 1.0.0, 1.0.1, rc12, rc13, rc14, rc15 et rc16, programmes rc12 à rc15. Les autres installateurs d'essai et les programmes rc9 à rc11 cités plus haut ont été retirés, sur accord ; chacun se refabrique depuis son commit.

**Rotation des anciens programmes** : `packaging/rotation_sauvegardes.py` met de côté, de façon réversible, les copies `programme-<version>` qui s'accumulent dans `~/.ai-coordinator/sauvegardes`. Trois usages : `python packaging/rotation_sauvegardes.py` montre le plan sans rien modifier ; `appliquer` déplace les éléments prévus dans `~/.ai-coordinator/quarantaine/sauvegardes-AAAA-MM-JJ-HHMMSS`, avec un inventaire (tailles et SHA-256) ; `rendre <dossier>` remet tout en place, après avoir contrôlé chaque fichier. Règle de conservation : un `programme-<version>` n'est déplacé que si son installateur non vide est dans `dist/` et qu'il ne fait pas partie des deux versions les plus récentes ni de la version passée par `--installee` ; tout le reste (`avant-…`, compléments, fichiers, liens, noms inconnus) est gardé. L'outil ne supprime rien : la place n'est rendue au disque qu'une fois la quarantaine vidée par l'utilisateur.

**Passer à la rc15 et revenir**, application fermée, avec `~/.ai-coordinator/fabrication/bascule-rc15.py` ; chaque étape s'arrête au premier écart :
1. `sauver` : copie vérifiée des données et du programme rc14.
2. `installer 1.1.0rc15` : données comparées avant et après.
3. `retour` : rc14 remise avec tout le travail fait depuis ; `retour --origine` : avec les données d'avant. Dans les deux cas, celles de la rc15 sont gardées à part.

Défauts vus dans le programme installé, puis corrigés : fenêtre noire de Git à chaque lecture d'un projet ; écran figé une à trois secondes à l'ouverture de Projet ou de Structure.

## Limites
- Sans signature payante, Windows peut avertir au premier lancement d'un installateur téléchargé. Non observé ici : fabriqué sur place.
- Non essayé sur un autre PC, ni sur un compte sans Python.
- Git reste nécessaire. Les tests d'un projet demandent l'outil de ce projet (Python pour un projet Python).
- Mission complète depuis le programme installé : à constater sur le pilote.
