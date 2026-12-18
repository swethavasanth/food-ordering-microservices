"""User Service (port 5001) - registration and user profiles. Owns users.db."""
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request

DB_PATH = Path(__file__).resolve().parent / "users.db"
app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE
            )""")


@app.get("/health")
def health():
    return jsonify(service="user-service", status="ok")


@app.get("/")
def list_users():
    with get_db() as db:
        rows = db.execute("SELECT * FROM users ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/<int:user_id>")
def get_user(user_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if row is None:
        return jsonify(error="User not found"), 404
    return jsonify(dict(row))


@app.post("/")
def create_user():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    if not name or not email:
        return jsonify(error="name and email are required"), 400
    try:
        with get_db() as db:
            cur = db.execute("INSERT INTO users(name, email) VALUES (?, ?)", (name, email))
        return jsonify(id=cur.lastrowid, message="User created"), 201
    except sqlite3.IntegrityError:
        return jsonify(error="This email is already registered"), 409


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)))
