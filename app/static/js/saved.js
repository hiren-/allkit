/* Saved results + My Plan — stored privately in localStorage. */
(function () {
  'use strict';
  var KEY = 'ce-saved';

  function read() {
    try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; }
  }
  function write(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
    updateBadge();
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  function add(item) {
    var list = read();
    item.at = Date.now();
    list = list.filter(function (x) { return x.url !== item.url; });
    list.unshift(item);
    write(list.slice(0, 100));
  }
  function remove(url) { write(read().filter(function (x) { return x.url !== url; })); }

  function updateBadge() {
    document.querySelectorAll('[data-saved-count]').forEach(function (el) { el.textContent = read().length; });
  }

  function render() {
    var list = read();
    var savedEl = document.querySelector('[data-saved-list]');
    var emptyEl = document.querySelector('[data-saved-empty]');
    if (savedEl) {
      if (!list.length) { if (emptyEl) emptyEl.hidden = false; return; }
      if (emptyEl) emptyEl.hidden = true;
      savedEl.innerHTML = list.map(function (s) {
        return '<div class="card saved-item"><h3>' + esc(s.title) + '</h3>' +
          (s.summary ? '<p><strong>' + esc(s.summary.value) + '</strong> ' + esc(s.summary.sub || '') + '</p>' : '') +
          '<span class="muted small">' + new Date(s.at).toLocaleString() + '</span>' +
          '<div class="saved-actions"><a class="btn btn-primary btn-sm" href="' + esc(s.url) + '">Open</a>' +
          '<button class="btn btn-ghost btn-sm" data-remove="' + esc(s.url) + '">Remove</button></div></div>';
      }).join('');
      savedEl.querySelectorAll('[data-remove]').forEach(function (b) {
        b.addEventListener('click', function () { remove(b.getAttribute('data-remove')); render(); });
      });
    }

    var planEl = document.querySelector('[data-plan-summary]');
    var planEmpty = document.querySelector('[data-plan-empty]');
    if (planEl) {
      if (!list.length) { if (planEmpty) planEmpty.hidden = false; return; }
      if (planEmpty) planEmpty.hidden = true;
      var groups = {};
      list.forEach(function (s) {
        var cat = (s.url.split('/')[1] || 'other');
        (groups[cat] = groups[cat] || []).push(s);
      });
      planEl.innerHTML = Object.keys(groups).map(function (cat) {
        return '<div class="card saved-item"><h3 style="text-transform:capitalize">' + esc(cat.replace(/-/g, ' ')) + '</h3>' +
          groups[cat].map(function (s) {
            return '<div><a href="' + esc(s.url) + '">' + esc(s.title) + '</a>' +
              (s.summary ? ' — <strong>' + esc(s.summary.value) + '</strong>' : '') + '</div>';
          }).join('') + '</div>';
      }).join('');
    }
  }

  window.CE_saved = { add: add, remove: remove, list: read, clear: function () { write([]); render(); } };
  updateBadge();
  render();
})();
