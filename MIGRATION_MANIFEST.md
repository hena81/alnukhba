# FILE: MIGRATION_MANIFEST.md
# UI Migration Manifest — Modern Minimal + Soft Gradients

## List of Modified Files
| Path | Change |
|------|--------|
| `templates/base.html` | Design tokens, theme.css link, dark init script, ui_theme.js, extended Tailwind config, message styles dark-aware |
| `templates/admin_dashboard.html` | section-categories: MIGRATED comment, CSS vars use --color-primary-start/end from theme |
| `static/css/theme.css` | Replaced neon/glass with Modern Minimal tokens (--color-primary-start/end, --bg, --card-bg, --text, --muted, --success, --danger, --glass-blur); a11y focus + reduced-motion |
| `static/js/ui_theme.js` | Support multiple .theme-toggle elements; getThemeToggles(); bindToggles() on DOMContentLoaded |

## List of New Files
| Path | Purpose |
|------|---------|
| `design-tokens.json` | Palette, spacing, radii, shadows, typography for docs and tooling |
| `tailwind.config.js` | Theme extend (colors, fonts), darkMode class, safelist; for CLI build if needed |
| `templates/partials/_navbar.html` | Reusable navbar with theme tokens and optional theme toggle |
| `templates/partials/_footer.html` | Reusable footer with theme tokens |
| `templates/partials/_card_course.html` | Course card macro using theme-card, theme-btn-primary |
| `templates/partials/_form_input.html` | Reusable labeled input (theme-input, a11y) |
| `templates/partials/_modal_confirm.html` | Reusable confirm dialog (theme-card, a11y) |
| `scripts/check_contrast.py` | Contrast ratio check for hex color pairs (WCAG AA/AAA) |
| `README_UI_MIGRATION.md` | How to test, rollback, and env notes |
| `MIGRATION_MANIFEST.md` | This file |
| `static/images/placeholders/placeholder_thumb.svg` | Placeholder SVG for course thumbnails (optional; some pages use `images/placeholder_thumb.png`) |

## Install / Test Locally
1. `cd /path/to/project`
2. `python app.py`
3. Open `http://127.0.0.1:5000` and test main flows; confirm no backend errors.

## Rollback (Git)
```bash
git checkout main -- templates/ static/css/theme.css
git status
# Remove new files if desired:
# rm design-tokens.json tailwind.config.js scripts/check_contrast.py README_UI_MIGRATION.md MIGRATION_MANIFEST.md
# rm templates/partials/_navbar.html templates/partials/_footer.html templates/partials/_card_course.html templates/partials/_form_input.html templates/partials/_modal_confirm.html
# rm -r static/images/placeholders
```

## Manual Review
- **Images**: Replace `static/images/placeholders/placeholder_thumb.svg` with a proper PNG if needed; some templates still reference `images/placeholder_thumb.png` (root of images).
- **Translations**: All copy remains in Arabic; no i18n changes.
- **Landing/Trainer/Trainee**: Partials (_navbar, _footer, _card_course) are available; integrate into landing/trainer/trainee templates as needed for full consistency.
