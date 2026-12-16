import sqlite3
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path

from resolveai.config import settings

VERSION = 1
HERE = Path(__file__).parent
TABLES = ("customers", "orders", "order_items", "support_tickets",
          "action_proposals", "approval_decisions", "audit_events")


def schema_signature(db):
    return list(map(tuple, db.execute("""
        SELECT type, name, sql FROM sqlite_schema
        WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name
    """)))


@lru_cache(maxsize=1)
def expected_schema():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript((HERE / "schema.sql").read_text())
        return schema_signature(db)


def validate(db: sqlite3.Connection) -> dict[str, int]:
    if db.execute("PRAGMA user_version").fetchone()[0] != VERSION:
        raise ValueError("Unsupported database version")
    if schema_signature(db) != expected_schema():
        raise ValueError("Schema does not match this release")
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise ValueError("Database integrity failure")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Broken reference")
    counts = {name: db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
              for name in TABLES}
    if not counts["orders"] or db.execute("""
        SELECT 1 FROM orders o WHERE NOT EXISTS
        (SELECT 1 FROM order_items i WHERE i.order_id=o.id)
    """).fetchone():
        raise ValueError("Expected orders with line items")
    return counts


@contextmanager
def reader(path: Path = settings.database):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        yield db


def inventory(path: Path = settings.database) -> dict[str, int]:
    with reader(path) as db:
        return validate(db)


def initialize(path: Path = settings.database) -> dict[str, int]:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists():
        return inventory(path)
    schema = (HERE / "schema.sql").read_text()
    seed = (HERE / "seed.sql").read_text()
    path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(f"BEGIN;\n{schema}\n{seed}\nPRAGMA user_version={VERSION};")
        return validate(db)
