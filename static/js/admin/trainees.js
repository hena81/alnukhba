// FILE: static/js/admin/trainees.js
(function () {
  "use strict";

  var config = window.ADMIN_TRAINEES_CONFIG || {};
  var apiUrl = config.apiUrl;
  var actionUrl = config.actionUrl;
  var exportUrl = config.exportUrl;
  var profileUrl = config.profileUrl;
  var editUrlBase = config.editUrlBase || "";
  var certificateBaseUrl = config.certificateBaseUrl || "";
  var csrfToken = config.csrfToken || "";

  var state = { page: 1, perPage: 10, search: "", status: "", dateFrom: "", dateTo: "", sortBy: "created_at", sortOrder: "desc", total: 0, totalPages: 0, items: [], selectedIds: [] };
  var debounceTimer;
  function debounce(fn, ms) {
    return function () { clearTimeout(debounceTimer); var a = arguments; debounceTimer = setTimeout(function () { fn.apply(null, a); }, ms); };
  }

  function buildParams() {
    var p = { page: state.page, per_page: state.perPage, sort_by: state.sortBy, sort_order: state.sortOrder };
    if (state.search) p.search = state.search;
    if (state.status) p.status = state.status;
    if (state.dateFrom) p.date_from = state.dateFrom;
    if (state.dateTo) p.date_to = state.dateTo;
    return p;
  }

  function buildExportUrl() {
    var q = [];
    if (state.search) q.push("search=" + encodeURIComponent(state.search));
    if (state.status) q.push("status=" + encodeURIComponent(state.status));
    if (state.dateFrom) q.push("date_from=" + encodeURIComponent(state.dateFrom));
    if (state.dateTo) q.push("date_to=" + encodeURIComponent(state.dateTo));
    return exportUrl + (q.length ? "?" + q.join("&") : "");
  }

  function fetchTrainees() {
    var tbody = document.getElementById("trainees-tbody");
    var cards = document.getElementById("cards-mobile");
    if (tbody) tbody.innerHTML = "<tr><td colspan=\"8\" class=\"p-8 text-center text-slate-500\">جاري التحميل...</td></tr>";
    if (cards) { cards.classList.add("hidden"); cards.innerHTML = ""; }

    var params = buildParams();
    var query = Object.keys(params).map(function (k) { return k + "=" + encodeURIComponent(params[k]); }).join("&");
    fetch(apiUrl + "?" + query, { credentials: "same-origin" })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        state.items = data.items || [];
        state.total = data.total || 0;
        state.totalPages = data.total_pages || 0;
        renderTable();
        renderPagination();
        updateExportLink();
        updateFilterSummary();
        updateBulkButtons();
      })
      .catch(function () {
        if (tbody) tbody.innerHTML = "<tr><td colspan=\"8\" class=\"p-8 text-center text-red-600\">حدث خطأ في التحميل.</td></tr>";
      });
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function renderTable() {
    var tbody = document.getElementById("trainees-tbody");
    var cards = document.getElementById("cards-mobile");
    if (!tbody) return;

    if (!state.items.length) {
      tbody.innerHTML = "<tr><td colspan=\"8\" class=\"p-8 text-center text-slate-500\">لا توجد نتائج.</td></tr>";
      if (cards) cards.classList.add("hidden");
      return;
    }

    var html = state.items.map(function (t) {
      var checked = state.selectedIds.indexOf(t.id) !== -1 ? " checked" : "";
      var statusText = t.approved ? "مفعل" : "غير مفعل";
      var statusClass = t.approved ? "bg-green-100 text-green-800" : "bg-amber-100 text-amber-800";
      var editIcon = "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z\"/></svg>";
      var deleteIcon = "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16\"/></svg>";
      return "<tr class=\"border-t border-slate-200 hover:bg-slate-50\"><td class=\"p-3\"><input type=\"checkbox\" class=\"row-select\" value=\"" + t.id + "\"" + checked + " aria-label=\"تحديد " + escapeHtml(t.name) + "\"></td><td class=\"p-3 text-slate-500\">" + t.id + "</td><td class=\"p-3 font-medium\">" + escapeHtml(t.name) + "</td><td class=\"p-3\" dir=\"ltr\">" + escapeHtml(t.email) + "</td><td class=\"p-3\" dir=\"ltr\">" + escapeHtml(t.phone) + "</td><td class=\"p-3\"><span class=\"px-2 py-1 rounded text-xs " + statusClass + "\">" + statusText + "</span></td><td class=\"p-3 text-slate-600\">" + (t.created_at || "—") + "</td><td class=\"p-3\"><button type=\"button\" class=\"btn-edit p-1.5 rounded hover:bg-slate-200 text-slate-600 hover:text-slate-800\" data-id=\"" + t.id + "\" aria-label=\"تعديل " + escapeHtml(t.name) + "\">" + editIcon + "</button><button type=\"button\" class=\"btn-delete p-1.5 rounded hover:bg-red-100 text-red-600 hover:text-red-800\" data-id=\"" + t.id + "\" aria-label=\"حذف " + escapeHtml(t.name) + "\">" + deleteIcon + "</button></td></tr>";
    }).join("");
    tbody.innerHTML = html;

    if (cards && window.matchMedia("(max-width: 768px)").matches) {
      cards.classList.remove("hidden");
      cards.innerHTML = state.items.map(function (t) {
        var statusText = t.approved ? "مفعل" : "غير مفعل";
        var editIcon = "<svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z\"/></svg>";
        return "<div class=\"p-4\"><p class=\"font-medium\">" + escapeHtml(t.name) + "</p><p class=\"text-sm text-slate-600\" dir=\"ltr\">" + escapeHtml(t.email) + "</p><p class=\"text-sm text-slate-600\">" + (t.created_at || "—") + " · " + statusText + "</p><div class=\"mt-2 flex gap-2\"><button type=\"button\" class=\"btn-edit p-1.5 rounded hover:bg-slate-200 text-slate-600\" data-id=\"" + t.id + "\" aria-label=\"تعديل\">" + editIcon + "</button><button type=\"button\" class=\"btn-delete p-1.5 rounded hover:bg-red-100 text-red-600\" data-id=\"" + t.id + "\" aria-label=\"حذف\"><svg class=\"w-5 h-5\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16\"/></svg></button></div></div>";
      }).join("");
      if (document.getElementById("table-wrapper")) document.getElementById("table-wrapper").classList.add("hidden");
    } else if (document.getElementById("table-wrapper")) {
      document.getElementById("table-wrapper").classList.remove("hidden");
    }

    bindRowButtons();
    bindRowCheckboxes();
  }

  function renderPagination() {
    var container = document.getElementById("pagination-buttons");
    var info = document.getElementById("pagination-info");
    if (!container) return;
    var total = state.total;
    var from = total === 0 ? 0 : (state.page - 1) * state.perPage + 1;
    var to = Math.min(state.page * state.perPage, total);
    if (info) info.textContent = "عرض " + from + " إلى " + to + " من " + total;
    var html = "";
    if (state.page > 1) html += "<button type=\"button\" class=\"page-btn px-3 py-1 rounded border border-slate-300 hover:bg-slate-100\" data-page=\"" + (state.page - 1) + "\">السابق</button>";
    var start = Math.max(1, state.page - 2), end = Math.min(state.totalPages, state.page + 2);
    for (var i = start; i <= end; i++) {
      var active = i === state.page ? " bg-primary text-white border-primary" : " border-slate-300 hover:bg-slate-100";
      html += "<button type=\"button\" class=\"page-btn px-3 py-1 rounded border" + active + "\" data-page=\"" + i + "\">" + i + "</button>";
    }
    if (state.page < state.totalPages) html += "<button type=\"button\" class=\"page-btn px-3 py-1 rounded border border-slate-300 hover:bg-slate-100\" data-page=\"" + (state.page + 1) + "\">التالي</button>";
    container.innerHTML = html || "<span class=\"text-slate-500\">—</span>";
    container.querySelectorAll(".page-btn").forEach(function (btn) {
      btn.addEventListener("click", function () { state.page = parseInt(btn.getAttribute("data-page"), 10); fetchTrainees(); });
    });
  }

  function updateExportLink() {
    var a = document.getElementById("export-xlsx-link");
    if (a) { a.href = buildExportUrl(); a.setAttribute("download", "trainees.xlsx"); }
  }

  function updateFilterSummary() {
    var el = document.getElementById("filter-summary");
    if (!el) return;
    var parts = [];
    if (state.search) parts.push("بحث: \"" + state.search + "\"");
    if (state.status === "active") parts.push("المفعلون فقط");
    if (state.status === "inactive") parts.push("غير المفعلين فقط");
    if (state.dateFrom) parts.push("من " + state.dateFrom);
    if (state.dateTo) parts.push("إلى " + state.dateTo);
    el.textContent = parts.length ? "الفلاتر: " + parts.join(" · ") : "عرض كل النتائج حسب الفلتر.";
  }

  function getSelectedIds() {
    var ids = [];
    document.querySelectorAll(".row-select:checked").forEach(function (cb) { ids.push(parseInt(cb.value, 10)); });
    return ids;
  }

  function updateBulkButtons() {
    state.selectedIds = getSelectedIds();
    var hasSelection = state.selectedIds.length > 0;
    ["bulk-activate", "bulk-deactivate", "bulk-delete"].forEach(function (id) {
      var btn = document.getElementById(id);
      if (btn) { btn.classList.remove("hidden"); btn.disabled = !hasSelection; }
    });
  }

  function bindRowCheckboxes() {
    document.querySelectorAll(".row-select").forEach(function (cb) { cb.addEventListener("change", updateBulkButtons); });
    var selectAll = document.getElementById("select-all");
    if (selectAll) {
      selectAll.checked = state.items.length > 0 && state.items.every(function (t) { return state.selectedIds.indexOf(t.id) !== -1; });
      selectAll.onclick = function () {
        var check = selectAll.checked;
        document.querySelectorAll(".row-select").forEach(function (c) { c.checked = check; });
        updateBulkButtons();
      };
    }
  }

  function bindRowButtons() {
    document.querySelectorAll(".btn-edit").forEach(function (btn) {
      btn.addEventListener("click", function () { openEdit(parseInt(btn.getAttribute("data-id"), 10)); });
    });
    document.querySelectorAll(".btn-delete").forEach(function (btn) {
      btn.addEventListener("click", function () { openDeleteConfirm([parseInt(btn.getAttribute("data-id"), 10)]); });
    });
  }

  function openProfile(id) {
    var modal = document.getElementById("modal-profile");
    var content = document.getElementById("profile-content");
    if (!modal || !content) return;
    content.innerHTML = "<p class=\"text-slate-500\">جاري التحميل...</p>";
    modal.classList.remove("hidden");
    fetch(profileUrl + "/" + id, { credentials: "same-origin" })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.error) { content.innerHTML = "<p class=\"text-red-600\">لم يتم العثور على المتدرب.</p>"; return; }
        var certBase = certificateBaseUrl + data.id + "/";
        var certsHtml = (data.certificates && data.certificates.length) ? "<ul class=\"list-disc list-inside\">" + data.certificates.map(function (c) { return "<li><a href=\"" + certBase + encodeURIComponent(c.file_path) + "\" class=\"text-blue-600\" download>" + escapeHtml(c.name) + "</a></li>"; }).join("") + "</ul>" : "<p class=\"text-slate-500\">لا توجد شهادات.</p>";
        var coursesHtml = (data.courses && data.courses.length) ? "<table class=\"w-full text-sm border border-slate-200\"><thead><tr><th class=\"p-2 text-right\">الدورة</th><th class=\"p-2\">التاريخ</th><th class=\"p-2\">الحضور</th></tr></thead><tbody>" + data.courses.map(function (c) { return "<tr><td class=\"p-2\">" + escapeHtml(c.title) + "</td><td class=\"p-2\">" + (c.start_date || "—") + "</td><td class=\"p-2\">" + (c.attendance_status || "—") + "</td></tr>"; }).join("") + "</tbody></table>" : "<p class=\"text-slate-500\">لا توجد دورات مسجلة.</p>";
        content.innerHTML = "<p><strong>الاسم:</strong> " + escapeHtml(data.name) + "</p><p><strong>البريد:</strong> <span dir=\"ltr\">" + escapeHtml(data.email) + "</span></p><p><strong>الهاتف:</strong> <span dir=\"ltr\">" + escapeHtml(data.phone) + "</span></p><p><strong>تاريخ التسجيل:</strong> " + (data.created_at || "—") + "</p><p><strong>الحالة:</strong> " + (data.approved ? "مفعل" : "غير مفعل") + "</p><h3 class=\"font-bold mt-4\">الدورات المسجلة</h3>" + coursesHtml + "<h3 class=\"font-bold mt-4\">الشهادات</h3>" + certsHtml;
      })
      .catch(function () { content.innerHTML = "<p class=\"text-red-600\">حدث خطأ.</p>"; });
  }

  function openEdit(id) {
    var item = state.items.find(function (t) { return t.id === id; });
    if (!item) return;
    document.getElementById("edit-id").value = id;
    document.getElementById("edit-name").value = item.name;
    document.getElementById("edit-phone").value = item.phone;
    document.getElementById("edit-approved").checked = item.approved;
    document.getElementById("modal-edit").classList.remove("hidden");
  }

  function openDeleteConfirm(ids) {
    state.deletePendingIds = ids;
    var msg = document.getElementById("delete-message");
    if (msg) msg.textContent = ids.length === 1 ? "هل أنت متأكد من حذف هذا المتدرب؟ لا يمكن التراجع." : "هل أنت متأكد من حذف " + ids.length + " متدرب/متدربين؟ لا يمكن التراجع.";
    document.getElementById("modal-delete").classList.remove("hidden");
  }

  function runAction(action, ids) {
    var form = new FormData();
    form.append("csrf_token", csrfToken);
    form.append("action", action);
    ids.forEach(function (id) { form.append("ids[]", id); });
    fetch(actionUrl, { method: "POST", credentials: "same-origin", body: form })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.ok) { state.selectedIds = []; state.page = 1; fetchTrainees(); alert(data.message || "تمت العملية."); }
        else alert(data.error === "csrf" ? "انتهت الجلسة. حدّث الصفحة." : (data.error || "فشلت العملية."));
      })
      .catch(function () { alert("حدث خطأ في الاتصال."); });
  }

  function runEdit() {
    var id = document.getElementById("edit-id").value;
    var form = new FormData();
    form.append("csrf_token", csrfToken);
    form.append("name", document.getElementById("edit-name").value);
    form.append("phone", document.getElementById("edit-phone").value);
    form.append("approved", document.getElementById("edit-approved").checked ? "1" : "0");
    fetch(editUrlBase + "/" + id + "/edit", { method: "POST", credentials: "same-origin", body: form })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.ok) { document.getElementById("modal-edit").classList.add("hidden"); fetchTrainees(); alert(data.message || "تم الحفظ."); }
        else alert(data.error === "csrf" ? "انتهت الجلسة." : (data.error || "فشل الحفظ."));
      })
      .catch(function () { alert("حدث خطأ."); });
  }

  if (!document.getElementById("trainees-tbody")) return;

  document.getElementById("btn-apply-filters").addEventListener("click", function () {
    state.search = (document.getElementById("trainee-search").value || "").trim();
    state.status = (document.getElementById("filter-status").value || "").trim() || "";
    state.dateFrom = (document.getElementById("filter-date-from").value || "").trim() || "";
    state.dateTo = (document.getElementById("filter-date-to").value || "").trim() || "";
    state.page = 1;
    fetchTrainees();
  });
  document.getElementById("btn-reset-filters").addEventListener("click", function () {
    document.getElementById("trainee-search").value = "";
    document.getElementById("filter-status").value = "";
    document.getElementById("filter-date-from").value = "";
    document.getElementById("filter-date-to").value = "";
    state.search = state.status = state.dateFrom = state.dateTo = "";
    state.page = 1;
    fetchTrainees();
  });
  document.querySelectorAll(".sort-header").forEach(function (th) {
    th.addEventListener("click", function () {
      var sort = th.getAttribute("data-sort");
      state.sortOrder = state.sortBy === sort && state.sortOrder === "asc" ? "desc" : "asc";
      state.sortBy = sort;
      state.page = 1;
      fetchTrainees();
    });
  });
  document.getElementById("per-page").addEventListener("change", function () {
    state.perPage = parseInt(this.value, 10);
    state.page = 1;
    fetchTrainees();
  });
  document.getElementById("bulk-activate").addEventListener("click", function () { var ids = getSelectedIds(); if (ids.length) runAction("approve", ids); });
  document.getElementById("bulk-deactivate").addEventListener("click", function () { var ids = getSelectedIds(); if (ids.length) runAction("deactivate", ids); });
  document.getElementById("bulk-delete").addEventListener("click", function () { var ids = getSelectedIds(); if (ids.length) openDeleteConfirm(ids); });
  document.getElementById("btn-confirm-delete").addEventListener("click", function () {
    var ids = state.deletePendingIds;
    if (ids && ids.length) runAction("delete", ids);
    state.deletePendingIds = [];
    document.getElementById("modal-delete").classList.add("hidden");
  });
  document.getElementById("form-edit").addEventListener("submit", function (e) { e.preventDefault(); runEdit(); });
  document.querySelectorAll("[data-dismiss]").forEach(function (el) {
    el.addEventListener("click", function () { var id = el.getAttribute("data-dismiss"); var m = document.getElementById(id); if (m) m.classList.add("hidden"); });
  });
  var searchInput = document.getElementById("trainee-search");
  if (searchInput) searchInput.addEventListener("input", debounce(function () { state.search = (searchInput.value || "").trim(); state.page = 1; fetchTrainees(); }, 400));

  var hash = window.location.hash;
  if (hash === "#section-trainees") fetchTrainees();
  else {
    var sectionTrainees = document.getElementById("section-trainees");
    if (sectionTrainees && !sectionTrainees.classList.contains("hidden")) fetchTrainees();
  }

  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible" && document.getElementById("section-trainees") && !document.getElementById("section-trainees").classList.contains("hidden")) fetchTrainees();
  });
  var navLinks = document.querySelectorAll(".admin-nav[data-section=\"section-trainees\"]");
  navLinks.forEach(function (link) {
    link.addEventListener("click", function () { setTimeout(fetchTrainees, 100); });
  });
})();
