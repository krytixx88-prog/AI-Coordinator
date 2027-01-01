"""Une étape découpée garde ses parties acceptées quand l'IA disparaît, et chaque auteur compte pour l'indépendance
du contrôle (S2c, Q-D, Q-F). IA simulées, Git et tests réels."""
import pytest

from agents import ADVANCED, AgentError, AgentStatus
import orchestrator as engine
from test_orchestrator import Scripted, good, sh, step, world  # noqa: F401

NOMS = ('x.py', 'y.py', 'z.py')


def _partie(prompt):
    return next((n for n in NOMS if f'ne traite maintenant que `{n}`' in prompt), None)


def _ecrivain(nom, *, panne=None, refus=()):
    """Une IA qui ne sait faire l'étape que par parties. ``panne`` : son forfait s'épuise sur cette partie."""
    agent = Scripted(nom)
    agent.faites = []

    def build(cwd, prompt):
        partie = _partie(prompt)
        agent.faites.append(partie)
        if partie and partie == panne:
            agent.state = AgentStatus('quota', 'Forfait épuisé')
            raise AgentError('quota', 'Forfait épuisé')
        if partie and partie not in refus:
            (cwd / partie).write_text(f'AUTEUR = {nom!r}\n', encoding='utf-8')
            good(cwd, prompt)
    agent.build = build
    return agent


def _mission(world, *agents, lots=('A', 'B')):  # noqa: F811
    chain, run_id = world(*agents, lots=lots)
    world.runs.save_plan(run_id, [step(0, list(NOMS)), *(step(n, [f'autre{n}.py']) for n in range(1, len(lots)))])
    world.runs.update_step(chain._step(run_id, 'planning')['id'], state='skipped')
    return chain, run_id


def _revient(chain, agent):
    agent.state = AgentStatus('ready', 'ok')
    chain.pool.relire()


def _messages(world, run_id):  # noqa: F811
    return ' '.join(e['message'] for e in world.runs.events(run_id))


def _detail(chain, run_id):
    return chain._step(run_id, lot=0)['detail'] or {}


def _seul(world, chain, run_id):  # noqa: F811
    """La seule étape découpée, hors du reste de la mission."""
    repo = chain._prepare(world.runs.run(run_id))
    spec = world.runs.run(run_id)['plan'][0]
    return lambda: chain._build(run_id, chain._framing(world.runs.run(run_id)['framing_id'])['payload'], spec, repo, engine.Control())


def test_les_parties_ecrites_survivent_a_la_disparition_de_l_ia(world):  # noqa: F811
    premiere, seconde = _ecrivain('premiere', panne='z.py'), _ecrivain('seconde')
    seconde.state = AgentStatus('quota', 'Forfait épuisé')
    chain, run_id = _mission(world, premiere, seconde)
    etape = _seul(world, chain, run_id)
    with pytest.raises(engine.Suspended):
        etape()
    repo = chain._repo(run_id)
    assert not (repo / 'x.py').exists() and not chain._git(repo, 'status', '--porcelain').strip()
    assert _detail(chain, run_id)['decoupe']['faites'] == 2
    assert '2 partie(s) sur 3 gardée(s)' in _messages(world, run_id)
    _revient(chain, seconde)
    etape()
    assert seconde.faites == ['z.py']                          # ni x.py ni y.py ne sont refaits
    assert [(repo / n).read_text(encoding='utf-8').split("'")[1] for n in NOMS] == ['premiere', 'premiere', 'seconde']
    detail = _detail(chain, run_id)
    assert set(detail['files']) >= set(NOMS) and 'decoupe' not in detail
    assert [a[0] for a in detail['auteurs']] == ['premiere', 'seconde']
    assert chain._builders(run_id) == {'premiere', 'seconde'}
    assert not chain._git(repo, 'for-each-ref', 'refs/parties').strip()
    base = world.runs.run(run_id)['base_sha']
    assert chain._git(repo, 'rev-list', '--count', f'{base}..HEAD').strip() == '1'      # un seul commit pour l'étape


def test_les_parties_gardees_suivent_un_projet_qui_a_avance(world):  # noqa: F811
    ia = _ecrivain('ia', panne='y.py')
    chain, run_id = _mission(world, ia)
    etape = _seul(world, chain, run_id)
    with pytest.raises(engine.Suspended):
        etape()
    repo = chain._repo(run_id)
    (repo / 'ailleurs.py').write_text('V = 1\n', encoding='utf-8')
    chain._advance(run_id, repo, chain._commit(repo, ['ailleurs.py'], 'autre étape'))
    _revient(chain, ia)
    ia.build = _ecrivain('ia').build
    etape()
    assert all((repo / n).is_file() for n in (*NOMS, 'ailleurs.py'))
    assert '1 partie(s) sur 3 retrouvée(s)' in _messages(world, run_id)


def test_des_parties_devenues_incompatibles_sont_refaites_et_c_est_dit(world):  # noqa: F811
    ia = _ecrivain('ia', panne='y.py')
    chain, run_id = _mission(world, ia)
    etape = _seul(world, chain, run_id)
    with pytest.raises(engine.Suspended):
        etape()
    repo = chain._repo(run_id)
    (repo / 'x.py').write_text('CONTRAIRE = 1\n', encoding='utf-8')
    chain._advance(run_id, repo, chain._commit(repo, ['x.py'], 'contredit'))
    reprise = _ecrivain('ia')
    ia.build = reprise.build
    _revient(chain, ia)
    etape()
    assert reprise.faites[0] is None and set(reprise.faites[1:]) == set(NOMS)      # l'étape entière, puis par parties
    assert 'impossibles à reprendre' in _messages(world, run_id)
    assert not chain._git(repo, 'status', '--porcelain').strip()


def test_une_partie_refusee_deux_fois_abandonne_le_decoupage(world):  # noqa: F811
    ia = _ecrivain('ia', refus=('y.py',))
    chain, run_id = _mission(world, ia)
    etape = _seul(world, chain, run_id)
    with pytest.raises(engine.Suspended):
        etape()
    assert _detail(chain, run_id)['decoupe']['faites'] == 1
    with pytest.raises(engine.Suspended):
        etape()
    assert ia.faites == [None, 'x.py', 'y.py', 'y.py']
    assert 'decoupe' not in _detail(chain, run_id) and 'auteurs' not in _detail(chain, run_id)
    assert 'découpage abandonné' in _messages(world, run_id)


def test_une_application_fermee_apres_la_derniere_partie_ne_refait_rien(world, monkeypatch):  # noqa: F811
    ia = _ecrivain('ia')
    chain, run_id = _mission(world, ia)
    etape, vrai = _seul(world, chain, run_id), chain._git
    monkeypatch.setattr(chain, '_git', lambda where, *a, **k: (_ for _ in ()).throw(KeyboardInterrupt) if '--soft' in a else vrai(where, *a, **k))
    with pytest.raises(KeyboardInterrupt):
        etape()
    monkeypatch.setattr(chain, '_git', vrai)
    appels = len(ia.faites)
    chain._prepare(world.runs.run(run_id))
    etape()
    assert len(ia.faites) == appels and all((chain._repo(run_id) / n).is_file() for n in NOMS)


def test_un_fichier_prevu_et_jamais_ecrit_est_signale_au_controle(world):  # noqa: F811
    ia = _ecrivain('ia')
    fait = ia.build

    def build(cwd, prompt):
        if _partie(prompt) == 'z.py':
            (cwd / 'x.py').write_text('V = 2\n', encoding='utf-8')
        else:
            fait(cwd, prompt)
    ia.build = build
    chain, run_id = _mission(world, ia)
    _seul(world, chain, run_id)()
    assert 'prévu(s) mais non modifié(s) : z.py' in _detail(chain, run_id)['text']


def test_une_mission_ecrite_a_deux_n_est_pas_dite_controlee_independamment(world):  # noqa: F811
    """Sans cela, l'auteur de la première partie jugeait son travail et le contrôle était annoncé indépendant."""
    premiere, seconde = _ecrivain('premiere', panne='z.py'), _ecrivain('seconde')
    chain, run_id = _mission(world, premiere, seconde, lots=('A',))
    avant = seconde.build

    def build(cwd, prompt):
        premiere.state = AgentStatus('ready', 'ok')           # revenue à temps pour le contrôle
        avant(cwd, prompt)
    seconde.build = build
    assert chain.execute(run_id) in ('delivered', 'attention')
    assert {a[0] for a in _detail(chain, run_id)['auteurs']} == {'premiere', 'seconde'}
    assert world.runs.run(run_id)['review']['independent'] is False
    assert chain.independent(run_id)[0] == []
    r = world.runs.run(run_id)
    assert '- Lot 0 : premiere, seconde' in chain._request(r)
    text = chain.report(run_id, chain._framing(r['framing_id'])['payload'], list(NOMS),
                        provisional=r['message'] if r['state'] != 'delivered' else '')
    assert '| Lot 0 | premiere, seconde |' in text


def test_le_niveau_du_controle_suit_l_auteur_le_plus_avance():
    etape = {'agent': 'b', 'model': '', 'level': 1, 'detail': {'auteurs': [['a', '', ADVANCED], ['b', '', 1]]}}
    run = {'plan': [{**step(0), 'difficulty': 'simple'}], 'commands': [['t']]}
    assert engine.review_level(run, [etape]) == ADVANCED
    assert engine.written_by(etape) == [('a', '', ADVANCED), ('b', '', 1)]
    assert engine.written_by({'agent': 'a', 'model': None, 'level': 2, 'detail': None}) == [('a', '', 2)]


def test_deux_corrections_de_deux_ia_comptent_deux_auteurs(world):  # noqa: F811
    """Une étape de correction n'affichait que sa dernière IA : la première pouvait passer pour un regard extérieur."""
    chain, run_id = _mission(world, _ecrivain('ia'), _ecrivain('autre'), lots=('A',))
    etape = chain._step(run_id, lot=0)
    world.runs.update_step(etape['id'], agent='ia', level=ADVANCED)
    detail = {'auteurs': chain._authors(etape['id'], {})}
    world.runs.update_step(etape['id'], agent='autre', level=ADVANCED, detail=detail)
    assert chain._builders(run_id) == {'ia', 'autre'}
    assert [a[0] for a in chain._authors(etape['id'], detail)] == ['ia', 'autre']
