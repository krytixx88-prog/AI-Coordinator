from test_framing_chain_contract import _frame
from ai_coordinator_gui.services.objectifs import suites
from workspace import request, ACTIONS
from test_gui_context_layout import gui, settle


def test_audit_does_not_create_missions_or_duplicate_reference(tmp_path):
    def response(p):
        p['method'] = ['route | ajouter | - | M19 suspendue, ne pas reprendre', 'route | ajouter | - | G5 qualification']
        p['proposal'] = ['Deux défauts documentaires détectés.']
    payload, _ = _frame(tmp_path, response, idea=request(ACTIONS[0]))
    assert payload['lots'] == [] and payload['method'] == [] and not suites(payload)
    assert 'Deux défauts documentaires détectés.' in payload['proposal']


def test_audit_roadmap_is_not_implicit_chain():
    payload = {'method':['route | ajouter | - | M19 suspendue ; ne pas reprendre',
                         'route | ajouter | - | G5 qualification',
                         'route | ajouter | - | Reste à faire : lot explicite']}
    assert suites(payload) == ['lot explicite']


def test_question_is_visible_at_answer_field(gui):
    gui.win.navigate_to('scoping')
    gui.envoyer('Rends add plus claire')
    settle(gui, 960, 640)
    assert gui.view.question_courante.isVisible()
    assert gui.view.question_courante.text() == gui.questions[0]


def test_product_qualification_command_uses_all_three_suites():
    from pathlib import Path
    from orchestrator import detect_commands
    commands = detect_commands(Path(__file__).resolve().parents[1])
    assert len(commands) == 1
    assert commands[0][-4:] == ['--import-mode=importlib', 'tests', 'executor/tests', 'qualification']
