// FILE: static/js/admin/categories.js
// إدارة الفئات داخل لوحة الأدمن — جلب القائمة، إضافة، تعديل، حذف مع Toast وتحديث الجدول بدون إعادة تحميل الصفحة. دعم البحث.
(function () {
  "use strict";

  var config = window.ADMIN_CATEGORIES_CONFIG || {};
  var listUrl = config.listUrl || "";
  var addUrl = config.addUrl || "";
  var editUrlBase = config.editUrlBase || "";
  var deleteUrlBase = config.deleteUrlBase || "";
  var csrfToken = config.csrfToken || "";

  var state = { items: [], deleteTargetId: null, search: "" };
  var sectionCategories = document.getElementById("section-categories");
  var tbody = document.getElementById("categories-tbody");
  var cardsMobile = document.getElementById("categories-cards-mobile");
  var tableWrapper = document.getElementById("categories-table-wrapper");
  var searchInput = document.getElementById("categories-search");

  // --- Toast (رسائل النجاح والخطأ بدون إعادة تحميل) ---
  function showToast(message, type) {
    type = type || "success";
    var container = document.getElementById("categories-toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "categories-toast-container";
      container.setAttribute("aria-live", "polite");
      container.className = "fixed top-4 left-1/2 -translate-x-1/2 z-[100] max-w-md w-[90vw] space-y-2";
      document.body.appendChild(container);
    }
    var isError = type === "error";
    var el = document.createElement("div");
    el.className =
      "px-4 py-3 rounded-xl text-sm shadow-xl border backdrop-blur-sm animate-slide-in " +
      (isError 
        ? "bg-red-50 dark:bg-red-900/30 text-red-800 dark:text-red-300 border-red-200 dark:border-red-800" 
        : "bg-green-50 dark:bg-green-900/30 text-green-800 dark:text-green-300 border-green-200 dark:border-green-800");
    el.setAttribute("role", "alert");
    var icon = isError 
      ? "<svg class=\"w-5 h-5 inline-block ml-2\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z\"/></svg>"
      : "<svg class=\"w-5 h-5 inline-block ml-2\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M5 13l4 4L19 7\"/></svg>";
    el.innerHTML = "<span class=\"flex items-center\">" + icon + "<span>" + message + "</span></span>";
    container.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) {
        el.classList.add("animate-slide-out");
        setTimeout(function () {
          if (el.parentNode) el.parentNode.removeChild(el);
        }, 300);
      }
    }, 4000);
  }

  // --- جلب قائمة الفئات وتحديث الجدول ---
  function fetchCategories() {
    if (!tbody) return;
    tbody.innerHTML = "<tr><td colspan=\"4\" class=\"p-8 text-center text-slate-500 dark:text-slate-400\">" +
      "<div class=\"flex flex-col items-center gap-2\">" +
      "<svg class=\"animate-spin w-6 h-6 text-indigo-600\" fill=\"none\" viewBox=\"0 0 24 24\">" +
      "<circle class=\"opacity-25\" cx=\"12\" cy=\"12\" r=\"10\" stroke=\"currentColor\" stroke-width=\"4\"></circle>" +
      "<path class=\"opacity-75\" fill=\"currentColor\" d=\"M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z\"></path>" +
      "</svg>" +
      "<span>جاري التحميل...</span>" +
      "</div>" +
      "</td></tr>";
    if (cardsMobile) {
      cardsMobile.classList.add("hidden");
      cardsMobile.innerHTML = "";
    }
    var url = listUrl;
    if (state.search) url += "?search=" + encodeURIComponent(state.search);
    fetch(url, { credentials: "same-origin" })
      .then(function (res) {
        if (!res.ok) throw new Error("Network error");
        return res.json();
      })
      .then(function (data) {
        state.items = data.items || [];
        renderTable();
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"4\" class=\"p-12 text-center\">" +
          "<div class=\"flex flex-col items-center gap-3\">" +
          "<svg class=\"w-16 h-16 text-red-300 dark:text-red-900/30\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\">" +
          "<path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z\"/>" +
          "</svg>" +
          "<div class=\"text-red-600 dark:text-red-400\">" +
          "<p class=\"font-semibold text-base mb-1\">حدث خطأ في التحميل</p>" +
          "<p class=\"text-sm\">يرجى المحاولة مرة أخرى</p>" +
          "</div>" +
          "</div>" +
          "</td></tr>";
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
      tbody.innerHTML = "<tr><td colspan=\"4\" class=\"p-12 text-center\">" +
        "<div class=\"flex flex-col items-center gap-3\">" +
        "<svg class=\"w-16 h-16 text-slate-300 dark:text-slate-600\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\">" +
        "<path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z\"/>" +
        "</svg>" +
        "<div class=\"text-slate-500 dark:text-slate-400\">" +
        "<p class=\"font-semibold text-base mb-1\">لا توجد فئات</p>" +
        "<p class=\"text-sm\">ابدأ بإضافة فئة جديدة</p>" +
        "</div>" +
        "</div>" +
        "</td></tr>";
      if (cardsMobile) cardsMobile.classList.add("hidden");
      return;
    }
    var editIcon = "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z\"/></svg>";
    var deleteIcon = "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16\"/></svg>";
    var html = state.items
      .map(function (c) {
        return (
          "<tr class=\"border-t border-slate-200 dark:border-slate-700 transition-colors duration-150 hover:bg-slate-50 dark:hover:bg-slate-700/50\">" +
          "<td class=\"p-4 text-slate-500 dark:text-slate-400 font-mono text-sm\">#" + c.id + "</td>" +
          "<td class=\"p-4\">" +
          "<div class=\"flex items-center gap-2\">" +
          "<div class=\"w-8 h-8 rounded-lg bg-indigo-100 dark:bg-indigo-900/30 flex items-center justify-center flex-shrink-0\">" +
          "<svg class=\"w-4 h-4 text-indigo-600 dark:text-indigo-400\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\">" +
          "<path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z\"/>" +
          "</svg>" +
          "</div>" +
          "<span class=\"font-semibold text-slate-900 dark:text-slate-100\">" + escapeHtml(c.name) + "</span>" +
          "</div>" +
          "</td>" +
          "<td class=\"p-4 text-slate-600 dark:text-slate-400 text-sm\">" + (c.created_at || "—") + "</td>" +
          "<td class=\"p-4\">" +
          "<div class=\"flex items-center gap-2\">" +
          "<button type=\"button\" class=\"categories-btn-edit p-2 rounded-lg hover:bg-indigo-50 dark:hover:bg-indigo-900/20 text-indigo-600 dark:text-indigo-400 transition-colors\" data-id=\"" + c.id + "\" aria-label=\"تعديل " + escapeHtml(c.name) + "\" title=\"تعديل\">" + editIcon + "</button>" +
          "<button type=\"button\" class=\"categories-btn-delete p-2 rounded-lg hover:bg-red-50 dark:hover:bg-red-900/20 text-red-600 dark:text-red-400 transition-colors\" data-id=\"" + c.id + "\" aria-label=\"حذف " + escapeHtml(c.name) + "\" title=\"حذف\">" + deleteIcon + "</button>" +
          "</div>" +
          "</td></tr>"
        );
      })
      .join("");
    tbody.innerHTML = html;

    if (cardsMobile && tableWrapper) {
      if (window.matchMedia("(max-width: 768px)").matches) {
        cardsMobile.classList.remove("hidden");
        cardsMobile.innerHTML = state.items
          .map(function (c) {
            return (
              "<div class=\"p-5 bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 last:border-b-0\">" +
              "<div class=\"flex items-start gap-3 mb-3\">" +
              "<div class=\"w-10 h-10 rounded-lg bg-indigo-100 dark:bg-indigo-900/30 flex items-center justify-center flex-shrink-0\">" +
              "<svg class=\"w-5 h-5 text-indigo-600 dark:text-indigo-400\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\">" +
              "<path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z\"/>" +
              "</svg>" +
              "</div>" +
              "<div class=\"flex-1\">" +
              "<p class=\"font-semibold text-slate-900 dark:text-slate-100 mb-1\">" + escapeHtml(c.name) + "</p>" +
              "<p class=\"text-xs text-slate-500 dark:text-slate-400\">ID: #" + c.id + " · " + (c.created_at || "—") + "</p>" +
              "</div>" +
              "</div>" +
              "<div class=\"flex gap-2 mt-3\">" +
              "<button type=\"button\" class=\"categories-btn-edit flex-1 px-4 py-2 rounded-lg border border-indigo-200 dark:border-indigo-800 text-indigo-600 dark:text-indigo-400 text-sm font-semibold hover:bg-indigo-50 dark:hover:bg-indigo-900/20 transition-colors\" data-id=\"" + c.id + "\">تعديل</button>" +
              "<button type=\"button\" class=\"categories-btn-delete flex-1 px-4 py-2 rounded-lg border border-red-200 dark:border-red-800 text-red-600 dark:text-red-400 text-sm font-semibold hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors\" data-id=\"" + c.id + "\">حذف</button>" +
              "</div>" +
              "</div>"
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
    [].forEach.call(document.querySelectorAll(".categories-btn-edit"), function (btn) {
      btn.addEventListener("click", function () { openEditModal(parseInt(btn.getAttribute("data-id"), 10)); });
    });
    [].forEach.call(document.querySelectorAll(".categories-btn-delete"), function (btn) {
      btn.addEventListener("click", function () { openDeleteModal(parseInt(btn.getAttribute("data-id"), 10)); });
    });
  }

  // --- نموذج إضافة فئة ---
  var formAdd = document.getElementById("categories-form-add");
  if (formAdd) {
    formAdd.addEventListener("submit", function (e) {
      e.preventDefault();
      var nameInput = document.getElementById("category-add-name");
      var name = (nameInput && nameInput.value) ? nameInput.value.trim() : "";
      if (!name) {
        showToast("اسم الفئة مطلوب.", "error");
        return;
      }
      var fd = new FormData();
      fd.append("csrf_token", csrfToken);
      fd.append("name", name);
      fetch(addUrl, { method: "POST", body: fd, credentials: "same-origin" })
        .then(function (res) { return res.json().then(function (data) { return { ok: res.ok, data: data }; }); })
        .then(function (result) {
          if (result.ok && result.data.ok) {
            showToast(result.data.message || "تمت إضافة الفئة بنجاح.", "success");
            if (nameInput) nameInput.value = "";
            fetchCategories();
          } else {
            showToast(result.data.message || result.data.error || "حدث خطأ.", "error");
          }
        })
        .catch(function () { showToast("حدث خطأ في الاتصال.", "error"); });
    });
  }

  // --- Modal تعديل فئة ---
  var modalEdit = document.getElementById("categories-modal-edit");
  var formEdit = document.getElementById("categories-form-edit");
  function openEditModal(id) {
    state.deleteTargetId = null;
    var url = editUrlBase + "/" + id;
    fetch(url, { credentials: "same-origin" })
      .then(function (res) {
        if (!res.ok) throw new Error("Not found");
        return res.json();
      })
      .then(function (c) {
        document.getElementById("categories-edit-id").value = c.id;
        document.getElementById("categories-edit-name").value = c.name || "";
        if (modalEdit) modalEdit.classList.remove("hidden");
      })
      .catch(function () { showToast("الفئة غير موجودة.", "error"); });
  }
  if (formEdit) {
    formEdit.addEventListener("submit", function (e) {
      e.preventDefault();
      var id = document.getElementById("categories-edit-id").value;
      if (!id) return;
      var fd = new FormData(formEdit);
      fd.append("csrf_token", csrfToken);
      var url = editUrlBase + "/" + id;
      fetch(url, { method: "POST", body: fd, credentials: "same-origin" })
        .then(function (res) { return res.json().then(function (data) { return { ok: res.ok, data: data }; }); })
        .then(function (result) {
          if (result.ok && result.data.ok) {
            showToast(result.data.message || "تم تحديث الفئة بنجاح.", "success");
            if (modalEdit) modalEdit.classList.add("hidden");
            fetchCategories();
          } else {
            showToast(result.data.message || result.data.error || "حدث خطأ.", "error");
          }
        })
        .catch(function () { showToast("حدث خطأ في الاتصال.", "error"); });
    });
  }

  // --- Modal تأكيد الحذف ---
  var modalDelete = document.getElementById("categories-modal-delete");
  var btnConfirmDelete = document.getElementById("categories-btn-confirm-delete");
  function openDeleteModal(id) {
    state.deleteTargetId = id;
    if (modalDelete) modalDelete.classList.remove("hidden");
  }
  if (btnConfirmDelete) {
    btnConfirmDelete.addEventListener("click", function () {
      var id = state.deleteTargetId;
      if (!id) { if (modalDelete) modalDelete.classList.add("hidden"); return; }
      var fd = new FormData();
      fd.append("csrf_token", csrfToken);
      var url = deleteUrlBase + "/" + id;
      fetch(url, { method: "POST", body: fd, credentials: "same-origin" })
        .then(function (res) { return res.json().then(function (data) { return { ok: res.ok, data: data }; }); })
        .then(function (result) {
          if (result.ok && result.data.ok) {
            showToast(result.data.message || "تم حذف الفئة بنجاح.", "success");
            state.deleteTargetId = null;
            if (modalDelete) modalDelete.classList.add("hidden");
            fetchCategories();
          } else {
            showToast(result.data.message || result.data.error || "فشل الحذف.", "error");
            if (modalDelete) modalDelete.classList.add("hidden");
          }
        })
        .catch(function () { showToast("حدث خطأ في الاتصال.", "error"); if (modalDelete) modalDelete.classList.add("hidden"); });
    });
  }

  [].forEach.call(document.querySelectorAll("[data-dismiss]"), function (el) {
    var target = el.getAttribute("data-dismiss");
    if (target && (target === "categories-modal-edit" || target === "categories-modal-delete")) {
      el.addEventListener("click", function () {
        var m = document.getElementById(target);
        if (m) m.classList.add("hidden");
      });
    }
  });

  // --- بحث ---
  if (searchInput) {
    var searchDebounce;
    searchInput.addEventListener("input", function () {
      clearTimeout(searchDebounce);
      searchDebounce = setTimeout(function () {
        state.search = searchInput.value.trim();
        fetchCategories();
      }, 300);
    });
  }

  // --- عند إظهار قسم الفئات، جلب البيانات ---
  function onSectionShow() {
    if (sectionCategories && !sectionCategories.classList.contains("hidden")) fetchCategories();
  }
  var navLinks = document.querySelectorAll('.admin-nav[data-section="section-categories"]');
  if (navLinks.length) navLinks[0].addEventListener("click", function () { setTimeout(onSectionShow, 100); });
  if (window.location.hash === "#section-categories") setTimeout(onSectionShow, 300);
})();
