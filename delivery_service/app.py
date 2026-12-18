"""Delivery Service (port 5008) - assigns a (demo) delivery partner. Owns delivery.db."""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "delivery.db"
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS deliveries (
                order_id INTEGER PRIMARY KEY,
                partner TEXT NOT NULL,
                assigned_at TEXT NOT NULL
            )""")


@app.get("/health")
def health():
    return jsonify(service="delivery-service", status="ok")


@app.get("/<int:order_id>")
def get_delivery(order_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM deliveries WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        return jsonify(order_id=order_id, partner="Not assigned")
    return jsonify(dict(row))


@app.post("/")
def assign():
    data = request.get_json(silent=True) or {}
    try:
        order_id = int(data.get("order_id"))
    except (TypeError, ValueError):
        return jsonify(error="order_id is required"), 400
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO deliveries(order_id, partner, assigned_at) VALUES (?, ?, ?)",
                   (order_id, "Demo Partner", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        row = db.execute("SELECT * FROM deliveries WHERE order_id=?", (order_id,)).fetchone()
    return jsonify(dict(row)), 201


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5008)))
