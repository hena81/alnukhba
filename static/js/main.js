// FILE: static/js/main.js
// Sidebar open/close and overlay behavior — no external libraries

(function () {
    "use strict";

    var sidebar = document.getElementById("sidebar");
    var backdrop = document.getElementById("sidebar-backdrop");
    var openBtn = document.getElementById("sidebar-open");
    var closeBtn = document.getElementById("sidebar-close");

    function openSidebar() {
        if (!sidebar || !backdrop) return;
        sidebar.classList.remove("translate-x-full");
        backdrop.classList.remove("opacity-0", "pointer-events-none");
        backdrop.classList.add("opacity-100");
        if (openBtn) openBtn.setAttribute("aria-expanded", "true");
        document.body.style.overflow = "hidden";
        // After sidebar open transition, scroll active nav item into view (admin dashboard)
        setTimeout(function () {
            var active = sidebar && sidebar.querySelector(".admin-nav-active");
            if (active && typeof active.scrollIntoView === "function") {
                active.scrollIntoView({ block: "nearest", behavior: "smooth" });
            }
        }, 320);
    }

    function closeSidebar() {
        if (!sidebar || !backdrop) return;
        sidebar.classList.add("translate-x-full");
        backdrop.classList.remove("opacity-100");
        backdrop.classList.add("opacity-0", "pointer-events-none");
        if (openBtn) openBtn.setAttribute("aria-expanded", "false");
        document.body.style.overflow = "";
    }

    if (openBtn) openBtn.addEventListener("click", openSidebar);
    if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
    if (backdrop) backdrop.addEventListener("click", closeSidebar);

    // Close on Escape
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && sidebar && !sidebar.classList.contains("translate-x-full")) {
            closeSidebar();
        }
    });
})();
