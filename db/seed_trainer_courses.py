# FILE: db/seed_trainer_courses.py
"""
إضافة دورات نموذجية لأول مدرب معتمد — لاختبار قسم «دوراتي» في لوحة المدرب.
يشغّل بعد init_db و seed_admin ووجود مدرب مقبول: python db/seed_trainer_courses.py
"""
import os
import sys
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "db", "data.db")


def seed():
    if not os.path.exists(DB_PATH):
        print("شغّل أولاً: python db/init_db.py")
        return
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT id FROM users WHERE role = 'trainer' AND approved = 1 ORDER BY id LIMIT 1")
    row = cur.fetchone()
    if not row:
        print("لا يوجد مدرب معتمد. شغّل تسجيل مدرب ووافق عليه من لوحة الأدمن.")
        conn.close()
        return
    trainer_id = row["id"]

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='categories'")
    if not cur.fetchone():
        cur.execute("CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP)")
        cur.execute("INSERT INTO categories (name) VALUES ('تطوير ذاتي'), ('تقني'), ('إداري')")
    cur.execute("SELECT id FROM categories LIMIT 1")
    cat = cur.fetchone()
    category_id = cat["id"] if cat else None

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rooms'")
    if not cur.fetchone():
        cur.execute("CREATE TABLE IF NOT EXISTS rooms (id INTEGER PRIMARY KEY AUTOINCREMENT, room_name TEXT, capacity INTEGER, notes TEXT, is_active INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        cur.execute("INSERT INTO rooms (room_name, capacity, is_active) VALUES ('القاعة أ', 30, 1), ('القاعة ب', 20, 1)")
    cur.execute("SELECT id FROM rooms WHERE is_active = 1 LIMIT 1")
    room = cur.fetchone()
    room_id = room["id"] if room else None

    cur.execute("PRAGMA table_info(courses)")
    cols = [c["name"] for c in cur.fetchall()]
    if "slug" not in cols:
        print("جدول courses قديم. شغّل التطبيق مرة واحدة (python app.py) لترقية الجدول ثم أعد تشغيل هذا السكربت.")
        conn.close()
        return
    cur.execute("""
        CREATE TABLE IF NOT EXISTS course_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            session_date DATE NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            room_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    now = datetime.utcnow()
    start1 = (now + timedelta(days=7)).strftime("%Y-%m-%d")
    end1 = (now + timedelta(days=14)).strftime("%Y-%m-%d")
    start2 = (now + timedelta(days=30)).strftime("%Y-%m-%d")
    end2 = (now + timedelta(days=37)).strftime("%Y-%m-%d")
    start3 = (now - timedelta(days=10)).strftime("%Y-%m-%d")
    end3 = (now + timedelta(days=3)).strftime("%Y-%m-%d")

    courses_data = [
        ("إدارة الوقت والتركيز", "دورة تطبيقية في تنظيم المهام وزيادة الإنتاجية.", "draft", 0, start1, end1),
        ("أساسيات البرمجة للمبتدئين", "مدخل إلى التفكير البرمجي ولغة Python.", "pending", 199, start2, end2),
        ("القيادة الفعّالة", "مهارات القيادة والتواصل مع الفريق.", "approved", 0, start3, end3),
    ]
    updated = now.strftime("%Y-%m-%dT%H:%M:%S")

    for title, short_desc, status, price, start_date, end_date in courses_data:
        slug = title.replace(" ", "-").lower()[:50]
        cur.execute("SELECT id FROM courses WHERE slug = ? OR slug LIKE ?", (slug, slug + "-%"))
        existing = cur.fetchall()
        slug = slug if not existing else slug + "-" + str(len(existing) + 1)
        cur.execute(
            """INSERT INTO courses (title, slug, short_description, full_description, trainer_id, category_id, room_id, price, currency, capacity, level, thumbnail_path, attachments_json, tags_json, status, start_date, end_date, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'SAR', 25, 'مبتدئ', NULL, '[]', '[]', ?, ?, ?, ?)""",
            (title, slug, short_desc, short_desc, trainer_id, category_id, room_id, price, status, start_date, end_date, updated),
        )
        cid = cur.lastrowid
        cur.execute(
            "INSERT INTO course_sessions (course_id, session_date, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)",
            (cid, start_date, "09:00", "12:00", room_id),
        )
        cur.execute(
            "INSERT INTO course_sessions (course_id, session_date, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)",
            (cid, end_date, "09:00", "12:00", room_id),
        )

    conn.commit()
    conn.close()
    print("تم إضافة", len(courses_data), "دورات نموذجية للمدرب id =", trainer_id)
    print("سجّل دخولاً كمدرب وافتح لوحة المدرب → دوراتي.")


if __name__ == "__main__":
    seed()
