from unittest.mock import patch

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication
from ai_coordinator_gui.widgets import voice_summary


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_summary_uses_existing_verdict_and_next_action_only():
    current = {"title": "En attente", "lines": ["19 tests réussis sur la copie", "Non intégré"],
               "action": "Contrôle indépendant requis"}
    got = voice_summary.spoken_summary("Suspendue", current, None)
    assert "19 tests réussis sur la copie" in got
    assert "Non intégré" in got and "Contrôle indépendant requis" in got
    conclusion = {"titre": "Livrée sans intégration", "resultat": "Deux tests réussis",
                  "suite": "Contrôle à terminer", "points": [("Réserve", "status_wait")]*4}
    got = voice_summary.spoken_summary("En attente d'intégration", current, conclusion)
    assert "Livrée sans intégration" in got and "Contrôle à terminer" in got
    assert got.count("Réserve") == 1
    assert len(voice_summary.spoken_summary("État", {"lines": ["information " * 200]}, None)) <= 1000


def test_voice_is_explicit_stdin_only_and_stops_on_project_change(app):
    command = (r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
               ["-NoProfile", "-Command", voice_summary.SPEECH_SCRIPT])
    with patch.object(voice_summary, "local_command", return_value=command):
        view = voice_summary.VoiceSummary()
    payload = "Résultat ; & $(ne jamais exécuter) <tag>"
    with patch.object(view.process, "start") as start, patch.object(view.process, "write") as write, \
         patch.object(view.process, "closeWriteChannel") as close:
        view.set_summary("m1", payload)
        assert not start.called and view.button.isEnabled()
        view.button.click()
        start.assert_called_once_with(*command)
        assert payload not in str(start.call_args)
        view._started()
        write.assert_called_once_with(payload.encode("utf-8"))
        close.assert_called_once()
    with patch.object(view.process, "state", return_value=QProcess.ProcessState.Running), \
         patch.object(view.process, "kill") as kill:
        view.set_summary("m2", "Autre projet")
        kill.assert_called_once()
        assert view.button.text() == "Écouter le résumé"
    view.deleteLater()


def test_voice_missing_backend_and_failure_are_nonblocking(app):
    with patch.object(voice_summary, "local_command", return_value=None):
        no_voice = voice_summary.VoiceSummary()
    no_voice.set_summary("m", "Résumé")
    assert not no_voice.button.isEnabled() and "indisponible" in no_voice.status.text()
    no_voice.deleteLater()
    with patch.object(voice_summary, "local_command", return_value=("fake", ["fixed"])):
        view = voice_summary.VoiceSummary()
    view.set_summary("m", "Résumé")
    view._stopping = False
    view._finished(3, QProcess.ExitStatus.NormalExit)
    assert "française" in view.status.text() and view.button.isEnabled()
    view.deleteLater()
