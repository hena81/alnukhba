/* FILE: static/js/course_detail.js */
(function () {
  // انتظار تحميل الصفحة للتأكد من تعريف window.__CD
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
  
  function init() {
    const cfg = window.__CD || {};
    console.log('course_detail.js initialized with config:', cfg);
    // التأكد من أن canDownload معرف بشكل صحيح
    if (cfg.canDownload === undefined) {
      console.warn('canDownload is undefined, checking course state...');
      // محاولة تحديد حالة الدورة من الصفحة
      const endedBadge = document.querySelector('.cd-badge-ended');
      const activeBadge = document.querySelector('.cd-badge-active');
      if (endedBadge || activeBadge) {
        cfg.canDownload = true;
        console.log('Set canDownload to true based on badge');
      }
    }
    const $ = (s, r = document) => r.querySelector(s);

    const tabBtns = document.querySelectorAll('.cd-tab');
    const panels = document.querySelectorAll('.cd-tab-panel');
    const materialsList = $('#cd-materials-list');
    const materialsLoading = $('#cd-materials-loading');
    const materialsEmpty = $('#cd-materials-empty');
    const materialsEmptyMsg = $('#cd-materials-empty-msg');
    const rateForm = $('#cd-rate-form');
    const rateError = $('#cd-rate-error');
    const toast = $('#cd-toast');

    function fmtSize(bytes) {
      if (!bytes) return '—';
      const u = ['B', 'KB', 'MB', 'GB'];
      let v = bytes, i = 0;
      while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
      return v.toFixed(i ? 1 : 0) + ' ' + u[i];
    }

    function showToast(msg, type = 'success') {
      if (!toast) return;
      toast.textContent = msg;
      toast.className = 'cd-toast cd-toast-' + type;
      toast.hidden = false;
      setTimeout(() => { toast.hidden = true; }, 3000);
    }

    function renderStars(avg) {
      const a = Math.min(5, Math.max(0, Number(avg) || 0));
      const full = Math.floor(a);
      const half = (a - full) >= 0.5 ? 1 : 0;
      const empty = 5 - full - half;
      return '★'.repeat(full) + (half ? '½' : '') + '☆'.repeat(empty);
    }

    // Tab indicator
    const tabsContainer = $('.cd-tabs');
    const indicator = $('.cd-tabs-indicator');
    function updateIndicator(activeBtn) {
      if (!indicator || !tabsContainer || !activeBtn) return;
      const rect = activeBtn.getBoundingClientRect();
      const containerRect = tabsContainer.getBoundingClientRect();
      indicator.style.left = (rect.left - containerRect.left + tabsContainer.scrollLeft) + 'px';
      indicator.style.width = rect.width + 'px';
    }

    // Tabs
    tabBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      const tab = btn.dataset.tab;
      tabBtns.forEach((b) => {
        b.classList.remove('cd-tab-active');
        b.setAttribute('aria-selected', 'false');
      });
      panels.forEach((p) => {
        p.classList.remove('cd-tab-panel-active');
        p.hidden = true;
      });
      btn.classList.add('cd-tab-active');
      btn.setAttribute('aria-selected', 'true');
      const panel = $('#panel-' + tab);
      if (panel) {
        panel.classList.add('cd-tab-panel-active');
        panel.hidden = false;
      }
      updateIndicator(btn);
      if (tab === 'materials' && materialsList) {
        console.log('Materials tab clicked, canDownload:', cfg.canDownload, 'children.length:', materialsList.children.length);
        // تحميل المواد إذا لم تكن محمّلة من قبل أو إذا كان canDownload = true
        if (materialsList.children.length === 0) {
          // محاولة تحميل المواد حتى لو كان canDownload غير معرف
          // لأن الدورة قد تكون منتهية أو نشطة
          if (cfg.canDownload !== false) {
            console.log('Loading materials on tab click');
            loadMaterials();
          } else {
            console.log('Cannot download - canDownload is explicitly false');
            if (materialsLoading) materialsLoading.hidden = true;
          }
        } else {
          console.log('Materials already loaded');
        }
      }
    });
    });

    // Init indicator position
    const activeTab = $('.cd-tab-active');
    if (activeTab) {
      requestAnimationFrame(() => updateIndicator(activeTab));
      window.addEventListener('resize', () => updateIndicator($('.cd-tab-active')));
    }

    // Keyboard nav for tabs (RTL: Left=next, Right=prev)
    tabsContainer && tabsContainer.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      const idx = Array.from(tabBtns).indexOf(document.activeElement);
      if (idx < 0) return;
      e.preventDefault();
      const step = e.key === 'ArrowLeft' ? 1 : -1;
      const next = (idx + step + tabBtns.length) % tabBtns.length;
      const target = tabBtns[next];
      if (target) { target.focus(); target.click(); }
    });

    // Materials
    function setEmptyMsg(text) {
      if (materialsEmptyMsg) materialsEmptyMsg.textContent = text;
      if (materialsEmpty) materialsEmpty.hidden = false;
    }

    function loadMaterials() {
      console.log('loadMaterials called, canDownload:', cfg.canDownload, 'materialsUrl:', cfg.materialsUrl);
      if (!cfg.materialsUrl) {
        if (materialsLoading) materialsLoading.hidden = true;
        setEmptyMsg('لا يمكن تحميل المواد - رابط غير متاح.');
        return;
      }
      // السماح بالتحميل إذا كان canDownload = true أو undefined (لأن الدورة قد تكون منتهية)
      // منع التحميل فقط إذا كان canDownload = false صراحة
      if (cfg.canDownload === false) {
        if (materialsLoading) materialsLoading.hidden = true;
        setEmptyMsg('تحميل المواد متاح بعد بدء الدورة.');
        return;
      }
      if (materialsLoading) materialsLoading.hidden = false;
      if (materialsList) materialsList.innerHTML = '';
      if (materialsEmpty) materialsEmpty.hidden = true;

      fetch(cfg.materialsUrl, { headers: { Accept: 'application/json' } })
        .then((r) => {
          console.log('Materials fetch response status:', r.status, r.statusText);
          if (!r.ok) {
            console.error('Materials fetch failed:', r.status, r.statusText);
            return r.json().then(data => {
              console.error('Error data:', data);
              throw new Error(data.message || `HTTP ${r.status}`);
            });
          }
          return r.json();
        })
        .then((data) => {
          console.log('Materials response data:', data);
          if (materialsLoading) materialsLoading.hidden = true;
          if (!data.ok) {
            console.error('Materials response not ok:', data);
            setEmptyMsg(data.message || 'لا يمكن تحميل المواد.');
            return;
          }
          const items = data.items || [];
          console.log('Materials items count:', items.length);
          if (items.length === 0) {
            console.warn('No materials items found');
            setEmptyMsg('لا توجد ملفات مرفقة لهذه الدورة.');
            return;
          }
          if (materialsList) {
            const downloadIcon = '<svg class="cd-material-dl-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3"/></svg>';
            materialsList.innerHTML = items.map((f) => `
              <li class="cd-material-item">
                <div class="cd-material-info">
                  <svg class="cd-material-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                  <div>
                    <div class="cd-material-name">${escapeHtml(f.filename)}</div>
                    <div class="cd-material-meta">${fmtSize(f.size)}</div>
                  </div>
                </div>
                <a href="${escapeHtml(f.download_url)}" class="cd-btn cd-btn-primary cd-btn-download" download>
                  ${downloadIcon} تنزيل
                </a>
              </li>
            `).join('');
          }
        })
        .catch((err) => {
          console.error('Materials fetch error:', err);
          if (materialsLoading) materialsLoading.hidden = true;
          setEmptyMsg('حدث خطأ أثناء التحميل: ' + (err.message || 'خطأ غير معروف'));
        });
    }

    function escapeHtml(s) {
      return (s || '').toString().replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }

    // تحميل المواد تلقائياً إذا كانت الدورة نشطة أو منتهية
    if (materialsList) {
      console.log('Initial materials check - canDownload:', cfg.canDownload);
      // التحقق من أن تبويب المواد نشط
      const materialsTab = document.querySelector('#tab-materials');
      const materialsPanel = document.querySelector('#panel-materials');
      const isMaterialsTabActive = materialsTab && materialsTab.classList.contains('cd-tab-active');
      const isMaterialsPanelVisible = materialsPanel && !materialsPanel.hidden;
      
      console.log('Materials tab active:', isMaterialsTabActive, 'Panel visible:', isMaterialsPanelVisible);
      
      // تحميل المواد إذا كان التبويب نشطاً أو إذا كان canDownload = true
      if ((isMaterialsTabActive || isMaterialsPanelVisible) && cfg.canDownload !== false) {
        console.log('Loading materials automatically');
        loadMaterials();
      } else if (cfg.canDownload === false) {
        console.log('Cannot download - canDownload is false');
        if (materialsLoading) {
          materialsLoading.hidden = true;
        }
      } else {
        console.log('Materials tab not active, will load when clicked');
      }
    }

    // Stars UI — click to select, mark all stars up to value as on
    document.querySelectorAll('.cd-stars-input').forEach((wrap) => {
      wrap.querySelectorAll('.cd-star').forEach((star) => {
        star.addEventListener('click', () => {
          const v = parseInt(star.dataset.value, 10);
          const input = wrap.querySelector('input[value="' + v + '"]');
          if (input) input.checked = true;
          wrap.querySelectorAll('.cd-star').forEach((s) => {
            const sv = parseInt(s.dataset.value, 10);
            s.classList.toggle('is-on', sv <= v);
          });
        });
        star.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            star.click();
          }
        });
      });
    });

    // Rating submit
    if (rateForm && cfg.canRate && cfg.rateUrl) {
    rateForm.addEventListener('submit', (e) => {
      e.preventDefault();
      rateError.hidden = true;
      
      console.log('Rating form submitted');
      console.log('Rate URL:', cfg.rateUrl);
      console.log('Can rate:', cfg.canRate);
      
      // التحقق من أن جميع الحقول مملوءة
      const requiredFields = ['coverage', 'content_quality', 'instructor_effectiveness', 'activities_practical', 'resources', 'value_for_money'];
      const missingFields = [];
      const formData = {};
      requiredFields.forEach(field => {
        const input = rateForm.querySelector(`input[name="${field}"]:checked`);
        if (!input) {
          missingFields.push(field);
        } else {
          formData[field] = input.value;
        }
      });
      
      console.log('Form data:', formData);
      console.log('Missing fields:', missingFields);
      
      if (missingFields.length > 0) {
        rateError.textContent = 'يرجى اختيار تقييم من 1 إلى 5 لكل بند.';
        rateError.hidden = false;
        return;
      }
      
      const fd = new FormData(rateForm);
      if (cfg.csrfToken && !fd.has('csrf_token')) fd.set('csrf_token', cfg.csrfToken);
      
      // استخدام URLSearchParams لضمان وصول البيانات بشكل صحيح للخادم
      const body = new URLSearchParams(fd);
      console.log('Request body:', body.toString());
      
      fetch(cfg.rateUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'X-CSRF-Token': cfg.csrfToken || '',
        },
        body: body.toString(),
      })
        .then((r) => {
          console.log('Response status:', r.status, r.statusText);
          return r.json().then((data) => {
            console.log('Response data:', data);
            return { ok: r.ok, status: r.status, data };
          });
        })
        .then(({ ok, status, data }) => {
          if (ok && data.ok) {
            console.log('Rating saved successfully');
            showToast(data.message || 'تم حفظ التقييم بنجاح.');
            // إعادة تحميل الصفحة بعد ثانيتين لتحديث التقييم السابق
            setTimeout(() => {
              window.location.reload();
            }, 2000);
          } else {
            const errorMsg = data.message || data.error || `فشل الحفظ. (خطأ ${status})`;
            rateError.textContent = errorMsg;
            rateError.hidden = false;
            console.error('Rating submission error:', { status, data });
          }
        })
        .catch((err) => {
          rateError.textContent = 'حدث خطأ في الاتصال.';
          rateError.hidden = false;
          console.error('Rating submission network error:', err);
        });
      });
    } else {
      console.warn('Rating form not initialized:', {
        rateForm: !!rateForm,
        canRate: cfg.canRate,
        rateUrl: cfg.rateUrl
      });
    }

    // Hero stars
    document.querySelectorAll('.cd-stars[data-stars]').forEach((el) => {
      el.textContent = renderStars(el.dataset.stars);
    });
  }
})();
