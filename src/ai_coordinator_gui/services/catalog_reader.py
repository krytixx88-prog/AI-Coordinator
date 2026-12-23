"""Read-only access to the existing catalogue."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from catalogue import Catalogue


class CatalogReader(Catalogue):
    def __init__(self, path):
        self.path = Path(path).resolve()
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version != self.VERSION:
                raise ValueError("Unsupported catalogue schema")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(
            self.path.as_uri() + "?mode=ro",
            uri=True,
            timeout=2,
        )
        try:
            db.execute("PRAGMA query_only=ON")
            yield db
        finally:
            db.close()