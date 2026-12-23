# Changelog

## V2.5.2 (`0.2.5.2`) — 2026-12-23

Correction strictement ciblée de la persistance de la sécurité après interruption dans `src/ai_coordinator/executor/engine.py` (aucun autre fichier de production modifié) :

- **Marqueur initial fail-closed** : `state.in_progress` est désormais persisté avant les commandes avec `cleanup_failed: False` et `cleanup_confirmed: False`.
- **Persistance immédiate de `cleanup_failed` avant génération du rapport** : dès qu'une commande retourne `cleanup_ok=False`, `in_progress["cleanup_failed"] = True`, `in_progress["cleanup_confirmed"] = False`, `in_progress["cleanup_failed_command"] = res.id` et `last_status` sont écrits sur disque via `state_store.save(state)` **avant** la sortie de boucle et **avant** tout appel à `write_report()`.
- **Blocage de la reprise automatique si le nettoyage ne peut être confirmé** : toute exécution interrompue avec `cleanup_failed=True` ou sans `cleanup_confirmed=True` (arrêt brutal `os._exit` / `SIGKILL`, exception non gérée, `KeyboardInterrupt`, échec d'écriture du rapport avant confirmation ou état hérité sans `cleanup_confirmed`) retourne `cleanup_suspended` (code de sortie `1`, zéro commande lancée) jusqu'à intervention explicite (`--force`). Les arrêts propres avec `cleanup_ok=True` restent repris normalement.
- **Tests de non-régression ajoutés (`tests/test_executor.py`, +3 tests -> 38 total)** :
  - `test_cleanup_failed_persisted_before_report_write_failure`
  - `test_brutal_interruption_blocks_auto_resume_until_force`
  - `test_unhandled_interruption_exception_marks_cleanup_failed_and_suspends`

## V2.5.1 (`0.2.5.1`) — 2026-12-23

Correction strictement ciblée de la gestion de `cleanup_ok=False` dans `src/ai_coordinator/executor/engine.py` (aucun autre fichier de production modifié) :

- **Résultat global bloqué** : tout échec de nettoyage (`res.cleanup_ok == False`) force `report["cleanup_ok"] = False` et empêche un statut `passed` (`cleanup_failed`, code de sortie `1`, ou `interrupted` avec `cleanup_ok=False` si une interruption est également survenue).
- **Interruption immédiate de la séquence** : la boucle de commandes s'arrête dès le premier `cleanup_ok=False` (`break`) ; aucune commande suivante n'est exécutée.
- **Validation du commit bloquée** : `state.last_tested_commit` n'est pas mis à jour et `state.in_progress` est conservé avec `cleanup_failed: True`.
- **Suspension de la surveillance** : `watch()` s'arrête immédiatement dès `cleanup_ok=False`, et tout appel ultérieur à `run_once()` / `watch()` sans `--force` (`force=True`) retourne `cleanup_suspended` (code de sortie `1`, zéro commande exécutée) jusqu'à intervention explicite.
- **Tests de non-régression ajoutés (`tests/test_executor.py`, +2 tests -> 35 total)** :
  - `test_cleanup_failure_aborts_sequence_blocks_validation_and_suspends`
  - `test_watch_suspends_immediately_on_cleanup_failure`

## V2.5 (`0.2.5`) — 2026-12-23
Durcissement final ciblé suite à la validation native Windows de la V2.4 (`29` réussis, `1` ignoré justifié), sans élargissement fonctionnel :

- **Rattachement au Job Object avant exécution effective (`windows_job.py`, `runner.py`)** :
  - Ajout de `spawn_in_job_suspended()` et `JobBoundProcess` utilisant `CreateProcessW(..., CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP | CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW)`.
  - `AssignProcessToJobObject` est appelé sur `pi.hProcess` **avant** `ResumeThread` (suppression complète de la fenêtre de course pré-confinement de `Popen`).
  - Comportement *fail-closed* : si `create()` ou l'assignation échoue, le processus suspendu est immédiatement terminé sans exécuter aucune instruction, tous les handles sont fermés et `status="error"` + `confinement_ok=False` + `confinement_error` sont remontés.
  - Tailles ABI x64 vérifiées : `_StartupInfoW = 104`, `_ProcessInformation = 24`, `_JobObjectBasicLimitInformation = 64`, `_IoCounters = 48`, `_JobObjectExtendedLimitInformation = 144`.
- **Fermeture des flux non bloquante (`runner.py`)** :
  - `_drain_stream()` lit via `os.read(fd)` lorsque disponible pour éviter de retenir le verrou interne de `BufferedReader`.
  - `_close_streams_nonblocking()` n'appelle plus `stream.close()` si un thread lecteur est encore vivant après `stream_join_timeout_s` (`2,0 s` par défaut) ; il marque `cleanup_ok=False` et émet un avertissement explicite.
- **Signalement explicite des échecs de confinement / nettoyage (`runner.py`, `engine.py`)** :
  - Ajout de `confinement_ok`, `confinement_error`, `cleanup_ok`, `cleanup_warnings` dans `CommandResult` et `confinement_ok`, `cleanup_ok` à la racine du rapport JSON (plus propagation vers `errors` / `warnings`).
- **Tests ajoutés (`tests/test_executor.py`, +3 tests -> 33 total)** :
  - `test_windows_job_launch_abi_and_fail_closed_mocked`
  - `test_nonblocking_stream_close_on_stuck_reader`
  - `test_windows_real_orphan_child_killed_on_early_parent_exit` (réel sous Windows, `skipTest` explicite sous Linux)

## V2.4 (`0.2.4`) — 2026-12-23
Corrections ciblées suite à la validation native Windows Python 3.14 (`27/28` en `71,50 s`) et intégration des Windows Job Objects (aucun élargissement du périmètre) :

- **Windows Job Objects (`src/ai_coordinator/executor/windows_job.py`, `runner.py`)** :
  - Nouveau module stdlib `ctypes` (`WindowsJobObject`) configurant `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` (`0x2000`) avec tailles ABI exactes vérifiées (`c_uint32` au lieu de `wintypes.DWORD`, garantissant `64 / 48 / 144` octets en 64 bits et `48 / 48 / 112` en 32 bits).
  - Attachement du PID enfant dès le lancement dans `run_allowlisted_command()`.
  - `_terminate_windows_descendants()` termine en priorité via `TerminateJobObject(handle, 1)` (y compris après sortie prématurée du parent) puis se replie sur `taskkill.exe /PID <pid> /T /F` si la création ou l'assignation du Job Object échoue.
  - Fermeture garantie du handle de processus et du handle de job en `finally:`.
- **Tests compatibles Windows sans privilèges administrateur (`tests/test_executor.py`)** :
  - Ajout de `test_refuse_windows_real_junction_without_admin` utilisant `_winapi.CreateJunction` (aucun privilège admin ni mode développeur requis sous Windows ; explicitement `skipped` sous Linux).
  - `test_refuse_symlink_executable_and_ancestor_dir` : si Windows refuse la création de lien symbolique avec `WinError 1314`, remonte explicitement un `skipTest` documenté au lieu d'échouer ou de simuler un succès.
  - Ajout de `test_windows_job_object_lifecycle_mocked` (tailles ABI, cycle de vie complet, chemin d'échec d'assignation et fermeture des handles).
  - Mise à jour de `test_windows_cleanup_called_when_parent_exits_early_mocked` (cas Job Object actif + cas repli `taskkill /T /F`).

## V2.3 (`0.2.3`) — 2026-12-23
Durcissement ciblé sans élargissement du périmètre (tous les 24 tests existants préservés) :

- **Protection contre les liens symboliques et jonctions Windows (`runner.py`)** :
  - `_is_reparse_point()` détecte liens symboliques, `Path.is_junction()` (Python 3.12+) et `FILE_ATTRIBUTE_REPARSE_POINT` (NTFS via `os.lstat`).
  - `_resolve_argv()` inspecte chaque dossier ancêtre entre `repo_path` et l'exécutable relatif et refuse toute jonction ou lien symbolique pointant ailleurs.
  - Tout exécutable lien symbolique / point de reanalyse est refusé **sauf** un vrai binaire `.../bin/python*` de venv POSIX accompagné d'un fichier régulier `pyvenv.cfg` et pointant vers l'interpréteur courant, son `base_prefix` ou un dossier système standard (`/usr/bin`, `/usr/local/bin`, `/opt/homebrew/bin`).
- **Arrêt des enfants orphelins après sortie prématurée du parent (`runner.py`)** :
  - Ajout de `_cleanup_orphan_children()` appelé systématiquement lorsque le parent se termine sans timeout ni interruption :
    - Sous POSIX : vérifie si le groupe de processus dédié (`start_new_session=True`) contient encore des survivants, envoie `SIGTERM` puis `SIGKILL` après court délai.
    - Sous Windows : invoque `_kill_windows_tree(proc.pid)` (`taskkill.exe /PID <pid> /T /F`).
- **Tests de régression ajoutés (`tests/test_executor.py`, +4 tests -> 28 total)** :
  - `test_refuse_symlink_executable_and_ancestor_dir`
  - `test_refuse_windows_junction_and_reparse_point_mocked`
  - `test_orphan_child_killed_when_parent_exits_early`
  - `test_windows_cleanup_called_when_parent_exits_early_mocked`
- **Documentation (`docs/EXECUTOR_LOCAL_WINDOWS.md`)** :
  - Section dédiée sur les limites réelles d'isolation (TOCTOU, droits OS identiques sans sandbox, limite de `taskkill /T` après sortie du parent sans Job Object, périmètre venv POSIX autorisé).

## V2.2 (`0.2.2`) — 2026-12-23
Corrections de portabilité Windows suite à la validation native Windows / Python 3.14 (`20/23` en `24,44 s`), plus un défaut réel découvert en testant un vrai `.venv` POSIX :

- **Tests — Exécutable relatif réel (`tests/test_executor.py`)** :
  - `test_relative_executable_resolved_inside_repo` crée désormais un vrai environnement virtuel local via `venv.EnvBuilder(with_pip=False)` (`.venv\Scripts\python.exe` sous Windows, `.venv/bin/python` sous POSIX), ignoré via `.gitignore`, au lieu d'un script `#!/bin/sh` non exécutable par `CreateProcess` sous Windows.
- **Tests — Vérification de vie non destructive sous Windows (`tests/test_executor.py`)** :
  - Remplacement de `os.kill(pid, 0)` (qui provoquait `WinError 11` sous Windows) par `_windows_pid_alive()` basé sur `OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, ...)` + `WaitForSingleObject(handle, 0)` avec `argtypes`/`restype` typés, fermeture garantie par `CloseHandle` en `finally:`, et gestion explicite de `ERROR_INVALID_PARAMETER` (`False`), `ERROR_ACCESS_DENIED` (`True`), `WAIT_OBJECT_0` (`False`), `WAIT_TIMEOUT` (`True`), `WAIT_FAILED` (`OSError`) et erreurs inattendues (`OSError`).
  - Ajout de `test_windows_pid_alive_branches_mocked` couvrant chacune de ces branches et la fermeture du handle.
- **Tests — Nettoyage portable (`tests/test_executor.py`)** :
  - `_force_cleanup_pids()` n'appelle plus `signal.SIGKILL` sous Windows (absent de ce module) : utilise `_kill_windows_tree(pid)` (`taskkill.exe /PID <pid> /T /F`) avec repli `OpenProcess(PROCESS_TERMINATE)` + `TerminateProcess` + `CloseHandle`. `os.kill(pid, signal.SIGKILL)` conservé sous POSIX.
- **Production — Défaut réel corrigé (`src/ai_coordinator/executor/runner.py`)** :
  - `_resolve_argv()` utilisait `.resolve()`, ce qui déréférençait les liens symboliques légitimes d'un vrai venv POSIX (ex. `.venv/bin/python -> /usr/bin/python3.11`) et les refusait à tort comme « hors du dépôt ». Remplacé par `os.path.abspath()` qui bloque toujours toute évasion `..` tout en acceptant le vrai exécutable `.venv`.

## V2.1 (`0.2.1`) — 2026-12-23
Correction ciblée des deux courses de synchronisation relevées par l'audit indépendant V2 (Linux / Python 3.13), sans modification du code de production ni des protections V2 :

- **Cause racine** :
  - `test_command_timeout_kills_process_tree` : `timeout_s=0.5` pouvait expirer avant la fin du démarrage des deux interpréteurs Python (parent + petit-fils) et l'écriture de `child_timeout.pid`.
  - `test_graceful_stop_kills_tree_and_resumes` : `threading.Timer(0.4, ex.request_stop)` se déclenchait aveuglément avant la fin des étapes Git + démarrage du petit-fils.
- **Correction (`tests/test_executor.py`)** :
  - Ajout de `_build_tree_script()` où le processus **petit-fils lui-même** écrit un signal JSON atomique (`parent_pid`, `child_pid` via `.tmp` + `os.replace()`).
  - Ajout de `_wait_for_ready_json()` (attente bornée `10 s`, sortie immédiate si le thread meurt), vérification explicite que parent et enfant sont vivants avant timeout/interruption, et `_wait_for_exit()` sur les **deux** PIDs.
  - Suppression du `threading.Timer(0.4)` aveugle : `ex.request_stop()` est déclenché uniquement après confirmation du démarrage du petit-fils.
  - `timeout_s` porté à `2.5 s` (toujours >10× inférieur au `sleep(30)` de l'enfant) pour éviter un timeout avant démarrage sous charge CPU.
  - Nettoyage garanti dans `finally:` (`_force_cleanup_pids()`) afin qu'aucun processus orphelin ne survive en cas d'échec d'assertion.
  - Toutes les assertions et toutes les protections V2 sont strictement préservées.

## V2 (`0.2.0`) — 2026-12-23
Corrections ciblées à partir de la V1 (aucune réécriture globale, aucune nouvelle fonctionnalité métier ni interface graphique) :

- **Arrêt complet des processus enfants sous Windows (`runner.py`)** :
  - Après `CTRL_BREAK_EVENT` et expiration de `graceful_stop_s` (ou même si le parent sort tôt), appel à `taskkill.exe /PID <pid> /T /F` (chemin `System32\taskkill.exe`, `shell=False`, `CREATE_NO_WINDOW`) avec repli sur `proc.kill()`.
  - Conservation de `os.killpg(..., SIGTERM/SIGKILL)` sous POSIX.
  - Résolution explicite des exécutables relatifs contenant un séparateur (ex. `.venv\Scripts\python.exe`) par rapport à `cwd` tout en garantissant le confinement dans `repo_path`.
- **Mémoire bornée en continu (`runner.py`, `engine.py`)** :
  - Remplacement de `stream.read()` non borné par un tampon circulaire en octets `_BoundedTailBuffer` lisant par blocs de `4096` octets.
  - Exposition de `stdout_truncated`, `stderr_truncated`, `stdout_bytes`, `stderr_bytes` dans les rapports.
  - Bornage de la liste `outcomes` retournée en mémoire par `watch()` à `config.max_history`.
- **Vérification du commit avant et après les tests (`git_ops.py`, `engine.py`)** :
  - Ajout de `GitSnapshot` et `inspect_repo_state()`.
  - Enregistrement de `commit_before`, `commit_after`, `branch_after`, `concurrent_change_detected` et `repo_dirty_after_tests`.
  - En cas de mutation concurrente de `HEAD` ou de la branche pendant les tests : statut `concurrent_change` (code de sortie `4`) et refus de marquer le commit comme testé.
- **Isolation anti-automodification et autorisation explicite (`config.py`, `cli.py`)** :
  - Refus si `state_dir`, `reports_dir`, `config_path` ou le code de l'exécuteur lui-même (`EXECUTOR_PACKAGE_DIR`) se trouvent dans `repo_path` (comparaison normalisée insensible à la casse sous Windows via `os.path.normcase`).
  - Ajout du champ obligatoire `allowed_repos` : tout `repo_path` non listé explicitement est refusé (`ConfigError`).
- **Configuration Windows (`executor.example.toml`)** :
  - Adaptée à Windows avec `.venv\Scripts\python.exe -m pytest -q`, `allowed_repos` et chemins isolés.
- **Documentation (`docs/EXECUTOR_LOCAL_WINDOWS.md`)** :
  - Risques d'exécution automatique de code distant détaillés, règles d'isolation et distinction explicite des validations Linux vs Windows.

## V1 (`0.1.0`) — 2026-12-23
- Première version autonome de l'exécuteur local (stdlib Python 3.12+, verrou `msvcrt`/`fcntl`, Git `ff-only`, CLI manuelle par défaut / `--watch` explicite, rapports JSON atomiques avec masquage des jetons).
