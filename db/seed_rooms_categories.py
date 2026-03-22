# FILE: db/seed_rooms_categories.py
"""
إدراج بيانات أولية للقاعات والفئات (للتطوير والمعاينة).
تشغيل من جذر المشروع: python db/seed_rooms_categories.py
"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "db", "data.db")


def seed():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rooms'")
    if not cur.fetchone():
        cur.execute("""
            CREATE TABLE rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_name TEXT NOT NULL,
                capacity INTEGER NOT NULL DEFAULT 0,
                notes TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                color_hex TEXT DEFAULT '#3B82F6',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    else:
        try:
            cur.execute("ALTER TABLE rooms ADD COLUMN color_hex TEXT DEFAULT '#3B82F6'")
        except sqlite3.OperationalError:
            pass

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='categories'")
    if not cur.fetchone():
        cur.execute("""
            CREATE TABLE categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            )
        """)

    cur.execute("SELECT COUNT(*) FROM rooms")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO rooms (room_name, capacity, notes, is_active, color_hex) VALUES (?, ?, ?, ?, ?)",
            [
                ("قاعة A", 30, "طابق أول", 1, "#3B82F6"),
                ("قاعة B", 20, "", 1, "#10B981"),
                ("قاعة التدريب الافتراضية", 100, "أونلاين", 1, "#8B5CF6"),
            ],
        )
        print("تم إدراج قاعات افتراضية.")

    cur.execute("SELECT COUNT(*) FROM categories")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO categories (name) VALUES (?)",
            [("برمجة",), ("تطوير ويب",), ("إدارة مشاريع",), ("اللغة الإنجليزية",), ("مهارات شخصية",)],
        )
        print("تم إدراج فئات افتراضية.")

    conn.commit()
    conn.close()
    print("انتهى seed_rooms_categories.")


if __name__ == "__main__":
    seed()
