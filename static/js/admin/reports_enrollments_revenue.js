// FILE: static/js/admin/reports_enrollments_revenue.js
(function () {
  "use strict";
  var config = window.ADMIN_REPORTS_CONFIG || {};
  var enrollmentsUrl = config.enrollmentsUrl || "/admin/api/reports/enrollments";
  var revenueUrl = config.revenueUrl || "/admin/api/reports/revenue";
  var exportBaseUrl = config.exportBaseUrl || "/admin/api/reports/enrollments/export";

  var currentPage = 1;
  var totalCount = 0;
  var perPage = 10;
  var revenueChart = null;

  function getFilterParams() {
    var form = document.getElementById("report-filters");
    if (!form) return {};
    var from = document.getElementById("filter-from");
    var to = document.getElementById("filter-to");
    var course = document.getElementById("filter-course");
    var trainer = document.getElementById("filter-trainer");
    var status = document.getElementById("filter-status");
    var search = document.getElementById("filter-search");
    var params = {};
    if (from && from.value) params.from = from.value;
    if (to && to.value) params.to = to.value;
    if (course && course.value) params.course = course.value;
    if (trainer && trainer.value) params.trainer = trainer.value;
    if (status && status.value) params.status = status.value;
    if (search && search.value.trim()) params.search = search.value.trim();
    return params;
  }

  function buildQueryString(params, extra) {
    var q = new URLSearchParams();
    Object.keys(params).forEach(function (k) { q.set(k, params[k]); });
    if (extra) Object.keys(extra).forEach(function (k) { q.set(k, extra[k]); });
    return q.toString();
  }

  function escapeHtml(s) {
    if (s == null) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function runReport() {
    currentPage = 1;
    loadEnrollments();
    loadRevenue();
  }

  function loadEnrollments() {
    var tbody = document.getElementById("enrollments-tbody");
    if (!tbody) return;
    tbody.innerHTML = "<tr><td colspan=\"5\" class=\"p-6 text-center text-slate-500\">جاري التحميل...</td></tr>";
    var params = getFilterParams();
    params.page = currentPage;
    params.per_page = perPage;
    var url = enrollmentsUrl + "?" + buildQueryString(params);
    fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error("API error");
        totalCount = data.total_count || 0;
        var rows = data.rows || [];
        if (rows.length === 0) {
          tbody.innerHTML = "<tr><td colspan=\"5\" class=\"p-6 text-center text-slate-500 dark:text-slate-400\">لا توجد تسجيلات تطابق الفلاتر</td></tr>";
        } else {
          tbody.innerHTML = rows.map(function (row) {
            return "<tr class=\"border-b border-slate-200 dark:border-slate-700\">" +
              "<td class=\"p-3 text-slate-900 dark:text-slate-100\">" + escapeHtml(row.user_name) + "</td>" +
              "<td class=\"p-3 text-slate-700 dark:text-slate-300\">" + escapeHtml(row.course_title) + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400 text-sm\">" + escapeHtml((row.enrolled_at || "").slice(0, 10)) + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + escapeHtml(row.payment_status) + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (row.payment_amount != null ? Number(row.payment_amount).toLocaleString("ar-SA") : "—") + "</td>" +
              "</tr>";
          }).join("");
        }
        updatePagination();
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"5\" class=\"p-6 text-center text-red-500\">تعذر تحميل البيانات</td></tr>";
        updatePagination();
      });
  }

  function updatePagination() {
    var totalPages = Math.max(1, Math.ceil(totalCount / perPage));
    var info = document.getElementById("pagination-info");
    if (info) info.textContent = "صفحة " + currentPage + " من " + totalPages + " (إجمالي " + totalCount + ")";
    var prev = document.getElementById("page-prev");
    var next = document.getElementById("page-next");
    if (prev) { prev.disabled = currentPage <= 1; prev.setAttribute("aria-disabled", prev.disabled); }
    if (next) { next.disabled = currentPage >= totalPages || totalCount === 0; next.setAttribute("aria-disabled", next.disabled); }
  }

  function loadRevenue() {
    var params = getFilterParams();
    params.group_by = (document.getElementById("revenue-group-by") && document.getElementById("revenue-group-by").value) || "month";
    var url = revenueUrl + "?" + buildQueryString(params);
    fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error("API error");
        var summary = data.summary || {};
        var totalEl = document.getElementById("kpi-total-revenue");
        var avgEl = document.getElementById("kpi-avg-payment");
        var pendingEl = document.getElementById("kpi-pending");
        if (totalEl) totalEl.textContent = (summary.total_revenue != null ? Number(summary.total_revenue).toLocaleString("ar-SA") : "—");
        if (avgEl) avgEl.textContent = (summary.avg_payment != null ? Number(summary.avg_payment).toLocaleString("ar-SA") : "—");
        if (pendingEl) pendingEl.textContent = summary.pending_count != null ? summary.pending_count : "—";
        var labels = data.labels || [];
        var values = data.values || [];
        var canvas = document.getElementById("revenue-chart");
        var emptyEl = document.getElementById("revenue-empty");
        if (emptyEl) emptyEl.classList.toggle("hidden", labels.length > 0);
        if (labels.length === 0) {
          if (revenueChart) { revenueChart.destroy(); revenueChart = null; }
          if (canvas) canvas.style.display = "none";
          return;
        }
        if (canvas) canvas.style.display = "block";
        var isDark = document.documentElement.getAttribute("data-theme") === "dark" || document.documentElement.classList.contains("dark");
        var gridColor = isDark ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)";
        var textColor = isDark ? "rgba(255,255,255,0.8)" : "rgba(15,23,42,0.8)";
        var lineColor = isDark ? "rgba(99,102,241,0.9)" : "rgba(15,23,42,0.9)";
        var ctx = canvas.getContext("2d");
        var gradient = ctx.createLinearGradient(0, 0, 0, canvas.height || 200);
        gradient.addColorStop(0, isDark ? "rgba(99,102,241,0.4)" : "rgba(15,23,42,0.3)");
        gradient.addColorStop(1, isDark ? "rgba(99,102,241,0.02)" : "rgba(15,23,42,0.02)");
        if (revenueChart) revenueChart.destroy();
        revenueChart = new Chart(canvas, {
          type: "line",
          data: {
            labels: labels,
            datasets: [{
              label: "الإيرادات (د.ك)",
              data: values,
              borderColor: lineColor,
              backgroundColor: gradient,
              fill: true,
              tension: 0.35
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { grid: { color: gridColor }, ticks: { color: textColor, maxRotation: 45 } },
              y: { grid: { color: gridColor }, ticks: { color: textColor } }
            }
          }
        });
      })
      .catch(function () {
        var totalEl = document.getElementById("kpi-total-revenue");
        var avgEl = document.getElementById("kpi-avg-payment");
        var pendingEl = document.getElementById("kpi-pending");
        if (totalEl) totalEl.textContent = "—";
        if (avgEl) avgEl.textContent = "—";
        if (pendingEl) pendingEl.textContent = "—";
        if (revenueChart) { revenueChart.destroy(); revenueChart = null; }
        var emptyEl = document.getElementById("revenue-empty");
        if (emptyEl) { emptyEl.classList.remove("hidden"); emptyEl.textContent = "تعذر تحميل الإيرادات"; }
      });
  }

  function updateExportLinks() {
    var qs = buildQueryString(getFilterParams());
    var csv = document.getElementById("export-csv");
    var xlsx = document.getElementById("export-xlsx");
    if (csv) csv.href = exportBaseUrl + "?" + qs + "&format=csv";
    if (xlsx) xlsx.href = exportBaseUrl + "?" + qs + "&format=xlsx";
  }

  document.getElementById("report-filters")?.addEventListener("submit", function (e) {
    e.preventDefault();
    runReport();
  });
  document.getElementById("page-prev")?.addEventListener("click", function () {
    if (currentPage > 1) { currentPage--; loadEnrollments(); }
  });
  document.getElementById("page-next")?.addEventListener("click", function () {
    var totalPages = Math.ceil(totalCount / perPage);
    if (currentPage < totalPages) { currentPage++; loadEnrollments(); }
  });
  document.getElementById("per-page")?.addEventListener("change", function () {
    perPage = parseInt(this.value, 10) || 10;
    currentPage = 1;
    loadEnrollments();
  });
  document.getElementById("revenue-group-by")?.addEventListener("change", function () {
    loadRevenue();
  });
  ["filter-from", "filter-to", "filter-course", "filter-trainer", "filter-status", "filter-search"].forEach(function (id) {
    document.getElementById(id)?.addEventListener("change", updateExportLinks);
    document.getElementById(id)?.addEventListener("input", updateExportLinks);
  });
  updateExportLinks();
})();
