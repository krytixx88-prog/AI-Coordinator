# Exécuteur local automatisé pour Windows (`AI Coordinator`) — V2.5 (`0.2.5`)

## Contexte et périmètre
Module autonome, réutilisable et **100 % bibliothèque standard Python 3.12+**, conçu pour surveiller une branche Git configurée (par défaut `developpement`), vérifier sa propreté, récupérer uniquement les mises à jour **fast-forward**, exécuter une liste blanche locale de commandes de tests et produire un rapport JSON structuré.

- Aucune interface graphique ni communication inter-agents / ChatGPT dans ce lot.
- Aucun push, aucune suppression, aucune installation automatique, aucun changement de branche, aucun `reset`/`clean`/`rebase`.
- **Accès GitHub** : le dépôt privé `krytixx88-prog/AI-Coordinator` reste inaccessible sans authentification depuis cet environnement (`HTTP 404` non authentifié). Aucun fichier du cadrage intelligent ni du catalogue SubQ n'est modifié.

## Risque lié à l'exécution automatique de code distant
> **Avertissement de sécurité essentiel** : même avec `shell=False`, les hooks Git désactivés et une liste blanche `[[commands]]`, exécuter `.venv\Scripts\python.exe -m pytest -q` (ou `unittest`) sur un commit récupéré depuis GitHub **exécute du code arbitraire** présent dans le dépôt (imports, `conftest.py`, fixtures, modules testés).

Mesures de mitigation intégrées en V2 :
1. **Autorisation explicite (`allowed_repos`)** : l'exécuteur refuse de démarrer si `allowed_repos` est vide ou si `repo_path` n'y figure pas explicitement (comparaison absolue normalisée Windows/POSIX).
2. **Isolation stricte** : `config_path`, `state_dir`, `reports_dir` **et le code de l'exécuteur lui-même** doivent résider **hors** de `repo_path` afin d'éviter toute automodification lors d'un `fast-forward` ou par un test.
3. **Mode manuel par défaut** : la surveillance continue `--watch` exige une activation explicite.
4. **Hooks Git désactivés** (`allow_hooks = false`) et sous-modules non récursifs (`submodule.recurse=false`).
5. **Recommandations d'exploitation Windows** :
   - Installer l'exécuteur dans un répertoire dédié hors dépôt (ex. `C:\Tools\ai-coordinator-executor\`).
   - Protéger la branche `developpement` sur GitHub (revue obligatoire avant fusion).
   - Ne pas exposer de jetons GitHub ou de secrets sensibles dans l'environnement transmis aux tests (`env_allowlist` vide par défaut).
   - Utiliser idéalement un compte Windows standard dédié (non administrateur) pour la surveillance continue.

## Arborescence livrée (V2 — `0.2.0`)
```text
CHANGELOG.md
executor.example.toml
pyproject.toml
docs/EXECUTOR_LOCAL_WINDOWS.md
src/ai_coordinator/executor/
  __init__.py      # Exports publics (incl. GitSnapshot, inspect_repo_state)
  __main__.py      # Point d'entrée python -m ai_coordinator.executor
  config.py        # Chargement TOML/JSON + allowed_repos + isolation anti-automodification
  git_ops.py       # Lecture, vérif branche/propreté, fetch, merge --ff-only, inspect_repo_state
  lock.py          # Verrou exclusif multiplateforme (msvcrt Windows / fcntl POSIX)
  state.py         # Persistance atomique state.json + reprise après interruption
  runner.py        # Tampon circulaire borné + arrêt d'arbre (taskkill /T /F sous Windows)
  report.py        # Écriture atomique des rapports JSON + masquage de jetons
  engine.py        # LocalExecutor (vérif commit avant/après, mémoire watch() bornée)
  cli.py           # CLI argparse (mode manuel par défaut)
tests/
  test_executor.py # Suite complète sur dépôts Git temporaires isolés
```

## Utilisation sous Windows (PowerShell)
1. Copier le dossier de l'exécuteur **hors** du dépôt surveillé (ex. `C:\Tools\ai-coordinator-executor\`).
2. Copier `executor.example.toml` vers `C:\Users\REBEL\.ai-coordinator\executor.toml` et vérifier `repo_path`, `allowed_repos`, `state_dir`, `reports_dir` et `.venv\Scripts\python.exe -m pytest -q`.
3. Valider la configuration :
   ```powershell
   $env:PYTHONPATH = "C:\Tools\ai-coordinator-executor\src"
   py -3.12 -m ai_coordinator.executor --config "C:\Users\REBEL\.ai-coordinator\executor.toml" --check-config
   ```
4. **Exécution manuelle (par défaut)** :
   ```powershell
   py -3.12 -m ai_coordinator.executor --config "C:\Users\REBEL\.ai-coordinator\executor.toml"
   ```
5. **Surveillance continue (activation explicite)** :
   ```powershell
   py -3.12 -m ai_coordinator.executor --config "C:\Users\REBEL\.ai-coordinator\executor.toml" --watch --interval 60
   ```
   Arrêt propre par `Ctrl+C` (`SIGINT` / `SIGBREAK` / `SIGTERM`).

## Codes de sortie CLI
- `0` : succès (`passed`), déjà testé, à jour ou `dry_run_clean`
- `1` : échec d'une commande de test, timeout ou erreur technique
- `2` : erreur de configuration (incl. dépôt non autorisé / isolation violée) ou arguments invalides
- `3` : ignoré par sécurité (mauvaise branche, dépôt sale, historique divergé, local en avance, verrou actif)
- `4` : changement concurrent détecté (`commit_before != commit_after` ou branche changée pendant les tests)
- `130` : arrêt propre / interruption sur signal

## Détection de changement concurrent & mémoire bornée
- **Avant et après les tests** : `commit_before` et `commit_after` (ainsi que `branch_after`) sont relevés via `inspect_repo_state()`. Toute divergence pendant les tests déclenche `status = "concurrent_change"`, `concurrent_change_detected = true`, code `4`, et empêche de marquer le commit comme testé. Si des fichiers sont laissés modifiés/non suivis après les tests, `repo_dirty_after_tests = true` est signalé en avertissement sans rien effacer.
- **Sorties bornées en RAM** : `_BoundedTailBuffer` lit les flux par blocs de `4096` octets et ne conserve en mémoire que les derniers `max_output_bytes` octets, avec `stdout_truncated`/`stderr_truncated` et `stdout_bytes`/`stderr_bytes`.
- **Surveillance continue bornée** : `watch()` conserve en mémoire au maximum `config.max_history` objets `ExecutionOutcome`.

## Validations réalisées vs restant à valider sous Windows

### Validé sur Linux (dépôts Git temporaires isolés, Python 3.11.2, Git 2.34.1)
- Chargement TOML/JSON, `executor.example.toml` Windows valide syntaxiquement.
- Refus : `allowed_repos` manquant/non concordant, `config_path` / `state_dir` / `reports_dir` / code exécuteur dans `repo_path`, interpréteurs shell interdits, évasion `cwd`, clés inconnues, fichier injecté via GitHub.
- Sécurité Git : `fast-forward`, déduplication, relance si changement de commandes, mauvaise branche sans switch, dépôt sale intact, historique divergé sans force, local en avance sans revert, `dry-run` sans écriture, hooks désactivés.
- Exécution : échec + masquage jetons, timeout, **arrêt réel de processus petit-fils** (timeout et interruption), **sorties massives (4 Mo) bornées en mémoire**, résolution d'exécutable relatif dans `repo_path`.
- Concurrence & reprise : verrou exclusif, arrêt propre + reprise après interruption, **détection de changement concurrent de `HEAD` pendant les tests (`concurrent_change`, code `4`)**.
- Surveillance continue : détection nouveau commit, **mémoire bornée (`outcomes` plafonné à `max_history`)**, CLI (`--check-config`, `--json`, `--status`).
- Chemin Windows `taskkill.exe /PID <pid> /T /F` : validé par **test unitaire simulé** (mock `os.name == "nt"` + `subprocess.run`).

### Non réalisable ici — à valider sous Windows 10/11 + Python 3.12+
- Exécution native de `taskkill.exe /PID <pid> /T /F` sur un vrai arbre de processus `pytest` (parent + workers) après timeout et `Ctrl+C` (`SIGBREAK`/`CTRL_BREAK_EVENT`).
- Exécution native de `msvcrt.locking` entre deux processus PowerShell concurrents.
- Exécution réelle de `.venv\Scripts\python.exe -m pytest -q` avec chemins Windows contenant des espaces ou lettres de lecteur différentes (`C:\` vs `c:\`).
- Comportement natif de `core.hooksPath=NUL` avec Git for Windows et authentification Git Credential Manager non interactive.

## Résultats mesurés (V2)
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **23 / 23 tests réussis en `6,651 s`** (zéro avertissement, zéro `ResourceWarning`).
- Audit statique (`grep` sur `src/`) : aucune occurrence de `shell=True`, `push`, `reset`, `clean`, `checkout`, `switch`, `rebase`, `pip install`.
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.

## Résultats mesurés (V2.1)
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **23 / 23 tests réussis en `8,356 s`** (zéro avertissement, zéro `ResourceWarning`).
- Stress ciblé (5 exécutions consécutives de `test_command_timeout_kills_process_tree` et `test_graceful_stop_kills_tree_and_resumes`) : **5 / 5 OK**.
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- À confirmer par l'audit externe : rejouer les 23 tests sous **Linux / Python 3.13** puis sous **Windows 10/11 + Python 3.12+**.

## Résultats mesurés (V2.2)
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement réellement testé ici : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **24 / 24 tests réussis en `8,261 s`** (zéro avertissement, zéro `ResourceWarning`).
- Audit statique (`grep` sur `src/`) : aucune occurrence de `shell=True`, `push`, `reset`, `clean`, `checkout`, `switch`, `rebase`, `pip install`.
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- **Non re-exécuté sous Windows ici** : les branches Win32 (`_windows_pid_alive`, `_windows_force_terminate_pid`, `taskkill.exe`) sont testées par simulation (mocks) sous Linux et doivent être revalidées nativement sous **Windows / Python 3.14**.

## Limites réelles d'isolation (V2.3)
- **Course TOCTOU (Time-Of-Check / Time-Of-Use)** : les contrôles de liens symboliques et jonctions NTFS sont effectués juste avant le lancement du sous-processus. Ils bloquent efficacement les liens statiques présents dans le dépôt, mais ne peuvent pas empêcher un processus concurrent disposant des mêmes droits OS de remplacer un chemin entre la vérification et l'exécution.
- **Absence de bac à sable OS** : un test exécuté (`pytest` / `unittest`) s'exécute avec les mêmes droits Windows/POSIX que l'utilisateur lançant l'exécuteur. `allowed_repos`, l'isolation de `config`/`state`/`reports`/code exécuteur et le filtrage d'environnement réduisent la surface de risque mais ne remplacent ni un compte utilisateur restreint dédié ni un conteneur/VM.
- **Arbre de processus Windows après sortie prématurée du parent** : `_cleanup_orphan_children()` invoque `taskkill.exe /PID <pid> /T /F`, ce qui nettoie les enfants encore rattachés au PID parent. Toutefois, sous Windows, si le parent est déjà terminé et qu'un petit-fils s'est détaché de la hiérarchie de processus, `taskkill /T` peut ne plus le cibler (seul un *Windows Job Object* garantit l'arrêt kernel dans ce cas extrême).
- **Périmètre des venv POSIX autorisés** : seuls les liens symboliques `.../bin/python*` adossés à un fichier régulier `pyvenv.cfg` et visant l'interpréteur courant, son `base_prefix` ou `/usr/bin`, `/usr/local/bin`, `/opt/homebrew/bin` sont acceptés. Les installations Python dans des emplacements hors standard seront refusées par précaution.

## Résultats mesurés (V2.3)
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement réellement testé ici : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **28 / 28 tests réussis en `9,250 s`** (zéro avertissement, zéro `ResourceWarning`).
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- **Non re-exécuté sous Windows ici** : les nouvelles vérifications Win32 (`FILE_ATTRIBUTE_REPARSE_POINT` / jonctions et cleanup sur sortie prématurée) sont couvertes par mocks sous Linux et restent à revalider nativement sous **Windows / Python 3.14**.

## Windows Job Objects (V2.4)
- `WindowsJobObject` (`src/ai_coordinator/executor/windows_job.py`) utilise `CreateJobObjectW`, `SetInformationJobObject(JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)`, `AssignProcessToJobObject` et `TerminateJobObject` pour terminer tous les descendants au niveau noyau Windows (y compris après sortie prématurée du parent ou crash de l'exécuteur).
- **Limite connue liée à `subprocess.Popen`** : `Popen` n'exposant pas `hThread`, une très courte fenêtre existe entre la création du processus parent et `AssignProcessToJobObject`. En cas d'échec de création ou d'assignation du Job Object, le repli `taskkill.exe /PID <pid> /T /F` reste actif. (Éliminer totalement cette micro-fenêtre demanderait d'appeler directement `CreateProcessW` avec `CREATE_SUSPENDED` + `ResumeThread`.)

## Résultats mesurés (V2.4)
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement réellement testé ici : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **30 tests exécutés : 29 réussis, 1 ignoré explicitement (`test_refuse_windows_real_junction_without_admin`, réservé à Windows NTFS)** en **`9,278 s`** (zéro avertissement, zéro `ResourceWarning`).
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- Audit statique (`grep` sur `src/`) : **propre** (aucun `shell=True`, `push`, `reset`, `clean`, `checkout`, `switch`, `rebase`, `pip install`).
- **Non exécuté sous Windows ici** : la validation native de `WindowsJobObject` (sur un vrai arbre `pytest` / parent terminé prématurément) et de la jonction NTFS réelle (`_winapi.CreateJunction`) reste à effectuer sous **Windows / Python 3.14**.

## Confinement pré-exécution & limites résiduelles (V2.5)
- **Zéro fenêtre de course au démarrage Windows** : `spawn_in_job_suspended()` crée le processus avec `CREATE_SUSPENDED`, rattache le handle au Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`), puis appelle `ResumeThread`. Tout échec de confinement échoue fermé (`confinement_ok = false`, processus suspendu terminé avant la moindre instruction).
- **Fermeture non bloquante des flux** : si un descendant hors Job Object (ex. courtier externe WMI/COM/planificateur) conserve un pipe `stdout`/`stderr` ouvert, `_close_streams_nonblocking()` n'appelle pas un `stream.close()` bloquant ; il rend immédiatement la main avec `cleanup_ok = false` et un avertissement explicite.
- **Limites résiduelles** :
  - Les tests exécutés dans le dépôt disposent toujours des privilèges du compte Windows/POSIX courant (l'exécuteur n'est pas un bac à sable OS / AppContainer / VM).
  - La validation native sous Windows 10/11 + Python 3.14 de `spawn_in_job_suspended()` et de `test_windows_real_orphan_child_killed_on_early_parent_exit` doit être rejouée hors de cet environnement Linux.
  - Si l'exécuteur lui-même reçoit `CREATE_NO_WINDOW`, `GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT)` peut ne pas atteindre un enfant sans console : `TerminateJobObject` assure alors l'arrêt complet dès expiration de `graceful_stop_s`.

## Résultats mesurés (V2.5)
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement réellement testé ici : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **33 tests exécutés : 31 réussis, 2 ignorés explicitement** (`test_refuse_windows_real_junction_without_admin`, `test_windows_real_orphan_child_killed_on_early_parent_exit`, réservés à Windows natif) en **`10,363 s`** (zéro avertissement, zéro `ResourceWarning`).
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- Audit statique (`grep` sur `src/`) : **propre** (aucun `shell=True`, `push`, `reset`, `clean`, `checkout`, `switch`, `rebase`, `pip install`).
- **Non exécuté sous Windows ici** : aucune validation Windows V2.5 n'a été simulée comme réelle.

## Résultats mesurés (V2.5.1)

- Périmètre corrigé : uniquement `src/ai_coordinator/executor/engine.py` (gestion fail-closed de `cleanup_ok=False` : blocage de `passed`, arrêt des commandes suivantes, non-validation du commit et suspension de la surveillance jusqu'à `--force`).
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement réellement testé ici : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **35 tests exécutés : 33 réussis, 2 ignorés explicitement** (`test_refuse_windows_real_junction_without_admin`, `test_windows_real_orphan_child_killed_on_early_parent_exit`, réservés à Windows natif) en **`10,772 s`** (zéro avertissement, zéro `ResourceWarning`).
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- **Non exécuté sous Windows ici** : aucune validation Windows V2.5.1 n'a été simulée comme réelle.

## Résultats mesurés (V2.5.2)

- Périmètre corrigé : uniquement `src/ai_coordinator/executor/engine.py` (persistance immédiate de `cleanup_failed` avant `write_report()`, `cleanup_confirmed=False` à l'entrée et sur toute interruption/exception non confirmée, suspension automatique `cleanup_suspended` jusqu'à `--force`).
- Commande : `python3 -W error -m unittest discover -s tests -p 'test_*.py' -v`
- Environnement réellement testé ici : **Linux, Python 3.11.2, Git 2.34.1**
- Résultat : **38 tests exécutés : 36 réussis, 2 ignorés explicitement** (`test_refuse_windows_real_junction_without_admin`, `test_windows_real_orphan_child_killed_on_early_parent_exit`, réservés à Windows natif) en **`11,932 s`** (zéro avertissement, zéro `ResourceWarning`).
- Compilation syntaxique (`python3 -m compileall -q src tests`) : **OK**.
- **Non exécuté sous Windows ici** : aucune validation Windows V2.5.2 n'a été simulée comme réelle.
