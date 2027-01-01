"""Le rapport de mission en page à lire : résumé visible, preuves dépliables. Sur ce PC, sans IA, sans réseau.

Windows ouvre un fichier .md dans un éditeur de texte, où un volet ne se plie pas. Le .md reste la référence ;
cette page en est une lecture, refaite à chaque ouverture. Tout texte y est échappé : il peut venir d'une IA."""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

from ..theme import PALETTE

STYLE = """
:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;background:%(bg_canvas)s;color:%(text_primary)s;font:16px/1.55 "Segoe UI",system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:26px;line-height:1.25;margin:0 0 12px}h2{font-size:19px;margin:28px 0 8px}h3,h4,h5,h6{font-size:16px;margin:20px 0 6px}
p{margin:8px 0}ul,ol{margin:8px 0;padding-left:22px}li{margin:5px 0}li li{color:%(text_secondary)s;font-size:15px}
h2.alerte{color:%(status_alert)s}h2.attente{color:%(status_wait)s}h2.neutre{color:%(text_secondary)s}
code,pre{font-family:Consolas,monospace;font-size:14px;background:%(bg_input)s;border-radius:4px;overflow-wrap:anywhere}
code{padding:1px 5px}pre{padding:12px;white-space:pre-wrap}
details{margin:14px 0;border:1px solid %(hairline)s;border-radius:8px;background:%(bg_surface)s;padding:0 16px}
details[open]{padding-bottom:12px}details h2:first-of-type{margin-top:8px}
summary{cursor:pointer;padding:12px 0;font-weight:600;color:%(accent)s}summary:focus-visible{outline:2px solid %(border_focus)s}
.tableau{overflow-x:auto}table{border-collapse:collapse;width:100%%;font-size:14px}
th,td{text-align:left;vertical-align:top;padding:7px 10px;border-bottom:1px solid %(hairline)s;overflow-wrap:anywhere;min-width:64px}
@media print{body{background:#fff;color:#000}main{max-width:none}details{background:#fff}}
"""
TEINTES = {"À régler": "alerte", "À savoir avant d’intégrer": "attente", "Réserves que vous avez acceptées": "attente",
           "Remarques sans gravité": "neutre"}
PUCE = re.compile(r"(\s*)(?:[-*+]|(\d+)[.)])\s+(.*)")


def _mots(texte: str) -> str:
    """Code et gras seulement ; le reste est rendu tel qu'écrit, sans lien actif."""
    rendu = []
    for n, morceau in enumerate(re.split(r"`([^`\n]+)`", texte)):
        propre = escape(re.sub(r"&lt;", "<", morceau, flags=re.I))
        rendu.append(f"<code>{propre}</code>" if n % 2 else re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", propre))
    return "".join(rendu)


def _tableau(lignes: list[str]) -> str:
    rangs = [[c.strip() for c in ligne.strip().strip("|").split("|")] for ligne in lignes]
    corps = [r for r in rangs[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    rang = lambda cases, balise: "<tr>" + "".join(f"<{balise}>{_mots(c)}</{balise}>" for c in cases) + "</tr>"
    return f'<div class="tableau"><table>{rang(rangs[0], "th")}{"".join(rang(r, "td") for r in corps)}</table></div>'


def _liste(lignes: list[str]) -> str:
    """Listes imbriquées par retrait ; une ligne de suite, plus en retrait, prolonge la puce précédente."""
    html, niveaux = [], []
    for ligne in lignes:
        puce = PUCE.fullmatch(ligne)
        if not puce:
            html.append("<br>" + _mots(ligne.strip()))
            continue
        retrait, balise = len(puce.group(1).expandtabs(4)), "ol" if puce.group(2) else "ul"
        while len(niveaux) > 1 and retrait < niveaux[-1][0]:
            html.append(f"</li></{niveaux.pop()[1]}>")
        if not niveaux or retrait > niveaux[-1][0]:
            niveaux.append((retrait, balise))
            html.append(f"<{balise}>" if balise == "ul" else f'<ol start="{int(puce.group(2))}">')
        else:
            html.append("</li>")
        html.append("<li>" + _mots(puce.group(3)))
    html += [f"</li></{balise}>" for _, balise in reversed(niveaux)]
    return "".join(html)


def corps(texte: str) -> str:
    lignes, html, n, ouverts = texte.splitlines(), [], 0, 0
    structure = lambda ligne: ligne in ("<details>", "<details open>", "</details>") or re.fullmatch(r"<summary>.*</summary>", ligne)
    while n < len(lignes):
        ligne = lignes[n]
        n += 1
        if not ligne.strip():
            continue
        if ligne in ("<details>", "<details open>"):
            ouverts += 1
            html.append(ligne)
        elif ligne == "</details>":
            if ouverts:
                ouverts -= 1
                html.append(ligne)
        elif structure(ligne):
            html.append(f"<summary>{_mots(ligne[9:-10])}</summary>")
        elif ligne.lstrip().startswith("```"):
            debut = n
            while n < len(lignes) and not lignes[n].lstrip().startswith("```") and not structure(lignes[n]):
                n += 1
            html.append("<pre>" + escape("\n".join(lignes[debut:n])) + "</pre>")
            n += n < len(lignes) and not structure(lignes[n])
        elif titre := re.fullmatch(r"(#{1,6})\s+(.*)", ligne):
            rang, mots = len(titre.group(1)), titre.group(2)
            teinte = f' class="{TEINTES[mots]}"' if rang == 2 and not ouverts and mots in TEINTES else ""
            html.append(f"<h{rang}{teinte}>{_mots(mots)}</h{rang}>")
        else:
            genre = "|" if ligne.startswith("|") else "-" if PUCE.fullmatch(ligne) else ""
            bloc = [ligne]
            while n < len(lignes) and lignes[n].strip() and not structure(lignes[n]) and not re.match(r"#{1,6}\s|\s*```", lignes[n]):
                suivante = lignes[n]
                if genre == "|" and not suivante.startswith("|") or genre == "" and (suivante.startswith("|") or PUCE.fullmatch(suivante)):
                    break
                bloc.append(suivante)
                n += 1
            html.append(_tableau(bloc) if genre == "|" else _liste(bloc) if genre == "-" else f"<p>{'<br>'.join(_mots(b) for b in bloc)}</p>")
    return "\n".join(html + ["</details>"] * ouverts)


def page(texte: str) -> str:
    titre = next((ligne[2:].strip() for ligne in texte.splitlines() if ligne.startswith("# ")), "Rapport de mission")
    return ('<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(titre)}</title><style>{STYLE % PALETTE}</style></head><body><main>\n{corps(texte)}\n</main></body></html>\n")


def lisible(rapport: str | Path) -> Path:
    """La page à ouvrir, écrite à côté du rapport ; le rapport lui-même si elle ne peut pas être écrite."""
    source = Path(rapport)
    try:
        cible = source.with_suffix(".html")
        cible.write_text(page(source.read_text(encoding="utf-8")), encoding="utf-8")
        return cible
    except (OSError, UnicodeError):
        return source
