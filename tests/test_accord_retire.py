"""Ce que l'utilisateur vient de décider tient, même quand une mission écrit en même temps, et le relevé de la
démonstration ne compte que ses vrais gestes (S1b, Q-H). IA simulées, Git et tests réels."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from qualification.demonstration import releve
from test_enchainement import Chef, _accord, _bases, _relecteur, _suivre, bureau, objectif  # noqa: F401
from test_orchestrator import world  # noqa: F401

RACINE = Path(__file__).resolve().parents[1]


def test_l_accord_retire_pendant_une_mission_n_est_pas_efface_par_elle(objectif):  # noqa: F811
    service = objectif(Chef(), _relecteur())
    choisir, retire = service.engine._reselect, []

    def pendant(*args, **kwargs):
        choix = choisir(*args, **kwargs)
        if not retire:
            retire.append(service.runs.runs()[0]['id'])
            service.arreter_suite(retire[0])
        return choix
    service.engine._reselect = pendant
    _accord(service)
    runs = _suivre(service, 4)
    assert [r['id'] for r in runs] == retire and runs[0]['state'] == 'delivered'
    assert runs[0]['tools']['objectif']['fin'] is True and runs[0]['tools']['selection']      # chacun garde son écriture
    assert 'Vous avez arrêté' in service.dit_objectif(runs[0])


@pytest.mark.parametrize('moment', ['confirm', '_poursuivre'])
def test_l_accord_retire_pendant_le_lancement_de_la_suite_l_empeche(objectif, moment):  # noqa: F811
    service = objectif(Chef(), _relecteur())
    premiere = _accord(service)
    service._active[premiere][0].join(60)
    appel = getattr(service, moment)

    def pendant(*args, **kwargs):
        if service.suite_en_attente(service.runs.run(premiere)):
            service.arreter_suite(premiere)
        return appel(*args, **kwargs)
    setattr(service, moment, pendant)
    runs = _suivre(service, 3)
    assert [r['id'] for r in runs] == [premiere]
    assert 'Vous avez arrêté' in service.dit_objectif(runs[0])


def test_le_releve_ne_compte_pas_l_enchainement_comme_un_geste(objectif, tmp_path):  # noqa: F811
    service = objectif(Chef(), _relecteur())
    _accord(service, 'Objectif : intégrer calc, puis x → y, pour 0 €')
    runs = _suivre(service)
    assert releve(_bases(service, tmp_path))['gestes'] == []
    service.engine.integrate(runs[0]['id'])
    dossier = _bases(service, tmp_path)
    assert [e['message'][:12] for e in releve(dossier)['gestes']] == ['Intégré dans']
    lu = subprocess.run([sys.executable, str(RACINE / 'qualification/demonstration.py'), str(dossier)], capture_output=True,
                        env=os.environ | {'PYTHONIOENCODING': 'cp850'})
    assert lu.returncode == 0 and 'x → y, pour 0 €' in lu.stdout.decode('utf-8'), lu.stderr
