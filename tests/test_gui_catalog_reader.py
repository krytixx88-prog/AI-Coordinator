import sqlite3

import pytest

from catalogue import Catalogue
from ai_coordinator_gui.services.catalog_reader import CatalogReader


def test_catalogue_read_only(tmp_path):
    path = tmp_path / "catalogue.db"
    catalogue = Catalogue(path)
    catalogue.ajouter("Ollama", "https://github.com/ollama/ollama")

    reader = CatalogReader(path)
    before = reader.lister()
    assert len(before) == 1
    assert reader.derniere_collecte() is None

    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        with reader.transaction() as db:
            db.execute("DELETE FROM tools")

    assert reader.lister() == before


def test_missing_catalogue(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(sqlite3.OperationalError):
        CatalogReader(path)
    assert not path.exists()