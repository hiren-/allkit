/* Ctrl+K search — loads one static index and filters locally (works online and on static hosts). */
(function () {
  'use strict';
  var BASE = window.__CE_BASE__ || '/';
  var overlay = document.querySelector('[data-search-overlay]');
  var input = document.querySelector('[data-search-input]');
  var results = document.querySelector('[data-search-results]');
  if (!overlay || !input || !results) return;

  var index = null;

  function open() {
    overlay.hidden = false;
    setTimeout(function () { input.focus(); }, 20);
    if (!index) loadIndex();
  }
  function close() { overlay.hidden = true; }
  function toggle() { overlay.hidden ? open() : close(); }

  function loadIndex() {
    fetch(BASE + 'search-index.json')
      .then(function (r) { return r.json(); })
      .then(function (data) { index = data; search(input.value); })
      .catch(function () {});
  }

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  function score(item, tokens) {
    var name = item.n.toLowerCase();
    var words = name.match(/[a-z0-9]+/g) || [];
    var hay = (item.n + ' ' + item.k + ' ' + item.s + ' ' + item.c).toLowerCase();
    var total = 0;
    tokens.forEach(function (t) {
      if (words.indexOf(t) >= 0) total += 12;
      else if (words.some(function (w) { return w.indexOf(t) === 0; })) total += 8;
      else if (hay.indexOf(t) >= 0) total += 2;
    });
    return total;
  }

  function search(q) {
    q = (q || '').trim().toLowerCase();
    if (!q) { results.innerHTML = '<p class="search-hint">Type to search.</p>'; return; }
    if (!index) { results.innerHTML = '<p class="search-hint">Loading…</p>'; return; }
    var tokens = q.split(/\s+/).filter(Boolean);
    var scored = index.map(function (it) { return [score(it, tokens), it]; })
      .filter(function (p) { return p[0] > 0; })
      .sort(function (a, b) { return b[0] - a[0]; })
      .slice(0, 20)
      .map(function (p) { return p[1]; });
    if (!scored.length) { results.innerHTML = '<p class="search-hint">No matches.</p>'; return; }
    results.innerHTML = scored.map(function (r) {
      return '<a class="search-item" href="' + r.u + '"><span class="s-cat">' + esc(r.c) + '</span>' +
        '<strong>' + esc(r.n) + '</strong><span class="s-desc">' + esc(r.s) + '</span></a>';
    }).join('');
  }

  document.querySelectorAll('[data-open-search]').forEach(function (b) { b.addEventListener('click', open); });
  input.addEventListener('input', function () { search(input.value); });
  overlay.addEventListener('click', function (e) { if (e.target === overlay) close(); });
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); toggle(); }
    if (e.key === 'Escape') close();
    if (e.key === 'Enter' && !overlay.hidden) {
      var first = results.querySelector('.search-item');
      if (first) location.href = first.getAttribute('href');
    }
  });
})();
