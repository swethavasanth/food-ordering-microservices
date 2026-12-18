"""Order Service (port 5005) - places orders. Owns orders.db.

Placing an order is a small workflow that talks to three other services:
  1. User Service      -> does this user exist?
  2. Cart Service      -> what is in the cart? (cleared after the order is saved)
  3. Tracking Service  -> start tracking at status "Placed" (best effort)
"""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

import requests
from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "orders.db"
USER_URL = os.environ.get("USER_SERVICE_URL", "http://127.0.0.1:5001").rstrip("/")
CART_URL = os.environ.get("CART_SERVICE_URL", "http://127.0.0.1:5004").rstrip("/")
TRACKING_URL = os.environ.get("TRACKING_SERVICE_URL", "http://127.0.0.1:5007").rstrip("/")
TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "5"))
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                total REAL NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                menu_item_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );""")


def order_payload(order_id):
    with get_db() as db:
        order = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if order is None:
            return None
        items = db.execute("SELECT menu_item_id, item_name, quantity, unit_price "
                           "FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    return dict(order, items=[dict(i) for i in items])


@app.get("/health")
def health():
    return jsonify(service="order-service", status="ok")


@app.get("/")
def list_orders():
    user_id = request.args.get("user_id", type=int)
    with get_db() as db:
        if user_id:
            rows = db.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/<int:order_id>")
def get_order(order_id):
    order = order_payload(order_id)
    if order is None:
        return jsonify(error="Order not found"), 404
    return jsonify(order)


@app.post("/")
def place_order():
    data = request.get_json(silent=True) or {}
    try:
        user_id = int(data.get("user_id"))
    except (TypeError, ValueError):
        return jsonify(error="user_id is required"), 400

    try:
        u = requests.get(f"{USER_URL}/{user_id}", timeout=TIMEOUT)
        c = requests.get(f"{CART_URL}/{user_id}", timeout=TIMEOUT)
    except requests.RequestException:
        return jsonify(error="User or cart service unavailable"), 503
    if u.status_code == 404:
        return jsonify(error="User not found"), 404
    cart = c.json()
    if not cart.get("items"):
        return jsonify(error="Cart is empty"), 400

    with get_db() as db:
        cur = db.execute("INSERT INTO orders(user_id, total, created_at) VALUES (?, ?, ?)",
                         (user_id, cart["total"], datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        order_id = cur.lastrowid
        db.executemany(
            "INSERT INTO order_items(order_id, menu_item_id, item_name, quantity, unit_price) VALUES (?, ?, ?, ?, ?)",
            [(order_id, i["menu_item_id"], i["item_name"], i["quantity"], i["unit_price"]) for i in cart["items"]])

    # After the order is saved: clear the cart and start tracking.
    # These are best effort; a failure here must not lose the order.
    try:
        requests.delete(f"{CART_URL}/{user_id}", timeout=TIMEOUT)
    except requests.RequestException:
        pass
    try:
        requests.post(f"{TRACKING_URL}/", json={"order_id": order_id}, timeout=TIMEOUT)
    except requests.RequestException:
        pass
    return jsonify(order_payload(order_id)), 201


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5005)))
