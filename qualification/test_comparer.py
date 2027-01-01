"""Essais de la comparaison série et parallèle, sur un mini-projet Git jetable (lancés avec la suite)."""
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

import comparer

APP = [sys.executable, '-m', 'pytest', '-q']      # la forme que donne detect_commands

MINI = {
    'calc.py': 'def add(a, b):\n    return a + b\n',
    'texte.py': 'def crier(mot):\n    return mot.upper()\n',
    'liste.py': 'def premier(valeurs):\n    return valeurs[0]\n',
    'test_calc.py': 'from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\ndef test_zero():\n    assert add(0, 0) == 0\n',
    'test_texte.py': 'from texte import crier\n\n\ndef test_crier():\n    assert crier("oui") == "OUI"\n',
    'test_liste.py': ('import pytest\nfrom liste import premier\n\n\ndef test_premier():\n    assert premier([4, 5]) == 4\n\n\n'
                      '@pytest.mark.skip(reason="ignoré exprès")\ndef test_ignore():\n    assert False\n'),
    'sub/test_rien.py': 'def test_rien():\n    assert True\n',
}
SEMES = [
    {'nom': 'addition', 'fichier': 'calc.py', 'avant': 'return a + b', 'apres': 'return a - b',
     'essais': ['test_calc.py::test_add']},
    {'nom': 'majuscules', 'fichier': 'texte.py', 'avant': 'mot.upper()', 'apres': 'mot.lower()',
     'essais': ['test_texte.py::test_crier']},
    {'nom': 'premier', 'fichier': 'liste.py', 'avant': 'valeurs[0]', 'apres': 'valeurs[-1]',
     'essais': ['test_liste.py::test_premier']},
]


class Boite:
    """Une enceinte qui ne fait que donner son environnement : les commandes tournent en simples processus."""

    def __init__(self, copie, maison):
        self.copy, self.own, self.sid, self.mxc = Path(copie), Path(maison) / 'personnel', None, False
        (self.own / 'temp').mkdir(parents=True)

    def command(self, argv, plain=False, temp=None):
        temp = Path(temp) if temp else self.own / 'temp'
        return [str(w) for w in argv], {**dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), str(temp)), 'PYTHONPATH': str(self.copy)}


def ouvreur(tmp_path):
    ouvertes = []

    @contextmanager
    def ouvrir(clone):
        ouvertes.append(clone)
        yield Boite(clone, tmp_path / f'enceinte-{len(ouvertes)}')
    return ouvrir, ouvertes


def projet(tmp_path):
    racine = tmp_path / 'projet'
    for nom, texte in MINI.items():
        (racine / nom).parent.mkdir(parents=True, exist_ok=True)
        (racine / nom).write_text(texte, encoding='utf-8', newline='\n')
    comparer.git(racine, 'init', '-q')
    comparer.git(racine, 'add', '--', *MINI)
    comparer.git(racine, 'commit', '-qm', 'base')
    return racine


def etat(racine):
    """Ce qui prouve que le projet n'a pas bougé : version, état Git, contenu de chaque fichier."""
    fichiers = {str(p.relative_to(racine)): p.read_bytes() for p in racine.rglob('*') if p.is_file() and '.git' not in p.parts}
    return comparer.git(racine, 'rev-parse', 'HEAD'), comparer.git(racine, 'status', '--porcelain', '--ignored'), fichiers


def lancer(tmp_path, **options):
    racine = projet(tmp_path)
    avant = etat(racine)
    ouvrir, ouvertes = ouvreur(tmp_path)
    (tmp_path / 'travail').mkdir()
    resume = comparer.comparer(racine, tmp_path / 'sortie', defauts=options.pop('defauts', SEMES), argv=APP, ouvrir=ouvrir,
                               travail=tmp_path / 'travail', suivre=lambda _texte: None, **options)
    assert etat(racine) == avant                                        # le projet n'est que lu
    assert not any((tmp_path / 'travail').iterdir())                    # le clone jetable est supprimé
    assert json.loads((tmp_path / 'sortie' / 'resume.json').read_text(encoding='utf-8')) == json.loads(json.dumps(resume))
    return racine, resume, ouvertes


def test_three_serial_and_three_grouped_runs_match_and_every_seeded_defect_is_found_in_both(tmp_path):
    racine, resume, ouvertes = lancer(tmp_path, coeurs=4)
    assert resume['erreur'] is None and resume['termine'], resume
    assert resume['commit'] == comparer.git(racine, 'rev-parse', 'HEAD')
    modes = [(p['mode'], p['rang']) for p in resume['passages']]
    assert modes == [('serie', 1), ('parallele', 1), ('serie', 2), ('parallele', 2), ('serie', 3), ('parallele', 3),
                     ('serie', 'défauts'), ('parallele', 'défauts')]
    assert len(ouvertes) == 8                                           # une enceinte par passage
    propres = resume['passages'][:6]
    assert all(p['statut'] == 'passed' and p['essais'] == 6 and p['comptes'] == {'passed': 5, 'skipped': 1} for p in propres)
    assert all(len(p['individus']) == 6 and p['individus']['test_liste.py::test_ignore'] == 'skipped' for p in propres)
    assert all(p['groupes'] == 4 for p in propres if p['mode'] == 'parallele')
    assert resume['propres'] == {'identiques': True, 'differences': [], 'instables': {}, 'essais': [6]}
    assert len(resume['durees']['serie']) == len(resume['durees']['parallele']) == 3
    defauts = resume['defauts']
    assert defauts['tous_detectes'] and defauts['memes_comptes'] and defauts['commit'] != resume['commit']
    assert defauts['detectes'] == {d['nom']: {'serie': True, 'parallele': True} for d in SEMES}
    serie, parallele = resume['passages'][6:]
    assert serie['echecs'] == parallele['echecs'] == sorted(e for d in SEMES for e in d['essais'])
    assert resume['fiabilite_intacte'] and resume['objectif_5_min'] == 'atteint'


def test_without_groups_nothing_is_said_comparable_nor_measured(tmp_path):
    _, resume, _ = lancer(tmp_path, coeurs=1, passages=1)
    assert resume['termine'] and not resume['fiabilite_intacte']
    assert resume['passages'][1]['statut'] == 'non_groupe' and resume['passages'][1]['raison'] == 'moins de 2 cœurs'
    assert resume['propres']['differences'] == ['parallele 1 : non_groupe (moins de 2 cœurs)']
    assert resume['defauts']['detectes']['addition'] == {'serie': True, 'parallele': False}
    assert not resume['defauts']['tous_detectes'] and resume['objectif_5_min'] == 'non mesuré'


def test_a_defect_that_cannot_be_seeded_stops_everything_before_any_run(tmp_path):
    faux = [*SEMES[:2], {**SEMES[2], 'avant': 'introuvable'}]
    _, resume, ouvertes = lancer(tmp_path, defauts=faux)
    assert not ouvertes and not resume['passages'] and not resume['termine']
    assert 'apparaît 0 fois' in resume['erreur'] and resume['objectif_5_min'] == 'non mesuré'


@pytest.mark.parametrize('defauts', [SEMES[:2], [*SEMES[:2], {**SEMES[2], 'fichier': 'calc.py'}]])
def test_fewer_than_three_defects_in_three_files_are_refused(tmp_path, defauts):
    _, resume, ouvertes = lancer(tmp_path, defauts=defauts)
    assert not ouvertes and '3 défauts dans 3 fichiers' in resume['erreur']


def test_the_output_folder_is_new_and_outside_the_project(tmp_path):
    racine = projet(tmp_path)
    (tmp_path / 'deja').mkdir()
    with pytest.raises(FileExistsError):
        comparer.comparer(racine, tmp_path / 'deja', argv=APP, ouvrir=ouvreur(tmp_path)[0])
    with pytest.raises(ValueError, match='hors du projet'):
        comparer.comparer(racine, racine / 'sortie', argv=APP, ouvrir=ouvreur(tmp_path)[0])
    assert not (racine / 'sortie').exists()


def test_an_unknown_commit_is_an_error_never_a_result(tmp_path):
    racine = projet(tmp_path)
    resume = comparer.comparer(racine, tmp_path / 'sortie', commit='0' * 40, defauts=SEMES, argv=APP,
                               ouvrir=ouvreur(tmp_path)[0], suivre=lambda _texte: None)
    assert resume['erreur'] and not resume['termine'] and not resume['passages']


def un(mode, rang, statut='passed', echecs=(), comptes=None):
    return {'mode': mode, 'rang': rang, 'statut': statut, 'raison': '', 'echecs': None if echecs is None else sorted(echecs),
            'comptes': comptes if comptes is not None else {'passed': 9 - len(echecs or ()), **({'failed': len(echecs)} if echecs else {})},
            'duree_murale_s': 10.0,
            'individus': {**{f't.py::test_{i}': 'passed' for i in range(9 - len(echecs or ()))},
                          **{e: 'failed' for e in echecs or ()}}}


def test_a_test_whose_result_changes_between_runs_is_noted_unstable_with_its_runs():
    propres = [un('serie', 1), un('parallele', 1, 'failed', ['t.py::a']), un('serie', 2), un('parallele', 2),
               un('serie', 3, 'failed', ['t.py::a', 't.py::b']), un('parallele', 3)]
    differences, instables = comparer.analyser(propres)
    assert instables == {'t.py::a': ['parallele 1', 'serie 3'], 't.py::b': ['serie 3']}
    assert len(differences) == 2 and differences[0].startswith('parallele 1 : ')
    same = [un('serie', 1, 'failed', ['t.py::a']), un('parallele', 1, 'failed', ['t.py::a'])]
    assert comparer.analyser(same) == ([], {})      # un échec constant n'est pas instable


def test_unnamed_failures_timeouts_and_missing_totals_are_differences():
    propres = [un('serie', 1), un('parallele', 1, 'failed', None), un('serie', 2, 'timeout'),
               {**un('parallele', 2), 'comptes': None}]
    differences, _ = comparer.analyser(propres)
    assert differences == ['parallele 1 : échecs non nommés', 'serie 2 : timeout',
                           'parallele 2 : passed, dernière ligne de pytest absente']


def test_facts_of_a_result_follow_pytest_last_line_and_never_invent_names():
    sortie = 'FAILED t.py::a - x\n==== 1 failed, 3 passed, 1 skipped, 2 errors, 4 warnings, 2 subtests passed in 3.20s ====\n'
    vu = comparer.faits({'status': 'failed', 'output': sortie, 'failed': ['t.py::a'], 'duration_s': 3.2})
    assert vu['comptes'] == {'failed': 1, 'passed': 3, 'skipped': 1, 'error': 2, 'subtests passed': 2}
    assert vu['essais'] == 5 and vu['echecs'] == ['t.py::a']
    assert comparer.faits({'status': 'failed', 'output': sortie})['echecs'] is None
    assert comparer.faits({'status': 'error', 'output': 'Non lancé'})['comptes'] is None
    assert comparer.faits(None, 'mode MXC')['statut'] == 'non_groupe'


def test_detection_needs_every_covering_test_named_in_each_mode_and_the_goal_needs_reliability():
    defauts = [{'nom': 'd', 'essais': ['t.py::a', 't.py::b']}]
    propres = [dict(un(mode, 1), individus={'t.py::a': 'passed', 't.py::b': 'passed'})
               for mode in ('serie', 'parallele')]
    assert comparer.detecter(defauts, un('serie', 0, 'failed', ['t.py::a', 't.py::b', 't.py::c']),
                             un('parallele', 0, 'failed', ['t.py::a']), propres) == {'d': {'serie': True, 'parallele': False}}
    assert comparer.detecter(defauts, un('serie', 0, 'failed', None), None, propres) == {'d': {'serie': False, 'parallele': False}}
    rapides, lent = [un('parallele', i) for i in (1, 2, 3)], {**un('parallele', 3), 'duree_murale_s': 301.0}
    assert comparer.objectif(rapides, True) == 'atteint'
    assert comparer.objectif(rapides, False) == 'non atteint'
    assert comparer.objectif([*rapides[:2], lent], True) == 'non atteint'
    assert comparer.objectif([*rapides[:2], un('parallele', 3, 'timeout')], True) == 'non mesuré'


def test_the_defects_seeded_in_this_repository_still_apply_and_name_existing_tests():
    assert len({d['fichier'] for d in comparer.DEFAUTS}) >= 3
    for d in comparer.DEFAUTS:
        assert (comparer.RACINE / d['fichier']).read_text(encoding='utf-8').count(d['avant']) == 1, d['nom']
        for essai in d['essais']:
            fichier, *_, nom = essai.split('::')
            assert fichier.startswith('tests/'), essai      # testpaths : ailleurs, la commande comparée ne le lance pas
            assert f'def {nom}(' in (comparer.RACINE / fichier).read_text(encoding='utf-8'), essai


def test_incomplete_proof_never_qualifies():
    p = {**un('serie', 1, 'failed', ['a']), 'incomplet': True}
    assert comparer.analyser([p])[0]
    assert not comparer.detecter([{'nom': 'd', 'essais': ['a']}], p, p, [p])['d']['serie']
    assert comparer.objectif([p], True, 1) == 'non mesuré'


def test_total_time_includes_setup():
    p = {**un('parallele', 1), 'duree_totale_s': 305}
    assert comparer.objectif([p], True, 1) == 'non atteint'


@pytest.mark.parametrize('extra', [False, True])
def test_seeded_disagreement_blocks_success(tmp_path, monkeypatch, extra):
    names = [e for d in SEMES for e in d['essais']]
    clean = {e: 'passed' for e in names + ['other']}
    runs = iter([dict(un('serie', 1), individus=clean), dict(un('parallele', 1), individus=clean),
                 un('serie', 2, 'failed', names + ['other']),
                 un('parallele', 2, 'failed', names + (['different'] if extra else []))])
    monkeypatch.setattr(comparer, 'passage', lambda *args: dict(next(runs), essais=9))
    _, result, _ = lancer(tmp_path, coeurs=4, passages=1)
    assert result['defauts']['tous_detectes'] and result['defauts']['differences']
    assert not result['fiabilite_intacte']

def test_memes_comptes_etats_differents_ou_preuve_absente():
    a = {**un('serie', 1, comptes={'passed': 1, 'skipped': 1}),
         'individus': {'t.py::a': 'passed', 't.py::b': 'skipped'}}
    b = {**a, 'mode': 'parallele', 'individus': {'t.py::a': 'skipped', 't.py::b': 'passed'}}
    assert comparer.analyser([a, b])[0]
    assert comparer.analyser([a, {**b, 'individus': None}])[0]
    assert comparer.analyser([a, {**b, 'individus': a['individus']}])[0] == []


def test_loss_of_individual_proof_refuses_same_counts():
    p = comparer.faits({'status': 'passed', 'output': '1 passed, 1 skipped in 0.01s', 'failed': []})
    assert comparer.analyser([dict(p, mode='serie', rang=1), dict(p, mode='parallele', rang=1)])[0]

def test_preserves_xfail_xpass_and_skip_across_modes(tmp_path, monkeypatch):
    monkeypatch.setitem(MINI, 'test_calc.py', MINI['test_calc.py'] + """
import pytest
@pytest.mark.xfail(reason="expected")
def test_xfail():
    assert False
@pytest.mark.xfail(reason="surprise")
def test_xpass():
    assert True
""")
    _, resume, _ = lancer(tmp_path, coeurs=4, passages=1)
    assert resume['fiabilite_intacte'], resume
    for p in resume['passages']:
        assert p['individus']['test_calc.py::test_xfail'] == 'xfailed'
        assert p['individus']['test_calc.py::test_xpass'] == 'xpassed'
        assert p['individus']['test_liste.py::test_ignore'] == 'skipped'


def test_named_failures_come_from_full_report_not_display_tail():
    result = {'status': 'failed', 'output': '1 failed, 1 passed in 0.1s',
              'preuve_individuelle': {'t.py::a': 'failed', 't.py::b': 'passed'}}
    assert comparer.faits(result)['echecs'] == ['t.py::a']


def test_seeded_defect_requires_a_new_failure_from_clean_reference(tmp_path, monkeypatch):
    # The addition witness already fails before the mutation: it cannot prove detection.
    monkeypatch.setitem(MINI, 'test_calc.py', MINI['test_calc.py'].replace('== 5', '== 42'))
    _, result, _ = lancer(tmp_path, coeurs=4, passages=1)
    assert result['propres']['identiques']
    assert result['defauts']['detectes']['addition'] == {'serie': False, 'parallele': False}
    assert not result['fiabilite_intacte'] and result['objectif_5_min'] == 'non atteint'


@pytest.mark.parametrize('change', ['missing', 'extra', 'replaced'])
def test_seeded_report_must_cover_same_identifiers(tmp_path, monkeypatch, change):
    names = {e for d in SEMES for e in d['essais']}
    baseline = {**{e: 'passed' for e in names}, 't.py::other': 'passed'}
    seeded = {e: 'failed' for e in names}
    if change != 'missing':
        seeded['t.py::different' if change == 'replaced' else 't.py::other'] = 'passed'
    if change == 'extra':
        seeded['t.py::different'] = 'passed'
    def p(mode, states):
        failed = sorted(k for k, v in states.items() if v == 'failed')
        counts = {s: list(states.values()).count(s) for s in set(states.values())}
        return {**un(mode, 1, 'failed' if failed else 'passed', failed, counts),
                'individus': states, 'essais': len(states)}
    runs = iter([p('serie', baseline), p('parallele', baseline),
                 p('serie', seeded), p('parallele', seeded)])
    monkeypatch.setattr(comparer, 'passage', lambda *args: next(runs))
    _, result, _ = lancer(tmp_path, coeurs=4, passages=1)
    assert result['propres']['identiques'] and result['defauts']['tous_detectes']
    assert result['defauts']['differences'] and not result['fiabilite_intacte']


def test_complete_plan_includes_same_named_test_file_in_both_modes(tmp_path, monkeypatch):
    # Like this repository's two test_ressources.py files, pytest needs
    # a distinct command for the deeper test_calc.py.
    monkeypatch.setitem(MINI, 'sub/test_calc.py',
                        'def test_supplementaire():\n    assert True\n')
    racine = projet(tmp_path)
    avant = etat(racine)
    ouvrir, ouvertes = ouvreur(tmp_path)
    monkeypatch.setattr(comparer, 'detect_commands', lambda _: [
        [*APP, '--ignore=sub/test_calc.py'], [*APP, 'sub/test_calc.py']])
    result = comparer.comparer(racine, tmp_path / 'sortie', defauts=SEMES,
                                ouvrir=ouvrir, coeurs=4, passages=1,
                                suivre=lambda _: None)
    assert etat(racine) == avant
    assert len(ouvertes) == 4  # each whole pass uses one enclosure
    assert result['fiabilite_intacte'], result
    assert result['non_comparees'] == [] and len(result['commandes']) == 2
    assert all(len(p['commandes']) == 2 and p['commandes'][1]['mode'] == 'serie'
               and p['duree_totale_s'] >= p['duree_murale_s']
               for p in result['passages'])
    assert all(len(result['durees_totales'][mode]) == 1 for mode in ('serie', 'parallele'))
    assert all(p['individus']['sub/test_calc.py::test_supplementaire'] == 'passed'
               and len(p['individus']) == 7 for p in result['passages'])
    assert all(p['comptes'] == {'passed': 6, 'skipped': 1}
               for p in result['passages'][:2])


def test_failure_in_separate_command_keeps_full_proof(tmp_path, monkeypatch):
    monkeypatch.setitem(MINI, 'sub/test_calc.py',
                        'def test_supplementaire():\n    assert False\n')
    racine = projet(tmp_path)
    monkeypatch.setattr(comparer, 'detect_commands', lambda _: [
        [*APP, '--ignore=sub/test_calc.py'], [*APP, 'sub/test_calc.py']])
    result = comparer.comparer(racine, tmp_path / 'sortie', defauts=SEMES,
                                ouvrir=ouvreur(tmp_path)[0], coeurs=4, passages=1,
                                suivre=lambda _: None)
    assert all('sub/test_calc.py::test_supplementaire' in p['echecs']
               for p in result['passages'])
    assert all(p['statut'] == 'failed' for p in result['passages'])
    assert result['fiabilite_intacte']  # equal detection is not a green test suite


def test_contrepreuves_independantes_detectent_et_revelent_un_survivant(tmp_path):
    racine = projet(tmp_path)
    avant = etat(racine)
    ouvrir, ouvertes = ouvreur(tmp_path)
    survive = {**SEMES[0], 'nom': 'cas non couvert',
               'apres': 'return 99 if a == 1 and b == 1 else a + b'}
    sortie = tmp_path / 'contrepreuves'
    resume = comparer.contrepreuves(racine, sortie, [SEMES[0], survive], argv=APP,
                                      ouvrir=ouvrir, suivre=lambda _: None)
    assert resume['erreur'] is None and resume['termine'], resume
    assert [(m['nom'], m['verdict']) for m in resume['mutations']] == [('addition', 'détecté'), ('cas non couvert', 'survit')]
    assert resume['compteurs'] == {'détecté': 1, 'survit': 1, 'non concluant': 0}
    assert not resume['tous_detectes'] and len(ouvertes) == 3
    assert len({m['sha'] for m in resume['mutations']}) == 2
    assert etat(racine) == avant
    assert {p.name for p in sortie.iterdir()} == {'resume.json'}


@pytest.mark.parametrize('bad', [
    {**SEMES[0], 'fichier': '../calc.py'},
    {**SEMES[0], 'fichier': 'C:/calc.py'},
    {**SEMES[0], 'fichier': 'test_calc.py'},
    {**SEMES[0], 'fichier': 'absent.py'},
    {**SEMES[0], 'avant': 'introuvable'},
    {**SEMES[0], 'apres': 'return ('},
])
def test_contrepreuves_refusent_entree_non_sure_avant_execution(tmp_path, bad):
    racine = projet(tmp_path)
    avant = etat(racine)
    ouvrir, ouvertes = ouvreur(tmp_path)
    rapport = comparer.contrepreuves(racine, tmp_path / 'rapport', [bad], argv=APP, ouvrir=ouvrir, suivre=lambda _: None)
    assert not rapport['termine'] and rapport['erreur'] and not ouvertes
    assert not rapport['tous_detectes'] and etat(racine) == avant


def test_contrepreuves_temoins_absents_ne_sont_pas_des_survivants(tmp_path):
    racine = projet(tmp_path)
    ouvrir, ouvertes = ouvreur(tmp_path)
    d = {**SEMES[0], 'essais': ['test_calc.py::test_non_collecte']}
    r = comparer.contrepreuves(racine, tmp_path / 'rapport', [d], argv=APP, ouvrir=ouvrir, suivre=lambda _: None)
    assert not r['termine'] and 'témoin' in r['erreur'] and len(ouvertes) == 1 and not r['mutations']


def test_contrepreuves_ne_confondent_pas_erreur_collecte_et_detection(tmp_path):
    racine = projet(tmp_path)
    ouvrir, ouvertes = ouvreur(tmp_path)
    d = {**SEMES[0], 'avant': 'def add(a, b):', 'apres': 'raise RuntimeError("essai")\ndef add(a, b):'}
    r = comparer.contrepreuves(racine, tmp_path / 'rapport', [d], argv=APP, ouvrir=ouvrir, suivre=lambda _: None)
    assert r['termine'] and not r['tous_detectes'] and r['mutations'][0]['verdict'] == 'non concluant'
    assert len(ouvertes) == 2


def test_contrepreuves_sortie_exterieure_et_neuve(tmp_path):
    racine = projet(tmp_path)
    ouvrir, ouvertes = ouvreur(tmp_path)
    with pytest.raises(ValueError, match='hors du projet'):
        comparer.contrepreuves(racine, racine / 'rapport', [SEMES[0]], argv=APP, ouvrir=ouvrir)
    sortie = tmp_path / 'existe'
    sortie.mkdir()
    with pytest.raises(FileExistsError):
        comparer.contrepreuves(racine, sortie, [SEMES[0]], argv=APP, ouvrir=ouvrir)
    assert not ouvertes
