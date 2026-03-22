/**
 * Admin Dashboard — Interactive charts, KPIs, Top Courses, Recent Activity
 * - Chart.js (Revenue line + Enrollments bar), lazy-loaded
 * - API cache: localStorage 5 min TTL
 * - Dark mode support for charts
 * - Loading skeletons
 */
(function () {
    "use strict";

    var CACHE_TTL_MS = 5 * 60 * 1000;
    var CACHE_PREFIX = "admin_dash_";
    var ACTIVITY_POLL_MS = 30 * 1000;
    var config = window.ADMIN_DASHBOARD_CONFIG || {};
    var kpisUrl = config.kpisUrl || "/admin/api/kpis";
    var revenueUrl = config.revenueUrl || "/admin/api/revenue";
    var enrollmentsUrl = config.enrollmentsUrl || "/admin/api/enrollments";
    var topCoursesUrl = config.topCoursesUrl || "/admin/api/top-courses";
    var recentActivityUrl = config.recentActivityUrl || "/admin/api/recent-activity";

    function isDark() {
        var root = document.documentElement;
        return root.getAttribute("data-theme") === "dark" || root.classList.contains("dark");
    }

    function cacheGet(key) {
        try {
            var raw = localStorage.getItem(CACHE_PREFIX + key);
            if (!raw) return null;
            var obj = JSON.parse(raw);
            if (obj.expiry && Date.now() > obj.expiry) {
                localStorage.removeItem(CACHE_PREFIX + key);
                return null;
            }
            return obj.data;
        } catch (e) {
            return null;
        }
    }

    function cacheSet(key, data) {
        try {
            localStorage.setItem(CACHE_PREFIX + key, JSON.stringify({
                data: data,
                expiry: Date.now() + CACHE_TTL_MS
            }));
        } catch (e) {}
    }

    function fetchCached(url, cacheKey, skipCache) {
        if (!skipCache && cacheKey) {
            var cached = cacheGet(cacheKey);
            if (cached !== null) return Promise.resolve(cached);
        }
        return fetch(url, { credentials: "same-origin" })
            .then(function (r) {
                if (!r.ok) throw new Error("HTTP " + r.status);
                return r.json();
            })
            .then(function (json) {
                if (json.ok && json.data !== undefined && cacheKey) cacheSet(cacheKey, json);
                return json;
            });
    }

    // ——— KPI Cards ———
    function showKpiSkeletons(show) {
        var container = document.getElementById("admin-kpi-cards");
        if (!container) return;
        var skeletons = container.querySelectorAll(".admin-kpi-skeleton");
        var cards = container.querySelectorAll(".admin-kpi-value");
        skeletons.forEach(function (el) { el.style.display = show ? "block" : "none"; });
        cards.forEach(function (el) { el.style.display = show ? "none" : "block"; });
    }

    function renderKpis(data) {
        var k = data.data || data;
        var labels = {
            total_trainees: "إجمالي المتدربين",
            total_trainers: "إجمالي المدربين",
            active_courses: "الدورات النشطة",
            monthly_revenue: "إيرادات الشهر (د.ك)",
            pending_payments: "دفعات معلقة"
        };
        var ids = ["total_trainees", "total_trainers", "active_courses", "monthly_revenue", "pending_payments"];
        ids.forEach(function (key) {
            var valEl = document.getElementById("admin-kpi-" + key);
            var labelEl = document.getElementById("admin-kpi-label-" + key);
            if (valEl) valEl.textContent = key === "monthly_revenue" ? (Number(k[key] || 0).toLocaleString("ar-SA")) : (k[key] ?? "—");
            if (labelEl) labelEl.textContent = labels[key] || key;
        });
        showKpiSkeletons(false);
    }

    function setKpiError(show) {
        var errEl = document.getElementById("admin-kpi-error");
        if (errEl) errEl.classList.toggle("hidden", !show);
    }

    function loadKpis(skipCache) {
        var container = document.getElementById("admin-kpi-cards");
        if (!container) return;
        setKpiError(false);
        showKpiSkeletons(true);
        fetchCached(kpisUrl, "kpis", skipCache)
            .then(function (json) {
                if (json.ok) {
                    renderKpis(json);
                    setLastUpdate();
                }
            })
            .catch(function () {
                showKpiSkeletons(false);
                setKpiError(true);
                var ids = ["total_trainees", "total_trainers", "active_courses", "monthly_revenue", "pending_payments"];
                ids.forEach(function (key) {
                    var el = document.getElementById("admin-kpi-" + key);
                    if (el) el.textContent = "—";
                });
            });
    }

    // ——— Chart.js lazy load and render ———
    var chartJsLoaded = null;
    function loadChartJs() {
        if (chartJsLoaded) return chartJsLoaded;
        chartJsLoaded = new Promise(function (resolve, reject) {
            if (window.Chart) {
                resolve(window.Chart);
                return;
            }
            var s = document.createElement("script");
            s.src = "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js";
            s.crossOrigin = "anonymous";
            s.onload = function () { resolve(window.Chart); };
            s.onerror = reject;
            document.head.appendChild(s);
        });
        return chartJsLoaded;
    }

    var revenueChart = null;
    var enrollmentsChart = null;

    function setLastUpdate() {
        var now = new Date();
        var timeStr = now.toLocaleTimeString("ar-SA", { hour: "2-digit", minute: "2-digit" });
        var el = document.getElementById("admin-stats-last-update");
        if (el) el.textContent = "آخر تحديث: " + timeStr;
    }

    function chartColors(isDarkMode) {
        return {
            primary: isDarkMode ? "rgba(99, 102, 241, 0.9)" : "rgba(15, 23, 42, 0.9)",
            primaryLight: isDarkMode ? "rgba(99, 102, 241, 0.3)" : "rgba(15, 23, 42, 0.15)",
            grid: isDarkMode ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)",
            text: isDarkMode ? "rgba(255,255,255,0.8)" : "rgba(15,23,42,0.8)",
            accent: "rgba(212, 175, 55, 0.9)"
        };
    }

    function showChartEmpty(chartId, show) {
        var wrap = document.getElementById(chartId);
        if (!wrap) return;
        var emptyEl = document.getElementById(chartId + "-empty");
        var canvasWrap = wrap.querySelector(".relative");
        if (emptyEl) emptyEl.classList.toggle("hidden", !show);
        if (canvasWrap) canvasWrap.style.display = show ? "none" : "block";
    }

    function renderRevenueChart(canvas, data) {
        if (!canvas || !window.Chart) return;
        var list = (data.data || data) || [];
        var labels = list.map(function (d) { return d.month || d; });
        var values = list.map(function (d) { return typeof d === "object" ? d.total : d; });
        if (list.length === 0) {
            showChartEmpty("admin-chart-revenue", true);
            return;
        }
        showChartEmpty("admin-chart-revenue", false);
        var dark = isDark();
        var colors = chartColors(dark);
        var ctx = canvas.getContext("2d");
        var gradient = ctx.createLinearGradient(0, 0, 0, canvas.height || 200);
        gradient.addColorStop(0, dark ? "rgba(99,102,241,0.5)" : "rgba(15,23,42,0.4)");
        gradient.addColorStop(1, dark ? "rgba(99,102,241,0.05)" : "rgba(15,23,42,0.02)");

        if (revenueChart) revenueChart.destroy();
        revenueChart = new Chart(canvas, {
            type: "line",
            data: {
                labels: labels,
                datasets: [{
                    label: "الإيرادات (د.ك)",
                    data: values,
                    borderColor: colors.primary,
                    backgroundColor: gradient,
                    fill: true,
                    tension: 0.35,
                    pointBackgroundColor: colors.primary,
                    pointBorderColor: "#fff",
                    pointBorderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                aspectRatio: 2,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { color: colors.grid },
                        ticks: { color: colors.text, maxRotation: 45 }
                    },
                    y: {
                        grid: { color: colors.grid },
                        ticks: { color: colors.text }
                    }
                }
            }
        });
    }

    function renderEnrollmentsChart(canvas, data) {
        if (!canvas || !window.Chart) return;
        var list = (data.data || data) || [];
        var labels = list.map(function (d) { return d.period || d; });
        var values = list.map(function (d) { return typeof d === "object" ? d.count : d; });
        if (list.length === 0) {
            showChartEmpty("admin-chart-enrollments", true);
            return;
        }
        showChartEmpty("admin-chart-enrollments", false);
        var dark = isDark();
        var colors = chartColors(dark);

        if (enrollmentsChart) enrollmentsChart.destroy();
        enrollmentsChart = new Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [{
                    label: "التسجيلات",
                    data: values,
                    backgroundColor: colors.primaryLight,
                    borderColor: colors.primary,
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                aspectRatio: 2,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: colors.text, maxRotation: 45 }
                    },
                    y: {
                        grid: { color: colors.grid },
                        ticks: { color: colors.text, stepSize: 1 }
                    }
                }
            }
        });
    }

    function showChartSkeleton(id, show) {
        var wrap = document.getElementById(id);
        if (!wrap) return;
        var sk = wrap.querySelector(".admin-chart-skeleton");
        var canvas = wrap.querySelector("canvas");
        if (sk) sk.style.display = show ? "block" : "none";
        if (canvas) canvas.style.display = show ? "none" : "block";
    }

    function lazyLoadRevenue() {
        var wrap = document.getElementById("admin-chart-revenue");
        if (!wrap) return;
        var canvas = wrap.querySelector("canvas");
        if (!canvas) return;
        showChartSkeleton("admin-chart-revenue", true);
        loadChartJs().then(function () {
            fetchCached(revenueUrl, "revenue", false)
                .then(function (json) {
                    showChartSkeleton("admin-chart-revenue", false);
                    if (json.ok) renderRevenueChart(canvas, json);
                })
                .catch(function () { showChartSkeleton("admin-chart-revenue", false); });
        }).catch(function () { showChartSkeleton("admin-chart-revenue", false); });
    }

    function lazyLoadEnrollments() {
        var wrap = document.getElementById("admin-chart-enrollments");
        if (!wrap) return;
        var canvas = wrap.querySelector("canvas");
        if (!canvas) return;
        showChartSkeleton("admin-chart-enrollments", true);
        loadChartJs().then(function () {
            fetchCached(enrollmentsUrl + "?group_by=month", "enrollments", false)
                .then(function (json) {
                    showChartSkeleton("admin-chart-enrollments", false);
                    if (json.ok) renderEnrollmentsChart(canvas, json);
                })
                .catch(function () { showChartSkeleton("admin-chart-enrollments", false); });
        }).catch(function () { showChartSkeleton("admin-chart-enrollments", false); });
    }

    // ——— Top Courses Table (AJAX, sort, search, pagination) ———
    var topCoursesData = [];
    var topCoursesSortKey = "enrolled_count";
    var topCoursesSortDir = "desc";
    var topCoursesPage = 1;
    var topCoursesPageSize = 10;
    var topCoursesSearch = "";

    function renderTopCoursesTable() {
        var tbody = document.getElementById("admin-top-courses-tbody");
        var skeleton = document.getElementById("admin-top-courses-skeleton");
        if (!tbody) return;

        var filtered = topCoursesData.filter(function (row) {
            if (!topCoursesSearch) return true;
            var q = topCoursesSearch.toLowerCase();
            return (row.title || "").toLowerCase().indexOf(q) >= 0;
        });
        var sorted = filtered.slice().sort(function (a, b) {
            var va = a[topCoursesSortKey];
            var vb = b[topCoursesSortKey];
            if (typeof va === "string") return topCoursesSortDir === "asc" ? (va.localeCompare(vb)) : (vb.localeCompare(va));
            return topCoursesSortDir === "asc" ? (va - vb) : (vb - va);
        });
        var start = (topCoursesPage - 1) * topCoursesPageSize;
        var pageRows = sorted.slice(start, start + topCoursesPageSize);

        if (skeleton) skeleton.style.display = "none";
        tbody.innerHTML = "";
        var emptyMsg = topCoursesSearch && filtered.length === 0 && topCoursesData.length > 0
            ? "لا توجد نتائج لبحثك. جرّب كلمات أخرى."
            : "لا توجد دورات لعرضها.";
        if (pageRows.length === 0) {
            tbody.innerHTML = "<tr><td colspan=\"4\" class=\"p-6 text-center text-slate-500 dark:text-slate-400\">" + emptyMsg + "</td></tr>";
            updatePaginationButtons(0, 0);
            updateSortIndicators();
            return;
        }
        pageRows.forEach(function (r) {
            var tr = document.createElement("tr");
            tr.className = "border-b border-slate-200 dark:border-slate-700";
            tr.innerHTML =
                "<td class=\"p-3 text-slate-900 dark:text-slate-100\">" + escapeHtml(r.title || "—") + "</td>" +
                "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (r.enrolled_count ?? "—") + "</td>" +
                "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (r.rating_avg != null ? r.rating_avg.toFixed(1) : "—") + "</td>" +
                "<td class=\"p-3 text-slate-600 dark:text-slate-400\">" + (r.progress_avg != null ? r.progress_avg + "%" : "—") + "</td>";
            tbody.appendChild(tr);
        });

        var totalPages = Math.max(1, Math.ceil(sorted.length / topCoursesPageSize));
        var paginationEl = document.getElementById("admin-top-courses-pagination");
        if (paginationEl) {
            paginationEl.textContent = "صفحة " + topCoursesPage + " من " + totalPages + " (إجمالي " + sorted.length + " دورة)";
        }
        updatePaginationButtons(totalPages, sorted.length);
        updateSortIndicators();
    }

    function updatePaginationButtons(totalPages, totalRows) {
        var prevBtn = document.getElementById("admin-top-courses-prev");
        var nextBtn = document.getElementById("admin-top-courses-next");
        if (prevBtn) {
            prevBtn.disabled = topCoursesPage <= 1 || totalRows === 0;
            prevBtn.setAttribute("aria-disabled", prevBtn.disabled);
        }
        if (nextBtn) {
            nextBtn.disabled = totalRows === 0 || topCoursesPage >= totalPages;
            nextBtn.setAttribute("aria-disabled", nextBtn.disabled);
        }
    }

    function updateSortIndicators() {
        var arrow = { asc: " ↑", desc: " ↓" };
        document.querySelectorAll(".admin-top-courses-sort").forEach(function (th) {
            var key = th.getAttribute("data-sort");
            var isActive = topCoursesSortKey === key;
            var dir = isActive ? topCoursesSortDir : "";
            th.setAttribute("aria-sort", isActive ? (dir === "asc" ? "ascending" : "descending") : "none");
            var text = th.textContent.replace(/\s*[↑↓]\s*$/, "").trim();
            th.textContent = text + (isActive ? arrow[dir] : "");
        });
    }

    function loadTopCourses() {
        var wrap = document.getElementById("admin-top-courses-wrap");
        var skeleton = document.getElementById("admin-top-courses-skeleton");
        if (!wrap) return;
        if (skeleton) skeleton.style.display = "block";
        var tbody = document.getElementById("admin-top-courses-tbody");
        if (tbody) tbody.innerHTML = "";

        fetchCached(topCoursesUrl + "?limit=50", "top_courses", false)
            .then(function (json) {
                if (skeleton) skeleton.style.display = "none";
                if (json.ok && Array.isArray(json.data)) {
                    topCoursesData = json.data;
                    topCoursesPage = 1;
                    renderTopCoursesTable();
                }
            })
            .catch(function () {
                if (skeleton) skeleton.style.display = "none";
                topCoursesData = [];
                renderTopCoursesTable();
            });
    }

    function escapeHtml(s) {
        var div = document.createElement("div");
        div.textContent = s;
        return div.innerHTML;
    }

    function setupTopCoursesSort() {
        document.querySelectorAll(".admin-top-courses-sort").forEach(function (th) {
            th.addEventListener("click", function () {
                var key = th.getAttribute("data-sort");
                if (!key) return;
                if (topCoursesSortKey === key) topCoursesSortDir = topCoursesSortDir === "asc" ? "desc" : "asc";
                else { topCoursesSortKey = key; topCoursesSortDir = "desc"; }
                renderTopCoursesTable();
            });
        });
    }

    // ——— Recent Activity (polling 30s) ———
    var activityPollTimer = null;
    function renderActivity(data) {
        var container = document.getElementById("admin-activity-feed");
        var skeleton = document.getElementById("admin-activity-skeleton");
        if (!container) return;
        if (skeleton) skeleton.style.display = "none";

        var d = data.data || data;
        var items = [];
        if (d.last_enrollment) {
            items.push({
                icon: "👤",
                text: "آخر تسجيل: " + (d.last_enrollment.trainee_name || "—") + " في " + (d.last_enrollment.course_title || "—"),
                time: d.last_enrollment.created_at
            });
        }
        if (d.last_payment) {
            items.push({
                icon: "💰",
                text: "آخر دفع: " + (d.last_payment.amount || 0) + " " + (d.last_payment.currency || "د.ك") + " — " + (d.last_payment.status || ""),
                time: d.last_payment.created_at
            });
        }
        if (d.last_course) {
            items.push({
                icon: "📚",
                text: "آخر دورة: " + (d.last_course.title || "—") + " (" + (d.last_course.trainer_name || "—") + ")",
                time: d.last_course.created_at
            });
        }
        if (items.length === 0) {
            container.innerHTML = "<p class=\"text-slate-500 dark:text-slate-400 text-sm p-3\">لا يوجد نشاط حديث</p>";
            return;
        }
        container.innerHTML = items.map(function (it) {
            return "<div class=\"flex gap-3 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 mb-2\">" +
                "<span class=\"text-lg\">" + it.icon + "</span>" +
                "<div class=\"flex-1 min-w-0\">" +
                "<p class=\"text-sm text-slate-800 dark:text-slate-200\">" + escapeHtml(it.text) + "</p>" +
                (it.time ? "<p class=\"text-xs text-slate-500 dark:text-slate-400 mt-1\">" + escapeHtml(it.time) + "</p>" : "") +
                "</div></div>";
        }).join("");
    }

    function setActivityLastUpdate() {
        var el = document.getElementById("admin-activity-last-update");
        if (el) el.textContent = "آخر تحديث: الآن";
    }

    function pollActivity() {
        var container = document.getElementById("admin-activity-feed");
        var skeleton = document.getElementById("admin-activity-skeleton");
        if (!container) return;
        fetchCached(recentActivityUrl, null, true)
            .then(function (json) {
                if (skeleton) skeleton.style.display = "none";
                if (json.ok) {
                    renderActivity(json);
                    setActivityLastUpdate();
                }
            })
            .catch(function () {
                if (skeleton) skeleton.style.display = "none";
                container.innerHTML = "<p class=\"text-slate-500 dark:text-slate-400 text-sm p-3\">تعذر تحميل النشاط</p>";
            });
    }

    function startActivityPolling() {
        pollActivity();
        if (activityPollTimer) clearInterval(activityPollTimer);
        activityPollTimer = setInterval(pollActivity, ACTIVITY_POLL_MS);
    }

    // ——— Init: run when section-stats is shown ———
    function initDashboard() {
        loadKpis(false);
        lazyLoadRevenue();
        lazyLoadEnrollments();
        loadTopCourses();
        startActivityPolling();

        var searchInput = document.getElementById("admin-top-courses-search");
        if (searchInput) {
            searchInput.addEventListener("input", function () {
                topCoursesSearch = searchInput.value.trim();
                topCoursesPage = 1;
                renderTopCoursesTable();
            });
        }
        var perPageSelect = document.getElementById("admin-top-courses-per-page");
        if (perPageSelect) {
            perPageSelect.addEventListener("change", function () {
                topCoursesPageSize = parseInt(perPageSelect.value, 10) || 5;
                topCoursesPage = 1;
                renderTopCoursesTable();
            });
        }
        document.getElementById("admin-top-courses-prev")?.addEventListener("click", function () {
            if (topCoursesPage > 1) { topCoursesPage--; renderTopCoursesTable(); }
        });
        document.getElementById("admin-top-courses-next")?.addEventListener("click", function () {
            var total = topCoursesData.filter(function (r) {
                return !topCoursesSearch || (r.title || "").toLowerCase().indexOf(topCoursesSearch.toLowerCase()) >= 0;
            }).length;
            if (topCoursesPage < Math.ceil(total / topCoursesPageSize)) { topCoursesPage++; renderTopCoursesTable(); }
        });
        setupTopCoursesSort();

        document.getElementById("admin-kpi-retry")?.addEventListener("click", function () { loadKpis(true); });

        var refreshBtn = document.getElementById("admin-stats-refresh-btn");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", function () {
                var icon = document.getElementById("admin-stats-refresh-icon");
                if (icon) icon.classList.add("animate-spin");
                refreshBtn.disabled = true;
                var chartPromise = loadChartJs().then(function () {
                    return Promise.all([
                        fetchCached(revenueUrl, null, true).then(function (j) {
                            var c = document.querySelector("#admin-chart-revenue canvas");
                            if (c && j.ok) renderRevenueChart(c, j);
                        }),
                        fetchCached(enrollmentsUrl + "?group_by=month", null, true).then(function (j) {
                            var c = document.querySelector("#admin-chart-enrollments canvas");
                            if (c && j.ok) renderEnrollmentsChart(c, j);
                        })
                    ]);
                });
                Promise.all([
                    fetchCached(kpisUrl, "kpis", true).then(function (j) { if (j.ok) { renderKpis(j); setKpiError(false); } }).catch(function () { setKpiError(true); }),
                    chartPromise,
                    fetchCached(topCoursesUrl + "?limit=50", "top_courses", true).then(function (j) {
                        if (j.ok && Array.isArray(j.data)) { topCoursesData = j.data; topCoursesPage = 1; renderTopCoursesTable(); }
                    })
                ]).then(function () {
                    setLastUpdate();
                    pollActivity();
                }).finally(function () {
                    if (icon) icon.classList.remove("animate-spin");
                    refreshBtn.disabled = false;
                });
            });
        }

        document.querySelectorAll(".admin-chart-refresh").forEach(function (btn) {
            btn.addEventListener("click", function () {
                var chart = btn.getAttribute("data-chart");
                if (chart === "revenue") {
                    var canvas = document.querySelector("#admin-chart-revenue canvas");
                    showChartSkeleton("admin-chart-revenue", true);
                    if (canvas) canvas.style.display = "none";
                    fetchCached(revenueUrl, null, true).then(function (j) {
                        showChartSkeleton("admin-chart-revenue", false);
                        if (j.ok && canvas) renderRevenueChart(canvas, j);
                    }).catch(function () { showChartSkeleton("admin-chart-revenue", false); });
                } else if (chart === "enrollments") {
                    var canvas = document.querySelector("#admin-chart-enrollments canvas");
                    showChartSkeleton("admin-chart-enrollments", true);
                    if (canvas) canvas.style.display = "none";
                    fetchCached(enrollmentsUrl + "?group_by=month", null, true).then(function (j) {
                        showChartSkeleton("admin-chart-enrollments", false);
                        if (j.ok && canvas) renderEnrollmentsChart(canvas, j);
                    }).catch(function () { showChartSkeleton("admin-chart-enrollments", false); });
                }
            });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initDashboard);
    } else {
        initDashboard();
    }

    window.addEventListener("themechange", function () {
        if (typeof window.adminDashboardRefresh === "function") window.adminDashboardRefresh();
    });

    // Expose refresh for theme switch / manual refresh
    window.adminDashboardRefresh = function () {
        loadKpis(true);
        var revenueCanvas = document.querySelector("#admin-chart-revenue canvas");
        if (revenueCanvas && revenueChart) {
            fetchCached(revenueUrl, null, true).then(function (json) {
                if (json.ok) renderRevenueChart(revenueCanvas, json);
            });
        }
        var enrollCanvas = document.querySelector("#admin-chart-enrollments canvas");
        if (enrollCanvas && enrollmentsChart) {
            fetchCached(enrollmentsUrl + "?group_by=month", null, true).then(function (json) {
                if (json.ok) renderEnrollmentsChart(enrollCanvas, json);
            });
        }
    };
})();
