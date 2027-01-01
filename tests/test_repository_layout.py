"""Non-régression du rangement : ressources, modules, scripts et périmètre de tests."""
import importlib
import os
import subprocess
import sys
from pathlib import Path


from ai_coordinator_paths import ROOT, runtime_paths, resource_root


def test_source_modules_and_data_use_the_new_layout():
    for name, relative in (
        ('coordinator', 'src/coordinator/coordinator.py'),
        ('agents', 'src/coordinator/agents.py'),
        ('ressources', 'src/coordinator/ressources.py'),
        ('catalogue', 'src/coordinator/catalogue.py'),
        ('mxc', 'src/security/mxc.py'),
        ('enclosure', 'src/security/enclosure.py'),
        ('workspace', 'src/core/workspace.py'),
        ('framing', 'src/audit/framing.py'),
    ):
        assert Path(importlib.import_module(name).__file__).resolve() == ROOT / relative
    import ressources
    import catalogue
    assert ressources.FICHIER == ROOT / 'ressources_ia.json'
    assert ressources.referentiel()['version'] == 1
    assert catalogue.DOCUMENTE == ROOT / 'docs/VEILLE_OUTILS.md'
    assert catalogue.DOCUMENTE.is_file()
    assert (ROOT / 'src/coordinator/relay.py').is_file()
    assert all(path.is_dir() for path in runtime_paths())


def test_frozen_resources_keep_the_bundle_root(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, '_MEIPASS', str(tmp_path), raising=False)
    assert resource_root() == tmp_path


def test_windows_packaging_and_local_launcher_use_moved_sources():
    spec = (ROOT / 'packaging/ai_coordinator.spec').read_text(encoding='utf-8')
    assert 'runtime_paths(racine)' in spec
    assert '"src" / "coordinator" / "relay.py"' in spec
    assert 'activate(racine)' in spec
    assert 'src\\coordinator' in (ROOT / 'Lancer AI Coordinator.cmd').read_text()
    assert 'src\\coordinator' in (ROOT / 'installer.ps1').read_text()


def test_direct_tool_entrypoints_without_installed_pythonpath(tmp_path):
    env = {**os.environ}
    env.pop('PYTHONPATH', None)
    from orchestrator import RunStore
    RunStore(tmp_path / 'missions.db')
    commands = [('src/coordinator/ressources.py',),
                ('src/audit/veille.py', '--help'),
                ('src/core/telemetrie.py', str(tmp_path))]
    if sys.platform == 'win32':
        commands.append(('src/security/health.py', '--help'))
    for args in commands:
        result = subprocess.run([sys.executable, *args], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, (args, result.stderr)


def test_the_command_of_the_application_names_the_tests_it_collects():
    """Un « -q » de plus dans pytest.ini masque les identifiants, et un faux mot de passe dans un nom d'essai est masqué à la
    lecture : dans les deux cas, les groupes parallèles se replient en série."""
    from ai_coordinator.executor.report import redact_secrets
    import groupes
    done = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--rootdir=.', '-p', 'no:cacheprovider', '--collect-only'],
                          cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                          env={**os.environ, 'PYTHONUTF8': '1'}, timeout=300)
    ids = groupes.collected_ids(done.stdout)
    assert ids and ids == [redact_secrets(i) for i in ids], done.stdout[-500:] + done.stderr[-500:]
