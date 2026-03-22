// FILE: static/js/trainer_courses_cards.js
// قسم دورات المدرب: جلب، عرض كروت، فلاتر، ترقيم، إجراءات (عرض، تعديل، نسخ، نشر، حذف).

(function () {
  "use strict";

  var root = document.getElementById("trainer-courses-root");
  if (!root) return;

  var csrf = root.getAttribute("data-csrf") || "";
  var detailUrlBase = root.getAttribute("data-detail-url") || "/api/trainer/courses";
  var statusUrlBase = root.getAttribute("data-status-url") || "/api/trainer/courses";
  var duplicateUrlBase = root.getAttribute("data-duplicate-url") || "/api/trainer/courses";
  var deleteUrlBase = root.getAttribute("data-delete-url") || "/api/trainer/courses";

  var grid = document.getElementById("courses-grid");
  var loading = document.getElementById("courses-loading");
  var empty = document.getElementById("courses-empty");
  var loadMoreWrap = document.getElementById("courses-load-more-wrap");
  var loadMoreBtn = document.getElementById("courses-load-more");
  var meta = document.getElementById("courses-meta");
  var deleteModal = document.getElementById("modal-course-delete");
  var detailModal = document.getElementById("modal-course-detail");
  var deleteConfirmBtn = document.getElementById("modal-course-delete-confirm");

  var currentPage = 1;
  var totalLoaded = 0;
  var totalCount = 0;
  var perPage = 12;
  var deleteTargetId = null;

  var statusLabels = {
    pending_review: "قيد المراجعة",
    draft: "مسودة",
    approved_not_started: "تمت الموافقة — لم تبدأ",
    active: "نشطة",
    ended: "انتهت",
    rejected: "مرفوض"
  };
  var statusClasses = {
    pending_review: "bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-200",
    draft: "bg-slate-200 dark:bg-slate-600 text-slate-700 dark:text-slate-200",
    approved_not_started: "bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-200",
    active: "bg-green-100 dark:bg-green-900/40 text-green-800 dark:text-green-200",
    ended: "bg-slate-200 dark:bg-slate-600 text-slate-600 dark:text-slate-300",
    rejected: "bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-200"
  };

  function buildQueryFromForm(page) {
    var p = page || 1;
    var search = document.getElementById("courses-search");
    var status = document.getElementById("courses-status");
    var category = document.getElementById("courses-category");
    var room = document.getElementById("courses-room");
    var level = document.getElementById("courses-level");
    var price = document.getElementById("courses-price");
    var params = new URLSearchParams();
    params.set("page", String(p));
    params.set("per_page", String(perPage));
    if (search && search.value.trim()) params.set("search", search.value.trim());
    if (status && status.value) params.set("status", status.value);
    if (category && category.value) params.set("category_id", category.value);
    if (room && room.value) params.set("room_id", room.value);
    if (level && level.value) params.set("level", level.value);
    if (price && price.value) params.set("price", price.value);
    params.set("sort_by", "start_date");
    params.set("order", "desc");
    return params.toString();
  }

  function setLoading(on) {
    if (loading) loading.classList.toggle("hidden", !on);
    if (grid) grid.classList.toggle("hidden", on);
    if (empty) empty.classList.add("hidden");
    if (loadMoreWrap) loadMoreWrap.classList.add("hidden");
  }

  function showEmpty() {
    if (loading) loading.classList.add("hidden");
    if (grid) {
      grid.classList.remove("hidden");
      grid.innerHTML = "";
    }
    if (empty) empty.classList.remove("hidden");
    if (loadMoreWrap) loadMoreWrap.classList.add("hidden");
  }

  function todayYmd() {
    // yyyy-mm-dd (UTC) — كافٍ للمقارنات النصية مع تواريخ SQLite
    return new Date().toISOString().slice(0, 10);
  }

  function hasStarted(startDate) {
    if (!startDate) return false;
    var t = todayYmd();
    return String(startDate).slice(0, 10) <= t;
  }

  function renderCard(c) {
    var cap = c.capacity || 0;
    var enrolled = c.enrolled_count || 0;
    var pct = cap > 0 ? Math.min(100, Math.round((enrolled / cap) * 100)) : 0;
    var priceText = c.price === 0 || c.price === null ? "مجاني" : (c.price + " " + (c.currency || "SAR"));
    var statusLabel = statusLabels[c.display_status] || c.display_status;
    var statusClass = statusClasses[c.display_status] || "bg-slate-100 text-slate-700";
    var thumb = c.thumbnail_url
      ? '<img src="' + escapeHtml(c.thumbnail_url) + '" alt="" class="w-full h-36 sm:h-40 object-cover" loading="lazy">'
      : '<div class="w-full h-36 sm:h-40 bg-gradient-to-br from-slate-200 to-slate-100 dark:from-slate-700 dark:to-slate-600 flex items-center justify-center"><span class="text-slate-400 dark:text-slate-500 text-sm font-medium">بدون صورة</span></div>';
    var startEnd = (c.start_date || "—") + " → " + (c.end_date || "—");
    var started = hasStarted(c.start_date);
    var disabledClass = "opacity-50 cursor-not-allowed";
    var editDisabledAttr = started ? " disabled aria-disabled=\"true\"" : "";
    var deleteDisabledAttr = started ? " disabled aria-disabled=\"true\"" : "";
    var editTitle = started ? " title=\"لا يمكن التعديل بعد بدء الدورة\"" : "";
    var deleteTitle = started ? " title=\"لا يمكن الحذف بعد بدء الدورة\"" : "";
    var canEnd = c.display_status === "active" || c.display_status === "approved_not_started";

    return (
      '<div class="course-card-enhanced course-card cursor-pointer" role="listitem" data-course-id="' +
      c.id +
      '" data-view-url="/trainer/courses/' +
      c.id +
      '/view">' +
      '<div class="course-thumbnail relative">' +
      thumb +
      '<span class="status-badge absolute top-3 right-3 px-3 py-1 rounded-lg text-xs font-semibold ' +
      statusClass +
      '">' +
      escapeHtml(statusLabel) +
      "</span>" +
      "</div>" +
      '<div class="p-4 sm:p-5">' +
      '<h3 class="font-bold text-slate-900 dark:text-white mb-2 line-clamp-2 text-base sm:text-lg leading-tight">' +
      escapeHtml(c.title) +
      "</h3>" +
      '<div class="flex items-center gap-2 mb-3">' +
      '<span class="px-2.5 py-1 rounded-md bg-slate-100 dark:bg-slate-600 text-slate-700 dark:text-slate-200 text-xs font-semibold">' +
      escapeHtml(priceText) +
      "</span>" +
      '<span class="text-xs text-slate-500 dark:text-slate-400" dir="ltr">' +
      escapeHtml(startEnd) +
      "</span>" +
      "</div>" +
      '<div class="flex items-center gap-3 text-xs text-slate-600 dark:text-slate-400 mb-3">' +
      '<span class="flex items-center gap-1">' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"></path></svg>' +
      enrolled +
      " / " +
      cap +
      "</span>" +
      '<span class="flex items-center gap-1">' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>' +
      (c.sessions_count || 0) +
      " جلسة</span>" +
      "</div>" +
      '<div class="progress-bar-container mb-3" role="progressbar" aria-valuenow="' +
      pct +
      '" aria-valuemin="0" aria-valuemax="100" title="نسبة التسجيل: ' +
      pct +
      '%">' +
      '<div class="progress-bar-fill" style="width:' +
      pct +
      '%"></div>' +
      "</div>" +
      '<p class="text-xs text-slate-400 dark:text-slate-500 mb-4">آخر تحديث: ' +
      escapeHtml((c.last_updated || "").slice(0, 16)) +
      "</p>" +
      '<div class="flex flex-wrap gap-2">' +
      '<button type="button" class="action-btn course-action-delete px-3 py-1.5 rounded-lg bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-xs font-semibold hover:bg-red-100 dark:hover:bg-red-900/50 ' +
      (started ? disabledClass : "") +
      '" data-id="' +
      c.id +
      '" aria-label="حذف"' +
      deleteTitle +
      deleteDisabledAttr +
      ">حذف</button>" +
      (canEnd
        ? '<button type="button" class="action-btn course-action-end px-3 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-900/30 text-amber-800 dark:text-amber-300 text-xs font-semibold hover:bg-amber-100 dark:hover:bg-amber-900/50" data-id="' +
          c.id +
          '" aria-label="تعيين الدورة كمنتهية">انتهت</button>'
        : "") +
      "</div>" +
      "</div>" +
      "</div>"
    );
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var div = document.createElement("div");
    div.textContent = s;
    return div.innerHTML;
  }

  function setMeta(total, page, hasMore) {
    if (!meta) return;
    meta.textContent = "عرض " + totalLoaded + " من " + total + (hasMore ? " — المزيد متاح." : "");
  }

  function fetchCourses(page, append) {
    var q = buildQueryFromForm(page);
    setLoading(!append);
    if (append && grid) grid.classList.remove("hidden");
    fetch("/api/trainer/courses?" + q, { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) {
        if (!r.ok) throw new Error("خطأ في الخادم");
        return r.json();
      })
      .then(function (data) {
        if (!data.courses) data.courses = [];
        totalCount = data.total || 0;
        if (!append) {
          totalLoaded = data.courses.length;
          if (grid) grid.innerHTML = "";
        } else {
          totalLoaded += data.courses.length;
        }
        if (grid) {
          data.courses.forEach(function (c) {
            grid.insertAdjacentHTML("beforeend", renderCard(c));
          });
        }
        setLoading(false);
        if (totalLoaded === 0 && !append) {
          showEmpty();
        } else {
          if (empty) empty.classList.add("hidden");
        }
        setMeta(totalCount, data.page, data.has_more);
        if (loadMoreWrap) loadMoreWrap.classList.toggle("hidden", !data.has_more);
        currentPage = data.page || page;
        bindCardActions();
      })
      .catch(function () {
        setLoading(false);
        if (grid) grid.classList.remove("hidden");
        if (meta) meta.textContent = "حدث خطأ أثناء تحميل الدورات.";
      });
  }

  function bindCardActions() {
    if (!grid) return;
    grid.querySelectorAll(".course-card").forEach(function (card) {
      card.addEventListener("click", function (e) {
        if (e.target.closest("button")) return;
        var url = card.getAttribute("data-view-url");
        if (url) window.location.href = url;
      });
    });
    grid.querySelectorAll(".course-action-edit").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (btn.disabled) {
          if (meta) meta.textContent = "لا يمكن التعديل بعد بدء الدورة.";
          return;
        }
        var id = btn.getAttribute("data-id");
        if (!id) return;
        // تحميل بيانات الدورة وتعبئة النموذج
        loadCourseForEdit(id);
      });
    });
    grid.querySelectorAll(".course-action-delete").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (btn.disabled) {
          if (meta) meta.textContent = "لا يمكن الحذف بعد بدء الدورة.";
          return;
        }
        var id = btn.getAttribute("data-id");
        if (id) openDeleteModal(id);
      });
    });
    grid.querySelectorAll(".course-action-end").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-id");
        if (!id) return;
        if (!confirm("هل تريد تعيين هذه الدورة كمنتهية؟")) return;
        doEndCourse(id);
      });
    });
  }

  function loadCourseForEdit(courseId) {
    fetch(detailUrlBase + "/" + courseId + "/detail", {
      credentials: "same-origin",
      headers: { Accept: "application/json" }
    })
      .then(function (r) {
        if (!r.ok) throw new Error("not_found");
        return r.json();
      })
      .then(function (data) {
        if (!data.ok || !data.course) {
          if (meta) meta.textContent = "تعذر تحميل بيانات الدورة.";
          return;
        }
        var c = data.course;
        // فتح قسم إنشاء/تعديل الدورة
        if (typeof window.trainerShowSection === "function") {
          window.trainerShowSection("section-create-course");
        } else {
          window.location.hash = "section-create-course";
        }
        // تعبئة النموذج بعد تأخير لضمان تحميل القسم والعناصر
        var attempts = 0;
        var tryFill = function () {
          attempts++;
          var form = document.getElementById("form-create-course");
          if (form && form.querySelector("#title")) {
            fillCourseForm(c);
          } else if (attempts < 10) {
            setTimeout(tryFill, 200);
          } else {
            console.error("Failed to load form elements");
            if (meta) meta.textContent = "تعذر تحميل نموذج التعديل.";
          }
        };
        setTimeout(tryFill, 300);
      })
      .catch(function (err) {
        console.error("Error loading course:", err);
        if (meta) meta.textContent = "تعذر تحميل بيانات الدورة.";
      });
  }

  function fillCourseForm(course) {
    var form = document.getElementById("form-create-course");
    if (!form) {
      console.error("Form not found");
      return;
    }
    // تغيير action للنموذج إلى update - استخدام طريقة موثوقة
    var baseUrl = form.getAttribute("data-base-url");
    if (!baseUrl || baseUrl.trim() === "") {
      // محاولة استخراج baseUrl من form.action
      var currentAction = form.action;
      if (currentAction.indexOf("/create") !== -1) {
        baseUrl = currentAction.split("/create")[0];
      } else if (currentAction.indexOf("/edit/") !== -1) {
        baseUrl = currentAction.split("/edit/")[0];
      } else {
        baseUrl = "/trainer/courses";
      }
    }
    // تنظيف baseUrl من أي مسافات أو أحرف غير مرغوبة
    baseUrl = baseUrl.trim();
    if (baseUrl.endsWith("/")) {
      baseUrl = baseUrl.slice(0, -1);
    }
    var editUrl = baseUrl + "/edit/" + course.id;
    form.action = editUrl;
    form.setAttribute("data-course-id", course.id);
    console.log("Form action updated to:", form.action, "from baseUrl:", baseUrl);
    // تغيير عنوان القسم
    var sectionTitle = document.querySelector("#section-create-course h2");
    if (sectionTitle) sectionTitle.textContent = "تعديل الدورة";
    // تغيير نص زر الإرسال
    var submitBtn = document.getElementById("btn-submit");
    if (submitBtn) submitBtn.textContent = "تحديث الدورة";
    // تعبئة الحقول
    var title = document.getElementById("title");
    if (title) title.value = course.title || "";
    var shortDesc = document.getElementById("short_description");
    if (shortDesc) shortDesc.value = course.short_description || "";
    var fullDesc = document.getElementById("full_description");
    if (fullDesc) fullDesc.value = course.full_description || "";
    var category = document.getElementById("category_id");
    if (category && course.category_id) category.value = String(course.category_id);
    var room = document.getElementById("room_id");
    if (room && course.room_id) room.value = String(course.room_id);
    var capacity = document.getElementById("capacity");
    if (capacity) capacity.value = course.capacity || 1;
    var price = document.getElementById("price");
    if (price) price.value = course.price || 0;
    var level = document.getElementById("level");
    if (level && course.level) level.value = course.level;
    var attendanceMethod = document.getElementById("attendance_method");
    if (attendanceMethod && course.attendance_method) attendanceMethod.value = course.attendance_method;
    var startDate = document.getElementById("start_date");
    if (startDate && course.start_date) startDate.value = course.start_date;
    var endDate = document.getElementById("end_date");
    if (endDate && course.end_date) endDate.value = course.end_date;
    var tags = document.getElementById("tags");
    if (tags && course.tags && Array.isArray(course.tags)) {
      tags.value = course.tags.join(", ");
    }
    // تحميل الجلسات
    if (course.sessions && Array.isArray(course.sessions) && course.sessions.length > 0) {
      var sessionsList = document.getElementById("sessions-list");
      if (sessionsList) {
        sessionsList.innerHTML = "";
        course.sessions.forEach(function (s) {
          if (typeof window.addSessionRow === "function") {
            window.addSessionRow(s.session_date, s.start_time, s.end_time, s.room_id, s.id);
          }
        });
      }
    }
  }

  function doEndCourse(id) {
    var fd = new FormData();
    fd.append("csrf_token", csrf);
    fetch(statusUrlBase + "/" + id + "/end", {
      method: "POST",
      credentials: "same-origin",
      body: fd,
      headers: { "X-CSRF-Token": csrf }
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (data.ok) {
          fetchCourses(currentPage, false);
          if (meta) meta.textContent = data.message || "تم إنهاء الدورة.";
          setTimeout(function () {
            if (meta) meta.textContent = "";
          }, 3000);
        } else {
          if (meta) meta.textContent = data.message || "فشل إنهاء الدورة.";
        }
      })
      .catch(function () {
        if (meta) meta.textContent = "حدث خطأ أثناء إنهاء الدورة.";
      });
  }

  function openDetailModal(id) {
    fetch(detailUrlBase + "/" + id + "/detail", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) {
        if (!r.ok) throw new Error("not_found");
        return r.json();
      })
      .then(function (data) {
        if (!data.ok || !data.course) return;
        var c = data.course;
        var body = document.getElementById("modal-course-detail-body");
        var titleEl = document.getElementById("modal-course-detail-title");
        if (titleEl) titleEl.textContent = c.title;
        if (body) {
          body.innerHTML =
            "<p><strong>الوصف المختصر:</strong> " +
            escapeHtml(c.short_description || "—") +
            "</p>" +
            (c.full_description ? "<div class=\"mt-2\">" + c.full_description + "</div>" : "") +
            "<p class=\"mt-2\"><strong>السعر:</strong> " +
            (c.price === 0 ? "مجاني" : c.price + " " + (c.currency || "SAR")) +
            "</p>" +
            "<p><strong>التواريخ:</strong> " +
            (c.start_date || "—") +
            " إلى " +
            (c.end_date || "—") +
            "</p>" +
            "<p><strong>المسجلون:</strong> " +
            (c.enrolled_count || 0) +
            " / " +
            (c.capacity || 0) +
            "</p>" +
            "<p><strong>الجلسات:</strong> " +
            (c.sessions ? c.sessions.length : 0) +
            "</p>";
        }
        var editBtn = document.getElementById("modal-course-detail-edit");
        if (editBtn) {
          editBtn.onclick = function () {
            detailModal.classList.add("hidden");
            if (hasStarted(c.start_date)) {
              if (meta) meta.textContent = "لا يمكن التعديل بعد بدء الدورة.";
              return;
            }
            window.location.hash = "section-create-course";
            if (typeof window.trainerShowSection === "function") {
              window.trainerShowSection("section-create-course");
            }
          };
          if (hasStarted(c.start_date)) {
            editBtn.disabled = true;
            editBtn.classList.add("opacity-50", "cursor-not-allowed");
            editBtn.setAttribute("aria-disabled", "true");
            editBtn.title = "لا يمكن التعديل بعد بدء الدورة";
          } else {
            editBtn.disabled = false;
            editBtn.classList.remove("opacity-50", "cursor-not-allowed");
            editBtn.removeAttribute("aria-disabled");
            editBtn.title = "";
          }
        }
        if (detailModal) detailModal.classList.remove("hidden");
      })
      .catch(function () {
        if (meta) meta.textContent = "تعذر تحميل التفاصيل.";
      });
  }

  function openDeleteModal(id) {
    deleteTargetId = id;
    if (deleteModal) deleteModal.classList.remove("hidden");
  }

  function doDelete() {
    if (!deleteTargetId) return;
    var id = deleteTargetId;
    var fd = new FormData();
    fd.append("csrf_token", csrf);
    fetch(deleteUrlBase + "/" + id, {
      method: "DELETE",
      credentials: "same-origin",
      body: fd,
      headers: { "X-CSRF-Token": csrf }
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (deleteModal) deleteModal.classList.add("hidden");
        deleteTargetId = null;
        if (data.ok) {
          fetchCourses(1, false);
        } else {
          if (meta) meta.textContent = data.message || "فشل الحذف.";
        }
      })
      .catch(function () {
        if (deleteModal) deleteModal.classList.add("hidden");
        deleteTargetId = null;
        if (meta) meta.textContent = "حدث خطأ.";
      });
  }

  function doDuplicate(id) {
    var fd = new FormData();
    fd.append("csrf_token", csrf);
    fetch(duplicateUrlBase + "/" + id + "/duplicate", {
      method: "POST",
      credentials: "same-origin",
      body: fd,
      headers: { "X-CSRF-Token": csrf }
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (data.ok) {
          fetchCourses(1, false);
          if (meta) meta.textContent = "تم نسخ الدورة.";
          setTimeout(function () {
            if (meta) meta.textContent = "";
          }, 3000);
        } else {
          if (meta) meta.textContent = data.message || "فشل النسخ.";
        }
      });
  }

  function doChangeStatus(id, status) {
    var fd = new FormData();
    fd.append("csrf_token", csrf);
    fd.append("status", status);
    fetch(statusUrlBase + "/" + id + "/status", {
      method: "POST",
      credentials: "same-origin",
      body: fd,
      headers: { "X-CSRF-Token": csrf }
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (data.ok) {
          fetchCourses(currentPage, false);
        } else {
          if (meta) meta.textContent = data.message || "فشل تحديث الحالة.";
        }
      });
  }

  document.querySelectorAll('[data-dismiss="modal-course-detail"]').forEach(function (el) {
    el.addEventListener("click", function () {
      if (detailModal) detailModal.classList.add("hidden");
    });
  });
  document.querySelectorAll('[data-dismiss="modal-course-delete"]').forEach(function (el) {
    el.addEventListener("click", function () {
      if (deleteModal) deleteModal.classList.add("hidden");
      deleteTargetId = null;
    });
  });
  if (deleteConfirmBtn) {
    deleteConfirmBtn.addEventListener("click", function () {
      doDelete();
    });
  }

  var resetBtn = document.getElementById("courses-reset-filters");
  var loadMoreBtn = document.getElementById("courses-load-more");
  var clearRefreshBtn = document.getElementById("courses-clear-and-refresh");

  // تطبيق الفلاتر تلقائياً عند التغيير
  var filterElements = ["courses-search", "courses-status", "courses-category", "courses-room", "courses-level", "courses-price"];
  filterElements.forEach(function (id) {
    var el = document.getElementById(id);
    if (el) {
      el.addEventListener("change", function () {
        fetchCourses(1, false);
      });
      // للبحث النصي، نستخدم input event مع debounce
      if (id === "courses-search") {
        var searchTimeout;
        el.addEventListener("input", function () {
          clearTimeout(searchTimeout);
          searchTimeout = setTimeout(function () {
            fetchCourses(1, false);
          }, 500);
        });
      }
    }
  });

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      ["courses-search", "courses-status", "courses-category", "courses-room", "courses-level", "courses-price"].forEach(function (id) {
        var el = document.getElementById(id);
        if (el) el.value = "";
      });
      fetchCourses(1, false);
    });
  }
  if (loadMoreBtn) loadMoreBtn.addEventListener("click", function () { fetchCourses(currentPage + 1, true); });
  if (clearRefreshBtn) clearRefreshBtn.addEventListener("click", function () {
    var s = document.getElementById("courses-search");
    if (s) s.value = "";
    fetchCourses(1, false);
  });

  // تحميل أولي عند ظهور القسم (دوراتي)
  var sectionMyCourses = document.getElementById("section-my-courses");
  function maybeLoad() {
    if (!sectionMyCourses || sectionMyCourses.classList.contains("hidden")) return;
    if (grid && grid.children.length === 0) fetchCourses(1, false);
  }
  if (sectionMyCourses) {
    var observer = new MutationObserver(maybeLoad);
    observer.observe(sectionMyCourses, { attributes: true, attributeFilter: ["class"] });
    if (!sectionMyCourses.classList.contains("hidden")) fetchCourses(1, false);
  }

  var urlParams = new URLSearchParams(window.location.search);
  var editId = urlParams.get("edit");
  if (editId && window.location.hash.indexOf("section-create-course") !== -1) {
    setTimeout(function () {
      loadCourseForEdit(editId);
    }, 500);
  }
})();
