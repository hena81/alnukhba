// FILE: static/js/ui_theme.js
// Dark Mode Toggle & Theme Management

(function() {
  'use strict';

  const THEME_KEY = 'elite-training-theme';
  const htmlElement = document.documentElement;
  function getThemeToggles() {
    var byId = document.getElementById('theme-toggle');
    var byClass = document.querySelectorAll('.theme-toggle');
    if (byId) return [byId];
    return byClass.length ? [].slice.call(byClass) : [];
  }

  // Initialize theme from localStorage or system preference
  function initTheme() {
    const savedTheme = localStorage.getItem(THEME_KEY);
    const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    
    let theme = 'light';
    if (savedTheme) {
      theme = savedTheme;
    } else if (systemPrefersDark) {
      theme = 'dark';
    }
    
    htmlElement.setAttribute('data-theme', theme);
    htmlElement.classList.add('theme-initialized');
    updateToggleState();
  }

  // Update toggle button visual state (all .theme-toggle and #theme-toggle)
  function updateToggleState() {
    var toggles = getThemeToggles();
    var isDark = htmlElement.getAttribute('data-theme') === 'dark';
    toggles.forEach(function (el) {
      el.setAttribute('aria-checked', isDark);
      el.setAttribute('aria-label', isDark ? 'تفعيل الوضع الفاتح' : 'تفعيل الوضع الداكن');
    });
  }

  // Toggle theme
  function toggleTheme() {
    const currentTheme = htmlElement.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    
    htmlElement.setAttribute('data-theme', newTheme);
    localStorage.setItem(THEME_KEY, newTheme);
    updateToggleState();
    
    // Dispatch custom event for other scripts
    window.dispatchEvent(new CustomEvent('themechange', { detail: { theme: newTheme } }));
  }

  // Listen to system preference changes
  function watchSystemTheme() {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    
    mediaQuery.addEventListener('change', (e) => {
      // Only apply system preference if user hasn't manually set a preference
      if (!localStorage.getItem(THEME_KEY)) {
        htmlElement.setAttribute('data-theme', e.matches ? 'dark' : 'light');
        updateToggleState();
      }
    });
  }

  // Initialize immediately to prevent flash
  initTheme();
  watchSystemTheme();

  // Also initialize on DOM ready as backup
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      initTheme();
    });
  }

  // Attach toggle to all theme-toggle elements
  function bindToggles() {
    getThemeToggles().forEach(function (el) {
      if (el.getAttribute('data-bound')) return;
      el.setAttribute('data-bound', 'true');
      el.setAttribute('role', 'switch');
      el.setAttribute('tabindex', '0');
      el.addEventListener('click', toggleTheme);
      el.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          toggleTheme();
        }
      });
    });
  }
  bindToggles();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindToggles);
  }

  // Export for external use
  window.EliteTheme = {
    toggle: toggleTheme,
    getTheme: () => htmlElement.getAttribute('data-theme'),
    setTheme: (theme) => {
      if (theme === 'dark' || theme === 'light') {
        htmlElement.setAttribute('data-theme', theme);
        localStorage.setItem(THEME_KEY, theme);
        updateToggleState();
      }
    }
  };
})();
