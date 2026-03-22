# FILE: db/seed_trainees.py
"""
Create sample trainees and optional courses/enrollments for testing admin trainees.
Run after init_db.py: python db/seed_trainees.py [count]
Default count=35 for pagination testing.
"""
import os
import sys
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "db", "data.db")

NAMES = [
    "أحمد محمد", "فاطمة علي", "خالد حسن", "نورة سعد", "عمر يوسف",
    "سارة عبدالله", "ماجد إبراهيم", "هدى محمود", "ياسر راشد", "لمياء فارس",
    "طارق وائل", "ريم بدر", "سامي ناصر", "داليا كريم", "وليد جابر",
    "لينا عماد", "رامي زياد", "جنى وسام", "باسم حازم", "ميساء طارق",
    "أنس غسان", "تالة ياسر", "قصي معن", "رنا باسل", "زياد جمال",
    "هند وليد", "مازن ثائر", "إيمان رامي", "فادي لؤي", "شيماء نادر",
    "لؤي عادل", "رانية سامر", "صالح بدر", "منى كمال", "حسام نبيل",
]


def seed_trainees(count=35):
    if not os.path.exists(DB_PATH):
        print("Run python db/init_db.py first.")
        return
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='courses'")
    if not cur.fetchone():
        cur.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                start_date DATE,
                end_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trainee_id INTEGER NOT NULL,
                course_id INTEGER NOT NULL,
                attendance_status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

    pw_hash = generate_password_hash("trainee123", method="scrypt")
    existing = set()
    cur.execute("SELECT email FROM users WHERE role = 'trainee'")
    for row in cur.fetchall():
        existing.add(row[0])

    added = 0
    for i in range(count):
        name = random.choice(NAMES) + " " + str(i + 1)
        email = "trainee{:d}@test.com".format(i + 1)
        if email in existing:
            continue
        phone = "".join([str(random.randint(0, 9)) for _ in range(8)])
        approved = 1 if random.random() > 0.3 else 0
        days_ago = random.randint(1, 365)
        created = (datetime.utcnow() - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "INSERT INTO users (name, email, phone, password_hash, role, approved, created_at) VALUES (?, ?, ?, ?, 'trainee', ?, ?)",
            (name, email, phone, pw_hash, approved, created),
        )
        existing.add(email)
        added += 1

    conn.commit()

    cur.execute("SELECT COUNT(*) FROM courses")
    n_courses = cur.fetchone()[0]
    if n_courses == 0:
        for title in ["دورة تطوير الويب", "دورة إدارة المشاريع", "دورة التسويق الرقمي"]:
            cur.execute(
                "INSERT INTO courses (title, start_date, end_date) VALUES (?, date('now','-30 days'), date('now','+30 days'))",
                (title,),
            )
        conn.commit()
        cur.execute("SELECT id FROM courses")
        course_ids = [r[0] for r in cur.fetchall()]
        cur.execute("SELECT id FROM users WHERE role = 'trainee' LIMIT 10")
        trainee_ids = [r[0] for r in cur.fetchall()]
        for tid in trainee_ids:
            for cid in random.sample(course_ids, min(2, len(course_ids))):
                cur.execute(
                    "INSERT INTO enrollments (trainee_id, course_id, attendance_status) VALUES (?, ?, ?)",
                    (tid, cid, random.choice(["attended", "pending", "absent"])),
                )
        conn.commit()

    conn.close()
    print("Added", added, "trainees.")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 35
    seed_trainees(n)
