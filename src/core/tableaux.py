'''Mesures deterministes sur de petits tableaux textuels, jamais de formule executee.'''
from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, localcontext

MAX_TABLE_CHARS = 3000
MAX_COLUMNS = 12
MAX_PRODUCTS = 4
_NUMBER = re.compile(r"[+-]?[0-9]+(?:[.,][0-9]+)?")


def _parsed(text, delimiter):
    try:
        rows = [row for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True) if row]
    except csv.Error:
        return None
    if not rows:
        return None
    header = rows[0]
    if (not all(header) or len(set(header)) != len(header)
            or len(header) > MAX_COLUMNS or any(len(row) != len(header) for row in rows[1:])):
        return None
    return rows


def _number(value):
    value = value.strip()
    if not _NUMBER.fullmatch(value) or sum(c.isdigit() for c in value) > 24:
        return None
    return Decimal(value.replace(",", "."))


def _text(number):
    return "0" if not number else format(number, "f")


def measure_table(text: str, suffix: str, prompt: str) -> dict | None:
    '''Rows and sums of wholly numeric columns; products only on exact named request.

    Values are ordinary decimals, never spreadsheet formulae or thousands separators.
    An ambiguous, malformed, oversized or non-text table gives no measurement.
    '''
    if suffix not in (".csv", ".tsv") or not text or len(text) > MAX_TABLE_CHARS:
        return None
    delimiters = ("\t",) if suffix == ".tsv" else (";", ",")
    candidates = [(d, rows) for d in delimiters if (rows := _parsed(text, d)) is not None]
    wide = [(d, rows) for d, rows in candidates if len(rows[0]) > 1]
    if len(wide) > 1 or not candidates:
        return None
    delimiter, rows = (wide or candidates)[0]
    # A failed delimiter must not disguise a malformed table as one column.
    # True single-column CSV has two consistent, identical interpretations.
    if not wide and (len(candidates) != len(delimiters) or any(other != rows for _, other in candidates)):
        return None
    headers, values = rows[0], rows[1:]
    numeric = {}
    if values:
        for i, header in enumerate(headers):
            column = [_number(row[i]) for row in values]
            if all(value is not None for value in column):
                numeric[header] = column
    # Max 24 digits per cell, <= 3000 chars per file. Precision 100 covers all sums/products exactly.
    with localcontext() as ctx:
        ctx.prec = 100
        sums = {header: _text(sum(column, Decimal(0))) for header, column in numeric.items()}
        products = {}
        omitted = 0
        operator = r"\s*(?:\*|\u00d7|multipli(?:\u00e9|e)e?\s+par)\s*"
        found = [(left, right, m.span())
                 for left in numeric for right in numeric
                 for m in re.finditer(r"(?<!\w)" + re.escape(left) + operator + re.escape(right) + r"(?!\w)",
                                      prompt, re.I)]
        # An occurrence strictly inside a longer one is a name fragment, not a request.
        kept = {(left, right) for left, right, (s, e) in found
                if not any(s2 <= s and e <= e2 and (s2, e2) != (s, e) for _, _, (s2, e2) in found)}
        for left, lhs in numeric.items():
            for right, rhs in numeric.items():
                if (left, right) not in kept:
                    continue
                key = f"{left} * {right}"
                if len(products) >= MAX_PRODUCTS:
                    omitted += 1
                    continue
                products[key] = _text(sum((a * b for a, b in zip(lhs, rhs)), Decimal(0)))
    result = {"colonnes": headers, "lignes": len(values), "sommes": sums, "sommes_produits": products}
    if omitted:
        result["produits_non_mesures"] = omitted
    return result


def combine_tables(measures: dict[str, dict]) -> dict | None:
    '''Mechanical totals only for complete tables with exactly matching headers.'''
    if len(measures) < 2:
        return None
    rows = list(measures.values())
    if not all(row["colonnes"] == rows[0]["colonnes"] for row in rows):
        return None
    combined = {"fichiers": list(measures), "lignes": sum(row["lignes"] for row in rows)}
    with localcontext() as ctx:
        ctx.prec = 100
        for key in ("sommes", "sommes_produits"):
            common = set(rows[0][key]).intersection(*(set(row[key]) for row in rows[1:]))
            combined[key] = {
                name: _text(sum((Decimal(row[key][name]) for row in rows), Decimal(0)))
                for name in sorted(common)
            }
    return combined
