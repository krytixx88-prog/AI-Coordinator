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


def test_slate_surface_hierarchy_and_type_ramp_remain_readable():
    from ai_coordinator_gui.theme import TYPE_SCALE
    distinct = ["bg_canvas","bg_sidebar","bg_surface","bg_surface_alt","bg_elevated","bg_input"]
    assert len({PALETTE[k] for k in distinct})==len(distinct)
    for surface in distinct:
        for text in ("text_primary","text_secondary","text_muted","status_ok","status_wait","status_alert"):
            assert contrast(text,surface)>=4.5,(text,surface)
    assert contrast("on_primary","primary_hover")>=4.5
    assert contrast("nav_active","bg_selection")>=4.5
    assert TYPE_SCALE["title"]>=24 and TYPE_SCALE["section"]>=18
    assert TYPE_SCALE["card"]>TYPE_SCALE["body"]>=15
    assert TYPE_SCALE["secondary"]>=14 and TYPE_SCALE["meta"]>=13
    stylesheet=build_stylesheet()
    for role, size in (("pageTitle","title"),("sectionTitle","section"),("cardTitle","card"),("subtitle","secondary"),("muted","meta")):
        block=stylesheet.split(f'QLabel[role="{role}"] {{',1)[1].split('}',1)[0]
        assert f'font-size: {TYPE_SCALE[size]}px' in block
    assert f"border-left: 3px solid {PALETTE['accent']}" in stylesheet


def test_native_sidebar_compact_width_preserves_navigation_label_room():
    import pytest
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from ai_coordinator_gui.widgets.sidebar import Sidebar
    app=QApplication.instance() or QApplication([])
    nav=Sidebar()
    nav.setStyleSheet(build_stylesheet())
    nav.resize(192,640);nav.show();app.processEvents()
    assert nav.width()==192
    for button in nav._buttons.values():
        metrics=button.fontMetrics()
        required=metrics.horizontalAdvance(button.text())+button.iconSize().width()+24
        # The Windows native run verifies actual text widths. A headless
        # backend without system fonts can give every glyph the same tofu width.
        if metrics.horizontalAdvance("iiii") != metrics.horizontalAdvance("WWWW"):
            assert button.width()>=required,(button.text(),button.width(),required)
        assert button.height()>=40
    nav.set_active_page("quality")
    assert nav._buttons["settings"].isChecked()
    nav.close();app.processEvents()
