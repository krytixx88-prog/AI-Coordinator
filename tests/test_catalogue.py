import sqlite3

import pytest

from catalogue import CRITERES, DOCUMENTE, Catalogue, url_canonique, verificateur_projets
from coordinator import Store


@pytest.fixture
def cat(tmp_path):
    return Catalogue(tmp_path / 'catalogue.db')


def test_persists_across_reopen(tmp_path):
    path = tmp_path / 'catalogue.db'
    tool = Catalogue(path).ajouter('Outil', 'https://github.com/o/t', licence='MIT')
    reopened = Catalogue(path)
    assert reopened.outil(tool)['licence'] == 'MIT'
    assert reopened.lister()[0]['nom'] == 'Outil'


def test_schema_version_and_tables(cat):
    with sqlite3.connect(cat.path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 3
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {'tools', 'tool_projects', 'evaluations',
            'veille_cache', 'veille_journal', 'veille_collectes'} <= tables


SCHEMA_V1 = """
CREATE TABLE tools(
    id TEXT PRIMARY KEY, nom TEXT NOT NULL, url_canonique TEXT NOT NULL UNIQUE,
    categorie TEXT, usage TEXT, licence TEXT, version_observee TEXT,
    version_installee TEXT, date_verification TEXT, activite TEXT,
    compatible_windows INTEGER CHECK (compatible_windows IN (0, 1) OR compatible_windows IS NULL),
    couts TEXT,
    statut TEXT NOT NULL DEFAULT 'candidat'
        CHECK (statut IN ('candidat', 'evalue', 'valide', 'rejete')),
    justification TEXT, cree_le TEXT NOT NULL, maj_le TEXT NOT NULL);
CREATE TABLE tool_projects(
    tool_id TEXT NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
    project_id TEXT NOT NULL, PRIMARY KEY(tool_id, project_id));
CREATE TABLE evaluations(
    tool_id TEXT NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
    critere TEXT NOT NULL CHECK (critere IN
        ('utilite', 'compatibilite', 'licence', 'cout', 'maintenance', 'securite')),
    note INTEGER CHECK (note IS NULL OR note BETWEEN 1 AND 5),
    justification TEXT, date TEXT NOT NULL, PRIMARY KEY(tool_id, critere));
PRAGMA user_version=1;
"""


def test_real_v1_database_migrates_and_keeps_all_data(tmp_path):
    path = tmp_path / 'v1.db'
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA_V1)
        db.execute("INSERT INTO tools(id,nom,url_canonique,licence,version_observee,"
                   "statut,justification,cree_le,maj_le) VALUES"
                   "('x','Ancien','https://github.com/o/t','MIT','v1','valide','Audité','d','d')")
        db.execute("INSERT INTO tool_projects(tool_id,project_id) VALUES('x','projet-1')")
        db.execute("INSERT INTO evaluations(tool_id,critere,note,justification,date) "
                   "VALUES('x','utilite',4,'Utile','d')")
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 1
    reopened = Catalogue(path)
    row = reopened.outil('x')
    assert (row['nom'], row['licence'], row['version_observee'], row['statut']) == (
        'Ancien', 'MIT', 'v1', 'valide')
    assert reopened.projets('x') == ['projet-1']
    assert reopened.evaluations('x')['utilite']['note'] == 4
    assert reopened.historique('x') == []
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 3
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {'veille_cache', 'veille_journal', 'veille_collectes'} <= tables


def test_future_schema_is_refused(tmp_path):
    path = tmp_path / 'future.db'
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA user_version=99')
    with pytest.raises(ValueError, match='schema'):
        Catalogue(path)


def test_add_read_and_update(cat):
    tool = cat.ajouter('Outil', 'https://github.com/o/t', usage='Tests')
    row = cat.outil(tool)
    assert row['usage'] == 'Tests' and row['statut'] == 'candidat'
    assert row['licence'] is None and row['couts'] is None
    avant = row['maj_le']
    cat.modifier(tool, licence='Apache-2.0', compatible_windows=True)
    row = cat.outil(tool)
    assert row['licence'] == 'Apache-2.0' and row['compatible_windows'] == 1
    assert row['maj_le'] >= avant
    with pytest.raises(ValueError, match='Nothing'):
        cat.modifier(tool)


def test_deduplication_by_canonical_url(cat):
    a = cat.ajouter('Outil', 'https://GitHub.com/Org/Tool/')
    b = cat.ajouter('Outil bis', 'https://github.com/Org/Tool#readme', licence='MIT')
    assert a == b
    assert len(cat.lister()) == 1
    assert cat.outil(a)['nom'] == 'Outil'          # jamais écrasé
    assert cat.outil(a)['licence'] == 'MIT'        # complété
    cat.ajouter('Encore', 'https://github.com/Org/Tool', licence='GPL')
    assert cat.outil(a)['licence'] == 'MIT'        # une valeur connue n'est pas remplacée


@pytest.mark.parametrize('url', ['ftp://example.org/t', '', 'pas une url',
                                 pytest.param('https://user:pass@example.org/t', id='identifiants')])
def test_invalid_urls_are_refused(cat, url):
    with pytest.raises(ValueError):
        cat.ajouter('Outil', url)


def test_update_to_an_existing_url_is_refused(cat):
    cat.ajouter('A', 'https://github.com/o/a')
    b = cat.ajouter('B', 'https://github.com/o/b')
    with pytest.raises(ValueError, match='already'):
        cat.modifier(b, url='https://github.com/o/a')


def test_project_links_without_business_data(cat):
    tool = cat.ajouter('Outil', 'https://github.com/o/t')
    cat.associer(tool, 'projet-1')
    cat.associer(tool, 'projet-1')                   # idempotent
    cat.associer(tool, 'projet-2')
    assert cat.projets(tool) == ['projet-1', 'projet-2']
    assert [r['id'] for r in cat.outils_projet('projet-2')] == [tool]
    cat.dissocier(tool, 'projet-1')
    assert cat.projets(tool) == ['projet-2']
    with sqlite3.connect(cat.path) as db:
        columns = [r[1] for r in db.execute('PRAGMA table_info(tool_projects)')]
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert columns == ['tool_id', 'project_id', 'decision', 'justification', 'date_decision']       # aucune copie du nom du projet
    assert 'projects' not in tables


def test_coexistence_with_the_coordinator_store(tmp_path):
    store = Store(tmp_path / 'state.db')
    project = store.add_project('Mon projet', 'owner/repo')
    cat = Catalogue(tmp_path / 'catalogue.db')
    tool = cat.ajouter('Outil', 'https://github.com/o/t')
    cat.associer(tool, project)
    with sqlite3.connect(store.path) as db:
        assert db.execute('SELECT name,repository FROM projects WHERE id=?',
                          (project,)).fetchone() == ('Mon projet', 'owner/repo')
    with sqlite3.connect(cat.path) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert 'projects' not in tables and 'missions' not in tables


def test_evaluations_and_summary(cat):
    tool = cat.ajouter('Outil', 'https://github.com/o/t')
    cat.evaluer(tool, 'utilite', 4, 'Sert au lot 3')
    cat.evaluer(tool, 'securite', 5)
    assert cat.outil(tool)['statut'] == 'evalue'
    cat.evaluer(tool, 'utilite', 2)                 # mise à jour
    resume = cat.resume_evaluation(tool)
    assert resume['criteres_connus'] == 2
    assert resume['moyenne'] == 3.5
    assert set(resume['manquants']) == set(CRITERES) - {'utilite', 'securite'}
    with pytest.raises(ValueError, match='criterion'):
        cat.evaluer(tool, 'vitesse', 3)
    for note in (0, 6, '3', True):
        with pytest.raises(ValueError, match='note'):
            cat.evaluer(tool, 'cout', note)


def test_status_rules(cat):
    tool = cat.ajouter('Outil', 'https://github.com/o/t')
    with pytest.raises(ValueError, match='status'):
        cat.modifier(tool, statut='inconnu')
    with pytest.raises(ValueError, match='justification'):
        cat.modifier(tool, statut='valide')
    cat.modifier(tool, statut='valide', justification='Audité le 23/12')
    assert cat.outil(tool)['statut'] == 'valide'
    with pytest.raises(ValueError, match='justification'):
        cat.modifier(tool, statut='rejete')
    # La justification d'une décision ne peut pas être effacée tant qu'elle dure.
    with pytest.raises(ValueError, match='Justification'):
        cat.modifier(tool, justification=None)
    cat.modifier(tool, statut='candidat')
    cat.modifier(tool, justification=None)
    assert cat.outil(tool)['justification'] is None
    # Même exigence à la création.
    with pytest.raises(ValueError, match='justification'):
        cat.ajouter('Nouveau', 'https://github.com/o/n', statut='valide')
    cat.ajouter('Nouveau', 'https://github.com/o/n', statut='rejete',
                justification='Hors périmètre')
    assert cat.outil_par_url('https://github.com/o/n')['statut'] == 'rejete'


def test_documented_candidates_are_imported_without_invention(cat):
    assert DOCUMENTE.exists()
    result = cat.importer_documentes()
    tools = cat.lister()
    assert result == {'lus': 8, 'ajoutes': 8, 'deja': 0}
    assert len(tools) == 8
    for row in tools:
        assert row['url_canonique'].startswith('https://github.com/')
        assert row['usage'] and row['statut'] == 'candidat'
        for field in ('categorie', 'licence', 'version_observee', 'version_installee',
                      'date_verification', 'activite', 'compatible_windows', 'couts',
                      'justification'):
            assert row[field] is None, (row['nom'], field)
    assert cat.importer_documentes() == {'lus': 8, 'ajoutes': 0, 'deja': 8}


def test_null_note_counts_as_missing(cat):
    tool = cat.ajouter('Outil', 'https://github.com/o/t')
    cat.evaluer(tool, 'cout', None, 'Prix inconnu')
    resume = cat.resume_evaluation(tool)
    assert resume['criteres_connus'] == 0
    assert resume['moyenne'] is None
    assert 'cout' in resume['manquants']
    assert len(resume['manquants']) == len(CRITERES)


def test_concurrent_adds_are_deduplicated(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    path = tmp_path / 'catalogue.db'
    cats = [Catalogue(path) for _ in range(8)]
    barrier = Barrier(len(cats))

    def ajouter(cat):
        barrier.wait()
        return cat.ajouter('Outil', 'https://github.com/o/t')

    with ThreadPoolExecutor(max_workers=len(cats)) as pool:
        ids = list(pool.map(ajouter, cats))
    assert len(set(ids)) == 1
    assert len(Catalogue(path).lister()) == 1


def test_project_reference_checked_against_store(tmp_path):
    store = Store(tmp_path / 'state.db')
    project = store.add_project('P', 'owner/repo')
    cat = Catalogue(tmp_path / 'catalogue.db')
    tool = cat.ajouter('Outil', 'https://github.com/o/t')
    verifier = verificateur_projets(store)
    cat.associer(tool, project, verifier=verifier)
    assert cat.projets(tool) == [project]
    with pytest.raises(ValueError, match='project'):
        cat.associer(tool, 'inconnu', verifier=verifier)
    assert cat.projets(tool) == [project]


def test_github_url_variants_are_deduplicated(cat):
    variantes = ['https://github.com/OpenHands/OpenHands',
                 'https://github.com/openhands/openhands',
                 'https://www.github.com/OpenHands/OpenHands/',
                 'http://github.com/OpenHands/OpenHands']
    assert {url_canonique(u) for u in variantes} == {
        'https://github.com/openhands/openhands'}
    ids = {cat.ajouter('OpenHands', u) for u in variantes}
    assert len(ids) == 1
    assert len(cat.lister()) == 1


def test_legacy_url_row_is_still_deduplicated_and_preserved(cat):
    with sqlite3.connect(cat.path) as db:      # ligne écrite avant la normalisation
        db.execute("INSERT INTO tools(id,nom,url_canonique,statut,justification,"
                   "cree_le,maj_le) VALUES('legacy','Ancien',"
                   "'https://github.com/OpenHands/OpenHands','valide','Audité','d','d')")
        db.execute("INSERT INTO tool_projects(tool_id,project_id) VALUES('legacy','p1')")
        db.execute("INSERT INTO evaluations(tool_id,critere,note,date) "
                   "VALUES('legacy','utilite',4,'d')")
    assert cat.ajouter('OpenHands', 'https://github.com/openhands/openhands',
                       licence='MIT') == 'legacy'
    row = cat.outil('legacy')
    assert (row['statut'], row['justification'], row['licence']) == (
        'valide', 'Audité', 'MIT')              # seul le champ vide est complété
    assert cat.projets('legacy') == ['p1']
    assert cat.evaluations('legacy')['utilite']['note'] == 4
    assert cat.outil_par_url('https://github.com/openhands/openhands')['id'] == 'legacy'
    assert len(cat.lister()) == 1


def test_multiple_legacy_equivalents_are_preserved_and_refused(cat):
    with sqlite3.connect(cat.path) as db:
        db.execute("INSERT INTO tools(id,nom,url_canonique,statut,justification,"
                   "cree_le,maj_le) VALUES('a','A','https://github.com/Org/Tool',"
                   "'valide','ok','d','d')")
        db.execute("INSERT INTO tools(id,nom,url_canonique,statut,cree_le,maj_le) "
                   "VALUES('b','B','https://www.github.com/org/tool/','candidat','d','d')")
        db.execute("INSERT INTO tool_projects(tool_id,project_id) VALUES('a','p1'),('b','p2')")
        db.execute("INSERT INTO evaluations(tool_id,critere,note,date) "
                   "VALUES('a','utilite',4,'d'),('b','cout',2,'d')")
    avant = {i: (cat.outil(i), cat.projets(i), cat.evaluations(i)) for i in ('a', 'b')}
    with pytest.raises(ValueError, match='Several'):
        cat.ajouter('Nouveau', 'https://github.com/org/tool')
    with pytest.raises(ValueError, match='Several'):
        cat.outil_par_url('https://github.com/org/tool')
    apres = {i: (cat.outil(i), cat.projets(i), cat.evaluations(i)) for i in ('a', 'b')}
    assert apres == avant                       # rien supprimé, fusionné ni changé
    assert len(cat.lister()) == 2


def test_unknown_fields_and_tools_are_refused(cat):
    with pytest.raises(ValueError, match='Unknown tool fields'):
        cat.ajouter('Outil', 'https://github.com/o/t', couleur='rouge')
    assert cat.outil('absent') is None
    with pytest.raises(ValueError, match='Unknown tool'):
        cat.modifier('absent', licence='MIT')
    with pytest.raises(ValueError, match='Unknown tool'):
        cat.associer('absent', 'projet')
    with pytest.raises(ValueError, match='Unknown tool'):
        cat.evaluer('absent', 'utilite', 3)


def test_text_is_data_not_code(cat):
    nom = "Robert'); DROP TABLE tools;--"
    tool = cat.ajouter(nom, 'https://github.com/o/t')
    assert cat.outil(tool)['nom'] == nom
    assert len(cat.lister()) == 1


def test_canonical_url_rules():
    # GitHub ne distingue pas la casse : tout est minuscule.
    assert url_canonique('HTTPS://GitHub.com/Org/Tool/') == 'https://github.com/org/tool'
    # Ailleurs, le chemin garde sa casse.
    assert url_canonique('https://example.org/Case/Path') == 'https://example.org/Case/Path'
    assert url_canonique('https://example.org:443/a?x=1#y') == 'https://example.org/a?x=1'
