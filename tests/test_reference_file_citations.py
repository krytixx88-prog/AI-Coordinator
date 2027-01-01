"""Une mention de cache ne constitue pas un fichier Python manquant."""
import method


def test_cache_names_are_not_truncated_into_nonexistent_cited_files():
    text = "Caches à ranger : `.pytest_cache/`, `executor/.pytest_cache/`, `executor/.pytest_cache`."
    assert method.CHEMIN_CITE.findall(text) == []
    item = {"id": "M75", "state": "ouvert", "text": text, "history": []}
    assert not method.incoherences([item], [], tracked=["src/main.py"], local_propre=True)


def test_real_file_and_source_line_citations_still_count():
    text = "Voir src/main.py:12, docs/ROADMAP.md#structure, missing.py."
    assert method.CHEMIN_CITE.findall(text) == ["src/main.py", "docs/ROADMAP.md", "missing.py"]
    item = {"id": "M1", "state": "ouvert", "text": text, "history": []}
    result = method.incoherences([item], [], tracked=["src/main.py", "docs/ROADMAP.md"], local_propre=True)
    assert len(result) == 1 and result[0]["type"] == "source_absente"
    assert "missing.py" in result[0]["detail"]
