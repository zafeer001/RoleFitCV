CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    target_role TEXT NOT NULL,
    score INTEGER NOT NULL,
    matched_count INTEGER NOT NULL,
    total_keywords INTEGER NOT NULL,
    scanned_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);