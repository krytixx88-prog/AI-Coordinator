"""Lecture locale à la demande : aucun appel IA, aucun texte dans la commande."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

# Seule cette commande fixe est exécutée. Le texte entre exclusivement par stdin,
# et Speak(string) lit du texte simple, sans interpréter de commande ni de SSML.
SPEECH_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
$texte = [Console]::In.ReadToEnd()
if ([string]::IsNullOrWhiteSpace($texte)) { exit 2 }
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $fr = $voix.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'fr-*'
    } | Select-Object -First 1
    if ($null -eq $fr) { exit 3 }
    $voix.SelectVoice($fr.VoiceInfo.Name)
    $voix.Speak($texte)
} finally { $voix.Dispose() }
"""


def spoken_summary(state: str, current: dict, conclusion: dict | None) -> str:
    """Réutiliser les faits de la synthèse affichée, sans relire les journaux."""
    if conclusion:
        parts = [state, conclusion.get("titre", ""), conclusion.get("resultat", ""),
                 conclusion.get("suite", "")]
        parts += [line for line, _tone in conclusion.get("points", ())[:3]]
    else:
        parts = [state, current.get("title", ""), *current.get("lines", ())[:3]]
        if current.get("action") not in (None, "", "Aucune"):
            parts.append(current["action"])
    unique: list[str] = []
    for part in parts:
        value = " ".join(str(part or "").split()).strip()
        if value and value not in unique:
            unique.append(value)
    text = ". ".join(p.rstrip(".") for p in unique)
    if len(text) > 1000:
        text = text[:940].rsplit(" ", 1)[0] + ". Consultez le rapport pour les détails."
    return text


def local_command() -> tuple[str, list[str]] | None:
    if os.name != "nt":
        return None
    root = os.environ.get("SystemRoot")
    if not root:
        return None
    program = Path(root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    if not program.is_absolute() or not program.is_file():
        return None
    return str(program), ["-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
                          "-Command", SPEECH_SCRIPT]


class VoiceSummary(QWidget):
    """Un bouton, arrêt immédiat, texte lu localement et seulement sur demande."""

    def __init__(self) -> None:
        super().__init__()
        self._text = ""
        self._run_id: str | None = None
        self._pending = b""
        self._stopping = False
        self._command = local_command()
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.started.connect(self._started)
        self.process.readyReadStandardOutput.connect(self.process.readAllStandardOutput)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._error)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.button = QPushButton("Écouter le résumé")
        self.button.setToolTip("Lecture française locale, sans appel IA ni transmission. Cliquez de nouveau pour arrêter.")
        self.button.clicked.connect(self._toggle)
        self.button.setEnabled(False)
        row.addWidget(self.button)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setProperty("role", "muted")
        row.addWidget(self.status, 1)
        if self._command is None:
            self.status.setText("Lecture vocale locale indisponible.")

    def set_summary(self, run_id: str | None, text: str) -> None:
        if run_id != self._run_id:
            self.stop()
            self._run_id = run_id
            self.status.setText("" if self._command else "Lecture vocale locale indisponible.")
        self._text = text if run_id else ""
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self.button.setEnabled(bool(self._command and self._text))

    def _toggle(self) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.stop()
            return
        if not self._command or not self._text:
            return
        program, args = self._command
        self._pending = self._text.encode("utf-8")
        self._stopping = False
        self.status.clear()
        self.button.setText("Arrêter la lecture")
        self.process.start(program, args)

    def _started(self) -> None:
        if self._stopping:
            self.process.kill()
            return
        self.process.write(self._pending)
        self.process.closeWriteChannel()
        self._pending = b""

    def stop(self) -> None:
        self._stopping = True
        self._pending = b""
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
        self.button.setText("Écouter le résumé")

    def _finished(self, code, _status) -> None:
        if code and not self._stopping:
            self.status.setText("Aucune voix française locale disponible." if code == 3 else
                                "Lecture vocale indisponible. Le résumé reste lisible.")
        self._pending = b""
        self.button.setText("Écouter le résumé")
        self.button.setEnabled(bool(self._command and self._text))

    def _error(self, error) -> None:
        if not self._stopping and error == QProcess.ProcessError.FailedToStart:
            self.status.setText("Lecture vocale indisponible. Le résumé reste lisible.")
            self._pending = b""
            self.button.setText("Écouter le résumé")
            self.button.setEnabled(bool(self._command and self._text))
