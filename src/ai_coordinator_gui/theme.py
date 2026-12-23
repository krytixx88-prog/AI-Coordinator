"""Système visuel graphite de la V1 : docs/UX_UI_V1.md, section 5."""

from __future__ import annotations

from pathlib import Path

PALETTE = {
    "bg_canvas": "#141619",
    "bg_window": "#141619",
    "bg_sidebar": "#141619",
    "bg_surface": "#202328",
    "bg_surface_alt": "#20242A",
    "bg_elevated": "#20242A",
    "bg_input": "#20242A",
    "bg_selection": "#293442",
    # Filets & bordures
    "hairline": "#303640",
    "hairline_input": "#303640",
    "border": "#303640",
    "border_subtle": "#262B32",
    "border_strong": "#3E434A",
    "border_focus": "#789BC8",
    # Typographie
    "text_primary": "#F1F3F5",
    "text_secondary": "#C2C7CE",
    "text_muted": "#9AA2AE",
    "nav_active": "#C5D4E8",
    "icon": "#AFC3DE",
    # Accent bleu-acier contenu
    "accent": "#789BC8",
    "primary": "#43648B",
    "primary_hover": "#50749F",
    "accent_hover": "#8DADD6",
    "accent_pressed": "#6687B3",
    "accent_soft": "#293442",
    # États sobres — palette sémantique commune (PILOTAGE_INTELLIGENT, section 3)
    "status_ok": "#75B99A",
    "status_alert": "#D76B73",
    "status_wait": "#D5AE65",
    "status_fix": "#DF9259",
    "status_hold": "#92909B",
    # Alias sémantiques rétrocompatibles
    "success_fg": "#75B99A",
    "success_bg": "#1D2B26",
    "success_bd": "#33503F",
    "danger_fg": "#D76B73",
    "danger_bg": "#241517",
    "danger_bd": "#422227",
    "warning_fg": "#D5AE65",
    "warning_bg": "#231E13",
    "warning_bd": "#3F351F",
    "neutral_fg": "#AEB6C2",
    "neutral_bg": "#20242A",
    "neutral_bd": "#303640",
    "running_fg": "#789BC8",
    "running_bg": "#293442",
    "running_bd": "#3B4D66",
}

CHEVRON = (Path(__file__).parent / "assets" / "chevron.png").as_posix()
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
    font-size: 13px;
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
    border: none;
    border-radius: 10px;
}}

QFrame#MissionCard, QFrame#OutlineCard {{
    background-color: {p['bg_surface']};
    border: 1px solid {p['border_strong']};
    border-radius: 10px;
}}
QFrame#OutlineCard {{
    background-color: transparent;
}}
QFrame#InputFrame {{
    background-color: transparent;
    border: 1px solid {p['border_strong']};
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

QTreeWidget {{
    background-color: {p['bg_surface']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 8px;
    outline: none;
    font-size: 13px;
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
    background-color: transparent;
    border: none;
    border-bottom: 1px solid {p['hairline']};
}}
QFrame#Sidebar {{
    background-color: transparent;
    border: none;
}}

QFrame#TopBar {{
    background-color: transparent;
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

QFrame#NoticeStrip {{
    background-color: rgba(26, 31, 39, 120);
    border: none;
    border-left: 2px solid {p['accent']};
    border-radius: 0px;
}}

QFrame#AlertBanner {{
    background-color: {p['danger_bg']};
    border: none;
    border-left: 2px solid {p['status_alert']};
    border-radius: 0px;
}}

QFrame#OpenSection {{
    background-color: transparent;
    border: none;
}}

QLabel[role="hero"] {{
    font-size: 20px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="pageTitle"] {{
    font-size: 18px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="sectionTitle"] {{
    font-size: 15px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="eyebrow"] {{
    font-size: 12px;
    font-weight: 400;
    color: {p['text_secondary']};
}}

QLabel[role="brand"] {{
    font-size: 17px;
    font-weight: 600;
}}
QLabel[role="cardTitle"] {{
    font-size: 13px;
    font-weight: 600;
}}
QLabel[role="figure"] {{
    font-size: 24px;
    font-weight: 600;
}}

QLabel[role="subtitle"] {{
    font-size: 13px;
    font-weight: 400;
    color: {p['text_secondary']};
}}

QLabel[role="meta"] {{
    font-size: 12px;
    font-weight: 400;
    color: {p['text_secondary']};
}}

QLabel[role="muted"] {{
    font-size: 12px;
    font-weight: 400;
    color: {p['text_muted']};
}}

QLabel[role="mono"] {{
    font-family: {MONO_STACK};
    font-size: 12px;
    color: {p['text_primary']};
}}

QLabel[role="readinessValue"] {{
    font-size: 15px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QPushButton#NavButton {{
    text-align: left;
    padding: 0px 12px;
    border-radius: 8px;
    border: 1px solid transparent;
    background-color: transparent;
    color: {p['text_secondary']};
    font-size: 14px;
    font-weight: 400;
}}
QPushButton#NavButton:hover {{
    background-color: {p['bg_surface']};
}}
QPushButton#NavButton:checked {{
    background-color: {p['bg_selection']};
    color: {p['nav_active']};
}}
QPushButton#NavButton:focus {{
    border-color: {p['accent']};
}}

QPushButton {{
    background-color: transparent;
    border: 1px solid {p['border_strong']};
    border-radius: 8px;
    padding: 7px 14px;
    color: {p['text_primary']};
    font-size: 13px;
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

QPushButton#PrimaryButton {{
    background-color: {p['primary']};
    border: 1px solid {p['primary']};
    color: #F0F8FF;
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
    font-size: 12px;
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
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#LinkButton:hover {{
    color: {p['accent']};
    background-color: transparent;
}}

QPushButton#DisclosureHeader {{
    background-color: transparent;
    border: none;
    text-align: left;
    padding: 12px 0px;
    color: {p['text_primary']};
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#DisclosureHeader:hover {{
    color: {p['accent_hover']};
    background-color: transparent;
}}

QComboBox {{
    background-color: {p['bg_input']};
    border: 1px solid {p['border']};
    border-radius: 6px;
    padding: 5px 12px;
    color: {p['text_primary']};
    min-width: 170px;
    font-size: 12px;
    font-weight: 500;
}}
QComboBox#ProjectCombo {{
    background-color: transparent;
    border: 1px solid transparent;
    padding: 2px 0px;
    font-size: 20px;
    font-weight: 600;
}}
QComboBox#ProjectCombo:focus {{
    border-color: {p['border_strong']};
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
    font-size: 13px;
    font-weight: 400;
    border: 1px solid {p['hairline_input']};
    selection-background-color: {p['bg_selection']};
    selection-color: {p['text_primary']};
    outline: none;
}}

QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {p['bg_input']};
    border: 1px solid {p['hairline_input']};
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
    font-size: 13px;
    selection-background-color: {p['accent']};
    selection-color: #0D1117;
}}

QPlainTextEdit#CodeViewer {{
    background-color: transparent;
    border: none;
    padding: 4px 0px;
    font-family: {MONO_STACK};
    font-size: 12px;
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
    font-size: 12px;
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
    font-size: 12px;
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
    background-color: #32363C;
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
    font-size: 12px;
}}
QStatusBar {{
    background-color: {p['bg_sidebar']};
    border-top: 1px solid {p['hairline']};
    color: {p['text_muted']};
    font-size: 11px;
}}

QMessageBox {{
    background-color: {p['bg_canvas']};
}}
"""
