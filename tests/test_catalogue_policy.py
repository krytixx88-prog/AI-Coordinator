"""Effective project authorization across storage, offers, framing and runtime. No real AI/network."""
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import toolbox
from catalogue import Catalogue
from coordinator import Store
from orchestrator import Suspended
from ai_coordinator_gui.services.coordination import CoordinationService
from test_orchestrator import _seed, sh

RUFF = toolbox.RUFF


def row(cat, project, url=RUFF):
    return next(t for t in cat.decisions(project) if t['url_canonique'] == url)


def test_v2_global_history_and_links_remain_intact(tmp_path):
    path = tmp_path / 'catalogue.db'
    current = Catalogue(path)
    toolbox.prepare(current)
    ident = current.outil_par_url(RUFF)['id']
    bandit = current.outil_par_url('https://github.com/pycqa/bandit')['id']
    current.modifier(ident, statut='valide', justification='Ancien accord')
    current.modifier(bandit, statut='rejete', justification='Ancien refus')
    current.associer(ident, 'A'); current.associer(bandit, 'B')
    current.evaluer(ident, 'licence', 5, 'MIT')
    current.enregistrer_collecte({'date': '2026-01-01', 'outils': {}})
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript('''ALTER TABLE tool_projects RENAME TO new_links;
        CREATE TABLE tool_projects(tool_id TEXT NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL, PRIMARY KEY(tool_id, project_id));
        INSERT INTO tool_projects SELECT tool_id,project_id FROM new_links;
        DROP TABLE new_links; PRAGMA user_version=2;''')
    import bases
    with closing(sqlite3.connect(path)) as writer:
        writer.execute('PRAGMA journal_mode=WAL')
        writer.execute("UPDATE tools SET activite='WAL conservé' WHERE id=?", (ident,))
        writer.commit()
        bases.save([path], tmp_path, '2026-12-31')
    cat = Catalogue(path)
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 3
    for p in ('A','B','C'):
        assert row(cat,p)['portee_decision'] == 'globale'
        assert row(cat,p)['statut'] == 'valide' and row(cat,p)['justification'] == 'Ancien accord'
        assert row(cat,p,toolbox.BUILT_IN)['statut'] == 'valide'
        assert row(cat,p,'https://github.com/pycqa/bandit')['statut'] == 'rejete'
        assert row(cat,p)['decision_projet'] is None
    assert cat.projets(ident) == ['A'] and cat.evaluations(ident)['licence']['note'] == 5
    assert len(cat.collectes()) == 1
    assert row(Catalogue(path),'B')['statut'] == 'valide'
    assert bases.problem(path,tmp_path) is None
    backup = bases.copies(tmp_path,path.name)[0][1]
    aside = bases.restore(path,backup)
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute('PRAGMA user_version').fetchone()[0]==2
        assert db.execute('SELECT activite FROM tools WHERE id=?',(ident,)).fetchone()[0]=='WAL conservé'
    assert aside.exists() and bases.sound(path)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    store=Store(tmp_path/'coordinator.db')
    a,b=store.add_project('A','repo-A'),store.add_project('B','repo-B')
    roots=[]
    for name in ('A','B'):
        root=tmp_path/name; root.mkdir(); _seed(root); roots.append(str(root))
    svc=CoordinationService(store, tmp_path/'data', [])
    original=toolbox.command
    monkeypatch.setattr(toolbox,'command',lambda url,root:['ruff','check','.'] if url==RUFF else original(url,root))
    monkeypatch.setattr(svc,'start',Mock())
    monkeypatch.setattr(svc,'distant',lambda root: None)
    return svc,a,b,*roots


def test_local_global_precedence_and_no_implicit_expansion(desk):
    svc,a,b,ra,rb=desk
    cat=svc.catalogue(); ident=cat.outil_par_url(RUFF)['id']
    cat.associer(ident,b)
    assert row(cat,b)['statut']=='candidat'
    svc.decide_tool(a,RUFF,'valide',root=ra)
    assert row(cat,a)['statut']=='valide' and row(cat,b)['statut']=='candidat'
    assert row(cat,a)['portee_decision']=='projet' and cat.outil(ident)['statut']=='candidat'
    from framing_catalogue import catalogue_evidence
    evidence = lambda pid: json.loads(next(iter(catalogue_evidence(cat,pid).values())))['tools'][0]
    assert evidence(a)['statut']=='valide' and evidence(a)['portee_decision']=='projet'
    assert evidence(b)['statut']=='candidat' and evidence(b)['portee_decision']=='aucune'
    svc.decide_tool(b,RUFF,'rejete',root=rb)
    svc.decide_tool(a,RUFF,'valide',root=ra,global_scope=True)
    assert row(cat,b)['statut']=='rejete' and row(cat,b)['decision_globale']=='valide'
    assert row(cat,'C')['statut']=='valide'
    with pytest.raises(ValueError,match='explicite'):
        cat.dissocier(ident,b)
    svc.decide_tool(b,RUFF,'candidat',root=rb)
    assert row(cat,b)['statut']=='candidat'
    svc.decide_tool(b,RUFF,'valide',root=rb)
    assert row(cat,b)['statut']=='valide'
    svc.decide_tool(a,RUFF,'rejete',root=ra,global_scope=True)
    assert row(cat,a)['statut']==row(cat,b)['statut']=='rejete'
    with pytest.raises(ValueError,match='refus global'):
        svc.decide_tool(b,RUFF,'valide',root=rb)
    svc.decide_tool(a,RUFF,'candidat',root=ra,global_scope=True)
    assert row(cat,b)['statut']=='valide' and row(cat,'C')['statut']=='candidat'
    svc.decide_tool(b,toolbox.BUILT_IN,'rejete',root=rb)
    assert row(cat,b,toolbox.BUILT_IN)['statut']=='rejete' and row(cat,a,toolbox.BUILT_IN)['statut']=='valide'


def test_confirmation_and_execution_use_project_not_cadrage_snapshot(desk, monkeypatch):
    svc,a,b,ra,rb=desk
    svc.decide_tool(a,RUFF,'valide',root=ra)
    def cadrage(p,root):
        offered=svc.tools(p,root)
        idx=next(i for i,t in enumerate(offered,1) if t['url']==RUFF)
        return toolbox.settle([f'T{idx} | utiliser | essai'],offered)
    aa,bb=cadrage(a,ra),cadrage(b,rb)
    assert any(line.startswith('Ruff | utiliser') for line in aa)
    assert any(line.startswith('Ruff | proposer') for line in bb)
    def confirm(p,root,choices):
        payload={f: [] for f in Store.FRAMING_FIELDS+Store.OPTIONAL_FRAMING_FIELDS}
        payload.update(objective='Corriger add',lots=['Corriger add'],acceptance=['add fonctionne'],tools=choices)
        fid=svc.store.add_framing(p,'idée',payload)
        return svc.runs.run(svc.confirm(fid,p,root,''))
    run_a=confirm(a,ra,aa)
    with pytest.raises(ValueError,match='Contrôle prévu non autorisé'):
        confirm(b,rb,aa)
    run_b=confirm(b,rb,bb)
    assert 'Ruff' in [t['name'] for t in run_a['tools']['checks']]
    assert 'Ruff' not in [t['name'] for t in run_b['tools']['checks']]
    assert any(line.startswith('Ruff | proposer') for line in run_b['tools']['choices'])
    assert any(t[1]=='Ruff' for t in svc.engine._planned(run_a,Path(ra))[1])
    svc.decide_tool(a,RUFF,'rejete',root=ra)
    with pytest.raises(Suspended,match='Contrôle prévu non exécuté'):
        svc.engine._planned(run_a,Path(ra))
    with pytest.raises(Suspended,match='Contrôle prévu non exécuté'):
        svc.engine._still_authorized(run_a,[(['ruff','check','.'],'Ruff')])
    with pytest.raises(Suspended,match='Contrôle prévu non exécuté'):
        svc.engine._test(run_a['id'],None)
    assert not svc.runs.run(run_a['id'])['tests']
    assert svc.engine.execute(run_a['id']) == 'suspended'
    stopped = svc.runs.run(run_a['id'])
    assert 'Contrôle prévu non exécuté' in stopped['message'] and not stopped['tests']
    launch=Mock()
    monkeypatch.setattr(svc.engine,'_launch',launch)
    with pytest.raises(Suspended,match='non autorisée'):
        svc.engine._sure(run_a,Path(ra),['ruff','check','.'],None,None)
    launch.assert_not_called()
    # The origin comparison is another actual launch; a revocation between
    # the current-version check and origin comparison is respected too.
    monkeypatch.setattr(svc.engine,'_checkout',Mock())
    monkeypatch.setattr('orchestrator._checker_count',lambda *_: 1)
    process=Mock()
    monkeypatch.setattr('orchestrator.run_commands',process)
    with pytest.raises(Suspended,match='non autorisée'):
        svc.engine._already_said(run_a,Path(ra),['ruff','check','.'],RUFF,{'status':'failed'},None,None)
    process.assert_not_called()
    monkeypatch.setattr('orchestrator.asked_commands',lambda _: [['ruff','check','.'],['python','-m','ruff','check','.'],[r'C:\tools\RUFF.EXE','check','.'],['python','-m','pytest','-q']])
    for run in (run_a,run_b):
        asked=svc.engine._asked(run,[])
        assert len(asked)==1 and 'pytest' in asked[0][0]
    with pytest.raises(Suspended,match='non autorisée'):
        svc.engine._planned({**run_b,'commands':[['ruff','check','.']]},Path(rb))
    with pytest.raises(ValueError,match='pas autorisé'):
        svc.measure_tests(b,rb,'ruff check .')
    svc.engine.measure = Mock(return_value={'commit':'x','at':1,'results':[]})
    svc.measure_tests(b,rb,'ruff check .',explicit=True)
    svc.engine.measure.assert_called_once()
    guard=svc.engine.measure.call_args.kwargs['guard']
    svc.decide_tool(b,RUFF,'rejete',root=rb)
    with pytest.raises(ValueError,match='pas autorisé'):
        guard(['ruff','check','.'],None)
    svc.decide_tool(b,RUFF,'candidat',root=rb)
    assert row(svc.catalogue(),b)['statut']=='candidat'
    with pytest.raises(ValueError,match='pas autorisé'):
        svc.measure_tests(a,ra,'ruff check .',explicit=True)
    with pytest.raises(ValueError,match='refusé'):
        svc.evaluate_tool(a,ra,RUFF)
    root=Path(rb); (root/'requirements.txt').write_text('ruff\n')
    sh(root,'add','requirements.txt'); sh(root,'commit','-m','ajout')
    run_b['head_sha']=sh(root,'rev-parse','HEAD').strip()
    assert any('non autorisée' in m and 'Ruff' in m for m in svc.engine._forbidden_in(run_b,root))


def test_search_result_is_not_duplicated_when_another_project_adds_tool(desk):
    svc,a,b,ra,rb=desk
    svc._save('recherches.json',a,{'candidats':[{'nom':'Ruff','url':'https://github.com/astral-sh/ruff/','usage':'contrôle'}]})
    assert sum(t['nom']=='Ruff' for t in svc.tool_choices(a,ra))==1
    svc.decide_tool(b,RUFF,'valide',root=rb)
    assert next(t for t in svc.tool_choices(a,ra) if t['nom']=='Ruff')['decision_utilisateur']=='candidat'


def test_verifications_button_is_one_shot_not_project_authorization(desk, monkeypatch):
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from ai_coordinator_gui.views.quality_view import QualityView
    from test_gui_quality_scope import snapshot
    svc,a,b,ra,rb=desk
    app=QApplication.instance() or QApplication([])
    page=QualityView(SimpleNamespace(coordination=svc,coordination_project_id=lambda key:key))
    try:
        page.set_project_state(snapshot(a,ra),())
        page.show()
        engine=Mock(return_value={'commit':sh(Path(ra),'rev-parse','HEAD').strip(),'at':time.time(),'results':[]})
        monkeypatch.setattr(svc.engine,'measure',engine)
        def click():
            page.tests_edit.setPlainText('ruff check .')
            app.processEvents()
            assert page.tests_run_btn.isEnabled()
            page.tests_run_btn.click()
            deadline=time.monotonic()+5
            while page._tests.busy() or page._test_owner is not None:
                app.processEvents()
                assert time.monotonic()<deadline
                time.sleep(.005)
        click()
        engine.assert_called_once()
        assert row(svc.catalogue(),a)['statut']=='candidat'
        svc.decide_tool(a,RUFF,'rejete',root=ra)
        click()
        engine.assert_called_once()
        assert page._test_feedback is not None and 'pas autorisé' in page._test_feedback[1]
        assert row(svc.catalogue(),a)['statut']=='rejete'
    finally:
        page.close()
        page.deleteLater()
        app.processEvents()


def test_delivered_dependency_check_uses_project_history_without_mission_copy(desk, monkeypatch):
    svc, a, _b, ra, _rb = desk
    root = Path(ra)
    base = sh(root, 'rev-parse', 'HEAD').strip()
    (root / 'requirements.txt').write_text('ruff\n', encoding='utf-8')
    sh(root, 'add', 'requirements.txt'); sh(root, 'commit', '-m', 'dépendance')
    changed = sh(root, 'rev-parse', 'HEAD').strip()
    run = {'id': 'a4-delivered', 'project_id': a, 'root': ra, 'state': 'delivered',
           'base_sha': base, 'head_sha': changed, 'tools': {}, 'baseline': None, 'tests': None, 'review': None}
    assert not svc.engine._repo(run['id']).exists()
    from reflection import git as read_git
    reads = []
    def recorded(where, *args, **kwargs):
        reads.append(Path(where))
        assert Path(where) == root
        return read_git(where, *args, **kwargs)
    monkeypatch.setattr('orchestrator.git', recorded)
    assert any('non autorisée' in issue and 'Ruff' in issue for issue in svc.engine._forbidden(run))
    # The refusal blocks even after delivery. A new valid decision can allow this exact result.
    svc.decide_tool(a, RUFF, 'rejete', root=ra)
    assert any('refusée' in issue and 'Ruff' in issue for issue in svc.engine._forbidden(run))
    svc.decide_tool(a, RUFF, 'valide', root=ra)
    # Later HEAD and working files are not the source of proof.
    (root / 'requirements.txt').write_text('ruff\nbandit\n', encoding='utf-8')
    sh(root, 'add', 'requirements.txt'); sh(root, 'commit', '-m', 'travail ultérieur')
    (root / 'requirements.txt').write_text('ruff\nbandit\ngitleaks\n', encoding='utf-8')
    assert svc.engine.reserves(run) == ([], [])
    # A moved or missing private working copy has the same fallback, even when paused.
    run['state'] = 'suspended'
    assert svc.engine._forbidden(run) == []
    assert reads and all(path == root for path in reads)


def test_dependency_diff_unavailable_is_a_blocking_reserve_not_a_clean_result(desk, monkeypatch):
    svc, a, _b, ra, _rb = desk
    base = sh(Path(ra), 'rev-parse', 'HEAD').strip()
    run = {'id': 'a4-missing', 'project_id': a, 'root': ra, 'state': 'delivered',
           'base_sha': base, 'head_sha': 'f' * 40, 'tools': {}, 'baseline': None, 'tests': None, 'review': None}
    open_, issues = svc.engine.reserves(run)
    assert open_ == []
    assert len(issues) == 1 and 'non vérifiée' in issues[0] and 'impossible' in issues[0]
    # No comparison needed on an unchanged, known version.
    assert svc.engine._forbidden({**run, 'head_sha': base}) == []
    # Closed/cancelled remains neutral at the actual synthesis entry point,
    # even with a missing diff; it does not pretend the discarded work is proved.
    monkeypatch.setattr(svc.engine, 'integrated', lambda _id: '')
    cancelled = {**run, 'state': 'cancelled'}
    assert svc.engine.reserves(cancelled)[1] == issues
    conclusion = svc.synthese(cancelled)
    assert conclusion['titre'] == 'Mission arrêtée' and conclusion['ton'] == 'text_secondary'
    assert 'Aucune action requise' in conclusion['suite']
