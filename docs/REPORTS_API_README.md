# FILE: docs/REPORTS_API_README.md
# تقرير التسجيلات والإيرادات — واجهة التقارير وواجهات API

## نظرة عامة

واجهة تقارير متكاملة تعرض **تقرير التسجيلات (Enrollments)** و**تقرير الإيرادات/المدفوعات (Payments & Revenue)** للوحة أدمن مركز التدريب.  
التقنيات: Flask + Jinja2 + Tailwind + SQLite. كل endpoint مؤمن بـ `@login_required` و `@admin_required` ويستخدم prepared statements.

---

## الملفات المضافة/المعدّلة

| الملف | الوصف |
|-------|--------|
| `templates/admin/reports_enrollments_revenue.html` | صفحة التقارير: فلاتر، جدول تسجيلات، مخطط إيرادات، KPI، تصدير |
| `static/js/admin/reports_enrollments_revenue.js` | منطق الواجهة: طلبات API، جدول، رسم بياني، ترقيم، روابط التصدير |
| `templates/admin/reports_courses_ratings.html` | صفحة أداء الدورات والتقييمات: فلاتر، جدول دورات، مخطط أعمدة، رادار تقييمات، تعليقات ومراجعة |
| `static/js/admin/reports_courses_ratings.js` | Chart.js (Bar + Radar)، جدول، تعليقات، تصدير، moderation |
| `db/queries_reports.sql` | استعلامات SQL موثقة (معاملات مُعلمة) لتقارير الأداء والتقييمات |
| `app.py` | مسارات: `/admin/reports`, `/admin/reports/courses-ratings`؛ API: reports/enrollments، reports/revenue، reports/enrollments/export؛ courses/performance، courses/ratings، comments/recent، comments/moderate، comments/export |

---

## كيفية التجربة محلياً

### 1. تشغيل التطبيق

```bash
cd "C:\Users\HANI\Music\training center1"
# إنشاء بيئة افتراضية وتفعيلها إن لزم
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
# تشغيل السيرفر
python app.py
# أو: flask run
```

افتح المتصفح على: `http://127.0.0.1:5000` (أو المنفذ المعرّف في المشروع).

### 2. تسجيل الدخول كأدمن

- سجّل الدخول بحساب له دور **admin**.
- من لوحة التحكم، من القائمة الجانبية اختر **التقارير** للانتقال إلى:
  - **صفحة التقارير:**  
    `http://127.0.0.1:5000/admin/reports`

### 3. تجربة واجهة التقارير من المتصفح

- **الفلاتر:** حدد تاريخ من/إلى، دورة، مدرب، حالة الدفع، واختيارياً حقل البحث (متدرب/دورة)، ثم اضغط **تشغيل التقرير**.
- **جدول التسجيلات:** يظهر بعد تشغيل التقرير مع ترقيم الصفحات (عرض 10/25/50).
- **الإيرادات:** ملخص KPI (مجموع الإيرادات، متوسط الدفع، عدد الدفعات المعلقة) + مخطط خطي (حسب الشهر أو حسب الدورة).
- **التصدير:** أزرار **تصدير CSV** و **تصدير Excel** تستخدم نفس الفلاتر الحالية وتُحمّل الملف كـ attachment.

### 4. تجربة Endpoints يدوياً (مع جلسة أدمن)

يجب أن تكون مسجلاً كأدمن (Cookie جلسة). يمكن استخدام نفس المتصفح بعد تسجيل الدخول أو أداة مثل Postman مع إرسال cookies الجلسة.

**أ) قائمة التسجيلات (مع فلاتر وترقيم):**

```http
GET /admin/api/reports/enrollments?from=2024-01-01&to=2025-12-31&page=1&per_page=10
```

معاملات اختيارية: `course`, `trainer`, `status`, `search`, `from`, `to`, `page`, `per_page`.

**مثال استجابة:**

```json
{
  "ok": true,
  "rows": [
    {
      "id": 1,
      "user_id": 5,
      "user_name": "أحمد",
      "course_id": 2,
      "course_title": "دورة Python",
      "enrolled_at": "2025-01-15T10:00:00",
      "payment_status": "confirmed",
      "payment_amount": 500.0,
      "trainer_id": 3,
      "trainer_name": "محمد"
    }
  ],
  "total_count": 42,
  "page": 1,
  "per_page": 10
}
```

**ب) الإيرادات (للمخطط والملخص):**

```http
GET /admin/api/reports/revenue?from=2024-01-01&to=2025-12-31&group_by=month
```

معاملات اختيارية: `from`, `to`, `group_by` (قيم: `month` أو `course`).

**مثال استجابة:**

```json
{
  "ok": true,
  "labels": ["2024-01", "2024-02", "2024-03"],
  "values": [1200.5, 800.0, 1500.0],
  "summary": {
    "total_revenue": 3500.5,
    "avg_payment": 583.42,
    "payments_count": 6,
    "pending_count": 2
  }
}
```

**ج) تصدير التسجيلات (CSV أو Excel):**

```http
GET /admin/api/reports/enrollments/export?from=2024-01-01&to=2025-12-31&format=csv
GET /admin/api/reports/enrollments/export?from=2024-01-01&to=2025-12-31&format=xlsx
```

نفس معاملات الفلتر المدعومة في قائمة التسجيلات (مثل `course`, `trainer`, `status`, `from`, `to`).  
الاستجابة: ملف مرفق (attachment) باسم `enrollments_report.csv` أو `enrollments_report.xlsx`.

---

## استعلامات SQL (مرجع — مهيأة لـ SQLite ومعاملات مُعلمة)

- **عدد التسجيلات في فترة:**
  - `SELECT COUNT(*) FROM enrollments e ... WHERE date(e.created_at) BETWEEN ? AND ?` (مع فلاتر إضافية عبر `where_parts`).

- **تسجيلات مفصل مع مستخدم/دورة/دفع:**
  - الاستعلام الفعلي في الكود يربط:
    - `enrollments e`
    - `users u` (متدرب)
    - `courses c`
    - `users t` (مدرب)
    - `payments p` (LEFT JOIN)
  - وتصفية التاريخ: `date(e.created_at) >= ?` و `date(e.created_at) <= ?`.

- **الإيرادات الشهرية (آخر 12 شهر أو حسب from/to):**
  - `SELECT strftime('%Y-%m', created_at) AS ym, SUM(amount) FROM payments WHERE status='confirmed' AND ... GROUP BY strftime('%Y-%m', created_at) ORDER BY ym`.

جميع القيم القادمة من الطلب (تواريخ، معرفات، نصوص بحث) تُمرّر كمعاملات (`?`) وليس تركيب نصي لاستعلام SQL.

---

## تقرير أداء الدورات والتقييمات (Course Performance & Ratings)

### الصفحة والواجهة

- **URL:** `http://127.0.0.1:5000/admin/reports/courses-ratings`
- **الوصول:** من لوحة التحكم → **أداء الدورات والتقييمات** في القائمة الجانبية.

### الفلاتر

فئة، مدرب، نطاق تاريخ (من/إلى)، حالة الدورة، حد أدنى لعدد المسجلين. بعد الضغط على **تشغيل التقرير** يتم جلب:
- **جدول أعلى الدورات:** الدورة، عدد المسجلين، نسبة الاكتمال %، متوسط التقييم، الإيرادات، وزر **تفصيل** (يحدّث رسم التقييمات للدورة المختارة).
- **مخطط أعمدة (Bar):** أعلى 10 دورات حسب عدد التسجيلات.
- **رسم رادار (Radar):** متوسط البنود الستة للتقييم (التغطية، جودة المحتوى، فعالية المدرب، الأنشطة العملية، الموارد، القيمة مقابل المبلغ) — إما لجميع الدورات المفلترة أو لدورة محددة من القائمة المنسدلة.
- **قائمة تعليقات حديثة:** مع قائمة منسدلة لكل تعليق لوضع علامة **مراجعة (moderation):** قيد المراجعة، معتمد، مخفي، مُعلّم. زر **تصدير التعليقات** يحمّل CSV بالفلاتر الحالية.

### واجهات API المستخدمة

| Method | Endpoint | الوصف |
|--------|----------|--------|
| GET | `/admin/api/courses/performance` | أداء الدورات: `category`, `trainer`, `from`, `to`, `status`, `min_enrolled`, `limit`. |
| GET | `/admin/api/courses/ratings` | متوسط البنود الستة: `course_id` (اختياري), `from`, `to`, `category`, `trainer`. |
| GET | `/admin/api/comments/recent` | تعليقات حديثة: `course_id`, `from`, `to`, `limit`. |
| POST | `/admin/api/comments/moderate` | Body: `{ "comment_id": number, "action": "approved" \| "hidden" \| "flagged" \| "pending" }`. |
| GET | `/admin/api/comments/export` | تصدير التعليقات كـ CSV: نفس معاملات الفلتر + `limit`. |

### استعلامات SQL (مرجع)

الاستعلامات الموثقة في `db/queries_reports.sql` (معاملات مُعلمة لـ SQLite). جدول `ratings` يدعم عموداً اختيارياً `moderation_status` (يُضاف تلقائياً عند الحاجة).

---

## الحماية والجودة

- كل المسارات المذكورة محمية بـ `@login_required` و `@admin_required`.
- استعلامات SQL تستخدم معاملات مُعلمة فقط (prepared statements).
- التصدير يطبّق نفس فلاتر التقرير دون تعريض استعلامات جديدة للحقن.

---

## ملاحظات

- **PDF:** الطلب الوظيفي يذكر تصدير CSV/PDF؛ التصدير الحالي يدعم **CSV** و **Excel (xlsx)**. إضافة PDF يمكن أن تتم لاحقاً (مثلاً عبر reportlab أو WeasyPrint) مع قالب فاتورة إذا لزم.
- **قاعدة البيانات:** الجداول `enrollments` و `payments` و `courses` و `users` يُفترض أن تكون موجودة أو تُنشأ عبر دوال `ensure_*` في التطبيق.
