"""Tracking Service (port 5007) - order progress. Owns tracking.db.

When the status becomes "Out for delivery" or "Delivered", this service asks
the Delivery Service to assign a delivery partner first.
"""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

import requests
from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "tracking.db"
DELIVERY_URL = os.environ.get("DELIVERY_SERVICE_URL", "http://127.0.0.1:5008").rstrip("/")
TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "5"))
ALLOWED = ["Placed", "Preparing", "Out for delivery", "Delivered"]
NEEDS_PARTNER = ("Out for delivery", "Delivered")
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS tracking (
                order_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )""")


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@app.get("/health")
def health():
    return jsonify(service="tracking-service", status="ok")


@app.get("/<int:order_id>")
def get_tracking(order_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM tracking WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        return jsonify(error="No tracking for this order"), 404
    return jsonify(dict(row))


@app.post("/")
def start_tracking():
    data = request.get_json(silent=True) or {}
    try:
        order_id = int(data.get("order_id"))
    except (TypeError, ValueError):
        return jsonify(error="order_id is required"), 400
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO tracking(order_id, status, updated_at) VALUES (?, ?, ?)",
                   (order_id, "Placed", now()))
    return jsonify(order_id=order_id, status="Placed"), 201


@app.put("/<int:order_id>")
def update_status(order_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ALLOWED:
        return jsonify(error=f"status must be one of {ALLOWED}"), 400
    with get_db() as db:
        row = db.execute("SELECT 1 FROM tracking WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        return jsonify(error="No tracking for this order"), 404
    if status in NEEDS_PARTNER:
        try:
            r = requests.post(f"{DELIVERY_URL}/", json={"order_id": order_id}, timeout=TIMEOUT)
        except requests.RequestException:
            return jsonify(error="Delivery service unavailable; status not changed"), 503
        if r.status_code >= 400:
            return jsonify(error="Could not assign a delivery partner"), 502
    with get_db() as db:
        db.execute("UPDATE tracking SET status=?, updated_at=? WHERE order_id=?", (status, now(), order_id))
    return jsonify(order_id=order_id, status=status)


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5007)))
