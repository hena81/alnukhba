// FILE: static/js/trainer_calendar.js
// FullCalendar: عرض أحداث المدرب، السحب والإفلات لتغيير وقت/قاعة الجلسة مع التحقق من التعارض.
(function () {
  "use strict";

  var config = window.TRAINER_CALENDAR_CONFIG || {};
  var eventsUrl = config.eventsUrl || "";
  var moveUrlBase = config.moveUrlBase || "";
  var csrfToken = config.csrfToken || "";

  var calendarEl = document.getElementById("calendar");
  var toastEl = document.getElementById("calendar-toast");

  function showToast(msg) {
    if (toastEl) {
      toastEl.textContent = msg;
      toastEl.classList.remove("hidden");
      setTimeout(function () { toastEl.classList.add("hidden"); }, 3000);
    }
  }

  if (!calendarEl) return;

  var calendar = new FullCalendar.Calendar(calendarEl, {
    locale: "ar",
    direction: "rtl",
    initialView: "timeGridWeek",
    headerToolbar: { left: "prev,next today", center: "title", right: "dayGridMonth,timeGridWeek" },
    slotMinTime: "06:00:00",
    slotMaxTime: "22:00:00",
    editable: true,
    eventDrop: function (info) {
      var id = info.event.id;
      if (!id || id.indexOf("session-") !== 0) return;
      var sessionId = id.replace("session-", "");
      var start = info.event.start;
      var end = info.event.end;
      if (!start || !end) {
        info.revert();
        return;
      }
      var sessionDate = start.toISOString().slice(0, 10);
      var startTime = start.toTimeString().slice(0, 5);
      var endTime = end.toTimeString().slice(0, 5);
      var roomId = info.event.extendedProps && info.event.extendedProps.roomId;

      var fd = new FormData();
      fd.append("csrf_token", csrfToken);
      fd.append("session_date", sessionDate);
      fd.append("start_time", startTime);
      fd.append("end_time", endTime);
      if (roomId) fd.append("room_id", roomId);

      fetch(moveUrlBase + "/" + sessionId + "/move", {
        method: "POST",
        body: fd,
        credentials: "same-origin",
        headers: { "X-CSRF-Token": csrfToken }
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (data.ok) {
            showToast("تم نقل الجلسة.");
          } else {
            info.revert();
            showToast(data.message || "تعارض أو خطأ. تم إرجاع الجلسة.");
          }
        })
        .catch(function () {
          info.revert();
          showToast("حدث خطأ. تم إرجاع الجلسة.");
        });
    },
    eventResize: function (info) {
      var id = info.event.id;
      if (!id || id.indexOf("session-") !== 0) {
        info.revert();
        return;
      }
      var sessionId = id.replace("session-", "");
      var start = info.event.start;
      var end = info.event.end;
      if (!start || !end) {
        info.revert();
        return;
      }
      var sessionDate = start.toISOString().slice(0, 10);
      var startTime = start.toTimeString().slice(0, 5);
      var endTime = end.toTimeString().slice(0, 5);
      var roomId = info.event.extendedProps && info.event.extendedProps.roomId;

      var fd = new FormData();
      fd.append("csrf_token", csrfToken);
      fd.append("session_date", sessionDate);
      fd.append("start_time", startTime);
      fd.append("end_time", endTime);
      if (roomId) fd.append("room_id", roomId);

      fetch(moveUrlBase + "/" + sessionId + "/move", {
        method: "POST",
        body: fd,
        credentials: "same-origin",
        headers: { "X-CSRF-Token": csrfToken }
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (!data.ok) info.revert();
        })
        .catch(function () { info.revert(); });
    },
    events: function (fetchInfo, successCallback, failureCallback) {
      fetch(eventsUrl, { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(successCallback)
        .catch(failureCallback);
    }
  });

  calendar.render();
  window.trainerCalendar = calendar;
})();
