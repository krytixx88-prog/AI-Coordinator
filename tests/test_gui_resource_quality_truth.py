"""Truthful quota and verification labels on the actual Qt views."""
from types import SimpleNamespace as NS

import pytest
pytest.importorskip('PySide6')
from PySide6.QtWidgets import QApplication, QLabel, QProgressBar
from ai_coordinator_gui.views.agents_view import AgentsView
from ai_coordinator_gui.views.politique_ia import PolitiqueIA
from test_gui_ressources import agent
from test_gui_quality_scope import desk, checks, measure, snapshot, ARGS, RESULT


UNITTEST_ARGS = ['python', '-m', 'unittest', 'discover']
UNITTEST = {'argv': UNITTEST_ARGS, 'command': 'python -m unittest discover', 'status': 'passed',
            'code': 0, 'duration_s': .3, 'output': '..\n----------------------------------------------------------------------\nRan 2 tests in 0.000s\n\nOK\n'}


def labels(widget):
    return '\n'.join(w.text() for w in widget.findChildren(QLabel))


def test_quota_context_labels_used_remaining_and_cost_uncertainty():
    app = QApplication.instance() or QApplication([])
    service = NS(pool=NS(settings=lambda:{'seuil':None}),other_resources=lambda:{})
    page = AgentsView(NS(coordination=service))
    claude = agent(detail='Connecté. Quota lu à sa dernière réponse, le 02/01 à 06:12 : votre usage depuis n’y figure pas.',
                  quota='5 h : 20 % utilisé · semaine : 61 % utilisé')
    codex = agent('codex', detail='Connecté avec ChatGPT.', quota='5 h : 25 % utilisé')
    page._afficher([claude,codex])
    text = labels(page.zone.widget())
    assert '80 % restant' in text and '39 % restant' in text and '75 % restant' in text
    assert '02/01 à 06:12' in text and 'historique' in text.lower()
    assert 'relevé direct' in text.lower() and 'supplément' in text.lower() and 'non vér' in text.lower()
    assert 'sans frais supplémentaires' not in page.message.text().lower()
    assert any('80 % restant' in p.accessibleName() for p in page.zone.widget().findChildren(QProgressBar))
    page.close();page.shutdown();app.processEvents()


def test_disabled_agent_and_unknown_quota_do_not_show_a_false_remainder():
    app = QApplication.instance() or QApplication([])
    service = NS(pool=NS(settings=lambda:{'seuil':None}),other_resources=lambda:{})
    page = AgentsView(NS(coordination=service))
    page._afficher([agent('claude', enabled=False, quota='5 h : 20 % utilisé'),
                    agent('codex', quota='Non communiqué'),agent('opencode', quota='Non communiqué')])
    text=labels(page.zone.widget())
    assert '80 % restant' not in text and not page.zone.widget().findChildren(QProgressBar)
    assert 'quota non communiqué' in text.lower() or 'quota inconnu' in text.lower()
    page.close();page.shutdown();app.processEvents()


def test_policy_no_unconditional_cost_guarantee_and_same_choice():
    app=QApplication.instance() or QApplication([])
    policy=PolitiqueIA();assert policy.choix() is None
    assert 'sans frais supplémentaires' not in policy.consequence.text()
    assert 'supplément' in policy.consequence.text()
    policy.choisir('exigence');assert policy.choix()=='exigence'
    assert policy.lire('Corrige le rapport')=='exigence' and 'Aucune IA payante' in policy.consequence.text()
    policy.close();app.processEvents()


def test_completed_verification_immediately_displays_current_real_test_count(desk, monkeypatch):
    app,page,stored,_=desk
    stored['A']=checks(measure([UNITTEST], requested_commands=[UNITTEST_ARGS]), commands='python -m unittest discover', scope_match=True)
    pending=[];busy=[False]
    def start(work,done,failed):
        busy[0]=True;pending.append(done);return True
    monkeypatch.setattr(page._tests,'start',start);monkeypatch.setattr(page._tests,'busy',lambda:busy[0])
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    page.tests_run_btn.click()
    assert 'Résultat précédent' in page.tests_result.text() and 'en cours' in page.tests_result.text()
    busy[0]=False;pending[0](stored['A']['measure'])
    assert 'Résultat actuel' in page.tests_result.text() and '2 tests réussis' in page.tests_result.text()
    assert '1/1 commandes' in page.tests_result.text()
    assert 'en cours' not in page.tests_result.text() and 'Vérification terminée' in page.tests_live.text()


@pytest.mark.parametrize('result, expected, not_expected', [
 (UNITTEST, '2 tests réussis', ''),
 (UNITTEST | {'output':'Ran 3 tests in 0.01s\n\nOK (skipped=1)\n'},'3 tests recensés','3 tests réussis'),
 (UNITTEST | {'output':'Ran 2 tests in 0.01s\n\nFAILED (failures=1)\n','status':'failed','code':1},'2 tests recensés','2 tests réussis'),
 (RESULT | {'output':'2 passed in 1.0s'},'Tests : 2 réussis',''),
 (UNITTEST | {'incomplet':True},'Non vérifié actuellement','2 tests réussis'),
 (UNITTEST | {'argv':['echo','anything'],'command':'echo anything'},'1/1 commandes','2 tests réussis'),
])
def test_only_proven_single_command_summary_counts_tests(desk,result,expected,not_expected):
    app,page,stored,_=desk
    stored['A']=checks(measure([result], requested_commands=[result['argv']]), commands=result['command'],scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert expected in page.tests_result.text()
    if not_expected:assert not_expected not in page.tests_result.text()


def test_no_duplicate_total_on_overlapping_commands_and_old_measure_is_not_current(desk):
    app,page,stored,_=desk
    stored['A']=checks(measure([UNITTEST,UNITTEST],requested_commands=[UNITTEST_ARGS,UNITTEST_ARGS]),commands='python -m unittest discover && python -m unittest discover',scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert '2/2 commandes' in page.tests_result.text() and '4 tests' not in page.tests_result.text()
    stored['A']=checks(measure([UNITTEST],requested_commands=[UNITTEST_ARGS]),commands='python -m unittest discover',scope_match=False)
    page._show_tests()
    assert 'Non vérifié actuellement' in page.tests_result.text() and 'dossier' in page.tests_result.text()
    assert '2 tests réussis' not in page.tests_result.text()


def test_a_script_argument_cannot_masquerade_as_unittest(desk):
    app,page,stored,_=desk
    result=UNITTEST | {'argv':['python','-c','print("Ran 2 tests in 0.001s\\n\\nOK")','unittest'],
                       'command':'python -c script unittest'}
    stored['A']=checks(measure([result],requested_commands=[result['argv']]),commands=result['command'],scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert '2 tests réussis' not in page.tests_result.text()
    assert '2 tests réussis' not in labels(page.tests_details.body_widget)


@pytest.mark.parametrize('status,code,output', [('passed',0,'2 failed in 1.0s'),('failed',1,'2 passed in 1.0s')])
def test_pytest_summary_and_status_must_agree(desk,status,code,output):
    app,page,stored,_=desk
    result=RESULT | {'argv':['python','-m','pytest'],'command':'python -m pytest','status':status,'code':code,'output':output}
    stored['A']=checks(measure([result],requested_commands=[result['argv']]),commands=result['command'],scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert 'Résultat non établi' in page.tests_result.text() and 'contradictoires' in page.tests_result.text()
    assert 'Vérification non établie' in labels(page.tests_details.body_widget)
    assert '2 réussis' not in page.tests_result.text()


def test_unittest_summary_and_status_must_agree(desk):
    app,page,stored,_=desk
    result=UNITTEST | {'output':'Ran 2 tests in 0.01s\n\nFAILED (failures=1)\n'}
    stored['A']=checks(measure([result],requested_commands=[result['argv']]),commands=result['command'],scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert 'Résultat non établi' in page.tests_result.text()


@pytest.mark.parametrize('argv', [['pytest.exe'],['python','-m','pytest'],['C:/venv/Scripts/python.exe','-B','-m','pytest']])
def test_actual_pytest_invocations_keep_proved_test_counts(desk,argv):
    app,page,stored,_=desk
    result=RESULT | {'argv':argv,'command':' '.join(argv),'output':'2 passed in 1.0s'}
    stored['A']=checks(measure([result],requested_commands=[result['argv']]),commands=result['command'],scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert 'Tests : 2 réussis' in page.tests_result.text()


def test_provider_quota_absence_is_not_an_explicit_zero():
    from agents import ClaudeAgent,CodexAgent
    now=1000
    claude=ClaudeAgent(executable='fixture')
    window={'resetsAt':now+1000}
    missing=claude.read_limits({'unifiedWindows':{'five_hour':window}},now=now)
    zero=claude.read_limits({'unifiedWindows':{'five_hour':window | {'utilization':0}}},now=now)
    assert missing.state==zero.state and missing.used==zero.used and missing.paid_credits==zero.paid_credits  # guard unchanged
    assert 'utilisation non communiquée' in missing.quota and '0 % utilisé' not in missing.quota
    assert '0 % utilisé' in zero.quota
    primary={'windowDurationMins':300,'resetsAt':now+1000}
    missing=CodexAgent.read_limits({'rateLimits':{'primary':primary}})
    zero=CodexAgent.read_limits({'rateLimits':{'primary':primary | {'usedPercent':0}}})
    assert missing.state==zero.state and missing.used==zero.used and missing.paid_credits==zero.paid_credits
    assert 'utilisation non communiquée' in missing.quota and '0 % utilisé' not in missing.quota
    assert '0 % utilisé' in zero.quota


def test_mixed_unknown_and_measured_quota_periods_remain_distinct():
    from agents import CodexAgent
    app=QApplication.instance() or QApplication([])
    service=NS(pool=NS(settings=lambda:{'seuil':None}),other_resources=lambda:{})
    page=AgentsView(NS(coordination=service))
    state=CodexAgent.read_limits({'rateLimits':{'primary':{'windowDurationMins':300},
                    'secondary':{'windowDurationMins':10080,'usedPercent':25}}})
    page._afficher([agent('codex',quota=state.quota,state=state.state,detail=state.detail)])
    text=labels(page.zone.widget())
    assert '5 h : utilisation non communiquée' in text and '75 % restant' in text
    assert '100 % restant' not in text and len(page.zone.widget().findChildren(QProgressBar))==1
    page.close();page.shutdown();app.processEvents()


@pytest.mark.parametrize('argv', [['python','script.py','-m','pytest'], ['python','-c','print(1)','pytest'], ['echo','pytest']])
def test_pytest_name_in_non_runner_arguments_is_not_a_test_count(desk,argv):
    app,page,stored,_=desk
    result=RESULT | {'argv':argv,'command':' '.join(argv),'output':'2 passed in 1.0s'}
    stored['A']=checks(measure([result],requested_commands=[result['argv']]),commands=result['command'],scope_match=True)
    page.set_project_state(snapshot('A'),());page.show();app.processEvents()
    assert '2 réussis' not in page.tests_result.text() and '2 réussis' not in labels(page.tests_details.body_widget)


def test_quota_text_change_does_not_remove_existing_overage_margin():
    from agents import ClaudeAgent,CodexAgent
    now=1000
    state=ClaudeAgent(executable='fixture').read_limits({'unifiedWindows':{'five_hour':{'resetsAt':now+1000,'utilization':.95}},'overageStatus':'allowed'},now=now)
    assert state.state=='quota' and state.paid_credits is True and '95 % utilisé' in state.quota
    state=CodexAgent.read_limits({'rateLimits':{'primary':{'windowDurationMins':300,'usedPercent':95,'resetsAt':now+1000},'credits':{'hasCredits':True,'unlimited':False}}})
    assert state.state=='quota' and '95 % utilisé' in state.quota


@pytest.mark.parametrize("command, expected", [
    ("pytest --deselect a::b", True), ("python -m pytest -q", True),
    ("echo pytest", False), ("python -c pytest", False), ("python script.py -m pytest", False),
])
def test_legacy_pytest_count_is_report_only_and_never_promoted_to_current_proof(command, expected):
    from ai_coordinator_gui.views.quality_view import _legacy_test_summary, _test_summary
    row = {"command": command, "status": "passed", "output": "5 passed, 2 skipped in 3.0s"}
    text, conflict = _legacy_test_summary(row)
    assert bool(text) == expected and not conflict
    assert _test_summary(row) == ("", False)
    if expected:
        assert "5 r\u00e9ussis" in text and "code non renseign\u00e9" in text
    assert _legacy_test_summary(row | {"argv": ["echo", "pytest"]}) == ("", False)
