# FILE: README_UI_MIGRATION.md
# UI Migration: Modern Minimal + Soft Gradients

## Overview
This document describes the UI migration to a **Modern Minimal + Soft Gradients** design system. Changes are limited to front-end (templates, static CSS/JS); backend routes and behavior are unchanged.

## Design Tokens
- **Palette**: Primary gradient `#6366F1` → `#3B82F6`; secondary `#06B6D4`; neutrals (slate scale); success/danger from Tailwind defaults.
- **Typography**: Poppins + Tajawal (Arabic). See `design-tokens.json` and `static/css/theme.css`.
- **Cards**: `theme-card` (white/dark bg, shadow-sm, rounded-xl).
- **Buttons**: `theme-btn-primary` for CTA; outline for secondary.
- **Inputs**: `theme-input` with focus ring `ring-2 ring-indigo-500`.

## Local Testing
1. Ensure Python env is active and deps installed.
2. Run: `python app.py`
3. Open: `http://127.0.0.1:5000` (or your configured host/port).
4. Test: Landing, Login, Admin dashboard → الفئات, Trainee/Trainer dashboards.
5. Toggle dark mode (if theme toggle is present); refresh and confirm preference persists (localStorage `elite-training-theme`).

## Rollback (Git)
```bash
git checkout main -- templates/ static/css/theme.css static/js/ui_theme.js
# If you created a branch for migration:
git checkout main
git branch -D ui/modern-minimal
```
Or revert a specific commit:
```bash
git revert <commit-hash> --no-edit
```

## Environment / Build
- **Tailwind**: Project uses **Tailwind Play CDN**; no npm/yarn required for current setup.
- Optional: To use a built CSS pipeline, run `npx tailwindcss -i ./static/css/theme.css -o ./static/css/theme.out.css` using `tailwind.config.js` (see repo root).

## Accessibility
- Focus visible: `*:focus-visible` uses primary color ring; contrast ≥ 4.5:1 for body text.
- Reduced motion: `prefers-reduced-motion: reduce` disables animations in `theme.css`.
- Modals: `role="dialog"`, `aria-modal="true"`, `aria-labelledby` / `aria-describedby` where used.
- Contrast check: run `python scripts/check_contrast.py` to verify key color pairs.

## Files Touched
See `MIGRATION_MANIFEST.md` for the full list of added/modified files.
