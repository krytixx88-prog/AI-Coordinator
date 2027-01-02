import hashlib
import subprocess
import pytest
from framing_sources import (collect_project, collect_sources, etat_sources,
                             inventaire, selection)


def _commit(checkout, fichiers, message='more'):
    for nom, contenu in fichiers.items():
        cible = checkout / nom
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(contenu, encoding='utf-8')
    subprocess.run(['git', '-C', str(checkout), 'add', '--', *fichiers], check=True,
                   capture_output=True)
    subprocess.run(['git', '-C', str(checkout), '-c', 'user.name=Test',
                    '-c', 'user.email=test@example.invalid',
                    '-c', 'commit.gpgsign=false', 'commit', '-m', message],
                   check=True, capture_output=True)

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


def test_explicit_code_is_pinned_and_does_not_change_document_inventory(checkout):
    from framing_sources import collect_named_code_sources
    files = {'src/measure.py': 'def measure():\n    return 35\n',
             'tests/test_measure.py': 'assert measure() == 35\n'}
    _commit(checkout, files)
    revision, docs = inventaire(checkout)
    assert not set(files) & docs.keys()
    (checkout / 'src/measure.py').write_text('UNCOMMITTED', encoding='utf-8')
    result = collect_named_code_sources(checkout, revision, list(files), max_chars=500)
    assert result['sources'] == {revision + ':' + name: text for name, text in files.items()}
    assert not result['missing']
    assert result['budget_reste'] == 500 - sum(len(text.encode('utf-8')) for text in files.values())
    assert not set(files) & collect_project(checkout)['manifeste'].keys()


def test_explicit_code_missing_or_too_large_is_not_a_partial_proof(checkout, monkeypatch):
    import framing_sources as f
    files = {'large.py': 'x' * 40, 'small.py': 'x = 1\n'}
    _commit(checkout, files)
    revision, _ = inventaire(checkout)
    actual = f._git
    oid = actual(checkout, 'rev-parse', 'HEAD:large.py').stdout.decode().strip()
    def checked(root, *argv):
        assert argv != ('cat-file', 'blob', oid), 'too large source should not be read'
        return actual(root, *argv)
    monkeypatch.setattr(f, '_git', checked)
    result = f.collect_named_code_sources(checkout, revision, ['large.py','small.py','absent.py'], max_chars=8)
    assert result['sources'] == {revision + ':small.py': files['small.py']}
    assert [s.split(':', 1)[0] for s in result['missing']] == ['large.py','absent.py']
    assert result['budget_reste'] == 2


def test_explicit_code_does_not_read_archives_traversal_or_secret_material(checkout):
    from framing_sources import collect_named_code_sources
    fake = 'gh' + 'p_' + 'X' * 32
    files = {'archives/old.py': 'OLD', '.local/private.py': 'PRIVATE',
             'secret.py': 'SECRET', 'src/exposed.py': 'key = ' + repr(fake),
             'src/binary.py': 'x\0y', 'src/public.py': 'def hello(): return 1\n'}
    _commit(checkout, files)
    revision, _ = inventaire(checkout)
    paths = [*files, '../src/public.py','/src/public.py','C:/src/public.py','src/./public.py']
    result = collect_named_code_sources(checkout, revision, paths, max_chars=500)
    assert result['sources'] == {revision + ':src/public.py': files['src/public.py']}
    assert len(result['missing']) == len(paths) - 1
    assert fake not in str(result)  # do not leak even within the diagnostics

@pytest.mark.parametrize('path', ['../outside', '/outside', 'C:/outside', 'a\\b'])
def test_invalid_path(checkout, path):
    with pytest.raises(ValueError):
        collect_sources(checkout, [path])


def test_deterministic_structure_extraction():
    from framing_sources import extraire_structure
    texte = ("# Titre\n\n| Chantier | Etat |\n|---|---|\n| A | fait |\n| B | ouvert |\n\n"
             "- item un\n- item deux\n\n```\n# pas un titre\n```\n")
    extrait = extraire_structure(texte)
    assert '[H1] Titre' in extrait
    assert 'A | fait' in extrait and 'B | ouvert' in extrait
    assert '[item] - item un' in extrait
    assert 'pas un titre' not in extrait
    assert extraire_structure(texte) == extrait          # déterministe, sans IA
    borne = extraire_structure(texte, max_chars=20)
    assert len(borne) <= 20


def test_collection_includes_the_deterministic_structure(checkout):
    _commit(checkout, {'TASKS.md': '# Suivi\n\n| Chantier | Etat |\n|---|---|\n| A | fait |\n'})
    data = collect_project(checkout)
    assert '[H1] Suivi' in data['structure']
    assert 'A | fait' in data['structure']


def test_generic_selection_does_not_depend_on_project_layout(checkout):
    _commit(checkout, {'docs/GUIDE.md': 'guide', 'TASKS.md': 'taches',
                       'notes/SUIVI.md': 'suivi', 'README.md': 'readme'})
    _, documents = inventaire(checkout)
    ordre = selection(documents)
    # Route et priorités d'abord, puis gouvernance, puis le reste.
    assert ordre.index('TASKS.md') < ordre.index('README.md')
    assert ordre.index('notes/SUIVI.md') < ordre.index('README.md')
    assert ordre.index('README.md') < ordre.index('docs/GUIDE.md')


def test_route_document_read_before_a_large_rules_file(checkout):
    _commit(checkout, {'AGENTS.md': 'r' * 25000, 'TASKS.md': 't' * 15000,
                       'docs/ROADMAP.md': 'p' * 19000})
    data = collect_project(checkout, max_chars=30000)
    lus = [ref.split(':', 1)[1] for ref in data['sources']]
    assert lus[:2] == ['TASKS.md', 'docs/ROADMAP.md']
    assert 'AGENTS.md' in lus
    assert any('partiel' in raison for raison in data['missing'])


def test_manifest_segments_match_read_text(checkout):
    _commit(checkout, {'TASKS.md': 'é🙂\n' * 2000})
    data = collect_project(checkout, max_chars=30000)
    for chemin, info in data['manifeste'].items():
        brut = data['sources'][data['revision'] + ':' + chemin].encode('utf-8')
        for segment in info['segments']:
            assert hashlib.sha256(brut[segment['start']:segment['end']]).hexdigest() == \
                segment['digest']


def test_reuse_skips_unchanged_documents_and_detects_changes(checkout):
    _commit(checkout, {'TASKS.md': 'taches v1'})
    premier = collect_project(checkout, max_chars=30000)
    precedents = {chemin: info['oid'] for chemin, info in premier['manifeste'].items()}
    assert etat_sources(checkout, {c: o for c, o in precedents.items()})['inchange']
    second = collect_project(checkout, max_chars=30000, precedents=precedents)
    assert second['inchange'] and second['sources'] == {}
    assert set(second['reutilises']) == set(precedents)
    # Un document modifié est relu ; les autres restent réutilisés.
    _commit(checkout, {'TASKS.md': 'taches v2'})
    troisieme = collect_project(checkout, max_chars=30000, precedents=precedents)
    assert not troisieme['inchange']
    assert [ref.split(':', 1)[1] for ref in troisieme['sources']] == ['TASKS.md']
    # Une suppression est aussi un changement.
    subprocess.run(['git', '-C', str(checkout), 'rm', '-q', 'TASKS.md'], check=True,
                   capture_output=True)
    subprocess.run(['git', '-C', str(checkout), '-c', 'user.name=Test',
                    '-c', 'user.email=test@example.invalid', 'commit', '-m', 'remove'],
                   check=True, capture_output=True)
    etat = etat_sources(checkout, {c: o for c, o in precedents.items()})
    assert not etat['inchange'] and etat['disparus'] == ['TASKS.md']


def test_a_survey_reads_many_documents_with_few_git_processes(checkout, monkeypatch):
    import framing_sources as f
    _commit(checkout, {f'docs/CHANTIER_{n}.md': f'# Suivi {n}\n\n- Chantier {n} reste a faire\n' for n in range(30)}
            | {'docs/CAHIER.md': '# Cahier\n\n## Regle\n\nToujours hors ligne.\n'})
    f.BLOBS.clear()
    calls, real = [], f.subprocess.run
    monkeypatch.setattr(f.subprocess, 'run', lambda cmd, **k: (calls.append(cmd), real(cmd, **k))[1])
    found = f.relever(checkout)['elements']
    assert sum('cat-file' in c for c in calls) <= 3
    assert not any(e['genre'] == 'section' for e in found.values())      # read whole elsewhere: exigences.py


def test_unread_documents_are_counted_not_all_named():
    from framing import names
    assert names(['a', 'a', 'b']) == ['a', 'b']
    said = names([f'{n}.md' for n in range(1000)])
    assert len(said) == 61 and '940 autres' in said[-1]


def test_reading_copy_leaves_the_project_index_alone(checkout):
    from reflection import snapshot
    before = (checkout / '.git' / 'index').read_bytes()
    with snapshot(checkout, 'HEAD') as (folder, files):
        assert files and {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()} == files
    assert (checkout / '.git' / 'index').read_bytes() == before


def test_founding_versions_are_pinned_even_across_a_rename_and_deletion(checkout):
    import framing_sources as f

    _commit(checkout, {'docs/Vision initiale.md': 'Priorité au local.', 'archives/CAHIER.md': 'Avant.',
                       'docs/FONDEMENTS_IHM.adoc': 'Clavier.', 'vendor/VISION.md': 'Externe.'})
    avant, _ = inventaire(checkout)
    f._git(checkout, 'rm', 'docs/Vision initiale.md')
    _commit(checkout, {'docs/VISION.md': 'Priorité au local.', 'docs/Évolutions_post-V1.md': 'Après.',
                       'docs/DÉCISIONS.rst': 'Accord.'})
    revision, documents = inventaire(checkout, archives=True)
    assert {c for c, _, _ in f.documents_fondateurs(checkout)} == {
        'docs/VISION.md', 'docs/FONDEMENTS_IHM.adoc', 'docs/Évolutions_post-V1.md', 'docs/DÉCISIONS.rst'}
    _commit(checkout, {'docs/VISION.md': 'Trop tard.'})
    versions = list(f.corpus(checkout, revision, documents))
    assert all(c != 'vendor/VISION.md' and data != b'Trop tard.' for _, c, _, _, _, data in versions)
    anciens = [(r, c) for r, c, _, _, actif, _ in versions if not actif]
    assert set(anciens) == {(avant, 'docs/Vision initiale.md'), (revision, 'archives/CAHIER.md')}
    assert len({(c, oid) for _, c, oid, *_ in versions}) == len(versions)


def test_interrupted_blob_is_not_cached_as_complete(checkout, monkeypatch):
    import framing_sources as f

    _, documents = inventaire(checkout)
    oid = documents['AGENTS.md'][0]
    f.BLOBS.pop(oid, None)
    real = f.subprocess.run

    def interrupted(cmd, **kwargs):
        answer = real(cmd, **kwargs)
        if 'cat-file' in cmd:
            assert kwargs['env']['GIT_NO_LAZY_FETCH'] == '1'
            answer.stdout = answer.stdout[:-2]
        return answer

    with monkeypatch.context() as patch:
        patch.setattr(f.subprocess, 'run', interrupted)
        with pytest.raises(ValueError, match='tronqué'):
            f.blobs(checkout, [oid])
    assert oid not in f.BLOBS
    assert f.blobs(checkout, [oid])[oid] == b'Original rules'


def _survey_revision(checkout, first, second):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': first})
    before = f.relever(checkout)['elements']
    known = [f.empreinte(e) for e in before.values()]
    previous = {c: oid for c, (oid, _) in f.inventaire(checkout)[1].items()}
    _commit(checkout, {'TASKS.md': second})
    after = f.relever(checkout, previous, connus=known)['elements']
    return before, after


def test_survey_keeps_change_beyond_display_truncation(checkout):
    prefix = 'Exigence longue ' * 35
    before, after = _survey_revision(checkout, '# Suivi\n- ' + prefix + 'interdire', '# Suivi\n- ' + prefix + 'autoriser')
    old = next(e for e in before.values() if e['genre'] == 'item')
    new = next(e for e in after.values() if e['genre'] == 'item')
    assert old['texte'] == new['texte']  # identical display, but changed underlying requirement


def test_survey_keeps_same_phrase_moved_to_other_section(checkout):
    before, after = _survey_revision(checkout, '# Suivi\n## En cours\n- Activer le mode.\n## Reporté\n',
                                     '# Suivi\n## En cours\n## Reporté\n- Activer le mode.\n')
    assert any(e['texte'] == 'Activer le mode.' and e['section'][-1][1] == 'reporté'
               for e in after.values())


def test_survey_keeps_same_phrase_added_in_another_section(checkout):
    _, after = _survey_revision(checkout, '# Suivi\n## Local\n- Vérifier les accès.\n## Distant\n',
                               '# Suivi\n## Local\n- Vérifier les accès.\n## Distant\n- Vérifier les accès.\n')
    matches = [e for e in after.values() if e['texte'] == 'Vérifier les accès.']
    assert len(matches) == 1 and matches[0]['section'][-1][1] == 'distant'


def test_survey_keeps_added_occurrence_without_repaying_original(checkout):
    _, after = _survey_revision(checkout, '# Suivi\n- Contrôler\n',
                               '# Suivi\n- Contrôler\n- Contrôler\n')
    assert [e['texte'] for e in after.values()] == ['Contrôler']


def test_survey_line_shift_reuses_existing_content(checkout):
    _, after = _survey_revision(checkout, '# Suivi\n- Contrôler\n',
                               '# Suivi\n\n\n- Contrôler\n- Nouveau\n')
    assert [e['texte'] for e in after.values()] == ['Nouveau']


def test_survey_legacy_short_hash_cannot_hide_a_changed_document(checkout):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': '# Suivi\n- Même texte\n'})
    previous = {c: oid for c, (oid, _) in f.inventaire(checkout)[1].items()}
    known = [hashlib.sha256('TASKS.md\0Même texte'.encode()).hexdigest()[:12]]
    _commit(checkout, {'TASKS.md': '# Suivi renversé\n- Même texte\n'})
    after = f.relever(checkout, previous, connus=known)['elements']
    assert any(e['texte'] == 'Même texte' for e in after.values())


def _survey_pass(checkout, previous, known):
    import framing_sources as f
    result = f.relever(checkout, previous, connus=known)
    # The historical service accumulated the whole history; the new result,
    # when present, is the exact current set the service must persist.
    current = result.get('empreintes', [*known, *[f.empreinte(e) for e in result['elements'].values()]])
    return result, {c: oid for c, (oid, _) in f.inventaire(checkout)[1].items()}, current


def test_survey_reappearing_previous_version_is_not_filtered(checkout):
    _commit(checkout, {'TASKS.md': '# Suivi\n- Règle A\n'})
    _, previous, known = _survey_pass(checkout, {}, [])
    _commit(checkout, {'TASKS.md': '# Suivi\n- Règle B\n'})
    second, previous, known = _survey_pass(checkout, previous, known)
    assert any(e['texte'] == 'Règle B' for e in second['elements'].values())
    _commit(checkout, {'TASKS.md': '# Suivi\n- Règle A\n'})
    third, _, _ = _survey_pass(checkout, previous, known)
    assert any(e['texte'] == 'Règle A' for e in third['elements'].values())


def test_survey_reintroduced_document_is_not_filtered(checkout):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': '# Suivi\n- Règle A\n'})
    _, previous, known = _survey_pass(checkout, {}, [])
    f._git(checkout, 'rm', 'TASKS.md')
    _commit(checkout, {'README.md': 'Règle retirée du relevé'})
    _, previous, known = _survey_pass(checkout, previous, known)
    _commit(checkout, {'TASKS.md': '# Suivi\n- Règle A\n'})
    third, _, _ = _survey_pass(checkout, previous, known)
    assert any(e['texte'] == 'Règle A' for e in third['elements'].values())


def test_survey_preserves_unchanged_document_and_filters_only_current_lines(checkout):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': '# Suivi\n- Inchangé\n- Ancien\n',
                       'docs/ROADMAP.md': '# Plan\n- Indépendant\n'})
    first, previous, known = _survey_pass(checkout, {}, [])
    independent = {f.empreinte(e) for e in first['elements'].values() if e['source'] == 'docs/ROADMAP.md'}
    stale = next(f.empreinte(e) for e in first['elements'].values() if e['texte'] == 'Ancien')
    _commit(checkout, {'TASKS.md': '# Suivi\n- Inchangé\n- Nouveau\n'})
    second, _, current = _survey_pass(checkout, previous, known)
    assert [e['texte'] for e in second['elements'].values()] == ['Nouveau']
    assert independent <= set(current)
    assert stale not in current


def test_survey_follows_changed_anchor_into_unchanged_document(checkout):
    _commit(checkout, {'TASKS.md': '# Suivi\n- Voir [premier](docs/DETAIL.md#premier)\n',
                       'docs/DETAIL.md': '# Premier\n- Premier travail\n# Second\n- Second travail\n'})
    first, previous, known = _survey_pass(checkout, {}, [])
    assert any(e['texte'] == 'Premier travail' for e in first['elements'].values())
    assert not any(e['texte'] == 'Second travail' for e in first['elements'].values())
    _commit(checkout, {'TASKS.md': '# Suivi\n- Voir [second](docs/DETAIL.md#second)\n'})
    after, _, _ = _survey_pass(checkout, previous, known)
    assert any(e['texte'] == 'Second travail' for e in after['elements'].values())
    assert not any(e['texte'] == 'Premier travail' for e in after['elements'].values())


def test_survey_reads_plain_documentary_link(checkout):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': '# Suivi\n- Voir [détails](docs/DETAIL.md)\n',
                       'docs/DETAIL.md': '# Détails\n- Travail lié\n'})
    assert any(e['texte'] == 'Travail lié' for e in f.relever(checkout)['elements'].values())


def test_survey_added_link_reaches_already_known_blob(checkout):
    _commit(checkout, {'TASKS.md': '# Suivi\n- Travail local\n',
                       'docs/DETAIL.md': '# Détails\n- Travail lié\n'})
    _, previous, known = _survey_pass(checkout, {}, [])
    _commit(checkout, {'TASKS.md': '# Suivi\n- Voir [détails](docs/DETAIL.md#détails)\n'})
    after, _, _ = _survey_pass(checkout, previous, known)
    assert any(e['texte'] == 'Travail lié' for e in after['elements'].values())


def test_survey_resumes_unread_rows_on_unchanged_blob(checkout):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': '# Suivi\n- Premier point\n- Deuxième point\n- Troisième point\n'})
    first = f.relever(checkout, max_chars=43)
    assert 'TASKS.md' in first['laisses']
    known = first.get('empreintes', [f.empreinte(e) for e in first['elements'].values()])
    previous = {c: oid for c, (oid, _) in f.inventaire(checkout)[1].items()}
    after = f.relever(checkout, previous, connus=known)
    initially = {e['texte'] for e in first['elements'].values()}
    assert {e['texte'] for e in after['elements'].values()} == {'Suivi', 'Premier point', 'Deuxième point', 'Troisième point'} - initially
    assert not after['laisses']


def test_complete_unchanged_scope_is_not_reparsed(checkout, monkeypatch):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': '# Suivi\n- Premier\n', 'docs/ROADMAP.md': '# Plan\n- Indépendant\n'})
    _, previous, known = _survey_pass(checkout, {}, [])
    _commit(checkout, {'TASKS.md': '# Suivi\n- Deuxième\n'})
    seen, original = [], f._identifier_releve
    def track(path, text):
        seen.append(path)
        yield from original(path, text)
    monkeypatch.setattr(f, '_identifier_releve', track)
    result, _, _ = _survey_pass(checkout, previous, known)
    assert {e['texte'] for e in result['elements'].values()} == {'Deuxième'}
    assert seen == ['TASKS.md']


def test_collection_state_and_sources_share_the_same_pinned_inventory(checkout, monkeypatch):
    import framing_sources as f
    _commit(checkout, {'TASKS.md': 'Avant'})
    original = f.inventaire
    calls = []
    def changing(root, *args, **kwargs):
        result = original(root, *args, **kwargs)
        calls.append(result[0])
        if len(calls) == 1:
            _commit(checkout, {'TASKS.md': 'Après'})
        return result
    monkeypatch.setattr(f, 'inventaire', changing)
    result = f.collect_project(checkout, paths=['TASKS.md'])
    assert len(calls) == 1
    assert result['revision'] == result['etat']['revision']
    assert result['etat']['courants']['TASKS.md'] == result['manifeste']['TASKS.md']['oid']
    assert list(result['sources'].values()) == ['Avant']


def test_survey_transmits_full_long_row_when_it_fits_existing_budget(checkout):
    import framing_sources as f
    long = 'Exigence longue. ' * 35 + 'Détail décisif à conserver.'
    _commit(checkout, {'TASKS.md': '# Suivi\n- ' + long})
    result = f.relever(checkout)
    item = next(e for e in result['elements'].values() if e['genre'] == 'item')
    assert item['texte'].endswith('…')  # UI remains compact
    assert long in f.texte_releve(result['elements'])
    assert not result['laisses']


def test_survey_does_not_confirm_a_long_row_that_did_not_fit(checkout):
    import framing_sources as f
    long = 'Exigence longue. ' * 100 + 'Détail décisif.'
    _commit(checkout, {'TASKS.md': '# Suivi\n- ' + long + '\n- Point court'})
    initial = f.relever(checkout, max_chars=350)
    assert 'TASKS.md' in initial['laisses']
    assert [e['texte'] for e in initial['elements'].values()] == ['Suivi', 'Point court']
    known = initial['empreintes']
    previous = {c: oid for c, (oid, _) in f.inventaire(checkout)[1].items()}
    again = f.relever(checkout, previous, connus=known, max_chars=350)
    assert not again['elements'] and again['laisses'] == ['TASKS.md']
    resumed = f.relever(checkout, previous, connus=known, max_chars=4000)
    assert not resumed['laisses'] and long in f.texte_releve(resumed['elements'])
    assert 'Point court' not in f.texte_releve(resumed['elements'])
