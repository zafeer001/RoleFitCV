import os
import sqlite3
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = os.environ.get("DATABASE_PATH", "rolefitcv.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                target_role TEXT NOT NULL,
                score INTEGER NOT NULL,
                matched_count INTEGER NOT NULL,
                total_keywords INTEGER NOT NULL,
                scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )


def create_user(email, password):
    clean_email = (email or "").strip().lower()
    if not clean_email or "@" not in clean_email:
        return None, "Please enter a valid email address."
    if not password or len(password) < 6:
        return None, "Password must be at least 6 characters."

    pw_hash = generate_password_hash(password)
    try:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (clean_email, pw_hash),
            )
            return cur.lastrowid, None
    except sqlite3.IntegrityError:
        return None, "An account with this email already exists."


def authenticate_user(email, password):
    clean_email = (email or "").strip().lower()
    with get_conn() as conn:
        user = conn.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
    if user and check_password_hash(user["password_hash"], password or ""):
        return dict(user)
    return None


def update_user_password(email, new_password):
    clean_email = (email or "").strip().lower()
    if not new_password or len(new_password) < 6:
        return False, "Password must be at least 6 characters."

    pw_hash = generate_password_hash(new_password)
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (pw_hash, clean_email),
        )
        if cur.rowcount == 0:
            return False, "No account found with that email."
    return True, None


def save_scan(user_id, target_role, score, matched_count, total_keywords):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO scans (user_id, target_role, score, matched_count, total_keywords)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, target_role, score, matched_count, total_keywords),
        )


def get_recent_scans(user_id, limit=10):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT target_role, score, matched_count, total_keywords, scanned_at
            FROM scans
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]