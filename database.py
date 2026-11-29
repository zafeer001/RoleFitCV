from contextlib import contextmanager
import os
import sqlite3
from werkzeug.security import check_password_hash, generate_password_hash

DATABASE_URL = os.environ.get("DATABASE_URL")
DB_PATH = os.environ.get("DATABASE_PATH", "rolefitcv.db")

if DATABASE_URL:
    import psycopg2
    from psycopg2.extras import RealDictCursor


@contextmanager
def get_conn():
    if DATABASE_URL:
        conn_str = DATABASE_URL
        if "sslmode=" not in conn_str:
            sep = "&" if "?" in conn_str else "?"
            conn_str = f"{conn_str}{sep}sslmode=require"
        conn = psycopg2.connect(conn_str, cursor_factory=RealDictCursor)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db():
    if DATABASE_URL:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        email TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS scans (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id),
                        target_role TEXT NOT NULL,
                        score INTEGER NOT NULL,
                        matched_count INTEGER NOT NULL,
                        total_keywords INTEGER NOT NULL,
                        scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
    else:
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
    if DATABASE_URL:
        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id",
                        (clean_email, pw_hash),
                    )
                    row = cur.fetchone()
                    return row["id"], None
        except psycopg2.IntegrityError:
            return None, "An account with this email already exists."
    else:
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
    if DATABASE_URL:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, email, password_hash FROM users WHERE email = %s",
                    (clean_email,),
                )
                user = cur.fetchone()
    else:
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
    if DATABASE_URL:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE users SET password_hash = %s WHERE email = %s",
                    (pw_hash, clean_email),
                )
                if cur.rowcount == 0:
                    return False, "No account found with that email."
    else:
        with get_conn() as conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (pw_hash, clean_email),
            )
            if cur.rowcount == 0:
                return False, "No account found with that email."
    return True, None


def save_scan(user_id, target_role, score, matched_count, total_keywords):
    if DATABASE_URL:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO scans (user_id, target_role, score, matched_count, total_keywords)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (user_id, target_role, score, matched_count, total_keywords),
                )
    else:
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO scans (user_id, target_role, score, matched_count, total_keywords)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, target_role, score, matched_count, total_keywords),
            )


def get_recent_scans(user_id, limit=10):
    if DATABASE_URL:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT target_role, score, matched_count, total_keywords, scanned_at
                    FROM scans
                    WHERE user_id = %s
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (user_id, limit),
                )
                rows = cur.fetchall()
    else:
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
