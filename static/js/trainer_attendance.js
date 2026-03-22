// FILE: static/js/trainer_attendance.js
(function () {
  "use strict";

  var cfg = window.TRAINER_ATTENDANCE_CONFIG || {};
  var coursesUrl = cfg.coursesUrl || "";
  var sessionsUrl = cfg.sessionsUrl || "";
  var traineesUrl = cfg.traineesUrl || "";
  var saveUrl = cfg.saveUrl || "";
  var csrfToken = cfg.csrfToken || "";

  var courseSelect = document.getElementById("att-course");
  var sessionSelect = document.getElementById("att-session");
  var fetchBtn = document.getElementById("att-fetch");
  var saveBtn = document.getElementById("att-save");
  var listWrap = document.getElementById("att-list-wrap");
  var msgEl = document.getElementById("att-message");

  if (!courseSelect || !sessionSelect || !fetchBtn || !listWrap || !coursesUrl) {
    return;
  }

  var currentTrainees = [];
  var isSaving = false;

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  var emptyStateHtml =
    '<div class="att-empty-state flex flex-col items-center justify-center py-12 sm:py-16 text-center">' +
    '<span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 dark:bg-slate-700 text-slate-400 dark:text-slate-500" aria-hidden="true">' +
    '<svg class="h-7 w-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">' +
    '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"/>' +
    "</svg></span>" +
    '<p class="mt-4 text-sm font-medium text-slate-900 dark:text-slate-200">لم يتم تحميل أي مشتركين</p>' +
    '<p class="mt-1 max-w-sm text-sm text-slate-500 dark:text-slate-400">اختر الدورة وتاريخ الجلسة ثم اضغط «استرجاع المشتركين».</p>' +
    "</div>";

  function setMessage(text, type) {
    if (!msgEl) return;
    msgEl.textContent = text || "";
    msgEl.className =
      "mt-4 min-h-[1.5rem] text-sm " +
      (type === "error"
        ? "text-red-600 dark:text-red-400"
        : type === "success"
        ? "text-emerald-600 dark:text-emerald-400"
        : "text-slate-600 dark:text-slate-400");
  }

  function clearTraineesList() {
    currentTrainees = [];
    listWrap.innerHTML = emptyStateHtml;
    if (saveBtn) {
      saveBtn.disabled = true;
    }
  }

  function loadCourses() {
    courseSelect.innerHTML = '<option value="">جاري تحميل الدورات...</option>';
    setMessage("", "info");
    fetch(coursesUrl, { credentials: "same-origin" })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var courses = data.courses || [];
        if (courses.length === 0) {
          courseSelect.innerHTML =
            '<option value="">لا توجد دورات تحتوي على جلسات حالياً</option>';
          courseSelect.disabled = true;
          sessionSelect.disabled = true;
          clearTraineesList();
          return;
        }
        var html = ['<option value="">اختر الدورة</option>'];
        courses.forEach(function (c) {
          html.push(
            '<option value="' +
              String(c.id) +
              '">' +
              escapeHtml(c.title) +
              "</option>"
          );
        });
        courseSelect.innerHTML = html.join("");
        courseSelect.disabled = false;
        sessionSelect.disabled = true;
        sessionSelect.innerHTML =
          '<option value="">اختر الجلسة</option>';
        clearTraineesList();
      })
      .catch(function () {
        courseSelect.innerHTML =
          '<option value="">تعذر تحميل الدورات</option>';
        courseSelect.disabled = true;
        sessionSelect.disabled = true;
        clearTraineesList();
        setMessage("تعذر تحميل قائمة الدورات.", "error");
      });
  }

  function loadSessions(courseId) {
    if (!courseId) {
      sessionSelect.innerHTML =
        '<option value="">اختر الجلسة</option>';
      sessionSelect.disabled = true;
      clearTraineesList();
      return;
    }
    sessionSelect.disabled = true;
    sessionSelect.innerHTML =
      '<option value="">جاري تحميل الجلسات...</option>';
    clearTraineesList();
    fetch(
      sessionsUrl + "?course_id=" + encodeURIComponent(String(courseId)),
      { credentials: "same-origin" }
    )
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var sessions = data.sessions || [];
        if (sessions.length === 0) {
          sessionSelect.innerHTML =
            '<option value="">لا توجد جلسات لهذه الدورة</option>';
          sessionSelect.disabled = true;
          clearTraineesList();
          return;
        }
        var html = ['<option value="">اختر الجلسة</option>'];
        sessions.forEach(function (s) {
          var label =
            (s.session_date || "") +
            " — " +
            (s.start_time || "") +
            "–" +
            (s.end_time || "");
          html.push(
            '<option value="' +
              escapeHtml(String((s.session_date || "").slice(0, 10))) +
              '">' +
              escapeHtml(label) +
              "</option>"
          );
        });
        sessionSelect.innerHTML = html.join("");
        sessionSelect.disabled = false;
      })
      .catch(function () {
        sessionSelect.innerHTML =
          '<option value="">تعذر تحميل الجلسات</option>';
        sessionSelect.disabled = true;
        clearTraineesList();
        setMessage("تعذر تحميل الجلسات.", "error");
      });
  }

  function renderTrainees(trainees) {
    currentTrainees = trainees.slice();
    if (!trainees.length) {
      listWrap.innerHTML =
        '<div class="att-empty-state flex flex-col items-center justify-center py-12 sm:py-16 text-center">' +
        '<span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 dark:bg-slate-700 text-slate-400 dark:text-slate-500" aria-hidden="true">' +
        '<svg class="h-7 w-7" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z"/></svg></span>' +
        '<p class="mt-4 text-sm font-medium text-slate-900 dark:text-slate-200">لا يوجد متدربون مسجلون في هذه الدورة</p>' +
        '<p class="mt-1 max-w-sm text-sm text-slate-500 dark:text-slate-400">سجّل المتدربين في الدورة من لوحة الإدارة أو صفحة الدورة.</p>' +
        "</div>";
      if (saveBtn) saveBtn.disabled = true;
      return;
    }
    var rows = trainees
      .map(function (t) {
        var checked = t.attended ? " checked" : "";
        var checkedAt = t.checked_at
          ? '<span class="text-xs text-slate-500 dark:text-slate-400">آخر تسجيل: ' + escapeHtml(t.checked_at) + "</span>"
          : "";
        return (
          '<label class="att-row flex cursor-pointer items-center justify-between gap-4 rounded-xl border border-slate-200 dark:border-slate-600 bg-slate-50/50 dark:bg-slate-700/30 px-4 py-3 transition-all duration-200 hover:border-slate-300 hover:bg-slate-50 dark:hover:border-slate-500 dark:hover:bg-slate-700/50 focus-within:ring-2 focus-within:ring-primary/20 focus-within:ring-offset-2 dark:focus-within:ring-offset-slate-800">' +
          '<span class="text-sm font-medium text-slate-900 dark:text-slate-100">' + escapeHtml(t.name) + "</span>" +
          '<span class="flex shrink-0 items-center gap-3">' +
          checkedAt +
          '<input type="checkbox" class="att-toggle h-5 w-5 rounded border-slate-300 text-emerald-600 focus:ring-2 focus:ring-emerald-500/30 focus:ring-offset-2 dark:border-slate-500 dark:bg-slate-700" data-user-id="' +
          String(t.user_id) +
          '"' + checked + " aria-label=\"حضور " + escapeHtml(t.name) + "\">" +
          "</span></label>"
        );
      })
      .join("");
    listWrap.innerHTML = '<div class="space-y-3">' + rows + "</div>";
    if (saveBtn) saveBtn.disabled = false;
  }

  function loadTrainees() {
    var courseId = courseSelect.value;
    var sessionDate = sessionSelect.value;
    if (!courseId || !sessionDate) {
      setMessage("اختر الدورة والجلسة (التاريخ) أولاً.", "error");
      return;
    }
    setMessage("جاري استرجاع المشتركين...", "info");
    listWrap.innerHTML =
      '<div class="flex flex-col items-center justify-center py-12 sm:py-16"><div class="h-8 w-8 animate-spin rounded-full border-2 border-slate-300 border-t-primary dark:border-slate-600 dark:border-t-white" aria-hidden="true"></div><p class="mt-3 text-sm text-slate-500 dark:text-slate-400">جاري التحميل...</p></div>';
    fetch(
      traineesUrl +
        "?course_id=" +
        encodeURIComponent(String(courseId)) +
        "&session_date=" +
        encodeURIComponent(String(sessionDate)),
      { credentials: "same-origin" }
    )
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (!data.ok) throw new Error();
        renderTrainees(data.trainees || []);
        setMessage("تم استرجاع المشتركين.", "success");
      })
      .catch(function () {
        clearTraineesList();
        setMessage("تعذر استرجاع المشتركين.", "error");
      });
  }

  function saveAttendance() {
    if (isSaving) return;
    var courseId = courseSelect.value;
    var sessionDate = sessionSelect.value;
    if (!courseId || !sessionDate) {
      setMessage("اختر الدورة والجلسة (التاريخ) أولاً.", "error");
      return;
    }
    var checkboxes = listWrap.querySelectorAll(
      'input.att-toggle[type="checkbox"][data-user-id]'
    );
    if (!checkboxes.length) {
      setMessage("لا توجد قائمة متدربين لحفظها.", "error");
      return;
    }
    var attendees = [];
    checkboxes.forEach(function (cb) {
      if (cb.checked) {
        attendees.push(parseInt(cb.getAttribute("data-user-id"), 10));
      }
    });
    isSaving = true;
    if (saveBtn) {
      saveBtn.disabled = true;
    }
    setMessage("جاري حفظ الحضور...", "info");
    fetch(saveUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken || "",
      },
      body: JSON.stringify({
        course_id: courseId,
        session_date: sessionDate,
        attendees: attendees,
      }),
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (!data.ok) throw new Error();
        setMessage(data.message || "تم تسجيل الحضور بنجاح.", "success");
        // إعادة تحميل القائمة لتحديث checked_at
        loadTrainees();
      })
      .catch(function () {
        setMessage("تعذر حفظ الحضور.", "error");
      })
      .finally(function () {
        isSaving = false;
        if (saveBtn) {
          saveBtn.disabled = false;
        }
      });
  }

  courseSelect.addEventListener("change", function () {
    loadSessions(courseSelect.value);
  });
  sessionSelect.addEventListener("change", function () {
    clearTraineesList();
    setMessage("", "info");
  });
  fetchBtn.addEventListener("click", function (e) {
    e.preventDefault();
    loadTrainees();
  });
  if (saveBtn) {
    saveBtn.addEventListener("click", function (e) {
      e.preventDefault();
      saveAttendance();
    });
  }

  // تحميل أولي لقائمة الدورات
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", loadCourses);
  } else {
    loadCourses();
  }
})();

