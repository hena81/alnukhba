# تسجيل الحضور — UI Mockup & Structure

## Layout hierarchy (SaaS dashboard)

```
┌─────────────────────────────────────────────────────────────────┐
│  تسجيل الحضور                                          [Page title H2]
│  اختر الدورة وتاريخ الجلسة، ثم استرجع...              [Supporting text]
├─────────────────────────────────────────────────────────────────┤
│  ┌─ Filters card (rounded-2xl, border, shadow-sm) ─────────────┐ │
│  │  الدورة           جلسة/تاريخ    [استرجاع المشتركين] [تسجيل الحضور] │
│  │  [select]         [select]      [primary btn]    [save btn]  │
│  │  ◀ status message (aria-live)                               │ │
│  └─────────────────────────────────────────────────────────────┘ │
│  ┌─ Trainees list card ────────────────────────────────────────┐ │
│  │  قائمة المتدربين                                              │ │
│  │  حدّد الحاضرين ثم اضغط «تسجيل الحضور».                        │ │
│  ├─────────────────────────────────────────────────────────────┤ │
│  │  [Empty state: icon + "لم يتم تحميل أي مشتركين" + CTA]       │ │
│  │  — or —                                                      │ │
│  │  ┌─ Row ────────────────────────────────────────────────┐   │ │
│  │  │  اسم المتدرب                    آخر تسجيل: ...  [☐]   │   │ │
│  │  └───────────────────────────────────────────────────────┘   │ │
│  │  ┌─ Row ────────────────────────────────────────────────┐   │ │
│  │  │  ...                                                  │   │ │
│  │  └───────────────────────────────────────────────────────┘   │ │
│  └─────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Design tokens used

| Token | Value | Usage |
|-------|--------|--------|
| Spacing scale | 4, 6, 8 (×4px) | gap-4, gap-6, p-6, p-8, mt-6, mt-8 |
| Typography | 2xl/3xl title, base/sm body | Clear hierarchy |
| Radius | rounded-xl, rounded-2xl | Cards and inputs |
| Touch target | min-h-[44px] | WCAG 2.5.5 |
| Focus | ring-2 ring-primary/20 ring-offset-2 | Visible focus (WCAG 2.4.7) |
| Motion | transition duration-200, active:scale-[0.98] | Micro-interactions; disabled when prefers-reduced-motion |

## Responsive breakpoints

- **Default:** Single column; buttons stack or wrap.
- **sm:** Padding and typography step up; empty state padding increased.
- **lg:** 4-column grid for filters (Course | Session | Buttons); list max-height 420px.

## Accessibility (WCAG)

- `aria-labelledby="attendance-heading"` on section.
- `aria-live="polite"` and `aria-atomic="true"` on status message.
- `aria-required` and `aria-disabled` on selects.
- `aria-label` on icon buttons; `sr-only` hint for course select.
- Checkbox `aria-label="حضور [اسم]"` per row.
- Focus visible on all controls; reduced-motion respected.
