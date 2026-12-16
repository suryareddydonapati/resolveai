"""Customer-scoped order queries for the workflow and demo UI."""
from pathlib import Path

from resolveai.config import settings
from resolveai.db.store import reader

SUMMARY = """
    SELECT o.id, o.placed_on, o.status, o.currency,
           SUM(i.quantity * i.unit_paise) AS total_paise
    FROM orders o JOIN order_items i ON i.order_id = o.id
    WHERE o.customer_id = ?
"""


def owned_orders(customer_id: str, database: Path = settings.database):
    with reader(database) as db:
        return [dict(row) for row in db.execute(
            SUMMARY + " GROUP BY o.id ORDER BY o.placed_on DESC, o.id", (customer_id,)
        )]


def owned_order(customer_id: str, order_id: str, database: Path = settings.database):
    with reader(database) as db:
        row = db.execute(SUMMARY + " AND o.id = ? GROUP BY o.id", (customer_id, order_id)).fetchone()
        if row is None:
            return None
        order = dict(row)
        order["items"] = [dict(item) for item in db.execute("""
            SELECT i.sku, i.product, i.quantity, i.unit_paise
            FROM order_items i JOIN orders o ON o.id = i.order_id
            WHERE o.customer_id = ? AND o.id = ? ORDER BY i.sku
        """, (customer_id, order_id))]
        return order
