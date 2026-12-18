"""Payment Service (port 5006) - DEMO payments only, no real money. Owns payments.db.

The amount is not trusted from the caller: the service asks the Order Service
for the order total.
"""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

import requests
from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "payments.db"
ORDER_URL = os.environ.get("ORDER_SERVICE_URL", "http://127.0.0.1:5005").rstrip("/")
TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "5"))
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL UNIQUE,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                paid_at TEXT NOT NULL
            )""")


@app.get("/health")
def health():
    return jsonify(service="payment-service", status="ok")


@app.get("/<int:order_id>")
def get_payment(order_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM payments WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        return jsonify(order_id=order_id, status="Pending")
    return jsonify(dict(row))


@app.post("/")
def pay():
    data = request.get_json(silent=True) or {}
    try:
        order_id = int(data.get("order_id"))
    except (TypeError, ValueError):
        return jsonify(error="order_id is required"), 400
    try:
        r = requests.get(f"{ORDER_URL}/{order_id}", timeout=TIMEOUT)
    except requests.RequestException:
        return jsonify(error="Order service unavailable"), 503
    if r.status_code == 404:
        return jsonify(error="Order not found"), 404
    amount = r.json()["total"]
    with get_db() as db:
        existing = db.execute("SELECT * FROM payments WHERE order_id=?", (order_id,)).fetchone()
        if existing:
            return jsonify(dict(existing, message="Already paid")), 200
        cur = db.execute("INSERT INTO payments(order_id, amount, status, paid_at) VALUES (?, ?, ?, ?)",
                         (order_id, amount, "Paid (Demo)", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    return jsonify(id=cur.lastrowid, order_id=order_id, amount=amount,
                   status="Paid (Demo)", message="Demo payment successful. No real money was charged."), 201


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5006)))
