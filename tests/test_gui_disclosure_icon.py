"""Disclosure : indicateur depliable independant de la police du systeme."""
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication
from ai_coordinator_gui.widgets.disclosure_row import DisclosureRow


def test_disclosure_has_real_icon_and_plain_title():
    app = QApplication.instance() or QApplication([])
    row = DisclosureRow("Preuves et details")
    assert row.toggle_btn.text() == "Preuves et details"
    assert not row.toggle_btn.icon().isNull()
    initial = row.toggle_btn.icon().pixmap(14, 14).toImage()
    assert not row.is_expanded() and row.body_widget.isHidden()
    row.set_expanded(True)
    assert row.is_expanded() and not row.body_widget.isHidden()
    assert row.toggle_btn.icon().pixmap(14, 14).toImage() != initial
    row.set_title("Details accessibles")
    assert row.toggle_btn.text() == "Details accessibles"
    row.toggle()
    assert not row.is_expanded() and row.body_widget.isHidden()
    row.close()
