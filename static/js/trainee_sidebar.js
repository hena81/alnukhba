/**
 * FILE: static/js/trainee_sidebar.js
 * لوحة المتدرب: فتح/إغلاق القائمة الجانبية على الموبايل + إمكانية الوصول
 */
(function () {
  'use strict';

  var sidebar = document.getElementById('trainee-sidebar');
  var overlay = document.getElementById('trainee-sidebar-overlay');
  var toggleBtn = document.getElementById('trainee-sidebar-toggle');

  if (!sidebar || !overlay || !toggleBtn) return;

  function openSidebar() {
    sidebar.classList.add('is-open');
    overlay.classList.add('is-open');
    overlay.setAttribute('aria-hidden', 'false');
    toggleBtn.setAttribute('aria-expanded', 'true');
    toggleBtn.setAttribute('aria-label', 'إغلاق القائمة الجانبية');
    document.body.style.overflow = 'hidden';
    toggleBtn.focus();
  }

  function closeSidebar() {
    sidebar.classList.remove('is-open');
    overlay.classList.remove('is-open');
    overlay.setAttribute('aria-hidden', 'true');
    toggleBtn.setAttribute('aria-expanded', 'false');
    toggleBtn.setAttribute('aria-label', 'فتح القائمة الجانبية');
    document.body.style.overflow = '';
  }

  function isOpen() {
    return sidebar.classList.contains('is-open');
  }

  toggleBtn.addEventListener('click', function () {
    if (isOpen()) closeSidebar();
    else openSidebar();
  });

  overlay.addEventListener('click', closeSidebar);

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && isOpen()) closeSidebar();
  });

  // إغلاق عند تغيير حجم الشاشة إلى desktop
  var mq = window.matchMedia('(min-width: 1024px)');
  mq.addListener(function () {
    if (mq.matches) closeSidebar();
  });
})();
