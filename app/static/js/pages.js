/* Static-hosting compute fallback: run the real Python engines in the browser via Pyodide.
   Loaded on every page but does nothing unless a live /api call is unavailable (e.g. GitHub Pages). */
(function () {
  'use strict';
  var BASE = window.__CE_BASE__ || '/';
  var state = { promise: null, compute: null };

  function loadScript(src) {
    return new Promise(function (res, rej) {
      var s = document.createElement('script');
      s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s);
    });
  }

  function ensureDirs(fs, path) {
    var parts = path.split('/'); parts.pop();
    var cur = '';
    parts.forEach(function (p) {
      if (!p) return;
      cur += '/' + p;
      try { fs.mkdir(cur); } catch (e) {}
    });
  }

  function init() {
    if (state.promise) return state.promise;
    state.promise = (async function () {
      var version = '0.26.2';
      await loadScript('https://cdn.jsdelivr.net/pyodide/v' + version + '/full/pyodide.js');
      var pyodide = await window.loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v' + version + '/full/' });
      var bundle = await fetch(BASE + 'pybundle.json').then(function (r) { return r.json(); });
      var fs = pyodide.FS;
      Object.keys(bundle).forEach(function (path) {
        var full = '/' + path;
        ensureDirs(fs, full);
        fs.writeFile(full, bundle[path], { encoding: 'utf8' });
      });
      pyodide.runPython([
        "import json, sys",
        "if '/' not in sys.path: sys.path.insert(0, '/')",
        "import ce.calculators as C",
        "import ce.toolbox as T",
        "_cs, _ce = C.load_calculators()",
        "_ts, _te = T.load_tools()",
        "_by = {}",
        "for s in _cs: _by[s['category'] + '::' + s['slug']] = s",
        "for s in _ts: _by[s['category'] + '::' + s['slug']] = s",
        "_eng = {}",
        "_eng.update(_ce)",
        "_eng.update(_te)",
        "def _compute(key, inputs_json):",
        "    s = _by[key]",
        "    fn = _eng[s['engine']]",
        "    return json.dumps(fn(json.loads(inputs_json), s))",
      ].join("\n"));
      state.compute = pyodide.globals.get('_compute');
      return pyodide;
    })();
    return state.promise;
  }

  window.CE_pages = {
    init: init,
    compute: async function (category, slug, inputs) {
      await init();
      var out = state.compute(category + '::' + slug, JSON.stringify(inputs));
      return JSON.parse(out);
    },
  };
})();
