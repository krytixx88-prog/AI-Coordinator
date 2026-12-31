"""QF9: interactive outlines, readable text and visible focus are not decorative."""
from ai_coordinator_gui.theme import PALETTE, build_stylesheet


def luminance(color):
    rgb = [int(color[1 + i:3 + i], 16) / 255 for i in (0, 2, 4)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))


def contrast(foreground, background):
    a, b = sorted((luminance(PALETTE[foreground]), luminance(PALETTE[background])))
    return (b + .05) / (a + .05)


def test_input_contour_distinct_from_decorative_lines_and_adjacent_backgrounds():
    # A narrowly scoped internal design criterion derived from the review.
    # This is not a certification of visual accessibility in Windows.
    assert contrast("field_border", "bg_input") >= 3
    assert contrast("field_border", "bg_surface") >= 3
    assert contrast("border_focus", "bg_input") > contrast("field_border", "bg_input")
    stylesheet = build_stylesheet()
    for selector in ("QFrame#InputFrame", "QLineEdit, QTextEdit, QPlainTextEdit", "QComboBox", "QCheckBox::indicator"):
        block = stylesheet.split(selector + " {", 1)[1].split("}", 1)[0]
        assert f"border: 1px solid {PALETTE['field_border']}" in block
    assert PALETTE["hairline_input"] != PALETTE["field_border"]


def test_core_readable_text_keeps_contrast_without_recoloring_status_semantics():
    for text, background in (("text_primary","bg_surface"), ("text_muted","bg_surface"),
                             ("help_accent","help_bg"), ("help_text","help_bg"), ("status_ok","bg_surface"),
                             ("status_alert","bg_surface"), ("status_wait","bg_surface"),
                             ("on_primary","primary")):
        assert contrast(text, background) >= 4.5
