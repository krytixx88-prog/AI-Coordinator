"""Frozen app: choose only an installed interpreter, keep the same confined relay."""
import os
import sys

import pytest
from agents import AgentError
from local_agents import _relay_python

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows MXC relay")


def interpreter(folder):
    folder.mkdir(parents=True)
    (folder / "Lib").mkdir()
    exe = folder / "python.exe"
    exe.write_bytes(b"fixture only, never executed")
    return exe


def simulate_frozen(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "bundle"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("PATH", "")
    workspace = tmp_path / "projet"
    workspace.mkdir()
    return workspace


def test_frozen_uses_python_installation_not_the_bundle(tmp_path, monkeypatch):
    workspace = simulate_frozen(tmp_path, monkeypatch)
    exe = interpreter(tmp_path / "local" / "Python" / "pythoncore-3.12-64")
    assert _relay_python(workspace) == str(exe.resolve())


def test_frozen_refuses_alias_and_project_interpreter(tmp_path, monkeypatch):
    workspace = simulate_frozen(tmp_path, monkeypatch)
    alias = interpreter(tmp_path / "WindowsApps")
    untrusted = interpreter(workspace / "python")
    monkeypatch.setenv("PATH", os.pathsep.join(map(str, (alias.parent, untrusted.parent))))
    with pytest.raises(AgentError) as caught:
        _relay_python(workspace)
    assert caught.value.kind == "unavailable"
    assert "Aucun appel IA" in str(caught.value)
