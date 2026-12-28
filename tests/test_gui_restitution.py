"""rc16 : l'essentiel d'abord, le reste à un clic, et rien d'important de replié."""
import struct
from pathlib import Path

import pytest

pytest.importorskip("PySide6")      # sans l'interface, ce fichier se met de côté au lieu d'empêcher tous les autres de démarrer

from ai_coordinator_gui.views.scoping_view import CONSTATS, SECTIONS, VISIBLE, paris, phrase  # noqa: E402
from ai_coordinator_gui.views.structure_view import ReferenceTree  # noqa: E402

ICO = Path(__file__).resolve().parents[1] / "src/ai_coordinator_gui/assets/logo.ico"


def test_une_phrase_n_est_jamais_reformulee_ni_coupee_au_milieu():
    assert phrase("Le délai est long. Il reste acceptable.") == "Le délai est long. Il reste acceptable."
    long = "La valeur 0.1 passe (l. 12). " + "Une suite très longue " * 12 + "."
    assert phrase(long) == "La valeur 0.1 passe (l. 12)…"
    seule = "Un seul risque sans point " * 12
    assert phrase(seule) == seule.strip()
    assert phrase("UNVERIFIED : que `x` existe.") == "Non vérifié : que x existe."


def test_une_supposition_reste_visible_et_un_constat_va_dans_les_details():
    lues = ["EXISTING (a.py) : existe.", "UNVERIFIED : Node est installé.", "Choix : une seule ligne.", "MISSING : aucun test."]
    assert paris(lues) == lues[1:3] and all(c for c in CONSTATS)
    details = {key for _, keys in SECTIONS for key, _ in keys}
    assert {"risks", "exclusions", "assumptions"} <= details & set(VISIBLE)      # visible en court, entier dans les détails


def test_un_chantier_replie_dit_ce_qu_il_contient():
    """D66 : vérifié, déclaré et accepté avec réserves restent trois comptes, même nuls, jamais additionnés."""
    leaf = lambda ident, state: {"id": ident, "state": state, "children": [], "runs": []}
    node = {"id": "M1", "runs": ["r"], "children": [leaf("r", "En attente d’intégration"), leaf("M2", "Déjà réalisé"),
                                                       {**leaf("M3", "En cours"), "children": [leaf("M4", "Prouvé par une mission"), leaf("M5", "À tester")]}]}
    assert ReferenceTree.resume(node) == "3 étapes : 1 vérifiée, 1 déclarée, 0 avec réserves"
    node["children"][2]["children"].append(leaf("M6", "Intégré, réserves acceptées"))
    assert ReferenceTree.resume(node) == "4 étapes : 1 vérifiée, 1 déclarée, 1 avec réserves"
    assert ReferenceTree.resume({"id": "M1", "runs": ["r"], "children": [leaf("r", "En attente d’intégration")]}) == "mission liée"


def test_l_icone_ne_porte_le_nom_a_aucune_taille():
    data, folder = ICO.read_bytes(), ICO.parents[3] / "packaging/logo/declinaisons"
    for n in range(struct.unpack("<HHH", data[:6])[2]):
        side, *_, size, offset = struct.unpack("<BBBBHHII", data[6 + 16 * n:22 + 16 * n])
        assert data[offset:offset + size] == (folder / f"symbole-{side or 256}.png").read_bytes()
