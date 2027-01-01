# AI Coordinator — Interface graphique Windows V0.3 (PySide6)

> Archive historique : ne constitue pas un chantier actif ni la spécification actuelle. Voir [ROADMAP](../ROADMAP.md) et [TASKS](../../TASKS.md).


> Document historique, remplacé par [UX_UI_V1.md](../UX_UI_V1.md).

Version autonome **0.3.0** de l'interface native Windows d'AI Coordinator, conforme à la direction artistique V0.3 validée (`graphite mat + filets 1 px + divulgation progressive + honnêteté métier`).

## 1. Nouveautés visuelles et ergonomiques V0.3

- **Fond graphite mat texturé (`#121417`)** : `GraphiteCanvas` génère de façon procédurale un micro-grain minéral organique non répétitif (`alpha 2 %–3 %`), mis en cache par taille de fenêtre (aucune tuile visible, aucun asset externe).
- **Palette sobre et contrastes maîtrisés** :
  - `bg_canvas`: `#121417`, `bg_sidebar`: `#0E1013` (`200 px`), `bg_input`: `#0F1115`, `bg_selection`: `#1A1F27`
  - `hairline`: `#242931`, `hairline_input`: `#2B313B`
  - `text_primary`: `#ECEFF3`, `text_secondary`: `#8F98A6`, `text_muted`: `#626A78`
  - `accent`: `#6B9BF2` (hover `#7DA9F5`, pressed `#5686DF`)
  - `status_ok`: `#3FB984`, `status_alert`: `#E06C75`, `status_wait`: `#D4A754`
- **Réduction drastique des encadrements** : un seul bloc encadré sur l'accueil (`IntentCard`). Toutes les autres sections reposent sur l'espace négatif et des filets horizontaux de `1 px`.
- **Barre latérale constante** : 6 libellés français homogènes sur chaque écran (`Accueil`, `Projets`, `Qualité et rapports`, puis `À raccord.` → `Cadrage`, `Agents`, `Catalogue`), icônes filaires `QPainter` (`15 px`, trait `1.3 px` HiDPI) et indicateur actif `2 px` `#6B9BF2`.
- **Honnêteté métier sur l'accueil** :
  - Séparation explicite entre **Préparation technique** (`TechnicalReadinessSummary`) et **Avancement métier** (`BusinessProgressSummary` → `Non raccordé`).
  - Lorsqu'aucun projet n'est analysé : aucun pourcentage fictif et remplacement de *« Aucun blocage détecté »* par *« Analyse requise avant de vérifier les blocages. »*
- **Divulgation progressive** : `Priorités`, `Blocages`, `Agents et quotas` et `Détails techniques` repliés par défaut (`DisclosureRow`), avec auto-ouverture uniquement en cas de suspension ou blocage réel.
- **Écran `Qualité et rapports` ouvert** : séparation maître-détail par un unique filet vertical, onglets soulignés (`Résumé`, `Détails techniques`, `JSON brut`), résumé typographique aligné et traces techniques repliées.

## 2. Acquis fonctionnels préservés

- Gestion locale des projets (`projects.json` hors des dépôts Git surveillés), persistance du dernier projet sélectionné et des brouillons d'intention par projet.
- Réutilisation directe d'`ai_coordinator.executor` via `ExecutorAdapter` (aucune duplication du moteur).
- Exécution non bloquante (`QThread` + `TaskWorker` + `StoppableTaskController`).
- Confirmation explicite obligatoire avant toute reprise forcée (`force_resume`).
- Séparation stricte UI / logique métier vérifiée par AST.
- Modules non raccordés (`Cadrage`, `Agents`, `Catalogue`) affichés honnêtement sans simulation.

## 3. Police Manrope hors ligne (Windows)

Aucun binaire de police n'est embarqué dans l'archive. Pour activer `Manrope` sans réseau, placez les fichiers `.ttf` ou `.otf` (`Manrope-Regular.ttf`, `Manrope-Medium.ttf`, `Manrope-SemiBold.ttf`) dans :

- `src/ai_coordinator_gui/assets/fonts/` **ou**
- `%LOCALAPPDATA%\AI-Coordinator-GUI\fonts\`

À défaut, l'interface utilise automatiquement une police de repli propre (`Segoe UI Variable`, `Segoe UI`, `Inter`, `Liberation Sans`).

## 4. Installation et lancement sous Windows

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e .[gui]
# Ajoutez le dossier source de l'exécuteur V2.5.2 à PYTHONPATH pour activer le moteur local
$env:PYTHONPATH = "C:\chemin\vers\ai-coordinator-executor\src"
python -m ai_coordinator_gui
```

## 5. Résultats des vérifications

- **Exécutés sous Linux (Python 3.11, sans PySide6)** :
  - Tests unitaires métier, contrats V0.3, thème QSS, AST séparation UI/métier, intégration exécuteur V2.5.2.
  - Vérification `ast.parse` et `compileall` sur tous les fichiers Python.
  - Vérification du code de sortie propre (`2`) lorsque `PySide6` est absent.
- **À valider localement sous Windows avec PySide6 installé** :
  - Rendu visuel HiDPI du micro-grain graphite (`GraphiteCanvas`), de la typographie Manrope, des icônes `15 px`, du maître-détail `Qualité et rapports` et des transitions `fade_in`.
  - Tests PySide6 `offscreen` (`test_pyside6_main_window_offscreen` et `test_v03_window_offscreen_smoke`).
