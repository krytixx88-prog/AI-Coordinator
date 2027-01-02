"""Système visuel ardoise : surfaces hiérarchisées, typographie lisible et états métier inchangés."""

from __future__ import annotations

from pathlib import Path

PALETTE = {
    "bg_canvas": "#101722",
    "bg_window": "#101722",
    "bg_sidebar": "#141D2A",
    "bg_surface": "#1C293B",
    "bg_surface_alt": "#182538",
    "bg_elevated": "#203047",
    "bg_input": "#152234",
    "bg_selection": "#294D72",
    # Filets & bordures
    "hairline": "#314257",
    "hairline_input": "#526783",
    # Contour des champs interactifs distinct des filets décoratifs.
    "field_border": "#7188A3",
    "border": "#405773",
    "border_subtle": "#304359",
    "border_strong": "#4A617D",
    "track": "#42566D",
    "border_focus": "#9ACBFF",
    # Typographie
    "text_primary": "#F3F7FC",
    "text_secondary": "#D1DDEA",
    "text_muted": "#AEBFD2",
    "nav_active": "#EEF6FF",
    "on_primary": "#F4F9FF",
    "icon": "#B6CDE7",
    # Accent bleu ardoise : sélection et action, jamais un statut favorable
    "accent": "#9ACBFF",
    "primary": "#376AA0",
    "primary_hover": "#3B70A5",
    "accent_hover": "#C0DEFF",
    "accent_pressed": "#7FB1E2",
    "accent_soft": "#203951",
    # Cyan réservé à l'aide contextualisée QF9 (jamais un état ni une action principale).
    "help_bg": "#1E2A32",
    "help_border": "#355263",
    "help_accent": "#89C8E6",
    "help_text": "#B8C7D4",
    # États sobres — palette sémantique commune (PILOTAGE_INTELLIGENT, section 3)
    "status_ok": "#78C6A0",
    "status_alert": "#E47878",
    "status_wait": "#D9AC63",
    # Alias sémantiques rétrocompatibles
    "success_fg": "#78C6A0",
    "success_bg": "#20322B",
    "success_bd": "#3A5C4B",
    "danger_fg": "#E47878",
    "danger_bg": "#35232A",
    "danger_bd": "#663D45",
    "warning_fg": "#D9AC63",
    "warning_bg": "#332C20",
    "warning_bd": "#5C4C2E",
    "neutral_fg": "#AEBFD2",
    "neutral_bg": "#203047",
    "neutral_bd": "#526783",
    "running_fg": "#9ACBFF",
    "running_bg": "#203951",
    "running_bd": "#476C94",
}

# Type ramp in logical pixels; native Windows scaling remains in charge.
TYPE_SCALE = {"body": 15, "secondary": 14, "meta": 13, "card": 16,
              "section": 18, "title": 24, "figure": 26, "brand": 18,
              "nav": 15, "mono": 13}

CHEVRON = (Path(__file__).parent / "assets" / "chevron.png").as_posix()
COCHE = (Path(__file__).parent / "assets" / "coche.png").as_posix()
FONT_STACK = '"Segoe UI", "Segoe UI Variable", "Liberation Sans", sans-serif'
MONO_STACK = '"Cascadia Mono", "Consolas", "DejaVu Sans Mono", monospace'

STATUS_LABELS: dict[str, tuple[str, str]] = {
    "passed": ("Conforme", "success"),
    "available": ("Disponible", "success"),
    "dry_run_clean": ("Simulation propre", "success"),
    "skipped_up_to_date": ("À jour", "success"),
    "skipped_already_tested": ("Déjà vérifié", "success"),
    "failed": ("Vérification échouée", "danger"),
    "error": ("Erreur", "danger"),
    "config_error": ("Configuration invalide", "danger"),
    "discovery_only": ("Vérifications non configurées", "neutral"),
    "cleanup_failed": ("Nettoyage échoué", "danger"),
    "cleanup_suspended": ("Suspendu", "danger"),
    "interrupted": ("Interrompu", "warning"),
    "concurrent_change": ("Modification concurrente", "warning"),
    "skipped_dirty": ("Dépôt modifié", "warning"),
    "skipped_wrong_branch": ("Branche différente", "warning"),
    "skipped_diverged": ("Historique divergé", "warning"),
    "skipped_ahead": ("En avance locale", "warning"),
    "skipped_locked": ("Vérification en cours", "running"),
    "degraded": ("Dégradé", "warning"),
    "running": ("En cours", "running"),
    "unavailable": ("Non raccordé", "neutral"),
    "unknown": ("En attente", "neutral"),
}


# Une seule décision de présentation pour tous les écrans (D66) : un sens, sa teinte, son icône et sa
# famille de cadre. Gris : neutre ou attente autonome ; bleu : activité réelle ; vert : réussite
# confirmée ; jaune : vigilance ou intervention utile ; rouge : blocage établi. Aucun état n'est orange.
SENS: dict[str, tuple[str, str, str]] = {
    "neutre": ("text_secondary", "note", "neutral"),
    "actif": ("accent", "encours", "running"),
    "reussi": ("status_ok", "valide", "success"),
    "vigilance": ("status_wait", "attente", "warning"),
    "bloque": ("status_alert", "echec", "danger"),
}
# Les tons des nœuds écrits par method.outline (sans dépendance graphique), rangés par sens.
TONS = {"ok": "reussi", "info": "actif", "wait": "vigilance", "blocked": "bloque", "none": "neutre", "hold": "neutre"}


def presentation(sens: str) -> tuple[str, str, str]:
    """(teinte de PALETTE, icône, famille de cadre) d'un sens ; un sens inconnu reste neutre, jamais une réussite."""
    return SENS.get(sens, SENS["neutre"])


def etat_etape(sens: str, texte: str) -> tuple[str, str, str]:
    """(icône, texte, teinte) d'un état écrit dans une liste : la même icône et la même teinte pour le même sens."""
    teinte, icone, _ = presentation(sens)
    return icone, texte, teinte


def sens_situation(now: dict) -> str:
    """Le sens d'une situation de mission (CoordinationService._situation), d'après ses faits et non son seul nom.

    Une reprise que l'application fera seule reste grise ; ce qui attend l'utilisateur est jaune ; seul un
    arrêt qui demande une reprise est un blocage ; le bleu ne dit qu'une activité réellement observée."""
    kind, action = now.get("kind"), now.get("action") or "Aucune"
    if kind in ("decision", "suspension"):
        return "vigilance"
    if kind == "blocage":
        return "neutre" if action == "Aucune" else "bloque"
    if action != "Aucune":
        return "vigilance"
    return "actif" if kind in ("execution", "basculement") and now.get("live") else "neutre"


def resolve_status_style(status: str) -> tuple[str, str, str, str]:
    """Retourne (libellé, texte, fond, bordure)."""
    label, tone = STATUS_LABELS.get(status, (status or "Inconnu", "neutral"))
    return (
        label,
        PALETTE[f"{tone}_fg"],
        PALETTE[f"{tone}_bg"],
        PALETTE[f"{tone}_bd"],
    )


def build_stylesheet() -> str:
    """Feuille de style unique : surfaces unies, bordures fines, focus visible."""
    p = PALETTE
    return f"""
QWidget {{
    font-family: {FONT_STACK};
    font-size: {TYPE_SCALE["body"]}px;
    color: {p['text_primary']};
    background-color: transparent;
}}

QMainWindow {{
    background-color: {p['bg_canvas']};
}}

QDialog {{
    background-color: {p['bg_sidebar']};
}}

QScrollArea, QScrollArea > QWidget > QWidget {{
    background-color: transparent;
    border: none;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: {p['hairline_input']};
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p['text_muted']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 6px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p['hairline_input']};
    border-radius: 3px;
    min-width: 28px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}
QSplitter::handle {{
    background: transparent;
}}

QWidget#Canvas {{
    background-color: transparent;
}}

QFrame#Card {{
    background-color: {p['bg_surface']};
    border: 1px solid {p['border_subtle']};
    border-radius: 10px;
}}

QFrame#MissionCard, QFrame#OutlineCard {{
    background-color: {p['bg_surface']};
    border: 1px solid {p['border_strong']};
    border-radius: 10px;
}}
QFrame#OutlineCard {{
    background-color: {p['bg_surface_alt']};
}}
QFrame#InputFrame {{
    background-color: transparent;
    border: 1px solid {p['field_border']};
    border-radius: 8px;
}}
QFrame#InputFrame[active="true"] {{
    border-color: {p['accent']};
}}

QPushButton#SoftButton {{
    background-color: {p['bg_selection']};
    border: 1px solid {p['bg_selection']};
    border-radius: 8px;
    color: {p['nav_active']};
    padding: 8px 16px;
}}
QPushButton#SoftButton:hover, QPushButton#SoftButton:focus {{
    border-color: {p['accent']};
}}

QPushButton#ChoiceButton {{
    padding: 6px 12px;
}}
QPushButton#ChoiceButton:checked {{
    background-color: {p['bg_selection']};
    border-color: {p['accent']};
    color: {p['nav_active']};
}}
QPushButton#ChoiceButton:checked:disabled {{
    color: {p['text_primary']};
}}

QPushButton#ActionCard {{
    background-color: {p['bg_surface']};
    border: 1px solid {p['border_strong']};
    border-radius: 10px;
    text-align: left;
    padding: 0px;
}}
QPushButton#ActionCard:hover {{
    background-color: {p['bg_selection']};
    border-color: {p['accent']};
}}
QPushButton#ActionCard:focus {{
    border-color: {p['accent']};
}}
QPushButton#ActionCard[state="ok"] {{ background-color: {p['success_bg']}; border-color: {p['success_bd']}; }}
QPushButton#ActionCard[state="warning"] {{ background-color: {p['warning_bg']}; border-color: {p['warning_bd']}; }}
QPushButton#ActionCard[state="alert"] {{ background-color: {p['danger_bg']}; border-color: {p['danger_bd']}; }}

QTreeWidget {{
    background-color: {p['bg_surface']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 8px;
    outline: none;
    font-size: {TYPE_SCALE["secondary"]}px;
}}
QTreeWidget:focus {{
    border-color: {p['border_strong']};
}}
QTreeWidget::item {{
    padding: 6px 4px;
    border: none;
}}
QTreeWidget::item:selected {{
    background-color: {p['bg_selection']};
    color: {p['text_primary']};
}}
QTreeWidget#Reference {{
    background-color: transparent;
    border: none;
    padding: 0px;
}}

QFrame#Header {{
    background-color: {p['bg_sidebar']};
    border: none;
    border-bottom: 1px solid {p['hairline']};
}}
QFrame#Sidebar {{
    background-color: {p['bg_sidebar']};
    border: none;
    border-right: 1px solid {p['hairline']};
}}

QFrame#TopBar {{
    background-color: {p['bg_surface_alt']};
    border: none;
}}

QFrame#HairlineH {{
    background-color: {p['hairline']};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

QFrame#HairlineV {{
    background-color: {p['hairline']};
    border: none;
    max-width: 1px;
    min-width: 1px;
}}

QFrame#IntentCard {{
    background-color: {p['bg_input']};
    border: 1px solid {p['hairline_input']};
    border-radius: 8px;
}}

/* Un état se lit partout de la même façon : fond teinté, cadre fin, bord gauche franc. Voir widgets.facts.poser_etat */
QFrame#NoticeStrip, QFrame[etat="running"] {{
    background-color: {p['running_bg']};
    border: 1px solid {p['running_bd']};
    border-left: 3px solid {p['running_fg']};
    border-radius: 6px;
}}
QFrame#AlertBanner, QFrame[etat="danger"] {{
    background-color: {p['danger_bg']};
    border: 1px solid {p['danger_bd']};
    border-left: 3px solid {p['danger_fg']};
    border-radius: 6px;
}}
QFrame[etat="success"] {{
    background-color: {p['success_bg']};
    border: 1px solid {p['success_bd']};
    border-left: 3px solid {p['success_fg']};
    border-radius: 6px;
}}
QFrame[etat="warning"] {{
    background-color: {p['warning_bg']};
    border: 1px solid {p['warning_bd']};
    border-left: 3px solid {p['warning_fg']};
    border-radius: 6px;
}}
QFrame[etat="neutral"] {{
    background-color: {p['neutral_bg']};
    border: 1px solid {p['neutral_bd']};
    border-left: 3px solid {p['neutral_fg']};
    border-radius: 6px;
}}

QFrame#OpenSection {{
    background-color: transparent;
    border: none;
}}

QMessageBox QLabel#qt_msgbox_label {{
    min-width: 480px;
}}
QLabel[role="hero"] {{
    font-size: {TYPE_SCALE["title"]}px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="pageTitle"] {{
    font-size: {TYPE_SCALE["title"]}px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="sectionTitle"] {{
    font-size: {TYPE_SCALE["section"]}px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="eyebrow"] {{
    font-size: 12px;
    font-weight: 600;
    color: {p['text_muted']};
}}

QLabel[role="brand"] {{
    font-size: {TYPE_SCALE["brand"]}px;
    font-weight: 600;
}}
QLabel[role="cardTitle"] {{
    font-size: {TYPE_SCALE["card"]}px;
    font-weight: 600;
}}
QLabel[role="figure"] {{
    font-size: {TYPE_SCALE["figure"]}px;
    font-weight: 600;
}}

QLabel[role="subtitle"] {{
    font-size: {TYPE_SCALE["secondary"]}px;
    font-weight: 400;
    color: {p['text_secondary']};
}}

QLabel[role="meta"] {{
    font-size: {TYPE_SCALE["meta"]}px;
    font-weight: 400;
    color: {p['text_muted']};
}}

QLabel[role="muted"] {{
    font-size: {TYPE_SCALE["meta"]}px;
    font-weight: 400;
    color: {p['text_muted']};
}}

QLabel[role="mono"] {{
    font-family: {MONO_STACK};
    font-size: {TYPE_SCALE["mono"]}px;
    color: {p['text_primary']};
}}

QLabel[role="readinessValue"] {{
    font-size: {TYPE_SCALE["card"]}px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QPushButton#NavButton {{
    text-align: left;
    padding: 0px 8px;
    border-radius: 8px;
    border: 1px solid transparent;
    border-left: 3px solid transparent;
    background-color: transparent;
    color: {p['text_secondary']};
    font-size: {TYPE_SCALE["nav"]}px;
    font-weight: 400;
}}
QPushButton#NavButton:hover {{
    background-color: {p['bg_surface']};
}}
QPushButton#NavButton:checked {{
    background-color: {p['bg_selection']};
    border-left: 3px solid {p['accent']};
    color: {p['nav_active']};
    font-weight: 600;
}}
QPushButton#NavButton:focus {{
    border-color: {p['accent']};
}}

QPushButton {{
    background-color: transparent;
    border: 1px solid {p['border_strong']};
    border-radius: 8px;
    padding: 6px 12px;
    color: {p['text_primary']};
    font-size: {TYPE_SCALE["secondary"]}px;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: {p['bg_selection']};
    border-color: {p['text_muted']};
}}
QPushButton:focus {{
    border-color: {p['accent']};
}}
QPushButton:pressed {{
    background-color: {p['bg_canvas']};
}}
QPushButton:disabled {{
    color: {p['text_muted']};
    border-color: {p['border_subtle']};
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {p['field_border']};
    border-radius: 4px;
    background-color: {p['bg_input']};
}}
QCheckBox::indicator:hover, QCheckBox::indicator:focus {{
    border-color: {p['accent']};
}}
QCheckBox::indicator:checked {{
    background-color: {p['primary']};
    border-color: {p['accent']};
    image: url("{COCHE}");
}}
QCheckBox::indicator:disabled {{
    border-color: {p['border_subtle']};
}}

QPushButton#PrimaryButton {{
    background-color: {p['primary']};
    border: 1px solid {p['primary']};
    color: {p['on_primary']};
}}
QPushButton#PrimaryButton:hover {{
    background-color: {p['primary_hover']};
}}
QPushButton#PrimaryButton:focus {{
    border-color: {p['nav_active']};
}}
QPushButton#PrimaryButton:pressed {{
    background-color: {p['bg_selection']};
}}
QPushButton#PrimaryButton:disabled {{
    background-color: {p['accent_soft']};
    border-color: {p['hairline']};
    color: {p['text_muted']};
}}

QPushButton#DangerButton {{
    background-color: transparent;
    border: 1px solid {p['danger_bd']};
    color: {p['status_alert']};
    font-weight: 600;
}}
QPushButton#DangerButton:hover {{
    background-color: {p['danger_bg']};
    border-color: {p['status_alert']};
}}
QPushButton#DangerButton:disabled {{
    color: {p['text_muted']};
    border-color: {p['border_subtle']};
}}

QPushButton#GhostButton {{
    background-color: transparent;
    border: none;
    color: {p['text_secondary']};
    padding: 4px 6px;
    font-size: {TYPE_SCALE["meta"]}px;
    font-weight: 500;
}}
QPushButton#GhostButton:hover {{
    color: {p['text_primary']};
    background-color: transparent;
}}

QPushButton#GhostButton:focus, QPushButton#LinkButton:focus, QPushButton#DisclosureHeader:focus {{
    color: {p['accent_hover']};
    text-decoration: underline;
}}

QPushButton#LinkButton {{
    background-color: transparent;
    border: none;
    color: {p['text_secondary']};
    text-align: left;
    padding: 3px 0px;
    font-size: {TYPE_SCALE["meta"]}px;
    font-weight: 500;
}}
QFrame#Fact {{
    background-color: {p['bg_elevated']};
    border: 1px solid {p['border_subtle']};
    border-radius: 8px;
}}
QPushButton#SourceLink {{
    background-color: transparent;
    border: none;
    color: {p['accent']};
    text-align: left;
    padding: 2px 0px;
    font-size: {TYPE_SCALE["meta"]}px;
}}
QPushButton#SourceLink:hover, QPushButton#SourceLink:focus {{
    color: {p['accent_hover']};
    text-decoration: underline;
}}
QPushButton#LinkButton:hover {{
    color: {p['accent']};
    background-color: transparent;
}}

QPushButton#DisclosureHeader {{
    background-color: transparent;
    border: none;
    text-align: left;
    padding: 8px 8px;
    border-radius: 6px;
    color: {p['text_primary']};
    font-size: {TYPE_SCALE["body"]}px;
    font-weight: 600;
}}
QPushButton#DisclosureHeader:hover {{
    color: {p['accent_hover']};
    background-color: {p['bg_elevated']};
}}

QComboBox {{
    background-color: {p['bg_input']};
    border: 1px solid {p['field_border']};
    border-radius: 6px;
    padding: 5px 12px;
    color: {p['text_primary']};
    min-width: 170px;
    font-size: {TYPE_SCALE["secondary"]}px;
    font-weight: 500;
}}
QComboBox#ProjectCombo {{
    background-color: {p['accent_soft']};
    border: 1px solid {p['running_bd']};
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 18px;
    font-weight: 600;
}}
QComboBox#ProjectCombo:focus, QComboBox#ProjectCombo:hover {{
    border-color: {p['accent']};
}}
QComboBox:hover {{
    background-color: {p['bg_selection']};
}}
QComboBox:focus {{
    border-color: {p['border_focus']};
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox::down-arrow {{
    image: url("{CHEVRON}");
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background-color: {p['bg_surface']};
    font-size: {TYPE_SCALE["secondary"]}px;
    font-weight: 400;
    border: 1px solid {p['hairline_input']};
    selection-background-color: {p['bg_selection']};
    selection-color: {p['text_primary']};
    outline: none;
    padding: 4px;
}}
QComboBox QAbstractItemView::item {{
    min-height: 34px;
    padding: 0px 8px;
    border-radius: 6px;
}}
QComboBox QAbstractItemView::item:selected {{
    background-color: {p['bg_selection']};
}}

QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {p['bg_input']};
    border: 1px solid {p['field_border']};
    border-radius: 6px;
    padding: 7px 10px;
    color: {p['text_primary']};
    selection-background-color: {p['accent']};
    selection-color: #0D1117;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {p['border_focus']};
}}

QPlainTextEdit#IntentInput {{
    background-color: transparent;
    border: none;
    padding: 4px 2px;
    color: {p['text_primary']};
    font-size: {TYPE_SCALE["body"]}px;
    selection-background-color: {p['accent']};
    selection-color: #0D1117;
}}

QPlainTextEdit#CodeViewer {{
    background-color: transparent;
    border: none;
    padding: 4px 0px;
    font-family: {MONO_STACK};
    font-size: {TYPE_SCALE["mono"]}px;
    color: {p['text_secondary']};
    selection-background-color: {p['accent']};
    selection-color: #0D1117;
}}

QTableWidget {{
    background-color: transparent;
    alternate-background-color: transparent;
    border: none;
    gridline-color: transparent;
    selection-background-color: {p['bg_selection']};
    selection-color: {p['text_primary']};
    outline: none;
}}
QTableWidget::item {{
    padding: 10px 8px;
    border: none;
    border-bottom: 1px solid {p['hairline']};
}}
QTableWidget::item:selected {{
    background-color: {p['bg_selection']};
    color: {p['text_primary']};
}}
QHeaderView::section {{
    background-color: transparent;
    color: {p['text_muted']};
    border: none;
    border-bottom: 1px solid {p['hairline']};
    padding: 8px;
    font-size: {TYPE_SCALE["meta"]}px;
    font-weight: 400;
    text-align: left;
}}

QTabWidget::pane {{
    border: none;
    border-top: 1px solid {p['hairline']};
    background-color: transparent;
    margin-top: -1px;
}}
QTabBar::tab {{
    background-color: transparent;
    color: {p['text_secondary']};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 14px;
    margin-right: 6px;
    font-size: {TYPE_SCALE["meta"]}px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    color: {p['text_primary']};
    border-bottom: 2px solid {p['accent']};
    font-weight: 600;
}}
QTabBar::tab:hover:!selected {{
    color: {p['text_primary']};
}}

QProgressBar {{
    background-color: {p['track']};
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}}
QProgressBar::chunk {{
    background-color: {p['accent']};
    border-radius: 3px;
}}

QStatusBar::item {{
    border: none;
}}
QStatusBar QLabel {{
    color: {p['text_muted']};
    font-size: {TYPE_SCALE["meta"]}px;
}}
QStatusBar {{
    background-color: {p['bg_sidebar']};
    border-top: 1px solid {p['hairline']};
    color: {p['text_muted']};
    font-size: {TYPE_SCALE["meta"]}px;
}}

QMessageBox {{
    background-color: {p['bg_canvas']};
}}
"""


def contrast(front: str, back: str) -> float:
    """Rapport de contraste WCAG entre deux couleurs."""
    def light(color: str) -> float:
        parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = sorted((light(front), light(back)), reverse=True)
    return (a + 0.05) / (b + 0.05)
