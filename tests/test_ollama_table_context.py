from agents import OllamaAgent
from pathlib import Path


def test_explicit_tabular_sources_preserve_delimiters_and_rows(tmp_path):
    csv = "nom;quantite\nA;2\nB;5\n"
    tsv = "nom\tquantite\nC\t7\n"
    (tmp_path / "source.csv").write_text(csv, encoding="utf-8")
    (tmp_path / "autre.tsv").write_text(tsv, encoding="utf-8")
    (tmp_path / "non_demande.csv").write_text("NE_PAS_LIRE", encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, "Analyse source.csv et autre.tsv.")
    assert csv in context and tsv in context
    assert "NE_PAS_LIRE" not in context
    assert "NE_PAS_LIRE" not in OllamaAgent._bounded_context(tmp_path, "Bonjour")
    assert "donnees" in context.lower() or "donn\u00e9es" in context.lower()


def test_large_table_is_explicitly_omitted_never_partial(tmp_path):
    file = tmp_path / "source.csv"
    file.write_text("MARQUEUR;42\n" * 1000, encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, "Calcule la somme de source.csv.")
    assert "source.csv" in context and "NON TRANSMIS" in context
    assert "MARQUEUR;42" not in context


def test_table_that_cannot_fit_remaining_context_is_not_truncated(tmp_path):
    file = tmp_path / "source.csv"
    file.write_text("MARQUEUR;42\n" * 80, encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, "Lis source.csv.", limit_chars=250)
    assert "source.csv" in context and "NON TRANSMIS" in context
    assert "MARQUEUR;42" not in context


def test_invalid_table_encoding_is_not_silently_replaced(tmp_path):
    (tmp_path / "source.csv").write_bytes(b"prix;\xff\n")
    context = OllamaAgent._bounded_context(tmp_path, "Lis source.csv.")
    assert "source.csv" in context and "NON TRANSMIS" in context
    assert "prix;" not in context


def test_table_paths_respect_existing_scope_and_forbidden_folders(tmp_path):
    root = tmp_path / "projet"
    root.mkdir()
    (tmp_path / "externe.csv").write_text("HORS_PERIMETRE", encoding="utf-8")
    (root / "secrets").mkdir()
    (root / "secrets" / "secret.csv").write_text("EXCLU", encoding="utf-8")
    (root / "local.csv.bak").write_text("SAUVEGARDE", encoding="utf-8")
    context = OllamaAgent._bounded_context(root, "Lis ../externe.csv et secrets/secret.csv et local.csv.bak.")
    assert "HORS_PERIMETRE" not in context and "EXCLU" not in context and "SAUVEGARDE" not in context


def test_quoted_table_name_with_spaces_is_not_confused_with_suffix(tmp_path):
    (tmp_path / "ventes janvier.csv").write_text("JUSTE;42\n", encoding="utf-8")
    (tmp_path / "janvier.csv").write_text("AUTRE;99\n", encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, 'Lis "ventes janvier.csv".')
    assert "JUSTE;42" in context and "AUTRE;99" not in context


def test_table_with_redacted_secret_is_not_presented_as_complete(tmp_path):
    from ai_coordinator.executor.report import redact_secrets
    secret = "sk-" + "F" * 32
    assert redact_secrets(secret) != secret
    (tmp_path / "source.csv").write_text("RESULTAT;" + secret + "\n", encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, "Lis source.csv.")
    assert "NON TRANSMIS" in context
    assert secret not in context and "RESULTAT;" not in context


def test_local_table_context_supplies_exact_deterministic_totals(tmp_path):
    (tmp_path / "source.csv").write_text("nom;q;p\nA;2;125\nB;3;250\nC;1;900\n", encoding="utf-8")
    (tmp_path / "source.tsv").write_text("nom\tq\tp\nD\t4\t75\nE\t2\t600\n", encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, "Lis source.csv et source.tsv : q * p.")
    assert '"q * p":"1900"' in context and '"q * p":"1500"' in context
    assert '"q * p":"3400"' in context
    assert '"lignes":5' in context and '"q":"12"' in context


def test_no_combined_fact_when_one_named_file_was_omitted(tmp_path):
    (tmp_path / "source.csv").write_text("nom;q;p\nA;2;125\n", encoding="utf-8")
    (tmp_path / "source.tsv").write_text("nom\tq\tp\n" + "B\t2\t3\n" * 1000, encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, "Lis source.csv et source.tsv : q * p.")
    assert "NON TRANSMIS" in context and "Cumul arithm" not in context
