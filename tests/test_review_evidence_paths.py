"""The control must cite a real project file, not a string occurring in a diff."""
from types import SimpleNamespace
import pytest
from orchestrator import Orchestrator
from test_orchestrator import sh


@pytest.fixture
def reviewed_repo(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    sh(root, 'init')
    (root / 'main.py').write_text('x = 0\n', encoding='utf-8')
    (root / 'removed.py').write_text('old = True\n', encoding='utf-8')
    sh(root, 'add', '.')
    sh(root, 'commit', '-m', 'base')
    base = sh(root, 'rev-parse', 'HEAD')
    (root / 'main.py').write_text('x = 1  # missing.py is only a mention\n', encoding='utf-8')
    (root / 'removed.py').unlink()
    sh(root, 'add', '-A')
    sh(root, 'commit', '-m', 'modified')
    head = sh(root, 'rev-parse', 'HEAD')
    (root / 'untracked.py').write_text('x = 2\n', encoding='utf-8')
    (tmp_path / 'outside.py').write_text('temporary = True\n', encoding='utf-8')
    chain = object.__new__(Orchestrator)
    chain._repo = lambda _: root
    chain.runs = SimpleNamespace(run=lambda _: {'id': 'r', 'base_sha': base, 'head_sha': head},
                                 event=lambda *_: None)
    return chain, root, tmp_path


def review(chain, paths):
    issues = [dict(file=str(p), evidence='extrait montré', description='Défaut',
                   severity='blocking', nature='resultat_faux', usage=True,
                   reproduction='x vaut 1', consequence='Résultat faux', fix=True) for p in paths]
    return chain._sound('r', {'verdict': 'changes', 'summary': 'Contrôle', 'issues': issues,
                             'criteria': []}, {'acceptance': []})


@pytest.mark.parametrize('name', ['missing.py', 'untracked.py', '../outside.py'])
def test_untracked_or_outside_or_mentioned_file_is_not_proof(reviewed_repo, name):
    chain, _, _ = reviewed_repo
    result = review(chain, [name])
    assert result['verdict'] == 'approved'
    assert result['issues'][0]['severity'] == 'minor' and not result['issues'][0]['fix']


def test_absolute_outside_path_cannot_be_a_proven_defect(reviewed_repo):
    chain, _, parent = reviewed_repo
    result = review(chain, [parent / 'outside.py'])
    assert result['verdict'] == 'approved' and not result['issues'][0]['fix']


def test_tracked_and_exact_removed_files_can_still_be_reported(reviewed_repo):
    chain, _, _ = reviewed_repo
    result = review(chain, ['main.py:1', 'removed.py'])
    assert result['verdict'] == 'changes'
    assert all(i['severity'] == 'blocking' and i['fix'] for i in result['issues'])


def test_absolute_path_inside_this_revision_can_be_normalized(reviewed_repo):
    chain, root, _ = reviewed_repo
    result = review(chain, [str(root / 'main.py') + ':1'])
    assert result['verdict'] == 'changes' and result['issues'][0]['fix']
