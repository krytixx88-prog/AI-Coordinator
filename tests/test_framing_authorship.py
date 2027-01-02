import json
import sqlite3

import pytest
from agents import ADVANCED, ECONOMY, STANDARD, AgentPool, Model
from coordinator import Store
from framing import CHUNK_SCHEMA
from orchestrator import Orchestrator
from reflection import reflect
from run_store import RunStore
from test_orchestrator import Scripted, sh


def measure(agent, model=None, level=None):
    return {'agent': agent, 'model': model, 'level': level, 'duration_s': 1.0,
            'sent_chars': 10, 'usage': {}, 'cost': 0.0}


def test_legacy_author_is_read_only_and_old_binary_can_replace_authors(tmp_path):
    db_path = tmp_path / 'old.db'
    with sqlite3.connect(db_path) as db:
        db.execute('CREATE TABLE authors(framing_id TEXT PRIMARY KEY,agent TEXT NOT NULL,duration_s REAL NOT NULL)')
        db.execute("INSERT INTO authors VALUES('f','claude',99.0)")
        db.execute('''CREATE TABLE framing_calls(id INTEGER PRIMARY KEY, framing_id TEXT NOT NULL, at REAL NOT NULL,
            agent TEXT NOT NULL, model TEXT NOT NULL, duration_s REAL NOT NULL, sent_chars INTEGER NOT NULL,
            tokens_in INTEGER, tokens_out INTEGER)''')
        db.execute("INSERT INTO framing_calls VALUES (1,'f',1,'ollama','qwen3:8b',1,10,NULL,NULL)")
        db.execute("INSERT INTO framing_calls VALUES (2,'f',1,'claude','claude-sonnet-5-5',1,10,NULL,NULL)")
    runs = RunStore(db_path)
    before = runs.author('f')
    evidence = runs.framing_authorship('f')
    assert evidence['final'] == {'agent':'claude','model':'claude-sonnet-5-5','level':None,
                                  'duration_s':99.0,'model_source':'historical_unique'}
    assert [p['level'] for p in evidence['participants']] == [None,None]
    assert runs.author('f') == before
    with sqlite3.connect(db_path) as db:
        assert db.execute('SELECT count(*) FROM author_metadata').fetchone()[0] == 0
    runs.set_author('f','claude',99.0, model='claude-sonnet-5-5', level=STANDARD)
    assert RunStore(db_path).framing_authorship('f')['final']['level'] == STANDARD
    # The precise positional command of the older installed binary still
    # works, and even an identical replacement invalidates new metadata.
    with sqlite3.connect(db_path) as old:
        old.execute("INSERT OR REPLACE INTO authors VALUES('f','claude',99.0)")
    evidence = RunStore(db_path).framing_authorship('f')
    assert evidence['final']['level'] is None and evidence['final']['model_source'] == 'historical_unique'
    with sqlite3.connect(db_path) as db:
        assert db.execute('SELECT count(*) FROM author_metadata').fetchone()[0] == 0


@pytest.mark.parametrize('models', [('m1','m2'),('m1',''),('m1',None),('m1','bad name\n'),(None,None)])
def test_ambiguous_or_malformed_historical_models_remain_unknown(tmp_path, models):
    runs = RunStore(tmp_path/'runs.db')
    runs.set_author('f','a',2)
    runs.add_framing_calls('f',[measure('a',m,True) for m in models])
    assert runs.framing_authorship('f')['final']['model'] is None
    assert runs.framing_authorship('f')['final']['level'] is None
    assert all(p['level'] is None for p in runs.framing_authorship('f')['participants'])


def test_reported_unknown_does_not_inherit_alias_or_an_earlier_call(tmp_path):
    runs = RunStore(tmp_path/'runs.db')
    log = runs.begin_framing_calls('p')
    rejected = measure('a','m-rejected',STANDARD)
    log.append(rejected); log.mark_rejected(rejected)
    log.append(measure('a','canonical',STANDARD)); log.attach('f')
    runs.set_author('f','a',2)
    assert runs.framing_authorship('f')['final']['model'] == 'canonical'
    runs.set_author('f','a',2,model=None,level=STANDARD,metadata_recorded=True)
    final = runs.framing_authorship('f')['final']
    assert final['model'] is None and final['level'] == STANDARD and final['model_source'] is None
    assert runs.framing_authorship('f')['participants'][0]['rejected'] == 1
    runs.set_author('f','a',2,model='bad\nname',level=999,metadata_recorded=True)
    assert runs.framing_authorship('f')['final']['level'] is None
    assert runs.framing_authorship('f')['final']['model'] is None


def test_actual_relay_choice_level_and_provider_reported_model_reach_mission(world):
    from ai_coordinator_gui.views.missions_view import framing_author_text, framing_participants
    targets = {'src/core/tableaux.py': 'def mesure():\n    return 40\n#' + 'x'*4685 + '\n',
               'tests/test_tableaux.py': 'def test_mesure():\n    assert mesure() == 35\n#' + 'y'*3390 + '\n'}
    for name, text in targets.items():
        path = world.root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(text,encoding='utf-8')
    sh(world.root,'add','--',*targets); sh(world.root,'commit','-m','bounded authorship')
    class Local(Scripted):
        local=True
        def __init__(self):
            super().__init__('ollama',advanced=False,frame=self.answer)
            self.subscription=False; self.model='qwen-alias'
        def context_budget(self,mode=None):
            return {'max_input_chars':6000,'num_ctx':4096,'max_num_ctx':6144}
        def answer(self,cwd,prompt):
            body=json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n',1)[1])
            assert 'chunk' in body
            return {k:list(body['sources']) if k=='sources' else [] for k in CHUNK_SCHEMA['required']}
        def _run(self,*args,**kwargs):
            text,data,cost,usage=super()._run(*args,**kwargs)
            return text,data,cost,{'model':'qwen3:8b'}
    class Claude(Scripted):
        models=(Model('sonnet',STANDARD,'medium','medium','',''),Model('opus',ADVANCED,'high','high','',''))
        def __init__(self):
            super().__init__('claude',frame=self.answer)
            self.model='opus'
        def answer(self,cwd,prompt):
            body=json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n',1)[1])
            result={f:[] for f in Store.FRAMING_FIELDS + ('proposal','critique','choices','method')}
            return result | {'objective':'Corriger le calcul','sources':list(body['sources']),
                             'requirements':['S1 : mesure renvoie 40.','S2 : test exige 35.'],
                             'coverage':['1 | lot 1','2 | lot 1'],
                             'lots':['Corriger le calcul et tester.'],'acceptance':['35 attendu'],
                             'etapes':['1 | simple | src/core/tableaux.py, tests/test_tableaux.py | -']}
        def _run(self,*args,**kwargs):
            assert self.model=='sonnet'
            text,data,cost,usage=super()._run(*args,**kwargs)
            return text,data,cost,{'model':'claude-sonnet-5-5'}
    local,claude=Local(),Claude()
    pool=AgentPool(world.tmp/'authors-agents.json',[local,claude]); pool.set_coordinator(local.id)
    idea='Corriger seulement src/core/tableaux.py et tests/test_tableaux.py et tester.'
    meta={}; log=world.runs.begin_framing_calls(world.project)
    fid,agent=reflect(world.store,world.project,world.root,idea,pool,measures=log,author_meta=meta,
                      choix_gratuit=(idea,'preference'),method={'text':'Règles actives. '*550,'items':[]})
    assert agent=='claude' and meta=={'model':'claude-sonnet-5-5','level':STANDARD,'metadata_recorded':True}
    world.runs.set_author(fid,agent,99.0,**meta); log.attach(fid)
    authorship=world.runs.framing_authorship(fid)
    assert authorship['final']['model_source']=='reported' and authorship['final']['model']=='claude-sonnet-5-5'
    local_calls=[p for p in authorship['participants'] if p['agent']=='ollama']
    assert len(local_calls)==1 and local_calls[0]['model']=='qwen3:8b' and local_calls[0]['level']==ECONOMY
    assert local_calls[0]['rejected']>0
    assert [p for p in authorship['participants'] if p['agent']=='claude']==[
        {'agent':'claude','model':'claude-sonnet-5-5','level':STANDARD,'calls':1,'rejected':0}]
    world.store.decide_framing(fid,'approved','Moi','ok')
    chain=Orchestrator(world.store,world.runs,pool,world.tmp/'travail')
    run=chain.create(fid,world.root)
    step=world.runs.steps(run)[0]
    assert (step['agent'],step['model'],step['level'])==('claude','claude-sonnet-5-5',STANDARD)
    projected={**step,'framing_authorship':authorship}
    assert framing_author_text(projected,'Claude')=='Claude · claude-sonnet-5-5 · niveau courant'
    assert any('qwen3:8b' in line and 'économique' in line for line in framing_participants(projected))
    assert world.runs.run(run)['state']=='queued'
    payload = world.store.framings(world.project)[-1]['payload']
    report = chain.report(run,payload,[],provisional='Banc fictif')
    assert 'claude-sonnet-5-5, niveau courant' in report and 'qwen3:8b, niveau économique' in report
    assert 'Appels du cadrage' in report


def test_historical_ui_text_marks_model_and_unknown_level():
    from ai_coordinator_gui.views.missions_view import framing_author_text
    step={'agent':'claude','model':'','level':0,'framing_authorship':{'final':{
        'agent':'claude','model':'claude-sonnet-5-5','level':None,'model_source':'historical_unique'}}}
    assert framing_author_text(step,'Claude')=='Claude · claude-sonnet-5-5 (historique) · niveau non renseigné'
    # A previous step's model/level must not fill a newly explicit unknown.
    step.update(model='stale-model',level=ADVANCED)
    step['framing_authorship']['final'].update(model=None,model_source=None)
    assert framing_author_text(step,'Claude')=='Claude · modèle non communiqué · niveau non renseigné'


def test_framing_row_shows_actual_final_and_participation_without_relabeling_rejections():
    from PySide6.QtWidgets import QApplication
    from ai_coordinator_gui.views.missions_view import StepRow
    app = QApplication.instance() or QApplication([])
    row = StepRow()
    step={'agent':'claude','kind':'framing','state':'completed','title':'Cadrage','attempts':0,'detail':{},
          'model':'','level':0,'framing_authorship':{'final':{'agent':'claude','model':'claude-sonnet-5-5',
          'level':None,'model_source':'historical_unique'},'participants':[
          {'agent':'ollama','label':'Ollama','model':'qwen3:8b','level':None,'calls':5,'rejected':2},
          {'agent':'claude','label':'Claude','model':'claude-sonnet-5-5','level':None,'calls':1,'rejected':0}]}}
    row.update_step(step,'Claude',99)
    assert 'claude-sonnet-5-5 (historique)' in row.agent.text() and 'niveau non renseigné' in row.agent.text()
    assert 'Ollama' in row.detail.text() and '5 appels' in row.detail.text() and '2 rejeté(s)' in row.detail.text()
    row.deleteLater(); app.processEvents()
