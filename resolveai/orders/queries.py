from resolveai.config import settings
from resolveai.db.store import reader


def list_orders(path=settings.database):
    with reader(path) as db:
        return [dict(row) for row in db.execute("""
            SELECT o.id, o.placed_on, c.name, o.status, o.currency,
                   sum(i.quantity * i.unit_paise) AS total_paise
            FROM orders o JOIN customers c ON c.id=o.customer_id
            JOIN order_items i ON i.order_id=o.id
            GROUP BY o.id ORDER BY o.placed_on DESC, o.id DESC
        """)]


def items(order_id: str, path=settings.database):
    with reader(path) as db:
        return [dict(row) for row in db.execute("""
            SELECT sku, product, quantity, unit_paise FROM order_items
            WHERE order_id=? ORDER BY sku
        """, (order_id,))]
