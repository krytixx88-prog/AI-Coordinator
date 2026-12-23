import subprocess
import pytest
from framing_sources import collect_sources

@pytest.fixture
def checkout(tmp_path):
    def git(*args):
        return subprocess.run(['git', '-C', str(tmp_path), *args], check=True,
                              capture_output=True)
    git('init')
    (tmp_path / 'AGENTS.md').write_text('Original rules', encoding='utf-8')
    (tmp_path / 'large.txt').write_text('x'*100, encoding='utf-8')
    git('add', 'AGENTS.md', 'large.txt')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
        '-c', 'commit.gpgsign=false', 'commit', '-m', 'fixture')
    return tmp_path

def test_pinned_committed_source(checkout):
    (checkout / 'AGENTS.md').write_text('Uncommitted change', encoding='utf-8')
    sources, missing = collect_sources(checkout, ['AGENTS.md', 'missing.md'])
    assert list(sources.values()) == ['Original rules']
    assert next(iter(sources)).endswith(':AGENTS.md')
    assert missing == ['missing.md: unavailable in snapshot']

def test_budget(checkout):
    sources, missing = collect_sources(checkout, ['large.txt', 'AGENTS.md'], max_chars=20)
    assert list(sources.values()) == ['Original rules']
    assert missing == ['large.txt: source budget exceeded']

@pytest.mark.parametrize('path', ['../outside', '/outside', 'C:/outside', 'a\\b'])
def test_invalid_path(checkout, path):
    with pytest.raises(ValueError):
        collect_sources(checkout, [path])
