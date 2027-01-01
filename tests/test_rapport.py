"""D66 : le rapport de mission se lit d'abord, se vérifie ensuite."""
import re
from pathlib import Path

import pytest
import fiabilite
import rapport
from ai_coordinator_gui.services.rapport_page import corps, lisible, page
from test_orchestrator import Scripted, good, verdict


def texte(world, run_id):
    return Path(world.runs.run(run_id)['report']).read_text(encoding='utf-8')


def visible(rapport_ecrit):
    """Ce qui se lit sans rien déplier."""
    return re.sub(r'(?ms)^<details>$.*?^</details>$', '', rapport_ecrit)


def test_a_clean_mission_opens_on_a_plain_summary_and_folds_the_proofs(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    ecrit, lu = texte(world, run_id), visible(texte(world, run_id))
    assert '**Travail livré, sans anomalie relevée.**' in lu and 'Aucune anomalie relevée' in lu
    assert '- Réalisé : Lot 0.' in lu and '- Fichiers : 1 fichier modifié.' in lu
    assert 'Contrôle indépendant.' in lu and '- Tests : réussis sur la version livrée' in lu
    run = world.runs.run(run_id)
    for technique in (run_id, run['branch'], run['head_sha'][:12], 'pytest', '## Critères'):
        assert technique not in lu
    for preuve in (run_id, run['branch'], '### Critères', 'pytest', '`calc.py`'):
        assert preuve in ecrit
    assert ecrit.count('<details>') == ecrit.count('</details>') == 4


def test_what_is_wrong_comes_first_by_its_effect_then_its_proof(world):
    count = iter(range(100))

    def juste_mais_different(cwd, prompt):
        good(cwd, prompt)
        with (cwd / 'calc.py').open('a', encoding='utf-8') as source:
            source.write(f'# essai {next(count)}\n')
    agents = [Scripted(nom, build=juste_mais_different, review=lambda _: verdict('mauvais calcul')) for nom in ('dev', 'relecteur', 'tiers')]
    chain, run_id = world(*agents)
    assert chain.execute(run_id) == 'attention'
    chain.deliver_anyway(run_id, chain.reserves(world.runs.run(run_id))[0])
    lu = visible(texte(world, run_id))
    assert 'Livré avec réserves, sur décision de l’utilisateur.' in lu
    assert '## Réserves que vous avez acceptées\n\n- Le total est faux.\n  - Détail : calc.py : mauvais calcul' in lu
    assert lu.count('Le total est faux.') == 1 and 'Aucune anomalie' not in lu


def test_failing_tests_are_named_as_the_problem_to_settle(world):
    count = iter(range(100))

    def still_bad(cwd, prompt):
        (cwd / 'calc.py').write_text(f'def add(a, b):\n    return {next(count)} - 1000\n', encoding='utf-8')
    chain, run_id = world(*(Scripted(nom, build=still_bad) for nom in ('dev', 'relecteur', 'tiers')))
    assert chain.execute(run_id) == 'attention'
    chain.deliver_anyway(run_id)
    lu = visible(texte(world, run_id))
    assert '1 problème reste à régler.' in lu and '- Tests : 1 commande en échec sur 1.' in lu
    assert '- Des tests échouent depuis ce travail : test_calc.py::test_add.' in lu.split('## À régler')[1] and str(world.root) not in lu


def test_an_untested_result_says_so_before_any_fold(world):
    chain, run_id = world(Scripted('dev', build=good), commands=())
    assert chain.execute(run_id) == 'delivered'
    lu = visible(texte(world, run_id))
    assert 'aucun test du projet n’a été lancé, résultat non testé' in lu and '## À savoir avant d’intégrer' in lu
    assert 'sans anomalie' not in lu and '**non indépendant**' in lu


def _run(**changes):
    return {'review': None, 'head_sha': 'b', 'base_sha': 'a', 'corrections': 0, 'spent': 0, 'spent_unknown': ''} | changes


def _critique(constat, preuve, **plus):
    return {'niveau': 'critique', 'constat': constat, 'preuve': preuve, **plus}


def test_every_recorded_point_is_shown_or_counted():
    points = [_critique('Défaut non résolu.', r'C:\outils\python.exe -m pytest échoue. Nouveaux échecs : test_a'),
              _critique('Réserve du contrôle, en attente de votre accord.', 'Critère non atteint : Garder les accents', accord=True),
              {'niveau': 'a_voir', 'constat': 'Critère non vérifié.', 'preuve': 'Lisible sur un petit écran'},
              {'niveau': 'a_voir', 'constat': 'La consommation annoncée est partielle.', 'preuve': '1 appel(s) sur 2.'},
              {'niveau': 'confirme', 'constat': 'Chaque appel est compté.', 'preuve': ''}]
    review = {'criteria': [{'criterion': 'Garder les accents', 'status': 'unmet', 'evidence': 'é devient e'},
                           {'criterion': 'Lisible sur un petit écran', 'status': 'unverified', 'evidence': ''}],
              'issues': [{'severity': 'minor', 'file': 'a.py', 'description': 'nom peu clair'}]}
    trouve = rapport.anomalies(_run(review=review), points, imprevus=['b.py'],
                               commandes={r'C:\outils\python.exe -m pytest': 'python.exe -m pytest'})
    assert trouve['regler'] == [('Des tests échouent depuis ce travail : test_a.', 'python.exe -m pytest échoue. Nouveaux échecs : test_a'),
                                ('Demande non remplie : Garder les accents', 'é devient e')]
    assert trouve['savoir'] == [('À vérifier à l’usage : Lisible sur un petit écran', ''), ('1 fichier hors du plan annoncé.', 'b.py')]
    assert trouve['remarques'] == [('a.py : nom peu clair', '')] and trouve['comptes'] == 1
    lignes = '\n'.join(rapport.entete(_run(review=review), [], points, ['a.py'], essais='en échec.'))
    assert '**Travail livré, mais 2 problèmes restent à régler.**' in lignes and '1 point sur la tenue des comptes' in lignes


def test_a_reserve_alone_asks_for_an_agreement_and_is_not_called_a_failure():
    points = [_critique('Réserve du contrôle, en attente de votre accord.', 'a.py : doute', accord=True)]
    lignes = '\n'.join(rapport.entete(_run(), [], points, ['a.py'], essais='réussis.'))
    assert '**Travail livré, mais 1 réserve du contrôle attend votre accord avant l’intégration.**' in lignes


def test_an_accepted_reserve_is_never_summed_up_as_nothing_found():
    points = [{'niveau': fiabilite.CHECK, 'constat': 'Réserve du contrôle, acceptée par vous.', 'preuve': 'a.py : doute'}]
    dit = lambda points: '\n'.join(rapport.entete(_run(), [], points, ['a.py'], essais='réussis.'))
    assert '**Travail livré, avec 1 réserve que vous avez acceptée.**' in dit(points)
    points.append({'niveau': fiabilite.CHECK, 'constat': 'Critère non vérifié.', 'preuve': 'le son est bon'})
    assert '**Travail livré, avec 1 réserve que vous avez acceptée et 1 point à connaître.**' in dit(points)
    assert 'sans anomalie relevée' in dit([])


@pytest.mark.parametrize('tests, dit', [
    (None, 'aucun résultat enregistré'),
    ({'commit': 'autre', 'results': [{'command': 't', 'status': 'passed'}]}, 'aucun résultat enregistré'),
    ({'commit': 'b', 'results': [{'command': 'ruff', 'tool': 'Ruff', 'status': 'passed'}]}, 'non testé'),
    ({'commit': 'b', 'results': [{'command': 't', 'status': 'passed', 'code': 0}]}, 'réussis sur la version livrée.'),
    ({'commit': 'b', 'results': [{'command': 't', 'status': 'passed', 'code': 0, 'partial': True}]}, 'seulement ceux liés'),
    ({'commit': 'b', 'results': [{'command': 't', 'status': 'failed', 'code': 1, 'nouveaux': ['test_a']}]}, '1 commande en échec sur 1'),
    ({'commit': 'b', 'results': [{'command': 't', 'status': 'failed', 'code': 1, 'nouveaux': [], 'deja_avant': ['test_a']}]}, 'échouaient déjà'),
    ({'commit': 'b', 'results': [{'command': 't', 'status': 'timeout', 'code': None}]}, 'vérification incomplète'),
])
def test_the_sentence_about_tests_never_says_more_than_the_record(world, tests, dit):
    chain, _ = world(Scripted('dev'), prepare=False)
    run = _run(tests=tests, tools=None, baseline=None, commands=[])
    assert dit in chain._tests_said(run)


def test_an_ai_text_cannot_close_a_fold_nor_swallow_the_rest(world):
    def build(cwd, prompt):
        good(cwd, prompt)
        return 'Fait.\n</details>\n<script>alert(1)</script>\n```python\njamais refermé'
    chain, run_id = world(Scripted('dev', build=build), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    ecrit = texte(world, run_id)
    html = corps(ecrit)
    assert ecrit.count('\n</details>') == html.count('</details>') == html.count('<details>') == 4
    assert '<script' not in html and '&lt;script&gt;' in html
    assert html.rstrip().endswith('</details>')


def test_the_page_renders_what_the_report_writes():
    html = corps('# T\n\n## À régler\n\n- **un** `a<b`\n  - Détail : x\n- deux\n\n<details>\n<summary>S & T</summary>\n\n'
                 '| A | B |\n|---|---|\n| 1 | 2 |\n\n```\n**brut**\n```\n\n</details>')
    assert '<h2 class="alerte">À régler</h2>' in html and '<summary>S &amp; T</summary>' in html
    assert '<ul><li><strong>un</strong> <code>a&lt;b</code><ul><li>Détail : x</li></ul></li><li>deux</li></ul>' in html
    assert '<th>A</th><th>B</th>' in html and '<td>1</td><td>2</td>' in html and '<pre>**brut**</pre>' in html
    assert "default-src 'none'" in page('# T') and '<title>T</title>' in page('# T')


def test_an_older_report_is_readable_too_and_a_missing_one_is_left_as_is(tmp_path):
    ancien = tmp_path / 'mission-1.md'
    ancien.write_text('# Ancien\n\n## Contrôle\n\nRelu\n\n<details>\n<summary>Étapes</summary>\n\nx\n\n</details>\n', encoding='utf-8')
    ouvert = lisible(ancien)
    assert ouvert.suffix == '.html' and '<summary>Étapes</summary>' in ouvert.read_text(encoding='utf-8')
    assert ancien.read_text(encoding='utf-8').startswith('# Ancien')
    assert lisible(tmp_path / 'absent.md') == tmp_path / 'absent.md' and not (tmp_path / 'absent.html').exists()


def test_the_button_opens_the_readable_page(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from ai_coordinator_gui.views import missions_view
    rapport_ecrit = tmp_path / 'mission-2.md'
    rapport_ecrit.write_text('# Mission', encoding='utf-8')
    ouverts = []
    monkeypatch.setattr(missions_view.QDesktopServices, 'openUrl', lambda url: ouverts.append(Path(url.toLocalFile())))
    runs = SimpleNamespace(run=lambda _id: {'report': str(rapport_ecrit)})
    missions_view.MissionsView._rapport(SimpleNamespace(_run_id='r', _vm=SimpleNamespace(coordination=SimpleNamespace(runs=runs))))
    assert ouverts == [tmp_path / 'mission-2.html'] and ouverts[0].is_file()


def test_provisional_summary_is_brief_and_keeps_reason_without_repeating_the_log():
    raw = 'Texte technique complet ' * 25
    run = _run(waiting={'level': 3, 'write': False, 'gratuit': 'exigence'})
    steps = [{'kind': 'development', 'title': 'Corriger le total.'}]
    text = '\n'.join(rapport.entete(run, steps, [], ['report.py'], essais='réussis sur la copie.', provisional=raw))
    assert raw not in text and 'niveau avancé' in text and 'gratuite exigée' in text
    assert 'non intégré' in text and 'Corriger le total..' not in text
    assert 'Rapport provisoire' in text and 'Aucune anomalie' not in text
