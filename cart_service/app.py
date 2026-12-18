"""Cart Service (port 5004) - one cart per user. Owns cart.db.

When an item is added, the cart asks the Menu Service for its name and price
and keeps a copy (a snapshot), so the cart still works if the menu is slow.
"""
import os
import sqlite3
from pathlib import Path

import requests
from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "cart.db"
MENU_URL = os.environ.get("MENU_SERVICE_URL", "http://127.0.0.1:5003").rstrip("/")
TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "5"))
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS cart_items (
                user_id INTEGER NOT NULL,
                menu_item_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                unit_price REAL NOT NULL,
                quantity INTEGER NOT NULL,
                PRIMARY KEY (user_id, menu_item_id)
            )""")


def cart_payload(user_id):
    with get_db() as db:
        rows = db.execute("SELECT * FROM cart_items WHERE user_id=? ORDER BY menu_item_id",
                          (user_id,)).fetchall()
    items = [dict(r, subtotal=r["unit_price"] * r["quantity"]) for r in rows]
    return {"user_id": user_id, "items": items, "total": sum(i["subtotal"] for i in items)}


@app.get("/health")
def health():
    return jsonify(service="cart-service", status="ok")


@app.get("/<int:user_id>")
def view_cart(user_id):
    return jsonify(cart_payload(user_id))


@app.post("/<int:user_id>/items")
def add_item(user_id):
    data = request.get_json(silent=True) or {}
    try:
        item_id = int(data.get("menu_item_id"))
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify(error="menu_item_id and quantity must be numbers"), 400
    if quantity < 1 or quantity > 20:
        return jsonify(error="quantity must be between 1 and 20"), 400
    try:
        r = requests.get(f"{MENU_URL}/{item_id}", timeout=TIMEOUT)
    except requests.RequestException:
        return jsonify(error="Menu service unavailable"), 503
    if r.status_code == 404:
        return jsonify(error="Menu item not found"), 404
    item = r.json()
    with get_db() as db:
        db.execute("""
            INSERT INTO cart_items(user_id, menu_item_id, item_name, unit_price, quantity)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, menu_item_id)
            DO UPDATE SET quantity = MIN(quantity + excluded.quantity, 20)""",
                   (user_id, item_id, item["name"], item["price"], quantity))
    return jsonify(cart_payload(user_id)), 201


@app.put("/<int:user_id>/items/<int:item_id>")
def set_quantity(user_id, item_id):
    data = request.get_json(silent=True) or {}
    try:
        quantity = int(data.get("quantity"))
    except (TypeError, ValueError):
        return jsonify(error="quantity must be a number"), 400
    with get_db() as db:
        if quantity <= 0:
            db.execute("DELETE FROM cart_items WHERE user_id=? AND menu_item_id=?", (user_id, item_id))
        else:
            db.execute("UPDATE cart_items SET quantity=? WHERE user_id=? AND menu_item_id=?",
                       (min(quantity, 20), user_id, item_id))
    return jsonify(cart_payload(user_id))


@app.delete("/<int:user_id>")
def clear_cart(user_id):
    with get_db() as db:
        db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
    return jsonify(message="Cart cleared")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5004)))
