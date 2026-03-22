// FILE: static/js/trainer_courses.js
// نموذج إنشاء دورة: جلسات ديناميكية، فحص تعارض القاعة قبل الإرسال، تحقق الحقول.
(function () {
  "use strict";

  var config = window.TRAINER_COURSES_CONFIG || {};
  var checkRoomUrl = config.checkRoomUrl || "";
  var csrfToken = config.csrfToken || "";
  var rooms = config.rooms || [];

  var sessionsList = document.getElementById("sessions-list");
  var btnAddSession = document.getElementById("btn-add-session");
  var form = document.getElementById("form-create-course");
  var sessionsError = document.getElementById("sessions-error");

  // مرفقات الدورة (مشابه لفكرة جلسات الدورة)
  var attachmentsList = document.getElementById("attachments-list");
  var btnAddAttachment = document.getElementById("btn-add-attachment");
  var attachmentsError = document.getElementById("attachments-error");

  // ───── طريقة الحضور: تعطيل/تفعيل حقول القاعات ─────
  var attendanceMethodSelect = document.getElementById("attendance_method");
  var roomIdSelect = document.getElementById("room_id");

  function updateRoomFieldsState() {
    var isOnline = attendanceMethodSelect && attendanceMethodSelect.value === "online";
    
    // تعطيل/تفعيل القاعة الافتراضية
    if (roomIdSelect) {
      roomIdSelect.disabled = isOnline;
      if (isOnline) {
        roomIdSelect.value = "";
        roomIdSelect.classList.add("opacity-50", "cursor-not-allowed");
      } else {
        roomIdSelect.classList.remove("opacity-50", "cursor-not-allowed");
      }
    }

    // تعطيل/تفعيل حقول القاعة في الجلسات
    var sessionRoomSelects = document.querySelectorAll("select[name=\"session_room_id[]\"]");
    sessionRoomSelects.forEach(function (select) {
      select.disabled = isOnline;
      if (isOnline) {
        select.value = "";
        select.classList.add("opacity-50", "cursor-not-allowed");
      } else {
        select.classList.remove("opacity-50", "cursor-not-allowed");
      }
    });
  }

  if (attendanceMethodSelect) {
    attendanceMethodSelect.addEventListener("change", updateRoomFieldsState);
    // تشغيل عند تحميل الصفحة
    updateRoomFieldsState();
  }

  // ───── التحقق من تواريخ الجلسات عند تغيير نطاق الدورة ─────
  var courseStartDateInput = document.getElementById("start_date");
  var courseEndDateInput = document.getElementById("end_date");

  function validateAllSessionDates() {
    var rows = document.querySelectorAll(".session-row");
    rows.forEach(function (row) {
      validateSessionDateRow(row);
    });
  }

  if (courseStartDateInput) {
    courseStartDateInput.addEventListener("change", validateAllSessionDates);
  }
  if (courseEndDateInput) {
    courseEndDateInput.addEventListener("change", validateAllSessionDates);
  }

  function attachmentIndex() {
    return document.querySelectorAll(".attachment-row").length;
  }

  function addAttachmentRow() {
    var idx = attachmentIndex();
    var row = document.createElement("div");
    row.className = "attachment-row flex items-center gap-2 mb-2";
    row.innerHTML =
      "<input type=\"file\" name=\"attachment_" + idx + "\" accept=\".pdf,.zip\" class=\"flex-1 px-2 py-1.5 rounded border border-slate-300 text-sm\">" +
      "<button type=\"button\" class=\"btn-remove-attachment px-2 py-1.5 rounded bg-red-100 text-red-700 text-xs hover:bg-red-200\">حذف</button>";
    if (attachmentsList) {
      attachmentsList.appendChild(row);
      var btnRemove = row.querySelector(".btn-remove-attachment");
      if (btnRemove) {
        btnRemove.addEventListener("click", function () {
          row.remove();
        });
      }
    }
  }

  if (btnAddAttachment) {
    btnAddAttachment.addEventListener("click", function () {
      addAttachmentRow();
    });
  }

  // صف مرفق واحد افتراضي عند عدم وجود أي صفوف
  if (attachmentsList && attachmentIndex() === 0) {
    addAttachmentRow();
  }

  function sessionIndex() {
    return document.querySelectorAll(".session-row").length;
  }

  function addSessionRow(sessionDate, startTime, endTime, roomId, sessionId) {
    var idx = sessionIndex();
    var roomOptions = rooms.map(function (r) {
      var sel = r.id == roomId ? " selected" : "";
      return "<option value=\"" + (r.id || "") + "\"" + sel + ">" + (r.room_name || "") + "</option>";
    }).join("");
    var sessionIdInput = sessionId ? "<input type=\"hidden\" name=\"session_id[]\" value=\"" + sessionId + "\">" : "<input type=\"hidden\" name=\"session_id[]\" value=\"\">";
    
    // التحقق من طريقة الحضور لتعطيل حقل القاعة
    var isOnline = attendanceMethodSelect && attendanceMethodSelect.value === "online";
    var disabledAttr = isOnline ? " disabled" : "";
    var disabledClass = isOnline ? " opacity-50 cursor-not-allowed" : "";
    
    var row = document.createElement("div");
    row.className = "session-row border border-slate-200 rounded-lg p-3 mb-2 bg-slate-50";
    row.innerHTML =
      "<div class=\"grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2 items-end\">" +
      sessionIdInput +
      "<div class=\"session-date-wrapper\"><label class=\"block text-xs text-slate-600 mb-1\">التاريخ</label><input type=\"date\" name=\"session_date[]\" class=\"w-full px-2 py-1.5 rounded border border-slate-300 text-sm session-date-input\" value=\"" + (sessionDate || "") + "\"><p class=\"session-date-warning text-xs text-red-600 mt-1 hidden\"></p></div>" +
      "<div><label class=\"block text-xs text-slate-600 mb-1\">بداية</label><input type=\"time\" name=\"session_start_time[]\" class=\"w-full px-2 py-1.5 rounded border border-slate-300 text-sm\" value=\"" + (startTime || "") + "\"></div>" +
      "<div><label class=\"block text-xs text-slate-600 mb-1\">نهاية</label><input type=\"time\" name=\"session_end_time[]\" class=\"w-full px-2 py-1.5 rounded border border-slate-300 text-sm\" value=\"" + (endTime || "") + "\"></div>" +
      "<div><label class=\"block text-xs text-slate-600 mb-1\">القاعة</label><select name=\"session_room_id[]\"" + disabledAttr + " class=\"w-full px-2 py-1.5 rounded border border-slate-300 text-sm" + disabledClass + "\"><option value=\"\">—</option>" + roomOptions + "</select></div>" +
      "<div><button type=\"button\" class=\"btn-remove-session px-2 py-1.5 rounded bg-red-100 text-red-700 text-sm hover:bg-red-200\">حذف</button></div>" +
      "</div>";
    if (sessionsList) {
      sessionsList.appendChild(row);
      row.querySelector(".btn-remove-session").addEventListener("click", function () {
        row.remove();
      });
      
      // إضافة مستمع حدث للتحقق من تاريخ الجلسة
      var dateInput = row.querySelector("input[name=\"session_date[]\"]");
      if (dateInput) {
        dateInput.addEventListener("change", function () {
          validateSessionDateRow(row);
        });
        // التحقق فوراً إذا كان هناك تاريخ محدد
        if (sessionDate) {
          validateSessionDateRow(row);
        }
      }
    }
  }

  // التحقق من تاريخ الجلسة مقابل نطاق الدورة
  function validateSessionDateRow(row) {
    var dateInput = row.querySelector("input[name=\"session_date[]\"]");
    var warningEl = row.querySelector(".session-date-warning");
    var courseStartDateInput = document.getElementById("start_date");
    var courseEndDateInput = document.getElementById("end_date");
    
    if (!dateInput || !warningEl) return;
    
    var sessionDate = dateInput.value;
    var courseStart = courseStartDateInput ? courseStartDateInput.value : "";
    var courseEnd = courseEndDateInput ? courseEndDateInput.value : "";
    
    // إخفاء التحذير وإعادة الحالة الافتراضية
    warningEl.classList.add("hidden");
    warningEl.textContent = "";
    dateInput.classList.remove("border-red-500", "bg-red-50");
    dateInput.classList.add("border-slate-300");
    row.classList.remove("border-red-400");
    row.classList.add("border-slate-200");
    
    if (!sessionDate) return;
    
    var warningMsg = "";
    
    if (courseStart && sessionDate < courseStart) {
      warningMsg = "⚠ التاريخ قبل بداية الدورة (" + courseStart + ")";
    } else if (courseEnd && sessionDate > courseEnd) {
      warningMsg = "⚠ التاريخ بعد نهاية الدورة (" + courseEnd + ")";
    }
    
    if (warningMsg) {
      warningEl.textContent = warningMsg;
      warningEl.classList.remove("hidden");
      dateInput.classList.remove("border-slate-300");
      dateInput.classList.add("border-red-500", "bg-red-50");
      row.classList.remove("border-slate-200");
      row.classList.add("border-red-400");
    }
  }
  
  // جعل الدالة متاحة عالمياً للاستخدام من trainer_courses_cards.js
  window.addSessionRow = addSessionRow;

  if (btnAddSession) {
    btnAddSession.addEventListener("click", function () {
      addSessionRow("", "", "", null);
    });
  }

  // ───── زر تكرار الجلسة ─────
  var btnDuplicateSession = document.getElementById("btn-duplicate-session");

  function addDaysToDate(dateStr, days) {
    if (!dateStr) return "";
    var d = new Date(dateStr);
    d.setDate(d.getDate() + days);
    var y = d.getFullYear();
    var m = String(d.getMonth() + 1).padStart(2, "0");
    var day = String(d.getDate()).padStart(2, "0");
    return y + "-" + m + "-" + day;
  }

  function duplicateLastSession() {
    var rows = document.querySelectorAll(".session-row");
    if (rows.length === 0) {
      // إذا لم توجد جلسات، أضف جلسة فارغة
      addSessionRow("", "", "", null);
      return;
    }
    var lastRow = rows[rows.length - 1];
    var lastDate = lastRow.querySelector("input[name=\"session_date[]\"]");
    var lastStart = lastRow.querySelector("input[name=\"session_start_time[]\"]");
    var lastEnd = lastRow.querySelector("input[name=\"session_end_time[]\"]");
    var lastRoom = lastRow.querySelector("select[name=\"session_room_id[]\"]");

    var newDate = addDaysToDate(lastDate ? lastDate.value : "", 1);
    var newStart = lastStart ? lastStart.value : "";
    var newEnd = lastEnd ? lastEnd.value : "";
    var newRoomId = lastRoom ? lastRoom.value : null;

    addSessionRow(newDate, newStart, newEnd, newRoomId, null);
  }

  if (btnDuplicateSession) {
    btnDuplicateSession.addEventListener("click", duplicateLastSession);
  }

  if (sessionsList && sessionIndex() === 0) {
    addSessionRow("", "", "", null);
  }

  function collectSessions() {
    var rows = document.querySelectorAll(".session-row");
    var out = [];
    rows.forEach(function (row) {
      var date = row.querySelector("input[name=\"session_date[]\"]");
      var start = row.querySelector("input[name=\"session_start_time[]\"]");
      var end = row.querySelector("input[name=\"session_end_time[]\"]");
      var room = row.querySelector("select[name=\"session_room_id[]\"]");
      if (date && start && end && date.value && start.value && end.value) {
        out.push({
          session_date: date.value,
          start_time: start.value,
          end_time: end.value,
          room_id: room && room.value ? parseInt(room.value, 10) : null
        });
      }
    });
    return out;
  }

  function checkRoomConflicts(sessions, done) {
    if (!checkRoomUrl || !sessions.length) {
      done([]);
      return;
    }
    var payload = JSON.stringify({ sessions: sessions, csrf_token: csrfToken });
    fetch(checkRoomUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: payload,
      credentials: "same-origin"
    })
      .then(function (r) {
        return r.json().then(function (data) {
          done(r.ok && data && data.conflicts ? data.conflicts : []);
        }).catch(function () { done([]); });
      })
      .catch(function () { done([]); });
  }

  function validateSessions() {
    var courseStartDateInput = document.getElementById("start_date");
    var courseEndDateInput = document.getElementById("end_date");
    var courseStartDate = courseStartDateInput ? courseStartDateInput.value : "";
    var courseEndDate = courseEndDateInput ? courseEndDateInput.value : "";

    // إزالة أي تمييز سابق
    document.querySelectorAll(".session-row").forEach(function(r) {
      r.classList.remove("border-red-500", "bg-red-50");
      r.classList.add("border-slate-200", "bg-slate-50");
    });

    var rows = document.querySelectorAll(".session-row");
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      var date = row.querySelector("input[name=\"session_date[]\"]");
      var start = row.querySelector("input[name=\"session_start_time[]\"]");
      var end = row.querySelector("input[name=\"session_end_time[]\"]");
      if (date && start && end && date.value && start.value && end.value) {
        var errorMsg = "";
        if (courseStartDate && date.value < courseStartDate) {
          errorMsg = "⚠ تاريخ الجلسة (" + date.value + ") قبل تاريخ بداية الدورة (" + courseStartDate + ")";
        } else if (courseEndDate && date.value > courseEndDate) {
          errorMsg = "⚠ تاريخ الجلسة (" + date.value + ") بعد تاريخ نهاية الدورة (" + courseEndDate + ")";
        } else if (start.value >= end.value) {
          errorMsg = "⚠ وقت البداية يجب أن يكون قبل وقت النهاية في الجلسة.";
        }
        
        if (errorMsg) {
          // تمييز الصف الخاطئ
          row.classList.remove("border-slate-200", "bg-slate-50");
          row.classList.add("border-red-500", "bg-red-50");
          
          // إظهار رسالة في عنصر الخطأ
          if (sessionsError) {
            sessionsError.textContent = errorMsg;
            sessionsError.classList.remove("hidden");
            sessionsError.scrollIntoView({ behavior: "smooth", block: "nearest" });
          }
          
          // تنبيه منبثق
          alert(errorMsg + "\n\nيرجى تصحيح تاريخ الجلسة ليتوافق مع نطاق تواريخ الدورة.");
          
          // تمرير للصف الخاطئ
          row.scrollIntoView({ behavior: "smooth", block: "center" });
          
          return false;
        }
      }
    }
    if (sessionsError) sessionsError.classList.add("hidden");
    return true;
  }

  // جعل addAttachmentRow متاحة عالمياً لاستخدامها عند إعادة تعيين النموذج
  window.addAttachmentRow = addAttachmentRow;

  if (form) {
    form.addEventListener("submit", function (e) {
      var title = document.getElementById("title");
      if (title && (title.value.length < 5 || title.value.length > 150)) {
        e.preventDefault();
        var err = document.getElementById("title-error");
        if (err) { err.textContent = "اسم الدورة بين 5 و 150 حرفاً."; err.classList.remove("hidden"); }
        return false;
      }
      if (!validateSessions()) {
        e.preventDefault();
        return false;
      }
      var sessions = collectSessions();
      if (sessions.length === 0) {
        e.preventDefault();
        if (sessionsError) {
          sessionsError.textContent = "أضف جلسة واحدة على الأقل بتاريخ ووقت صحيحين.";
          sessionsError.classList.remove("hidden");
        }
        return false;
      }
      e.preventDefault();
      checkRoomConflicts(sessions, function (conflicts) {
        if (conflicts.length > 0) {
          var lines = [];
          for (var i = 0; i < conflicts.length; i++) {
            var c = conflicts[i];
            var roomName = c.room_name || "القاعة " + (c.room_id || "");
            var req = c.requested || {};
            var ex = c.existing || {};
            lines.push("تعارض: القاعة \"" + roomName + "\" بتاريخ " + (c.session_date || "") +
              " — جلستك المطلوبة (" + (req.start_time || "") + " - " + (req.end_time || "") + ") تتعارض مع دورة \"" +
              (ex.title || "غير معروفة") + "\" (" + (ex.start_time || "") + " - " + (ex.end_time || "") + ")");
          }
          var msg = lines.join("\n");
          // رسالة منبثقة مضمونة الظهور
          alert("⚠ لا يمكن الحفظ — تعارض في حجز القاعة:\n\n" + msg);
          // تنبيه في الصفحة
          var conflictAlert = document.getElementById("conflict-alert");
          if (!conflictAlert && form) {
            conflictAlert = document.createElement("div");
            conflictAlert.id = "conflict-alert";
            conflictAlert.setAttribute("role", "alert");
            conflictAlert.className = "p-4 rounded-xl border-2 border-red-400 bg-red-50 text-red-800 mb-4";
            form.insertBefore(conflictAlert, form.firstChild);
          }
          if (conflictAlert) {
            conflictAlert.innerHTML = "<strong>⚠ لا يمكن الحفظ — تعارض في حجز القاعة:</strong><br><br>" + msg.replace(/\n/g, "<br>");
            conflictAlert.classList.remove("hidden");
            conflictAlert.style.display = "block";
            conflictAlert.scrollIntoView({ behavior: "smooth", block: "start" });
          }
          if (sessionsError) {
            sessionsError.textContent = "⚠ " + msg.replace(/\n/g, ". ");
            sessionsError.classList.remove("hidden");
            sessionsError.scrollIntoView({ behavior: "smooth", block: "nearest" });
          }
          return;
        }
        if (sessionsError) sessionsError.classList.add("hidden");
        var conflictAlert = document.getElementById("conflict-alert");
        if (conflictAlert) { conflictAlert.classList.add("hidden"); conflictAlert.style.display = "none"; }
        // إرسال النموذج عبر FormData + fetch لضمان تضمين الملفات المرفقة بشكل صحيح
        var submitBtn = document.getElementById("btn-submit");
        if (submitBtn) {
          submitBtn.setAttribute("data-submit-text", submitBtn.textContent);
          submitBtn.disabled = true;
          submitBtn.textContent = "جاري الحفظ...";
        }
        var fd = new FormData(form);
        var formAction = form.action;
        console.log("Submitting form to:", formAction);
        fetch(formAction, {
          method: "POST",
          body: fd,
          credentials: "same-origin",
          redirect: "follow"
        })
          .then(function (r) {
            if (r.redirected && r.url) {
              window.location.href = r.url;
            } else {
              return r.text().then(function (html) {
                document.open();
                document.write(html);
                document.close();
              });
            }
          })
          .catch(function () {
            if (submitBtn) {
              submitBtn.disabled = false;
              submitBtn.textContent = submitBtn.getAttribute("data-submit-text") || "إنشاء الدورة";
            }
            if (attachmentsError) {
              attachmentsError.textContent = "حدث خطأ أثناء الإرسال. حاول مرة أخرى.";
              attachmentsError.classList.remove("hidden");
            }
          });
      });
    });
  }
})();
