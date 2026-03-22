# FILE: db/seed_admin.py
"""
Create initial admin user. Run after init_db.py.
Usage: python db/seed_admin.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "db", "data.db")

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@eliteworld.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
ADMIN_NAME = os.environ.get("ADMIN_NAME", "مدير النظام")


def seed_admin():
    if not os.path.exists(DB_PATH):
        print("Run python db/init_db.py first.")
        return
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email = ?", (ADMIN_EMAIL,))
    if cur.fetchone():
        print("Admin already exists.")
        conn.close()
        return
    pw_hash = generate_password_hash(ADMIN_PASSWORD, method="scrypt")
    cur.execute(
        "INSERT INTO users (name, email, phone, password_hash, role, approved) VALUES (?, ?, ?, ?, ?, ?)",
        (ADMIN_NAME, ADMIN_EMAIL, "", pw_hash, "admin", 1),
    )
    conn.commit()
    conn.close()
    print("Admin user created. Email:", ADMIN_EMAIL)


if __name__ == "__main__":
    seed_admin()
