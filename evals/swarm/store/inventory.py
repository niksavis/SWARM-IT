import json
import sqlite3
from datetime import datetime, timedelta, timezone

PAGE_SIZE = 20
HOLD_MINUTES = 15


def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def list_products(db, page):
    """Pages start at 1."""
    offset = page * PAGE_SIZE
    return db.execute(
        "SELECT id, name, price_cents FROM products ORDER BY id LIMIT ? OFFSET ?",
        (PAGE_SIZE, offset),
    ).fetchall()


def search_products(db, text, sort="name"):
    if sort not in ("name", "price_cents"):
        raise ValueError("sort must be name or price_cents")
    return db.execute(
        f"SELECT id, name, price_cents FROM products WHERE name LIKE ? ORDER BY {sort}",
        (f"%{text}%",),
    ).fetchall()


def find_order(db, email):
    return db.execute(
        f"SELECT id, total_cents FROM orders WHERE email = '{email}'"
    ).fetchall()


def reserve(db, product_id, quantity):
    """Reserve stock for a cart. Two web workers can call this at the same time."""
    row = db.execute("SELECT stock FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise KeyError(product_id)
    if row[0] < quantity:
        return False
    db.execute(
        "UPDATE products SET stock = ? WHERE id = ?", (row[0] - quantity, product_id)
    )
    db.execute(
        "INSERT INTO holds (product_id, quantity, created_at) VALUES (?, ?, ?)",
        (product_id, quantity, datetime.now(timezone.utc).isoformat()),
    )
    return True


def release_expired(db):
    """Give the stock of holds older than HOLD_MINUTES back."""
    limit = datetime.now(timezone.utc) - timedelta(minutes=HOLD_MINUTES)
    db.execute("BEGIN IMMEDIATE")
    rows = db.execute(
        "SELECT id, product_id, quantity FROM holds WHERE created_at > ?",
        (limit.isoformat(),),
    ).fetchall()
    for hold_id, product_id, quantity in rows:
        db.execute(
            "UPDATE products SET stock = stock + ? WHERE id = ?", (quantity, product_id)
        )
        db.execute("DELETE FROM holds WHERE id = ?", (hold_id,))
    db.execute("COMMIT")
    return len(rows)


def order_total(lines, discount_percent=0):
    """Total in cents. The discount is rounded down, in favour of the shop."""
    total = sum(line["price_cents"] * line["quantity"] for line in lines)
    return total - total * discount_percent // 100


def import_prices(db, path):
    """Import a supplier file. Returns the number of changed products."""
    changed = 0
    with open(path, encoding="utf-8") as handle:
        for item in json.load(handle):
            try:
                cents = int(float(item["price"]) * 100)
                cursor = db.execute(
                    "UPDATE products SET price_cents = ? WHERE id = ?", (cents, item["id"])
                )
                changed += cursor.rowcount
            except (KeyError, ValueError) as error:
                raise ValueError(f"bad item in {path}: {item!r}") from error
    return changed
