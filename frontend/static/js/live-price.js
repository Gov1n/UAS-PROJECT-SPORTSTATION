(function () {
    'use strict';

    var POLL_INTERVAL_MS = 4000;
    var API_URL = '/api/prices';
    var inFlight = false;

    function formatRupiah(amount) {
        var rounded = Math.round(Number(amount) || 0);
        return 'Rp ' + rounded.toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    }

    function buildSignature(item) {
        return [
            Math.round(Number(item.BasePrice) || 0),
            Math.round(Number(item.EffectivePrice) || 0),
            item.DiscountActive ? 1 : 0,
            Math.round(Number(item.DiscountPercent) || 0),
            item.DiscountEnd || ''
        ].join('|');
    }

    function renderPriceElement(el, item) {
        var nextSig = buildSignature(item);
        if (el.dataset.liveState === nextSig) {
            return;
        }
        el.dataset.liveState = nextSig;

        var isDetail = el.getAttribute('data-live-mode') === 'detail';
        var frag = document.createDocumentFragment();
        var pctText = String(Math.round(Number(item.DiscountPercent) || 0));

        if (item.DiscountActive) {
            var oldPrice = document.createElement('span');
            oldPrice.style.textDecoration = 'line-through';
            oldPrice.style.color = 'var(--text-muted)';
            oldPrice.style.fontSize = isDetail ? '1.1rem' : '0.85rem';
            oldPrice.style.fontWeight = '500';
            oldPrice.textContent = formatRupiah(item.BasePrice);
            frag.appendChild(oldPrice);
            frag.appendChild(document.createTextNode(' '));

            var badge = document.createElement('span');
            badge.className = 'badge';
            badge.style.background = '#fee2e2';
            badge.style.color = '#dc2626';
            if (isDetail) {
                badge.style.fontSize = '0.85rem';
                badge.textContent = 'DISKON ' + pctText + '%';
            } else {
                badge.textContent = '-' + pctText + '%';
            }
            frag.appendChild(badge);
            frag.appendChild(document.createElement('br'));
        }

        frag.appendChild(document.createTextNode(formatRupiah(item.EffectivePrice)));

        if (isDetail) {
            var note = document.createElement('span');
            note.style.fontSize = '0.85rem';
            note.style.fontWeight = '500';
            note.style.color = 'var(--text-muted)';
            note.style.marginLeft = '0.5rem';
            if (item.DiscountActive && item.DiscountEnd) {
                note.textContent = '(berlaku sampai ' + item.DiscountEnd + ')';
            } else {
                note.textContent = '(Harga Katalog)';
            }
            frag.appendChild(document.createTextNode(' '));
            frag.appendChild(note);
        }

        el.replaceChildren(frag);
    }

    function pollPrices() {
        var targets = document.querySelectorAll('[data-live-price]');
        if (!targets.length || inFlight) {
            return;
        }
        inFlight = true;

        fetch(API_URL, {
            method: 'GET',
            cache: 'no-store',
            headers: { 'Accept': 'application/json' }
        })
            .then(function (res) {
                if (!res.ok) {
                    throw new Error('HTTP ' + res.status);
                }
                return res.json();
            })
            .then(function (data) {
                if (!data || typeof data !== 'object') {
                    return;
                }
                targets.forEach(function (el) {
                    var pid = el.getAttribute('data-live-price');
                    if (pid && Object.prototype.hasOwnProperty.call(data, pid)) {
                        renderPriceElement(el, data[pid]);
                    }
                });
            })
            .catch(function () {
                // Abaikan gangguan jaringan sementara; polling berikutnya akan mencoba lagi
            })
            .finally(function () {
                inFlight = false;
            });
    }

    document.addEventListener('DOMContentLoaded', function () {
        if (!document.querySelector('[data-live-price]')) {
            return;
        }
        pollPrices();
        setInterval(function () {
            if (document.visibilityState !== 'hidden') {
                pollPrices();
            }
        }, POLL_INTERVAL_MS);
        document.addEventListener('visibilitychange', function () {
            if (document.visibilityState === 'visible') {
                pollPrices();
            }
        });
    });
})();
