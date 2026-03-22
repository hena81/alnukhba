// FILE: static/js/auth.js
// Client-side helpers for auth forms (optional validation / UX)

(function () {
    "use strict";

    // Optional: dismiss flash messages after 5s
    var alerts = document.querySelectorAll("[role='alert']");
    alerts.forEach(function (el) {
        setTimeout(function () {
            el.style.opacity = "0";
            el.style.transition = "opacity 0.3s";
            setTimeout(function () {
                el.remove();
            }, 300);
        }, 5000);
    });

    // Optional: phone input — numbers only, max 8
    var phoneInputs = document.querySelectorAll("input[name='phone']");
    phoneInputs.forEach(function (input) {
        input.addEventListener("input", function () {
            this.value = this.value.replace(/\D/g, "").slice(0, 8);
        });
    });
})();
