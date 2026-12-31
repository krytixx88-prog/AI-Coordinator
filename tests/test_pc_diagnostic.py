"""Tests of the integration contract: no real PC scan or process execution."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

import pytest
import pc_diagnostic as pc


def report(out, *, missing=False, partial=False):
    out.mkdir(parents=True, exist_ok=True)
    sections = [{"domaine": key, "libelle": key, "statut": "partiel" if partial else "mesure", "raison": ""}
                for key in sorted(pc.DOMAINS)]
    raw = {"version_schema": "1.0", "horodatage": "2026-12-31T14:00:00+01:00", "duree_s": 12.5,
           "domaines": sections[:-1] if missing else sections,
           "constats": [{"titre": "Volume", "valeur": "Valeur sensible locale", "nature": "fait_mesure",
                         "recommandation": "Examiner", "source": "Source locale", "notes": {"risque": "faible"}}],
           "analyses_bloquees": []}
    target = out / "diagnostic_20261231-140000.json"
    target.write_text(json.dumps(raw), encoding="utf-8")
    (out / "synthese_20261231-140000.md").write_text("# Diagnostic fictif", encoding="utf-8")
    return target


def test_changed_project_folder_does_not_inherit_report(tmp_path):
    a = pc.project_scope("same-id", str(tmp_path / "a"))
    b = pc.project_scope("same-id", str(tmp_path / "b"))
    c = pc.project_scope("other-id", str(tmp_path / "a"))
    assert len({a, b, c}) == 3
    assert str(tmp_path) not in a


def test_scope_and_summary_are_private(tmp_path):
    a = pc.report_root("projet-a", local_appdata=tmp_path)
    b = pc.report_root("projet-b", local_appdata=tmp_path)
    g = pc.report_root("global", local_appdata=tmp_path)
    assert len({a, b, g}) == 3
    report(a / "20261231-140000-a", partial=True)
    result = pc.latest("projet-a", local_appdata=tmp_path)
    assert result["partial"] and result["measured"] == 0
    assert pc.latest("projet-b", local_appdata=tmp_path) is None
    summary = pc.summary("projet-a", local_appdata=tmp_path)
    assert summary["scope"] == "projet-a" and "partiel" in summary["text"]
    assert "Valeur sensible locale" not in str(summary)
    assert "Aucune modification" in summary["text"]
    assert "aucune mesure" in pc.summary("global", local_appdata=tmp_path)["text"]


def test_missing_or_changed_report_is_not_green(tmp_path):
    target = report(tmp_path / "attempt", missing=True)
    assert pc.read_report(target)["partial"]
    target.with_name("synthese_20261231-140000.md").unlink()
    with pytest.raises(ValueError, match="incomplète"):
        pc.read_report(target)


def test_qualified_package_uses_only_exact_code(tmp_path):
    folder = tmp_path / "tool"
    package = folder / "pcoptimizer"
    package.mkdir(parents=True)
    files = {"__init__.py": b"# fixture", "__main__.py": b"# no real execution"}
    h = hashlib.sha256()
    for name in sorted(files):
        (package / name).write_bytes(files[name])
        h.update(name.encode()); h.update(b"\0"); h.update(hashlib.sha256(files[name]).digest())
    (folder / "os.py").write_text("# shadow file, never copied")
    with pytest.raises(ValueError, match="qualifiée"):
        pc.qualified_package(folder)
    digest, snapshot = pc.qualified_package(folder, approved={h.hexdigest()})
    assert snapshot == files and digest == h.hexdigest()
    (package / "__main__.py").write_bytes(b"changed")
    with pytest.raises(ValueError, match="qualifiée"):
        pc.qualified_package(folder, approved={digest})
    assert snapshot["__main__.py"] == files["__main__.py"]


def test_reports_cannot_be_kept_in_git(tmp_path):
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError, match="Git"):
        pc.report_root("global", local_appdata=tmp_path)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PC diagnostic adapter")
def test_runner_pins_command_and_never_uses_shell_or_ai(monkeypatch, tmp_path):
    monkeypatch.setattr(pc, "qualified_package", lambda _: ("fixture", {"__init__.py": b"", "__main__.py": b""}))
    monkeypatch.setenv("OPENAI_API_KEY", "TEST_ONLY_NOT_A_REAL_KEY")
    calls = []
    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        assert argv[1:5] == ["-I", "-S", "-B", "-c"]
        assert argv[-3:-1] == ["diagnostic", "--sortie"]
        assert not kwargs["shell"] and "OPENAI_API_KEY" not in kwargs["env"]
        assert (kwargs["cwd"] / "pcoptimizer" / "__main__.py").is_file()
        report(Path(argv[-1]))
        return subprocess.CompletedProcess(argv, 0)
    monkeypatch.setattr(pc.subprocess, "run", run)
    result = pc.run_diagnostic(tmp_path, "p", local_appdata=tmp_path)
    assert len(calls) == 1 and not result["partial"]
    assert pc.latest("p", local_appdata=tmp_path)["measured"] == len(pc.DOMAINS)
    assert pc.latest("global", local_appdata=tmp_path) is None



def test_dialog_keeps_previous_report_and_requires_explicit_confirmation(monkeypatch, tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QMessageBox
    from ai_coordinator_gui.views.workspace_dialogs import PCDiagnosticDialog
    import time
    app = QApplication.instance() or QApplication([])
    old = pc.read_report(report(tmp_path / "old", partial=True))
    monkeypatch.setattr(pc, "latest", lambda scope: old)
    monkeypatch.setattr(pc, "qualified_package", lambda folder: ("fixture", {}))
    called = []
    monkeypatch.setattr(pc, "run_diagnostic", lambda folder, scope: called.append((folder, scope)) or old)
    dialog = PCDiagnosticDialog("p", "PC test")
    def wait():
        deadline = time.monotonic() + 10
        while dialog._runner.busy():
            app.processEvents()
            assert time.monotonic() < deadline
            time.sleep(.01)
    try:
        wait()
        assert "Dernier rapport" in dialog.status.text()
        assert "partiel" in dialog.summary.text()
        assert dialog.open_btn.isEnabled() and "Source locale" in dialog.findings.toPlainText()
        dialog._folder = tmp_path
        monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
        dialog._launch()
        assert not called
        monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
        dialog._launch()
        wait()
        assert called == [(tmp_path, "p")]
        assert "Nouveau rapport" in dialog.status.text()
        assert "aucune modification" in dialog.status.text()
    finally:
        wait()
        dialog.close()
        dialog.deleteLater()
        app.processEvents()
