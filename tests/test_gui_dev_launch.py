"""Le mode source ne doit jamais utiliser implicitement le profil de production."""
import pytest
from ai_coordinator_gui import app


def test_development_requires_an_explicit_profile(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "default_data_dir", lambda: tmp_path)
    with pytest.raises(SystemExit) as exc:
        app.main(["--development"])
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        app.main(["--development", "--projects-store", str(tmp_path / "autre-registre.json")])
    assert exc.value.code == 2


def test_development_is_source_only(monkeypatch, tmp_path):
    monkeypatch.setattr(app.sys, "frozen", True, raising=False)
    with pytest.raises(SystemExit) as exc:
        app.main(["--development", "--projects-store", str(tmp_path / "recette.json")])
    assert exc.value.code == 2


def test_preview_requires_development_and_an_isolated_profile(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "default_data_dir", lambda: tmp_path)
    for args in (["--preview"], ["--development", "--preview"],
                 ["--development", "--preview", "--projects-store", str(tmp_path / "production.json")]):
        with pytest.raises(SystemExit) as exc:
            app.main(args)
        assert exc.value.code == 2


def test_preview_never_restarts_background_automation_when_closing_fails():
    from types import SimpleNamespace
    from unittest.mock import Mock
    from ai_coordinator_gui.main_window import MainWindow
    window = SimpleNamespace(_vm=SimpleNamespace(coordination=object()), _resume_timer=Mock(), _preview=True)
    # The same guard is used at startup and when closing is postponed.
    MainWindow._start_resume_timer(window)
    MainWindow._start_resume_timer(window)
    window._resume_timer.start.assert_not_called()
    window._preview = False
    MainWindow._start_resume_timer(window)
    window._resume_timer.start.assert_called_once()


def test_windows_development_launcher_probes_qt_and_profile_without_gui(tmp_path):
    import os
    from pathlib import Path
    import shutil
    import subprocess
    import venv
    if os.name != 'nt':
        pytest.skip('Windows launcher')
    root = tmp_path/'source checkout'
    script = root/'scripts'/'Lancer developpement.cmd'
    script.parent.mkdir(parents=True)
    original = Path(__file__).resolve().parents[1]/'scripts'/'Lancer developpement.cmd'
    shutil.copyfile(original, script)
    local = tmp_path/'local appdata'
    project_venv = root/'.venv'
    installed_venv = local/'AI-Coordinator-GUI'/'venv'
    for folder in (project_venv, installed_venv):
        venv.EnvBuilder(with_pip=False).create(folder)
    def give_qt(folder):
        # A tiny importable contract double; no GUI application is launched.
        package = folder/'Lib'/'site-packages'/'PySide6'
        package.mkdir()
        (package/'__init__.py').write_text('', encoding='utf8')
        (package/'QtWidgets.py').write_text('class QApplication: pass\n', encoding='utf8')
    give_qt(installed_venv)
    profile = tmp_path/'isolated profile'
    env = dict(os.environ, LOCALAPPDATA=str(local), AIC_DEV_PROFILE=str(profile), AIC_DEV_PREVIEW='1')
    env.pop('AIC_DEV_PYTHON', None)
    def probe():
        return subprocess.run(['cmd.exe','/d','/c','call',str(script),'--probe'],
                              env=env, capture_output=True, text=True, timeout=15)
    result = probe()
    assert result.returncode == 0, (result.stdout,result.stderr)
    assert 'PYTHONW='+str(installed_venv/'Scripts'/'pythonw.exe') in result.stdout
    assert 'PROFILE='+str(profile) in result.stdout and not profile.exists()
    give_qt(project_venv)
    result = probe()
    assert result.returncode == 0 and 'PYTHONW='+str(project_venv/'Scripts'/'pythonw.exe') in result.stdout
    env['AIC_DEV_PYTHON']=str(tmp_path/'incompatible'/'pythonw.exe')
    result=probe()
    assert result.returncode==1 and 'AIC_DEV_PYTHON invalide' in result.stderr
    assert not profile.exists()
    env['AIC_DEV_PYTHON']=str(installed_venv/'Scripts'/'pythonw.exe')
    result=probe()
    assert result.returncode==0 and 'PYTHONW='+env['AIC_DEV_PYTHON'] in result.stdout
    assert not profile.exists()
