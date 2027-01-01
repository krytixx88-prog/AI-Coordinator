"""Publication of a validated integration: real local Git, no provider and no internet."""
import pytest

import orchestrator
from test_orchestrator import Scripted, advance, good, remote, sh, world  # noqa: F401


@pytest.fixture
def integrated(world):
    bare, other = remote(world)
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    run = chain.runs.run(run_id)
    auth = {'project_id': run['project_id'], 'remote': 'origin',
            'url': sh(world.root, 'remote', 'get-url', '--push', 'origin'),
            'branch': 'developpement'}
    before = sh(world.root, 'rev-parse', 'HEAD')
    chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == run['head_sha']
    return chain, run_id, run, auth, before, bare, other


def test_only_the_integrated_commit_is_sent_and_idempotent(world, integrated):
    chain, run_id, run, auth, before, bare, _ = integrated
    sh(world.root, 'tag', '-a', 'local-only', '-m', 'local tag')
    assert chain.publish_integrated(run_id)['status'] == 'disabled'
    assert sh(bare, 'rev-parse', 'developpement') == before
    assert chain.publish_integrated(run_id, auth, expected_before=before)['status'] == 'published'
    assert sh(bare, 'rev-parse', 'developpement') == run['head_sha']
    assert sh(bare, 'tag', '-l') == ''
    assert sh(bare, 'for-each-ref', '--format=%(refname)') == 'refs/heads/developpement'
    assert chain.publish_integrated(run_id, auth)['status'] == 'already_published'
    assert len([e for e in chain.runs.events(run_id)
                if e['message'].startswith('Publié après intégration')]) == 1


@pytest.mark.parametrize('change', [
    {'project_id': 'another'}, {'branch': 'main'}, {'remote': 'another'}, {'url': 'unknown'},
])
def test_destination_must_be_explicit_and_exact(world, integrated, change, monkeypatch):
    chain, run_id, run, auth, before, bare, _ = integrated
    def forbidden(*args, **kwargs):
        pytest.fail('A destination outside consent must never contact the remote')
    monkeypatch.setattr(orchestrator, 'outside', forbidden)
    assert chain.publish_integrated(run_id, auth | change)['status'] == 'blocked'
    assert sh(bare, 'rev-parse', 'developpement') == before


def test_local_extra_commit_and_remote_divergence_are_refused(world, integrated):
    chain, run_id, run, auth, before, bare, other = integrated
    advance(world.root, 'unapproved.txt')
    assert chain.publish_integrated(run_id, auth)['status'] == 'blocked'
    assert sh(bare, 'rev-parse', 'developpement') == before
    sh(world.root, 'reset', '--hard', run['head_sha'])
    advance(other, 'theirs.txt')
    sh(other, 'push', 'origin', 'developpement')
    theirs = sh(bare, 'rev-parse', 'developpement')
    assert chain.publish_integrated(run_id, auth)['status'] == 'blocked'
    assert sh(bare, 'rev-parse', 'developpement') == theirs


def test_refusal_of_push_keeps_local_integration(world, integrated, monkeypatch):
    chain, run_id, run, auth, before, bare, _ = integrated
    real = orchestrator.outside
    def failure(root, *argv, **kwargs):
        if argv[0] == 'git' and 'push' in argv:
            return False, 'network interruption'
        return real(root, *argv, **kwargs)
    monkeypatch.setattr(orchestrator, 'outside', failure)
    result = chain.publish_integrated(run_id, auth)
    assert result['status'] == 'failed' and 'Intégration conservée' in result['message']
    assert chain.integrated(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == run['head_sha']
    assert sh(bare, 'rev-parse', 'developpement') == before


def test_unintegrated_and_preexisting_unpublished_commit_never_push(world):
    bare, _ = remote(world)
    remote_before = sh(bare, 'rev-parse', 'developpement')
    advance(world.root, 'outside-mission.txt')
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    run = chain.runs.run(run_id)
    auth = {'project_id': run['project_id'], 'remote': 'origin',
            'url': sh(world.root, 'remote', 'get-url', '--push', 'origin'),
            'branch': 'developpement'}
    assert chain.publish_integrated(run_id, auth)['status'] == 'blocked'
    chain.integrate(run_id)
    assert chain.publish_integrated(run_id, auth)['status'] == 'blocked'
    assert sh(bare, 'rev-parse', 'developpement') == remote_before


def test_changed_remote_config_never_uses_the_network(world, integrated, monkeypatch):
    chain, run_id, run, auth, before, bare, _ = integrated
    def forbidden(*args, **kwargs):
        pytest.fail('A changed destination must never contact the remote')
    monkeypatch.setattr(orchestrator, 'outside', forbidden)
    sh(world.root, 'config', 'branch.developpement.merge', 'refs/heads/main')
    assert chain.publish_integrated(run_id, auth)['status'] == 'blocked'
    sh(world.root, 'config', 'branch.developpement.merge', 'refs/heads/developpement')
    sh(world.root, 'remote', 'set-url', '--push', 'origin', str(world.tmp / 'unexpected.git'))
    assert chain.publish_integrated(run_id, auth)['status'] == 'blocked'
    assert sh(bare, 'rev-parse', 'developpement') == before


def test_push_success_without_remote_confirmation_is_not_declared_published(world, integrated, monkeypatch):
    chain, run_id, run, auth, before, bare, _ = integrated
    real = orchestrator.outside
    pushed = False
    def unconfirmed(root, *argv, **kwargs):
        nonlocal pushed
        if 'ls-remote' in argv and pushed:
            return False, 'network interruption after push'
        result = real(root, *argv, **kwargs)
        if 'push' in argv:
            pushed = result[0]
        return result
    monkeypatch.setattr(orchestrator, 'outside', unconfirmed)
    assert chain.publish_integrated(run_id, auth)['status'] == 'failed'
    assert sh(bare, 'rev-parse', 'developpement') == run['head_sha']
    assert not any(e['message'].startswith('Publi\u00e9 apr\u00e8s int\u00e9gration') for e in chain.runs.events(run_id))
    monkeypatch.setattr(orchestrator, 'outside', real)
    assert chain.publish_integrated(run_id, auth)['status'] == 'already_published'
