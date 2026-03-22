// FILE: static/js/admin/reports_rooms_attendance.js
(function () {
  "use strict";
  var config = window.ADMIN_ROOMS_ATTENDANCE_CONFIG || {};
  var utilizationUrl = config.utilizationUrl || "/admin/api/rooms/utilization";
  var sessionsUrl = config.sessionsUrl || "/admin/api/rooms/sessions";
  var conflictsUrl = config.conflictsUrl || "/admin/api/rooms/conflicts";
  var attendanceUrl = config.attendanceUrl || "/admin/api/attendance";
  var activityUrl = config.activityUrl || "/admin/api/activity/feed";
  var calendar = null;

  function getFilterParams() {
    var p = {};
    var from = document.getElementById("filter-from");
    var to = document.getElementById("filter-to");
    var room = document.getElementById("filter-room");
    var trainer = document.getElementById("filter-trainer");
    var status = document.getElementById("filter-status");
    if (from && from.value) p.from = from.value;
    if (to && to.value) p.to = to.value;
    if (room && room.value) p.room_id = room.value;
    if (trainer && trainer.value) p.trainer_id = trainer.value;
    if (status && status.value) p.status = status.value;
    return p;
  }

  function buildQueryString(params) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) { if (params[k] !== "") q.set(k, params[k]); });
    return q.toString();
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function runReport() {
    var params = getFilterParams();
    if (!params.from) document.getElementById("filter-from").value = new Date().toISOString().slice(0, 10);
    if (!params.to) document.getElementById("filter-to").value = new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
    params = getFilterParams();
    loadUtilizationAndCalendar(params);
    loadSessions(params);
    loadConflicts(params);
    loadNearFull(params);
  }

  function loadUtilizationAndCalendar(params) {
    var qs = buildQueryString(params);
    fetch(utilizationUrl + "?" + qs, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) return;
        var events = data.events || [];
        if (calendar) {
          calendar.removeAllEvents();
          events.forEach(function (ev) { calendar.addEvent(ev); });
        }
      })
      .catch(function () {});
  }

  function initCalendar() {
    var el = document.getElementById("calendar");
    if (!el || !window.FullCalendar) return;
    var params = getFilterParams();
    calendar = new FullCalendar.Calendar(el, {
      initialView: "timeGridWeek",
      locale: "ar",
      direction: "rtl",
      headerToolbar: { left: "prev,next today", center: "title", right: "dayGridMonth,timeGridWeek" },
      slotMinTime: "06:00",
      slotMaxTime: "22:00",
      events: function (fetchInfo, successCallback, failureCallback) {
        var p = getFilterParams();
        p.from = fetchInfo.startStr.slice(0, 10);
        p.to = fetchInfo.endStr.slice(0, 10);
        fetch(utilizationUrl + "?" + buildQueryString(p), { credentials: "same-origin" })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            if (data.ok && data.events) successCallback(data.events);
            else successCallback([]);
          })
          .catch(function () { successCallback([]); });
      },
      eventClick: function (info) {
        loadAttendanceForSession(info.event.id);
      }
    });
    calendar.render();
  }

  function loadSessions(params) {
    var tbody = document.getElementById("sessions-tbody");
    if (!tbody) return;
    tbody.innerHTML = "<tr><td colspan=\"6\" class=\"p-4 text-center text-slate-500\">جاري التحميل...</td></tr>";
    fetch(sessionsUrl + "?" + buildQueryString(params), { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var rows = data.data || [];
        if (rows.length === 0) {
          tbody.innerHTML = "<tr><td colspan=\"6\" class=\"p-4 text-center text-slate-500 dark:text-slate-400\">لا توجد جلسات</td></tr>";
          return;
        }
        tbody.innerHTML = rows.map(function (s) {
          var statusText = { scheduled: "محجوز", cancelled: "ملغى", completed: "مكتمل" }[s.status] || s.status;
          var titleAttr = escapeHtml(s.course_title) + " - " + (s.session_date || "");
          return "<tr class=\"border-b border-slate-200 dark:border-slate-700\">" +
            "<td class=\"p-2 text-slate-900 dark:text-slate-100\">" + escapeHtml(s.course_title) + "</td>" +
            "<td class=\"p-2 text-slate-600 dark:text-slate-400\">" + escapeHtml(s.session_date) + "</td>" +
            "<td class=\"p-2 text-slate-600 dark:text-slate-400\">" + escapeHtml(s.room_name) + "</td>" +
            "<td class=\"p-2\"><span class=\"px-2 py-0.5 rounded text-xs " + (s.status === "cancelled" ? "bg-red-100 text-red-700" : s.status === "completed" ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-700") + "\">" + statusText + "</span></td>" +
            "<td class=\"p-2 text-slate-600 dark:text-slate-400\">" + (s.attended_count || 0) + " / " + (s.enrolled_count || 0) + "</td>" +
            "<td class=\"p-2\"><button type=\"button\" class=\"btn-attendance px-2 py-1 rounded-lg border border-slate-300 dark:border-slate-600 text-sm hover:bg-slate-100 dark:hover:bg-slate-700\" data-session-id=\"" + String(s.id) + "\" data-title=\"" + titleAttr.replace(/"/g, "&quot;") + "\">تفصيل</button></td>" +
            "</tr>";
        }).join("");
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"6\" class=\"p-4 text-center text-red-500\">تعذر تحميل الجلسات</td></tr>";
      });
  }

  function loadAttendanceForSession(sessionId, title) {
    var list = document.getElementById("attendance-list");
    var titleEl = document.getElementById("attendance-session-title");
    if (titleEl) titleEl.textContent = title || "جلسة #" + sessionId;
    if (!list) return;
    var block = list.closest(".bg-white");
    if (block && block.scrollIntoView) block.scrollIntoView({ behavior: "smooth", block: "nearest" });
    list.innerHTML = "جاري التحميل...";
    fetch(attendanceUrl + "?session_id=" + encodeURIComponent(String(sessionId)), { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var rows = data.data || [];
        if (rows.length === 0) {
          list.innerHTML = "<p class=\"text-slate-500 dark:text-slate-400\">لا توجد سجلات حضور لهذه الجلسة. (يمكن تسجيل الحضور من لوحة المدرب/المتدرب)</p>";
          return;
        }
        list.innerHTML = "<ul class=\"space-y-1\">" + rows.map(function (a) {
          return "<li class=\"flex justify-between items-center\">" +
            "<span>" + escapeHtml(a.name) + "</span>" +
            "<span class=\"px-2 py-0.5 rounded text-xs " + (a.attended ? "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300" : "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-400") + "\">" + (a.attended ? "حضر" : "غائب") + "</span>" +
            (a.checked_at ? "<span class=\"text-xs text-slate-500\">" + escapeHtml(a.checked_at) + "</span>" : "") +
            "</li>";
        }).join("") + "</ul>";
      })
      .catch(function () {
        list.innerHTML = "<p class=\"text-red-500\">تعذر تحميل الحضور</p>";
      });
  }

  function loadConflicts(params) {
    var el = document.getElementById("conflicts-list");
    if (!el) return;
    var qs = buildQueryString(params);
    fetch(conflictsUrl + "?" + qs, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var conflicts = data.conflicts || [];
        if (conflicts.length === 0) {
          el.innerHTML = "<p>لا توجد تعارضات.</p>";
          return;
        }
        var dashboardUrl = document.querySelector("a[href*='admin/dashboard']");
        var baseUrl = dashboardUrl ? dashboardUrl.getAttribute("href") : "#";
        el.innerHTML = conflicts.map(function (c) {
          return "<div class=\"flex flex-wrap items-center gap-2\">" +
            "<span>قاعة " + escapeHtml(c.room_name) + " — " + escapeHtml(c.session_date) + ": " + escapeHtml(c.course1) + " مع " + escapeHtml(c.course2) + "</span>" +
            "<a href=\"" + baseUrl + "\" class=\"text-primary dark:text-accent font-medium text-xs\">حل التعارض / إعادة تعيين قاعة</a>" +
            "</div>";
        }).join("");
      })
      .catch(function () {
        el.innerHTML = "<p>تعذر تحميل التعارضات.</p>";
      });
  }

  function loadNearFull(params) {
    var el = document.getElementById("near-full-list");
    if (!el) return;
    fetch(sessionsUrl + "?" + buildQueryString(params), { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var rows = data.data || [];
        var nearFull = rows.filter(function (s) {
          var cap = s.room_capacity || 0;
          if (cap < 1) return false;
          return (s.enrolled_count || 0) >= cap * 0.9;
        });
        if (nearFull.length === 0) {
          el.innerHTML = "<p>لا توجد قاعات قريبة من الامتلاء.</p>";
          return;
        }
        el.innerHTML = nearFull.map(function (s) {
          return "<div>" + escapeHtml(s.course_title) + " — " + escapeHtml(s.room_name) + " (" + (s.enrolled_count || 0) + " / " + (s.room_capacity || 0) + ")</div>";
        }).join("");
      })
      .catch(function () {
        el.innerHTML = "<p>—</p>";
      });
  }

  function loadActivity() {
    var el = document.getElementById("activity-feed");
    if (!el) return;
    fetch(activityUrl + "?limit=50", { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var items = data.data || [];
        if (items.length === 0) {
          el.innerHTML = "<p class=\"text-slate-500\">لا يوجد نشاط حديث.</p>";
          return;
        }
        var labels = { enrollment: "تسجيل", payment: "دفع", course: "دورة", session: "جلسة" };
        el.innerHTML = items.slice(0, 25).map(function (a) {
          var t = labels[a.type] || a.type;
          var desc = a.type === "enrollment" ? (a.name + " في " + (a.title || "")) : a.type === "payment" ? (a.amount + " — " + (a.status || "")) : a.type === "course" ? (a.title || "") : a.type === "session" ? (a.title + " " + (a.session_date || "")) : "";
          return "<div class=\"flex justify-between gap-2 py-1 border-b border-slate-100 dark:border-slate-700\"><span>" + t + ": " + escapeHtml(desc) + "</span><span class=\"text-xs text-slate-500\">" + escapeHtml((a.created_at || "").slice(0, 16)) + "</span></div>";
        }).join("");
      })
      .catch(function () {
        el.innerHTML = "<p class=\"text-slate-500\">تعذر تحميل النشاط.</p>";
      });
  }

  document.getElementById("report-filters")?.addEventListener("submit", function (e) {
    e.preventDefault();
    runReport();
  });

  var sessionsTbody = document.getElementById("sessions-tbody");
  if (sessionsTbody) {
    sessionsTbody.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest && e.target.closest(".btn-attendance");
      if (!btn) return;
      e.preventDefault();
      e.stopPropagation();
      var sid = btn.getAttribute("data-session-id");
      var title = btn.getAttribute("data-title");
      if (sid) loadAttendanceForSession(sid, title || null);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      initCalendar();
      runReport();
      loadActivity();
    });
  } else {
    initCalendar();
    runReport();
    loadActivity();
  }
})();
