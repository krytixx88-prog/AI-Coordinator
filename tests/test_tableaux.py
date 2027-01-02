import pytest

from tableaux import measure_table, combine_tables


def test_exact_csv_tsv_and_explicit_product():
    csv = "nom;quantite;prix_centimes\nPomme;2;125\nPoire;3;250\nAnanas;1;900\n"
    tsv = "nom\tquantite\tprix_centimes\nCarotte\t4\t75\nPrune\t2\t600\n"
    prompt = "quantite multipliee par prix_centimes"
    a, b = measure_table(csv, ".csv", prompt), measure_table(tsv, ".tsv", prompt)
    assert a["sommes_produits"] == {"quantite * prix_centimes": "1900"}
    assert b["sommes_produits"] == {"quantite * prix_centimes": "1500"}
    result = combine_tables({"a.csv": a, "b.tsv": b})
    assert result["lignes"] == 5
    assert result["sommes"]["quantite"] == "12"
    assert result["sommes_produits"] == {"quantite * prix_centimes": "3400"}


def test_only_explicit_exact_column_pair_is_multiplied():
    data = "q;p\n2;10\n3;5\n"
    assert measure_table(data, ".csv", "synthese")["sommes_produits"] == {}
    assert measure_table(data, ".csv", "qq * p")["sommes_produits"] == {}
    assert measure_table(data, ".csv", "q * p")["sommes_produits"] == {"q * p": "35"}


def test_decimal_is_exact_not_float_and_quotes_work():
    data = 'nom;quantite;prix\n"A;B";2;0,10\nC;3;0,20\n'
    measure = measure_table(data, ".csv", "quantite * prix")
    assert measure["sommes"]["prix"] == "0.30"
    assert measure["sommes_produits"]["quantite * prix"] == "0.80"


@pytest.mark.parametrize("data", [
    "a;b\n1;2;3\n", "a;a\n1;2\n", "a;b,c\n1;2,3\n",
    "a;b\n1;\"unterminated\n", "a;b\n" + "1;2\n" * 1000
])
def test_malformed_or_ambiguous_does_not_create_measurement(data):
    assert measure_table(data, ".csv", "a * b") is None


def test_missing_or_formula_cells_are_not_numeric():
    result = measure_table("a;b;c\n1;=1+2;3\n;4;5\n", ".csv", "a * c")
    assert result["lignes"] == 2
    assert result["sommes"] == {"c": "8"}
    assert result["sommes_produits"] == {}


def test_incompatible_tables_never_combined():
    a = measure_table("x;y\n1;2\n", ".csv", "x * y")
    b = measure_table("a;b\n3;4\n", ".csv", "a * b")
    assert combine_tables({"a": a, "b": b}) is None


RIGHT = "quantite;prix;prix unitaire\n2;50;10\n3;100;5\n"
LEFT = "net;montant net;prix\n1;10;7\n2;20;8\n"


@pytest.mark.parametrize("operator", ["*", "\u00d7", "multipli\u00e9 par", "MULTIPLIEE PAR"])
def test_overlapping_names_right_and_left(operator):
    right = measure_table(RIGHT, ".csv", f"quantite {operator} prix unitaire")
    assert right["sommes_produits"] == {"quantite * prix unitaire": "35"}
    left = measure_table(LEFT, ".csv", f"montant net {operator} prix")
    assert left["sommes_produits"] == {"montant net * prix": "230"}
    assert "produits_non_mesures" not in right and "produits_non_mesures" not in left


def test_two_explicit_products_with_included_names_are_both_kept():
    result = measure_table(RIGHT, ".csv", "quantite * prix et quantite * prix unitaire")
    assert result["sommes_produits"] == {"quantite * prix": "400", "quantite * prix unitaire": "35"}


def test_discarded_occurrences_do_not_use_product_cap():
    data = "a b;b;c d;d;e f;f;g h;h\n2;1;3;1;4;1;5;1\n"
    prompt = "a b * c d, a b * e f, a b * g h, c d * e f"
    result = measure_table(data, ".csv", prompt)
    assert set(result["sommes_produits"]) == {"a b * c d", "a b * e f", "a b * g h", "c d * e f"}
    assert "produits_non_mesures" not in result
