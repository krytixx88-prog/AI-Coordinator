"""Système visuel graphite mat V0.3 — typographie Manrope, filets fins, zéro empilement de cartes."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

PALETTE = {
    # Surfaces V0.3
    "bg_canvas": "#121417",
    "bg_window": "#121417",
    "bg_sidebar": "#0E1013",
    "bg_surface": "#121417",
    "bg_surface_alt": "#161A20",
    "bg_elevated": "#1A1F27",
    "bg_input": "#0F1115",
    "bg_selection": "#1A1F27",
    # Filets & bordures
    "hairline": "#242931",
    "hairline_input": "#2B313B",
    "border": "#242931",
    "border_subtle": "#1D2229",
    "border_strong": "#2B313B",
    "border_focus": "#6B9BF2",
    # Typographie
    "text_primary": "#ECEFF3",
    "text_secondary": "#8F98A6",
    "text_muted": "#626A78",
    # Accent bleu-acier contenu
    "accent": "#6B9BF2",
    "accent_hover": "#7DA9F5",
    "accent_pressed": "#5686DF",
    "accent_soft": "#162133",
    # États sobres
    "status_ok": "#3FB984",
    "status_alert": "#E06C75",
    "status_wait": "#D4A754",
    # Alias sémantiques rétrocompatibles
    "success_fg": "#3FB984",
    "success_bg": "#11221B",
    "success_bd": "#1D3C2F",
    "danger_fg": "#E06C75",
    "danger_bg": "#241517",
    "danger_bd": "#422227",
    "warning_fg": "#D4A754",
    "warning_bg": "#231E13",
    "warning_bd": "#3F351F",
    "neutral_fg": "#8F98A6",
    "neutral_bg": "#161A20",
    "neutral_bd": "#242931",
    "running_fg": "#6B9BF2",
    "running_bg": "#162133",
    "running_bd": "#243958",
}

FONT_STACK = '"Manrope", "Segoe UI Variable", "Segoe UI", "Inter", "Liberation Sans", sans-serif'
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
    "discovery_only": ("Découverte seule", "neutral"),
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


def load_manrope_fonts(extra_dirs: Iterable[Path] = ()) -> tuple[str, bool]:
    """Charge Manrope si des fichiers .ttf/.otf locaux sont présents ; repli propre sinon."""
    try:
        from PySide6.QtGui import QFontDatabase
    except ImportError:
        return ("Segoe UI", False)

    existing = set(QFontDatabase.families())
    if "Manrope" in existing:
        return ("Manrope", True)

    candidates = [Path(__file__).resolve().parent / "assets" / "fonts", *extra_dirs]
    loaded_any = False
    for directory in candidates:
        if not directory.is_dir():
            continue
        for ext in ("*.ttf", "*.otf"):
            for font_file in sorted(directory.glob(ext)):
                if "manrope" not in font_file.name.lower():
                    continue
                font_id = QFontDatabase.addApplicationFont(str(font_file))
                if font_id >= 0:
                    loaded_any = True

    if loaded_any and "Manrope" in set(QFontDatabase.families()):
        return ("Manrope", True)
    for fallback in ("Segoe UI Variable", "Segoe UI", "Inter", "Liberation Sans"):
        if fallback in set(QFontDatabase.families()):
            return (fallback, False)
    return ("Sans Serif", False)


def build_stylesheet() -> str:
    """Feuille QSS épurée V0.3 : fond transparent pour texture graphite, filets 1 px."""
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
    width: 6px;
    margin: 2px;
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

QFrame#Sidebar {{
    background-color: {p['bg_sidebar']};
    border: none;
    border-right: 1px solid {p['hairline']};
}}

QFrame#TopBar {{
    background-color: transparent;
    border: none;
    border-bottom: 1px solid {p['hairline']};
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
    border-radius: 10px;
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
    font-size: 26px;
    font-weight: 600;
    color: {p['text_primary']};
    letter-spacing: -0.4px;
}}

QLabel[role="pageTitle"] {{
    font-size: 20px;
    font-weight: 600;
    color: {p['text_primary']};
    letter-spacing: -0.25px;
}}

QLabel[role="sectionTitle"] {{
    font-size: 13px;
    font-weight: 600;
    color: {p['text_primary']};
}}

QLabel[role="eyebrow"] {{
    font-size: 11px;
    font-weight: 600;
    color: {p['text_muted']};
    letter-spacing: 0.7px;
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
    padding: 8px 12px;
    border-radius: 0px;
    border: none;
    border-left: 2px solid transparent;
    background-color: transparent;
    color: {p['text_secondary']};
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#NavButton:hover {{
    background-color: rgba(255, 255, 255, 10);
    color: {p['text_primary']};
}}
QPushButton#NavButton:checked {{
    background-color: {p['bg_selection']};
    border-left: 2px solid {p['accent']};
    color: {p['text_primary']};
    font-weight: 600;
}}

QPushButton {{
    background-color: transparent;
    border: 1px solid {p['hairline_input']};
    border-radius: 7px;
    padding: 6px 14px;
    color: {p['text_primary']};
    font-size: 12px;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: {p['bg_selection']};
    border-color: {p['text_muted']};
}}
QPushButton:pressed {{
    background-color: #141820;
}}
QPushButton:disabled {{
    color: {p['text_muted']};
    border-color: {p['border_subtle']};
}}

QPushButton#PrimaryButton {{
    background-color: {p['accent']};
    border: 1px solid {p['accent']};
    color: #0D1117;
    font-weight: 600;
}}
QPushButton#PrimaryButton:hover {{
    background-color: {p['accent_hover']};
    border-color: {p['accent_hover']};
}}
QPushButton#PrimaryButton:pressed {{
    background-color: {p['accent_pressed']};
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
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 4px 10px;
    color: {p['text_primary']};
    min-width: 170px;
    font-size: 12px;
    font-weight: 500;
}}
QComboBox:hover {{
    background-color: {p['bg_selection']};
    border-color: {p['hairline']};
}}
QComboBox::drop-down {{
    border: none;
    width: 18px;
}}
QComboBox QAbstractItemView {{
    background-color: {p['bg_sidebar']};
    border: 1px solid {p['hairline_input']};
    selection-background-color: {p['bg_selection']};
    selection-color: {p['text_primary']};
    outline: none;
}}

QLineEdit, QTextEdit {{
    background-color: {p['bg_input']};
    border: 1px solid {p['hairline_input']};
    border-radius: 7px;
    padding: 7px 10px;
    color: {p['text_primary']};
    selection-background-color: {p['accent']};
    selection-color: #0D1117;
}}
QLineEdit:focus, QTextEdit:focus {{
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
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.5px;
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

QSplitter::handle {{
    background-color: {p['hairline']};
    width: 1px;
    height: 1px;
}}

QProgressBar {{
    background-color: {p['hairline']};
    border: none;
    border-radius: 2px;
    max-height: 3px;
    min-height: 3px;
    text-align: right;
}}
QProgressBar::chunk {{
    background-color: {p['accent']};
    border-radius: 2px;
}}

QStatusBar {{
    background-color: {p['bg_sidebar']};
    border-top: 1px solid {p['hairline']};
    color: {p['text_muted']};
    font-size: 11px;
}}

QMessageBox {{
    background-color: {p['bg_sidebar']};
}}
"""
