/* ==========================================================================
   SPORTS STATION — UI Interactions (Vanilla JS)
   Terpisah dari live-price.js (polling GET /api/prices tetap independen)
   ========================================================================== */

(function () {
    'use strict';

    /* 1. Highlight tautan navbar aktif berdasarkan URL saat ini */
    function initActiveNavLink() {
        var currentPath = window.location.pathname.replace(/\/+$/, '') || '/';
        var links = document.querySelectorAll('.nav-link[href]');

        links.forEach(function (link) {
            var href = link.getAttribute('href');
            if (!href || href.startsWith('#')) return;

            var linkPath = new URL(href, window.location.origin).pathname.replace(/\/+$/, '') || '/';
            if (currentPath === linkPath || (linkPath !== '/' && currentPath.startsWith(linkPath + '/'))) {
                link.classList.add('active');
                link.setAttribute('aria-current', 'page');
            }
        });
    }

    /* 2. Toggle Menu Navigasi Mobile (siap untuk partials/navbar.html) */
    function initMobileNav() {
        var toggleBtn = document.querySelector('[data-nav-toggle]');
        var navMenu = document.querySelector('[data-nav-menu]');
        if (!toggleBtn || !navMenu) return;

        toggleBtn.addEventListener('click', function () {
            var isOpen = navMenu.classList.toggle('is-open');
            toggleBtn.setAttribute('aria-expanded', String(isOpen));
        });

        document.addEventListener('click', function (e) {
            if (!navMenu.classList.contains('is-open')) return;
            if (!navMenu.contains(e.target) && !toggleBtn.contains(e.target)) {
                navMenu.classList.remove('is-open');
                toggleBtn.setAttribute('aria-expanded', 'false');
            }
        });
    }

    /* 3. Penutup Flash Messages (tombol close + auto-dismiss untuk success/info) */
    function dismissAlert(alertEl) {
        if (!alertEl || alertEl.classList.contains('is-dismissing')) return;
        alertEl.classList.add('is-dismissing');
        window.setTimeout(function () {
            if (alertEl.parentNode) {
                alertEl.parentNode.removeChild(alertEl);
            }
        }, 240);
    }

    function initFlashAlerts() {
        var alerts = document.querySelectorAll('.alert');
        alerts.forEach(function (alertEl) {
            // Pasang tombol tutup otomatis jika template belum menyediakannya
            var closeBtn = alertEl.querySelector('.alert-close');
            if (!closeBtn) {
                closeBtn = document.createElement('button');
                closeBtn.type = 'button';
                closeBtn.className = 'alert-close';
                closeBtn.setAttribute('aria-label', 'Tutup notifikasi');
                closeBtn.innerHTML = '&times;';
                alertEl.appendChild(closeBtn);
            }

            closeBtn.addEventListener('click', function () {
                dismissAlert(alertEl);
            });

            // Auto-dismiss hanya untuk pesan sukses & info (error/warning tetap tampil)
            var isAutoClose = alertEl.classList.contains('alert-success') || alertEl.classList.contains('alert-info');
            if (!isAutoClose) return;

            var timerId = window.setTimeout(function () {
                dismissAlert(alertEl);
            }, 5000);

            alertEl.addEventListener('mouseenter', function () {
                window.clearTimeout(timerId);
            });
            alertEl.addEventListener('mouseleave', function () {
                timerId = window.setTimeout(function () {
                    dismissAlert(alertEl);
                }, 2500);
            });
        });
    }

    /* 4. Kontrol Modal Universal (data-modal-open="id" & data-modal-close) */
    function initModals() {
        function closeAllModals() {
            document.querySelectorAll('.modal-backdrop.is-open').forEach(function (backdrop) {
                backdrop.classList.remove('is-open');
                backdrop.setAttribute('aria-hidden', 'true');
            });
            document.body.style.overflow = '';
        }

        document.addEventListener('click', function (e) {
            var openTrigger = e.target.closest('[data-modal-open]');
            if (openTrigger) {
                var targetId = openTrigger.getAttribute('data-modal-open');
                var modal = document.getElementById(targetId);
                if (modal) {
                    e.preventDefault();
                    modal.classList.add('is-open');
                    modal.setAttribute('aria-hidden', 'false');
                    document.body.style.overflow = 'hidden';

                    // Fokus ke input/textarea pertama di dalam modal (mis. alasan batal)
                    var firstInput = modal.querySelector('textarea, input:not([type="hidden"]), select');
                    if (firstInput) firstInput.focus();
                }
                return;
            }

            if (e.target.closest('[data-modal-close]') || e.target.classList.contains('modal-backdrop')) {
                closeAllModals();
            }
        });

        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') {
                closeAllModals();
            }
        });
    }

    /* 5. Konfirmasi Aksi Destruktif & Pencegahan Double-Submit pada Form POST */
    function initFormsSafety() {
        document.addEventListener('submit', function (e) {
            var form = e.target;
            if (!form || form.tagName !== 'FORM') return;

            var confirmMsg = form.getAttribute('data-confirm');
            if (confirmMsg && !window.confirm(confirmMsg)) {
                e.preventDefault();
                return;
            }

            // Cegah klik ganda pada submit POST
            if ((form.getAttribute('method') || 'get').toLowerCase() === 'post') {
                var submitBtn = form.querySelector('button[type="submit"]:not([data-no-lock])');
                if (submitBtn) {
                    if (submitBtn.classList.contains('is-loading')) {
                        e.preventDefault();
                        return;
                    }
                    submitBtn.classList.add('is-loading');
                    submitBtn.disabled = true;
                }
            }
        });
    }

    /* 6. Sorotan Halus Saat live-price.js Memperbarui Harga Real-Time */
    function initLivePriceHighlight() {
        var targets = document.querySelectorAll('[data-live-price]');
        if (!targets.length || typeof MutationObserver === 'undefined') return;

        targets.forEach(function (el) {
            var initialized = false;
            var observer = new MutationObserver(function () {
                if (!initialized) {
                    initialized = true;
                    return;
                }
                el.classList.remove('price-updated');
                void el.offsetWidth; // trigger reflow agar animasi dapat berulang
                el.classList.add('price-updated');
            });
            observer.observe(el, { childList: true, subtree: true, characterData: true });
        });
    }

    /* Inisialisasi seluruh modul saat DOM siap */
    function boot() {
        initActiveNavLink();
        initMobileNav();
        initFlashAlerts();
        initModals();
        initFormsSafety();
        initLivePriceHighlight();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot);
    } else {
        boot();
    }
})();