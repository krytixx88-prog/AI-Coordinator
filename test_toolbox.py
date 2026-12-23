import shutil
import sys

import pytest

import toolbox
from catalogue import Catalogue
from toolbox import mission_tools, offers, prepare, settle
from veille import rechercher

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
    monkeypatch.setattr(shutil, 'which', lambda name: 'C:/outils/ruff.exe' if name == 'ruff' else None)
    checks = mission_tools({'tools': ['Ruff | utiliser | x']}, catalogue, tmp_path)['checks']
    assert checks == [{'name': 'Ruff', 'argv': ['C:/outils/ruff.exe', 'check', '--no-cache', '.']}]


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
