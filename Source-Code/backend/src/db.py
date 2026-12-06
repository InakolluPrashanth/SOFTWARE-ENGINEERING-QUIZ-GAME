"""Database helpers: connection handling, schema creation and first-run seeding."""
import os
import sqlite3

from flask import current_app, g
from werkzeug.security import generate_password_hash

from seed_data import DEMO_USERS, SETTINGS, TOPICS


def get_db():
    """Return the SQLite connection for the current request."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    """Create tables and, on first run, insert settings, demo users and sample questions."""
    conn = get_db()
    with open(os.path.join(os.path.dirname(__file__), "schema.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())
    for key, value in SETTINGS.items():
        conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value))
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        for name, email, password, role in DEMO_USERS:
            conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                (name, email, generate_password_hash(password), role),
            )
    if conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0] == 0:
        for topic_name, description, questions in TOPICS:
            topic_id = conn.execute(
                "INSERT INTO topics (topic_name, description) VALUES (?, ?)",
                (topic_name, description),
            ).lastrowid
            for text, difficulty, options, correct in questions:
                qid = conn.execute(
                    "INSERT INTO questions (topic_id, question_text, difficulty) VALUES (?, ?, ?)",
                    (topic_id, text, difficulty),
                ).lastrowid
                for i, option_text in enumerate(options):
                    conn.execute(
                        "INSERT INTO options (question_id, option_text, is_correct) VALUES (?, ?, ?)",
                        (qid, option_text, 1 if i == correct else 0),
                    )
    conn.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
