"""Restaurant Service (port 5002) - browse and manage restaurants. Owns restaurants.db."""
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "restaurants.db"
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS restaurants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                location TEXT NOT NULL
            )""")
        if db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0] == 0:
            db.executemany("INSERT INTO restaurants(name, location) VALUES (?, ?)", [
                ("Campus Cafe", "Karunya Campus"),
                ("Spice Garden", "Coimbatore"),
                ("Green Bowl", "Coimbatore"),
            ])


@app.get("/health")
def health():
    return jsonify(service="restaurant-service", status="ok")


@app.get("/")
def list_restaurants():
    with get_db() as db:
        rows = db.execute("SELECT * FROM restaurants ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/<int:restaurant_id>")
def get_restaurant(restaurant_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
    if row is None:
        return jsonify(error="Restaurant not found"), 404
    return jsonify(dict(row))


@app.post("/")
def create_restaurant():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    location = str(data.get("location", "")).strip()
    if not name or not location:
        return jsonify(error="name and location are required"), 400
    with get_db() as db:
        cur = db.execute("INSERT INTO restaurants(name, location) VALUES (?, ?)", (name, location))
    return jsonify(id=cur.lastrowid, message="Restaurant created"), 201


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5002)))
