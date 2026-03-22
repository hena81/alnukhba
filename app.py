# FILE: app.py
"""
Flask app: Elite World Training Center — auth, registration, admin.
"""
import os
import mimetypes
from dotenv import load_dotenv
load_dotenv()
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, Blueprint, render_template, request, redirect, url_for, flash, Response, stream_with_context, jsonify, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
import io
import json
import shutil
import unicodedata

# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "db", "data.db")
UPLOAD_BASE = os.path.join(BASE_DIR, "uploads", "trainers")
UPLOAD_TRAINEES = os.path.join(BASE_DIR, "uploads", "trainees")
UPLOAD_COURSES = os.path.join(BASE_DIR, "uploads", "courses")
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB (للرفع العادي)
MAX_COURSE_UPLOAD = 16 * 1024 * 1024  # 16MB إجمالي لصفحة إنشاء الدورة
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "zip"}

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_CONTENT_LENGTH", MAX_COURSE_UPLOAD))

# Flask-Mail (placeholder — set in .env for real use)
app.config["MAIL_SERVER"] = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"] = int(os.environ.get("MAIL_PORT", "587"))
app.config["MAIL_USE_TLS"] = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
app.config["MAIL_USERNAME"] = os.environ.get("MAIL_USERNAME", "hany81.computer@gmail.com")
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD", "dsueovtrvlkpyjom")
app.config["MAIL_DEFAULT_SENDER"] = os.environ.get("MAIL_DEFAULT_SENDER", "النخبة للتطوير والتدريب <hany81.computer@gmail.com>")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "hany81.computer@gmail.com")

mail = Mail(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "يجب تسجيل الدخول للوصول لهذه الصفحة."


# -----------------------------------------------------------------------------
# User model for Flask-Login
# -----------------------------------------------------------------------------
class User:
    def __init__(self, row):
        self.id = row["id"]
        self.name = row["name"]
        self.email = row["email"]
        self.phone = row["phone"] or ""
        self.role = row["role"]
        self.approved = row["approved"]
        self.cv_path = row["cv_path"]
        self.photo_path = row["photo_path"]
        self.id_card_path = row["id_card_path"]
        self.license_path = row["license_path"]
        self.certificate_path = row["certificate_path"]

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    @property
    def is_active(self):
        return True

    def get_id(self):
        return str(self.id)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@login_manager.user_loader
def load_user(user_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return User(dict(row))


def get_user_by_email(email):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            flash("غير مصرح لك بالوصول.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def trainer_required(f):
    """السماح فقط للمستخدمين المدربين المعتمدين بالوصول."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "trainer" or not current_user.approved:
            flash("غير مصرح لك بالوصول أو طلبك قيد المراجعة.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# -----------------------------------------------------------------------------
# CSRF & Audit (admin trainees)
# -----------------------------------------------------------------------------
def get_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def check_csrf(token):
    return token and session.get("csrf_token") == token


def audit_log_action(action, entity_type, entity_id=None, details=None):
    if not current_user.is_authenticated or current_user.role != "admin":
        return
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO audit_log (admin_id, action, entity_type, entity_id, details) VALUES (?, ?, ?, ?, ?)",
        (current_user.id, action, entity_type, entity_id, details),
    )
    conn.commit()
    conn.close()


def ensure_audit_tables():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id INTEGER,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# جدول القاعات (rooms) — يُستخدم من قبل Blueprint admin_rooms
# -----------------------------------------------------------------------------
def ensure_rooms_table():
    """إنشاء جدول rooms إذا لم يكن موجوداً: id, room_name, capacity, notes, is_active, created_at."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_name TEXT NOT NULL,
            capacity INTEGER NOT NULL DEFAULT 0,
            notes TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# Blueprint: admin_rooms — إدارة القاعات (جميع المسارات محمية بـ login + admin)
# -----------------------------------------------------------------------------
admin_rooms_bp = Blueprint("admin_rooms", __name__, url_prefix="/admin")


@admin_rooms_bp.route("/rooms")
@login_required
@admin_required
def admin_rooms_list():
    """عرض القاعات كـ JSON للاستخدام داخل لوحة التحكم (بدون صفحة جديدة)."""
    ensure_rooms_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, room_name, capacity, notes, is_active, created_at FROM rooms ORDER BY created_at DESC"
    )
    rows = cur.fetchall()
    conn.close()
    items = [
        {
            "id": r["id"],
            "room_name": r["room_name"] or "",
            "capacity": r["capacity"] or 0,
            "notes": r["notes"] or "",
            "is_active": bool(r["is_active"]) if r["is_active"] is not None else True,
            "created_at": (r["created_at"] or "")[:16] if r["created_at"] else "",
        }
        for r in rows
    ]
    return jsonify({"items": items})


@admin_rooms_bp.route("/rooms/add", methods=["POST"])
@login_required
@admin_required
def admin_rooms_add():
    """إضافة قاعة جديدة (يُستدعى عبر AJAX من نموذج داخل لوحة التحكم)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_rooms_table()
    room_name = (request.form.get("room_name") or "").strip()
    capacity = request.form.get("capacity", type=int)
    notes = (request.form.get("notes") or "").strip()
    is_active = request.form.get("is_active") in ("1", "true", "on")
    if not room_name:
        return jsonify({"ok": False, "error": "room_name_required", "message": "اسم القاعة مطلوب."}), 400
    if capacity is None or capacity < 0:
        capacity = 0
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO rooms (room_name, capacity, notes, is_active) VALUES (?, ?, ?, ?)",
        (room_name, capacity, notes, 1 if is_active else 0),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تمت إضافة القاعة بنجاح."})


@admin_rooms_bp.route("/rooms/edit/<int:room_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_rooms_edit(room_id):
    """GET: إرجاع بيانات القاعة لتعبئة نموذج التعديل. POST: حفظ التعديلات."""
    ensure_rooms_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, room_name, capacity, notes, is_active, created_at FROM rooms WHERE id = ?",
        (room_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "not_found", "message": "القاعة غير موجودة."}), 404
    if request.method == "GET":
        data = {
            "id": row["id"],
            "room_name": row["room_name"] or "",
            "capacity": row["capacity"] or 0,
            "notes": row["notes"] or "",
            "is_active": bool(row["is_active"]) if row["is_active"] is not None else True,
            "created_at": (row["created_at"] or "")[:16] if row["created_at"] else "",
        }
        conn.close()
        return jsonify(data)
    # POST: تحديث
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        conn.close()
        return jsonify({"ok": False, "error": "csrf"}), 403
    room_name = (request.form.get("room_name") or "").strip()
    capacity = request.form.get("capacity", type=int)
    notes = (request.form.get("notes") or "").strip()
    is_active = request.form.get("is_active") in ("1", "true", "on")
    if not room_name:
        conn.close()
        return jsonify({"ok": False, "error": "room_name_required", "message": "اسم القاعة مطلوب."}), 400
    if capacity is None or capacity < 0:
        capacity = 0
    cur.execute(
        "UPDATE rooms SET room_name = ?, capacity = ?, notes = ?, is_active = ? WHERE id = ?",
        (room_name, capacity, notes, 1 if is_active else 0, room_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تم تحديث القاعة بنجاح."})


@admin_rooms_bp.route("/rooms/delete/<int:room_id>", methods=["POST"])
@login_required
@admin_required
def admin_rooms_delete(room_id):
    """حذف القاعة (يُستدعى بعد تأكيد من الواجهة)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_rooms_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM rooms WHERE id = ?", (room_id,))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_found", "message": "القاعة غير موجودة."}), 404
    cur.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تم حذف القاعة بنجاح."})


# تسجيل Blueprint إدارة القاعات
app.register_blueprint(admin_rooms_bp)


# -----------------------------------------------------------------------------
# جدول الفئات (categories) — id, name, created_at, updated_at
# -----------------------------------------------------------------------------
def ensure_categories_table():
    """إنشاء جدول categories إذا لم يكن موجوداً."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT NULL
        )
    """)
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# جدول إعدادات الموقع (site_settings) — key, value
# -----------------------------------------------------------------------------
SITE_SETTINGS_KEYS = (
    "center_address",
    "center_phone",
    "center_email",
    "map_url",
    "youtube_url",
    "instagram_url",
    "whatsapp_url",
    "x_url",
    "telegram_url",
)


def ensure_site_settings_table():
    """إنشاء جدول site_settings إذا لم يكن موجوداً."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE IF NOT EXISTS site_settings (key TEXT PRIMARY KEY, value TEXT)"
    )
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# Blueprint: categories_admin — إدارة الفئات (عرض، إضافة، تعديل، حذف)
# -----------------------------------------------------------------------------
categories_admin_bp = Blueprint("categories_admin", __name__, url_prefix="/admin")


@categories_admin_bp.route("/categories")
@login_required
@admin_required
def admin_categories_list():
    """عرض الفئات كـ JSON للاستخدام داخل لوحة التحكم (بدون صفحة جديدة)."""
    ensure_categories_table()
    search = request.args.get("search", "").strip() or None
    conn = get_conn()
    cur = conn.cursor()
    if search:
        q = "%" + search + "%"
        cur.execute(
            "SELECT id, name, created_at, updated_at FROM categories WHERE name LIKE ? ORDER BY name",
            (q,),
        )
    else:
        cur.execute(
            "SELECT id, name, created_at, updated_at FROM categories ORDER BY name"
        )
    rows = cur.fetchall()
    conn.close()
    items = [
        {
            "id": r["id"],
            "name": r["name"] or "",
            "created_at": (r["created_at"] or "")[:16] if r["created_at"] else "",
            "updated_at": (r["updated_at"] or "")[:16] if r["updated_at"] else "",
        }
        for r in rows
    ]
    return jsonify({"items": items})


@categories_admin_bp.route("/categories/add", methods=["POST"])
@login_required
@admin_required
def admin_categories_add():
    """إضافة فئة جديدة — منع الأسماء المكررة."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf", "message": "طلب غير صالح."}), 403
    ensure_categories_table()
    name = (request.form.get("name") or "").strip()
    if not name:
        return jsonify({"ok": False, "error": "name_required", "message": "اسم الفئة مطلوب."}), 400
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM categories WHERE LOWER(TRIM(name)) = LOWER(?)", (name,))
    if cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "duplicate", "message": "اسم الفئة مكرر."}), 400
    cur.execute(
        "INSERT INTO categories (name) VALUES (?)",
        (name,),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تمت إضافة الفئة بنجاح."})


@categories_admin_bp.route("/categories/edit/<int:cat_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_categories_edit(cat_id):
    """GET: إرجاع بيانات الفئة. POST: حفظ التعديل مع منع التكرار."""
    ensure_categories_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name, created_at, updated_at FROM categories WHERE id = ?",
        (cat_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "not_found", "message": "الفئة غير موجودة."}), 404
    if request.method == "GET":
        data = {
            "id": row["id"],
            "name": row["name"] or "",
            "created_at": (row["created_at"] or "")[:16] if row["created_at"] else "",
            "updated_at": (row["updated_at"] or "")[:16] if row["updated_at"] else "",
        }
        conn.close()
        return jsonify(data)
    # POST: تحديث
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        conn.close()
        return jsonify({"ok": False, "error": "csrf", "message": "طلب غير صالح."}), 403
    name = (request.form.get("name") or "").strip()
    if not name:
        conn.close()
        return jsonify({"ok": False, "error": "name_required", "message": "اسم الفئة مطلوب."}), 400
    cur.execute(
        "SELECT id FROM categories WHERE LOWER(TRIM(name)) = LOWER(?) AND id != ?",
        (name, cat_id),
    )
    if cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "duplicate", "message": "اسم الفئة مكرر."}), 400
    cur.execute(
        "UPDATE categories SET name = ?, updated_at = ? WHERE id = ?",
        (name, datetime.utcnow().isoformat(), cat_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تم تحديث الفئة بنجاح."})


@categories_admin_bp.route("/categories/delete/<int:cat_id>", methods=["POST"])
@login_required
@admin_required
def admin_categories_delete(cat_id):
    """حذف الفئة بعد تأكيد من الواجهة."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf", "message": "طلب غير صالح."}), 403
    ensure_categories_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM categories WHERE id = ?", (cat_id,))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_found", "message": "الفئة غير موجودة."}), 404
    cur.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تم حذف الفئة بنجاح."})


app.register_blueprint(categories_admin_bp)


# -----------------------------------------------------------------------------
# Admin API Blueprint — إحصائيات لوحة الإدارة (JSON)
# -----------------------------------------------------------------------------
# JSON Format Specification:
#   GET /admin/api/kpis          -> { ok, data: { total_trainees, total_trainers, active_courses, monthly_revenue, pending_payments } }
#   GET /admin/api/revenue       -> { ok, data: [ { month "YYYY-MM", total } ] }  (last 12 months, payments status=confirmed)
#   GET /admin/api/enrollments   -> { ok, data: [ { period, count } ] }  (?group_by=month|day)
#   GET /admin/api/top-courses   -> { ok, data: [ { course_id, title, enrolled_count, rating_avg, progress_avg } ] }  (?limit=10)
#   GET /admin/api/recent-activity -> { ok, data: { last_enrollment, last_payment, last_course } }
# All endpoints require login + admin_required.
# -----------------------------------------------------------------------------
admin_api_bp = Blueprint("admin_api", __name__, url_prefix="/admin/api")


@admin_api_bp.route("/kpis")
@login_required
@admin_required
def admin_api_kpis():
    """مؤشرات الأداء: إجمالي المتدربين، المدربين، الدورات النشطة، الإيرادات الشهرية، الدفعات المعلقة."""
    ensure_enrollments_table()
    ensure_courses_schema()
    ensure_payments_table()
    today = datetime.utcnow().strftime("%Y-%m-%d")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'trainee'")
    total_trainees = cur.fetchone()["n"] or 0
    cur.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'trainer'")
    total_trainers = cur.fetchone()["n"] or 0
    cur.execute(
        "SELECT COUNT(*) AS n FROM courses WHERE status = 'approved' AND (end_date IS NULL OR end_date >= ?)",
        (today,),
    )
    active_courses = cur.fetchone()["n"] or 0
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM payments WHERE status = 'confirmed' AND created_at >= ?",
        (month_start,),
    )
    monthly_revenue = float(cur.fetchone()["total"] or 0)
    cur.execute(
        "SELECT COUNT(*) AS n FROM payments WHERE status = 'pending_manual'"
    )
    pending_payments = cur.fetchone()["n"] or 0
    conn.close()
    return jsonify({
        "ok": True,
        "data": {
            "total_trainees": total_trainees,
            "total_trainers": total_trainers,
            "active_courses": active_courses,
            "monthly_revenue": round(monthly_revenue, 2),
            "pending_payments": pending_payments,
        },
    })


@admin_api_bp.route("/revenue")
@login_required
@admin_required
def admin_api_revenue():
    """الإيرادات مجمعة شهرياً لآخر 12 شهرًا (payments status=confirmed)."""
    ensure_payments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT strftime('%Y-%m', created_at) AS month_key,
               COALESCE(SUM(amount), 0) AS total
        FROM payments
        WHERE status = 'confirmed'
          AND created_at >= datetime('now', '-12 months')
        GROUP BY strftime('%Y-%m', created_at)
        ORDER BY month_key
    """)
    rows = cur.fetchall()
    conn.close()
    data = [{"month": r["month_key"], "total": round(float(r["total"] or 0), 2)} for r in rows]
    return jsonify({"ok": True, "data": data})


@admin_api_bp.route("/enrollments")
@login_required
@admin_required
def admin_api_enrollments():
    """اتجاه الاشتراكات: عدد التسجيلات شهرياً (أو يومي حسب query param)."""
    ensure_enrollments_table()
    group_by = request.args.get("group_by", "month")
    conn = get_conn()
    cur = conn.cursor()
    if group_by == "day":
        cur.execute("""
            SELECT date(created_at) AS period_key, COUNT(*) AS count
            FROM enrollments
            WHERE created_at >= date('now', '-90 days')
              AND COALESCE(booking_status, 'pending') != 'cancelled'
            GROUP BY date(created_at)
            ORDER BY period_key
        """)
    else:
        cur.execute("""
            SELECT strftime('%Y-%m', created_at) AS period_key, COUNT(*) AS count
            FROM enrollments
            WHERE created_at >= datetime('now', '-12 months')
              AND COALESCE(booking_status, 'pending') != 'cancelled'
            GROUP BY strftime('%Y-%m', created_at)
            ORDER BY period_key
        """)
    rows = cur.fetchall()
    conn.close()
    data = [{"period": r["period_key"], "count": r["count"]} for r in rows]
    return jsonify({"ok": True, "data": data})


@admin_api_bp.route("/top-courses")
@login_required
@admin_required
def admin_api_top_courses():
    """أفضل الدورات: عنوان، عدد المشتركين، متوسط التقييم، متوسط التقدم %."""
    ensure_courses_schema()
    ensure_enrollments_table()
    ensure_ratings_table()
    limit = min(int(request.args.get("limit", 10)), 50)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, c.title,
               (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id AND COALESCE(e.booking_status, 'pending') != 'cancelled') AS enrolled_count,
               (SELECT AVG(average) FROM ratings r WHERE r.course_id = c.id) AS rating_avg,
               (SELECT AVG(progress_percent) FROM enrollments e WHERE e.course_id = c.id AND COALESCE(e.booking_status, 'pending') != 'cancelled') AS progress_avg
        FROM courses c
        WHERE c.status = 'approved'
        ORDER BY enrolled_count DESC
        LIMIT ?
    """, (limit,))
    rows = cur.fetchall()
    conn.close()
    data = []
    for r in rows:
        data.append({
            "course_id": r["id"],
            "title": r["title"],
            "enrolled_count": r["enrolled_count"] or 0,
            "rating_avg": round(float(r["rating_avg"] or 0), 2),
            "progress_avg": round(float(r["progress_avg"] or 0), 1),
        })
    return jsonify({"ok": True, "data": data})


@admin_api_bp.route("/recent-activity")
@login_required
@admin_required
def admin_api_recent_activity():
    """النشاط الأخير: آخر تسجيل، آخر دفع، آخر دورة منشأة."""
    ensure_enrollments_table()
    ensure_payments_table()
    ensure_courses_schema()
    conn = get_conn()
    cur = conn.cursor()
    last_enrollment = None
    cur.execute("""
        SELECT e.id, e.created_at, u.name AS trainee_name, u.email AS trainee_email, c.title AS course_title
        FROM enrollments e
        JOIN users u ON u.id = e.trainee_id
        JOIN courses c ON c.id = e.course_id
        WHERE COALESCE(e.booking_status, 'pending') != 'cancelled'
        ORDER BY e.created_at DESC LIMIT 1
    """)
    row = cur.fetchone()
    if row:
        last_enrollment = {
            "type": "enrollment",
            "id": row["id"],
            "created_at": (row["created_at"] or "")[:19] if row["created_at"] else None,
            "trainee_name": row["trainee_name"],
            "trainee_email": row["trainee_email"],
            "course_title": row["course_title"],
        }
    last_payment = None
    cur.execute("""
        SELECT id, amount, currency, status, created_at
        FROM payments
        ORDER BY created_at DESC LIMIT 1
    """)
    row = cur.fetchone()
    if row:
        last_payment = {
            "type": "payment",
            "id": row["id"],
            "amount": float(row["amount"] or 0),
            "currency": row["currency"] or "KWD",
            "status": row["status"],
            "created_at": (row["created_at"] or "")[:19] if row["created_at"] else None,
        }
    last_course = None
    cur.execute("""
        SELECT c.id, c.title, c.status, c.created_at, u.name AS trainer_name
        FROM courses c
        LEFT JOIN users u ON u.id = c.trainer_id
        ORDER BY c.created_at DESC LIMIT 1
    """)
    row = cur.fetchone()
    if row:
        last_course = {
            "type": "course",
            "id": row["id"],
            "title": row["title"],
            "status": row["status"],
            "trainer_name": row["trainer_name"],
            "created_at": (row["created_at"] or "")[:19] if row["created_at"] else None,
        }
    conn.close()
    return jsonify({
        "ok": True,
        "data": {
            "last_enrollment": last_enrollment,
            "last_payment": last_payment,
            "last_course": last_course,
        },
    })


# -----------------------------------------------------------------------------
# Reports API: تسجيلات + إيرادات + تصدير (admin only, prepared statements)
# -----------------------------------------------------------------------------
@admin_api_bp.route("/reports/enrollments")
@login_required
@admin_required
def admin_api_reports_enrollments():
    """قائمة التسجيلات مع فلاتر: دورة، مدرب، حالة الدفع، تاريخ من/إلى، pagination."""
    ensure_enrollments_table()
    ensure_payments_table()
    ensure_courses_schema()
    course_id = request.args.get("course", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    trainer_id = request.args.get("trainer", "").strip() or None
    if trainer_id is not None:
        try:
            trainer_id = int(trainer_id)
        except ValueError:
            trainer_id = None
    status = request.args.get("status", "").strip() or None
    booking_status_filter = request.args.get("booking_status", "").strip() or None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    search = request.args.get("search", "").strip() or None
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(max(request.args.get("per_page", 10, type=int), 1), 100)

    conn = get_conn()
    cur = conn.cursor()
    where_parts = ["1=1"]
    params = []
    if course_id is not None:
        where_parts.append("e.course_id = ?")
        params.append(course_id)
    if trainer_id is not None:
        where_parts.append("c.trainer_id = ?")
        params.append(trainer_id)
    if status:
        where_parts.append("(COALESCE(p.status, e.payment_status) = ?)")
        params.append(status)
    if booking_status_filter and booking_status_filter in ("pending", "confirmed", "cancelled"):
        where_parts.append("COALESCE(e.booking_status, 'pending') = ?")
        params.append(booking_status_filter)
    if date_from:
        where_parts.append("date(e.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(e.created_at) <= ?")
        params.append(date_to)
    if search:
        where_parts.append("(u.name LIKE ? OR c.title LIKE ?)")
        params.extend(["%" + search + "%", "%" + search + "%"])
    where_sql = " AND ".join(where_parts)

    cur.execute(
        "SELECT COUNT(*) AS cnt FROM enrollments e "
        "LEFT JOIN courses c ON c.id = e.course_id "
        "LEFT JOIN payments p ON p.enrollment_id = e.id "
        "WHERE " + where_sql,
        params,
    )
    total_count = cur.fetchone()["cnt"] or 0
    offset = (page - 1) * per_page
    cur.execute(
        "SELECT e.id, e.trainee_id AS user_id, u.name AS user_name, e.course_id, c.title AS course_title, "
        "e.created_at AS enrolled_at, COALESCE(p.status, e.payment_status) AS payment_status, "
        "COALESCE(e.booking_status, 'pending') AS booking_status, "
        "p.amount AS payment_amount, c.trainer_id, t.name AS trainer_name "
        "FROM enrollments e "
        "LEFT JOIN users u ON u.id = e.trainee_id "
        "LEFT JOIN courses c ON c.id = e.course_id "
        "LEFT JOIN users t ON t.id = c.trainer_id "
        "LEFT JOIN payments p ON p.enrollment_id = e.id "
        "WHERE " + where_sql + " ORDER BY e.created_at DESC LIMIT ? OFFSET ?",
        params + [per_page, offset],
    )
    rows = cur.fetchall()
    conn.close()
    rows_data = []
    for r in rows:
        rows_data.append({
            "id": r["id"],
            "user_id": r["user_id"],
            "user_name": r["user_name"] or "",
            "course_id": r["course_id"],
            "course_title": r["course_title"] or "",
            "enrolled_at": (r["enrolled_at"] or "")[:19] if r["enrolled_at"] else None,
            "payment_status": r["payment_status"] or "",
            "booking_status": r["booking_status"] or "pending",
            "payment_amount": round(float(r["payment_amount"] or 0), 2) if r["payment_amount"] is not None else None,
            "trainer_id": r["trainer_id"],
            "trainer_name": r["trainer_name"] or "",
        })
    return jsonify({
        "ok": True,
        "rows": rows_data,
        "total_count": total_count,
        "page": page,
        "per_page": per_page,
    })


@admin_api_bp.route("/reports/revenue")
@login_required
@admin_required
def admin_api_reports_revenue():
    """إيرادات حسب الفترة و group_by (month|course). مع ملخص: إجمالي، متوسط، دفعات معلقة."""
    ensure_payments_table()
    ensure_courses_schema()
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    group_by = request.args.get("group_by", "month")
    if group_by not in ("month", "course"):
        group_by = "month"

    conn = get_conn()
    cur = conn.cursor()
    where_parts = ["status = 'confirmed'"]
    params = []
    if date_from:
        where_parts.append("date(created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(created_at) <= ?")
        params.append(date_to)
    where_sql = " AND ".join(where_parts)

    if group_by == "month":
        cur.execute(
            "SELECT strftime('%Y-%m', created_at) AS ym, COALESCE(SUM(amount), 0) AS total "
            "FROM payments WHERE " + where_sql + " GROUP BY strftime('%Y-%m', created_at) ORDER BY ym ASC",
            params,
        )
        rows = cur.fetchall()
        labels = [r["ym"] for r in rows]
        values = [round(float(r["total"] or 0), 2) for r in rows]
    else:
        where_course = "p.status = 'confirmed'"
        if date_from:
            where_course += " AND date(p.created_at) >= ?"
        if date_to:
            where_course += " AND date(p.created_at) <= ?"
        cur.execute(
            "SELECT c.id AS course_id, c.title AS course_title, COALESCE(SUM(p.amount), 0) AS total "
            "FROM payments p "
            "LEFT JOIN enrollments e ON e.id = p.enrollment_id "
            "LEFT JOIN courses c ON c.id = e.course_id "
            "WHERE " + where_course + " GROUP BY c.id, c.title ORDER BY total DESC",
            params,
        )
        rows = cur.fetchall()
        labels = [r["course_title"] or ("دورة #%s" % r["course_id"]) for r in rows]
        values = [round(float(r["total"] or 0), 2) for r in rows]

    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM payments WHERE " + where_sql,
        params,
    )
    total_revenue = round(float(cur.fetchone()["total"] or 0), 2)
    cur.execute(
        "SELECT COUNT(*) AS cnt, COALESCE(AVG(amount), 0) AS avg_amount FROM payments WHERE " + where_sql,
        params,
    )
    row = cur.fetchone()
    payments_count = row["cnt"] or 0
    avg_payment = round(float(row["avg_amount"] or 0), 2) if payments_count else 0
    cur.execute("SELECT COUNT(*) AS cnt FROM payments WHERE status = 'pending_manual'")
    pending_count = cur.fetchone()["cnt"] or 0
    conn.close()

    return jsonify({
        "ok": True,
        "labels": labels,
        "values": values,
        "summary": {
            "total_revenue": total_revenue,
            "avg_payment": avg_payment,
            "payments_count": payments_count,
            "pending_count": pending_count,
        },
    })


@admin_api_bp.route("/reports/enrollments/export")
@login_required
@admin_required
def admin_api_reports_enrollments_export():
    """تصدير التسجيلات كـ CSV أو Excel حسب فلتر التقرير."""
    ensure_enrollments_table()
    ensure_payments_table()
    ensure_courses_schema()
    course_id = request.args.get("course", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    trainer_id = request.args.get("trainer", "").strip() or None
    if trainer_id is not None:
        try:
            trainer_id = int(trainer_id)
        except ValueError:
            trainer_id = None
    status = request.args.get("status", "").strip() or None
    booking_status_filter = request.args.get("booking_status", "").strip() or None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    search = request.args.get("search", "").strip() or None
    fmt = request.args.get("format", "csv").strip().lower()
    if fmt not in ("csv", "xlsx"):
        fmt = "csv"

    where_parts = ["1=1"]
    params = []
    if course_id is not None:
        where_parts.append("e.course_id = ?")
        params.append(course_id)
    if trainer_id is not None:
        where_parts.append("c.trainer_id = ?")
        params.append(trainer_id)
    if status:
        where_parts.append("(COALESCE(p.status, e.payment_status) = ?)")
        params.append(status)
    if booking_status_filter and booking_status_filter in ("pending", "confirmed", "cancelled"):
        where_parts.append("COALESCE(e.booking_status, 'pending') = ?")
        params.append(booking_status_filter)
    if date_from:
        where_parts.append("date(e.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(e.created_at) <= ?")
        params.append(date_to)
    if search:
        where_parts.append("(u.name LIKE ? OR c.title LIKE ?)")
        params.extend(["%" + search + "%", "%" + search + "%"])
    where_sql = " AND ".join(where_parts)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT e.id, u.name AS user_name, u.email, c.title AS course_title, t.name AS trainer_name, "
        "e.created_at AS enrolled_at, COALESCE(p.status, e.payment_status) AS payment_status, "
        "COALESCE(e.booking_status, 'pending') AS booking_status, "
        "COALESCE(p.amount, 0) AS payment_amount "
        "FROM enrollments e "
        "LEFT JOIN users u ON u.id = e.trainee_id "
        "LEFT JOIN courses c ON c.id = e.course_id "
        "LEFT JOIN users t ON t.id = c.trainer_id "
        "LEFT JOIN payments p ON p.enrollment_id = e.id "
        "WHERE " + where_sql + " ORDER BY e.created_at DESC",
        params,
    )
    rows = cur.fetchall()
    conn.close()

    if fmt == "csv":
        import csv
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["#", "المتدرب", "البريد", "الدورة", "المدرب", "تاريخ التسجيل", "حالة الحجز", "حالة الدفع", "المبلغ"])
        for r in rows:
            writer.writerow([
                r["id"],
                r["user_name"] or "",
                r["email"] or "",
                r["course_title"] or "",
                r["trainer_name"] or "",
                (r["enrolled_at"] or "")[:10],
                r["booking_status"] or "pending",
                r["payment_status"] or "",
                r["payment_amount"] or 0,
            ])
        buf.seek(0)
        output = io.BytesIO(buf.getvalue().encode("utf-8-sig"))
        return Response(
            output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=enrollments_report.csv"},
        )
    else:
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "التسجيلات"
        headers = ["#", "المتدرب", "البريد", "الدورة", "المدرب", "تاريخ التسجيل", "حالة الحجز", "حالة الدفع", "المبلغ"]
        for col, h in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=h)
        for row_idx, r in enumerate(rows, 2):
            ws.cell(row=row_idx, column=1, value=r["id"])
            ws.cell(row=row_idx, column=2, value=r["user_name"] or "")
            ws.cell(row=row_idx, column=3, value=r["email"] or "")
            ws.cell(row=row_idx, column=4, value=r["course_title"] or "")
            ws.cell(row=row_idx, column=5, value=r["trainer_name"] or "")
            ws.cell(row=row_idx, column=6, value=(r["enrolled_at"] or "")[:10])
            ws.cell(row=row_idx, column=7, value=r["booking_status"] or "pending")
            ws.cell(row=row_idx, column=8, value=r["payment_status"] or "")
            ws.cell(row=row_idx, column=9, value=float(r["payment_amount"] or 0))
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return Response(
            buf.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=enrollments_report.xlsx"},
        )


@admin_api_bp.route("/payments-follow-up/courses")
@login_required
@admin_required
def admin_api_payments_follow_up_courses():
    """قائمة دورات معتمدة لاستخدامها في فلتر متابعة المدفوعات."""
    ensure_courses_schema()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, title FROM courses WHERE status = 'approved' ORDER BY title")
    rows = cur.fetchall()
    conn.close()
    return jsonify({"ok": True, "courses": [{"id": r["id"], "title": r["title"] or ""} for r in rows]})


@admin_api_bp.route("/payments-follow-up")
@login_required
@admin_required
def admin_api_payments_follow_up():
    """قائمة اشتراكات لمتابعة المدفوعات: فلاتر دورة، حالة الدفع، تاريخ. استبعاد الملغى."""
    ensure_enrollments_table()
    ensure_payments_table()
    ensure_courses_schema()
    course_id = request.args.get("course", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    payment_status_filter = request.args.get("payment_status", "").strip() or None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(max(request.args.get("per_page", 15, type=int), 1), 100)

    where_parts = ["COALESCE(e.booking_status, 'pending') != 'cancelled'"]
    params = []
    if course_id is not None:
        where_parts.append("e.course_id = ?")
        params.append(course_id)
    if payment_status_filter:
        if payment_status_filter == "مجاني":
            where_parts.append("(COALESCE(e.payment_status, '') = 'مجاني' OR (e.course_price = 0 OR e.course_price IS NULL))")
        elif payment_status_filter != "partial":
            where_parts.append("(COALESCE(p.status, e.payment_status) = ?)")
            params.append(payment_status_filter)
    if date_from:
        where_parts.append("date(e.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(e.created_at) <= ?")
        params.append(date_to)
    where_sql = " AND ".join(where_parts)
    having_sql = ""
    if payment_status_filter == "partial":
        having_sql = " HAVING COALESCE(e.course_price, 0) > 0 AND COALESCE(SUM(p.amount), 0) > 0 AND COALESCE(SUM(p.amount), 0) < e.course_price"

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM ("
        "SELECT e.id FROM enrollments e "
        "JOIN users u ON u.id = e.trainee_id "
        "JOIN courses c ON c.id = e.course_id "
        "LEFT JOIN payments p ON p.enrollment_id = e.id "
        "WHERE " + where_sql + " GROUP BY e.id" + having_sql + ""
        ") AS sub",
        params,
    )
    total_count = cur.fetchone()["cnt"] or 0
    offset = (page - 1) * per_page
    payment_status_case = (
        "CASE "
        "WHEN COALESCE(e.course_price, 0) > 0 AND COALESCE(SUM(p.amount), 0) > 0 AND COALESCE(SUM(p.amount), 0) < e.course_price THEN 'partial' "
        "WHEN SUM(CASE WHEN p.status = 'confirmed' THEN 1 ELSE 0 END) > 0 THEN 'confirmed' "
        "ELSE COALESCE(MAX(p.status), e.payment_status) END AS payment_status"
    )
    cur.execute(
        "SELECT e.id, u.name AS trainee_name, u.phone AS trainee_phone, u.email AS trainee_email, "
        "c.title AS course_title, e.course_price, "
        + payment_status_case + ", "
        "e.created_at AS enrolled_at, COALESCE(SUM(p.amount), 0) AS payment_amount "
        "FROM enrollments e "
        "JOIN users u ON u.id = e.trainee_id "
        "JOIN courses c ON c.id = e.course_id "
        "LEFT JOIN payments p ON p.enrollment_id = e.id "
        "WHERE " + where_sql + " GROUP BY e.id" + having_sql + " ORDER BY u.name ASC, e.created_at DESC LIMIT ? OFFSET ?",
        params + [per_page, offset],
    )
    rows = cur.fetchall()
    conn.close()
    rows_data = []
    for r in rows:
        rows_data.append({
            "id": r["id"],
            "trainee_name": r["trainee_name"] or "",
            "trainee_phone": r["trainee_phone"] or "",
            "trainee_email": r["trainee_email"] or "",
            "course_title": r["course_title"] or "",
            "course_price": round(float(r["course_price"] or 0), 2),
            "payment_status": r["payment_status"] or "",
            "enrolled_at": (r["enrolled_at"] or "")[:19] if r["enrolled_at"] else None,
            "payment_amount": round(float(r["payment_amount"] or 0), 2) if r["payment_amount"] is not None else None,
        })
    return jsonify({
        "ok": True,
        "rows": rows_data,
        "total_count": total_count,
        "page": page,
        "per_page": per_page,
    })


@admin_api_bp.route("/payments-follow-up/export")
@login_required
@admin_required
def admin_api_payments_follow_up_export():
    """تصدير تقرير متابعة المدفوعات كـ CSV أو Excel."""
    ensure_enrollments_table()
    ensure_payments_table()
    ensure_courses_schema()
    course_id = request.args.get("course", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    payment_status_filter = request.args.get("payment_status", "").strip() or None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    fmt = request.args.get("format", "csv").strip().lower()
    if fmt not in ("csv", "xlsx"):
        fmt = "csv"

    where_parts = ["COALESCE(e.booking_status, 'pending') != 'cancelled'"]
    params = []
    if course_id is not None:
        where_parts.append("e.course_id = ?")
        params.append(course_id)
    if payment_status_filter:
        if payment_status_filter == "مجاني":
            where_parts.append("(COALESCE(e.payment_status, '') = 'مجاني' OR (e.course_price = 0 OR e.course_price IS NULL))")
        elif payment_status_filter != "partial":
            where_parts.append("(COALESCE(p.status, e.payment_status) = ?)")
            params.append(payment_status_filter)
    if date_from:
        where_parts.append("date(e.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(e.created_at) <= ?")
        params.append(date_to)
    where_sql = " AND ".join(where_parts)
    having_sql = ""
    if payment_status_filter == "partial":
        having_sql = " HAVING COALESCE(e.course_price, 0) > 0 AND COALESCE(SUM(p.amount), 0) > 0 AND COALESCE(SUM(p.amount), 0) < e.course_price"

    conn = get_conn()
    cur = conn.cursor()
    payment_status_case_export = (
        "CASE "
        "WHEN COALESCE(e.course_price, 0) > 0 AND COALESCE(SUM(p.amount), 0) > 0 AND COALESCE(SUM(p.amount), 0) < e.course_price THEN 'partial' "
        "WHEN SUM(CASE WHEN p.status = 'confirmed' THEN 1 ELSE 0 END) > 0 THEN 'confirmed' "
        "ELSE COALESCE(MAX(p.status), e.payment_status) END AS payment_status"
    )
    cur.execute(
        "SELECT e.id, u.name AS trainee_name, u.phone AS trainee_phone, u.email AS trainee_email, "
        "c.title AS course_title, e.course_price, "
        + payment_status_case_export + ", "
        "e.created_at AS enrolled_at, COALESCE(SUM(p.amount), 0) AS payment_amount "
        "FROM enrollments e "
        "JOIN users u ON u.id = e.trainee_id "
        "JOIN courses c ON c.id = e.course_id "
        "LEFT JOIN payments p ON p.enrollment_id = e.id "
        "WHERE " + where_sql + " GROUP BY e.id" + having_sql + " ORDER BY u.name ASC, e.created_at DESC",
        params,
    )
    rows = cur.fetchall()
    conn.close()

    if fmt == "csv":
        import csv
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["#", "المتدرب", "الهاتف", "البريد", "الدورة", "سعر الدورة", "حالة الدفع", "تاريخ التسجيل", "المبلغ"])
        for r in rows:
            writer.writerow([
                r["id"],
                r["trainee_name"] or "",
                r["trainee_phone"] or "",
                r["trainee_email"] or "",
                r["course_title"] or "",
                float(r["course_price"] or 0),
                r["payment_status"] or "",
                (r["enrolled_at"] or "")[:10] if r["enrolled_at"] else "",
                float(r["payment_amount"] or 0),
            ])
        buf.seek(0)
        output = io.BytesIO(buf.getvalue().encode("utf-8-sig"))
        return Response(
            output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=payments_follow_up.csv"},
        )
    else:
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "متابعة المدفوعات"
        headers = ["#", "المتدرب", "الهاتف", "البريد", "الدورة", "سعر الدورة", "حالة الدفع", "تاريخ التسجيل", "المبلغ"]
        for col, h in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=h)
        for row_idx, r in enumerate(rows, 2):
            ws.cell(row=row_idx, column=1, value=r["id"])
            ws.cell(row=row_idx, column=2, value=r["trainee_name"] or "")
            ws.cell(row=row_idx, column=3, value=r["trainee_phone"] or "")
            ws.cell(row=row_idx, column=4, value=r["trainee_email"] or "")
            ws.cell(row=row_idx, column=5, value=r["course_title"] or "")
            ws.cell(row=row_idx, column=6, value=float(r["course_price"] or 0))
            ws.cell(row=row_idx, column=7, value=r["payment_status"] or "")
            ws.cell(row=row_idx, column=8, value=(r["enrolled_at"] or "")[:10] if r["enrolled_at"] else "")
            ws.cell(row=row_idx, column=9, value=float(r["payment_amount"] or 0))
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return Response(
            buf.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=payments_follow_up.xlsx"},
        )


@admin_api_bp.route("/payments", methods=["POST"])
@login_required
@admin_required
def admin_api_payments_create():
    """تسجيل دفعة جديدة لاشتراك: enrollment_id, amount, status (اختياري), payment_date (اختياري)."""
    if not check_csrf(request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    data = request.get_json(silent=True) or {}
    try:
        enrollment_id = int(data.get("enrollment_id", 0))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "invalid_enrollment_id"}), 400
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "invalid_amount"}), 400
    status = (data.get("status") or "confirmed").strip()
    if status not in ("confirmed", "pending_manual"):
        status = "confirmed"
    payment_date = (data.get("payment_date") or "").strip()
    if amount <= 0:
        return jsonify({"ok": False, "error": "amount_must_be_positive"}), 400
    ensure_enrollments_table()
    ensure_payments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, COALESCE(course_price, 0) AS course_price FROM enrollments WHERE id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
        (enrollment_id,),
    )
    row = cur.fetchone()
    if row is None:
        conn.close()
        return jsonify({"ok": False, "error": "enrollment_not_found_or_cancelled"}), 400
    course_price = float(row[1])
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE enrollment_id = ?",
        (enrollment_id,),
    )
    paid_so_far = float(cur.fetchone()[0])
    remaining = course_price - paid_so_far
    if amount > remaining:
        conn.close()
        return jsonify({"ok": False, "error": "amount_exceeds_remaining", "remaining": remaining}), 400
    if payment_date:
        try:
            dt = datetime.strptime(payment_date, "%Y-%m-%d")
            created_at = dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            created_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    else:
        created_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "INSERT INTO payments (enrollment_id, amount, currency, status, created_at) VALUES (?, ?, 'KWD', ?, ?)",
        (enrollment_id, amount, status, created_at),
    )
    payment_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "payment_id": payment_id, "amount": amount, "status": status})


# -----------------------------------------------------------------------------
# Reports: أداء الدورات + التقييمات + تعليقات (moderation)
# -----------------------------------------------------------------------------
@admin_api_bp.route("/courses/performance")
@login_required
@admin_required
def admin_api_courses_performance():
    """أعلى الدورات: enroll_count, completion_rate, avg_rating, revenue مع فلاتر."""
    ensure_courses_schema()
    ensure_enrollments_table()
    ensure_ratings_table()
    ensure_payments_table()
    category_id = request.args.get("category", "").strip() or None
    if category_id is not None:
        try:
            category_id = int(category_id)
        except ValueError:
            category_id = None
    trainer_id = request.args.get("trainer", "").strip() or None
    if trainer_id is not None:
        try:
            trainer_id = int(trainer_id)
        except ValueError:
            trainer_id = None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    status = request.args.get("status", "").strip() or None
    min_enrolled = request.args.get("min_enrolled", "").strip() or None
    if min_enrolled is not None:
        try:
            min_enrolled = int(min_enrolled)
        except ValueError:
            min_enrolled = None
    limit = min(max(request.args.get("limit", 50, type=int), 1), 100)

    conn = get_conn()
    cur = conn.cursor()
    where_parts = ["1=1"]
    params = []
    if category_id is not None:
        where_parts.append("c.category_id = ?")
        params.append(category_id)
    if trainer_id is not None:
        where_parts.append("c.trainer_id = ?")
        params.append(trainer_id)
    if date_from:
        where_parts.append("date(c.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(c.created_at) <= ?")
        params.append(date_to)
    if status:
        where_parts.append("c.status = ?")
        params.append(status)
    where_sql = " AND ".join(where_parts)
    having_sql = ""
    having_params = []
    if min_enrolled is not None:
        having_sql = " HAVING COUNT(e.trainee_id) >= ?"
        having_params = [min_enrolled]

    cur.execute(
        "SELECT c.id, c.title, c.trainer_id, t.name AS trainer_name, cat.name AS category_name, "
        "COUNT(e.trainee_id) AS enroll_count, "
        "AVG(e.progress_percent) AS avg_progress "
        "FROM courses c "
        "LEFT JOIN enrollments e ON e.course_id = c.id AND COALESCE(e.booking_status, 'pending') != 'cancelled' "
        "LEFT JOIN users t ON t.id = c.trainer_id "
        "LEFT JOIN categories cat ON cat.id = c.category_id "
        "WHERE " + where_sql + " GROUP BY c.id" + having_sql + " ORDER BY enroll_count DESC LIMIT ?",
        params + having_params + [limit],
    )
    rows = cur.fetchall()
    out = []
    for r in rows:
        cid = r["id"]
        enroll_count = r["enroll_count"] or 0
        avg_progress = round(float(r["avg_progress"] or 0), 1)
        cur.execute("SELECT AVG(average) AS avg_rating FROM ratings WHERE course_id = ?", (cid,))
        avg_rating_row = cur.fetchone()
        avg_rating = round(float(avg_rating_row["avg_rating"] or 0), 2) if avg_rating_row else 0
        cur.execute(
            "SELECT COALESCE(SUM(p.amount), 0) AS rev FROM payments p "
            "JOIN enrollments e ON e.id = p.enrollment_id WHERE e.course_id = ? AND p.status = 'confirmed'",
            (cid,),
        )
        revenue = round(float(cur.fetchone()["rev"] or 0), 2)
        out.append({
            "course_id": cid,
            "title": r["title"],
            "trainer_id": r["trainer_id"],
            "trainer_name": r["trainer_name"] or "",
            "category_name": r["category_name"] or "",
            "enroll_count": enroll_count,
            "completion_rate": avg_progress,
            "avg_rating": avg_rating,
            "revenue": revenue,
        })
    conn.close()
    return jsonify({"ok": True, "data": out})


@admin_api_bp.route("/courses/ratings")
@login_required
@admin_required
def admin_api_courses_ratings():
    """متوسط البنود الستة للتقييم (لدورة أو لمجموعة دورات حسب الفلاتر)."""
    ensure_ratings_table()
    ensure_courses_schema()
    course_id = request.args.get("course_id", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    category_id = request.args.get("category", "").strip() or None
    if category_id is not None:
        try:
            category_id = int(category_id)
        except ValueError:
            category_id = None
    trainer_id = request.args.get("trainer", "").strip() or None
    if trainer_id is not None:
        try:
            trainer_id = int(trainer_id)
        except ValueError:
            trainer_id = None

    conn = get_conn()
    cur = conn.cursor()
    if course_id is not None:
        where_sql = "r.course_id = ?"
        params = [course_id]
        if date_from:
            where_sql += " AND date(r.created_at) >= ?"
            params.append(date_from)
        if date_to:
            where_sql += " AND date(r.created_at) <= ?"
            params.append(date_to)
        cur.execute(
            "SELECT AVG(r.coverage) AS cov, AVG(r.content_quality) AS cont, "
            "AVG(r.instructor_effectiveness) AS instr, AVG(r.activities_practical) AS acts, "
            "AVG(r.resources) AS res, AVG(r.value_for_money) AS val "
            "FROM ratings r WHERE " + where_sql,
            params,
        )
    else:
        where_parts = ["1=1"]
        params = []
        if category_id is not None:
            where_parts.append("c.category_id = ?")
            params.append(category_id)
        if trainer_id is not None:
            where_parts.append("c.trainer_id = ?")
            params.append(trainer_id)
        if date_from:
            where_parts.append("date(r.created_at) >= ?")
            params.append(date_from)
        if date_to:
            where_parts.append("date(r.created_at) <= ?")
            params.append(date_to)
        where_sql = " AND ".join(where_parts)
        cur.execute(
            "SELECT AVG(r.coverage) AS cov, AVG(r.content_quality) AS cont, "
            "AVG(r.instructor_effectiveness) AS instr, AVG(r.activities_practical) AS acts, "
            "AVG(r.resources) AS res, AVG(r.value_for_money) AS val "
            "FROM ratings r JOIN courses c ON c.id = r.course_id WHERE " + where_sql,
            params,
        )
    row = cur.fetchone()
    conn.close()
    if not row or (row["cov"] is None and row["cont"] is None):
        return jsonify({
            "ok": True,
            "data": {
                "coverage": 0, "content_quality": 0, "instructor_effectiveness": 0,
                "activities_practical": 0, "resources": 0, "value_for_money": 0,
            },
        })
    return jsonify({
        "ok": True,
        "data": {
            "coverage": round(float(row["cov"] or 0), 2),
            "content_quality": round(float(row["cont"] or 0), 2),
            "instructor_effectiveness": round(float(row["instr"] or 0), 2),
            "activities_practical": round(float(row["acts"] or 0), 2),
            "resources": round(float(row["res"] or 0), 2),
            "value_for_money": round(float(row["val"] or 0), 2),
        },
    })


@admin_api_bp.route("/comments/recent")
@login_required
@admin_required
def admin_api_comments_recent():
    """تعليقات حديثة (للدورة أو الكل) مع إمكانية التصدير."""
    ensure_ratings_table()
    course_id = request.args.get("course_id", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    limit = min(max(request.args.get("limit", 50, type=int), 1), 100)

    conn = get_conn()
    cur = conn.cursor()
    where_parts = ["1=1"]
    params = []
    if course_id is not None:
        where_parts.append("r.course_id = ?")
        params.append(course_id)
    if date_from:
        where_parts.append("date(r.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(r.created_at) <= ?")
        params.append(date_to)
    where_sql = " AND ".join(where_parts)
    params.append(limit)
    cur.execute(
        "SELECT r.id, r.user_id, u.name AS user_name, r.comment, r.average, r.created_at, "
        "r.course_id, c.title AS course_title, COALESCE(r.moderation_status, 'pending') AS moderation_status "
        "FROM ratings r JOIN users u ON u.id = r.user_id JOIN courses c ON c.id = r.course_id "
        "WHERE " + where_sql + " AND r.comment IS NOT NULL AND r.comment != '' "
        "ORDER BY r.created_at DESC LIMIT ?",
        params,
    )
    rows = cur.fetchall()
    conn.close()
    data = [{
        "id": r["id"],
        "user_id": r["user_id"],
        "user_name": r["user_name"] or "",
        "comment": r["comment"] or "",
        "average": round(float(r["average"] or 0), 2),
        "created_at": (r["created_at"] or "")[:19] if r["created_at"] else None,
        "course_id": r["course_id"],
        "course_title": r["course_title"] or "",
        "moderation_status": r["moderation_status"] or "pending",
    } for r in rows]
    return jsonify({"ok": True, "data": data})


@admin_api_bp.route("/comments/moderate", methods=["POST"])
@login_required
@admin_required
def admin_api_comments_moderate():
    """وضع علامة على تعليق: action = approved | hidden | flagged."""
    ensure_ratings_table()
    if not request.is_json:
        return jsonify({"ok": False, "error": "Expect JSON"}), 400
    data = request.get_json() or {}
    comment_id = data.get("comment_id")
    action = (data.get("action") or "").strip().lower()
    if comment_id is None:
        return jsonify({"ok": False, "error": "comment_id required"}), 400
    try:
        comment_id = int(comment_id)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid comment_id"}), 400
    if action not in ("approved", "hidden", "flagged", "pending"):
        return jsonify({"ok": False, "error": "action must be approved, hidden, flagged, or pending"}), 400
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("ALTER TABLE ratings ADD COLUMN moderation_status TEXT DEFAULT 'pending'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    cur.execute("UPDATE ratings SET moderation_status = ? WHERE id = ?", (action, comment_id))
    conn.commit()
    updated = cur.rowcount
    conn.close()
    return jsonify({"ok": True, "updated": updated})


@admin_api_bp.route("/comments/export")
@login_required
@admin_required
def admin_api_comments_export():
    """تصدير التعليقات الحديثة كـ CSV."""
    ensure_ratings_table()
    course_id = request.args.get("course_id", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    limit = min(max(request.args.get("limit", 200, type=int), 1), 500)
    conn = get_conn()
    cur = conn.cursor()
    where_parts = ["r.comment IS NOT NULL AND r.comment != ''"]
    params = []
    if course_id is not None:
        where_parts.append("r.course_id = ?")
        params.append(course_id)
    if date_from:
        where_parts.append("date(r.created_at) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(r.created_at) <= ?")
        params.append(date_to)
    where_sql = " AND ".join(where_parts)
    params.append(limit)
    cur.execute(
        "SELECT r.id, u.name AS user_name, c.title AS course_title, r.comment, r.average, r.created_at, COALESCE(r.moderation_status, 'pending') AS moderation_status "
        "FROM ratings r JOIN users u ON u.id = r.user_id JOIN courses c ON c.id = r.course_id "
        "WHERE " + where_sql + " ORDER BY r.created_at DESC LIMIT ?",
        params,
    )
    rows = cur.fetchall()
    conn.close()
    buf = io.StringIO()
    import csv
    writer = csv.writer(buf)
    writer.writerow(["#", "المتدرب", "الدورة", "التعليق", "متوسط التقييم", "التاريخ", "حالة المراجعة"])
    for r in rows:
        writer.writerow([
            r["id"],
            r["user_name"] or "",
            r["course_title"] or "",
            r["comment"] or "",
            r["average"] or 0,
            (r["created_at"] or "")[:10],
            r["moderation_status"] or "pending",
        ])
    buf.seek(0)
    return Response(
        buf.getvalue().encode("utf-8-sig"),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=comments_report.csv"},
    )


# -----------------------------------------------------------------------------
# تقارير تشغيلية: استخدام القاعات، الحضور، النشاط الأخير
# -----------------------------------------------------------------------------
@admin_api_bp.route("/rooms/utilization")
@login_required
@admin_required
def admin_api_rooms_utilization():
    """إشغال القاعات خلال فترة + أحداث للتقويم (ساعات/أيام)."""
    ensure_rooms_table()
    ensure_course_sessions_table()
    room_id = request.args.get("room_id", "").strip() or None
    if room_id is not None:
        try:
            room_id = int(room_id)
        except ValueError:
            room_id = None
    course_id = request.args.get("course_id", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    date_from = request.args.get("from", "").strip() or "2000-01-01"
    date_to = request.args.get("to", "").strip() or "2100-12-31"

    conn = get_conn()
    cur = conn.cursor()
    params_room = [date_from, date_to]
    if room_id is not None:
        params_room.append(room_id)
    cur.execute(
        "SELECT r.id, r.room_name AS name, r.capacity, "
        "COUNT(cs.id) AS sessions_count, "
        "SUM(CASE WHEN COALESCE(cs.status,'scheduled') IN ('scheduled','confirmed') THEN 1 ELSE 0 END) AS confirmed_sessions "
        "FROM rooms r "
        "LEFT JOIN course_sessions cs ON cs.room_id = r.id AND date(cs.session_date) BETWEEN ? AND ? "
        "WHERE r.is_active = 1" + (" AND r.id = ?" if room_id is not None else "") + " "
        "GROUP BY r.id",
        params_room,
    )
    rows = cur.fetchall()
    utilization = [{"room_id": r["id"], "name": r["name"], "capacity": r["capacity"] or 0, "sessions_count": r["sessions_count"] or 0, "confirmed_sessions": r["confirmed_sessions"] or 0} for r in rows]
    params_ev = [date_from, date_to]
    if room_id is not None:
        params_ev.append(room_id)
    if course_id is not None:
        params_ev.append(course_id)
    cur.execute(
        "SELECT cs.id, cs.course_id, c.title AS course_title, cs.session_date, cs.start_time, cs.end_time, cs.room_id, r.room_name "
        "FROM course_sessions cs JOIN courses c ON c.id = cs.course_id LEFT JOIN rooms r ON r.id = cs.room_id "
        "WHERE date(cs.session_date) BETWEEN ? AND ?" + (" AND cs.room_id = ?" if room_id is not None else "") + (" AND c.id = ?" if course_id is not None else "") + " ORDER BY cs.session_date, cs.start_time",
        params_ev,
    )
    events = []
    for r in cur.fetchall():
        sd = r["session_date"] or ""
        st = r["start_time"] or "09:00"
        en = r["end_time"] or "10:00"
        start_iso = sd + "T" + st[:5].replace(".", ":") if len(st) >= 5 else sd + "T09:00"
        end_iso = sd + "T" + en[:5].replace(".", ":") if len(en) >= 5 else sd + "T10:00"
        events.append({
            "id": r["id"],
            "title": (r["course_title"] or "")[:50],
            "start": start_iso,
            "end": end_iso,
            "resourceId": str(r["room_id"]) if r["room_id"] else None,
            "extendedProps": {"room_name": r["room_name"], "course_id": r["course_id"]},
        })
    conn.close()
    return jsonify({"ok": True, "utilization": utilization, "events": events})


@admin_api_bp.route("/rooms/sessions")
@login_required
@admin_required
def admin_api_rooms_sessions():
    """جدول جلسات مع فلتر: قاعة، تاريخ، مدرب، حالة. مع عدد الحاضرين."""
    ensure_course_sessions_table()
    ensure_attendance_table()
    ensure_rooms_table()
    room_id = request.args.get("room_id", "").strip() or None
    if room_id is not None:
        try:
            room_id = int(room_id)
        except ValueError:
            room_id = None
    trainer_id = request.args.get("trainer_id", "").strip() or None
    if trainer_id is not None:
        try:
            trainer_id = int(trainer_id)
        except ValueError:
            trainer_id = None
    course_id = request.args.get("course_id", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    status = request.args.get("status", "").strip() or None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None

    where_parts = ["date(cs.session_date) BETWEEN ? AND ?"]
    params = [date_from or "2000-01-01", date_to or "2100-12-31"]
    if room_id is not None:
        where_parts.append("cs.room_id = ?")
        params.append(room_id)
    if trainer_id is not None:
        where_parts.append("c.trainer_id = ?")
        params.append(trainer_id)
    if course_id is not None:
        where_parts.append("cs.course_id = ?")
        params.append(course_id)
    if status:
        where_parts.append("COALESCE(cs.status,'scheduled') = ?")
        params.append(status)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT cs.id, cs.course_id, c.title AS course_title, cs.session_date, cs.start_time, cs.end_time, "
        "cs.room_id, r.room_name, r.capacity AS room_capacity, COALESCE(cs.status,'scheduled') AS status, t.name AS trainer_name, "
        "(SELECT COUNT(*) FROM attendance a WHERE a.session_id = cs.id AND a.attended = 1) AS attended_count, "
        "(SELECT COUNT(*) FROM enrollments e WHERE e.course_id = cs.course_id AND COALESCE(e.booking_status, 'pending') != 'cancelled') AS enrolled_count "
        "FROM course_sessions cs JOIN courses c ON c.id = cs.course_id "
        "LEFT JOIN rooms r ON r.id = cs.room_id LEFT JOIN users t ON t.id = c.trainer_id "
        "WHERE " + " AND ".join(where_parts) + " ORDER BY cs.session_date, cs.start_time",
        params,
    )
    rows = cur.fetchall()
    conn.close()
    data = [{
        "id": r["id"],
        "course_id": r["course_id"],
        "course_title": r["course_title"] or "",
        "session_date": (r["session_date"] or "")[:10],
        "start_time": r["start_time"],
        "end_time": r["end_time"],
        "room_id": r["room_id"],
        "room_name": r["room_name"] or "",
        "room_capacity": r["room_capacity"] or 0,
        "status": r["status"] or "scheduled",
        "trainer_name": r["trainer_name"] or "",
        "attended_count": r["attended_count"] or 0,
        "enrolled_count": r["enrolled_count"] or 0,
    } for r in rows]
    return jsonify({"ok": True, "data": data})


@admin_api_bp.route("/rooms/conflicts")
@login_required
@admin_required
def admin_api_rooms_conflicts():
    """كشف تعارضات: جلسات بنفس القاعة وتداخل الأوقات."""
    ensure_course_sessions_table()
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    conn = get_conn()
    cur = conn.cursor()
    where_clause = "date(s1.session_date) = date(s2.session_date) AND s1.start_time < s2.end_time AND s1.end_time > s2.start_time"
    params = []
    if date_from:
        where_clause += " AND date(s1.session_date) >= ?"
        params.append(date_from)
    if date_to:
        where_clause += " AND date(s1.session_date) <= ?"
        params.append(date_to)
    cur.execute(
        "SELECT s1.id AS id1, s2.id AS id2, s1.room_id, r.room_name, s1.session_date, "
        "s1.start_time AS start1, s1.end_time AS end1, s2.start_time AS start2, s2.end_time AS end2, "
        "c1.title AS course1, c2.title AS course2 "
        "FROM course_sessions s1 "
        "JOIN course_sessions s2 ON s1.room_id = s2.room_id AND s1.id < s2.id "
        "LEFT JOIN rooms r ON r.id = s1.room_id "
        "LEFT JOIN courses c1 ON c1.id = s1.course_id LEFT JOIN courses c2 ON c2.id = s2.course_id "
        "WHERE " + where_clause,
        params,
    )
    rows = cur.fetchall()
    conn.close()
    conflicts = [{
        "session_id_1": r["id1"],
        "session_id_2": r["id2"],
        "room_id": r["room_id"],
        "room_name": r["room_name"] or "",
        "session_date": (r["session_date"] or "")[:10],
        "course1": r["course1"] or "",
        "course2": r["course2"] or "",
        "start1": r["start1"],
        "end1": r["end1"],
        "start2": r["start2"],
        "end2": r["end2"],
    } for r in rows]
    return jsonify({"ok": True, "conflicts": conflicts})


@admin_api_bp.route("/reports/courses-calendar/free-slots")
@login_required
@admin_required
def admin_api_courses_calendar_free_slots():
    """الأوقات الفارغة: فسحات لا توجد فيها جلسة في القاعة (ساعات العمل 08:00–18:00، خطوة ساعة)."""
    ensure_rooms_table()
    ensure_course_sessions_table()
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    room_id = request.args.get("room_id", "").strip() or None
    if room_id is not None:
        try:
            room_id = int(room_id)
        except ValueError:
            room_id = None
    if not date_from:
        date_from = "2000-01-01"
    if not date_to:
        date_to = "2100-12-31"
    slot_start_hours = list(range(8, 18))  # 08:00 .. 17:00 (slot end 09:00 .. 18:00)
    free_slots = []
    from datetime import datetime, timedelta
    try:
        start_dt = datetime.strptime(date_from, "%Y-%m-%d").date()
        end_dt = datetime.strptime(date_to, "%Y-%m-%d").date()
        all_dates = []
        d = start_dt
        while d <= end_dt:
            all_dates.append(d.strftime("%Y-%m-%d"))
            d += timedelta(days=1)
    except Exception:
        all_dates = [date_from]
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, room_name FROM rooms WHERE is_active = 1" + (" AND id = ?" if room_id is not None else "") + " ORDER BY room_name",
        () if room_id is None else (room_id,),
    )
    rooms = cur.fetchall()
    for r in rooms:
        rid, rname = r["id"], (r["room_name"] or "")
        for day_str in all_dates:
            for h in slot_start_hours:
                slot_start = "{:02d}:00".format(h)
                slot_end = "{:02d}:00".format(h + 1)
                cur.execute(
                    "SELECT 1 FROM course_sessions cs WHERE cs.room_id = ? AND date(cs.session_date) = ? "
                    "AND COALESCE(cs.status,'scheduled') != 'cancelled' AND cs.start_time < ? AND cs.end_time > ? LIMIT 1",
                    (rid, day_str, slot_end, slot_start),
                )
                if cur.fetchone() is None:
                    free_slots.append({"room_id": rid, "room_name": rname, "date": day_str, "start_time": slot_start, "end_time": slot_end})
    conn.close()
    return jsonify({"ok": True, "free_slots": free_slots})


@admin_api_bp.route("/attendance")
@login_required
@admin_required
def admin_api_attendance():
    """تقرير حضور: حسب session_id أو course_id مع pagination."""
    ensure_attendance_table()
    ensure_enrollments_table()
    session_id = request.args.get("session_id", "").strip() or None
    if session_id is not None:
        try:
            session_id = int(session_id)
        except ValueError:
            session_id = None
    course_id = request.args.get("course_id", "").strip() or None
    if course_id is not None:
        try:
            course_id = int(course_id)
        except ValueError:
            course_id = None
    date_from = request.args.get("from", "").strip() or None
    date_to = request.args.get("to", "").strip() or None
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(max(request.args.get("per_page", 20, type=int), 1), 100)

    conn = get_conn()
    cur = conn.cursor()
    if session_id is not None:
        cur.execute(
            "SELECT course_id, date(session_date) AS sd FROM course_sessions WHERE id = ?",
            (session_id,),
        )
        sess = cur.fetchone()
        if sess:
            cid, sdate = sess["course_id"], (sess["sd"] or "")[:10]
            cur.execute(
                "SELECT a.course_id, a.session_date, a.user_id, u.name, a.attended, a.checked_at "
                "FROM attendance a JOIN users u ON u.id = a.user_id "
                "WHERE a.session_id = ? OR (a.course_id = ? AND a.session_date = ?) ORDER BY u.name",
                (session_id, cid, sdate),
            )
        else:
            cur.execute(
                "SELECT a.course_id, a.session_date, a.user_id, u.name, a.attended, a.checked_at "
                "FROM attendance a JOIN users u ON u.id = a.user_id WHERE a.session_id = ? ORDER BY u.name",
                (session_id,),
            )
        rows = cur.fetchall()
        total = len(rows)
        offset = (page - 1) * per_page
        rows = rows[offset:offset + per_page]
        data = [{"session_id": session_id, "course_id": r["course_id"], "session_date": (r["session_date"] or "")[:10], "user_id": r["user_id"], "name": r["name"] or "", "attended": bool(r["attended"]), "checked_at": (r["checked_at"] or "")[:19] if r["checked_at"] else None} for r in rows]
    else:
        where_parts = ["1=1"]
        params = []
        if course_id is not None:
            where_parts.append("a.course_id = ?")
            params.append(course_id)
        if date_from:
            where_parts.append("a.session_date >= ?")
            params.append(date_from)
        if date_to:
            where_parts.append("a.session_date <= ?")
            params.append(date_to)
        cur.execute(
            "SELECT a.id, a.course_id, a.session_date, a.user_id, u.name, a.attended, a.checked_at, c.title AS course_title "
            "FROM attendance a JOIN users u ON u.id = a.user_id JOIN courses c ON c.id = a.course_id "
            "WHERE " + " AND ".join(where_parts) + " ORDER BY a.session_date DESC, a.id DESC",
            params,
        )
        all_rows = cur.fetchall()
        total = len(all_rows)
        offset = (page - 1) * per_page
        rows = all_rows[offset:offset + per_page]
        data = [{"session_id": None, "course_id": r["course_id"], "session_date": (r["session_date"] or "")[:10], "user_id": r["user_id"], "name": r["name"] or "", "attended": bool(r["attended"]), "checked_at": (r["checked_at"] or "")[:19] if r["checked_at"] else None, "course_title": r["course_title"] or ""} for r in rows]
    conn.close()
    return jsonify({"ok": True, "data": data, "total": total, "page": page, "per_page": per_page})


@admin_api_bp.route("/activity/feed")
@login_required
@admin_required
def admin_api_activity_feed():
    """نشاط حديث: آخر N تسجيل/دفع/دورة/جلسة (للتقارير التشغيلية)."""
    ensure_enrollments_table()
    ensure_payments_table()
    ensure_courses_schema()
    ensure_course_sessions_table()
    limit = request.args.get("limit", 50, type=int) or 50
    limit = min(max(limit, 1), 100)
    conn = get_conn()
    cur = conn.cursor()
    activities = []
    cur.execute(
        "SELECT e.id, e.created_at, u.name, c.title FROM enrollments e JOIN users u ON u.id = e.trainee_id JOIN courses c ON c.id = e.course_id "
        "WHERE COALESCE(e.booking_status, 'pending') != 'cancelled' ORDER BY e.created_at DESC LIMIT ?",
        (limit,),
    )
    for r in cur.fetchall():
        activities.append({"type": "enrollment", "id": r["id"], "created_at": (r["created_at"] or "")[:19], "name": r["name"], "title": r["title"]})
    cur.execute("SELECT id, amount, status, created_at FROM payments ORDER BY created_at DESC LIMIT ?", (limit,))
    for r in cur.fetchall():
        activities.append({"type": "payment", "id": r["id"], "created_at": (r["created_at"] or "")[:19], "amount": r["amount"], "status": r["status"]})
    cur.execute("SELECT c.id, c.title, c.created_at FROM courses c ORDER BY c.created_at DESC LIMIT ?", (limit,))
    for r in cur.fetchall():
        activities.append({"type": "course", "id": r["id"], "created_at": (r["created_at"] or "")[:19], "title": r["title"]})
    cur.execute("SELECT cs.id, cs.session_date, cs.created_at, c.title FROM course_sessions cs JOIN courses c ON c.id = cs.course_id ORDER BY cs.created_at DESC LIMIT ?", (limit,))
    for r in cur.fetchall():
        activities.append({"type": "session", "id": r["id"], "created_at": (r["created_at"] or "")[:19], "session_date": (r["session_date"] or "")[:10], "title": r["title"]})
    conn.close()
    activities.sort(key=lambda x: x["created_at"] or "", reverse=True)
    activities = activities[:limit]
    return jsonify({"ok": True, "data": activities})


@admin_api_bp.route("/certificates/courses")
@login_required
@admin_required
def admin_api_certificates_courses():
    """دورات منتهية (لاختيار الدورة قبل إصدار الشهادات). تُعرض كل الدورات المنتهية حتى لو لم يُعلَن عن مجتازين بعد."""
    ensure_courses_schema()
    ensure_enrollments_table()
    today = datetime.utcnow().strftime("%Y-%m-%d")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, c.title, c.end_date,
               (SELECT COUNT(*) FROM enrollments e2 WHERE e2.course_id = c.id AND e2.result = 'passed' AND COALESCE(e2.booking_status, 'pending') != 'cancelled') AS passed_count
        FROM courses c
        WHERE c.end_date IS NOT NULL AND c.end_date <= ?
        ORDER BY c.end_date DESC
    """, (today,))
    rows = cur.fetchall()
    conn.close()
    courses = [
        {"id": r["id"], "title": r["title"] or "", "end_date": (r["end_date"] or "")[:10], "passed_count": r["passed_count"] or 0}
        for r in rows
    ]
    return jsonify({"ok": True, "courses": courses})


@admin_api_bp.route("/certificates/passed")
@login_required
@admin_required
def admin_api_certificates_passed():
    """المتدربون المجتازون للدورة المحددة مع حالة الشهادة (صادرة أم لا)."""
    ensure_enrollments_table()
    ensure_trainee_certificates_table()
    course_id = request.args.get("course_id", type=int)
    if not course_id:
        return jsonify({"ok": False, "error": "missing_course_id"}), 400
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, end_date FROM courses WHERE id = ?", (course_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "course_not_found"}), 404
    cur.execute("""
        SELECT e.id AS enrollment_id, e.trainee_id, u.name, u.email
        FROM enrollments e
        JOIN users u ON u.id = e.trainee_id
        WHERE e.course_id = ? AND e.result = 'passed' AND COALESCE(e.booking_status, 'pending') != 'cancelled'
        ORDER BY u.name
    """, (course_id,))
    passed = []
    for r in cur.fetchall():
        cur.execute(
            "SELECT id, file_path FROM trainee_certificates WHERE trainee_id = ? AND course_id = ?",
            (r["trainee_id"], course_id),
        )
        cert = cur.fetchone()
        passed.append({
            "enrollment_id": r["enrollment_id"],
            "trainee_id": r["trainee_id"],
            "name": r["name"] or "—",
            "email": r["email"] or "—",
            "has_certificate": cert is not None,
            "certificate_id": cert["id"] if cert else None,
            "file_path": cert["file_path"] if cert else None,
        })
    conn.close()
    return jsonify({"ok": True, "passed": passed})


@admin_api_bp.route("/certificates/issue", methods=["POST"])
@login_required
@admin_required
def admin_api_certificates_issue():
    """إصدار شهادة لمتدرب مجتاز لدورة منتهية (إنشاء PDF وحفظ سجل)."""
    if not check_csrf(request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_courses_schema()
    ensure_enrollments_table()
    ensure_trainee_certificates_table()
    data = request.get_json(silent=True) or {}
    course_id = data.get("course_id")
    trainee_id = data.get("trainee_id")
    if not course_id or not trainee_id:
        return jsonify({"ok": False, "error": "invalid_params"}), 400
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, title, start_date, end_date FROM courses WHERE id = ?", (course_id,))
    course_row = cur.fetchone()
    if not course_row:
        conn.close()
        return jsonify({"ok": False, "error": "course_not_found"}), 404
    end_date = (course_row["end_date"] or "")[:10]
    start_date = (course_row["start_date"] or "")[:10] if course_row["start_date"] else ""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    if not end_date or end_date > today:
        conn.close()
        return jsonify({"ok": False, "error": "course_not_ended", "message": "الدورة لم تنتهِ بعد."}), 400
    cur.execute(
        "SELECT e.id, u.name, u.email FROM enrollments e JOIN users u ON u.id = e.trainee_id WHERE e.course_id = ? AND e.trainee_id = ? AND e.result = 'passed' AND COALESCE(e.booking_status, 'pending') != 'cancelled'",
        (course_id, trainee_id),
    )
    enroll = cur.fetchone()
    if not enroll:
        conn.close()
        return jsonify({"ok": False, "error": "not_passed", "message": "المتدرب غير مجتاز لهذه الدورة."}), 400
    cur.execute("SELECT id FROM trainee_certificates WHERE trainee_id = ? AND course_id = ?", (trainee_id, course_id))
    if cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "already_issued", "message": "تم إصدار الشهادة مسبقاً."}), 409
    trainee_name = enroll["name"] or "متدرب"
    trainee_email = (enroll["email"] or "").strip()
    course_title = course_row["title"] or "دورة تدريبية"
    conn.close()
    try:
        file_path, filename = generate_certificate_pdf(trainee_id=trainee_id, trainee_name=trainee_name, course_title=course_title, course_id=course_id, date_str=end_date, start_date=start_date)
    except Exception as e:
        return jsonify({"ok": False, "error": "pdf_failed", "message": str(e)}), 500
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO trainee_certificates (trainee_id, course_id, file_path, name) VALUES (?, ?, ?, ?)",
        (trainee_id, course_id, filename, course_title),
    )
    cert_id = cur.lastrowid
    conn.commit()
    conn.close()
    if trainee_email and file_path:
        send_certificate_email(trainee_email, trainee_name, course_title, file_path, filename)
    download_url = url_for("serve_trainee_certificate", uid=trainee_id, filename=filename)
    return jsonify({"ok": True, "certificate_id": cert_id, "file_path": filename, "download_url": download_url})


@admin_api_bp.route("/new-enrollments")
@login_required
@admin_required
def admin_api_new_enrollments():
    """قائمة الاشتراكات الجديدة (booking_status = pending أو NULL) لمتابعة الموظف وتأكيد/إلغاء الحجز."""
    ensure_enrollments_table()
    ensure_courses_schema()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT e.id, e.trainee_id, e.course_id, e.created_at,
               u.name AS trainee_name, u.phone AS trainee_phone, u.email AS trainee_email,
               c.title AS course_title, c.start_date AS course_start_date, c.end_date AS course_end_date
        FROM enrollments e
        JOIN users u ON u.id = e.trainee_id
        JOIN courses c ON c.id = e.course_id
        WHERE (e.booking_status = 'pending' OR e.booking_status IS NULL)
        ORDER BY e.created_at DESC
    """)
    rows = cur.fetchall()
    conn.close()
    data = []
    for r in rows:
        data.append({
            "id": r["id"],
            "trainee_id": r["trainee_id"],
            "trainee_name": r["trainee_name"] or "",
            "trainee_phone": r["trainee_phone"] or "",
            "trainee_email": r["trainee_email"] or "",
            "course_id": r["course_id"],
            "course_title": r["course_title"] or "",
            "course_start_date": (r["course_start_date"] or "")[:10] if r["course_start_date"] else "",
            "course_end_date": (r["course_end_date"] or "")[:10] if r["course_end_date"] else "",
            "created_at": r["created_at"] or "",
        })
    return jsonify({"ok": True, "data": data})


@admin_api_bp.route("/enrollments/<int:enrollment_id>/confirm", methods=["POST"])
@login_required
@admin_required
def admin_api_enrollment_confirm(enrollment_id):
    """تأكيد حجز الاشتراك بعد الاتصال بالمتدرب."""
    if not check_csrf(request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_enrollments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE enrollments SET booking_status = 'confirmed' WHERE id = ?", (enrollment_id,))
    if cur.rowcount == 0:
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@admin_api_bp.route("/enrollments/<int:enrollment_id>/cancel", methods=["POST"])
@login_required
@admin_required
def admin_api_enrollment_cancel(enrollment_id):
    """إلغاء حجز الاشتراك بعد الاتصال بالمتدرب."""
    if not check_csrf(request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_enrollments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE enrollments SET booking_status = 'cancelled' WHERE id = ?", (enrollment_id,))
    if cur.rowcount == 0:
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@admin_api_bp.route("/courses/<int:course_id>/details")
@login_required
@admin_required
def admin_api_course_details(course_id):
    """تفاصيل الدورة: عنوان، مدرب، من-إلى، جلسات الدورة (للعرض في نافذة تفاصيل بمتابعة الاشتراكات)."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_rooms_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT c.id, c.title, c.start_date, c.end_date, u.name AS trainer_name
        FROM courses c
        LEFT JOIN users u ON u.id = c.trainer_id
        WHERE c.id = ?
        """,
        (course_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    cur.execute(
        """
        SELECT cs.session_date, cs.start_time, cs.end_time, r.room_name
        FROM course_sessions cs
        LEFT JOIN rooms r ON r.id = cs.room_id
        WHERE cs.course_id = ?
        ORDER BY cs.session_date, cs.start_time
        """,
        (course_id,),
    )
    sessions = []
    for s in cur.fetchall():
        sessions.append({
            "session_date": (s["session_date"] or "")[:10],
            "start_time": s["start_time"] or "",
            "end_time": s["end_time"] or "",
            "room_name": s["room_name"] or "—",
        })
    conn.close()
    return jsonify({
        "ok": True,
        "course": {
            "title": row["title"] or "",
            "trainer_name": row["trainer_name"] or "—",
            "start_date": (row["start_date"] or "")[:10] if row["start_date"] else "—",
            "end_date": (row["end_date"] or "")[:10] if row["end_date"] else "—",
            "sessions": sessions,
        },
    })


app.register_blueprint(admin_api_bp)


# -----------------------------------------------------------------------------
# جداول الدورات: courses (موسّع) و course_sessions — للترقية لاحقاً إلى PostgreSQL
# -----------------------------------------------------------------------------
def _add_column_if_missing(cur, table, column, definition):
    """إضافة عمود إذا لم يكن موجوداً (SQLite لا يدعم IF NOT EXISTS لـ ADD COLUMN)."""
    try:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    except sqlite3.OperationalError:
        pass


def ensure_courses_schema():
    """توسيع جدول courses بجميع الحقول المطلوبة لإنشاء الدورة."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='courses'"
    )
    if not cur.fetchone():
        cur.execute("""
            CREATE TABLE courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                slug TEXT UNIQUE,
                short_description TEXT,
                full_description TEXT,
                trainer_id INTEGER NOT NULL,
                category_id INTEGER,
                room_id INTEGER,
                price REAL DEFAULT 0,
                currency TEXT DEFAULT 'KWD',
                capacity INTEGER DEFAULT 0,
                level TEXT,
                thumbnail_path TEXT,
                attachments_json TEXT,
                tags_json TEXT,
                status TEXT DEFAULT 'draft',
                start_date DATE,
                end_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            )
        """)
    else:
        for col, defn in [
            ("slug", "TEXT UNIQUE"),
            ("short_description", "TEXT"),
            ("full_description", "TEXT"),
            ("trainer_id", "INTEGER"),
            ("category_id", "INTEGER"),
            ("room_id", "INTEGER"),
            ("price", "REAL DEFAULT 0"),
            ("currency", "TEXT DEFAULT 'KWD'"),
            ("capacity", "INTEGER DEFAULT 0"),
            ("level", "TEXT"),
            ("thumbnail_path", "TEXT"),
            ("attachments_json", "TEXT"),
            ("tags_json", "TEXT"),
            ("status", "TEXT DEFAULT 'draft'"),
            ("updated_at", "TIMESTAMP"),
            ("attendance_method", "TEXT"),
        ]:
            _add_column_if_missing(cur, "courses", col, defn)
    conn.commit()
    conn.close()


def ensure_course_sessions_table():
    """جدول جلسات الدورة — ربط course_id مع room_id وتواريخ الجلسات."""
    conn = get_conn()
    cur = conn.cursor()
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
    try:
        cur.execute("ALTER TABLE course_sessions ADD COLUMN status TEXT DEFAULT 'scheduled'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    cur.execute("CREATE INDEX IF NOT EXISTS idx_course_sessions_session_date ON course_sessions(session_date)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_course_sessions_room_id ON course_sessions(room_id)")
    conn.commit()
    conn.close()


def ensure_attendance_table():
    """جدول الحضور: course_id (من قائمة الدورة)، session_date (من قائمة الجلسة/التاريخ)، user_id، attended، checked_at. يُحتفظ بـ session_id للتوافق مع التقارير."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER,
            session_date DATE,
            session_id INTEGER,
            user_id INTEGER NOT NULL,
            attended INTEGER NOT NULL DEFAULT 0,
            checked_at TIMESTAMP,
            UNIQUE(course_id, session_date, user_id)
        )
    """)
    # إضافة الأعمدة الجديدة إن وُجد الجدول بالهيكل القديم
    for col, defn in [("course_id", "INTEGER"), ("session_date", "DATE")]:
        try:
            cur.execute("ALTER TABLE attendance ADD COLUMN " + col + " " + defn)
            conn.commit()
        except sqlite3.OperationalError:
            pass
    # ملء course_id و session_date من course_sessions للصفوف التي لديها session_id فقط
    try:
        cur.execute("""
            UPDATE attendance SET
                course_id = (SELECT course_id FROM course_sessions WHERE course_sessions.id = attendance.session_id),
                session_date = (SELECT date(session_date) FROM course_sessions WHERE course_sessions.id = attendance.session_id)
            WHERE attendance.session_id IS NOT NULL AND (attendance.course_id IS NULL OR attendance.session_date IS NULL)
        """)
        conn.commit()
    except sqlite3.OperationalError:
        pass
    cur.execute("CREATE INDEX IF NOT EXISTS idx_attendance_session_id ON attendance(session_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_attendance_course_date ON attendance(course_id, session_date)")
    conn.commit()
    conn.close()


def _recalculate_course_progress(conn, course_id):
    """إعادة حساب progress_percent لكل المتدربين في دورة معيّنة بناءً على جدول attendance."""
    if not conn or not course_id:
        return
    cur = conn.cursor()
    # إجمالي عدد الجلسات في الدورة
    cur.execute("SELECT COUNT(*) AS cnt FROM course_sessions WHERE course_id = ?", (course_id,))
    row = cur.fetchone()
    total_sessions = row["cnt"] or 0
    # إذا لم تكن هناك جلسات في الدورة، اجعل التقدم 0 لجميع التسجيلات غير الملغاة
    if not total_sessions:
        cur.execute(
            "UPDATE enrollments SET progress_percent = 0 WHERE course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
            (course_id,),
        )
        return
    # حساب عدد الجلسات الحاضر فيها كل متدرّب في هذه الدورة
    cur.execute(
        """
        SELECT
            e.trainee_id AS trainee_id,
            COUNT(CASE WHEN a.attended = 1 THEN 1 END) AS attended_count
        FROM enrollments e
        LEFT JOIN attendance a
          ON a.course_id = e.course_id AND a.user_id = e.trainee_id
        WHERE e.course_id = ? AND COALESCE(e.booking_status, 'pending') != 'cancelled'
        GROUP BY e.trainee_id
        """,
        (course_id,),
    )
    rows = cur.fetchall()
    for r in rows:
        attended_count = r["attended_count"] or 0
        progress = int(round((attended_count / total_sessions) * 100)) if total_sessions else 0
        cur.execute(
            "UPDATE enrollments SET progress_percent = ? WHERE course_id = ? AND trainee_id = ?",
            (progress, course_id, r["trainee_id"]),
        )


def ensure_rooms_color_hex():
    """إضافة عمود color_hex للقاعات (للتقويم والألوان)."""
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("ALTER TABLE rooms ADD COLUMN color_hex TEXT DEFAULT '#3B82F6'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    conn.close()


def ensure_enrollments_table():
    """جدول تسجيل المتدربين في الدورات (لحساب enrolled_count + progress)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trainee_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            progress_percent INTEGER DEFAULT 0,
            attendance_status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            course_price REAL DEFAULT 0,
            payment_status TEXT DEFAULT 'لم يدفع'
        )
    """)
    try:
        cur.execute("ALTER TABLE enrollments ADD COLUMN progress_percent INTEGER DEFAULT 0")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE enrollments ADD COLUMN course_price REAL DEFAULT 0")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE enrollments ADD COLUMN payment_status TEXT DEFAULT 'لم يدفع'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE enrollments ADD COLUMN result TEXT DEFAULT NULL")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE enrollments ADD COLUMN booking_status TEXT DEFAULT 'pending'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_enrollments_trainee_course ON enrollments(trainee_id, course_id)")
    conn.commit()
    conn.close()


def ensure_attachments_table():
    """مرفقات الدورة للتحميل بعد بدء الدورة."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            filepath TEXT NOT NULL,
            mime TEXT,
            size INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_attachments_course ON attachments(course_id)")
    conn.commit()
    conn.close()


def ensure_trainee_certificates_table():
    """جدول شهادات المتدربين (ربط متدرب + دورة + ملف PDF)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS trainee_certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trainee_id INTEGER NOT NULL,
            file_path TEXT NOT NULL,
            name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    try:
        cur.execute("ALTER TABLE trainee_certificates ADD COLUMN course_id INTEGER")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_trainee_certificates_trainee_course ON trainee_certificates(trainee_id, course_id)")
    conn.commit()
    conn.close()


def _arabic_display(text):
    """تحويل النص العربي لشكل صالح للعرض (اتجاه RTL وربط الحروف)."""
    if not text or not text.strip():
        return text or ""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        reshaped = arabic_reshaper.reshape(text.strip())
        return get_display(reshaped)
    except Exception:
        return text


def generate_certificate_pdf(trainee_id, trainee_name, course_title, course_id, date_str, start_date=None):
    """إنشاء ملف PDF للشهادة باستخدام قالب الخلفية والنص العربي، وحفظه في uploads/trainees/<trainee_id>/ وإرجاع (المسار الكامل، اسم الملف)."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import cm
    from reportlab.lib.colors import HexColor

    os.makedirs(UPLOAD_TRAINEES, exist_ok=True)
    trainee_dir = os.path.join(UPLOAD_TRAINEES, str(trainee_id))
    os.makedirs(trainee_dir, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    filename = "certificate_{}_{}.pdf".format(course_id, ts)
    file_path = os.path.join(trainee_dir, filename)

    page_size = landscape(A4)
    width, height = page_size[0], page_size[1]
    c = canvas.Canvas(file_path, pagesize=page_size)

    template_path = os.path.join(BASE_DIR, "static", "certificate_template.png")
    if os.path.isfile(template_path):
        c.drawImage(template_path, 0, 0, width=width, height=height)
    else:
        app.logger.warning("Certificate template not found at %s", template_path)

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    fonts_dir = os.path.join(BASE_DIR, "static", "fonts")
    bold_paths = [
        os.path.join(fonts_dir, "Montaser-Arabic-Bold.ttf"),
        os.path.join(fonts_dir, "Montserrat-Arabic-Bold.ttf"),
        os.path.join(fonts_dir, "Amiri-Bold.ttf"),
    ]
    regular_paths = [
        (os.path.join(fonts_dir, "Montaser-Arabic.ttf"), "Montaser"),
        (os.path.join(fonts_dir, "Montserrat-Arabic-Regular.ttf"), "Montaser"),
        (os.path.join(fonts_dir, "Amiri-Regular.ttf"), "Amiri"),
    ]
    arabic_font = "Helvetica"
    for path in bold_paths:
        if os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont("CertBold", path))
                arabic_font = "CertBold"
                break
            except Exception as e:
                app.logger.warning("Could not register bold font %s: %s", path, e)
    if arabic_font == "Helvetica":
        for path, reg_name in regular_paths:
            if os.path.isfile(path):
                try:
                    pdfmetrics.registerFont(TTFont(reg_name, path))
                    arabic_font = reg_name
                    break
                except Exception as e:
                    app.logger.warning("Could not register font %s: %s", path, e)

    font_size_body = 28
    font_size_trainee = 48
    font_size_course = 36
    num_lines = 6
    line_height = 50
    center_x = width * 0.45
    start_y = height / 2 + (num_lines * line_height) / 2 - line_height / 2 - 18
    dark_blue = HexColor("#1e3a5f")
    orange = HexColor("#E67E22")

    trainee_name_safe = (trainee_name or "متدرب").strip()
    course_title_safe = (course_title or "دورة تدريبية").strip()
    end_date_safe = (date_str or "").strip()
    start_date_safe = (start_date or "").strip() if start_date else ""

    line5_text = "التي أقيمت في الفترة من {} الى {}".format(start_date_safe or "—", end_date_safe or "—")

    lines = [
        ("نتشرف بمنح هذه الشهادة إلى /", font_size_body, None),
        (trainee_name_safe, font_size_trainee, dark_blue),
        ("وذلك لحضوره دورة بعنوان", font_size_body, None),
        (course_title_safe, font_size_course, orange),
        (line5_text, font_size_body, None),
        ("مع تمنياتنا بمزيد من التوفيق والنجاح", font_size_body, None),
    ]
    for i, (raw, size, color) in enumerate(lines):
        display_text = _arabic_display(raw)
        y = start_y - (i * line_height)
        if color is not None:
            c.setFillColor(color)
        else:
            c.setFillColor(HexColor("#000000"))
        c.setFont(arabic_font, size)
        c.drawCentredString(center_x, y, display_text)

    c.save()
    return file_path, filename


def ensure_ratings_table():
    """تقييمات المتدربين للدورات المنتهية."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            coverage INTEGER NOT NULL,
            content_quality INTEGER NOT NULL,
            instructor_effectiveness INTEGER NOT NULL,
            activities_practical INTEGER NOT NULL,
            resources INTEGER NOT NULL,
            value_for_money INTEGER NOT NULL,
            average REAL NOT NULL,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_ratings_user_course ON ratings(user_id, course_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ratings_course ON ratings(course_id)")
    try:
        cur.execute("ALTER TABLE ratings ADD COLUMN moderation_status TEXT DEFAULT 'pending'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    conn.close()


def ensure_payments_table():
    """جدول الدفعات — للإيرادات والدفعات المعلقة (status: confirmed, pending_manual)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enrollment_id INTEGER,
            amount REAL NOT NULL DEFAULT 0,
            currency TEXT DEFAULT 'KWD',
            status TEXT NOT NULL DEFAULT 'pending_manual',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP,
            FOREIGN KEY (enrollment_id) REFERENCES enrollments(id)
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_payments_created ON payments(created_at)")
    conn.commit()
    conn.close()


def _slugify(title):
    """تحويل العنوان إلى slug فريد (لـ SEO والروابط)."""
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^\w\s-]", "", s).strip().lower()
    s = re.sub(r"[-\s]+", "-", s)
    return s[:80] if s else "course"


# -----------------------------------------------------------------------------
# عمود updated_at لجدول users (لتسجيل تاريخ تعديل الملف الشخصي للمدرب)
# -----------------------------------------------------------------------------
def ensure_users_updated_at():
    """إضافة عمود updated_at لجدول users إن لم يكن موجوداً (لتسجيل آخر تعديل)."""
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("ALTER TABLE users ADD COLUMN updated_at TIMESTAMP DEFAULT NULL")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # العمود موجود مسبقاً
    conn.close()


# -----------------------------------------------------------------------------
# Blueprint: trainer_profile — الملف الشخصي للمدرب (عرض + تعديل)
# -----------------------------------------------------------------------------
trainer_profile_bp = Blueprint("trainer_profile", __name__, url_prefix="/trainer")


@trainer_profile_bp.route("/profile")
@login_required
@trainer_required
def trainer_profile_view():
    """إعادة توجيه إلى لوحة المدرب مع قسم الملف الشخصي."""
    return redirect(url_for("trainer_dashboard") + "#section-profile")


@trainer_profile_bp.route("/profile/edit", methods=["POST"])
@login_required
@trainer_required
def trainer_profile_edit():
    """حفظ تعديلات الملف الشخصي — التحقق من الصلاحيات والبيانات ثم التحديث في SQLite."""
    if not check_csrf(request.form.get("csrf_token")):
        flash("طلب غير صالح. حاول مرة أخرى.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-profile")
    ensure_users_updated_at()
    # التحقق من صحة البيانات (Backend Validation)
    name = (request.form.get("name") or "").strip()
    phone = (request.form.get("phone") or "").strip().replace(" ", "")
    if not name:
        flash("الاسم مطلوب.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-profile")
    if len(name) < 2:
        flash("الاسم يجب أن يكون حرفين على الأقل.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-profile")
    if phone and not re.match(r"^\d{8}$", phone):
        flash("رقم الهاتف يجب أن يكون 8 أرقام.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-profile")
    photo = request.files.get("photo")
    photo_path = None
    if photo and photo.filename:
        if not allowed_file(photo.filename):
            flash("صورة الشخصية: نوع الملف غير مسموح (png, jpg, jpeg).", "error")
            return redirect(url_for("trainer_dashboard") + "#section-profile")
        upload_dir = os.path.join(UPLOAD_BASE, str(current_user.id))
        os.makedirs(upload_dir, exist_ok=True)
        ext = (photo.filename.rsplit(".", 1)[-1].lower() if "." in photo.filename else "jpg")
        if ext not in ALLOWED_EXTENSIONS:
            ext = "jpg"
        filename = "photo_" + datetime.now().strftime("%Y%m%d%H%M%S") + "." + ext
        filepath = os.path.join(upload_dir, filename)
        photo.save(filepath)
        photo_path = "uploads/trainers/" + str(current_user.id) + "/" + filename
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, photo_path FROM users WHERE id = ? AND role = 'trainer'", (current_user.id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("المستخدم غير موجود.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-profile")
    if photo_path:
        cur.execute(
            "UPDATE users SET name = ?, phone = ?, photo_path = ?, updated_at = ? WHERE id = ?",
            (name, phone or None, photo_path, datetime.utcnow().isoformat(), current_user.id),
        )
    else:
        cur.execute(
            "UPDATE users SET name = ?, phone = ?, updated_at = ? WHERE id = ?",
            (name, phone or None, datetime.utcnow().isoformat(), current_user.id),
        )
    conn.commit()
    conn.close()
    flash("تم حفظ التعديلات بنجاح.", "success")
    return redirect(url_for("trainer_dashboard") + "#section-profile")


app.register_blueprint(trainer_profile_bp)


# -----------------------------------------------------------------------------
# Blueprint: trainer_courses — إنشاء دورة، فحص القاعة، التقويم، نقل الجلسة
# -----------------------------------------------------------------------------
trainer_courses_bp = Blueprint("trainer_courses", __name__, url_prefix="/trainer")


@trainer_courses_bp.route("/courses/create", methods=["GET", "POST"])
@login_required
@trainer_required
def trainer_courses_create():
    """GET: عرض نموذج إنشاء دورة. POST: حفظ الدورة والجلسات مع التحقق ومعاملات DB."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_rooms_table()
    ensure_categories_table()
    ensure_rooms_color_hex()
    ensure_attachments_table()
    if request.method == "GET":
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    # POST: حفظ الدورة
    if not check_csrf(request.form.get("csrf_token")):
        flash("طلب غير صالح.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    title = (request.form.get("title") or "").strip()
    short_description = (request.form.get("short_description") or "").strip()
    full_description = (request.form.get("full_description") or "").strip()
    category_id = request.form.get("category_id", type=int)
    room_id = request.form.get("room_id", type=int) or None
    capacity = request.form.get("capacity", type=int)
    price = request.form.get("price", type=float)
    # العملة ثابتة ولا يمكن تغييرها من الواجهة
    currency = "KWD"
    level = (request.form.get("level") or "").strip() or None
    attendance_method = (request.form.get("attendance_method") or "").strip()
    if not attendance_method or attendance_method not in ("in_person", "online"):
        flash("طريقة الحضور إجبارية (حضوري أو عبر الانترنت).", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    # نشر الدورة ثابت (إرسال للمراجعة) ولا يمكن تغييره من الواجهة
    status = "pending"
    start_date = (request.form.get("start_date") or "").strip() or None
    end_date = (request.form.get("end_date") or "").strip() or None
    if not title or len(title) < 5 or len(title) > 150:
        flash("اسم الدورة إجباري (5–150 حرف).", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    if not short_description:
        flash("الوصف المختصر مطلوب.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    if capacity is None or capacity < 1:
        capacity = 1
    if price is None or price < 0:
        price = 0
    slug_base = _slugify(title)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM courses WHERE slug = ? OR slug LIKE ?", (slug_base, slug_base + "-%"))
    existing = cur.fetchall()
    slug = slug_base if not existing else f"{slug_base}-{len(existing) + 1}"
    thumbnail_path = None
    thumb = request.files.get("thumbnail")
    # الصورة المصغرة إجبارية
    if not thumb or not getattr(thumb, "filename", ""):
        flash("صورة مصغرة للدورة مطلوبة.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    if not allowed_file(thumb.filename):
        flash("صورة مصغرة: نوع الملف غير مسموح (jpg, jpeg, png).", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    upload_dir = os.path.join(UPLOAD_COURSES, "temp")
    os.makedirs(upload_dir, exist_ok=True)
    ext = thumb.filename.rsplit(".", 1)[-1].lower() if "." in thumb.filename else "jpg"
    fn = secure_filename(f"thumb_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.{ext}")
    thumb.save(os.path.join(upload_dir, fn))
    thumbnail_path = f"courses/temp/{fn}"
    attachments = []
    # استقبال جميع ملفات المرفقات (attachment_0, attachment_1, ...)
    # نخزن معلومات المرفق مع مسار temp لتسهيل النقل لاحقاً
    temp_dir = os.path.join(UPLOAD_COURSES, "temp")
    os.makedirs(temp_dir, exist_ok=True)
    att_counter = 0
    for key, f in request.files.items():
        if not key.startswith("attachment_"):
            continue
        if not f or not getattr(f, "filename", ""):
            continue
        if not allowed_file(f.filename):
            continue
        att_counter += 1
        original_name = secure_filename(f.filename) or f"attachment_{att_counter}"
        ts = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
        temp_name = secure_filename(f"tmp_att_{ts}_{original_name}") or f"tmp_att_{ts}.bin"
        temp_path = os.path.join(temp_dir, temp_name)
        f.save(temp_path)
        attachments.append({"original": f.filename, "temp_name": temp_name})
    tags_str = (request.form.get("tags") or "").strip()
    tags = [t.strip() for t in tags_str.split(",") if t.strip()][:20]
    # التحقق من تعارض الجلسات مع حجوزات القاعات قبل الحفظ
    _sd_list = request.form.getlist("session_date[]")
    _st_list = request.form.getlist("session_start_time[]")
    _en_list = request.form.getlist("session_end_time[]")
    _rm_list = request.form.getlist("session_room_id[]")
    _conflicts = []
    for _i in range(len(_sd_list)):
        _sd = (_sd_list[_i] or "").strip()
        _st = (_st_list[_i] or "").strip()
        _en = (_en_list[_i] or "").strip()
        _rid = _rm_list[_i] if _i < len(_rm_list) else None
        try:
            _rid = int(_rid) if _rid else None
        except (TypeError, ValueError):
            _rid = None
        if not _sd or not _st or not _en or not _rid:
            continue
        cur.execute("""
            SELECT c.title, cs.start_time, cs.end_time, r.room_name
            FROM course_sessions cs
            JOIN courses c ON c.id = cs.course_id
            LEFT JOIN rooms r ON r.id = cs.room_id
            WHERE cs.room_id = ? AND cs.session_date = ? AND c.status IN ('pending','approved')
            AND (?) < cs.end_time AND (?) > cs.start_time
        """, (_rid, _sd, _st, _en))
        for _r in cur.fetchall():
            _rn = _r["room_name"] or f"القاعة {_rid}"
            _conflicts.append(f"تعارض: {_rn} بتاريخ {_sd} — جلستك ({_st}-{_en}) تتعارض مع دورة «{_r['title']}» ({_r['start_time']}-{_r['end_time']})")
    if _conflicts:
        flash("⚠ لا يمكن الحفظ — تعارض في حجز القاعة: " + " | ".join(_conflicts), "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    try:
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(
            """INSERT INTO courses (
                title, slug, short_description, full_description, trainer_id, category_id, room_id,
                price, currency, capacity, level, thumbnail_path, attachments_json, tags_json,
                status, start_date, end_date, attendance_method, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                title, slug, short_description, full_description, current_user.id, category_id, room_id,
                price, currency, capacity, level, thumbnail_path, json.dumps([a["temp_name"] for a in attachments]), json.dumps(tags),
                status, start_date, end_date, attendance_method, datetime.utcnow().isoformat(),
            ),
        )
        course_id = cur.lastrowid
        session_dates = request.form.getlist("session_date[]")
        session_starts = request.form.getlist("session_start_time[]")
        session_ends = request.form.getlist("session_end_time[]")
        session_rooms = request.form.getlist("session_room_id[]")
        for i in range(len(session_dates)):
            sd = (session_dates[i] or "").strip()
            st = (session_starts[i] or "").strip()
            en = (session_ends[i] or "").strip()
            if not sd or not st or not en:
                continue
            rid = session_rooms[i] if i < len(session_rooms) else None
            try:
                rid = int(rid) if rid else None
            except (TypeError, ValueError):
                rid = None
            cur.execute(
                "INSERT INTO course_sessions (course_id, session_date, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)",
                (course_id, sd, st, en, rid),
            )
        conn.commit()
    except Exception as e:
        conn.rollback()
        app.logger.exception("Course create failed")
        flash("حدث خطأ أثناء الحفظ. حاول مرة أخرى.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-create-course")
    finally:
        conn.close()
    course_dir = os.path.join(UPLOAD_COURSES, str(course_id))
    os.makedirs(course_dir, exist_ok=True)
    if thumbnail_path and "temp" in thumbnail_path:
        old_p = os.path.join(UPLOAD_COURSES, thumbnail_path.replace("courses/", ""))
        if os.path.isfile(old_p):
            new_name = "thumbnail_" + os.path.basename(old_p)
            new_p = os.path.join(course_dir, new_name)
            try:
                import shutil
                shutil.move(old_p, new_p)
                thumbnail_path = f"courses/{course_id}/{new_name}"
                conn = get_conn()
                cur = conn.cursor()
                cur.execute("UPDATE courses SET thumbnail_path = ? WHERE id = ?", (thumbnail_path, course_id))
                conn.commit()
                conn.close()
            except Exception:
                pass

    # نقل ملفات المرفقات من مجلد temp إلى مجلد الدورة، وإنشاء سجلات في جدول attachments
    if attachments:
        import shutil

        course_dir = os.path.join(UPLOAD_COURSES, str(course_id))
        os.makedirs(course_dir, exist_ok=True)

        conn_att = get_conn()
        cur_att = conn_att.cursor()
        for i, a in enumerate(attachments, start=1):
            temp_name = a.get("temp_name") or ""
            original = a.get("original") or ""
            temp_path = os.path.join(UPLOAD_COURSES, "temp", temp_name)
            if not temp_name or not os.path.isfile(temp_path):
                app.logger.warning("Attachment temp missing: %s (orig=%s)", temp_path, original)
                continue

            safe_orig = secure_filename(original) or f"attachment_{i}"
            ts = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
            stored_name = secure_filename(f"att_{course_id}_{ts}_{safe_orig}") or f"att_{course_id}_{ts}_{i}"
            dest_path = os.path.join(course_dir, stored_name)

            try:
                shutil.move(temp_path, dest_path)
            except Exception as ex:
                app.logger.exception("Attachment move failed: %s -> %s", temp_path, dest_path)
                continue

            rel_path = f"uploads/courses/{course_id}/{stored_name}"
            mime, _ = mimetypes.guess_type(stored_name)
            size = os.path.getsize(dest_path) if os.path.isfile(dest_path) else 0
            # حفظ الاسم الحقيقي للملف (كما أرسله المتصفح) بدل الناتج من secure_filename الذي قد يختزل الأسماء العربية إلى الامتداد فقط
            display_filename = (original and original.strip() and os.path.basename(original)) or safe_orig or f"attachment_{i}"
            try:
                cur_att.execute(
                    "INSERT INTO attachments (course_id, filename, filepath, mime, size) VALUES (?, ?, ?, ?, ?)",
                    (course_id, display_filename, rel_path, mime or "", size),
                )
            except Exception:
                app.logger.exception("Attachment DB insert failed: course_id=%s file=%s", course_id, stored_name)
        conn_att.commit()
        conn_att.close()
    send_mail(
        current_user.email,
        "تم استلام طلب الدورة — عالم النخبة",
        f"مرحباً {current_user.name}، تم تسجيل دورتك «{title}» بنجاح. الحالة: {status}. سيتم إشعارك عند المراجعة.",
    )
    if status == "pending":
        send_mail(ADMIN_EMAIL, "دورة جديدة بانتظار الموافقة", f"دورة جديدة: {title} من المدرب {current_user.name} (ID: {course_id}).")
    flash("تم إنشاء الدورة بنجاح. تم إرسال تأكيد إلى بريدك.", "success")
    return redirect(url_for("trainer_dashboard") + "#section-create-course")


@trainer_courses_bp.route("/courses/edit/<int:course_id>", methods=["GET", "POST"])
@login_required
@trainer_required
def trainer_courses_edit(course_id):
    """GET: عرض نموذج تعديل دورة. POST: حفظ التعديلات."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_rooms_table()
    ensure_categories_table()
    ensure_rooms_color_hex()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, trainer_id, start_date FROM courses WHERE id = ?", (course_id,))
    row = cur.fetchone()
    if not row or row["trainer_id"] != current_user.id:
        conn.close()
        flash("الدورة غير موجودة أو غير مصرح لك بتعديلها.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-my-courses")
    # منع التعديل بعد بدء الدورة
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    start_date = (row["start_date"] or "")[:10] if row["start_date"] else ""
    if start_date and start_date <= now_date:
        conn.close()
        flash("لا يمكن التعديل بعد بدء الدورة.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-my-courses")
    if request.method == "GET":
        conn.close()
        return redirect(url_for("trainer_dashboard") + f"#section-create-course&edit={course_id}")
    # POST: حفظ التعديلات
    if not check_csrf(request.form.get("csrf_token")):
        conn.close()
        flash("طلب غير صالح.", "error")
        return redirect(url_for("trainer_dashboard") + "#section-my-courses")
    title = (request.form.get("title") or "").strip()
    short_description = (request.form.get("short_description") or "").strip()
    full_description = (request.form.get("full_description") or "").strip()
    category_id = request.form.get("category_id", type=int)
    room_id = request.form.get("room_id", type=int) or None
    capacity = request.form.get("capacity", type=int)
    price = request.form.get("price", type=float)
    currency = request.form.get("currency") or "KWD"
    level = (request.form.get("level") or "").strip() or None
    attendance_method = (request.form.get("attendance_method") or "").strip()
    if not attendance_method or attendance_method not in ("in_person", "online"):
        conn.close()
        flash("طريقة الحضور إجبارية (حضوري أو عبر الانترنت).", "error")
        return redirect(url_for("trainer_dashboard") + f"#section-create-course&edit={course_id}")
    status = request.form.get("publish_mode") or "pending"
    if status not in ("draft", "pending"):
        status = "pending"
    if status == "publish":
        status = "pending"
    start_date = (request.form.get("start_date") or "").strip() or None
    end_date = (request.form.get("end_date") or "").strip() or None
    if not title or len(title) < 5 or len(title) > 150:
        conn.close()
        flash("اسم الدورة إجباري (5–150 حرف).", "error")
        return redirect(url_for("trainer_dashboard") + f"#section-create-course&edit={course_id}")
    if not short_description:
        conn.close()
        flash("الوصف المختصر مطلوب.", "error")
        return redirect(url_for("trainer_dashboard") + f"#section-create-course&edit={course_id}")
    if capacity is None or capacity < 1:
        capacity = 1
    if price is None or price < 0:
        price = 0
    thumbnail_path = None
    thumb = request.files.get("thumbnail")
    # تحديث الصورة المصغرة فقط إذا تم رفع ملف جديد فعلياً
    if thumb and hasattr(thumb, "filename") and thumb.filename and thumb.filename.strip():
        if allowed_file(thumb.filename):
            upload_dir = os.path.join(UPLOAD_COURSES, str(course_id))
            os.makedirs(upload_dir, exist_ok=True)
            ext = thumb.filename.rsplit(".", 1)[-1].lower() if "." in thumb.filename else "jpg"
            fn = secure_filename(f"thumb_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.{ext}")
            thumb.save(os.path.join(upload_dir, fn))
            thumbnail_path = f"courses/{course_id}/{fn}"
    attachments = []
    for key, f in request.files.items():
        if not key.startswith("attachment_"):
            continue
        if f and f.filename and allowed_file(f.filename):
            upload_dir = os.path.join(UPLOAD_COURSES, str(course_id))
            os.makedirs(upload_dir, exist_ok=True)
            fn = secure_filename(f.filename)
            if not fn:
                fn = f"att_{key}.pdf"
            dest_path = os.path.join(upload_dir, fn)
            f.save(dest_path)
            attachments.append(fn)
    tags_str = (request.form.get("tags") or "").strip()
    tags = [t.strip() for t in tags_str.split(",") if t.strip()][:20]
    # التحقق من تعارض الجلسات مع حجوزات القاعات قبل الحفظ (مع استثناء جلسات نفس الدورة)
    _sd_list = request.form.getlist("session_date[]")
    _st_list = request.form.getlist("session_start_time[]")
    _en_list = request.form.getlist("session_end_time[]")
    _rm_list = request.form.getlist("session_room_id[]")
    _sid_list = request.form.getlist("session_id[]")
    _conflicts = []
    # جلب عنوان الدورة الحالية للتحقق
    cur.execute("SELECT title FROM courses WHERE id = ?", (course_id,))
    current_course_title = cur.fetchone()
    current_title = current_course_title["title"] if current_course_title else "Unknown"
    app.logger.info(f"Checking conflicts for course {course_id} ('{current_title}') with {len(_sd_list)} sessions")
    # فحص التعارض مع الدورات الأخرى (استثناء جلسات نفس الدورة)
    for _i in range(len(_sd_list)):
        _sd = (_sd_list[_i] or "").strip()
        _st = (_st_list[_i] or "").strip()
        _en = (_en_list[_i] or "").strip()
        _rid = _rm_list[_i] if _i < len(_rm_list) else None
        try:
            _rid = int(_rid) if _rid else None
        except (TypeError, ValueError):
            _rid = None
        if not _sd or not _st or not _en or not _rid:
            continue
        # استثناء جلسات نفس الدورة من فحص التعارض
        # نفحص التعارض فقط مع الدورات الأخرى (غير نفس الدورة)
        app.logger.debug(f"Checking conflict for session: date={_sd}, time={_st}-{_en}, room={_rid}, excluding course_id={course_id}")
        cur.execute("""
            SELECT c.id AS conflict_course_id, c.title, cs.start_time, cs.end_time, r.room_name, c.trainer_id
            FROM course_sessions cs
            JOIN courses c ON c.id = cs.course_id
            LEFT JOIN rooms r ON r.id = cs.room_id
            WHERE cs.room_id = ? AND cs.session_date = ? AND c.status IN ('pending','approved')
            AND (?) < cs.end_time AND (?) > cs.start_time
            AND cs.course_id != ?
        """, (_rid, _sd, _st, _en, course_id))
        for _r in cur.fetchall():
            conflict_cid = _r["conflict_course_id"]
            conflict_title = _r["title"]
            # التحقق مرة أخرى للتأكد من أن الجلسة المتعارضة ليست من نفس الدورة
            if conflict_cid == course_id:
                app.logger.warning(f"Skipping conflict: session from same course {course_id} '{current_title}' (this should not happen - SQL should exclude it)")
                continue
            # إذا كان العنوان متطابقاً ونفس المدرب، قد تكون نفس الدورة أو نسخة - تحقق إضافي
            conflict_trainer_id = _r["trainer_id"] if "trainer_id" in _r.keys() else None
            if conflict_title == current_title and conflict_trainer_id == current_user.id:
                app.logger.warning(f"Potential same/duplicate course conflict: course {course_id} '{current_title}' vs conflict course {conflict_cid} '{conflict_title}' (same trainer {current_user.id}) - skipping")
                continue
            app.logger.info(f"Conflict detected: course {course_id} '{current_title}' session ({_sd} {_st}-{_en}) conflicts with course {conflict_cid} '{conflict_title}'")
            _rn = _r["room_name"] or f"القاعة {_rid}"
            _conflicts.append(f"تعارض: {_rn} بتاريخ {_sd} — جلستك ({_st}-{_en}) تتعارض مع دورة «{conflict_title}» ({_r['start_time']}-{_r['end_time']})")
    if _conflicts:
        app.logger.warning(f"Conflicts found for course {course_id}: {_conflicts}")
        conn.close()
        flash("⚠ لا يمكن الحفظ — تعارض في حجز القاعة: " + " | ".join(_conflicts), "error")
        return redirect(url_for("trainer_dashboard") + f"#section-create-course&edit={course_id}")
    app.logger.info(f"No conflicts found for course {course_id}, proceeding with update")
    try:
        cur.execute("BEGIN IMMEDIATE")
        update_fields = [
            "title = ?", "short_description = ?", "full_description = ?", "category_id = ?",
            "room_id = ?", "price = ?", "currency = ?", "capacity = ?", "level = ?",
            "status = ?", "start_date = ?", "end_date = ?", "attendance_method = ?", "updated_at = ?",
            "tags_json = ?"
        ]
        update_values = [
            title, short_description, full_description, category_id,
            room_id, price, currency, capacity, level,
            status, start_date, end_date, attendance_method, datetime.utcnow().isoformat(),
            json.dumps(tags)
        ]
        if thumbnail_path:
            update_fields.append("thumbnail_path = ?")
            update_values.append(thumbnail_path)
        if attachments:
            update_fields.append("attachments_json = ?")
            update_values.append(json.dumps(attachments))
        update_values.append(course_id)
        cur.execute(
            "UPDATE courses SET " + ", ".join(update_fields) + " WHERE id = ?",
            update_values
        )
        # جلب الجلسات الموجودة
        cur.execute("SELECT id FROM course_sessions WHERE course_id = ?", (course_id,))
        existing_session_ids = {row["id"] for row in cur.fetchall()}
        
        session_ids = request.form.getlist("session_id[]")
        session_dates = request.form.getlist("session_date[]")
        session_starts = request.form.getlist("session_start_time[]")
        session_ends = request.form.getlist("session_end_time[]")
        session_rooms = request.form.getlist("session_room_id[]")
        
        updated_session_ids = set()
        
        for i in range(len(session_dates)):
            sd = (session_dates[i] or "").strip()
            st = (session_starts[i] or "").strip()
            en = (session_ends[i] or "").strip()
            if not sd or not st or not en:
                continue
            
            rid = session_rooms[i] if i < len(session_rooms) else None
            try:
                rid = int(rid) if rid else None
            except (TypeError, ValueError):
                rid = None
            
            session_id = session_ids[i] if i < len(session_ids) else None
            try:
                if session_id:
                    session_id_str = str(session_id).strip()
                    session_id = int(session_id_str) if session_id_str else None
                else:
                    session_id = None
            except (TypeError, ValueError):
                session_id = None
            
            if session_id and session_id in existing_session_ids:
                # تحديث الجلسة الموجودة
                cur.execute(
                    "UPDATE course_sessions SET session_date = ?, start_time = ?, end_time = ?, room_id = ? WHERE id = ? AND course_id = ?",
                    (sd, st, en, rid, session_id, course_id),
                )
                updated_session_ids.add(session_id)
            else:
                # إضافة جلسة جديدة
                cur.execute(
                    "INSERT INTO course_sessions (course_id, session_date, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)",
                    (course_id, sd, st, en, rid),
                )
        
        # حذف الجلسات التي لم تعد موجودة في النموذج
        sessions_to_delete = existing_session_ids - updated_session_ids
        if sessions_to_delete:
            placeholders = ",".join("?" * len(sessions_to_delete))
            cur.execute(
                f"DELETE FROM course_sessions WHERE id IN ({placeholders}) AND course_id = ?",
                list(sessions_to_delete) + [course_id],
            )
        conn.commit()
        app.logger.info(f"Course {course_id} updated successfully. Updated sessions: {len(updated_session_ids)}, New sessions: {len(session_dates) - len(updated_session_ids)}, Deleted sessions: {len(sessions_to_delete)}")
    except Exception as e:
        conn.rollback()
        app.logger.exception("Course update failed")
        flash("حدث خطأ أثناء الحفظ. حاول مرة أخرى.", "error")
        return redirect(url_for("trainer_dashboard") + f"#section-create-course&edit={course_id}")
    finally:
        conn.close()
    flash("تم تحديث الدورة بنجاح.", "success")
    return redirect(url_for("trainer_dashboard") + "#section-my-courses")


@trainer_courses_bp.route("/courses/check-room", methods=["POST"])
@login_required
@trainer_required
def trainer_courses_check_room():
    """فحص تعارض جلسة/جلسات مع حجوزات القاعات (للاستدعاء عبر AJAX قبل الإرسال)."""
    ensure_course_sessions_table()
    ensure_rooms_table()
    data = request.get_json(force=True, silent=True) or {}
    sessions = data.get("sessions", [])
    if not sessions:
        return jsonify({"ok": True, "conflicts": []})
    conn = get_conn()
    cur = conn.cursor()
    conflicts = []
    for s in sessions:
        session_date = (s.get("session_date") or "").strip()
        start_time = (s.get("start_time") or "").strip()
        end_time = (s.get("end_time") or "").strip()
        room_id = s.get("room_id")
        if not session_date or not start_time or not end_time or not room_id:
            continue
        cur.execute("""
            SELECT cs.id, cs.session_date, cs.start_time, cs.end_time, cs.room_id, r.room_name, c.title, c.status
            FROM course_sessions cs
            JOIN courses c ON c.id = cs.course_id
            LEFT JOIN rooms r ON r.id = cs.room_id
            WHERE cs.room_id = ? AND cs.session_date = ? AND c.status IN ('pending','approved')
            AND (?) < cs.end_time AND (?) > cs.start_time
        """, (room_id, session_date, start_time, end_time))
        rows = cur.fetchall()
        for r in rows:
            conflicts.append({
                "room_id": room_id,
                "room_name": (r["room_name"] if r["room_name"] else None) or f"القاعة {room_id}",
                "session_date": session_date,
                "requested": {"start_time": start_time, "end_time": end_time},
                "existing": {"title": r["title"], "start_time": r["start_time"], "end_time": r["end_time"]},
            })
    conn.close()
    return jsonify({"ok": True, "conflicts": conflicts})


def _session_time_conflict(cur, room_id, session_date, start_time, end_time, exclude_session_id=None):
    """تحقق من تعارض وقت الجلسة مع أي جلسة أخرى في نفس القاعة ونفس التاريخ. تُرجع (True, رسالة) إن وُجد تعارض."""
    if not room_id or not session_date or not start_time or not end_time:
        return False, None
    session_date_str = (session_date or "")[:10]
    params = [room_id, session_date_str, start_time, end_time]
    sql = """
        SELECT 1 FROM course_sessions cs
        WHERE cs.room_id = ? AND date(cs.session_date) = date(?)
        AND ? < cs.end_time AND ? > cs.start_time
    """
    if exclude_session_id is not None:
        sql += " AND cs.id != ?"
        params.append(exclude_session_id)
    cur.execute(sql, params)
    if cur.fetchone():
        return True, "تعارض: القاعة محجوزة في هذا التوقيت."
    return False, None


@trainer_courses_bp.route("/courses/<int:course_id>/view")
@login_required
@trainer_required
def trainer_course_view(course_id):
    """صفحة تفاصيل الدورة للمدرب: عرض كامل مع تبويبات (ملفات، جلسات، المشتركين)."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_attachments_table()
    ensure_enrollments_table()
    ensure_rooms_table()
    ensure_categories_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """SELECT c.id, c.title, c.slug, c.short_description, c.full_description, c.thumbnail_path,
                  c.price, c.currency, c.start_date, c.end_date, c.status, c.capacity, c.level,
                  c.updated_at, c.category_id, c.room_id, c.tags_json,
                  cat.name AS category_name, r.room_name
           FROM courses c
           LEFT JOIN categories cat ON cat.id = c.category_id
           LEFT JOIN rooms r ON r.id = c.room_id
           WHERE c.id = ? AND c.trainer_id = ?""",
        (course_id, current_user.id),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return redirect(url_for("trainer_dashboard") + "#section-my-courses")
    cur.execute(
        "SELECT id, session_date, start_time, end_time, room_id FROM course_sessions WHERE course_id = ? ORDER BY session_date, start_time",
        (course_id,),
    )
    sessions_rows = cur.fetchall()
    cur.execute("SELECT id, filename, filepath, mime, size FROM attachments WHERE course_id = ? ORDER BY id", (course_id,))
    att_rows = cur.fetchall()
    cur.execute(
        """SELECT e.id, e.trainee_id, e.progress_percent, e.attendance_status, e.created_at, e.result,
                  COALESCE(e.booking_status, 'pending') AS booking_status,
                  u.name AS trainee_name, u.email AS trainee_email, u.phone AS trainee_phone
           FROM enrollments e
           JOIN users u ON u.id = e.trainee_id
           WHERE e.course_id = ? ORDER BY e.created_at DESC""",
        (course_id,),
    )
    enrolled_rows = cur.fetchall()
    cur.execute("SELECT r.room_name FROM rooms r WHERE r.id = ?", (row["room_id"],))
    default_room = cur.fetchone()
    cur.execute("SELECT id, room_name FROM rooms WHERE is_active = 1 ORDER BY room_name")
    rooms_rows = cur.fetchall()
    rooms = [{"id": r["id"], "room_name": r["room_name"] or ""} for r in rooms_rows]
    conn.close()
    enrolled = []
    for r in enrolled_rows:
        created_at_val = r["created_at"]
        enrolled_at_str = (created_at_val[:16] if created_at_val else "—")
        enrolled.append({
            "id": r["id"],
            "trainee_id": r["trainee_id"],
            "name": r["trainee_name"] or "—",
            "email": r["trainee_email"] or "—",
            "phone": r["trainee_phone"] or "—",
            "progress_percent": r["progress_percent"] or 0,
            "attendance_status": r["attendance_status"] or "pending",
            "enrolled_at": enrolled_at_str,
            "result": r["result"] if r["result"] else "",
            "booking_status": (r["booking_status"] if "booking_status" in r.keys() else None) or "pending",
        })
    room_ids = [s["room_id"] for s in sessions_rows if s["room_id"]]
    rooms_cache = {}
    if room_ids:
        conn2 = get_conn()
        cur2 = conn2.cursor()
        for rid in set(room_ids):
            cur2.execute("SELECT room_name FROM rooms WHERE id = ?", (rid,))
            r = cur2.fetchone()
            rooms_cache[rid] = r["room_name"] if r else ""
        conn2.close()
    sessions = []
    for s in sessions_rows:
        rid = s["room_id"]
        room_name = rooms_cache.get(rid, "") if rid else ""
        sessions.append({
            "id": s["id"],
            "session_date": (s["session_date"] or "")[:10],
            "start_time": s["start_time"],
            "end_time": s["end_time"],
            "room_id": rid,
            "room_name": room_name,
        })
    attachments = []
    for a in att_rows:
        fp = (a["filepath"] or "").replace("\\", "/")
        fn = fp.split("/")[-1] if fp else ""
        attachments.append({
            "id": a["id"],
            "filename": a["filename"] or fn or "ملف",
            "download_url": url_for("trainer_courses.trainer_course_download", course_id=course_id, file_id=a["id"]),
            "size": a["size"] or 0,
        })
    thumb = row["thumbnail_path"]
    thumb_url = ""
    if thumb:
        fn = thumb.split("/")[-1] if "/" in thumb else thumb
        thumb_url = url_for("serve_course_file", course_id=course_id, filename=fn)
    tags = []
    try:
        tags_json = row["tags_json"] if "tags_json" in row.keys() else None
        if tags_json:
            tags = json.loads(tags_json) if isinstance(tags_json, str) else tags_json
    except Exception:
        pass
    course = {
        "id": row["id"],
        "title": row["title"],
        "short_description": row["short_description"] or "",
        "full_description": row["full_description"] or "",
        "price": float(row["price"] or 0),
        "currency": row["currency"] or "KWD",
        "start_date": (row["start_date"] or "")[:10],
        "end_date": (row["end_date"] or "")[:10],
        "status": row["status"],
        "capacity": row["capacity"],
        "level": row["level"],
        "category_name": row["category_name"] or "",
        "room_name": row["room_name"] or (default_room["room_name"] if default_room else ""),
        "tags": tags,
        "thumbnail_url": thumb_url,
        "sessions": sessions,
        "attachments": attachments,
        "enrolled": enrolled,
    }
    end_d = (row["end_date"] or "")[:10]
    now_d = datetime.utcnow().strftime("%Y-%m-%d")
    course_ended = bool(end_d and end_d <= now_d)
    return render_template(
        "trainer/course_detail.html",
        course=course,
        course_ended=course_ended,
        rooms=rooms,
        csrf_token=get_csrf_token(),
    )


@trainer_courses_bp.route("/courses/<int:course_id>/download/<int:file_id>")
@login_required
@trainer_required
def trainer_course_download(course_id, file_id):
    """تحميل ملف مرفق من دورة يملكها المدرب."""
    ensure_attachments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    if not cur.fetchone():
        conn.close()
        return "Forbidden", 403
    cur.execute("SELECT id, filename, filepath FROM attachments WHERE id = ? AND course_id = ?", (file_id, course_id))
    a = cur.fetchone()
    conn.close()
    if not a:
        return "Not Found", 404
    rel = (a["filepath"] or "").replace("\\", "/").lstrip("/")
    fname = a["filename"] or os.path.basename(rel or "file")
    if not rel or not rel.startswith("uploads/"):
        rel = f"uploads/courses/{course_id}/{fname}"
    abs_path = os.path.join(BASE_DIR, rel)
    if not os.path.isfile(abs_path):
        return "Not Found", 404
    from flask import send_file
    return send_file(abs_path, as_attachment=True, download_name=fname, mimetype="application/octet-stream")


@trainer_courses_bp.route("/courses/<int:course_id>/attachments", methods=["POST"])
@login_required
@trainer_required
def trainer_course_add_attachment(course_id):
    """إضافة مرفق (ملف) للدورة — المدرب فقط."""
    if not check_csrf(request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_attachments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    f = request.files.get("file")
    if not f or not f.filename:
        conn.close()
        return jsonify({"ok": False, "error": "missing_file", "message": "لم يتم اختيار ملف."}), 400
    if not allowed_file(f.filename):
        conn.close()
        return jsonify({"ok": False, "error": "invalid_file", "message": "نوع الملف غير مسموح (مسموح: pdf, png, jpg, jpeg, zip)."}), 400
    upload_dir = os.path.join(UPLOAD_COURSES, str(course_id))
    os.makedirs(upload_dir, exist_ok=True)
    fn = secure_filename(f.filename)
    if not fn:
        fn = f"att_{secrets.token_hex(4)}.pdf"
    dest_path = os.path.join(upload_dir, fn)
    try:
        f.save(dest_path)
    except Exception as e:
        conn.close()
        app.logger.warning("Attachment save failed: %s", e)
        return jsonify({"ok": False, "error": "save_failed", "message": "فشل حفظ الملف."}), 500
    filepath = f"uploads/courses/{course_id}/{fn}"
    size = os.path.getsize(dest_path) if os.path.isfile(dest_path) else 0
    mime = (mimetypes.guess_type(fn)[0] or "application/octet-stream")
    cur.execute(
        "INSERT INTO attachments (course_id, filename, filepath, mime, size) VALUES (?, ?, ?, ?, ?)",
        (course_id, fn, filepath, mime, size),
    )
    conn.commit()
    aid = cur.lastrowid
    conn.close()
    download_url = url_for("trainer_courses.trainer_course_download", course_id=course_id, file_id=aid)
    return jsonify({
        "ok": True,
        "attachment": {"id": aid, "filename": fn, "download_url": download_url, "size": size},
    })


@trainer_courses_bp.route("/courses/<int:course_id>/attachments/<int:file_id>", methods=["DELETE"])
@login_required
@trainer_required
def trainer_course_delete_attachment(course_id, file_id):
    """حذف مرفق من الدورة — المدرب فقط."""
    if not check_csrf(request.headers.get("X-CSRF-Token", "")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_attachments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute("SELECT id, filepath FROM attachments WHERE id = ? AND course_id = ?", (file_id, course_id))
    a = cur.fetchone()
    if not a:
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    cur.execute("DELETE FROM attachments WHERE id = ? AND course_id = ?", (file_id, course_id))
    conn.commit()
    conn.close()
    rel = (a["filepath"] or "").replace("\\", "/").lstrip("/")
    if rel and rel.startswith("uploads/"):
        abs_path = os.path.join(BASE_DIR, rel)
        if os.path.isfile(abs_path):
            try:
                os.unlink(abs_path)
            except OSError:
                pass
    return jsonify({"ok": True})


@trainer_courses_bp.route("/courses/<int:course_id>/sessions", methods=["POST"])
@login_required
@trainer_required
def trainer_course_add_session(course_id):
    """إضافة جلسة للدورة مع التحقق من عدم التعارض مع أي جلسة أخرى في نفس القاعة والتاريخ."""
    if not check_csrf(request.headers.get("X-CSRF-Token", "")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    data = request.get_json(silent=True) or {}
    session_date = (data.get("session_date") or "").strip()[:10]
    start_time = (data.get("start_time") or "").strip()
    end_time = (data.get("end_time") or "").strip()
    try:
        room_id = int(data.get("room_id")) if data.get("room_id") is not None else None
    except (TypeError, ValueError):
        room_id = None
    if not session_date or not start_time or not end_time or not room_id:
        return jsonify({"ok": False, "error": "invalid_params", "message": "بيانات الجلسة ناقصة."}), 400
    ensure_course_sessions_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    conflict, msg = _session_time_conflict(cur, room_id, session_date, start_time, end_time, exclude_session_id=None)
    if conflict:
        conn.close()
        return jsonify({"ok": False, "error": "conflict", "message": msg}), 409
    cur.execute(
        "INSERT INTO course_sessions (course_id, session_date, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)",
        (course_id, session_date, start_time, end_time, room_id),
    )
    conn.commit()
    sid = cur.lastrowid
    cur.execute("SELECT room_name FROM rooms WHERE id = ?", (room_id,))
    r = cur.fetchone()
    room_name = (r["room_name"] if r else "") or ""
    conn.close()
    return jsonify({
        "ok": True,
        "session": {
            "id": sid,
            "session_date": session_date,
            "start_time": start_time,
            "end_time": end_time,
            "room_id": room_id,
            "room_name": room_name,
        },
    })


@trainer_courses_bp.route("/courses/<int:course_id>/sessions/<int:session_id>", methods=["PUT"])
@login_required
@trainer_required
def trainer_course_edit_session(course_id, session_id):
    """تعديل جلسة مع التحقق من عدم التعارض (مع استثناء الجلسة الحالية)."""
    if not check_csrf(request.headers.get("X-CSRF-Token", "")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    data = request.get_json(silent=True) or {}
    session_date = (data.get("session_date") or "").strip()[:10]
    start_time = (data.get("start_time") or "").strip()
    end_time = (data.get("end_time") or "").strip()
    try:
        room_id = int(data.get("room_id")) if data.get("room_id") is not None else None
    except (TypeError, ValueError):
        room_id = None
    if not session_date or not start_time or not end_time or not room_id:
        return jsonify({"ok": False, "error": "invalid_params", "message": "بيانات الجلسة ناقصة."}), 400
    ensure_course_sessions_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM course_sessions WHERE id = ? AND course_id = ?", (session_id, course_id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    cur.execute("SELECT id FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    conflict, msg = _session_time_conflict(cur, room_id, session_date, start_time, end_time, exclude_session_id=session_id)
    if conflict:
        conn.close()
        return jsonify({"ok": False, "error": "conflict", "message": msg}), 409
    cur.execute(
        "UPDATE course_sessions SET session_date = ?, start_time = ?, end_time = ?, room_id = ? WHERE id = ? AND course_id = ?",
        (session_date, start_time, end_time, room_id, session_id, course_id),
    )
    conn.commit()
    cur.execute("SELECT room_name FROM rooms WHERE id = ?", (room_id,))
    r = cur.fetchone()
    room_name = (r["room_name"] if r else "") or ""
    conn.close()
    return jsonify({
        "ok": True,
        "session": {
            "id": session_id,
            "session_date": session_date,
            "start_time": start_time,
            "end_time": end_time,
            "room_id": room_id,
            "room_name": room_name,
        },
    })


@trainer_courses_bp.route("/courses/<int:course_id>/sessions/<int:session_id>", methods=["DELETE"])
@login_required
@trainer_required
def trainer_course_delete_session(course_id, session_id):
    """حذف جلسة — ممنوع إذا كانت مرتبطة بسجلات حضور."""
    if not check_csrf(request.headers.get("X-CSRF-Token", "")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    ensure_course_sessions_table()
    ensure_attendance_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM course_sessions WHERE id = ? AND course_id = ?", (session_id, course_id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    cur.execute("SELECT id FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute("SELECT 1 FROM attendance WHERE session_id = ? LIMIT 1", (session_id,))
    if cur.fetchone():
        conn.close()
        return jsonify({
            "ok": False,
            "error": "has_attendance",
            "message": "لا يمكن حذف الجلسة لأنها مرتبطة بسجلات حضور.",
        }), 400
    cur.execute("DELETE FROM course_sessions WHERE id = ? AND course_id = ?", (session_id, course_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@trainer_courses_bp.route("/courses/<int:course_id>/enrollment-result", methods=["POST"])
@login_required
@trainer_required
def trainer_update_enrollment_result(course_id):
    """تحديث نتيجة المتدرب (اجتاز / لم يجتاز) — يعمل فقط بعد انتهاء الدورة."""
    ensure_courses_schema()
    ensure_enrollments_table()
    if not check_csrf(request.headers.get("X-CSRF-Token", "")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, end_date FROM courses WHERE id = ? AND trainer_id = ?", (course_id, current_user.id))
    course_row = cur.fetchone()
    if not course_row:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    end_date = (course_row["end_date"] or "")[:10]
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    if not end_date or end_date > now_date:
        conn.close()
        return jsonify({"ok": False, "error": "course_not_ended", "message": "لا يمكن تحديث النتائج قبل انتهاء الدورة."}), 400
    data = request.get_json(silent=True) or {}
    enrollment_id = data.get("enrollment_id")
    result_val = data.get("result", "").strip()
    if not enrollment_id or result_val not in ("passed", "failed", ""):
        conn.close()
        return jsonify({"ok": False, "error": "invalid_params"}), 400
    final_result = result_val if result_val else None
    cur.execute(
        "UPDATE enrollments SET result = ? WHERE id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
        (final_result, enrollment_id, course_id),
    )
    conn.commit()
    updated = cur.rowcount
    conn.close()
    if updated == 0:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "result": final_result})


@trainer_courses_bp.route("/calendar")
@login_required
@trainer_required
def trainer_calendar():
    """إعادة توجيه إلى لوحة المدرب مع قسم التقويم."""
    return redirect(url_for("trainer_dashboard") + "#section-calendar")


@trainer_courses_bp.route("/api/events")
@login_required
@trainer_required
def trainer_api_events():
    """أحداث التقويم (جميع دورات المدربين وجلساتها) لـ FullCalendar — جلسات المدرب الحالي قابلة للتعديل، والآخرون للعرض فقط."""
    ensure_course_sessions_table()
    ensure_rooms_color_hex()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT cs.id, cs.course_id, cs.session_date, cs.start_time, cs.end_time, cs.room_id,
               c.title, c.trainer_id, u.name AS trainer_name, r.room_name, r.color_hex
        FROM course_sessions cs
        JOIN courses c ON c.id = cs.course_id
        LEFT JOIN users u ON u.id = c.trainer_id
        LEFT JOIN rooms r ON r.id = cs.room_id
        WHERE c.status IN ('pending','approved')
        ORDER BY cs.session_date, cs.start_time
    """)
    events = []
    for r in cur.fetchall():
        color = r["color_hex"] if r["color_hex"] else "#3B82F6"
        start_dt = f"{r['session_date']}T{r['start_time']}"
        end_dt = f"{r['session_date']}T{r['end_time']}"
        is_own = r["trainer_id"] == current_user.id
        base_title = (r["title"] or "") + (" (" + (r["room_name"] or "") + ")" if r["room_name"] else "")
        if not is_own and (r["trainer_name"] or "").strip():
            base_title += " — مدرب: " + (r["trainer_name"] or "")
        ev = {
            "id": f"session-{r['id']}",
            "title": base_title,
            "start": start_dt,
            "end": end_dt,
            "backgroundColor": color,
            "editable": is_own,
            "extendedProps": {
                "sessionId": r["id"],
                "courseId": r["course_id"],
                "roomId": r["room_id"],
                "trainerId": r["trainer_id"],
                "trainerName": r["trainer_name"] or "",
            },
        }
        if not is_own:
            ev["classNames"] = ["fc-event-other-trainer"]
        events.append(ev)
    conn.close()
    return jsonify(events)


@trainer_courses_bp.route("/session/<int:session_id>/move", methods=["PUT", "POST"])
@login_required
@trainer_required
def trainer_session_move(session_id):
    """نقل جلسة (تغيير وقت/قاعة) مع التحقق من التعارض — يُستدعى من Drag&Drop."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    data = request.get_json(force=True, silent=True) or request.form
    new_date = (data.get("session_date") or data.get("date") or "").strip()
    new_start = (data.get("start_time") or data.get("start") or "").strip()
    new_end = (data.get("end_time") or data.get("end") or "").strip()
    new_room_id = data.get("room_id")
    if not new_date or not new_start or not new_end:
        return jsonify({"ok": False, "error": "missing", "message": "التاريخ والوقت مطلوبان."}), 400
    try:
        new_room_id = int(new_room_id) if new_room_id else None
    except (TypeError, ValueError):
        new_room_id = None
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT cs.id, cs.course_id, c.trainer_id FROM course_sessions cs JOIN courses c ON c.id = cs.course_id WHERE cs.id = ?", (session_id,))
    row = cur.fetchone()
    if not row or row["trainer_id"] != current_user.id:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute("""
        SELECT cs.id FROM course_sessions cs
        JOIN courses c ON c.id = cs.course_id
        WHERE cs.room_id = ? AND cs.session_date = ? AND cs.id != ? AND c.status IN ('pending','approved')
        AND (?) < cs.end_time AND (?) > cs.start_time
    """, (new_room_id, new_date, session_id, new_start, new_end))
    if cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "conflict", "message": "تعارض مع حجز آخر في هذه القاعة."}), 409
    cur.execute(
        "UPDATE course_sessions SET session_date = ?, start_time = ?, end_time = ?, room_id = ? WHERE id = ?",
        (new_date, new_start, new_end, new_room_id, session_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تم نقل الجلسة."})


app.register_blueprint(trainer_courses_bp)


# -----------------------------------------------------------------------------
# API: دورات المدرب — قائمة، فلاتر، إجراءات (للقسم "دوراتي" في لوحة المدرب)
# -----------------------------------------------------------------------------
def _course_display_status(row, now_date):
    """حساب حالة العرض: pending_review, draft, approved_not_started, active, ended."""
    status = (row.get("status") or "draft").lower()
    start_date = (row.get("start_date") or "")[:10] if row.get("start_date") else ""
    end_date = (row.get("end_date") or "")[:10] if row.get("end_date") else ""
    if status == "pending":
        return "pending_review"
    if status == "rejected":
        return "rejected"
    if status == "draft":
        return "draft"
    if start_date and now_date < start_date:
        return "approved_not_started"
    if end_date and now_date > end_date:
        return "ended"
    if start_date and end_date and start_date <= now_date <= end_date:
        return "active"
    if start_date and now_date < start_date:
        return "approved_not_started"
    return "active"


@app.route("/api/trainer/courses")
@login_required
@trainer_required
def api_trainer_courses():
    """GET قائمة دورات المدرب مع فلاتر، ترتيب، وترقيم."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_enrollments_table()
    ensure_rooms_table()
    ensure_categories_table()
    conn = get_conn()
    cur = conn.cursor()
    search = (request.args.get("search") or "").strip()
    status_filter = request.args.get("status", "").strip().lower()
    category_id = request.args.get("category_id", type=int)
    room_id = request.args.get("room_id", type=int)
    date_from = request.args.get("date_from", "").strip()[:10]
    date_to = request.args.get("date_to", "").strip()[:10]
    price_filter = request.args.get("price", "").strip().lower()
    price_min = request.args.get("price_min", type=float)
    price_max = request.args.get("price_max", type=float)
    level = request.args.get("level", "").strip()
    sort_by = request.args.get("sort_by", "start_date") or "start_date"
    order = request.args.get("order", "desc").lower() or "desc"
    if order not in ("asc", "desc"):
        order = "desc"
    sort_cols = {"start_date": "c.start_date", "created_at": "c.created_at", "price": "c.price", "title": "c.title"}
    sort_col = sort_cols.get(sort_by, "c.start_date")
    page = max(1, request.args.get("page", type=int) or 1)
    per_page = min(50, max(1, request.args.get("per_page", type=int) or 12))
    offset = (page - 1) * per_page

    where_parts = ["c.trainer_id = ?"]
    params = [current_user.id]
    if search:
        where_parts.append("(c.title LIKE ? OR c.short_description LIKE ? OR c.tags_json LIKE ?)")
        q = f"%{search}%"
        params.extend([q, q, q])
    if status_filter and status_filter != "all":
        if status_filter == "active":
            where_parts.append("c.status = 'approved' AND date(c.start_date) <= date('now') AND date(c.end_date) >= date('now')")
        elif status_filter == "not_started":
            where_parts.append("date(c.start_date) > date('now')")
        elif status_filter == "ended":
            where_parts.append("date(c.end_date) < date('now')")
        elif status_filter == "pending_review":
            where_parts.append("c.status = 'pending'")
        elif status_filter == "approved":
            where_parts.append("c.status = 'approved'")
        elif status_filter == "draft":
            where_parts.append("c.status = 'draft'")
    if category_id:
        where_parts.append("c.category_id = ?")
        params.append(category_id)
    if room_id:
        where_parts.append("c.room_id = ?")
        params.append(room_id)
    if date_from:
        where_parts.append("date(c.start_date) >= ?")
        params.append(date_from)
    if date_to:
        where_parts.append("date(c.end_date) <= ?")
        params.append(date_to)
    if level:
        where_parts.append("c.level = ?")
        params.append(level)
    if price_filter == "free":
        where_parts.append("(c.price IS NULL OR c.price = 0)")
    elif price_filter == "paid":
        where_parts.append("(c.price IS NOT NULL AND c.price > 0)")
    if price_min is not None:
        where_parts.append("(c.price IS NOT NULL AND c.price >= ?)")
        params.append(price_min)
    if price_max is not None:
        where_parts.append("(c.price IS NOT NULL AND c.price <= ?)")
        params.append(price_max)

    where_sql = " AND ".join(where_parts)
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    cur.execute(
        f"""SELECT c.id, c.title, c.slug, c.short_description, c.thumbnail_path, c.price, c.currency,
                   c.start_date, c.end_date, c.status, c.capacity, c.level, c.updated_at, c.created_at,
                   c.category_id, c.room_id, c.tags_json, cat.name AS category_name, r.room_name
            FROM courses c
            LEFT JOIN categories cat ON cat.id = c.category_id
            LEFT JOIN rooms r ON r.id = c.room_id
            WHERE {where_sql}
            ORDER BY {sort_col} {order}
            LIMIT ? OFFSET ?""",
        params + [per_page + 1, offset],
    )
    rows = cur.fetchall()
    has_more = len(rows) > per_page
    rows = rows[:per_page]
    course_ids = [r["id"] for r in rows]
    enrolled_counts = {}
    if course_ids:
        placeholders = ",".join("?" * len(course_ids))
        cur.execute(
            f"SELECT course_id, COUNT(*) AS cnt FROM enrollments WHERE course_id IN ({placeholders}) AND COALESCE(booking_status, 'pending') != 'cancelled' GROUP BY course_id",
            course_ids,
        )
        for r in cur.fetchall():
            enrolled_counts[r["course_id"]] = r["cnt"]
    sessions_counts = {}
    if course_ids:
        placeholders = ",".join("?" * len(course_ids))
        cur.execute(
            f"SELECT course_id, COUNT(*) AS cnt FROM course_sessions WHERE course_id IN ({placeholders}) GROUP BY course_id",
            course_ids,
        )
        for r in cur.fetchall():
            sessions_counts[r["course_id"]] = r["cnt"]
    cur.execute(
        f"SELECT COUNT(*) AS total FROM courses c WHERE {where_sql}",
        params,
    )
    total = cur.fetchone()["total"]
    conn.close()

    base_url = request.url_root.rstrip("/")
    courses = []
    for r in rows:
        thumb_url = None
        if r["thumbnail_path"]:
            parts = (r["thumbnail_path"] or "").replace("\\", "/").split("/")
            if len(parts) >= 2:
                thumb_url = f"{base_url}/uploads/courses/{r['id']}/{parts[-1]}"
            else:
                thumb_url = f"{base_url}/uploads/courses/{r['id']}/{(r['thumbnail_path'] or '').split('/')[-1]}"
        tags = []
        try:
            if r["tags_json"]:
                tags = json.loads(r["tags_json"]) if isinstance(r["tags_json"], str) else (r["tags_json"] or [])
        except Exception:
            pass
        row_dict = dict(r)
        display_status = _course_display_status(row_dict, now_date)
        courses.append({
            "id": r["id"],
            "title": r["title"],
            "slug": r["slug"] or "",
            "short_description": (r["short_description"] or "")[:200],
            "thumbnail_url": thumb_url,
            "price": float(r["price"] or 0),
            "currency": r["currency"] or "KWD",
            "start_date": (r["start_date"] or "")[:10],
            "end_date": (r["end_date"] or "")[:10],
            "status": r["status"] or "draft",
            "display_status": display_status,
            "sessions_count": sessions_counts.get(r["id"], 0),
            "enrolled_count": enrolled_counts.get(r["id"], 0),
            "capacity": r["capacity"] or 0,
            "category": r["category_name"] or "",
            "category_id": r["category_id"],
            "room_name": r["room_name"] or "",
            "room_id": r["room_id"],
            "tags": tags,
            "level": r["level"] or "",
            "last_updated": (r["updated_at"] or r["created_at"] or "")[:19],
        })
    return jsonify({
        "courses": courses,
        "total": total,
        "page": page,
        "per_page": per_page,
        "has_more": has_more,
    })


@app.route("/api/trainer/attendance/courses")
@login_required
@trainer_required
def api_trainer_attendance_courses():
    """دورات المدرب التي تحتوي على جلسات (للاستخدام في شاشة تسجيل الحضور)."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT DISTINCT c.id, c.title
        FROM courses c
        JOIN course_sessions cs ON cs.course_id = c.id
        WHERE c.trainer_id = ?
        ORDER BY date(c.start_date) DESC, c.title
        """,
        (current_user.id,),
    )
    courses = [{"id": r["id"], "title": r["title"] or ""} for r in cur.fetchall()]
    conn.close()
    return jsonify({"ok": True, "courses": courses})


@app.route("/api/trainer/attendance/sessions")
@login_required
@trainer_required
def api_trainer_attendance_sessions():
    """الجلسات (course_sessions) لدورة يملكها المدرب."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    course_id = request.args.get("course_id", type=int)
    if not course_id:
        return jsonify({"ok": False, "error": "missing_course"}), 400
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id FROM courses WHERE id = ? AND trainer_id = ?",
        (course_id, current_user.id),
    )
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute(
        """
        SELECT id, session_date, start_time, end_time
        FROM course_sessions
        WHERE course_id = ?
        ORDER BY session_date, start_time
        """,
        (course_id,),
    )
    sessions = [
        {
            "id": r["id"],
            "session_date": (r["session_date"] or "")[:10],
            "start_time": r["start_time"],
            "end_time": r["end_time"],
        }
        for r in cur.fetchall()
    ]
    conn.close()
    return jsonify({"ok": True, "sessions": sessions})


@app.route("/api/trainer/attendance/trainees")
@login_required
@trainer_required
def api_trainer_attendance_trainees():
    """قائمة المتدربين المسجلين في دورة + حالة حضورهم للتاريخ المختار (من قائمة الجلسة/التاريخ)."""
    ensure_enrollments_table()
    ensure_attendance_table()
    ensure_courses_schema()
    ensure_course_sessions_table()
    course_id = request.args.get("course_id", type=int)
    session_date = (request.args.get("session_date") or "").strip()[:10]
    if not course_id or not session_date:
        return jsonify({"ok": False, "error": "missing_params"}), 400
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, trainer_id FROM courses WHERE id = ? AND trainer_id = ?",
        (course_id, current_user.id),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute(
        """
        SELECT e.trainee_id AS user_id,
               u.name,
               a.attended,
               a.checked_at
        FROM enrollments e
        JOIN users u ON u.id = e.trainee_id
        LEFT JOIN (
            SELECT user_id, MAX(attended) AS attended, MAX(checked_at) AS checked_at
            FROM attendance
            WHERE course_id = ? AND session_date = ?
            GROUP BY user_id
        ) a ON a.user_id = e.trainee_id
        WHERE e.course_id = ? AND COALESCE(e.booking_status, 'pending') != 'cancelled'
        ORDER BY u.name
        """,
        (course_id, session_date, course_id),
    )
    trainees = []
    for r in cur.fetchall():
        trainees.append(
            {
                "user_id": r["user_id"],
                "name": r["name"] or "",
                "attended": bool(r["attended"]) if r["attended"] is not None else False,
                "checked_at": (r["checked_at"] or "")[:19] if r["checked_at"] else None,
            }
        )
    conn.close()
    return jsonify({"ok": True, "trainees": trainees})


@app.route("/api/trainer/attendance/save", methods=["POST"])
@login_required
@trainer_required
def api_trainer_attendance_save():
    """حفظ حضور المتدربين لجلسة معيّنة (للمدرب فقط على دوراته)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    data = request.get_json(silent=True) or request.form
    try:
        course_id = int(data.get("course_id") or 0)
    except (TypeError, ValueError):
        course_id = 0
    session_date = (data.get("session_date") or "").strip()[:10]
    attendees = data.get("attendees") or []
    try:
        attendees_ids = {int(x) for x in attendees}
    except (TypeError, ValueError):
        attendees_ids = set()
    if not course_id or not session_date:
        return jsonify({"ok": False, "error": "missing_params"}), 400
    ensure_enrollments_table()
    ensure_attendance_table()
    ensure_courses_schema()
    ensure_course_sessions_table()
    conn = get_conn()
    cur = conn.cursor()
    # تحقق من ملكية الدورة وأن التاريخ يخص جلسة فيها
    cur.execute(
        "SELECT id, trainer_id FROM courses WHERE id = ? AND trainer_id = ?",
        (course_id, current_user.id),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute(
        "SELECT id FROM course_sessions WHERE course_id = ? AND date(session_date) = ? ORDER BY start_time LIMIT 1",
        (course_id, session_date),
    )
    first_session = cur.fetchone()
    session_id = first_session["id"] if first_session else None
    # احصل على المتدربين المسجلين في الدورة (غير الملغى فقط)
    cur.execute(
        "SELECT trainee_id FROM enrollments WHERE course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
        (course_id,),
    )
    enrolled_ids = [r["trainee_id"] for r in cur.fetchall()]
    if not enrolled_ids:
        conn.close()
        return jsonify({"ok": True, "updated": 0, "message": "لا يوجد متدربون مسجلون في هذه الدورة."})
    # الحضور الحالي للدورة في هذا التاريخ (مفتاح: course_id, session_date, user_id)
    cur.execute(
        "SELECT user_id FROM attendance WHERE course_id = ? AND session_date = ?",
        (course_id, session_date),
    )
    existing = {r["user_id"] for r in cur.fetchall()}
    for uid in enrolled_ids:
        attended_flag = 1 if uid in attendees_ids else 0
        if uid in existing:
            cur.execute(
                "UPDATE attendance SET attended = ?, checked_at = CURRENT_TIMESTAMP WHERE course_id = ? AND session_date = ? AND user_id = ?",
                (attended_flag, course_id, session_date, uid),
            )
        else:
            cur.execute(
                "INSERT INTO attendance (course_id, session_date, session_id, user_id, attended, checked_at) VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
                (course_id, session_date, session_id, uid, attended_flag),
            )
    # بعد حفظ الحضور، قم بتحديث نسبة التقدم لكل المتدربين في هذه الدورة
    _recalculate_course_progress(conn, course_id)
    conn.commit()
    conn.close()
    return jsonify(
        {
            "ok": True,
            "updated": len(enrolled_ids),
            "present": len(attendees_ids & set(enrolled_ids)),
            "message": "تم تسجيل الحضور بنجاح.",
        }
    )


@app.route("/api/trainer/courses/<int:course_id>/status", methods=["POST"])
@login_required
@trainer_required
def api_trainer_course_status(course_id):
    """تغيير حالة الدورة (draft / pending)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    data = request.get_json(silent=True) or request.form
    new_status = (data.get("status") or "").strip().lower()
    if new_status not in ("draft", "pending"):
        return jsonify({"ok": False, "error": "invalid_status"}), 400
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, trainer_id, updated_at FROM courses WHERE id = ?", (course_id,))
    row = cur.fetchone()
    if not row or row["trainer_id"] != current_user.id:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    cur.execute(
        "UPDATE courses SET status = ?, updated_at = ? WHERE id = ?",
        (new_status, datetime.utcnow().isoformat(), course_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "status": new_status, "message": "تم تحديث الحالة."})


@app.route("/api/trainer/courses/<int:course_id>/end", methods=["POST"])
@login_required
@trainer_required
def api_trainer_course_end(course_id):
    """تعيين الدورة كمنتهية عبر تحديث end_date."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, trainer_id, status FROM courses WHERE id = ?", (course_id,))
    row = cur.fetchone()
    if not row or row["trainer_id"] != current_user.id:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    if (row["status"] or "").lower() != "approved":
        conn.close()
        return jsonify({"ok": False, "error": "invalid_status", "message": "يمكن إنهاء الدورات الموافق عليها فقط."}), 400
    today = datetime.utcnow().strftime("%Y-%m-%d")
    cur.execute(
        "UPDATE courses SET end_date = ?, updated_at = ? WHERE id = ?",
        (today, datetime.utcnow().isoformat(), course_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "تم إنهاء الدورة."})


@app.route("/api/trainer/courses/<int:course_id>/duplicate", methods=["POST"])
@login_required
@trainer_required
def api_trainer_course_duplicate(course_id):
    """نسخ الدورة إلى دورة جديدة بعنوان (نسخة)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, title, slug, short_description, full_description, category_id, room_id, price, currency, capacity, level, tags_json, status, start_date, end_date FROM courses WHERE id = ? AND trainer_id = ?",
        (course_id, current_user.id),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    new_title = (row["title"] or "") + " (نسخة)"
    slug_base = _slugify(new_title)
    cur.execute("SELECT id FROM courses WHERE slug = ? OR slug LIKE ?", (slug_base, slug_base + "-%"))
    existing = cur.fetchall()
    new_slug = slug_base if not existing else f"{slug_base}-{len(existing) + 1}"
    cur.execute(
        """INSERT INTO courses (title, slug, short_description, full_description, trainer_id, category_id, room_id, price, currency, capacity, level, thumbnail_path, attachments_json, tags_json, status, start_date, end_date, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?)""",
        (
            new_title, new_slug, row["short_description"], row["full_description"], current_user.id,
            row["category_id"], row["room_id"], row["price"] or 0, row["currency"] or "KWD", row["capacity"] or 0,
            row["level"], row["thumbnail_path"], row["attachments_json"], row["tags_json"],
            row["start_date"], row["end_date"], datetime.utcnow().isoformat(),
        ),
    )
    new_id = cur.lastrowid
    cur.execute("SELECT id, session_date, start_time, end_time, room_id FROM course_sessions WHERE course_id = ?", (course_id,))
    for s in cur.fetchall():
        cur.execute(
            "INSERT INTO course_sessions (course_id, session_date, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)",
            (new_id, s["session_date"], s["start_time"], s["end_time"], s["room_id"]),
        )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "id": new_id, "message": "تم نسخ الدورة."})


@app.route("/api/trainer/courses/<int:course_id>", methods=["DELETE"])
@login_required
@trainer_required
def api_trainer_course_delete(course_id):
    """حذف الدورة (المدرب المالك فقط)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, trainer_id, title, start_date FROM courses WHERE id = ?", (course_id,))
    row = cur.fetchone()
    if not row or row["trainer_id"] != current_user.id:
        conn.close()
        return jsonify({"ok": False, "error": "forbidden"}), 403
    # منع الحذف بعد بدء الدورة
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    start_date = (row["start_date"] or "")[:10] if row["start_date"] else ""
    if start_date and start_date <= now_date:
        conn.close()
        return jsonify({"ok": False, "error": "started", "message": "لا يمكن حذف الدورة بعد بدء الدورة."}), 409
    cur.execute("DELETE FROM course_sessions WHERE course_id = ?", (course_id,))
    cur.execute("DELETE FROM enrollments WHERE course_id = ?", (course_id,))
    ensure_attendance_table()
    cur.execute("DELETE FROM attendance WHERE course_id = ?", (course_id,))
    ensure_attachments_table()
    cur.execute("DELETE FROM attachments WHERE course_id = ?", (course_id,))
    cur.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    conn.commit()
    conn.close()
    course_upload_dir = os.path.join(UPLOAD_COURSES, str(course_id))
    if os.path.isdir(course_upload_dir):
        try:
            shutil.rmtree(course_upload_dir)
        except OSError:
            pass
    if current_user.role == "admin":
        audit_log_action("course_delete", "course", course_id, details=row["title"])
    return jsonify({"ok": True, "message": "تم حذف الدورة وجميع البيانات المرتبطة بها."})


@app.route("/api/trainer/courses/<int:course_id>/detail")
@login_required
@trainer_required
def api_trainer_course_detail(course_id):
    """تفاصيل دورة واحدة (للمodal عرض)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """SELECT c.id, c.title, c.slug, c.short_description, c.full_description, c.thumbnail_path, c.price, c.currency,
                  c.start_date, c.end_date, c.status, c.capacity, c.level, c.updated_at, c.category_id, c.room_id, c.tags_json, c.attendance_method,
                  cat.name AS category_name, r.room_name
           FROM courses c
           LEFT JOIN categories cat ON cat.id = c.category_id
           LEFT JOIN rooms r ON r.id = c.room_id
           WHERE c.id = ? AND c.trainer_id = ?""",
        (course_id, current_user.id),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    cur.execute("SELECT id, session_date, start_time, end_time, room_id FROM course_sessions WHERE course_id = ? ORDER BY session_date, start_time", (course_id,))
    sessions = [dict(s) for s in cur.fetchall()]
    cur.execute("SELECT COUNT(*) AS cnt FROM enrollments WHERE course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (course_id,))
    enrolled = cur.fetchone()["cnt"]
    conn.close()
    tags = []
    try:
        tags_json = row["tags_json"] if "tags_json" in row.keys() else None
        if tags_json:
            tags = json.loads(tags_json) if isinstance(tags_json, str) else tags_json
    except Exception:
        pass
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    display_status = _course_display_status(dict(row), now_date)
    return jsonify({
        "ok": True,
        "course": {
            "id": row["id"],
            "title": row["title"],
            "slug": row["slug"],
            "short_description": row["short_description"],
            "full_description": row["full_description"],
            "price": float(row["price"] or 0),
            "currency": row["currency"] or "KWD",
            "start_date": (row["start_date"] or "")[:10],
            "end_date": (row["end_date"] or "")[:10],
            "status": row["status"],
            "display_status": display_status,
            "capacity": row["capacity"],
            "enrolled_count": enrolled,
            "sessions": sessions,
            "category_id": row["category_id"],
            "category_name": row["category_name"],
            "room_id": row["room_id"],
            "room_name": row["room_name"],
            "level": row["level"],
            "attendance_method": row["attendance_method"] or "",
            "tags": tags,
            "last_updated": (row["updated_at"] or "")[:19],
        },
    })


# -----------------------------------------------------------------------------
# Admin: دورات معلقة — عرض، موافقة، رفض
# -----------------------------------------------------------------------------
@app.route("/admin/pending-courses")
@login_required
@admin_required
def admin_pending_courses():
    """إعادة توجيه إلى لوحة التحكم مع قسم الدورات المعلقة."""
    return redirect(url_for("admin_dashboard") + "#section-pending-courses")


@app.route("/admin/course/approve/<int:course_id>", methods=["POST"])
@login_required
@admin_required
def admin_course_approve(course_id):
    """موافقة على الدورة وإشعار المدرب بالبريد."""
    if not check_csrf(request.form.get("csrf_token")):
        flash("طلب غير صالح.", "error")
        return redirect(url_for("admin_dashboard") + "#section-pending-courses")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, title, trainer_id FROM courses WHERE id = ? AND status = 'pending'", (course_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الدورة غير موجودة أو تمت مراجعتها.", "error")
        return redirect(url_for("admin_dashboard") + "#section-pending-courses")
    cur.execute("SELECT name, email FROM users WHERE id = ?", (row["trainer_id"],))
    trainer = cur.fetchone()
    cur.execute("UPDATE courses SET status = 'approved', updated_at = ? WHERE id = ?", (datetime.utcnow().isoformat(), course_id))
    conn.commit()
    conn.close()
    if trainer:
        send_mail(trainer["email"], "تمت الموافقة على دورتك — عالم النخبة", f"مرحباً {trainer['name']}، تمت الموافقة على دورتك «{row['title']}».")
    audit_log_action("course_approve", "course", course_id)
    flash("تمت الموافقة على الدورة وإرسال الإشعار للمدرب.", "success")
    return redirect(url_for("admin_dashboard") + "#section-pending-courses")


@app.route("/admin/course/reject/<int:course_id>", methods=["POST"])
@login_required
@admin_required
def admin_course_reject(course_id):
    """رفض الدورة مع سبب وإشعار المدرب."""
    if not check_csrf(request.form.get("csrf_token")):
        flash("طلب غير صالح.", "error")
        return redirect(url_for("admin_dashboard") + "#section-pending-courses")
    reason = (request.form.get("reason") or "").strip()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, title, trainer_id FROM courses WHERE id = ? AND status = 'pending'", (course_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الدورة غير موجودة أو تمت مراجعتها.", "error")
        return redirect(url_for("admin_dashboard") + "#section-pending-courses")
    cur.execute("SELECT name, email FROM users WHERE id = ?", (row["trainer_id"],))
    trainer = cur.fetchone()
    cur.execute("UPDATE courses SET status = 'rejected', updated_at = ? WHERE id = ?", (datetime.utcnow().isoformat(), course_id))
    conn.commit()
    conn.close()
    if trainer:
        send_mail(trainer["email"], "إشعار بخصوص دورتك — عالم النخبة", f"مرحباً {trainer['name']}، للأسف تم رفض دورتك «{row['title']}». السبب: {reason or 'لم يحدد.'}")
    audit_log_action("course_reject", "course", course_id, details=reason)
    flash("تم رفض الدورة وإرسال الإشعار للمدرب.", "success")
    return redirect(url_for("admin_dashboard") + "#section-pending-courses")


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def allowed_file(filename, pdf_only=False):
    ext = (filename.rsplit(".", 1)[-1].lower() if "." in filename else "")
    if pdf_only:
        return ext == "pdf"
    return ext in ALLOWED_EXTENSIONS


def send_mail(to, subject, body):
    try:
        msg = Message(subject, recipients=[to], body=body)
        mail.send(msg)
    except Exception as e:
        app.logger.warning("Mail send failed: %s", e)


def generate_otp():
    """توليد كود OTP عشوائي مكون من 4 أرقام."""
    import random
    return ''.join([str(random.randint(0, 9)) for _ in range(4)])


def send_otp_email(to_email, otp_code):
    """إرسال كود التحقق OTP للبريد الإلكتروني."""
    subject = "كود التحقق - عالم النخبة للتطوير والتدريب"
    body = f"""مرحباً،

كود التحقق الخاص بك هو: {otp_code}

هذا الكود صالح لمدة 5 دقائق فقط.

إذا لم تطلب هذا الكود، يرجى تجاهل هذه الرسالة.

مع تحيات،
فريق عالم النخبة للتطوير والتدريب
"""
    try:
        msg = Message(subject, recipients=[to_email], body=body)
        mail.send(msg)
        return True
    except Exception as e:
        app.logger.warning("OTP email send failed: %s", e)
        return False


def send_certificate_email(to_email, trainee_name, course_title, pdf_path, pdf_filename):
    """إرسال بريد للمتدرب يحتوي على شهادته مرفقة (PDF)."""
    if not to_email or not to_email.strip():
        return
    to_email = to_email.strip()
    subject = "شهادتك من مركز التدريب — " + (course_title or "دورة تدريبية")
    body = "مرحباً " + (trainee_name or "المتدرب") + "،\n\nتم إصدار شهادتك لدورة: " + (course_title or "دورة تدريبية") + ".\nالمرفق يحتوي على نسخة PDF من الشهادة.\n\nشكراً لكم."
    try:
        msg = Message(subject, recipients=[to_email], body=body)
        if pdf_path and os.path.isfile(pdf_path):
            with open(pdf_path, "rb") as f:
                msg.attach(pdf_filename or "certificate.pdf", "application/pdf", f.read())
        mail.send(msg)
    except Exception as e:
        app.logger.warning("Certificate email send failed: %s", e)


# -----------------------------------------------------------------------------
# Routes — Public
# -----------------------------------------------------------------------------
@app.route("/courses/<int:course_id>")
def course_detail(course_id):
    """عرض تفاصيل الدورة للزوار (صفحة عامة)."""
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_enrollments_table()
    ensure_categories_table()
    ensure_rooms_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, c.title, c.slug, c.short_description, c.full_description, 
               c.thumbnail_path, c.price, c.currency, c.start_date, c.end_date, 
               c.status, c.capacity, c.level, c.category_id, c.room_id, c.tags_json, c.attendance_method,
               cat.name AS category_name, r.room_name,
               u.name AS trainer_name, u.email AS trainer_email
        FROM courses c
        LEFT JOIN categories cat ON cat.id = c.category_id
        LEFT JOIN rooms r ON r.id = c.room_id
        LEFT JOIN users u ON u.id = c.trainer_id
        WHERE c.id = ? AND c.status = 'approved'
    """, (course_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الدورة غير موجودة أو غير متاحة.", "error")
        return redirect(url_for("landing"))
    cur.execute("""
        SELECT cs.session_date, cs.start_time, cs.end_time, cs.room_id,
               r.room_name
        FROM course_sessions cs
        LEFT JOIN rooms r ON r.id = cs.room_id
        WHERE cs.course_id = ?
        ORDER BY cs.session_date, cs.start_time
    """, (course_id,))
    sessions = [dict(s) for s in cur.fetchall()]
    cur.execute("SELECT COUNT(*) AS cnt FROM enrollments WHERE course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (course_id,))
    enrolled_count = cur.fetchone()["cnt"]
    conn.close()
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    row_dict = dict(row)
    display_status = _course_display_status(row_dict, now_date)
    thumbnail_url = None
    if row["thumbnail_path"]:
        parts = (row["thumbnail_path"] or "").replace("\\", "/").split("/")
        if len(parts) >= 2:
            thumbnail_url = url_for("serve_course_file", course_id=course_id, filename=parts[-1])
        else:
            thumbnail_url = url_for("serve_course_file", course_id=course_id, filename=(row["thumbnail_path"] or "").split("/")[-1])
    tags = []
    try:
        tags_json = row["tags_json"] if "tags_json" in row.keys() else None
        if tags_json:
            tags = json.loads(tags_json) if isinstance(tags_json, str) else (tags_json or [])
    except Exception:
        pass
    course_data = {
        "id": row["id"],
        "title": row["title"],
        "slug": row["slug"],
        "short_description": row["short_description"],
        "full_description": row["full_description"],
        "thumbnail_url": thumbnail_url,
        "price": float(row["price"] or 0),
        "currency": row["currency"] or "KWD",
        "start_date": (row["start_date"] or "")[:10] if row["start_date"] else None,
        "end_date": (row["end_date"] or "")[:10] if row["end_date"] else None,
        "status": row["status"],
        "display_status": display_status,
        "capacity": row["capacity"] or 0,
        "enrolled_count": enrolled_count,
        "level": row["level"] or "",
        "category_name": row["category_name"] or "",
        "room_name": row["room_name"] or "",
        "trainer_name": row["trainer_name"] or "",
        "trainer_email": row["trainer_email"] or "",
        "sessions": sessions,
        "tags": tags,
        "attendance_method": row["attendance_method"] or "",
    }
    is_enrolled = False
    if current_user.is_authenticated and getattr(current_user, "role", None) == "trainee":
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT 1 FROM enrollments WHERE trainee_id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
            (current_user.id, course_id),
        )
        is_enrolled = cur.fetchone() is not None
        conn.close()
    return render_template(
        "course_detail.html",
        course=course_data,
        is_enrolled=is_enrolled,
        csrf_token=get_csrf_token(),
    )


@app.route("/courses/<int:course_id>/enroll", methods=["POST"])
@login_required
def course_enroll(course_id):
    """تسجيل المتدرب في الدورة (زر اشتراك)."""
    if getattr(current_user, "role", None) != "trainee":
        flash("هذه الصفحة للمتدربين فقط.", "error")
        return redirect(url_for("course_detail", course_id=course_id))
    if not check_csrf(request.form.get("csrf_token")):
        flash("طلب غير صالح. أعد المحاولة.", "error")
        return redirect(url_for("course_detail", course_id=course_id))
    ensure_enrollments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, status, capacity, start_date, end_date, price FROM courses WHERE id = ? AND status = 'approved'",
        (course_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الدورة غير موجودة أو غير معتمدة.", "error")
        return redirect(url_for("landing"))
    now_date = datetime.utcnow().strftime("%Y-%m-%d")
    end_ok = (row["end_date"] or "")[:10] >= now_date if row["end_date"] else True
    if not end_ok:
        conn.close()
        flash("انتهت الدورة.", "error")
        return redirect(url_for("course_detail", course_id=course_id))
    cur.execute(
        "SELECT id FROM enrollments WHERE trainee_id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
        (current_user.id, course_id),
    )
    if cur.fetchone():
        conn.close()
        flash("أنت مسجل مسبقاً في هذه الدورة.", "info")
        return redirect(url_for("course_detail", course_id=course_id))
    capacity = row["capacity"] or 0
    if capacity > 0:
        cur.execute("SELECT COUNT(*) AS cnt FROM enrollments WHERE course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (course_id,))
        if cur.fetchone()["cnt"] >= capacity:
            conn.close()
            flash("الدورة مكتملة العدد.", "error")
            return redirect(url_for("course_detail", course_id=course_id))
    course_price = float(row["price"] or 0)
    payment_status = "مجاني" if course_price == 0 else "لم يدفع"
    cur.execute(
        "SELECT id FROM enrollments WHERE trainee_id = ? AND course_id = ?",
        (current_user.id, course_id),
    )
    existing = cur.fetchone()
    if existing:
        cur.execute(
            "UPDATE enrollments SET course_price = ?, payment_status = ?, booking_status = 'pending', created_at = ? WHERE id = ?",
            (course_price, payment_status, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), existing["id"]),
        )
    else:
        cur.execute(
            "INSERT INTO enrollments (trainee_id, course_id, course_price, payment_status, booking_status) VALUES (?, ?, ?, ?, 'pending')",
            (current_user.id, course_id, course_price, payment_status),
        )
    conn.commit()
    conn.close()
    flash("تم تسجيلك في الدورة بنجاح.", "success")
    return redirect(url_for("course_detail", course_id=course_id))


@app.route("/")
def landing():
    """صفحة الهبوط الرئيسية - عرض الدورات المعتمدة مع فلاتر."""
    ensure_courses_schema()
    ensure_enrollments_table()
    ensure_categories_table()

    # قراءة معايير الفلترة من الـ query string
    search = (request.args.get("search") or "").strip()
    selected_category = request.args.get("category") or ""
    selected_level = request.args.get("level") or ""
    selected_price_type = request.args.get("price_type") or ""
    selected_attendance_method = request.args.get("attendance_method") or ""

    conn = get_conn()
    cur = conn.cursor()

    # جلب قائمة الفئات لاستخدامها في شريط الفلاتر
    cur.execute("SELECT id, name FROM categories ORDER BY name")
    categories = [dict(row) for row in cur.fetchall()]

    now_date = datetime.utcnow().strftime("%Y-%m-%d")

    # بناء شروط الاستعلام بشكل ديناميكي بناءً على الفلاتر
    where_clauses = ["c.status = 'approved'"]
    params = []

    if search:
        where_clauses.append("c.title LIKE ?")
        params.append(f"%{search}%")

    if selected_category:
        where_clauses.append("c.category_id = ?")
        try:
            params.append(int(selected_category))
        except ValueError:
            # إذا كانت القيمة غير رقمية نتجاهل فلتر الفئة
            where_clauses.pop()

    if selected_level:
        where_clauses.append("c.level = ?")
        params.append(selected_level)

    if selected_price_type == "free":
        where_clauses.append("(c.price IS NULL OR c.price = 0)")
    elif selected_price_type == "paid":
        where_clauses.append("(c.price IS NOT NULL AND c.price > 0)")

    if selected_attendance_method:
        where_clauses.append("c.attendance_method = ?")
        params.append(selected_attendance_method)

    where_sql = " AND ".join(where_clauses)

    # جلب الدورات المعتمدة مع بيانات الفئة والمدرب وعدد المسجلين
    cur.execute(
        f"""
        SELECT 
            c.id,
            c.title,
            c.short_description,
            c.thumbnail_path,
            c.price,
            c.currency,
            c.start_date,
            c.end_date,
            c.status,
            c.capacity,
            c.level,
            c.created_at,
            u.name AS trainer_name,
            cat.name AS category_name,
            COUNT(DISTINCT e.id) AS enrolled_count
        FROM courses c
        LEFT JOIN users u ON u.id = c.trainer_id
        LEFT JOIN categories cat ON cat.id = c.category_id
        LEFT JOIN enrollments e ON e.course_id = c.id AND COALESCE(e.booking_status, 'pending') != 'cancelled'
        WHERE {where_sql}
        GROUP BY c.id
        ORDER BY c.created_at DESC
        """,
        params,
    )

    courses = []
    for row in cur.fetchall():
        row_dict = dict(row)
        # حساب حالة العرض باستخدام نفس الدالة المستخدمة في API
        display_status = _course_display_status(row_dict, now_date)
        # في صفحة الهبوط لا نعرض الدورات التي انتهت بالفعل
        if display_status == "ended":
            continue

        # بناء URL الصورة المصغرة (إن وُجدت)
        thumbnail_url = None
        if row["thumbnail_path"]:
            parts = (row["thumbnail_path"] or "").replace("\\", "/").split("/")
            filename = parts[-1] if parts else (row["thumbnail_path"] or "").split("/")[-1]
            thumbnail_url = url_for("serve_course_file", course_id=row["id"], filename=filename)

        # تحديد إذا كانت الدورة جديدة (أقل من 7 أيام)
        created_date = (row["created_at"] or "")[:10] if row["created_at"] else ""
        is_new = False
        if created_date:
            try:
                created_dt = datetime.strptime(created_date, "%Y-%m-%d")
                days_diff = (datetime.utcnow() - created_dt).days
                is_new = days_diff <= 7
            except Exception:
                pass

        courses.append(
            {
                "id": row["id"],
                "title": row["title"] or "",
                "short_description": row["short_description"] or "",
                "thumbnail_url": thumbnail_url,
                "price": float(row["price"] or 0),
                "currency": row["currency"] or "KWD",
                "start_date": (row["start_date"] or "")[:10] if row["start_date"] else None,
                "end_date": (row["end_date"] or "")[:10] if row["end_date"] else None,
                "display_status": display_status,
                "status": row["status"] or "draft",
                "trainer_name": row["trainer_name"] or "",
                "category_name": row["category_name"] or "",
                "capacity": row["capacity"] or 0,
                "enrolled_count": row["enrolled_count"] or 0,
                "level": row["level"] or "",
                "is_new": is_new,
            }
        )

    # تحميل إعدادات الموقع للفوتر والهيدر (عنوان المركز، التواصل، روابط السوشيال)
    ensure_site_settings_table()
    cur.execute("SELECT key, value FROM site_settings")
    settings_rows = cur.fetchall()
    site_settings = {k: "" for k in SITE_SETTINGS_KEYS}
    for r in settings_rows:
        k = r["key"] if "key" in r.keys() else r[0]
        v = r["value"] if "value" in r.keys() else r[1]
        if k in SITE_SETTINGS_KEYS:
            site_settings[k] = (v or "").strip()

    conn.close()

    return render_template(
        "landing.html",
        courses=courses,
        categories=categories,
        search=search,
        selected_category=selected_category,
        selected_level=selected_level,
        selected_price_type=selected_price_type,
        selected_attendance_method=selected_attendance_method,
        site_settings=site_settings,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("landing"))
    errors = []
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        if not email:
            errors.append("البريد الإلكتروني مطلوب.")
        if not password:
            errors.append("كلمة المرور مطلوبة.")
        if not errors:
            user_row = get_user_by_email(email)
            if user_row is None:
                errors.append("البريد الإلكتروني أو كلمة المرور غير صحيحة.")
            else:
                if not check_password_hash(user_row["password_hash"], password):
                    errors.append("البريد الإلكتروني أو كلمة المرور غير صحيحة.")
                elif user_row["role"] == "trainer" and user_row["approved"] == 0:
                    flash("تم استلام طلبك وهو قيد المراجعة من الإدارة.", "info")
                    return render_template("login.html", errors=errors)
                elif user_row["approved"] in (0, -1):
                    flash("غير مصرح لك بالوصول.", "error")
                    return render_template("login.html", errors=errors)
                else:
                    user = User(user_row)
                    login_user(user)
                    return redirect(url_for("landing"))
    return render_template("login.html", errors=errors)


@app.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    logout_user()
    flash("تم تسجيل الخروج بنجاح.", "success")
    return redirect(url_for("landing"))


def ensure_reset_tokens_table():
    """Create password_reset_tokens table if not exists."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            token TEXT NOT NULL UNIQUE,
            expires_at TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("landing"))
    errors = []
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        if not email or not EMAIL_RE.match(email):
            errors.append("أدخل بريداً إلكترونياً صحيحاً.")
        else:
            ensure_reset_tokens_table()
            user = get_user_by_email(email)
            if user:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute("DELETE FROM password_reset_tokens WHERE email = ?", (email,))
                token = secrets.token_urlsafe(32)
                expires = datetime.utcnow() + timedelta(hours=1)
                cur.execute(
                    "INSERT INTO password_reset_tokens (email, token, expires_at) VALUES (?, ?, ?)",
                    (email, token, expires.isoformat()),
                )
                conn.commit()
                conn.close()
                reset_url = url_for("reset_password", token=token, _external=True)
                body = f"لإعادة تعيين كلمة المرور، افتح الرابط التالي خلال ساعة:\n{reset_url}\n\nإذا لم تطلب إعادة التعيين، تجاهل هذا البريد."
                send_mail(email, "إعادة تعيين كلمة المرور - عالم النخبة", body)
            flash("إذا كان البريد مسجلاً لدينا، ستستلم رابط إعادة التعيين خلال دقائق.", "success")
            return redirect(url_for("login"))
    return render_template("forgot_password.html", errors=errors)


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for("landing"))
    ensure_reset_tokens_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT email FROM password_reset_tokens WHERE token = ? AND datetime(expires_at) > datetime('now')",
        (token,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الرابط غير صالح أو منتهي الصلاحية. اطلب رابطاً جديداً.", "error")
        return redirect(url_for("forgot_password"))
    email = row["email"]
    errors = []
    if request.method == "POST":
        password = request.form.get("password") or ""
        password_confirm = request.form.get("password_confirm") or ""
        if not password or len(password) < 6:
            errors.append("كلمة المرور يجب أن تكون 6 أحرف على الأقل.")
        if password != password_confirm:
            errors.append("تأكيد كلمة المرور غير مطابق.")
        if not errors:
            pw_hash = generate_password_hash(password, method="scrypt")
            cur.execute("UPDATE users SET password_hash = ? WHERE email = ?", (pw_hash, email))
            cur.execute("DELETE FROM password_reset_tokens WHERE token = ?", (token,))
            conn.commit()
            conn.close()
            flash("تم تغيير كلمة المرور. يمكنك تسجيل الدخول الآن.", "success")
            return redirect(url_for("login"))
    conn.close()
    return render_template("reset_password.html", token=token, errors=errors)




# -----------------------------------------------------------------------------
# Register trainee
# -----------------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_RE = re.compile(r"^\d{8}$")


@app.route("/register/trainee", methods=["GET", "POST"])
def register_trainee():
    errors = []
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip().replace(" ", "")
        password = request.form.get("password") or ""
        password_confirm = request.form.get("password_confirm") or ""
        if not name:
            errors.append("الاسم مطلوب.")
        if not email:
            errors.append("البريد الإلكتروني مطلوب.")
        elif not EMAIL_RE.match(email):
            errors.append("صيغة البريد الإلكتروني غير صحيحة.")
        if not phone:
            errors.append("رقم الهاتف مطلوب.")
        elif not PHONE_RE.match(phone):
            errors.append("رقم الهاتف يجب أن يكون 8 أرقام فقط.")
        if not password:
            errors.append("كلمة المرور مطلوبة.")
        elif len(password) < 6:
            errors.append("كلمة المرور يجب أن تكون 6 أحرف على الأقل.")
        if password != password_confirm:
            errors.append("تأكيد كلمة المرور غير مطابق.")
        if not errors and get_user_by_email(email):
            errors.append("البريد الإلكتروني مسجل مسبقاً.")
        if not errors:
            # توليد كود OTP وإرساله
            otp_code = generate_otp()
            expires_at = datetime.now() + timedelta(minutes=5)
            
            # تخزين بيانات المستخدم كـ JSON
            import json
            user_data = json.dumps({
                "name": name,
                "email": email,
                "phone": phone,
                "password": password,
                "role": "trainee"
            }, ensure_ascii=False)
            
            # حذف أي أكواد سابقة لنفس البريد
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("DELETE FROM otp_codes WHERE email = ?", (email,))
            
            # حفظ الكود الجديد
            cur.execute(
                "INSERT INTO otp_codes (email, code, role, user_data, expires_at) VALUES (?, ?, ?, ?, ?)",
                (email, otp_code, "trainee", user_data, expires_at),
            )
            conn.commit()
            conn.close()
            
            # إرسال الكود بالبريد
            if send_otp_email(email, otp_code):
                session["otp_email"] = email
                flash("تم إرسال كود التحقق إلى بريدك الإلكتروني.", "success")
                return redirect(url_for("verify_otp"))
            else:
                errors.append("حدث خطأ أثناء إرسال البريد. حاول مرة أخرى.")
    return render_template("register_trainee.html", errors=errors)


# -----------------------------------------------------------------------------
# Register trainer
# -----------------------------------------------------------------------------
@app.route("/register/trainer", methods=["GET", "POST"])
def register_trainer():
    errors = []
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip().replace(" ", "")
        password = request.form.get("password") or ""
        password_confirm = request.form.get("password_confirm") or ""
        cv = request.files.get("cv")
        photo = request.files.get("photo")
        id_card = request.files.get("id_card")
        license_f = request.files.get("license")
        certificate = request.files.get("certificate")

        if not name:
            errors.append("الاسم مطلوب.")
        if not email:
            errors.append("البريد الإلكتروني مطلوب.")
        elif not EMAIL_RE.match(email):
            errors.append("صيغة البريد الإلكتروني غير صحيحة.")
        if not phone:
            errors.append("رقم الهاتف مطلوب.")
        elif not PHONE_RE.match(phone):
            errors.append("رقم الهاتف يجب أن يكون 8 أرقام فقط.")
        if not cv or not cv.filename:
            errors.append("السيرة الذاتية (PDF) مطلوبة.")
        elif not allowed_file(cv.filename, pdf_only=True):
            errors.append("السيرة الذاتية يجب أن تكون ملف PDF.")
        if not id_card or not id_card.filename:
            errors.append("صورة البطاقة المدنية مطلوبة.")
        elif not allowed_file(id_card.filename):
            errors.append("صورة البطاقة: نوع الملف غير مسموح (png, jpg, jpeg).")
        if not license_f or not license_f.filename:
            errors.append("رخصة التدريب مطلوبة.")
        elif not allowed_file(license_f.filename):
            errors.append("رخصة التدريب: نوع الملف غير مسموح.")
        if not certificate or not certificate.filename:
            errors.append("شهادة مدرب معتمد مطلوبة.")
        elif not allowed_file(certificate.filename):
            errors.append("شهادة المدرب: نوع الملف غير مسموح.")
        if photo and photo.filename and not allowed_file(photo.filename):
            errors.append("الصورة الشخصية: نوع الملف غير مسموح.")
        if not password:
            errors.append("كلمة المرور مطلوبة.")
        elif len(password) < 6:
            errors.append("كلمة المرور يجب أن تكون 6 أحرف على الأقل.")
        if password != password_confirm:
            errors.append("تأكيد كلمة المرور غير مطابق.")
        if get_user_by_email(email):
            errors.append("البريد الإلكتروني مسجل مسبقاً.")

        if not errors:
            # إنشاء مجلد مؤقت للملفات
            temp_id = secrets.token_hex(8)
            temp_dir = os.path.join(UPLOAD_BASE, "temp_" + temp_id)
            os.makedirs(temp_dir, exist_ok=True)
            
            # حفظ الملفات مؤقتاً
            files_data = {}
            for key, f in [("cv", cv), ("id_card", id_card), ("license", license_f), ("certificate", certificate)]:
                if f and f.filename:
                    fn = secure_filename(f.filename)
                    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else "pdf"
                    if ext not in ALLOWED_EXTENSIONS:
                        ext = "pdf"
                    if not fn or "." not in fn:
                        fn = f"{key}.{ext}"
                    path = os.path.join(temp_dir, fn)
                    f.save(path)
                    files_data[key] = fn
            if photo and photo.filename:
                fn = secure_filename(photo.filename)
                ext = photo.filename.rsplit(".", 1)[-1].lower() if "." in photo.filename else "jpg"
                if ext not in ALLOWED_EXTENSIONS:
                    ext = "jpg"
                if not fn or "." not in fn:
                    fn = f"photo.{ext}"
                path = os.path.join(temp_dir, fn)
                photo.save(path)
                files_data["photo"] = fn

            # توليد كود OTP وإرساله
            otp_code = generate_otp()
            expires_at = datetime.now() + timedelta(minutes=5)
            
            # تخزين بيانات المستخدم كـ JSON
            import json
            user_data = json.dumps({
                "name": name,
                "email": email,
                "phone": phone,
                "password": password,
                "role": "trainer",
                "temp_dir": temp_dir,
                "files": files_data
            }, ensure_ascii=False)
            
            # حذف أي أكواد سابقة لنفس البريد
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("DELETE FROM otp_codes WHERE email = ?", (email,))
            
            # حفظ الكود الجديد
            cur.execute(
                "INSERT INTO otp_codes (email, code, role, user_data, expires_at) VALUES (?, ?, ?, ?, ?)",
                (email, otp_code, "trainer", user_data, expires_at),
            )
            conn.commit()
            conn.close()
            
            # إرسال الكود بالبريد
            if send_otp_email(email, otp_code):
                session["otp_email"] = email
                flash("تم إرسال كود التحقق إلى بريدك الإلكتروني.", "success")
                return redirect(url_for("verify_otp"))
            else:
                # حذف المجلد المؤقت في حالة الفشل
                shutil.rmtree(temp_dir, ignore_errors=True)
                errors.append("حدث خطأ أثناء إرسال البريد. حاول مرة أخرى.")
    return render_template("register_trainer.html", errors=errors)


# -----------------------------------------------------------------------------
# OTP Verification
# -----------------------------------------------------------------------------
@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    email = session.get("otp_email")
    if not email:
        flash("يجب البدء بعملية التسجيل أولاً.", "error")
        return redirect(url_for("landing"))
    
    errors = []
    
    if request.method == "POST":
        otp_input = (request.form.get("otp") or "").strip()
        
        if not otp_input or len(otp_input) != 4 or not otp_input.isdigit():
            errors.append("كود التحقق يجب أن يكون 4 أرقام.")
        else:
            conn = get_conn()
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM otp_codes WHERE email = ? AND code = ? AND datetime(expires_at) > datetime('now')",
                (email, otp_input),
            )
            row = cur.fetchone()
            
            if not row:
                errors.append("كود التحقق غير صحيح أو منتهي الصلاحية.")
            else:
                # الكود صحيح - إنشاء الحساب
                import json
                user_data = json.loads(row["user_data"])
                role = row["role"]
                
                if role == "trainee":
                    # إنشاء حساب المتدرب
                    pw_hash = generate_password_hash(user_data["password"], method="scrypt")
                    cur.execute(
                        "INSERT INTO users (name, email, phone, password_hash, role, approved) VALUES (?, ?, ?, ?, ?, ?)",
                        (user_data["name"], user_data["email"], user_data["phone"], pw_hash, "trainee", 1),
                    )
                    conn.commit()
                    conn.close()
                    
                    # حذف كود OTP
                    conn = get_conn()
                    cur = conn.cursor()
                    cur.execute("DELETE FROM otp_codes WHERE email = ?", (email,))
                    conn.commit()
                    conn.close()
                    
                    session.pop("otp_email", None)
                    flash("تم إنشاء حسابك بنجاح. يمكنك تسجيل الدخول الآن.", "success")
                    return redirect(url_for("login"))
                
                elif role == "trainer":
                    # إنشاء حساب المدرب
                    pw_hash = generate_password_hash(user_data["password"], method="scrypt")
                    cur.execute(
                        "INSERT INTO users (name, email, phone, password_hash, role, approved) VALUES (?, ?, ?, ?, ?, ?)",
                        (user_data["name"], user_data["email"], user_data["phone"], pw_hash, "trainer", 0),
                    )
                    user_id = cur.lastrowid
                    conn.commit()
                    conn.close()
                    
                    # نقل الملفات من المجلد المؤقت للمجلد النهائي
                    temp_dir = user_data.get("temp_dir", "")
                    files_data = user_data.get("files", {})
                    
                    if temp_dir and os.path.exists(temp_dir):
                        upload_dir = os.path.join(UPLOAD_BASE, str(user_id))
                        os.makedirs(upload_dir, exist_ok=True)
                        
                        paths = {}
                        for key in ["cv", "id_card", "license", "certificate"]:
                            if key in files_data:
                                src_path = os.path.join(temp_dir, files_data[key])
                                dst_path = os.path.join(upload_dir, files_data[key])
                                if os.path.exists(src_path):
                                    shutil.move(src_path, dst_path)
                                    paths[key] = "uploads/trainers/" + str(user_id) + "/" + files_data[key]
                        
                        if "photo" in files_data:
                            src_path = os.path.join(temp_dir, files_data["photo"])
                            dst_path = os.path.join(upload_dir, files_data["photo"])
                            if os.path.exists(src_path):
                                shutil.move(src_path, dst_path)
                                paths["photo"] = "uploads/trainers/" + str(user_id) + "/" + files_data["photo"]
                        
                        # حذف المجلد المؤقت
                        shutil.rmtree(temp_dir, ignore_errors=True)
                        
                        # تحديث مسارات الملفات
                        conn = get_conn()
                        cur = conn.cursor()
                        cur.execute(
                            "UPDATE users SET cv_path=?, photo_path=?, id_card_path=?, license_path=?, certificate_path=? WHERE id=?",
                            (paths.get("cv"), paths.get("photo"), paths.get("id_card"), paths.get("license"), paths.get("certificate"), user_id),
                        )
                        conn.commit()
                        conn.close()
                    
                    # حذف كود OTP
                    conn = get_conn()
                    cur = conn.cursor()
                    cur.execute("DELETE FROM otp_codes WHERE email = ?", (email,))
                    conn.commit()
                    conn.close()
                    
                    # إرسال إشعار للإدارة
                    body = f"تم تسجيل مدرب جديد: {user_data['name']} ({user_data['email']}). قم بمراجعته من لوحة الإدارة."
                    send_mail(ADMIN_EMAIL, "طلب تسجيل مدرب جديد - عالم النخبة", body)
                    
                    session.pop("otp_email", None)
                    flash("تم استلام طلبك بنجاح. سيتم مراجعته من الإدارة وإشعارك بالنتيجة.", "success")
                    return redirect(url_for("login"))
    
    return render_template("verify_otp.html", email=email, errors=errors)


@app.route("/resend-otp", methods=["POST"])
def resend_otp():
    email = session.get("otp_email")
    if not email:
        return jsonify({"success": False, "message": "انتهت الجلسة. يرجى البدء من جديد."})
    
    conn = get_conn()
    cur = conn.cursor()
    
    # جلب بيانات المستخدم المسجلة مسبقاً
    cur.execute("SELECT * FROM otp_codes WHERE email = ?", (email,))
    row = cur.fetchone()
    
    if not row:
        conn.close()
        return jsonify({"success": False, "message": "لم يتم العثور على بيانات التسجيل."})
    
    # توليد كود جديد
    otp_code = generate_otp()
    expires_at = datetime.now() + timedelta(minutes=5)
    
    # تحديث الكود
    cur.execute(
        "UPDATE otp_codes SET code = ?, expires_at = ? WHERE email = ?",
        (otp_code, expires_at, email),
    )
    conn.commit()
    conn.close()
    
    # إرسال الكود الجديد
    if send_otp_email(email, otp_code):
        return jsonify({"success": True, "message": "تم إرسال كود تحقق جديد إلى بريدك الإلكتروني."})
    else:
        return jsonify({"success": False, "message": "حدث خطأ أثناء إرسال البريد. حاول مرة أخرى."})


# -----------------------------------------------------------------------------
# Dashboards (placeholder pages)
# -----------------------------------------------------------------------------
@app.route("/admin/dashboard", methods=["GET", "POST"])
@login_required
@admin_required
def admin_dashboard():
    if request.method == "POST":
        tid = request.form.get("approve_id", type=int)
        if tid:
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("SELECT email, name FROM users WHERE id = ? AND role = 'trainer' AND approved = 0", (tid,))
            row = cur.fetchone()
            if row:
                cur.execute("UPDATE users SET approved = 1 WHERE id = ?", (tid,))
                conn.commit()
                conn.close()
                send_mail(
                    row["email"],
                    "تم الموافقة على طلبك - عالم النخبة",
                    f"مرحباً {row['name']}، تمت الموافقة على طلبك. يمكنك تسجيل الدخول الآن.",
                )
                flash("تمت الموافقة على المدرب وإرسال الإشعار بالبريد.", "success")
            else:
                conn.close()
            return redirect(url_for("admin_dashboard"))

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name, email, phone, cv_path, photo_path, id_card_path, license_path, certificate_path, created_at FROM users WHERE role = 'trainer' AND approved = 0 ORDER BY created_at DESC"
    )
    rows = cur.fetchall()
    pending_trainers_count = len(rows)
    ensure_courses_schema()
    ensure_course_sessions_table()
    cur.execute("SELECT COUNT(*) AS cnt FROM courses WHERE status = 'pending'")
    pending_courses_count = cur.fetchone()["cnt"] or 0
    cur.execute("""
        SELECT c.id, c.title, c.slug, c.short_description, c.trainer_id, c.status, c.created_at,
               u.name AS trainer_name, u.email AS trainer_email
        FROM courses c
        JOIN users u ON u.id = c.trainer_id
        WHERE c.status = 'pending'
        ORDER BY c.created_at DESC
    """)
    pending_courses_rows = cur.fetchall()
    pending_courses_list = []
    for r in pending_courses_rows:
        cur.execute(
            """
            SELECT cs.id,
                   cs.session_date,
                   cs.start_time,
                   cs.end_time,
                   cs.room_id,
                   r.room_name
            FROM course_sessions cs
            LEFT JOIN rooms r ON r.id = cs.room_id
            WHERE cs.course_id = ?
            ORDER BY cs.session_date, cs.start_time
            """,
            (r["id"],),
        )
        sessions = [
            {
                "id": s["id"],
                "session_date": s["session_date"],
                "start_time": s["start_time"],
                "end_time": s["end_time"],
                "room_id": s["room_id"],
                "room_name": s["room_name"],
            }
            for s in cur.fetchall()
        ]
        pending_courses_list.append({
            "id": r["id"],
            "title": r["title"],
            "slug": r["slug"],
            "short_description": r["short_description"] or "",
            "trainer_name": r["trainer_name"],
            "trainer_email": r["trainer_email"],
            "created_at": (r["created_at"] or "")[:16],
            "sessions": sessions,
        })
    ensure_enrollments_table()
    cur.execute("SELECT COUNT(*) AS cnt FROM enrollments WHERE (booking_status = 'pending' OR booking_status IS NULL)")
    new_enrollments_count = cur.fetchone()["cnt"] or 0
    ensure_trainee_certificates_table()
    cur.execute("""
        SELECT COUNT(*) AS cnt FROM enrollments e
        LEFT JOIN trainee_certificates tc ON tc.trainee_id = e.trainee_id AND tc.course_id = e.course_id
        WHERE e.result = 'passed'
          AND COALESCE(e.booking_status, 'pending') != 'cancelled'
          AND tc.id IS NULL
    """)
    pending_certificates_count = cur.fetchone()["cnt"] or 0
    cur.execute("SELECT id, title FROM courses WHERE status = 'approved' ORDER BY title")
    reports_courses = [{"id": r["id"], "title": r["title"]} for r in cur.fetchall()]
    cur.execute("SELECT DISTINCT u.id, u.name FROM users u JOIN courses c ON c.trainer_id = u.id WHERE u.role = 'trainer' ORDER BY u.name")
    reports_trainers = [{"id": r["id"], "name": r["name"]} for r in cur.fetchall()]
    ensure_categories_table()
    ensure_ratings_table()
    cur.execute("SELECT id, name FROM categories ORDER BY name")
    ratings_categories = [{"id": r["id"], "name": r["name"]} for r in cur.fetchall()]
    ensure_site_settings_table()
    cur.execute("SELECT key, value FROM site_settings")
    settings_rows = cur.fetchall()
    conn.close()
    site_settings = {k: "" for k in SITE_SETTINGS_KEYS}
    for r in settings_rows:
        k = r["key"]
        v = r["value"]
        if k in SITE_SETTINGS_KEYS:
            site_settings[k] = (v or "").strip()
    pending = [dict(r) for r in rows]
    ensure_audit_tables()
    ensure_rooms_table()  # ضمان وجود جدول القاعات عند فتح لوحة التحكم
    password_errors = list(session.pop("admin_password_errors", []))
    return render_template("admin_dashboard.html", pending=pending, pending_courses_count=pending_courses_count, pending_courses_list=pending_courses_list, pending_trainers_count=pending_trainers_count, new_enrollments_count=new_enrollments_count, pending_certificates_count=pending_certificates_count, site_settings=site_settings, reports_courses=reports_courses, reports_trainers=reports_trainers, ratings_categories=ratings_categories, password_errors=password_errors, csrf_token=get_csrf_token())


@app.route("/admin/settings", methods=["POST"])
@login_required
@admin_required
def admin_settings_save():
    """حفظ إعدادات المركز (عنوان، تليفون، إيميل، روابط)."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        flash("طلب غير صالح. يرجى المحاولة مرة أخرى.", "error")
        return redirect(url_for("admin_dashboard") + "#section-settings")
    ensure_site_settings_table()
    conn = get_conn()
    cur = conn.cursor()
    for key in SITE_SETTINGS_KEYS:
        value = (request.form.get(key) or "").strip()
        cur.execute(
            "INSERT OR REPLACE INTO site_settings (key, value) VALUES (?, ?)",
            (key, value),
        )
    conn.commit()
    conn.close()
    flash("تم حفظ الإعدادات بنجاح.", "success")
    return redirect(url_for("admin_dashboard") + "#section-settings")


@app.route("/admin/reports")
@login_required
@admin_required
def admin_reports_enrollments_revenue():
    """إعادة توجيه إلى لوحة التحكم مع قسم التقارير."""
    return redirect(url_for("admin_dashboard") + "#section-reports")


@app.route("/admin/reports/courses-ratings")
@login_required
@admin_required
def admin_reports_courses_ratings():
    """إعادة توجيه إلى لوحة التحكم مع قسم أداء الدورات والتقييمات."""
    return redirect(url_for("admin_dashboard") + "#section-courses-ratings")


@app.route("/admin/reports/rooms-attendance")
@login_required
@admin_required
def admin_reports_rooms_attendance():
    """صفحة تقرير استخدام القاعات والحضور والنشاط الأخير."""
    ensure_rooms_table()
    ensure_course_sessions_table()
    ensure_attendance_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, room_name FROM rooms WHERE is_active = 1 ORDER BY room_name")
    rooms = [{"id": r["id"], "name": r["room_name"]} for r in cur.fetchall()]
    cur.execute("SELECT DISTINCT u.id, u.name FROM users u JOIN courses c ON c.trainer_id = u.id WHERE u.role = 'trainer' ORDER BY u.name")
    trainers = [{"id": r["id"], "name": r["name"]} for r in cur.fetchall()]
    conn.close()
    return render_template(
        "admin/reports_rooms_attendance.html",
        rooms=rooms,
        trainers=trainers,
        csrf_token=get_csrf_token(),
    )


@app.route("/admin/reports/courses-calendar")
@login_required
@admin_required
def admin_reports_courses_calendar():
    """صفحة تقويم الدورات: جلسات الدورات، الأوقات المشغولة والفارغة، فلاتر."""
    ensure_rooms_table()
    ensure_course_sessions_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, room_name FROM rooms WHERE is_active = 1 ORDER BY room_name")
    rooms = [{"id": r["id"], "name": r["room_name"]} for r in cur.fetchall()]
    cur.execute("SELECT id, title FROM courses ORDER BY title")
    courses = [{"id": r["id"], "title": r["title"] or ""} for r in cur.fetchall()]
    cur.execute("SELECT DISTINCT u.id, u.name FROM users u JOIN courses c ON c.trainer_id = u.id WHERE u.role = 'trainer' ORDER BY u.name")
    trainers = [{"id": r["id"], "name": r["name"]} for r in cur.fetchall()]
    conn.close()
    return render_template(
        "admin/reports_courses_calendar.html",
        rooms=rooms,
        courses=courses,
        trainers=trainers,
        csrf_token=get_csrf_token(),
    )


@app.route("/admin/trainees")
@login_required
@admin_required
def admin_trainees_redirect():
    """إعادة توجيه لفتح لوحة التحكم على قسم المتدربين."""
    return redirect(url_for("admin_dashboard") + "#section-trainees")


@app.route("/admin/pending-trainers", methods=["GET", "POST"])
@login_required
@admin_required
def admin_pending_trainers():
    if request.method == "POST":
        tid = request.form.get("approve_id", type=int)
        if tid:
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("SELECT email, name FROM users WHERE id = ? AND role = 'trainer' AND approved = 0", (tid,))
            row = cur.fetchone()
            if row:
                cur.execute("UPDATE users SET approved = 1 WHERE id = ?", (tid,))
                conn.commit()
                conn.close()
                send_mail(
                    row["email"],
                    "تم الموافقة على طلبك - عالم النخبة",
                    f"مرحباً {row['name']}، تمت الموافقة على طلبك. يمكنك تسجيل الدخول الآن.",
                )
                flash("تمت الموافقة على المدرب وإرسال الإشعار بالبريد.", "success")
            else:
                conn.close()
            return redirect(url_for("admin_pending_trainers"))

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name, email, phone, cv_path, photo_path, id_card_path, license_path, certificate_path, created_at FROM users WHERE role = 'trainer' AND approved = 0 ORDER BY created_at DESC"
    )
    rows = cur.fetchall()
    conn.close()
    pending = [dict(r) for r in rows]
    return render_template("admin_pending_trainers.html", pending=pending)


# -----------------------------------------------------------------------------
# Admin: إدارة المدربين /admin/trainers
# -----------------------------------------------------------------------------
def _trainers_base_query(cur, search=None, status=None, date_from=None, date_to=None):
    conditions = ["role = 'trainer'"]
    params = []
    if search and search.strip():
        q = "%" + search.strip() + "%"
        conditions.append("(name LIKE ? OR email LIKE ? OR phone LIKE ?)")
        params.extend([q, q, q])
    if status == "pending":
        conditions.append("approved = 0")
    elif status == "approved":
        conditions.append("approved = 1")
    elif status == "rejected":
        conditions.append("approved = -1")
    if date_from:
        conditions.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        conditions.append("date(created_at) <= date(?)")
        params.append(date_to)
    return " AND ".join(conditions), params


@app.route("/admin/trainers")
@login_required
@admin_required
def admin_trainers_redirect():
    """إعادة توجيه لفتح لوحة التحكم على قسم المدربين (نفس الصفحة)."""
    return redirect(url_for("admin_dashboard") + "#section-trainers")


@app.route("/admin/api/trainers")
@login_required
@admin_required
def admin_api_trainers():
    ensure_audit_tables()
    page = request.args.get("page", 1, type=int)
    per_page = min(max(request.args.get("per_page", 10, type=int), 10), 50)
    if per_page not in (10, 25, 50):
        per_page = 10
    search = request.args.get("search", "").strip() or None
    status = request.args.get("status", "").strip() or None
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None
    sort_by = request.args.get("sort_by", "created_at")
    if sort_by not in ("name", "email", "created_at"):
        sort_by = "created_at"
    sort_order = request.args.get("sort_order", "desc")
    if sort_order not in ("asc", "desc"):
        sort_order = "desc"
    order_col = {"name": "name", "email": "email", "created_at": "created_at"}[sort_by]

    conn = get_conn()
    cur = conn.cursor()
    where, params = _trainers_base_query(cur, search, status, date_from, date_to)
    cur.execute("SELECT COUNT(*) FROM users WHERE " + where, params)
    total = cur.fetchone()[0]
    offset = (page - 1) * per_page
    cur.execute(
        "SELECT id, name, email, phone, approved, created_at, cv_path, photo_path, id_card_path, license_path, certificate_path FROM users WHERE "
        + where
        + " ORDER BY "
        + order_col
        + " "
        + sort_order
        + " LIMIT ? OFFSET ?",
        params + [per_page, offset],
    )
    rows = cur.fetchall()
    conn.close()
    items = []
    for r in rows:
        approved = int(r["approved"]) if r["approved"] is not None else 0
        items.append({
            "id": r["id"],
            "name": r["name"],
            "email": r["email"],
            "phone": r["phone"] or "",
            "approved": approved,
            "created_at": (r["created_at"] or "")[:10],
            "cv_path": r["cv_path"],
            "photo_path": r["photo_path"],
            "id_card_path": r["id_card_path"],
            "license_path": r["license_path"],
            "certificate_path": r["certificate_path"],
        })
    return jsonify({
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page if total else 0,
    })


@app.route("/admin/trainers/action", methods=["POST"])
@login_required
@admin_required
def admin_trainers_action():
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    action = request.form.get("action")
    ids = request.form.getlist("ids[]", type=int) or [request.form.get("id", type=int)]
    ids = [i for i in ids if i]
    if not ids or action not in ("approve", "reject", "delete"):
        return jsonify({"ok": False, "error": "invalid"}), 400

    conn = get_conn()
    cur = conn.cursor()
    placeholders = ",".join("?" * len(ids))
    cur.execute("SELECT id, email, name FROM users WHERE id IN (" + placeholders + ") AND role = 'trainer'", ids)
    valid = cur.fetchall()
    valid_ids = [r["id"] for r in valid]
    if not valid_ids:
        conn.close()
        return jsonify({"ok": False, "error": "no_trainers"}), 400

    ph = ",".join("?" * len(valid_ids))
    if action == "approve":
        cur.execute("UPDATE users SET approved = 1 WHERE id IN (" + ph + ")", valid_ids)
        conn.commit()
        for r in valid:
            send_mail(
                r["email"],
                "تم الموافقة على طلبك - عالم النخبة",
                "مرحباً " + (r["name"] or "") + "، تمت الموافقة على طلبك. يمكنك تسجيل الدخول الآن.",
            )
        conn.close()
        return jsonify({"ok": True, "message": "تم قبول المدرب/المدربين وإرسال الإشعار بالبريد."})

    if action == "reject":
        cur.execute("UPDATE users SET approved = -1 WHERE id IN (" + ph + ")", valid_ids)
        conn.commit()
        delete_files = request.form.get("delete_files") in ("1", "true", "on")
        if delete_files:
            for tid in valid_ids:
                dir_path = os.path.join(UPLOAD_BASE, str(tid))
                if os.path.isdir(dir_path):
                    try:
                        import shutil
                        shutil.rmtree(dir_path)
                    except Exception:
                        pass
        for r in valid:
            send_mail(
                r["email"],
                "إشعار بخصوص طلب التسجيل - عالم النخبة",
                "مرحباً " + (r["name"] or "") + "، للأسف تم رفض طلب التسجيل كمدرب. يمكنك التواصل مع الإدارة للمزيد.",
            )
        conn.close()
        return jsonify({"ok": True, "message": "تم رفض المدرب/المدربين وإرسال الإشعار."})

    if action == "delete":
        for tid in valid_ids:
            dir_path = os.path.join(UPLOAD_BASE, str(tid))
            if os.path.isdir(dir_path):
                try:
                    import shutil
                    shutil.rmtree(dir_path)
                except Exception:
                    pass
        cur.execute("DELETE FROM users WHERE id IN (" + ph + ")", valid_ids)
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "message": "تم حذف المدرب/المدربين."})

    conn.close()
    return jsonify({"ok": False, "error": "invalid"}), 400


# -----------------------------------------------------------------------------
# Admin: إدارة المتدربين (API + إجراءات — الواجهة ضمن لوحة التحكم)
# -----------------------------------------------------------------------------
def _trainees_base_query(cur, search=None, status=None, date_from=None, date_to=None):
    conditions = ["role = 'trainee'"]
    params = []
    if search and search.strip():
        q = "%" + search.strip() + "%"
        conditions.append("(name LIKE ? OR email LIKE ? OR phone LIKE ?)")
        params.extend([q, q, q])
    if status == "active":
        conditions.append("approved = 1")
    elif status == "inactive":
        conditions.append("approved = 0")
    if date_from:
        conditions.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        conditions.append("date(created_at) <= date(?)")
        params.append(date_to)
    return " AND ".join(conditions), params


@app.route("/admin/api/trainees")
@login_required
@admin_required
def admin_api_trainees():
    ensure_audit_tables()
    page = request.args.get("page", 1, type=int)
    per_page = min(max(request.args.get("per_page", 10, type=int), 10), 50)
    if per_page not in (10, 25, 50):
        per_page = 10
    search = request.args.get("search", "").strip() or None
    status = request.args.get("status", "").strip() or None
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None
    sort_by = request.args.get("sort_by", "created_at")
    if sort_by not in ("name", "email", "created_at"):
        sort_by = "created_at"
    sort_order = request.args.get("sort_order", "desc")
    if sort_order not in ("asc", "desc"):
        sort_order = "desc"
    order_col = {"name": "name", "email": "email", "created_at": "created_at"}[sort_by]

    conn = get_conn()
    cur = conn.cursor()
    where, params = _trainees_base_query(cur, search, status, date_from, date_to)
    cur.execute("SELECT COUNT(*) FROM users WHERE " + where, params)
    total = cur.fetchone()[0]
    offset = (page - 1) * per_page
    cur.execute(
        "SELECT id, name, email, phone, approved, created_at FROM users WHERE "
        + where
        + " ORDER BY "
        + order_col
        + " "
        + sort_order
        + " LIMIT ? OFFSET ?",
        params + [per_page, offset],
    )
    rows = cur.fetchall()
    conn.close()
    items = [
        {
            "id": r["id"],
            "name": r["name"],
            "email": r["email"],
            "phone": r["phone"] or "",
            "approved": bool(r["approved"]),
            "created_at": (r["created_at"] or "")[:10],
        }
        for r in rows
    ]
    return jsonify(
        {
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": (total + per_page - 1) // per_page if total else 0,
        }
    )


@app.route("/admin/trainees/export/xlsx")
@login_required
@admin_required
def admin_trainees_export_xlsx():
    ensure_audit_tables()
    search = request.args.get("search", "").strip() or None
    status = request.args.get("status", "").strip() or None
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None

    from openpyxl import Workbook

    conn = get_conn()
    cur = conn.cursor()
    where, params = _trainees_base_query(cur, search, status, date_from, date_to)
    cur.execute(
        "SELECT id, name, email, phone, approved, created_at FROM users WHERE " + where + " ORDER BY id",
        params,
    )
    rows = cur.fetchall()
    conn.close()

    wb = Workbook()
    ws = wb.active
    ws.title = "المتدربين"
    headers = ["id", "الاسم", "الايميل", "الهاتف", "الحالة", "تاريخ التسجيل"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)
    for row_idx, row in enumerate(rows, 2):
        ws.cell(row=row_idx, column=1, value=row["id"])
        ws.cell(row=row_idx, column=2, value=row["name"] or "")
        ws.cell(row=row_idx, column=3, value=row["email"] or "")
        ws.cell(row=row_idx, column=4, value=row["phone"] or "")
        ws.cell(row=row_idx, column=5, value="مفعل" if row["approved"] else "غير مفعل")
        ws.cell(row=row_idx, column=6, value=(row["created_at"] or "")[:10])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    audit_log_action("export_xlsx", "trainees", details=f"search={search}, status={status}")
    return Response(
        buf.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=trainees.xlsx"},
    )


@app.route("/admin/api/trainees/<int:trainee_id>")
@login_required
@admin_required
def admin_trainee_profile(trainee_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name, email, phone, approved, created_at FROM users WHERE id = ? AND role = 'trainee'", (trainee_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "not_found"}), 404
    profile = {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"] or "",
        "approved": bool(row["approved"]),
        "created_at": row["created_at"] or "",
    }
    cur.execute(
        """SELECT c.id, c.title, c.start_date, c.end_date, e.attendance_status, e.created_at,
                  COALESCE(e.booking_status, 'pending') AS booking_status
           FROM enrollments e JOIN courses c ON e.course_id = c.id
           WHERE e.trainee_id = ? ORDER BY e.created_at DESC""",
        (trainee_id,),
    )
    enrollments = []
    for r in cur.fetchall():
        enrollments.append(
            {
                "course_id": r["id"],
                "title": r["title"],
                "start_date": (r["start_date"] or "")[:10],
                "end_date": (r["end_date"] or "")[:10],
                "attendance_status": r["attendance_status"] or "pending",
                "registered_at": (r["created_at"] or "")[:10],
                "booking_status": (r["booking_status"] if "booking_status" in r.keys() else None) or "pending",
            }
        )
    cur.execute(
        "SELECT id, file_path, name, created_at FROM trainee_certificates WHERE trainee_id = ? ORDER BY created_at DESC",
        (trainee_id,),
    )
    certs = [{"id": r["id"], "name": r["name"] or "شهادة", "file_path": r["file_path"], "created_at": (r["created_at"] or "")[:10]} for r in cur.fetchall()]
    conn.close()
    profile["courses"] = enrollments
    profile["certificates"] = certs
    return jsonify(profile)


@app.route("/admin/trainees/action", methods=["POST"])
@login_required
@admin_required
def admin_trainees_action():
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    action = request.form.get("action")
    ids = request.form.getlist("ids[]", type=int) or [request.form.get("id", type=int)]
    ids = [i for i in ids if i]
    if not ids or action not in ("approve", "deactivate", "delete"):
        return jsonify({"ok": False, "error": "invalid"}), 400

    conn = get_conn()
    cur = conn.cursor()
    placeholders = ",".join("?" * len(ids))
    cur.execute(
        f"SELECT id FROM users WHERE id IN ({placeholders}) AND role = 'trainee'",
        ids,
    )
    valid_ids = [r["id"] for r in cur.fetchall()]
    if not valid_ids:
        conn.close()
        return jsonify({"ok": False, "error": "no_trainees"}), 400

    if action == "approve":
        cur.execute(f"UPDATE users SET approved = 1 WHERE id IN ({placeholders})", valid_ids)
        conn.commit()
        for i in valid_ids:
            audit_log_action("approve", "trainee", i)
        conn.close()
        return jsonify({"ok": True, "message": "تم التفعيل بنجاح."})
    if action == "deactivate":
        cur.execute(f"UPDATE users SET approved = 0 WHERE id IN ({placeholders})", valid_ids)
        conn.commit()
        for i in valid_ids:
            audit_log_action("deactivate", "trainee", i)
        conn.close()
        return jsonify({"ok": True, "message": "تم إلغاء التفعيل بنجاح."})
    if action == "delete":
        cur.execute(f"DELETE FROM users WHERE id IN ({placeholders})", valid_ids)
        conn.commit()
        for i in valid_ids:
            audit_log_action("delete", "trainee", i)
        conn.close()
        return jsonify({"ok": True, "message": "تم الحذف بنجاح."})
    conn.close()
    return jsonify({"ok": False, "error": "invalid"}), 400


@app.route("/admin/trainees/<int:trainee_id>/edit", methods=["POST"])
@login_required
@admin_required
def admin_trainee_edit(trainee_id):
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        return jsonify({"ok": False, "error": "csrf"}), 403
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE id = ? AND role = 'trainee'", (trainee_id,))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    name = (request.form.get("name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    approved = request.form.get("approved")
    if name:
        cur.execute("UPDATE users SET name = ? WHERE id = ?", (name, trainee_id))
    if phone is not None:
        cur.execute("UPDATE users SET phone = ? WHERE id = ?", (phone, trainee_id))
    if approved is not None:
        cur.execute("UPDATE users SET approved = ? WHERE id = ?", (1 if approved in ("1", "true", "on") else 0, trainee_id))
    conn.commit()
    conn.close()
    audit_log_action("edit", "trainee", trainee_id, details=f"name={name}, phone={phone}, approved={approved}")
    return jsonify({"ok": True, "message": "تم الحفظ بنجاح."})


@app.route("/uploads/trainees/<int:uid>/<path:filename>")
@login_required
def serve_trainee_certificate(uid, filename):
    if current_user.role != "admin" and current_user.id != uid:
        return "Forbidden", 403
    from flask import send_from_directory
    dir_path = os.path.join(UPLOAD_TRAINEES, str(uid))
    if not os.path.isdir(dir_path):
        return "Not Found", 404
    return send_from_directory(dir_path, filename, as_attachment=True)


@app.route("/trainer/dashboard")
@login_required
def trainer_dashboard():
    if current_user.role != "trainer" or not current_user.approved:
        flash("غير مصرح أو طلبك قيد المراجعة.", "error")
        return redirect(url_for("landing"))
    ensure_users_updated_at()
    conn = get_conn()
    cur = conn.cursor()
    # بيانات الملف الشخصي (للقسم داخل الداشبورد)
    cur.execute(
        "SELECT id, name, email, phone, cv_path, photo_path, id_card_path, license_path, certificate_path, created_at, updated_at FROM users WHERE id = ? AND role = 'trainer'",
        (current_user.id,),
    )
    row = cur.fetchone()
    if not row:
        profile = {
            "id": current_user.id,
            "name": current_user.name or "",
            "email": current_user.email or "",
            "phone": getattr(current_user, "phone", "") or "",
            "cv_path": None,
            "photo_path": getattr(current_user, "photo_path", None),
            "id_card_path": None,
            "license_path": None,
            "certificate_path": None,
            "created_at": "",
            "updated_at": "",
        }
    else:
        profile = {
            "id": row["id"],
            "name": row["name"] or "",
            "email": row["email"] or "",
            "phone": row["phone"] or "",
            "cv_path": row["cv_path"],
            "photo_path": row["photo_path"],
            "id_card_path": row["id_card_path"],
            "license_path": row["license_path"],
            "certificate_path": row["certificate_path"],
            "created_at": (row["created_at"] or "")[:16] if row["created_at"] else "",
            "updated_at": (row["updated_at"] or "")[:16] if row["updated_at"] else "",
        }
    # فئات وقاعات لقالب إنشاء الدورة داخل الداشبورد
    ensure_courses_schema()
    ensure_course_sessions_table()
    ensure_rooms_table()
    ensure_categories_table()
    ensure_rooms_color_hex()
    cur.execute("SELECT id, name FROM categories ORDER BY name")
    categories = [{"id": r["id"], "name": r["name"] or ""} for r in cur.fetchall()]
    cur.execute("SELECT id, room_name, capacity, color_hex FROM rooms WHERE is_active = 1 ORDER BY room_name")
    rooms = []
    for r in cur.fetchall():
        rooms.append({
            "id": r["id"],
            "room_name": r["room_name"] or "",
            "capacity": r["capacity"] or 0,
            "color_hex": r["color_hex"] if "color_hex" in r.keys() and r["color_hex"] else "#3B82F6",
        })
    conn.close()
    return render_template(
        "trainer_dashboard.html",
        profile=profile,
        categories=categories,
        rooms=rooms,
        csrf_token=get_csrf_token(),
    )


def get_trainee_dashboard_stats(trainee_id):
    """إحصائيات لوحة المتدرب: عدد الدورات المسجلة والمكتملة وعدد الشهادات ونسبة التقدم."""
    ensure_enrollments_table()
    ensure_trainee_certificates_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM enrollments WHERE trainee_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
        (trainee_id,),
    )
    enrolled = cur.fetchone()["cnt"] or 0
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM enrollments WHERE trainee_id = ? AND attendance_status = ? AND COALESCE(booking_status, 'pending') != 'cancelled'",
        (trainee_id, "completed"),
    )
    completed = cur.fetchone()["cnt"] or 0
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM trainee_certificates WHERE trainee_id = ?",
        (trainee_id,),
    )
    certificates_count = cur.fetchone()["cnt"] or 0
    conn.close()
    progress = round((completed / enrolled * 100), 0) if enrolled else 0
    return {
        "enrolled_count": enrolled,
        "completed_count": completed,
        "certificates_count": certificates_count,
        "progress_percent": int(progress),
    }


def trainee_required(f):
    """السماح فقط للمتدربين المعتمدين بالوصول."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "trainee":
            flash("غير مصرح لك بالوصول.", "error")
            return redirect(url_for("landing"))
        if not current_user.approved:
            flash("غير مصرح لك بالوصول.", "error")
            return redirect(url_for("landing"))
        return f(*args, **kwargs)
    return decorated


@app.route("/trainee/dashboard")
@login_required
@trainee_required
def trainee_dashboard():
    stats = get_trainee_dashboard_stats(current_user.id)
    return render_template(
        "trainee/dashboard.html",
        current_page="dashboard",
        trainee_stats=stats,
        csrf_token=get_csrf_token(),
    )


def _today_str():
    return datetime.utcnow().strftime("%Y-%m-%d")


def _course_time_state(start_date, end_date):
    """not_started | active | ended"""
    today = _today_str()
    sd = (start_date or "")[:10] if start_date else ""
    ed = (end_date or "")[:10] if end_date else ""
    if sd and today < sd:
        return "not_started"
    if ed and today > ed:
        return "ended"
    return "active"


def _status_label(state):
    return {"not_started": "لم تبدأ", "active": "نشطة", "ended": "انتهت"}.get(state, "—")


@app.route("/trainee/courses")
@login_required
@trainee_required
def trainee_courses():
    ensure_courses_schema()
    ensure_enrollments_table()
    ensure_course_sessions_table()
    ensure_attachments_table()
    ensure_ratings_table()

    stats = get_trainee_dashboard_stats(current_user.id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, c.title, c.thumbnail_path, c.start_date, c.end_date, c.status,
               u.name AS trainer_name,
               e.id AS enrollment_id,
               e.progress_percent,
               (SELECT COUNT(*) FROM course_sessions s WHERE s.course_id = c.id) AS sessions_count
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        LEFT JOIN users u ON u.id = c.trainer_id
        WHERE e.trainee_id = ? AND COALESCE(e.booking_status, 'pending') != 'cancelled'
        ORDER BY COALESCE(c.start_date, c.created_at) DESC
    """, (current_user.id,))
    rows = cur.fetchall()
    conn.close()

    today = _today_str()
    now = datetime.utcnow()
    courses = []
    for r in rows:
        state = _course_time_state(r["start_date"], r["end_date"])
        start_str = (r["start_date"] or "")[:10] if r["start_date"] else ""
        can_cancel = False
        if state == "not_started" and start_str:
            try:
                start_dt = datetime.strptime(start_str, "%Y-%m-%d")
                can_cancel = (start_dt - now).total_seconds() >= 24 * 3600
            except (ValueError, TypeError):
                pass
        thumb = r["thumbnail_path"] or ""
        if thumb and thumb.startswith("http"):
            thumb_url = thumb
        elif thumb:
            thumb_url = url_for("serve_course_file", course_id=r["id"], filename=os.path.basename(thumb))
        else:
            thumb_url = ""
        courses.append({
            "id": r["id"],
            "title": r["title"] or "",
            "thumbnail_url": thumb_url or "",
            "trainer_name": r["trainer_name"] or "",
            "start_date": start_str,
            "end_date": (r["end_date"] or "")[:10] if r["end_date"] else "",
            "time_state": state,
            "status_label": _status_label(state),
            "progress_percent": int(r["progress_percent"] or 0),
            "sessions_count": int(r["sessions_count"] or 0),
            "enrollment_id": r["enrollment_id"],
            "can_cancel": can_cancel,
        })

    return render_template(
        "trainee/my_courses.html",
        current_page="courses",
        trainee_stats=stats,
        csrf_token=get_csrf_token(),
        courses=courses,
    )


@app.route("/trainee/enrollment/<int:enrollment_id>/cancel", methods=["POST"])
@login_required
@trainee_required
def trainee_enrollment_cancel(enrollment_id):
    """إلغاء الاشتراك من قبل المتدرب — مسموح فقط قبل بداية الدورة بـ 24 ساعة على الأقل."""
    if not check_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
        flash("طلب غير صالح. أعد تحميل الصفحة وحاول مرة أخرى.", "error")
        return redirect(url_for("trainee_courses"))
    ensure_enrollments_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """SELECT e.id, e.trainee_id, e.course_id, c.start_date
           FROM enrollments e
           JOIN courses c ON c.id = e.course_id
           WHERE e.id = ? AND e.trainee_id = ? AND COALESCE(e.booking_status, 'pending') != 'cancelled'""",
        (enrollment_id, current_user.id),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الاشتراك غير موجود أو لا يمكن إلغاؤه.", "error")
        return redirect(url_for("trainee_courses"))
    start_str = (row["start_date"] or "")[:10] if row["start_date"] else ""
    if not start_str:
        conn.close()
        flash("لا يمكن إلغاء الاشتراك لهذه الدورة.", "error")
        return redirect(url_for("trainee_courses"))
    try:
        start_dt = datetime.strptime(start_str, "%Y-%m-%d")
        if (start_dt - datetime.utcnow()).total_seconds() < 24 * 3600:
            conn.close()
            flash("لا يمكن إلغاء الاشتراك؛ يجب أن يكون الإلغاء قبل بداية الدورة بـ 24 ساعة على الأقل.", "error")
            return redirect(url_for("trainee_courses"))
    except (ValueError, TypeError):
        conn.close()
        flash("لا يمكن إلغاء الاشتراك لهذه الدورة.", "error")
        return redirect(url_for("trainee_courses"))
    cur.execute(
        "UPDATE enrollments SET booking_status = 'cancelled' WHERE id = ? AND trainee_id = ?",
        (enrollment_id, current_user.id),
    )
    conn.commit()
    conn.close()
    flash("تم إلغاء الاشتراك في الدورة بنجاح.", "success")
    return redirect(url_for("trainee_courses"))


@app.route("/trainee/course/<int:course_id>")
@login_required
@trainee_required
def trainee_course_detail(course_id):
    ensure_courses_schema()
    ensure_enrollments_table()
    ensure_attachments_table()
    ensure_ratings_table()

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM enrollments WHERE trainee_id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (current_user.id, course_id))
    if not cur.fetchone():
        conn.close()
        flash("غير مسجل في هذه الدورة.", "error")
        return redirect(url_for("trainee_courses"))

    cur.execute("""
        SELECT c.id, c.title, c.short_description, c.thumbnail_path, c.start_date, c.end_date, c.status, c.full_description, c.attendance_method,
               u.name AS trainer_name, u.phone AS trainer_phone,
               e.progress_percent,
               (SELECT COUNT(*) FROM course_sessions s WHERE s.course_id = c.id) AS sessions_count,
               (SELECT AVG(average) FROM ratings WHERE course_id = c.id) AS rating_avg,
               (SELECT COUNT(*) FROM ratings WHERE course_id = c.id) AS rating_count
        FROM courses c
        LEFT JOIN users u ON u.id = c.trainer_id
        JOIN enrollments e ON e.course_id = c.id AND e.trainee_id = ? AND COALESCE(e.booking_status, 'pending') != 'cancelled'
        WHERE c.id = ?
    """, (current_user.id, course_id))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("الدورة غير موجودة.", "error")
        return redirect(url_for("trainee_courses"))

    # تقييم المتدرب الحالي إن وجد (للملء المسبق وإتاحة التعديل)
    cur.execute("""
        SELECT coverage, content_quality, instructor_effectiveness, activities_practical, resources, value_for_money, comment
        FROM ratings WHERE user_id = ? AND course_id = ?
    """, (current_user.id, course_id))
    my_rating_row = cur.fetchone()

    # جلب جلسات الدورة مع معلومات القاعة
    cur.execute("""
        SELECT cs.id, cs.session_date, cs.start_time, cs.end_time, cs.room_id, cs.status,
               r.room_name
        FROM course_sessions cs
        LEFT JOIN rooms r ON r.id = cs.room_id
        WHERE cs.course_id = ?
        ORDER BY cs.session_date, cs.start_time
    """, (course_id,))
    sessions = [dict(s) for s in cur.fetchall()]
    conn.close()

    my_rating = None
    if my_rating_row:
        my_rating = {
            "coverage": int(my_rating_row["coverage"] or 0),
            "content_quality": int(my_rating_row["content_quality"] or 0),
            "instructor_effectiveness": int(my_rating_row["instructor_effectiveness"] or 0),
            "activities_practical": int(my_rating_row["activities_practical"] or 0),
            "resources": int(my_rating_row["resources"] or 0),
            "value_for_money": int(my_rating_row["value_for_money"] or 0),
            "comment": (my_rating_row["comment"] or "").strip(),
        }

    today = _today_str()
    state = _course_time_state(row["start_date"], row["end_date"])
    thumb = row["thumbnail_path"] or ""
    if thumb and thumb.startswith("http"):
        thumb_url = thumb
    elif thumb:
        thumb_url = url_for("serve_course_file", course_id=course_id, filename=os.path.basename(thumb))
    else:
        thumb_url = ""

    stats = get_trainee_dashboard_stats(current_user.id)
    course = {
        "id": row["id"],
        "title": row["title"] or "",
        "short_description": row["short_description"] or "",
        "full_description": row["full_description"] or "",
        "thumbnail_url": thumb_url or "",
        "trainer_name": row["trainer_name"] or "",
        "start_date": (row["start_date"] or "")[:10] if row["start_date"] else "",
        "end_date": (row["end_date"] or "")[:10] if row["end_date"] else "",
        "time_state": state,
        "status_label": _status_label(state),
        "progress_percent": int(row["progress_percent"] or 0),
        "sessions_count": int(row["sessions_count"] or 0),
        "can_download": state in ("active", "ended"),
        "can_rate": state == "ended",
        "rating_avg": round(float(row["rating_avg"] or 0), 2) if row["rating_avg"] else 0,
        "rating_count": int(row["rating_count"] or 0),
        "attendance_method": row["attendance_method"] or "",
        "sessions": sessions,
        "my_rating": my_rating,
    }
    trainer_phone_raw = ((row["trainer_phone"] if "trainer_phone" in row.keys() else "") or "").strip()
    course["trainer_phone"] = trainer_phone_raw
    digits = "".join(c for c in trainer_phone_raw if c.isdigit())
    if len(digits) == 8:
        digits = "965" + digits
    course["trainer_whatsapp_url"] = "https://wa.me/" + digits if digits else ""

    return render_template(
        "trainee/course_detail.html",
        current_page="courses",
        trainee_stats=stats,
        csrf_token=get_csrf_token(),
        course=course,
    )


@app.route("/trainee/course/<int:course_id>/materials")
@login_required
@trainee_required
def trainee_course_materials(course_id):
    ensure_enrollments_table()
    ensure_attachments_table()

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM enrollments WHERE trainee_id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (current_user.id, course_id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_enrolled"}), 403
    cur.execute("SELECT start_date FROM courses WHERE id = ?", (course_id,))
    r = cur.fetchone()
    if not r:
        conn.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    today = _today_str()
    sd = (r["start_date"] or "")[:10] if r["start_date"] else ""
    if sd and today < sd:
        conn.close()
        return jsonify({"ok": False, "error": "not_started", "message": "تحميل المواد متاح بعد بدء الدورة."}), 403

    cur.execute("SELECT id, filename, filepath, mime, size, created_at FROM attachments WHERE course_id = ? ORDER BY created_at DESC", (course_id,))
    rows = cur.fetchall()
    print(f"[MATERIALS] Course {course_id}: Found {len(rows)} attachments")
    for idx, x in enumerate(rows):
        print(f"[MATERIALS] Attachment {idx+1}: id={x['id']}, filename={x['filename']}, filepath={x['filepath']}")
    conn.close()

    items = []
    for x in rows:
        items.append({
            "id": x["id"],
            "filename": x["filename"] or "",
            "mime": x["mime"] or "",
            "size": int(x["size"] or 0),
            "download_url": url_for("trainee_course_download", course_id=course_id, file_id=x["id"]),
        })
    print(f"[MATERIALS] Returning {len(items)} items")
    return jsonify({"ok": True, "items": items})


@app.route("/trainee/course/<int:course_id>/download/<int:file_id>")
@login_required
@trainee_required
def trainee_course_download(course_id, file_id):
    ensure_enrollments_table()
    ensure_attachments_table()

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM enrollments WHERE trainee_id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (current_user.id, course_id))
    if not cur.fetchone():
        conn.close()
        return "Forbidden", 403
    cur.execute("SELECT start_date FROM courses WHERE id = ?", (course_id,))
    r = cur.fetchone()
    if not r:
        conn.close()
        return "Not Found", 404
    today = _today_str()
    sd = (r["start_date"] or "")[:10] if r["start_date"] else ""
    if sd and today < sd:
        conn.close()
        return "Forbidden", 403

    cur.execute("SELECT id, filename, filepath, mime FROM attachments WHERE id = ? AND course_id = ?", (file_id, course_id))
    a = cur.fetchone()
    conn.close()
    if not a:
        return "Not Found", 404

    rel = (a["filepath"] or "").replace("\\", "/").lstrip("/")
    fname = a["filename"] or os.path.basename(rel or "file")
    if not rel or not rel.startswith("uploads/"):
        rel = f"uploads/courses/{course_id}/{fname}"
    abs_path = os.path.join(BASE_DIR, rel)
    if not os.path.isfile(abs_path):
        return "Not Found", 404

    from flask import send_file
    return send_file(abs_path, as_attachment=True, download_name=a["filename"] or "file", mimetype=a["mime"] or "application/octet-stream")


@app.route("/trainee/course/<int:course_id>/rate", methods=["POST"])
@login_required
@trainee_required
def trainee_course_rate(course_id):
    print(f"[RATING] Received rating request for course {course_id} from user {current_user.id}")
    print(f"[RATING] Content-Type: {request.content_type}")
    print(f"[RATING] Form data: {dict(request.form)}")
    
    # استقبال البيانات من Form أو JSON
    if request.content_type and "application/json" in request.content_type:
        data = request.get_json(silent=True) or {}
        csrf_val = data.get("csrf_token") or request.headers.get("X-CSRF-Token")
    else:
        data = request.form
        csrf_val = data.get("csrf_token") or request.headers.get("X-CSRF-Token")

    print(f"[RATING] CSRF token received: {bool(csrf_val)}")
    
    if not check_csrf(csrf_val):
        print("[RATING] CSRF validation failed")
        return jsonify({"ok": False, "error": "csrf", "message": "طلب غير صالح. أعد تحميل الصفحة وحاول مرة أخرى."}), 403

    ensure_enrollments_table()
    ensure_ratings_table()

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM enrollments WHERE trainee_id = ? AND course_id = ? AND COALESCE(booking_status, 'pending') != 'cancelled'", (current_user.id, course_id))
    if not cur.fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "not_enrolled", "message": "أنت غير مسجل في هذه الدورة."}), 403
    cur.execute("SELECT end_date FROM courses WHERE id = ?", (course_id,))
    r = cur.fetchone()
    if not r:
        conn.close()
        return jsonify({"ok": False, "error": "not_found", "message": "الدورة غير موجودة."}), 404
    today = _today_str()
    ed = (r["end_date"] or "")[:10] if r["end_date"] else ""
    if not ed or today <= ed:
        conn.close()
        return jsonify({"ok": False, "error": "not_ended", "message": "يمكن التقييم بعد انتهاء الدورة."}), 403

    def v(name):
        val = data.get(name)
        if isinstance(val, str):
            try:
                val = int(val)
            except (ValueError, TypeError):
                val = None
        elif not isinstance(val, int):
            val = None
        if val is None or val < 1 or val > 5:
            raise ValueError(name)
        return val

    print(f"[RATING] Validating rating data: {dict(data)}")
    
    try:
        coverage = v("coverage")
        content_quality = v("content_quality")
        instructor_effectiveness = v("instructor_effectiveness")
        activities_practical = v("activities_practical")
        resources = v("resources")
        value_for_money = v("value_for_money")
        print(f"[RATING] Validated ratings - coverage:{coverage}, content_quality:{content_quality}, instructor:{instructor_effectiveness}, activities:{activities_practical}, resources:{resources}, value:{value_for_money}")
    except ValueError as ex:
        conn.close()
        missing = str(ex) if ex else ""
        print(f"[RATING] Validation failed - missing field: {missing}")
        return jsonify({
            "ok": False,
            "error": "validation",
            "message": f"يرجى اختيار تقييم من 1 إلى 5 لكل بند. (الحقل الناقص: {missing})" if missing else "يرجى اختيار تقييم من 1 إلى 5 لكل بند.",
        }), 400

    comment = (data.get("comment") or "").strip()[:1000]
    avg = round((coverage + content_quality + instructor_effectiveness + activities_practical + resources + value_for_money) / 6, 2)

    cur.execute("SELECT id FROM ratings WHERE user_id = ? AND course_id = ?", (current_user.id, course_id))
    existing = cur.fetchone()
    print(f"[RATING] Existing rating found: {existing is not None}")
    
    try:
        if existing:
            print(f"[RATING] Updating existing rating (id: {existing['id']})")
            cur.execute("""
                UPDATE ratings SET coverage=?, content_quality=?, instructor_effectiveness=?,
                activities_practical=?, resources=?, value_for_money=?, average=?, comment=?
                WHERE user_id=? AND course_id=?
            """, (coverage, content_quality, instructor_effectiveness, activities_practical, resources, value_for_money, avg, comment, current_user.id, course_id))
            rows_affected = cur.rowcount
            print(f"[RATING] UPDATE rows affected: {rows_affected}")
        else:
            print(f"[RATING] Inserting new rating")
            cur.execute("""
                INSERT INTO ratings (user_id, course_id, coverage, content_quality, instructor_effectiveness,
                activities_practical, resources, value_for_money, average, comment)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (current_user.id, course_id, coverage, content_quality, instructor_effectiveness, activities_practical, resources, value_for_money, avg, comment))
            rows_affected = cur.rowcount
            print(f"[RATING] INSERT rows affected: {rows_affected}")
        
        conn.commit()
        print(f"[RATING] Transaction committed successfully")
        
        # التحقق من نجاح العملية
        if not existing and rows_affected == 0:
            conn.close()
            print("[RATING] ERROR: INSERT returned 0 rows affected")
            return jsonify({"ok": False, "error": "db", "message": "فشل إدراج التقييم في قاعدة البيانات."}), 500
        if existing and rows_affected == 0:
            conn.close()
            print("[RATING] ERROR: UPDATE returned 0 rows affected")
            return jsonify({"ok": False, "error": "db", "message": "فشل تحديث التقييم في قاعدة البيانات."}), 500
            
    except sqlite3.Error as e:
        conn.rollback()
        conn.close()
        import traceback
        print(f"[RATING] Database error: {e}")
        print(traceback.format_exc())
        return jsonify({"ok": False, "error": "db", "message": f"فشل حفظ التقييم في قاعدة البيانات: {str(e)}"}), 500

    cur.execute("SELECT AVG(average) AS a, COUNT(*) AS c FROM ratings WHERE course_id = ?", (course_id,))
    rr = cur.fetchone()
    conn.close()
    success_message = "تم تعديل التقييم بنجاح." if existing else "تم حفظ التقييم بنجاح."
    return jsonify({
        "ok": True,
        "message": success_message,
        "my_average": avg,
        "rating_avg": round(float(rr["a"] or 0), 2),
        "rating_count": int(rr["c"] or 0),
    })


@app.route("/trainee/certificates")
@login_required
@trainee_required
def trainee_certificates():
    ensure_trainee_certificates_table()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, file_path, name, created_at FROM trainee_certificates WHERE trainee_id = ? ORDER BY created_at DESC",
        (current_user.id,),
    )
    rows = cur.fetchall()
    conn.close()
    certificates = []
    for r in rows:
        download_url = url_for("serve_trainee_certificate", uid=current_user.id, filename=r["file_path"])
        certificates.append({
            "id": r["id"],
            "name": r["name"] or "شهادة",
            "file_path": r["file_path"],
            "created_at": (r["created_at"] or "")[:10],
            "download_url": download_url,
        })
    stats = get_trainee_dashboard_stats(current_user.id)
    return render_template(
        "trainee/dashboard.html",
        current_page="certificates",
        trainee_stats=stats,
        certificates=certificates,
        csrf_token=get_csrf_token(),
    )


@app.route("/trainee/change-password", methods=["GET", "POST"])
@login_required
@trainee_required
def change_password():
    errors = []
    if request.method == "POST":
        current_password = request.form.get("current_password") or ""
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        
        # التحقق من كلمة المرور الحالية
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT password_hash FROM users WHERE id = ?", (current_user.id,))
        row = cur.fetchone()
        conn.close()
        
        if not row or not check_password_hash(row["password_hash"], current_password):
            errors.append("كلمة المرور الحالية غير صحيحة.")
        
        if not new_password or len(new_password) < 6:
            errors.append("كلمة المرور الجديدة يجب أن تكون 6 أحرف على الأقل.")
        
        if new_password != confirm_password:
            errors.append("تأكيد كلمة المرور غير مطابق.")
        
        if not errors:
            pw_hash = generate_password_hash(new_password, method="scrypt")
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, current_user.id))
            conn.commit()
            conn.close()
            flash("تم تغيير كلمة المرور بنجاح.", "success")
            return redirect(url_for("trainee_dashboard"))
    
    stats = get_trainee_dashboard_stats(current_user.id)
    return render_template(
        "trainee/dashboard.html",
        current_page="change_password",
        trainee_stats=stats,
        csrf_token=get_csrf_token(),
        errors=errors,
    )


@app.route("/admin/change-password", methods=["GET", "POST"])
@login_required
@admin_required
def admin_change_password():
    """تغيير كلمة المرور (GET → قسم في اللوحة، POST → معالجة ثم توجيه)."""
    if request.method == "GET":
        return redirect(url_for("admin_dashboard") + "#section-change-password")

    errors = []
    current_password = request.form.get("current_password") or ""
    new_password = request.form.get("new_password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT password_hash FROM users WHERE id = ?", (current_user.id,))
    row = cur.fetchone()
    conn.close()

    if not row or not check_password_hash(row["password_hash"], current_password):
        errors.append("كلمة المرور الحالية غير صحيحة.")
    if not new_password or len(new_password) < 6:
        errors.append("كلمة المرور الجديدة يجب أن تكون 6 أحرف على الأقل.")
    if new_password != confirm_password:
        errors.append("تأكيد كلمة المرور غير مطابق.")

    if not errors:
        pw_hash = generate_password_hash(new_password, method="scrypt")
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, current_user.id))
        conn.commit()
        conn.close()
        flash("تم تغيير كلمة المرور بنجاح.", "success")
        return redirect(url_for("admin_dashboard"))

    session["admin_password_errors"] = errors
    return redirect(url_for("admin_dashboard") + "#section-change-password")


@app.route("/trainer/change-password", methods=["GET", "POST"])
@login_required
def trainer_change_password():
    """تغيير كلمة المرور للمدرب."""
    if current_user.role != "trainer" or not getattr(current_user, "approved", True):
        flash("غير مصرح لك بالوصول.", "error")
        return redirect(url_for("landing"))
    errors = []
    if request.method == "POST":
        current_password = request.form.get("current_password") or ""
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT password_hash FROM users WHERE id = ?", (current_user.id,))
        row = cur.fetchone()
        conn.close()

        if not row or not check_password_hash(row["password_hash"], current_password):
            errors.append("كلمة المرور الحالية غير صحيحة.")

        if not new_password or len(new_password) < 6:
            errors.append("كلمة المرور الجديدة يجب أن تكون 6 أحرف على الأقل.")

        if new_password != confirm_password:
            errors.append("تأكيد كلمة المرور غير مطابق.")

        if not errors:
            pw_hash = generate_password_hash(new_password, method="scrypt")
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, current_user.id))
            conn.commit()
            conn.close()
            flash("تم تغيير كلمة المرور بنجاح.", "success")
            return redirect(url_for("trainer_dashboard"))

    return render_template(
        "trainer/change_password.html",
        csrf_token=get_csrf_token(),
        errors=errors,
    )


# Serve uploaded trainer files (optional: add auth so only admin can download)
@app.route("/uploads/trainers/<int:uid>/<path:filename>")
@login_required
def serve_upload(uid, filename):
    if current_user.role != "admin" and current_user.id != uid:
        return "Forbidden", 403
    from flask import send_from_directory
    dir_path = os.path.join(UPLOAD_BASE, str(uid))
    return send_from_directory(dir_path, filename, as_attachment=False)


# Serve course thumbnail/files (قراءة فقط — لعرض الصور في لوحة المدرب والكروت)
@app.route("/uploads/courses/<int:course_id>/<path:filename>")
def serve_course_file(course_id, filename):
    from flask import send_from_directory
    dir_path = os.path.join(UPLOAD_COURSES, str(course_id))
    if not os.path.isdir(dir_path):
        return "Not Found", 404
    return send_from_directory(dir_path, filename, as_attachment=False)


if __name__ == "__main__":
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    os.makedirs(UPLOAD_BASE, exist_ok=True)
    os.makedirs(UPLOAD_TRAINEES, exist_ok=True)
    os.makedirs(UPLOAD_COURSES, exist_ok=True)
    app.run(debug=True, port=5000)
