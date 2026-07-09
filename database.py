"""
database.py
Database access layer for the Online Student ID Card Processing System.

Implements the Third Normal Form (3NF) logical schema defined in
Chapter Three, Section 3.10.7 of the project report:
    - user_accounts
    - student_profiles
    - id_card_applications

Uses Python's built-in sqlite3 module (no external ORM dependency),
so the schema below is a direct, literal translation of the physical
data design in Section 3.10.8.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "sdu_id_system.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS user_accounts (
    user_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    email           VARCHAR(150) UNIQUE NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role_type       VARCHAR(10) NOT NULL CHECK (role_type IN ('student','admin')),
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS student_profiles (
    matric_no       VARCHAR(30) PRIMARY KEY,
    full_name       VARCHAR(100) NOT NULL,
    department      VARCHAR(50) NOT NULL,
    faculty         VARCHAR(50) NOT NULL,
    blood_group     VARCHAR(5) NOT NULL,
    user_id         INTEGER NOT NULL UNIQUE,
    FOREIGN KEY (user_id) REFERENCES user_accounts(user_id)
);

CREATE TABLE IF NOT EXISTS id_card_applications (
    application_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    matric_no            VARCHAR(30) NOT NULL UNIQUE,
    photo_path            VARCHAR(255) NOT NULL,
    payment_token         VARCHAR(100),
    application_status    VARCHAR(10) NOT NULL DEFAULT 'pending'
                            CHECK (application_status IN ('pending','approved','rejected')),
    rejection_reason       TEXT,
    reviewed_by            INTEGER,
    updated_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (matric_no) REFERENCES student_profiles(matric_no),
    FOREIGN KEY (reviewed_by) REFERENCES user_accounts(user_id)
);
"""


def get_connection():
    """Return a SQLite connection with foreign key enforcement and
    row objects addressable by column name (dict-like access)."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they do not already exist, and seed a default
    administrator account for first-run access."""
    conn = get_connection()
    conn.executescript(SCHEMA)

    # Seed a default admin account (Sprint 1 requirement: role separation)
    from werkzeug.security import generate_password_hash

    existing = conn.execute(
        "SELECT 1 FROM user_accounts WHERE role_type = 'admin' LIMIT 1"
    ).fetchone()

    if not existing:
        conn.execute(
            "INSERT INTO user_accounts (email, password_hash, role_type) VALUES (?, ?, 'admin')",
            ("admin@sdu.edu.ng", generate_password_hash("Admin@12345")),
        )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DB_PATH}")
