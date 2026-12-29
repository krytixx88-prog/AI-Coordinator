"""Aperçu de « Santé du projet » dans la vraie page Projet, sans toucher à l'application : image et réactivité.

    python qualification/apercu_sante.py <projet> <dossier de sortie hors du projet>
"""
import json
import sys
import threading
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
from ai_coordinator_paths import activate  # noqa: E402
activate(RACINE)


def main(projet, sortie):
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QApplication

    import health
    from ai_coordinator_gui.theme import PALETTE, build_stylesheet
    from ai_coordinator_gui.views.dashboard_view import DashboardView
    from ai_coordinator_gui.widgets.health_row import HealthRow
    from ai_coordinator_gui.workers import TaskRunner

    app, sortie = QApplication.instance() or QApplication([]), Path(sortie)
    app.setStyleSheet(build_stylesheet())
    page, row, runner = DashboardView(), HealthRow(), TaskRunner()
    page._body.insertWidget(page._body.indexOf(page.base_row) + 1, row)
    page.empty_box.hide()
    page.resize(1180, 900)
    page.show()
    gaps, last, found = [], [time.monotonic()], {}

    def tick():
        now = time.monotonic()
        gaps.append(now - last[0])
        last[0] = now
    clock = QTimer()
    clock.timeout.connect(tick)
    clock.start(10)

    def analyse(deep, stop=None):
        gaps.clear()
        last[0], began, box = time.monotonic(), time.monotonic(), {}
        row.set_running(True)
        runner.start(lambda: health.report(projet, deep=deep, stop=stop), lambda r: box.update(r=r), lambda m: box.update(erreur=m))
        while not box:
            app.processEvents()
            time.sleep(.001)
        drawn = time.monotonic()
        if 'erreur' in box:
            raise SystemExit(box['erreur'])
        row.show_report(box['r'], projet)
        app.processEvents()
        return {'duree_s': round(drawn - began, 2), 'plus long retard de l’écran s': round(max(gaps, default=0), 3),
                'affichage du rapport s': round(time.monotonic() - drawn, 3), 'coût': box['r']['coût'], 'complet': box['r']['complet']}
    found['rapide'], found['complète'] = analyse(False), analyse(True)
    row.set_expanded(True)
    for _ in range(5):
        app.processEvents()
    image = QPixmap(row.width() + 32, row.height() + 32)
    image.fill(PALETTE['bg_canvas'])
    row.render(image, QPoint(16, 16))
    image.save(str(sortie / 'sante-rubrique.png'))
    stop = threading.Event()
    asked = [0.0]
    QTimer.singleShot(150, lambda: (stop.set(), asked.__setitem__(0, time.monotonic())))
    found['arrêt'] = analyse(True, stop)
    found['arrêt']['obtenu en s'] = round(time.monotonic() - asked[0], 2)
    print(json.dumps(found, ensure_ascii=False, indent=1))
    page.close()


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
