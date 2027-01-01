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
