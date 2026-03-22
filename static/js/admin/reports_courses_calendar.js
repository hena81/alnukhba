// FILE: static/js/admin/reports_courses_calendar.js
(function () {
  "use strict";
  var config = window.ADMIN_COURSES_CALENDAR_CONFIG || {};
  var utilizationUrl = config.utilizationUrl || "/admin/api/rooms/utilization";
  var sessionsUrl = config.sessionsUrl || "/admin/api/rooms/sessions";
  var freeSlotsUrl = config.freeSlotsUrl || "/admin/api/reports/courses-calendar/free-slots";
  var calendar = null;

  function getFilterParams() {
    var p = {};
    var fromEl = document.getElementById("filter-from");
    var toEl = document.getElementById("filter-to");
    var roomEl = document.getElementById("filter-room");
    var courseEl = document.getElementById("filter-course");
    var trainerEl = document.getElementById("filter-trainer");
    var statusEl = document.getElementById("filter-status");
    if (fromEl && fromEl.value) p.from = fromEl.value;
    if (toEl && toEl.value) p.to = toEl.value;
    if (roomEl && roomEl.value) p.room_id = roomEl.value;
    if (courseEl && courseEl.value) p.course_id = courseEl.value;
    if (trainerEl && trainerEl.value) p.trainer_id = trainerEl.value;
    if (statusEl && statusEl.value) p.status = statusEl.value;
    return p;
  }

  function buildQueryString(params) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) {
      if (params[k] !== "" && params[k] != null) q.set(k, params[k]);
    });
    return q.toString();
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function setDefaultDates() {
    var fromEl = document.getElementById("filter-from");
    var toEl = document.getElementById("filter-to");
    if (fromEl && !fromEl.value)
      fromEl.value = new Date().toISOString().slice(0, 10);
    if (toEl && !toEl.value) {
      var d = new Date();
      d.setDate(d.getDate() + 14);
      toEl.value = d.toISOString().slice(0, 10);
    }
  }

  function runReport() {
    setDefaultDates();
    var params = getFilterParams();
    if (!params.from) {
      var fe = document.getElementById("filter-from");
      if (fe) fe.value = new Date().toISOString().slice(0, 10);
    }
    if (!params.to) {
      var te = document.getElementById("filter-to");
      if (te) {
        var d = new Date();
        d.setDate(d.getDate() + 14);
        te.value = d.toISOString().slice(0, 10);
      }
    }
    params = getFilterParams();
    loadCalendarEvents(params);
    loadSessions(params);
    loadFreeSlots(params);
  }

  function loadCalendarEvents(params) {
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
      }
    });
    calendar.render();
  }

  function loadSessions(params) {
    var tbody = document.getElementById("sessions-tbody");
    if (!tbody) return;
    tbody.innerHTML = "<tr><td colspan=\"6\" class=\"px-4 py-8 text-center text-slate-500 dark:text-slate-400 text-sm\">جاري التحميل...</td></tr>";
    fetch(sessionsUrl + "?" + buildQueryString(params), { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var rows = data.data || [];
        if (rows.length === 0) {
          tbody.innerHTML = "<tr><td colspan=\"6\" class=\"px-4 py-8 text-center text-slate-500 dark:text-slate-400 text-sm\">لا توجد جلسات</td></tr>";
          return;
        }
        var statusMap = { scheduled: "محجوز", cancelled: "ملغى", completed: "مكتمل" };
        tbody.innerHTML = rows.map(function (s) {
          var statusText = statusMap[s.status] || s.status;
          var timeRange = escapeHtml(s.start_time || "") + " – " + escapeHtml(s.end_time || "");
          return "<tr>" +
            "<td class=\"px-3 py-3 text-sm text-slate-900 dark:text-slate-100\">" + escapeHtml(s.course_title) + "</td>" +
            "<td class=\"px-3 py-3 text-sm text-slate-600 dark:text-slate-400\">" + escapeHtml(s.session_date) + "</td>" +
            "<td class=\"px-3 py-3 text-sm text-slate-600 dark:text-slate-400\">" + timeRange + "</td>" +
            "<td class=\"px-3 py-3 text-sm text-slate-600 dark:text-slate-400\">" + escapeHtml(s.room_name) + "</td>" +
            "<td class=\"px-3 py-3 text-sm text-slate-600 dark:text-slate-400\">" + escapeHtml(s.trainer_name) + "</td>" +
            "<td class=\"px-3 py-3\"><span class=\"inline-flex px-2 py-0.5 rounded-md text-xs font-medium " +
            (s.status === "cancelled" ? "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300" :
             s.status === "completed" ? "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300" :
             "bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300") + "\">" + statusText + "</span></td>" +
            "</tr>";
        }).join("");
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"6\" class=\"px-4 py-8 text-center text-red-500 text-sm\">تعذر تحميل الجلسات</td></tr>";
      });
  }

  function loadFreeSlots(params) {
    var tbody = document.getElementById("free-slots-tbody");
    if (!tbody) return;
    var from = params.from || new Date().toISOString().slice(0, 10);
    var to = params.to || from;
    var qs = "from=" + encodeURIComponent(from) + "&to=" + encodeURIComponent(to);
    if (params.room_id) qs += "&room_id=" + encodeURIComponent(params.room_id);
    tbody.innerHTML = "<tr><td colspan=\"3\" class=\"px-4 py-8 text-center text-slate-500 dark:text-slate-400 text-sm\">جاري التحميل...</td></tr>";
    fetch(freeSlotsUrl + "?" + qs, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error();
        var slots = data.free_slots || [];
        if (slots.length === 0) {
          tbody.innerHTML = "<tr><td colspan=\"3\" class=\"px-4 py-8 text-center text-slate-500 dark:text-slate-400 text-sm\">لا توجد أوقات فارغة في النطاق المحدد</td></tr>";
          return;
        }
        tbody.innerHTML = slots.map(function (slot) {
          var range = escapeHtml(slot.start_time) + " – " + escapeHtml(slot.end_time);
          return "<tr>" +
            "<td class=\"px-3 py-3 text-sm text-slate-900 dark:text-slate-100\">" + escapeHtml(slot.room_name) + "</td>" +
            "<td class=\"px-3 py-3 text-sm text-slate-600 dark:text-slate-400\">" + escapeHtml(slot.date) + "</td>" +
            "<td class=\"px-3 py-3 text-sm text-slate-600 dark:text-slate-400\">" + range + "</td>" +
            "</tr>";
        }).join("");
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"3\" class=\"px-4 py-8 text-center text-red-500 text-sm\">تعذر تحميل الأوقات الفارغة</td></tr>";
      });
  }

  document.addEventListener("DOMContentLoaded", function () {
    setDefaultDates();
    initCalendar();
    runReport();
    ["filter-room", "filter-course", "filter-from", "filter-to", "filter-trainer", "filter-status"].forEach(function (id) {
      var elm = document.getElementById(id);
      if (elm) elm.addEventListener("change", runReport);
    });
  });
})();
