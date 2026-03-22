// FILE: static/js/admin/rooms.js
// إدارة القاعات داخل لوحة الأدمن — جلب القائمة، إضافة، تعديل، حذف مع Toast وتحديث الجدول بدون إعادة تحميل الصفحة.
(function () {
  "use strict";

  var config = window.ADMIN_ROOMS_CONFIG || {};
  var listUrl = config.listUrl || "";
  var addUrl = config.addUrl || "";
  var editUrlBase = config.editUrlBase || "";
  var deleteUrlBase = config.deleteUrlBase || "";
  var csrfToken = config.csrfToken || "";

  var state = { items: [], deleteTargetId: null };
  var sectionHalls = document.getElementById("section-halls");
  var tbody = document.getElementById("rooms-tbody");
  var cardsMobile = document.getElementById("rooms-cards-mobile");
  var tableWrapper = document.getElementById("rooms-table-wrapper");

  // --- Toast (رسائل النجاح والخطأ بدون إعادة تحميل) ---
  function showToast(message, type) {
    type = type || "success";
    var container = document.getElementById("rooms-toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "rooms-toast-container";
      container.setAttribute("aria-live", "polite");
      container.className = "fixed top-4 left-1/2 -translate-x-1/2 z-[100] max-w-md w-[90vw] space-y-2";
      document.body.appendChild(container);
    }
    var isError = type === "error";
    var el = document.createElement("div");
    el.className =
      "px-4 py-3 rounded-lg text-sm shadow-lg " +
      (isError ? "bg-red-100 text-red-800 border border-red-200" : "bg-green-100 text-green-800 border border-green-200");
    el.textContent = message;
    container.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 4000);
  }

  // --- جلب قائمة القاعات وتحديث الجدول ---
  function fetchRooms() {
    if (!tbody) return;
    tbody.innerHTML = "<tr><td colspan=\"5\" class=\"p-8 text-center text-slate-500\">جاري التحميل...</td></tr>";
    if (cardsMobile) {
      cardsMobile.classList.add("hidden");
      cardsMobile.innerHTML = "";
    }

    fetch(listUrl, { credentials: "same-origin" })
      .then(function (res) {
        if (!res.ok) throw new Error("Network error");
        return res.json();
      })
      .then(function (data) {
        state.items = data.items || [];
        renderTable();
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"5\" class=\"p-8 text-center text-red-600\">حدث خطأ في التحميل.</td></tr>";
      });
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function renderTable() {
    if (!tbody) return;
    if (!state.items.length) {
      tbody.innerHTML = "<tr><td colspan=\"5\" class=\"p-8 text-center text-slate-500\">لا توجد قاعات. أضف قاعة جديدة.</td></tr>";
      if (cardsMobile) cardsMobile.classList.add("hidden");
      return;
    }

    var editIcon =
      "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z\"/></svg>";
    var deleteIcon =
      "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16\"/></svg>";

    var html = state.items
      .map(function (r) {
        var activeText = r.is_active ? "نعم" : "لا";
        var activeClass = r.is_active ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600";
        var notesShort = (r.notes || "").length > 40 ? (r.notes || "").slice(0, 40) + "…" : (r.notes || "—");
        return (
          "<tr class=\"border-t border-slate-200 hover:bg-slate-50\">" +
          "<td class=\"p-3 font-medium\">" +
          escapeHtml(r.room_name) +
          "</td>" +
          "<td class=\"p-3 text-slate-600\">" +
          escapeHtml(String(r.capacity)) +
          "</td>" +
          "<td class=\"p-3\"><span class=\"px-2 py-1 rounded text-xs " +
          activeClass +
          "\">" +
          activeText +
          "</span></td>" +
          "<td class=\"p-3 text-slate-600 max-w-[200px] truncate\" title=\"" +
          escapeHtml(r.notes || "") +
          "\">" +
          escapeHtml(notesShort) +
          "</td>" +
          "<td class=\"p-3\">" +
          "<button type=\"button\" class=\"rooms-btn-edit p-1.5 rounded hover:bg-slate-200 text-slate-600\" data-id=\"" +
          r.id +
          "\" aria-label=\"تعديل " +
          escapeHtml(r.room_name) +
          "\">" +
          editIcon +
          "</button>" +
          "<button type=\"button\" class=\"rooms-btn-delete p-1.5 rounded hover:bg-red-100 text-red-600\" data-id=\"" +
          r.id +
          "\" aria-label=\"حذف " +
          escapeHtml(r.room_name) +
          "\">" +
          deleteIcon +
          "</button>" +
          "</td></tr>"
        );
      })
      .join("");
    tbody.innerHTML = html;

    // عرض البطاقات على الشاشات الصغيرة
    if (cardsMobile && tableWrapper) {
      if (window.matchMedia("(max-width: 768px)").matches) {
        cardsMobile.classList.remove("hidden");
        cardsMobile.innerHTML = state.items
          .map(function (r) {
            var activeText = r.is_active ? "نعم" : "لا";
            return (
              "<div class=\"p-4\">" +
              "<p class=\"font-medium\">" +
              escapeHtml(r.room_name) +
              "</p>" +
              "<p class=\"text-sm text-slate-600\">السعة: " +
              escapeHtml(String(r.capacity)) +
              " · فعالة: " +
              activeText +
              "</p>" +
              (r.notes ? "<p class=\"text-sm text-slate-500 truncate\">" + escapeHtml(r.notes) + "</p>" : "") +
              "<div class=\"mt-2 flex gap-2\">" +
              "<button type=\"button\" class=\"rooms-btn-edit p-1.5 rounded hover:bg-slate-200 text-slate-600\" data-id=\"" +
              r.id +
              "\">تعديل</button>" +
              "<button type=\"button\" class=\"rooms-btn-delete p-1.5 rounded hover:bg-red-100 text-red-600\" data-id=\"" +
              r.id +
              "\">حذف</button>" +
              "</div></div>"
            );
          })
          .join("");
        tableWrapper.classList.add("hidden");
      } else {
        tableWrapper.classList.remove("hidden");
        cardsMobile.classList.add("hidden");
      }
    }

    bindRowButtons();
  }

  function bindRowButtons() {
    [].forEach.call(document.querySelectorAll(".rooms-btn-edit"), function (btn) {
      btn.addEventListener("click", function () {
        openEditModal(parseInt(btn.getAttribute("data-id"), 10));
      });
    });
    [].forEach.call(document.querySelectorAll(".rooms-btn-delete"), function (btn) {
      btn.addEventListener("click", function () {
        openDeleteModal(parseInt(btn.getAttribute("data-id"), 10));
      });
    });
  }

  // --- Modal إضافة قاعة ---
  var modalAdd = document.getElementById("rooms-modal-add");
  var formAdd = document.getElementById("rooms-form-add");
  var btnAdd = document.getElementById("rooms-btn-add");

  if (btnAdd) {
    btnAdd.addEventListener("click", function () {
      if (formAdd) {
        formAdd.reset();
        document.getElementById("add-is_active").checked = true;
        document.getElementById("add-capacity").value = "0";
      }
      if (modalAdd) modalAdd.classList.remove("hidden");
    });
  }

  if (formAdd) {
    formAdd.addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(formAdd);
      fd.append("csrf_token", csrfToken);
      fd.append("is_active", document.getElementById("add-is_active").checked ? "1" : "0");
      fetch(addUrl, {
        method: "POST",
        body: fd,
        credentials: "same-origin",
      })
        .then(function (res) {
          return res.json().then(function (data) {
            return { ok: res.ok, data: data };
          });
        })
        .then(function (result) {
          if (result.ok && result.data.ok) {
            showToast(result.data.message || "تمت إضافة القاعة بنجاح.", "success");
            if (modalAdd) modalAdd.classList.add("hidden");
            fetchRooms();
          } else {
            showToast(result.data.message || result.data.error || "حدث خطأ.", "error");
          }
        })
        .catch(function () {
          showToast("حدث خطأ في الاتصال.", "error");
        });
    });
  }

  // --- Modal تعديل قاعة ---
  var modalEdit = document.getElementById("rooms-modal-edit");
  var formEdit = document.getElementById("rooms-form-edit");

  function openEditModal(id) {
    state.deleteTargetId = null;
    var url = editUrlBase + "/" + id;
    fetch(url, { credentials: "same-origin" })
      .then(function (res) {
        if (!res.ok) throw new Error("Not found");
        return res.json();
      })
      .then(function (r) {
        document.getElementById("edit-room-id").value = r.id;
        document.getElementById("edit-room_name").value = r.room_name || "";
        document.getElementById("edit-capacity").value = r.capacity != null ? r.capacity : 0;
        document.getElementById("edit-notes").value = r.notes || "";
        document.getElementById("edit-is_active").checked = r.is_active;
        if (modalEdit) modalEdit.classList.remove("hidden");
      })
      .catch(function () {
        showToast("القاعة غير موجودة.", "error");
      });
  }

  if (formEdit) {
    formEdit.addEventListener("submit", function (e) {
      e.preventDefault();
      var id = document.getElementById("edit-room-id").value;
      if (!id) return;
      var fd = new FormData(formEdit);
      fd.append("csrf_token", csrfToken);
      fd.append("is_active", document.getElementById("edit-is_active").checked ? "1" : "0");
      var url = editUrlBase + "/" + id;
      fetch(url, {
        method: "POST",
        body: fd,
        credentials: "same-origin",
      })
        .then(function (res) {
          return res.json().then(function (data) {
            return { ok: res.ok, data: data };
          });
        })
        .then(function (result) {
          if (result.ok && result.data.ok) {
            showToast(result.data.message || "تم تحديث القاعة بنجاح.", "success");
            if (modalEdit) modalEdit.classList.add("hidden");
            fetchRooms();
          } else {
            showToast(result.data.message || result.data.error || "حدث خطأ.", "error");
          }
        })
        .catch(function () {
          showToast("حدث خطأ في الاتصال.", "error");
        });
    });
  }

  // --- Modal تأكيد الحذف ---
  var modalDelete = document.getElementById("rooms-modal-delete");
  var btnConfirmDelete = document.getElementById("rooms-btn-confirm-delete");
  var deleteMessage = document.getElementById("rooms-delete-message");

  function openDeleteModal(id) {
    state.deleteTargetId = id;
    if (deleteMessage) deleteMessage.textContent = "هل أنت متأكد من حذف هذه القاعة؟ لا يمكن التراجع.";
    if (modalDelete) modalDelete.classList.remove("hidden");
  }

  if (btnConfirmDelete) {
    btnConfirmDelete.addEventListener("click", function () {
      var id = state.deleteTargetId;
      if (!id) {
        if (modalDelete) modalDelete.classList.add("hidden");
        return;
      }
      var fd = new FormData();
      fd.append("csrf_token", csrfToken);
      var url = deleteUrlBase + "/" + id;
      fetch(url, {
        method: "POST",
        body: fd,
        credentials: "same-origin",
      })
        .then(function (res) {
          return res.json().then(function (data) {
            return { ok: res.ok, data: data };
          });
        })
        .then(function (result) {
          if (result.ok && result.data.ok) {
            showToast(result.data.message || "تم حذف القاعة بنجاح.", "success");
            state.deleteTargetId = null;
            if (modalDelete) modalDelete.classList.add("hidden");
            fetchRooms();
          } else {
            showToast(result.data.message || result.data.error || "فشل الحذف.", "error");
            if (modalDelete) modalDelete.classList.add("hidden");
          }
        })
        .catch(function () {
          showToast("حدث خطأ في الاتصال.", "error");
          if (modalDelete) modalDelete.classList.add("hidden");
        });
    });
  }

  // --- إغلاق Modals بالنقر على الخلفية ---
  [].forEach.call(document.querySelectorAll("[data-dismiss]"), function (el) {
    el.addEventListener("click", function () {
      var target = el.getAttribute("data-dismiss");
      if (target) {
        var m = document.getElementById(target);
        if (m) m.classList.add("hidden");
      }
    });
  });

  // --- عند إظهار قسم القاعات، جلب البيانات ---
  function onSectionShow() {
    if (sectionHalls && !sectionHalls.classList.contains("hidden")) {
      fetchRooms();
    }
  }

  var navLinks = document.querySelectorAll('.admin-nav[data-section="section-halls"]');
  if (navLinks.length) {
    navLinks[0].addEventListener("click", function () {
      setTimeout(onSectionShow, 100);
    });
  }

  // إذا كان الهاش هو section-halls عند التحميل، جلب القاعات
  if (window.location.hash === "#section-halls") {
    setTimeout(onSectionShow, 300);
  }
})();
