/* PWA: service worker + install prompt. */
(function () {
  'use strict';
  var BASE = window.__CE_BASE__ || '/';
  if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register(BASE + 'sw.js').catch(function () {});
    });
  }
  var deferred = null;
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault();
    deferred = e;
    document.querySelectorAll('[data-install-app]').forEach(function (b) { b.hidden = false; });
  });
  document.querySelectorAll('[data-install-app]').forEach(function (b) {
    b.addEventListener('click', function () {
      if (deferred) { deferred.prompt(); deferred = null; }
    });
  });
})();
