import shutil

import pytest

from pathlib import Path

import toolbox
from catalogue import Catalogue
from toolbox import mission_tools, offers, prepare, settle
from veille import rechercher


def test_guide_outil_inconnu_sans_preuve_ni_invention():
    tool = {'url': 'https://github.com/sphinx-doc/sphinx', 'licence': None, 'couts': None, 'compatible_windows': None}
    g = toolbox.guide(tool, None, {})
    assert g['preuve'].startswith('avis documentaire')
    assert 'inconnue' in g['pertinence'] and 'inconnu' in g['cout'] and 'non lue' in g['licence'] and 'inconnu' in g['risque']
    assert 'adaptateur' in g['impossibilite'] and 'coordinateur' in g['conseil'] and 'vous-même' not in g['conseil']


def test_guide_essai_etabli_est_une_preuve():
    trial = {'proof': True, 'status': 'passed', 'findings': 0, 'duration_s': 1}
    g = toolbox.guide({'url': toolbox.BUILT_IN, 'licence': 'PSF-2.0', 'couts': 'Gratuit', 'compatible_windows': True}, trial, {})
    assert g['preuve'] == 'essai réel sur copie' and g['impossibilite'] is None and g['conseil'] is None

RUFF = 'https://github.com/astral-sh/ruff'


@pytest.fixture
def catalogue(tmp_path):
    result = Catalogue(tmp_path / 'c.db')
    prepare(result)
    return result


def test_refused_tool_stays_refused_and_silence_applies_validated_checks(catalogue, tmp_path):
    ruff = catalogue.outil_par_url(RUFF)
    catalogue.modifier(ruff['id'], statut='rejete', justification='Trop strict')
    offered = offers(catalogue, 'p', tmp_path, ('python',))
    ids = {t['nom']: f'T{i}' for i, t in enumerate(offered, 1)}
    choices = settle([f'{ids["Ruff"]} | utiliser | pratique', 'T99 | utiliser | inventé', 'n’importe quoi'], offered)
    assert any(c.startswith('Ruff | écarter | Refusé dans votre catalogue. Trop strict') for c in choices)
    assert any(c.startswith('compileall | utiliser |') for c in choices)
    assert not any('inventé' in c for c in choices)
    tools = mission_tools({'tools': choices}, catalogue, tmp_path)
    assert [c['name'] for c in tools['checks']] == ['compileall'] and tools['forbidden'] == ['Ruff']


def test_unvalidated_or_absent_tool_can_only_be_proposed(catalogue, tmp_path, monkeypatch):
    offered = offers(catalogue, 'p', tmp_path, ('python',))
    index = next(i for i, t in enumerate(offered, 1) if t['nom'] == 'Ruff')
    assert any(c.startswith('Ruff | proposer |') for c in settle([f'T{index} | utiliser | bien'], offered))
    # A decision changed after the framing is applied when the mission starts.
    builtin = catalogue.outil_par_url(toolbox.BUILT_IN)
    catalogue.modifier(builtin['id'], statut='rejete', justification='non')
    assert mission_tools({'tools': ['compileall | utiliser | x']}, catalogue, tmp_path)['checks'] == []


def test_a_validated_local_program_becomes_a_real_command(catalogue, tmp_path, monkeypatch):
    ruff = catalogue.outil_par_url(RUFF)
    catalogue.modifier(ruff['id'], statut='valide', justification='ok')
    monkeypatch.setattr(toolbox, 'project_python', lambda root: None)
    monkeypatch.setenv('AI_COORDINATOR_OUTILS', str(tmp_path / 'outils'))
    monkeypatch.setattr(shutil, 'which', lambda name, **_: 'C:/outils/ruff.exe' if name == 'ruff' else None)
    checks = lambda: mission_tools({'tools': ['Ruff | utiliser | x']}, catalogue, tmp_path)['checks']
    # Without rules of the project, only probable errors: style is never turned into corrections.
    assert checks() == [{'name': 'Ruff', 'argv': ['C:/outils/ruff.exe', 'check', '--no-cache', '--select', 'E9,F', '.'], 'url': RUFF, 'only': '.py'}]
    (tmp_path / 'pyproject.toml').write_text('[tool.ruff.lint]\nselect = ["E"]')
    assert checks()[0]['argv'] == ['C:/outils/ruff.exe', 'check', '--no-cache', '.']


def test_offers_only_relevant_tools(catalogue, tmp_path):
    names = {t['nom'] for t in offers(catalogue, 'p', tmp_path, ('typescript',))}
    assert 'Ruff' not in names and 'Gitleaks' in names


class Client:
    api = 'https://api.github.com'

    def __init__(self):
        self.urls = []

    def requete(self, url):
        self.urls.append(url)
        if '/search/' in url:
            return {'items': [{'html_url': RUFF, 'full_name': 'astral-sh/ruff'},
                              {'html_url': 'https://github.com/a/neuf', 'full_name': 'a/neuf', 'description': 'Neuf'}]}
        if url.endswith('/repos/a/neuf'):
            return {'license': {'spdx_id': 'MIT'}, 'pushed_at': '2026-12-01T00:00:00Z'}
        return [] if url.endswith('advisories') else {}


def test_search_sends_general_words_and_never_repeats_a_known_tool(catalogue):
    client = Client()
    report = rechercher(catalogue, client, toolbox.searches(('python',)))
    assert [c['nom'] for c in report['candidats']] == ['a/neuf']
    assert report['candidats'][0]['evaluation']['licence']['note'] == 5
    assert report['candidats'][0]['evaluation']['cout']['note'] is None
    assert catalogue.outil_par_url('https://github.com/a/neuf') is None  # the user decides
    assert all('language%3Apython' in u for u in client.urls if '/search/' in u)


def test_relevance_comes_from_local_facts(catalogue, tmp_path, monkeypatch):
    monkeypatch.setattr(toolbox, 'command', lambda url, root: None)
    catalogue.importer_documentes()
    (tmp_path / 'pyproject.toml').write_text('dependencies = ["langgraph>=1"]')
    say = lambda langs: {t['nom']: toolbox.fit(t, langs, toolbox.named_in(tmp_path))[0]
                         for t in offers(catalogue, 'p', tmp_path, langs, every=True)}
    found = say(('python',))
    assert (found['LangGraph'], found['CrewAI'], found['Ruff'], found['Semgrep']) == (
        toolbox.USED, toolbox.USELESS, toolbox.FIT, toolbox.STUDY)
    assert say(('typescript',))['Ruff'] == toolbox.USELESS
    (tmp_path / 'requirements-dev.txt').write_text('flake8\n')
    assert say(('python',))['Ruff'] == toolbox.STUDY


def test_installed_is_not_used_until_a_mission_really_ran_it(tmp_path, monkeypatch):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    monkeypatch.setenv('AI_COORDINATOR_OUTILS', str(tmp_path / 'outils'))
    monkeypatch.setattr(shutil, 'which', lambda name, **_: 'C:/outils/ruff.exe' if name == 'ruff' else None)
    (tmp_path / 'a.py').write_text('x = 1\n')
    desk, root = CoordinationService(Store(tmp_path / 'p.db'), tmp_path / 'd', []), str(tmp_path)
    ruff = lambda: next(t for t in desk.tool_choices('p', root) if t['nom'] == 'Ruff')
    assert ruff()['pertinence'] == toolbox.FIT and ruff()['present']      # present, not allowed
    desk.decide_tool('p', RUFF, 'valide', root=root)
    assert ruff()['pertinence'] == toolbox.READY and 'aucune mission' in ruff()['analyse']
    ran = lambda status: [{'finished_at': 1798099099, 'created_at': 1, 'tests': {'results': [{'tool': 'Ruff', 'status': status}, {'status': 'passed'}]}}]
    monkeypatch.setattr(desk.runs, 'runs', lambda project=None: ran('error'))
    assert ruff()['pertinence'] == toolbox.READY                          # a check that did not start proves nothing
    monkeypatch.setattr(desk.runs, 'runs', lambda project=None: ran('failed'))
    assert ruff()['pertinence'] == toolbox.USED and 'Lancé par 1 mission sur ce projet' in ruff()['analyse']


def test_a_trial_says_what_was_found_probable_failures_first():
    said = '  30\tF401   \t[*] unused-import\n   1\tF821   \t[ ] undefined-name\n   4\tUP037  \t[*] quoted-annotation\nFound 35 errors.'
    assert toolbox.kinds(RUFF, said) == [(1, 'F821', 'nom peut-être inexistant'), (30, 'F401', 'import inutile'), (4, 'UP037', 'quoted-annotation')]
    assert toolbox.kinds('https://github.com/pycqa/bandit', '>> Issue: [B301:blacklist] x\n>> Issue: [B301:blacklist] y') == [(2, 'B301', 'blacklist')]
    assert toolbox.kinds(RUFF, 'unexpected') == []


def test_reports_are_counted_or_unknown():
    assert toolbox.findings(RUFF, 'x\nFound 12 errors.\n') == 12
    assert toolbox.findings('https://github.com/pycqa/bandit', 'severity):\n Low: 4\n Medium: 2\n High: 1\nconf\n Medium: 9\n High: 9') == 3
    assert toolbox.findings(RUFF, 'unexpected') is None


def test_a_refused_reading_hides_nothing_and_is_tried_again(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    desk = CoordinationService(Store(tmp_path / 'p.db'), tmp_path / 'd', [])
    catalogue = desk.catalogue()
    ident = catalogue.outil_par_url(RUFF)['id']
    assert desk.watch_due()
    save = lambda date, measures: catalogue.enregistrer_collecte({'date': date, 'outils': {ident: {'nom': 'Ruff', 'mesures': measures}}})
    save('2026-01-01T00:00:00+00:00', {'licence': 'MIT'})
    save('2099-01-01T00:00:00+00:00', {})
    assert desk.watched(catalogue)[ident]['licence'] == 'MIT' and desk.watch_due()
    save('2099-01-02T00:00:00+00:00', {'licence': 'MIT'})
    assert not desk.watch_due()


def test_a_refusal_binds_until_the_user_reconsiders_and_changes_are_shown(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    (tmp_path / 'a.py').write_text('x = 1\n')
    desk = CoordinationService(Store(tmp_path / 'p.db'), tmp_path / 'd', [])
    catalogue, root = desk.catalogue(), str(tmp_path)
    ident = catalogue.outil_par_url(RUFF)['id']
    seen = lambda v: catalogue.enregistrer_collecte({'date': f'2026-12-0{v}T00:00:00+00:00', 'outils': {
        ident: {'nom': 'Ruff', 'mesures': {'licence': 'MIT', 'version_observee': f'0.{v}'}}}})
    seen(1)
    desk.decide_tool('p', RUFF, 'rejete', root=root)
    ruff = lambda: next(t for t in desk.tool_choices('p', root) if t['nom'] == 'Ruff')
    assert ruff()['change'] == []
    seen(2)
    assert ruff()['change'] == ['version publiée : 0.1 → 0.2'] and ruff()['decision_utilisateur'] == 'rejete'
    assert settle(['T1 | utiliser | x'], [ruff()])[0].startswith('Ruff | écarter')
    desk.decide_tool('p', RUFF, 'candidat', root=root)
    assert ruff()['decision_utilisateur'] == 'candidat'


def test_a_program_installed_since_the_application_started_is_found(tmp_path, monkeypatch):
    """Seen on 27/12: winget had installed Gitleaks, the open application kept its old path and said « Non installé »."""
    import os
    import shutil

    if os.name != 'nt':
        return
    import winreg
    (tmp_path / 'neuf').mkdir()
    (tmp_path / 'neuf' / 'gitleaks.exe').write_bytes(b'')
    monkeypatch.setenv('PATH', str(tmp_path))
    monkeypatch.setenv('AI_COORDINATOR_OUTILS', str(tmp_path / 'outils'))
    monkeypatch.setattr(winreg, 'QueryValueEx', lambda key, name: (r'%SystemRoot%;' + str(tmp_path / 'neuf'), 2))
    assert shutil.which('gitleaks') is None
    assert Path(toolbox.command(toolbox.GITLEAKS, tmp_path)[0]) == tmp_path / 'neuf' / 'gitleaks.EXE'
    (tmp_path / 'neuf' / 'gitleaks.exe').unlink()
    assert toolbox.command(toolbox.GITLEAKS, tmp_path) is None


def test_github_actions_is_concluded_from_the_project_alone(tmp_path):
    import subprocess

    say = lambda: toolbox.fit({'url': toolbox.ACTIONS, 'nom': 'GitHub Actions', 'utilisable': False}, {'python'}, toolbox.named_in(tmp_path), root=tmp_path)
    sh = lambda *args: subprocess.run(['git', *args], cwd=tmp_path, check=True, capture_output=True)
    assert say()[0] == toolbox.USELESS                               # no repository at all
    sh('init', '-q')
    assert say()[0] == toolbox.USELESS                               # not on GitHub
    sh('remote', 'add', 'origin', 'https://github.com/x/y.git')
    assert say()[0] == toolbox.USELESS and 'test' in say()[1]        # nothing to run
    (tmp_path / 'test_a.py').write_text('')
    sh('add', 'test_a.py')
    found, why = say()
    assert found == toolbox.FIT and '1 fichier de test' in why and 'Facultatif' in why
    flows = tmp_path / '.github' / 'workflows'
    flows.mkdir(parents=True)
    (flows / 'publie.yml').write_text('on: push\njobs: {a: {steps: [{run: echo}]}}')
    assert say()[0] == toolbox.USED and 'aucun lancement de tests' in say()[1]
    (flows / 'tests.yml').write_text('on: push\njobs: {a: {steps: [{run: python -m pytest -q}]}}')
    assert say()[0] == toolbox.USED and 'à chaque envoi (.github/workflows/tests.yml)' in say()[1]


def test_a_possible_secret_says_where_never_what():
    said = 'Finding:     token=REDACTED\nSecret:      REDACTED\nRuleID:      generic-api-key\nFile:        a/b.py\nLine:        12\n\nWRN leaks found: 1\n'
    assert toolbox.kinds(toolbox.GITLEAKS, said) == [(1, 'SECRET', 'secret possible dans a/b.py, ligne 12')]
    assert toolbox.findings(toolbox.GITLEAKS, said) == 1


@pytest.mark.parametrize("kind,result,expected", [
    ("ok", {"status": "passed", "code": 0, "output": ""}, 0),
    ("findings", {"status": "failed", "code": 1, "output": "Found 12 errors."}, 12),
    ("timeout", {"status": "timeout", "code": 1, "output": "Found 12 errors."}, None),
    ("contradiction", {"status": "passed", "code": 1, "output": ""}, None),
    ("incomplete", {"status": "passed", "code": 0, "incomplet": {"manquants": 2}}, None),
    ("enclosure", {"status": "error", "code": None, "enceinte": True, "output": "Found 12 errors."}, None),
    ("empty", None, None),
])
def test_tool_trial_must_have_finished_with_matching_evidence(tmp_path, monkeypatch, kind, result, expected):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from coordinator import Store
    from ai_coordinator_gui.views.catalog_view import efficacite
    monkeypatch.setattr("veille.depot_a_lire", lambda url: None)  # no network, deterministic test
    argv = ["ruff", "check", "--statistics", "."]
    monkeypatch.setattr(toolbox, "trial_command", lambda *args: argv)
    desk = CoordinationService(Store(tmp_path / "p.db"), tmp_path / "d", [])
    root = tmp_path / "project"
    root.mkdir()
    (root / "app.py").write_text("x = 1\n")
    monkeypatch.setattr(desk, "refresh_history", lambda *args: None)
    monkeypatch.setattr(desk, "_version", lambda *args: None)
    monkeypatch.setattr(desk.engine, "measure", lambda *args: {"results": [
        {"argv": argv, "duration_s": 1, **result}] if result else []})
    study = desk.evaluate_tool("p", str(root), RUFF)
    assert study["essai"]["findings"] == expected
    assert toolbox.trial_established(study["essai"]) == (expected is not None)
    wording = efficacite({"evaluation": study})
    if expected is None:
        assert "rien n'est démontré" in study["texte"]
        assert "non démontrée" in wording
        assert "Démontré par un essai" not in study["texte"]
        assert "essai réussi" not in wording
    else:
        assert "Démontré par un essai" in study["texte"]
        assert "essai réussi" in wording


def test_legacy_or_failed_tool_trial_without_evidence_does_not_inflate_recommendation():
    from ai_coordinator_gui.views.catalog_view import efficacite
    from ai_coordinator_gui.services.coordination import CoordinationService
    from toolbox import trial_established
    old = {"status": "timeout", "findings": 12, "duration_s": 1}
    tool = {"nom": "Ruff", "url": RUFF, "evaluation": {"essai": old, "texte": "Démontré par un essai"}}
    assert not trial_established(old)
    assert "non démontrée" in efficacite(tool)
    assert "Démontré par un essai" not in CoordinationService.integration_request(tool)
