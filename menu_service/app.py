"""Menu Service (port 5003) - food items and prices. Owns menu.db.

It stores only a restaurant_id. When a new item is added it asks the
Restaurant Service whether that restaurant exists (service-to-service call).
"""
import os
import sqlite3
from pathlib import Path

import requests
from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "menu.db"
RESTAURANT_URL = os.environ.get("RESTAURANT_SERVICE_URL", "http://127.0.0.1:5002").rstrip("/")
TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "5"))
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS menu_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                restaurant_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL
            )""")
        if db.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0] == 0:
            db.executemany(
                "INSERT INTO menu_items(restaurant_id, name, description, price) VALUES (?, ?, ?, ?)",
                [
                    (1, "Veg Sandwich", "Grilled sandwich with fresh vegetables", 70),
                    (1, "Masala Tea", "Hot tea with Indian spices", 20),
                    (2, "Paneer Fried Rice", "Rice tossed with paneer and vegetables", 140),
                    (2, "Veg Noodles", "Stir-fried noodles", 110),
                    (3, "Fruit Bowl", "Seasonal fresh fruits", 90),
                    (3, "Sprout Salad", "Healthy sprouts and vegetables", 80),
                ],
            )


@app.get("/health")
def health():
    return jsonify(service="menu-service", status="ok")


@app.get("/")
def list_items():
    restaurant_id = request.args.get("restaurant_id", type=int)
    with get_db() as db:
        if restaurant_id:
            rows = db.execute("SELECT * FROM menu_items WHERE restaurant_id=? ORDER BY name",
                              (restaurant_id,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM menu_items ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/<int:item_id>")
def get_item(item_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM menu_items WHERE id=?", (item_id,)).fetchone()
    if row is None:
        return jsonify(error="Menu item not found"), 404
    return jsonify(dict(row))


@app.post("/")
def create_item():
    data = request.get_json(silent=True) or {}
    try:
        restaurant_id = int(data.get("restaurant_id"))
        price = float(data.get("price"))
    except (TypeError, ValueError):
        return jsonify(error="restaurant_id and price must be numbers"), 400
    name = str(data.get("name", "")).strip()
    if not name or price <= 0:
        return jsonify(error="name and a positive price are required"), 400
    try:
        r = requests.get(f"{RESTAURANT_URL}/{restaurant_id}", timeout=TIMEOUT)
    except requests.RequestException:
        return jsonify(error="Restaurant service unavailable"), 503
    if r.status_code == 404:
        return jsonify(error="Restaurant not found"), 404
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO menu_items(restaurant_id, name, description, price) VALUES (?, ?, ?, ?)",
            (restaurant_id, name, str(data.get("description", "")), price))
    return jsonify(id=cur.lastrowid, message="Menu item created"), 201


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5003)))
