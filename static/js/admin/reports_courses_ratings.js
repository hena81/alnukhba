// FILE: static/js/admin/reports_courses_ratings.js
(function () {
  "use strict";
  var config = window.ADMIN_COURSES_RATINGS_CONFIG || {};
  var performanceUrl = config.performanceUrl || "/admin/api/courses/performance";
  var ratingsUrl = config.ratingsUrl || "/admin/api/courses/ratings";
  var commentsUrl = config.commentsUrl || "/admin/api/comments/recent";
  var moderateUrl = config.moderateUrl || "/admin/api/comments/moderate";
  var csrfToken = config.csrfToken || "";
  var chartTopCourses = null;
  var chartRadar = null;
  var lastPerformanceData = [];
  // دعم القسم المضمّن في لوحة الأدمن (معرّفات بادئة ratings-)
  var idPrefix = document.getElementById("ratings-report-filters") ? "ratings-" : "";

  function el(id) {
    return document.getElementById(idPrefix + id) || document.getElementById(id);
  }

  function getFilterParams() {
    var p = {};
    var from = el("filter-from");
    var to = el("filter-to");
    var cat = el("filter-category");
    var trainer = el("filter-trainer");
    var status = el("filter-status");
    var minEnrolled = el("filter-min-enrolled");
    if (from && from.value) p.from = from.value;
    if (to && to.value) p.to = to.value;
    if (cat && cat.value) p.category = cat.value;
    if (trainer && trainer.value) p.trainer = trainer.value;
    if (status && status.value) p.status = status.value;
    if (minEnrolled && minEnrolled.value) p.min_enrolled = minEnrolled.value;
    return p;
  }

  function buildQueryString(params, extra) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) { if (params[k] !== "") q.set(k, params[k]); });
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
    loadPerformance();
    loadRatings();
    loadComments();
  }

  function loadPerformance() {
    var tbody = document.getElementById("courses-tbody");
    if (!tbody) return;
    tbody.innerHTML = "<tr><td colspan=\"6\" class=\"p-6 text-center text-slate-500\">جاري التحميل...</td></tr>";
    var params = getFilterParams();
    params.limit = 50;
    var url = performanceUrl + "?" + buildQueryString(params);
    fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error("API error");
        lastPerformanceData = data.data || [];
        if (lastPerformanceData.length === 0) {
          tbody.innerHTML = "<tr><td colspan=\"6\" class=\"p-6 text-center text-slate-500 dark:text-slate-400\">لا توجد دورات تطابق الفلاتر</td></tr>";
        } else {
          tbody.innerHTML = lastPerformanceData.map(function (row) {
            return "<tr class=\"border-b border-slate-200 dark:border-slate-700\">" +
              "<td class=\"p-3 text-slate-900 dark:text-slate-100\">" + escapeHtml(row.title) + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (row.enroll_count || 0) + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (row.completion_rate != null ? row.completion_rate + "%" : "—") + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (row.avg_rating != null ? row.avg_rating : "—") + "</td>" +
              "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (row.revenue != null ? Number(row.revenue).toLocaleString("ar-SA") : "—") + "</td>" +
              "<td class=\"p-3\"><button type=\"button\" class=\"btn-detail px-2 py-1 rounded-lg border border-slate-300 dark:border-slate-600 text-sm hover:bg-slate-100 dark:hover:bg-slate-700\" data-course-id=\"" + row.course_id + "\">تفصيل</button></td>" +
              "</tr>";
          }).join("");
        }
        renderBarChart(lastPerformanceData.slice(0, 10));
        document.querySelectorAll(".btn-detail").forEach(function (btn) {
          btn.addEventListener("click", function () {
            var cid = btn.getAttribute("data-course-id");
            var sel = document.getElementById("ratings-course");
            if (sel) { sel.value = cid; loadRatings(); }
            var el = document.getElementById("chart-ratings-radar");
            if (el && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "center" });
          });
        });
      })
      .catch(function () {
        tbody.innerHTML = "<tr><td colspan=\"6\" class=\"p-6 text-center text-red-500\">تعذر تحميل البيانات</td></tr>";
      });
  }

  function renderBarChart(rows) {
    var canvas = document.getElementById("chart-top-courses");
    if (!canvas || !window.Chart) return;
    var labels = rows.map(function (r) { return (r.title || "").slice(0, 20); });
    var values = rows.map(function (r) { return r.enroll_count || 0; });
    var isDark = document.documentElement.getAttribute("data-theme") === "dark" || document.documentElement.classList.contains("dark");
    var gridColor = isDark ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)";
    var textColor = isDark ? "rgba(255,255,255,0.8)" : "rgba(15,23,42,0.8)";
    var barColor = isDark ? "rgba(99,102,241,0.8)" : "rgba(15,23,42,0.7)";
    if (chartTopCourses) chartTopCourses.destroy();
    chartTopCourses = new Chart(canvas, {
      type: "bar",
      data: {
        labels: labels,
        datasets: [{ label: "المسجلون", data: values, backgroundColor: barColor, borderColor: barColor, borderWidth: 1 }]
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { color: gridColor }, ticks: { color: textColor } },
          y: { grid: { display: false }, ticks: { color: textColor } }
        }
      }
    });
  }

  function loadRatings() {
    var params = getFilterParams();
    var courseSel = document.getElementById("ratings-course");
    if (courseSel && courseSel.value) params.course_id = courseSel.value;
    var url = ratingsUrl + "?" + buildQueryString(params);
    fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error("API error");
        var d = data.data || {};
        var labels = ["التغطية", "جودة المحتوى", "فعالية المدرب", "الأنشطة العملية", "الموارد", "القيمة مقابل المبلغ"];
        var values = [
          d.coverage || 0, d.content_quality || 0, d.instructor_effectiveness || 0,
          d.activities_practical || 0, d.resources || 0, d.value_for_money || 0
        ];
        var emptyEl = document.getElementById("ratings-empty");
        var canvas = document.getElementById("chart-ratings-radar");
        if (values.every(function (v) { return v === 0; })) {
          if (emptyEl) emptyEl.classList.remove("hidden");
          if (canvas) canvas.style.display = "none";
          if (chartRadar) { chartRadar.destroy(); chartRadar = null; }
          return;
        }
        if (emptyEl) emptyEl.classList.add("hidden");
        if (canvas) canvas.style.display = "block";
        var isDark = document.documentElement.getAttribute("data-theme") === "dark" || document.documentElement.classList.contains("dark");
        var color = isDark ? "rgba(99,102,241,0.6)" : "rgba(15,23,42,0.5)";
        var borderColor = isDark ? "rgba(99,102,241,0.9)" : "rgba(15,23,42,0.9)";
        if (chartRadar) chartRadar.destroy();
        chartRadar = new Chart(canvas, {
          type: "radar",
          data: {
            labels: labels,
            datasets: [{ label: "متوسط التقييم", data: values, backgroundColor: color, borderColor: borderColor, borderWidth: 1, pointBackgroundColor: borderColor }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
              r: { min: 0, max: 5, ticks: { stepSize: 1 } }
            }
          }
        });
      })
      .catch(function () {
        var emptyEl = document.getElementById("ratings-empty");
        if (emptyEl) { emptyEl.classList.remove("hidden"); emptyEl.textContent = "تعذر تحميل التقييمات"; }
      });
  }

  function loadComments() {
    var list = document.getElementById("comments-list");
    if (!list) return;
    list.innerHTML = "<p class=\"text-slate-500 text-sm\">جاري التحميل...</p>";
    var params = getFilterParams();
    params.limit = 50;
    var url = commentsUrl + "?" + buildQueryString(params);
    fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error("API error");
        var items = data.data || [];
        if (items.length === 0) {
          list.innerHTML = "<p class=\"text-slate-500 dark:text-slate-400 text-sm\">لا توجد تعليقات</p>";
          return;
        }
        list.innerHTML = items.map(function (c) {
          var status = c.moderation_status || "pending";
          return "<div class=\"comment-item border border-slate-200 dark:border-slate-700 rounded-lg p-3\" data-comment-id=\"" + c.id + "\">" +
            "<p class=\"text-sm font-medium text-slate-800 dark:text-slate-200\">" + escapeHtml(c.user_name) + " — " + escapeHtml(c.course_title) + "</p>" +
            "<p class=\"text-sm text-slate-600 dark:text-slate-400 mt-1\">" + escapeHtml(c.comment) + "</p>" +
            "<div class=\"flex flex-wrap items-center gap-2 mt-2\">" +
            "<span class=\"text-xs text-slate-500\">" + (c.created_at || "").slice(0, 10) + " — تقييم " + (c.average || 0) + "</span>" +
            "<select class=\"comment-moderate px-2 py-1 rounded border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-slate-100 text-xs\" data-comment-id=\"" + c.id + "\" aria-label=\"حالة المراجعة\">" +
            "<option value=\"pending\"" + (status === "pending" ? " selected" : "") + ">قيد المراجعة</option>" +
            "<option value=\"approved\"" + (status === "approved" ? " selected" : "") + ">معتمد</option>" +
            "<option value=\"hidden\"" + (status === "hidden" ? " selected" : "") + ">مخفي</option>" +
            "<option value=\"flagged\"" + (status === "flagged" ? " selected" : "") + ">مُعلّم</option>" +
            "</select></div></div>";
        }).join("");
        list.querySelectorAll(".comment-moderate").forEach(function (sel) {
          sel.addEventListener("change", function () {
            var id = sel.getAttribute("data-comment-id");
            var action = sel.value;
            fetch(moderateUrl, {
              method: "POST",
              credentials: "same-origin",
              headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
              body: JSON.stringify({ comment_id: parseInt(id, 10), action: action })
            }).then(function (r) { return r.json(); }).then(function (res) {
              if (res.ok) return;
              sel.value = (sel.querySelector("option[selected]") || {}).value || "pending";
            }).catch(function () { sel.value = "pending"; });
          });
        });
      })
      .catch(function () {
        list.innerHTML = "<p class=\"text-red-500 text-sm\">تعذر تحميل التعليقات</p>";
      });
  }

  (function bindFilterChange() {
    var debounceTimer;
    function runReportDebounced() {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runReport, 350);
    }
    ["filter-category", "filter-trainer", "filter-from", "filter-to", "filter-status"].forEach(function (id) {
      var elm = el(id);
      if (elm) elm.addEventListener("change", runReport);
    });
    var minEnrolled = el("filter-min-enrolled");
    if (minEnrolled) {
      minEnrolled.addEventListener("change", runReport);
      minEnrolled.addEventListener("input", runReportDebounced);
    }
  })();
  document.getElementById("ratings-course")?.addEventListener("change", loadRatings);
  document.getElementById("btn-export-comments")?.addEventListener("click", function () {
    var exportUrl = config.commentsExportUrl || commentsUrl.replace("/recent", "/export");
    var qs = buildQueryString(getFilterParams(), { limit: 200 });
    window.open(exportUrl + "?" + qs, "_blank");
  });

  if (el("report-filters")) runReport();
})();
