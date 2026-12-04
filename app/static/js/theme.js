/* Dark-mode toggle, persisted in localStorage. */
(function () {
  'use strict';
  var btn = document.querySelector('[data-toggle-theme]');
  var icon = document.querySelector('[data-theme-icon]');

  function current() { return document.documentElement.getAttribute('data-theme') || 'light'; }
  function paint() {
    if (!icon) return;
    icon.setAttribute('data-lucide', current() === 'dark' ? 'sun' : 'moon');
    if (window.CE_icons) window.CE_icons.render();
  }

  if (btn) {
    btn.addEventListener('click', function () {
      var next = current() === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      try { localStorage.setItem('ce-theme', next); } catch (e) {}
      paint();
    });
  }
  paint();
})();
