/* Allkit browser runtime — schema-driven, zero page reloads. */
(function () {
  'use strict';
  var root = document.querySelector('[data-calc]');
  if (!root) return;

  var configEl = document.getElementById('ce-config');
  var config = configEl ? JSON.parse(configEl.textContent) : { inputs: [] };
  var initialEl = document.getElementById('ce-initial-vm');
  var slug = root.getAttribute('data-slug');
  var category = root.getAttribute('data-category') || '';
  var currency = root.getAttribute('data-currency') || 'INR';
  var apiUrl = root.getAttribute('data-api') || ('/api/compute/' + category + '/' + slug);
  var exportBase = root.getAttribute('data-export-base') || '/api/export';
  var resultsEl = root.querySelector('[data-results]');
  var formEl = root.querySelector('.calc-inputs') || root;
  var chartInstance = null;
  var timer = null;
  var lastVM = initialEl ? JSON.parse(initialEl.textContent) : null;

  /* ------------------------------------------------------------------ */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function collectInputs() {
    var inputs = {};
    formEl.querySelectorAll('[data-input]').forEach(function (el) {
      var type = el.getAttribute('data-type');
      var id = el.getAttribute('data-input');
      if (type === 'radio') {
        if (el.checked) inputs[id] = isNaN(Number(el.value)) || el.value === '' ? el.value : Number(el.value);
      } else if (type === 'checkbox') {
        inputs[id] = el.checked;
      } else if (type === 'number') {
        inputs[id] = el.value === '' ? 0 : Number(el.value);
      } else {
        inputs[id] = el.value;
      }
    });
    return inputs;
  }

  function setInput(id, value) {
    formEl.querySelectorAll('[data-input="' + id + '"]').forEach(function (el) {
      var type = el.getAttribute('data-type');
      if (type === 'radio') el.checked = String(el.value) === String(value);
      else if (type === 'checkbox') el.checked = !!value;
      else el.value = value;
    });
    var slider = formEl.querySelector('[data-slider="' + id + '"]');
    if (slider) slider.value = value;
  }

  function syncSliderToInput(id, value) {
    var input = formEl.querySelector('[data-input="' + id + '"][data-type="number"]');
    if (input) input.value = value;
  }

  /* ------------------------------------------------------------------ */
  function render(vm) {
    if (!vm || !resultsEl) return;
    var html = '';
    if (vm.summary) {
      html += '<div class="result-summary card"><p class="result-label">' + esc(vm.summary.label) + '</p>' +
        '<p class="result-value">' + esc(vm.summary.value) + '</p>' +
        (vm.summary.sub ? '<p class="result-sub">' + esc(vm.summary.sub) + '</p>' : '') + '</div>';
    }
    if (vm.cards && vm.cards.length) {
      html += '<div class="result-cards">' + vm.cards.map(function (c) {
        return '<div class="result-card card"><span class="muted small">' + esc(c.label) + '</span>' +
          '<strong>' + esc(c.value) + '</strong>' +
          (c.sub ? '<span class="muted small">' + esc(c.sub) + '</span>' : '') + '</div>';
      }).join('') + '</div>';
    }
    if (vm.stats && vm.stats.length) {
      html += '<div class="result-stats card">' + vm.stats.map(function (s) {
        return '<div class="result-stat"><span class="muted small">' + esc(s.label) + '</span>' +
          '<strong>' + esc(s.value) + '</strong>' +
          (s.sub ? '<span class="muted small">' + esc(s.sub) + '</span>' : '') + '</div>';
      }).join('') + '</div>';
    }
    if (vm.chart) {
      html += '<div class="result-chart card"><canvas data-chart height="260"></canvas></div>';
    }
    if (vm.output) {
      html += '<div class="card result-output"><p class="result-label">' + esc(vm.output.label) + '</p>' +
        '<pre class="output-box">' + esc(vm.output.text) + '</pre>' +
        (vm.output.hint ? '<p class="muted small">' + esc(vm.output.hint) + '</p>' : '') + '</div>';
    }
    if (vm.milestones && vm.milestones.length) {
      html += '<div class="card result-milestones"><p class="result-label">🎯 Milestones</p><ul class="milestone-list">' +
        vm.milestones.map(function (m) {
          return '<li class="milestone ' + (m.reached ? 'done' : '') + '">' +
            '<div class="milestone-head"><strong>' + esc(m.label) + '</strong><span class="muted small">' + esc(m.sub || '') + '</span></div>' +
            (m.pct != null ? '<div class="bar"><span style="width: ' + esc(m.pct) + '%"></span></div>' : '') + '</li>';
        }).join('') + '</ul></div>';
    }
    if (vm.note) html += '<p class="muted small">' + esc(vm.note) + '</p>';
    resultsEl.innerHTML = html;
    if (vm.chart) drawChart(vm.chart);
    renderTables(vm);
  }

  function renderTables(vm) {
    var host = document.querySelector('[data-tables]');
    if (!host) return;
    var tables = vm.tables || {};
    var keys = Object.keys(tables);
    if (!keys.length) { host.hidden = true; return; }
    host.hidden = false;
    var toolbar = '<div class="table-toolbar"><div class="tablist" role="tablist">' +
      keys.map(function (k, i) {
        return '<button class="tab" role="tab" data-table-tab="' + esc(k) + '" aria-selected="' + (i === 0) + '">' + esc(tables[k].title || k) + '</button>';
      }).join('') + '</div><div class="table-actions">' +
      '<button class="btn btn-ghost btn-sm" data-export="csv">CSV</button>' +
      '<button class="btn btn-ghost btn-sm" data-export="xlsx">Excel</button>' +
      '<button class="btn btn-ghost btn-sm" data-print>Print</button></div></div>';
    var panels = keys.map(function (k, i) {
      var t = tables[k];
      return '<div class="table-wrap" data-table-panel="' + esc(k) + '"' + (i ? ' hidden' : '') + '>' +
        '<table class="data-table"><thead><tr>' + (t.columns || []).map(function (c) { return '<th>' + esc(c) + '</th>'; }).join('') +
        '</tr></thead><tbody>' + (t.rows || []).map(function (r) {
          return '<tr>' + r.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>';
        }).join('') + '</tbody></table></div>';
    }).join('');
    host.innerHTML = toolbar + panels;
  }

  function drawChart(chart) {
    if (typeof Chart === 'undefined') return;
    var canvas = resultsEl.querySelector('canvas[data-chart]');
    if (!canvas) return;
    if (chartInstance) { chartInstance.destroy(); chartInstance = null; }
    var colors = ['#3554f5', '#0f9d58', '#f5a623', '#d4291b', '#8b5cf6', '#0891b2'];
    var datasets = (chart.datasets || []).map(function (ds, i) {
      var color = colors[i % colors.length];
      var isLine = chart.type === 'line' || chart.type === 'line';
      return {
        label: ds.label || '',
        data: ds.data || [],
        borderColor: color,
        backgroundColor: chart.type === 'line' ? hexA(color, .12) : hexA(color, .75),
        borderWidth: 2,
        fill: !!ds.fill || chart.type === 'line',
        tension: 0.25,
        pointRadius: 0,
        borderDash: ds.dashed ? [5, 4] : undefined,
      };
    });
    chartInstance = new Chart(canvas, {
      type: chart.type === 'pie' ? 'doughnut' : chart.type,
      data: { labels: chart.labels || [], datasets: datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { display: datasets.length > 1, position: 'bottom' },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var v = ctx.parsed.y != null ? ctx.parsed.y : ctx.parsed;
                var s = ctx.dataset.label ? ctx.dataset.label + ': ' : '';
                return s + (chart.currency ? fmtMoney(v) : Number(v).toLocaleString('en-IN'));
              },
            },
          },
        },
        scales: (chart.type === 'pie' || chart.type === 'doughnut' || chart.type === 'bar' && chart.horizontal)
          ? {} : {
            y: { ticks: { callback: function (v) { return chart.currency ? fmtShort(v) : v; } }, grid: { color: 'rgba(128,128,128,.12)' } },
            x: { grid: { display: false } },
          },
      },
    });
  }

  function hexA(hex, a) {
    var h = hex.replace('#', '');
    if (h.length === 3) h = h.split('').map(function (c) { return c + c; }).join('');
    var n = parseInt(h, 16);
    return 'rgba(' + ((n >> 16) & 255) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + a + ')';
  }

  function fmtMoney(v) {
    var sym = currency === 'USD' ? '$' : '₹';
    var loc = currency === 'USD' ? 'en-US' : 'en-IN';
    return sym + Math.round(v).toLocaleString(loc);
  }
  function fmtShort(v) {
    var a = Math.abs(v), sym = currency === 'USD' ? '$' : '₹', s = v < 0 ? '-' : '';
    if (currency === 'USD') {
      if (a >= 1e9) return s + sym + (a / 1e9).toFixed(1) + 'B';
      if (a >= 1e6) return s + sym + (a / 1e6).toFixed(1) + 'M';
      if (a >= 1e3) return s + sym + (a / 1e3).toFixed(0) + 'K';
      return s + sym + a;
    }
    if (a >= 1e7) return s + sym + (a / 1e7).toFixed(1) + 'Cr';
    if (a >= 1e5) return s + sym + (a / 1e5).toFixed(1) + 'L';
    if (a >= 1e3) return s + sym + (a / 1e3).toFixed(0) + 'K';
    return s + sym + a;
  }

  /* ------------------------------------------------------------------ */
  function compute() {
    var inputs = collectInputs();
    fetch(apiUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ inputs: inputs }),
    })
      .then(function (r) { if (!r.ok) throw new Error('api'); return r.json(); })
      .then(function (data) {
        if (data && data.ok) { lastVM = data.viewModel; render(lastVM); }
        else { pageFallback(inputs); }
      })
      .catch(function () { pageFallback(inputs); });
  }

  function pageFallback(inputs) {
    if (!window.CE_pages) return;
    window.CE_pages.compute(category, slug, inputs).then(function (vm) {
      if (vm) { lastVM = vm; render(vm); }
    }).catch(function () {});
  }

  function schedule() {
    if (timer) clearTimeout(timer);
    timer = setTimeout(compute, 160);
  }

  /* ------------------------------------------------------------------ */
  function toast(msg) {
    var stack = document.querySelector('[data-toast-stack]');
    if (!stack) return;
    var el = document.createElement('div');
    el.className = 'toast';
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(function () { el.remove(); }, 2600);
  }

  function summaryText() {
    if (!lastVM) return document.title;
    var lines = [document.title];
    if (lastVM.summary) lines.push(lastVM.summary.label + ': ' + lastVM.summary.value + (lastVM.summary.sub ? ' (' + lastVM.summary.sub + ')' : ''));
    (lastVM.cards || []).forEach(function (c) { lines.push(c.label + ': ' + c.value); });
    lines.push(location.origin + location.pathname);
    return lines.join('\n');
  }

  function prefillURL() {
    var inputs = collectInputs();
    var params = new URLSearchParams();
    Object.keys(inputs).forEach(function (k) {
      if (inputs[k] !== '' && inputs[k] != null) params.set(k, inputs[k]);
    });
    return location.origin + location.pathname + '?' + params.toString();
  }

  function applyURLParams() {
    var params = new URLSearchParams(location.search);
    if (!params.toString()) return;
    var changed = false;
    params.forEach(function (value, key) {
      var el = formEl.querySelector('[data-input="' + key + '"]');
      if (el) { setInput(key, value); changed = true; }
    });
    if (changed) compute();
  }

  function exportFile(fmt) {
    fetch(exportBase + '/' + fmt + '/' + encodeURIComponent(category) + '/' + encodeURIComponent(slug), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ inputs: collectInputs() }),
    })
      .then(function (r) { return r.blob(); })
      .then(function (blob) {
        var a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = slug + '.' + (fmt === 'xlsx' ? 'xlsx' : 'csv');
        document.body.appendChild(a); a.click(); a.remove();
        toast('Downloaded ' + a.download);
      });
  }

  function shareImage() {
    var canvas = document.createElement('canvas');
    canvas.width = 1080; canvas.height = 600;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fffdf8'; ctx.fillRect(0, 0, 1080, 600);
    ctx.fillStyle = '#3554f5'; ctx.fillRect(0, 0, 1080, 8);
    ctx.fillStyle = '#111'; ctx.font = 'bold 34px Inter, Arial'; ctx.fillText('Allkit', 60, 80);
    ctx.font = '22px Inter, Arial'; ctx.fillStyle = '#3a372f';
    wrapText(ctx, document.title, 60, 130, 960, 30);
    if (lastVM && lastVM.summary) {
      ctx.fillStyle = '#3a372f'; ctx.font = '20px Inter, Arial';
      ctx.fillText(lastVM.summary.label, 60, 240);
      ctx.fillStyle = '#3554f5'; ctx.font = 'bold 64px Inter, Arial';
      ctx.fillText(lastVM.summary.value, 60, 310);
      if (lastVM.summary.sub) { ctx.fillStyle = '#3a372f'; ctx.font = '22px Inter, Arial'; ctx.fillText(lastVM.summary.sub, 60, 350); }
    }
    ctx.fillStyle = '#6b6862'; ctx.font = '18px Inter, Arial';
    ctx.fillText('allkit · ' + location.pathname, 60, 540);
    canvas.toBlob(function (blob) {
      if (navigator.share && navigator.canShare && navigator.canShare({ files: [new File([blob], 'result.png', { type: 'image/png' })] })) {
        navigator.share({ files: [new File([blob], 'result.png', { type: 'image/png' })], title: document.title }).catch(function () {});
      } else {
        var a = document.createElement('a');
        a.href = URL.createObjectURL(blob); a.download = slug + '.png';
        document.body.appendChild(a); a.click(); a.remove();
        toast('Saved image');
      }
    }, 'image/png');
  }

  function wrapText(ctx, text, x, y, maxWidth, lineHeight) {
    var words = text.split(' '), line = '';
    for (var n = 0; n < words.length; n++) {
      var test = line + words[n] + ' ';
      if (ctx.measureText(test).width > maxWidth && line) { ctx.fillText(line, x, y); line = words[n] + ' '; y += lineHeight; }
      else line = test;
    }
    ctx.fillText(line, x, y);
  }

  var SHARE = {
    whatsapp: 'https://wa.me/?text=',
    telegram: 'https://t.me/share/url?url=&text=',
    facebook: 'https://www.facebook.com/sharer/sharer.php?u=',
    linkedin: 'https://www.linkedin.com/sharing/share-offsite/?url=',
    x: 'https://twitter.com/intent/tweet?text=&url=',
  };

  function socialShare(net) {
    var url = prefillURL();
    var text = document.title + ' — ' + url;
    var target = '';
    if (net === 'email') target = 'mailto:?subject=' + encodeURIComponent(document.title) + '&body=' + encodeURIComponent(text);
    else if (net === 'whatsapp') target = SHARE.whatsapp + encodeURIComponent(text);
    else if (net === 'telegram') target = SHARE.telegram + encodeURIComponent(text);
    else target = SHARE[net] + encodeURIComponent(url);
    window.open(target, '_blank', 'noopener');
  }

  /* ------------------------------------------------------------------ */
  function bind() {
    formEl.querySelectorAll('[data-input]').forEach(function (el) {
      var evt = el.getAttribute('data-type') === 'radio' || el.getAttribute('data-type') === 'checkbox' ? 'change' : 'input';
      el.addEventListener(evt, schedule);
    });
    formEl.querySelectorAll('[data-slider]').forEach(function (slider) {
      slider.addEventListener('input', function () {
        syncSliderToInput(slider.getAttribute('data-slider'), slider.value);
        schedule();
      });
    });
    var reset = root.querySelector('[data-reset]');
    if (reset) reset.addEventListener('click', function () {
      config.inputs.forEach(function (f) { setInput(f.id, f.default != null ? f.default : ''); });
      syncSliders(); compute();
    });

    document.querySelectorAll('[data-action]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var action = btn.getAttribute('data-action');
        if (action === 'copy') {
          var t = summaryText();
          (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { toast('Summary copied'); }, function () { window.prompt('Copy summary', t); });
        } else if (action === 'prefill') {
          var u = prefillURL(); history.replaceState(null, '', u);
          (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(function () { toast('Link copied'); }, function () { window.prompt('Link', u); });
        } else if (action === 'print' || action === 'pdf') {
          window.print();
        } else if (action === 'embed') {
          var ov = document.querySelector('[data-embed-overlay]'); if (ov) ov.hidden = false;
        } else if (action === 'share-image') {
          shareImage();
        } else if (action === 'save' && window.CE_saved) {
          window.CE_saved.add({ slug: slug, title: document.title, url: location.pathname, summary: lastVM && lastVM.summary ? lastVM.summary : null });
          toast('Saved to your results');
        }
      });
    });

    document.querySelectorAll('[data-share]').forEach(function (b) {
      b.addEventListener('click', function () { socialShare(b.getAttribute('data-share')); });
    });

    // Delegated so re-rendered tables keep working.
    document.addEventListener('click', function (e) {
      var exp = e.target.closest && e.target.closest('[data-export]');
      if (exp) { exportFile(exp.getAttribute('data-export')); return; }
      var pr = e.target.closest && e.target.closest('[data-print]');
      if (pr) { window.print(); return; }
      var tab = e.target.closest && e.target.closest('[data-table-tab]');
      if (tab) {
        var key = tab.getAttribute('data-table-tab');
        document.querySelectorAll('[data-table-tab]').forEach(function (t) { t.setAttribute('aria-selected', t === tab ? 'true' : 'false'); });
        document.querySelectorAll('[data-table-panel]').forEach(function (p) { p.hidden = p.getAttribute('data-table-panel') !== key; });
      }
    });

    var overlay = document.querySelector('[data-embed-overlay]');
    if (overlay) {
      overlay.addEventListener('click', function (e) { if (e.target === overlay) overlay.hidden = true; });
      var close = overlay.querySelector('[data-close-embed]'); if (close) close.addEventListener('click', function () { overlay.hidden = true; });
      var copy = overlay.querySelector('[data-copy-embed]');
      if (copy) copy.addEventListener('click', function () {
        var ta = overlay.querySelector('.embed-code');
        ta.select(); document.execCommand && document.execCommand('copy');
        if (navigator.clipboard) navigator.clipboard.writeText(ta.value);
        toast('Embed code copied');
      });
    }

    // rating
    var rating = root.querySelector('[data-rating]');
    if (rating) {
      var stored = localStorage.getItem('ce-rating:' + slug);
      if (stored) rating.querySelectorAll('[data-rating-value]').forEach(function (b) {
        if (Number(b.getAttribute('data-rating-value')) <= Number(stored)) b.classList.add('active');
      });
      rating.querySelectorAll('[data-rating-value]').forEach(function (b) {
        b.addEventListener('click', function () {
          var v = b.getAttribute('data-rating-value');
          localStorage.setItem('ce-rating:' + slug, v);
          rating.querySelectorAll('[data-rating-value]').forEach(function (x) { x.classList.toggle('active', Number(x.getAttribute('data-rating-value')) <= Number(v)); });
          toast('Thanks for rating!');
        });
      });
    }

    // view counter (local)
    try {
      var key = 'ce-views:' + slug;
      var n = (parseInt(localStorage.getItem(key) || '0', 10) || 0) + 1;
      localStorage.setItem(key, n);
      var vc = root.querySelector('[data-view-count]'); if (vc) vc.textContent = n;
    } catch (e) {}
  }

  function syncSliders() {
    formEl.querySelectorAll('[data-slider]').forEach(function (s) {
      var id = s.getAttribute('data-slider');
      var inp = formEl.querySelector('[data-input="' + id + '"][data-type="number"]');
      if (inp) s.value = inp.value;
    });
  }

  bind();
  applyURLParams();
  if (lastVM && lastVM.chart) drawChart(lastVM.chart);
  window.CE_calc = { collectInputs: collectInputs, render: render, getVM: function () { return lastVM; }, slug: slug, currency: currency };
})();
