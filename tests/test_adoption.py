"""An existing branch goes through the same tests, review, correction and delivery."""
import pytest

from orchestrator import adoption
from test_orchestrator import Scripted, bad, good, sh, verdict  # noqa: F401
from test_reliability import service


def branch(world, name, build, *, base='HEAD'):
    sh(world.root, 'checkout', '-q', '-b', name, base)
    build(world.root, '')
    sh(world.root, 'commit', '-qam', f'travail {name}')
    sh(world.root, 'checkout', '-q', 'developpement')


def adopt(world, name, *agents):
    # Adoption creates its own mission; do not enqueue a dummy predecessor.
    chain, _ = world(*agents, prepare=False)
    desk = service(world, chain)
    framing = desk.reflect(world.project, str(world.root), f'Reprends la branche {name} et livre-la.')
    world.store.decide_framing(framing, 'approved', 'U', 'ok')
    from test_orchestrator import TEST
    return chain, chain.create(framing, world.root, (TEST,)), framing


def test_a_sound_branch_is_reviewed_then_delivered_and_the_project_is_untouched(world):
    dev, other = Scripted('a', build=good), Scripted('b')
    before = sh(world.root, 'rev-parse', 'HEAD')
    branch(world, 'feature/saine', good)
    chain, run_id, _ = adopt(world, 'feature/saine', dev, other)
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert sorted(dev.calls + other.calls) == ['review']         # one call for the whole chain
    assert sh(world.root, 'show', f'{run["branch"]}:calc.py').endswith('return a + b')
    assert sh(world.root, 'rev-parse', 'HEAD') == before and not sh(world.root, 'status', '--porcelain', '-uno')
    assert {s['kind']: s['state'] for s in world.runs.steps(run_id)}['planning'] == 'skipped'


def test_a_broken_branch_is_refused_with_its_reason_then_repaired_only_on_request(world):
    dev = Scripted('a', build=good)
    branch(world, 'cassee', lambda cwd, _: (cwd / 'calc.py').write_text('def add(a, b:\n', encoding='utf-8'))
    chain, run_id, _ = adopt(world, 'cassee', dev)
    assert chain.execute(run_id) == 'attention' and dev.calls == []
    message = world.runs.run(run_id)['message']
    assert 'Branche refusée' in message and 'SyntaxError' in message
    assert not sh(world.root, 'branch', '--list', 'ai-coordinator/*')
    assert chain.execute(run_id) == 'delivered' and 'write' in dev.calls


def test_a_conflicting_or_protected_branch_is_refused_without_any_call(world):
    dev = Scripted('a')
    branch(world, 'conflit', bad)
    good(world.root, '')
    sh(world.root, 'commit', '-qam', 'entre-temps')
    chain, run_id, _ = adopt(world, 'conflit', dev)
    assert chain.execute(run_id) == 'suspended' and 'calc.py' in world.runs.run(run_id)['message']

    def workflow(cwd, _):
        (cwd / '.github/workflows').mkdir(parents=True)
        (cwd / '.github/workflows/x.yml').write_text('x', encoding='utf-8')
        sh(cwd, 'add', '--', '.github/workflows/x.yml')
    branch(world, 'protegee', workflow)
    chain, run_id, _ = adopt(world, 'protegee', dev)
    assert chain.execute(run_id) == 'suspended' and 'protégés' in world.runs.run(run_id)['message']

    def link(cwd, _):   # recorded as a link, although Windows shows a plain text file
        (cwd / 'cible').write_text('../ailleurs', encoding='utf-8')
        blob = sh(cwd, 'hash-object', '-w', 'cible').strip()
        (cwd / 'cible').unlink()
        sh(cwd, 'update-index', '--add', '--cacheinfo', f'120000,{blob},lien')
    sh(world.root, 'checkout', '-q', '-b', 'liee', 'HEAD')
    link(world.root, '')
    sh(world.root, 'commit', '-qm', 'travail liee')
    sh(world.root, 'checkout', '-q', '-f', 'developpement')
    chain, run_id, _ = adopt(world, 'liee', dev)
    assert chain.execute(run_id) == 'suspended' and 'lien' in world.runs.run(run_id)['message']
    assert dev.calls == []


def test_a_revision_keeps_the_branch_and_adds_the_words(world):
    branch(world, 'saine', good)
    chain, _ = world(Scripted('a'), prepare=False)
    desk = service(world, chain)
    first = desk.reflect(world.project, str(world.root), 'Contrôle la branche saine')
    world.store.decide_framing(first, 'correction', 'U', 'plus de détail')
    second = desk.reflect(world.project, str(world.root), 'Vérifie aussi les noms.', first)
    payload = next(f for f in world.store.framings(world.project) if f['id'] == second)['payload']
    assert [r for r in payload['requirements'] if r.startswith('Demande')] == [
        'Demande : Contrôle la branche saine', 'Demande : Vérifie aussi les noms.']


@pytest.mark.parametrize('idea', ['Crée une branche de test', 'Reprends la branche absente', 'Vérifie la branche developpement',
                                  'Corrige add', 'Quelle est la branche saine ?'])
def test_other_requests_stay_ordinary(world, idea):
    branch(world, 'saine', good)
    assert adoption(world.root, idea) is None
