// FILE: tailwind.config.js
// Use with Tailwind CLI build. Current project uses Play CDN; this aligns CDN extend in base.html and design-tokens.

module.exports = {
  content: [
    './templates/**/*.html',
    './static/js/**/*.js',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: '#0f172a',
          start: '#6366F1',
          end: '#3B82F6',
        },
        accent: '#d4af37',
        accentLight: '#f0d78c',
      },
      fontFamily: {
        arabic: ['Tajawal', 'Cairo', 'sans-serif'],
        sans: ['Poppins', 'Inter', 'Tajawal', 'Cairo', 'sans-serif'],
      },
      boxShadow: {
        'card': '0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)',
      },
      borderRadius: {
        'xl': '1.25rem',
      },
    },
  },
  plugins: [],
  safelist: [
    'dark:bg-slate-800',
    'dark:text-slate-100',
    'dark:border-slate-700',
    'theme-card',
    'theme-btn-primary',
    'theme-input',
    'theme-hero-gradient',
  ],
};
