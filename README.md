# Elite Training Center - Landing Page UI

## نظرة عامة

واجهة مستخدم Enterprise UI لقسم عرض الدورات في صفحة الهبوط باستخدام تقنيات:
- **Glassmorphism**: تأثيرات الزجاج الشفاف مع blur
- **Neon Accents**: ألوان نيون مميزة (cyan, pink, gold)
- **Dark Mode**: وضع داكن كامل مع دعم تفضيلات النظام
- **RTL Support**: دعم كامل للغة العربية من اليمين لليسار

## الملفات المطلوبة

### Templates
- `templates/landing.html` - الصفحة الرئيسية مع Hero Section وقسم الدورات
- `templates/partials/_course_card.html` - مكون كارت الدورة القابل لإعادة الاستخدام

### Stylesheets
- `static/css/theme.css` - Design tokens، متغيرات CSS، تأثيرات glass/neon، dark mode

### JavaScript
- `static/js/ui_theme.js` - إدارة Dark Mode toggle و localStorage
- `static/js/courses_carousel.js` - Swiper carousel والاشتراك في الدورات

### Configuration
- `design-tokens.json` - لوحة الألوان والمسافات والقيم التصميمية

## المكتبات الخارجية (CDN)

### Tailwind CSS
```html
<!-- يجب إضافة Tailwind CSS Play CDN في base.html -->
<script src="https://cdn.tailwindcss.com"></script>
```

### Swiper.js
```html
<!-- يتم تحميله تلقائياً من CDN في landing.html -->
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.css">
<script src="https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.js"></script>
```

## التكامل مع Flask

### 1. تحديث Route في app.py
```python
@app.route("/")
def landing():
    # جلب الدورات من قاعدة البيانات
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, c.title, c.short_description, c.thumbnail_path, 
               c.price, c.currency, c.start_date, c.end_date, c.status,
               c.capacity, c.level,
               u.name AS trainer_name,
               COUNT(e.id) AS enrolled_count
        FROM courses c
        LEFT JOIN users u ON u.id = c.trainer_id
        LEFT JOIN enrollments e ON e.course_id = c.id
        WHERE c.status = 'approved'
        GROUP BY c.id
        ORDER BY c.created_at DESC
        LIMIT 12
    """)
    courses = []
    for row in cur.fetchall():
        courses.append({
            'id': row['id'],
            'title': row['title'],
            'thumbnail_url': url_for('serve_course_file', course_id=row['id'], filename=row['thumbnail_path'].split('/')[-1]) if row['thumbnail_path'] else None,
            'price': row['price'] or 0,
            'currency': row['currency'] or 'SAR',
            'start_date': row['start_date'][:10] if row['start_date'] else None,
            'end_date': row['end_date'][:10] if row['end_date'] else None,
            'display_status': 'active',  # يمكن حسابها بناءً على التواريخ
            'trainer_name': row['trainer_name'],
            'capacity': row['capacity'] or 0,
            'enrolled_count': row['enrolled_count'] or 0,
            'is_new': False  # يمكن حسابها بناءً على تاريخ الإنشاء
        })
    conn.close()
    return render_template('landing.html', courses=courses)
```

### 2. إضافة Route للاشتراك
```python
@app.route("/courses/<int:course_id>/subscribe", methods=["POST"])
@login_required
def course_subscribe(course_id):
    if request.is_json:
        data = request.get_json()
        # منطق الاشتراك هنا
        # ...
        return jsonify({"success": True, "message": "تم الاشتراك بنجاح"})
    return jsonify({"success": False, "message": "طلب غير صالح"}), 400
```

### 3. تحديث base.html
تأكد من إضافة Tailwind CSS Play CDN:
```html
<script src="https://cdn.tailwindcss.com"></script>
```

## تخصيص الألوان

### تعديل Design Tokens
افتح `static/css/theme.css` وعدّل المتغيرات في `:root`:

```css
:root {
  --color-neon-cyan: #00F5FF;  /* لون النيون السماوي */
  --color-neon-pink: #FF4DFF;   /* لون النيون الوردي */
  --color-neon-gold: #D4AF37;   /* لون الذهبي */
  --color-elite-blue: #1E3A8A;  /* اللون الأساسي الأزرق */
}
```

### تعديل Opacity والـ Blur
```css
:root {
  --glass-bg-light: rgba(255, 255, 255, 0.1);  /* شفافية الخلفية */
  --glass-blur: blur(16px);                      /* قوة الـ blur */
}
```

## الوصولية (Accessibility)

- جميع الأزرار والروابط تحتوي على `aria-label` مناسب
- دعم التنقل بلوحة المفاتيح (keyboard navigation)
- Focus outlines واضحة للعناصر التفاعلية
- Contrast ratios متوافقة مع WCAG AA
- ARIA roles و attributes مناسبة

## الأداء

- Lazy loading للصور (`loading="lazy"`)
- Swiper.js محمّل من CDN مع fallback
- CSS variables للتحسين
- Minimal JavaScript footprint

## المتصفحات المدعومة

- Chrome/Edge (أحدث إصدارين)
- Firefox (أحدث إصدارين)
- Safari (أحدث إصدارين)
- Fallback للـ backdrop-filter في المتصفحات القديمة

## ملاحظات التطوير

1. **الصور**: ضع صورة placeholder في `static/images/placeholder_thumb.png`
2. **CSRF Token**: تأكد من إضافة meta tag في base.html:
   ```html
   <meta name="csrf-token" content="{{ csrf_token() }}">
   ```
3. **User Status**: يتم تعيين `window.ELITE_USER_LOGGED_IN` في landing.html بناءً على حالة تسجيل الدخول

## التخصيصات المستقبلية

- إضافة micro-interactions (like/share)
- A/B testing للـ CTAs
- تحسين Lighthouse score (>90)
- إضافة wishlist functionality
