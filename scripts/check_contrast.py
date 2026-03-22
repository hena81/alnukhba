# FILE: scripts/check_contrast.py
"""
Check contrast ratio for foreground/background pairs (WCAG 2.1).
Usage: python scripts/check_contrast.py
Or: python scripts/check_contrast.py "#6366F1" "#ffffff"
Expects hex colors. Outputs ratio and AA/AAA pass/fail.
"""
import sys
import re

def hex_to_rgb(hex_str):
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))

def luminance(r, g, b):
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

def contrast_ratio(l1, l2):
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)

def main():
    pairs = [
        ("#6366F1", "#ffffff", "Primary on white"),
        ("#0f172a", "#f8fafc", "Text on bg"),
        ("#ffffff", "#6366F1", "White on primary"),
        ("#1e293b", "#f8fafc", "Dark card text on light"),
        ("#64748b", "#ffffff", "Muted on white"),
    ]
    if len(sys.argv) >= 3:
        fg, bg = sys.argv[1], sys.argv[2]
        if re.match(r"^#[\da-fA-F]{3,6}$", fg) and re.match(r"^#[\da-fA-F]{3,6}$", bg):
            pairs = [(fg, bg, "Custom")]
    for fg_hex, bg_hex, label in pairs:
        r1, g1, b1 = hex_to_rgb(fg_hex)
        r2, g2, b2 = hex_to_rgb(bg_hex)
        l1 = luminance(r1, g1, b1)
        l2 = luminance(r2, g2, b2)
        ratio = contrast_ratio(l1, l2)
        aa = "pass" if ratio >= 4.5 else "fail"
        aaa = "pass" if ratio >= 7 else "fail"
        print(f"{label}: {fg_hex} / {bg_hex} -> ratio {ratio:.2f} | AA(4.5) {aa} | AAA(7) {aaa}")

if __name__ == "__main__":
    main()
