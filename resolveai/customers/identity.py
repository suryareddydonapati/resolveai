from pathlib import Path

from resolveai.db.store import reader


def demo_customers(database: Path):
    with reader(database) as db:
        return {row["id"]: row["name"] for row in db.execute("SELECT id, name FROM customers ORDER BY id")}


def exists(customer_id: str, database: Path):
    with reader(database) as db:
        return db.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone() is not None
