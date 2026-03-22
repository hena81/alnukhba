// FILE: static/js/admin/trainers.js
(function () {
  "use strict";

  var config = window.ADMIN_TRAINERS_CONFIG || {};
  var apiUrl = config.apiUrl;
  var actionUrl = config.actionUrl;
  var uploadBaseUrl = (config.uploadBaseUrl || "/uploads/trainers/").replace(/\/0\/?/g, "/").replace(/\/+$/, "") + "/";
  if (!uploadBaseUrl.startsWith("/")) uploadBaseUrl = "/" + uploadBaseUrl;
  var csrfToken = config.csrfToken || "";
  var embedded = config.embedded === true;
  var ids = embedded ? { search: "trainers-search", filterStatus: "trainers-filter-status", dateFrom: "trainers-date-from", dateTo: "trainers-date-to", btnApply: "trainers-btn-apply", btnReset: "trainers-btn-reset", filterSummary: "trainers-filter-summary", bulkApprove: "trainers-bulk-approve", bulkReject: "trainers-bulk-reject", bulkDelete: "trainers-bulk-delete", selectAll: "trainers-select-all", tbody: "trainers-tbody", tableWrapper: "trainers-table-wrapper", cardsMobile: "trainers-cards-mobile", perPage: "trainers-per-page", paginationButtons: "trainers-pagination-buttons", paginationInfo: "trainers-pagination-info", modalView: "trainers-modal-view", viewContent: "trainers-view-content", modalConfirm: "trainers-modal-confirm", confirmMessage: "trainers-confirm-message", btnConfirmAction: "trainers-btn-confirm-action" } : { search: "trainer-search", filterStatus: "filter-status", dateFrom: "filter-date-from", dateTo: "filter-date-to", btnApply: "btn-apply-filters", btnReset: "btn-reset-filters", filterSummary: "filter-summary", bulkApprove: "bulk-approve", bulkReject: "bulk-reject", bulkDelete: "bulk-delete", selectAll: "select-all", tbody: "trainers-tbody", tableWrapper: "table-wrapper", cardsMobile: "cards-mobile", perPage: "per-page", paginationButtons: "pagination-buttons", paginationInfo: "pagination-info", modalView: "modal-view", viewContent: "view-content", modalConfirm: "modal-confirm", confirmMessage: "confirm-message", btnConfirmAction: "btn-confirm-action" };

  var state = { page: 1, perPage: 10, search: "", status: "", dateFrom: "", dateTo: "", sortBy: "created_at", sortOrder: "desc", total: 0, totalPages: 0, items: [], selectedIds: [], confirmAction: null, confirmIds: [] };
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

  function statusText(approved) {
    if (approved === 1) return "مقبول";
    if (approved === -1) return "مرفوض";
    return "قيد المراجعة";
  }

  function statusClass(approved) {
    if (approved === 1) return "bg-green-100 text-green-800";
    if (approved === -1) return "bg-red-100 text-red-800";
    return "bg-amber-100 text-amber-800";
  }

  function docLink(uid, path, label) {
    if (!path) return "";
    var fn = path.indexOf("/") !== -1 ? path.split("/").pop() : path;
    return "<a href=\"" + uploadBaseUrl + uid + "/" + encodeURIComponent(fn) + "\" target=\"_blank\" class=\"text-blue-600 hover:underline block text-sm\">" + label + "</a>";
  }

  var iconView = "<svg class=\"w-4 h-4 inline\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M15 12a3 3 0 11-6 0 3 3 0 016 0z\"/><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z\"/></svg>";
  var iconApprove = "<svg class=\"w-4 h-4 inline\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M5 13l4 4L19 7\"/></svg>";
  var iconReject = "<svg class=\"w-4 h-4 inline\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M6 18L18 6M6 6l12 12\"/></svg>";
  var iconDelete = "<svg class=\"w-4 h-4 inline\" fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16\"/></svg>";

  function actionBtn(cls, icon, title, id) {
    return "<button type=\"button\" class=\"" + cls + " p-1.5 rounded hover:opacity-80\" data-id=\"" + id + "\" title=\"" + title + "\">" + icon + "</button>";
  }

  function fetchTrainers() {
    var tbody = document.getElementById(ids.tbody);
    var cards = document.getElementById(ids.cardsMobile);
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
        updateFilterSummary();
        updateBulkButtons();
      })
      .catch(function () {
        var tb = document.getElementById(ids.tbody);
        if (tb) tb.innerHTML = "<tr><td colspan=\"8\" class=\"p-8 text-center text-red-600\">حدث خطأ في التحميل.</td></tr>";
      });
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function renderTable() {
    var tbody = document.getElementById(ids.tbody);
    var cards = document.getElementById(ids.cardsMobile);
    if (!tbody) return;

    if (!state.items.length) {
      tbody.innerHTML = "<tr><td colspan=\"8\" class=\"p-8 text-center text-slate-500\">لا توجد نتائج.</td></tr>";
      if (cards) cards.classList.add("hidden");
      return;
    }

    var html = state.items.map(function (t) {
      var checked = state.selectedIds.indexOf(t.id) !== -1 ? " checked" : "";
      var btns = actionBtn("btn-view bg-slate-100 text-slate-700 mr-1", iconView, "عرض", t.id) + actionBtn("btn-approve bg-green-100 text-green-800 mr-1", iconApprove, "قبول", t.id) + actionBtn("btn-reject bg-amber-100 text-amber-800 mr-1", iconReject, "رفض", t.id) + actionBtn("btn-delete bg-red-100 text-red-800", iconDelete, "حذف", t.id);
      return "<tr class=\"border-t border-slate-200 hover:bg-slate-50\"><td class=\"p-3\"><input type=\"checkbox\" class=\"row-select\" value=\"" + t.id + "\"" + checked + "></td><td class=\"p-3 text-slate-500\">" + t.id + "</td><td class=\"p-3 font-medium\">" + escapeHtml(t.name) + "</td><td class=\"p-3\" dir=\"ltr\">" + escapeHtml(t.email) + "</td><td class=\"p-3\" dir=\"ltr\">" + escapeHtml(t.phone) + "</td><td class=\"p-3\"><span class=\"px-2 py-1 rounded text-xs " + statusClass(t.approved) + "\">" + statusText(t.approved) + "</span></td><td class=\"p-3 text-slate-600\">" + (t.created_at || "—") + "</td><td class=\"p-3\"><div class=\"flex items-center gap-0.5\">" + btns + "</div></td></tr>";
    }).join("");
    tbody.innerHTML = html;

    if (cards && window.matchMedia("(max-width: 768px)").matches) {
      cards.classList.remove("hidden");
      cards.innerHTML = state.items.map(function (t) {
        var docs = docLink(t.id, t.cv_path, "CV") + docLink(t.id, t.photo_path, "صورة") + docLink(t.id, t.id_card_path, "بطاقة") + docLink(t.id, t.license_path, "رخصة") + docLink(t.id, t.certificate_path, "شهادة");
        var actsM = actionBtn("btn-view text-slate-600", iconView, "عرض", t.id) + actionBtn("btn-approve text-green-600", iconApprove, "قبول", t.id) + actionBtn("btn-reject text-amber-600", iconReject, "رفض", t.id) + actionBtn("btn-delete text-red-600", iconDelete, "حذف", t.id);
        return "<div class=\"p-4\"><p class=\"font-medium\">" + escapeHtml(t.name) + "</p><p class=\"text-sm text-slate-600\" dir=\"ltr\">" + escapeHtml(t.email) + "</p><p class=\"text-sm text-slate-600\">" + (t.created_at || "—") + " · " + statusText(t.approved) + "</p><div class=\"text-sm mt-2\">" + (docs || "—") + "</div><div class=\"mt-2 flex flex-wrap gap-1\">" + actsM + "</div></div>";
      }).join("");
      if (document.getElementById(ids.tableWrapper)) document.getElementById(ids.tableWrapper).classList.add("hidden");
    } else if (document.getElementById(ids.tableWrapper)) {
      document.getElementById(ids.tableWrapper).classList.remove("hidden");
    }

    bindRowButtons();
    bindRowCheckboxes();
  }

  function renderPagination() {
    var container = document.getElementById(ids.paginationButtons);
    var info = document.getElementById(ids.paginationInfo);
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
      btn.addEventListener("click", function () { state.page = parseInt(btn.getAttribute("data-page"), 10); fetchTrainers(); });
    });
  }

  function updateFilterSummary() {
    var el = document.getElementById(ids.filterSummary);
    if (!el) return;
    var parts = [];
    if (state.search) parts.push("بحث: \"" + state.search + "\"");
    if (state.status === "pending") parts.push("قيد المراجعة");
    if (state.status === "approved") parts.push("مقبول");
    if (state.status === "rejected") parts.push("مرفوض");
    if (state.dateFrom) parts.push("من " + state.dateFrom);
    if (state.dateTo) parts.push("إلى " + state.dateTo);
    el.textContent = parts.length ? "الفلاتر: " + parts.join(" · ") : "عرض كل النتائج.";
  }

  function getSelectedIds() {
    var list = [];
    var scope = embedded ? document.getElementById("section-trainers") : document;
    (scope || document).querySelectorAll(".row-select:checked").forEach(function (cb) { list.push(parseInt(cb.value, 10)); });
    return list;
  }

  function updateBulkButtons() {
    state.selectedIds = getSelectedIds();
    var hasSelection = state.selectedIds.length > 0;
    [ids.bulkApprove, ids.bulkReject, ids.bulkDelete].forEach(function (id) {
      var btn = document.getElementById(id);
      if (btn) { btn.classList.remove("hidden"); btn.disabled = !hasSelection; }
    });
  }

  function bindRowCheckboxes() {
    var section = embedded ? document.getElementById("section-trainers") : document;
    var scope = section || document;
    scope.querySelectorAll(".row-select").forEach(function (cb) { cb.addEventListener("change", updateBulkButtons); });
    var selectAll = document.getElementById(ids.selectAll);
    if (selectAll) {
      selectAll.checked = state.items.length > 0 && state.items.every(function (t) { return state.selectedIds.indexOf(t.id) !== -1; });
      selectAll.onclick = function () {
        var check = selectAll.checked;
        (embedded ? document.getElementById("section-trainers") : document).querySelectorAll(".row-select").forEach(function (c) { c.checked = check; });
        updateBulkButtons();
      };
    }
  }

  function openView(id) {
    var t = state.items.find(function (x) { return x.id === id; });
    if (!t) return;
    var docs = docLink(t.id, t.cv_path, "السيرة الذاتية (CV)") + docLink(t.id, t.photo_path, "صورة شخصية") + docLink(t.id, t.id_card_path, "صورة البطاقة المدنية") + docLink(t.id, t.license_path, "رخصة التدريب") + docLink(t.id, t.certificate_path, "شهادة مدرب معتمد");
    var content = document.getElementById(ids.viewContent);
    if (content) content.innerHTML = "<p><strong>الاسم:</strong> " + escapeHtml(t.name) + "</p><p><strong>البريد:</strong> <span dir=\"ltr\">" + escapeHtml(t.email) + "</span></p><p><strong>الهاتف:</strong> <span dir=\"ltr\">" + escapeHtml(t.phone) + "</span></p><p><strong>الحالة:</strong> " + statusText(t.approved) + "</p><p><strong>تاريخ التسجيل:</strong> " + (t.created_at || "—") + "</p><h3 class=\"font-bold mt-4 mb-2\">المستندات</h3><div class=\"space-y-1\">" + (docs || "<span class=\"text-slate-400\">لا توجد ملفات.</span>") + "</div>";
    var mv = document.getElementById(ids.modalView);
    if (mv) mv.classList.remove("hidden");
  }

  function openConfirm(action, idList, message) {
    state.confirmAction = action;
    state.confirmIds = idList;
    var cm = document.getElementById(ids.confirmMessage);
    if (cm) cm.textContent = message;
    var mc = document.getElementById(ids.modalConfirm);
    if (mc) mc.classList.remove("hidden");
  }

  function bindRowButtons() {
    var scope = embedded ? document.getElementById("section-trainers") : document;
    if (!scope) return;
    scope.querySelectorAll(".btn-view").forEach(function (btn) {
      btn.addEventListener("click", function () { openView(parseInt(btn.getAttribute("data-id"), 10)); });
    });
    scope.querySelectorAll(".btn-approve").forEach(function (btn) {
      btn.addEventListener("click", function () { openConfirm("approve", [parseInt(btn.getAttribute("data-id"), 10)], "هل تريد قبول هذا المدرب؟ سيتم إرسال بريد إشعار له."); });
    });
    scope.querySelectorAll(".btn-reject").forEach(function (btn) {
      btn.addEventListener("click", function () { openConfirm("reject", [parseInt(btn.getAttribute("data-id"), 10)], "هل تريد رفض هذا المدرب؟ سيتم تحديث الحالة وإرسال بريد إشعار."); });
    });
    scope.querySelectorAll(".btn-delete").forEach(function (btn) {
      btn.addEventListener("click", function () { openConfirm("delete", [parseInt(btn.getAttribute("data-id"), 10)], "هل أنت متأكد من حذف هذا المدرب؟ لا يمكن التراجع."); });
    });
  }

  function runAction(action, ids) {
    var form = new FormData();
    form.append("csrf_token", csrfToken);
    form.append("action", action);
    ids.forEach(function (id) { form.append("ids[]", id); });
    fetch(actionUrl, { method: "POST", credentials: "same-origin", body: form })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.ok) { state.selectedIds = []; state.page = 1; fetchTrainers(); alert(data.message || "تمت العملية."); }
        else alert(data.error === "csrf" ? "انتهت الجلسة. حدّث الصفحة." : (data.error || "فشلت العملية."));
      })
      .catch(function () { alert("حدث خطأ في الاتصال."); });
  }

  var btnApply = document.getElementById(ids.btnApply);
  if (btnApply) btnApply.addEventListener("click", function () {
    var searchEl = document.getElementById(ids.search);
    var statusEl = document.getElementById(ids.filterStatus);
    var fromEl = document.getElementById(ids.dateFrom);
    var toEl = document.getElementById(ids.dateTo);
    state.search = (searchEl && searchEl.value ? searchEl.value : "").trim();
    state.status = (statusEl && statusEl.value ? statusEl.value : "").trim() || "";
    state.dateFrom = (fromEl && fromEl.value ? fromEl.value : "").trim() || "";
    state.dateTo = (toEl && toEl.value ? toEl.value : "").trim() || "";
    state.page = 1;
    fetchTrainers();
  });
  var btnReset = document.getElementById(ids.btnReset);
  if (btnReset) btnReset.addEventListener("click", function () {
    var searchEl = document.getElementById(ids.search);
    var statusEl = document.getElementById(ids.filterStatus);
    var fromEl = document.getElementById(ids.dateFrom);
    var toEl = document.getElementById(ids.dateTo);
    if (searchEl) searchEl.value = "";
    if (statusEl) statusEl.value = "";
    if (fromEl) fromEl.value = "";
    if (toEl) toEl.value = "";
    state.search = state.status = state.dateFrom = state.dateTo = "";
    state.page = 1;
    fetchTrainers();
  });
  var perPageEl = document.getElementById(ids.perPage);
  if (perPageEl) perPageEl.addEventListener("change", function () {
    state.perPage = parseInt(this.value, 10);
    state.page = 1;
    fetchTrainers();
  });
  var bulkApprove = document.getElementById(ids.bulkApprove);
  if (bulkApprove) bulkApprove.addEventListener("click", function () {
    var list = getSelectedIds();
    if (list.length) openConfirm("approve", list, "هل تريد قبول " + list.length + " مدرب/مدربين؟ سيتم إرسال بريد إشعار لهم.");
  });
  var bulkReject = document.getElementById(ids.bulkReject);
  if (bulkReject) bulkReject.addEventListener("click", function () {
    var list = getSelectedIds();
    if (list.length) openConfirm("reject", list, "هل تريد رفض " + list.length + " مدرب/مدربين؟ سيتم إرسال بريد إشعار.");
  });
  var bulkDelete = document.getElementById(ids.bulkDelete);
  if (bulkDelete) bulkDelete.addEventListener("click", function () {
    var list = getSelectedIds();
    if (list.length) openConfirm("delete", list, "هل أنت متأكد من حذف " + list.length + " مدرب/مدربين؟ لا يمكن التراجع.");
  });
  var btnConfirm = document.getElementById(ids.btnConfirmAction);
  if (btnConfirm) btnConfirm.addEventListener("click", function () {
    if (state.confirmAction && state.confirmIds.length) runAction(state.confirmAction, state.confirmIds);
    state.confirmAction = null;
    state.confirmIds = [];
    var mc = document.getElementById(ids.modalConfirm);
    if (mc) mc.classList.add("hidden");
  });
  document.querySelectorAll("[data-dismiss]").forEach(function (el) {
    el.addEventListener("click", function () { var id = el.getAttribute("data-dismiss"); var m = document.getElementById(id); if (m) m.classList.add("hidden"); });
  });
  var searchInput = document.getElementById(ids.search);
  if (searchInput) searchInput.addEventListener("input", debounce(function () { state.search = (searchInput.value || "").trim(); state.page = 1; fetchTrainers(); }, 400));
  var sortScope = embedded ? document.getElementById("section-trainers") : document;
  if (sortScope) sortScope.querySelectorAll(".sort-header").forEach(function (th) {
    th.addEventListener("click", function () {
      var sort = th.getAttribute("data-sort");
      state.sortOrder = state.sortBy === sort && state.sortOrder === "asc" ? "desc" : "asc";
      state.sortBy = sort;
      state.page = 1;
      fetchTrainers();
    });
  });

  if (document.getElementById(ids.tbody)) {
    fetchTrainers();
    var navTrainers = document.querySelector('.admin-nav[data-section="section-trainers"]');
    if (navTrainers) navTrainers.addEventListener("click", function () { setTimeout(fetchTrainers, 100); });
  }
})();
