// Talk to Your Things (Görev G1) -- Özel widget: "Sor" doğal dil sorgu paneli (tür: static)
// Saf DOM ve SVG ile yazılmıştır; dış kütüphane ya da derleme adımı gerektirmez.
// Kullanıcının oturumdaki JWT'sini yalnızca `X-Authorization` başlığıyla `/ai/ask` ucuna iletir;
// tüm metinler `textContent` ile yerleştirilir (DOM XSS ve zararlı cihaz adı koruması).

self.onInit = function () {
    var root = self.ctx.$container[0];
    root.innerHTML = '';
    root.style.position = 'relative';

    self._aborter = null;
    self._lastChart = null;

    var style = document.createElement('style');
    style.textContent = [
        '.ttyt-sor-wrap{position:absolute;inset:0;display:flex;flex-direction:column;gap:8px;padding:10px 12px;',
        'font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#1e293b;background:#ffffff;overflow:auto;box-sizing:border-box;}',
        '.ttyt-sor-top{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;}',
        '.ttyt-sor-brand{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;color:#0f172a;}',
        '.ttyt-sor-badge{font-size:11px;font-weight:500;padding:2px 8px;border-radius:999px;background:#e0f2fe;color:#0369a1;}',
        '.ttyt-sor-badge.err{background:#fee2e2;color:#b91c1c;}',
        '.ttyt-sor-controls{display:flex;align-items:center;gap:6px;font-size:12px;color:#475569;}',
        '.ttyt-sor-select{font-size:12px;padding:4px 8px;border:1px solid #cbd5e1;border-radius:6px;background:#f8fafc;color:#1e293b;}',
        '.ttyt-sor-chips{display:flex;gap:6px;flex-wrap:wrap;}',
        '.ttyt-sor-chip{font-size:11px;padding:3px 9px;border:1px solid #e2e8f0;border-radius:999px;background:#f8fafc;',
        'color:#334155;cursor:pointer;transition:background .15s,border-color .15s;}',
        '.ttyt-sor-chip:hover{background:#eff6ff;border-color:#93c5fd;color:#1d4ed8;}',
        '.ttyt-sor-form{display:flex;gap:8px;align-items:center;}',
        '.ttyt-sor-input{flex:1;min-width:140px;font-size:13px;padding:7px 10px;border:1px solid #cbd5e1;border-radius:6px;',
        'color:#0f172a;background:#fff;outline:none;}',
        '.ttyt-sor-input:focus{border-color:#2563eb;box-shadow:0 0 0 2px rgba(37,99,235,0.15);}',
        '.ttyt-sor-btn{font-size:13px;font-weight:600;padding:7px 16px;border:none;border-radius:6px;background:#1976d2;',
        'color:#fff;cursor:pointer;white-space:nowrap;}',
        '.ttyt-sor-btn:disabled{background:#94a3b8;cursor:not-allowed;}',
        '.ttyt-sor-body{display:grid;grid-template-columns:minmax(220px,1.15fr) minmax(200px,0.85fr);gap:10px;flex:1;min-height:150px;}',
        '@media (max-width:720px){.ttyt-sor-body{grid-template-columns:1fr;}}',
        '.ttyt-sor-left{display:flex;flex-direction:column;gap:8px;min-width:0;}',
        '.ttyt-sor-answer{padding:9px 11px;border-radius:6px;background:#f8fafc;border:1px solid #e2e8f0;',
        'font-size:13px;line-height:1.48;white-space:pre-wrap;word-break:break-word;color:#0f172a;min-height:48px;}',
        '.ttyt-sor-answer.muted{color:#64748b;}',
        '.ttyt-sor-answer.error{background:#fef2f2;border-color:#fecaca;color:#991b1b;}',
        '.ttyt-sor-tools{display:flex;flex-direction:column;gap:4px;}',
        '.ttyt-sor-tools-hdr{font-size:11px;font-weight:600;color:#475569;text-transform:uppercase;letter-spacing:.03em;}',
        '.ttyt-sor-tool-list{display:flex;flex-wrap:wrap;gap:5px;}',
        '.ttyt-sor-tool{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;padding:3px 7px;',
        'border-radius:5px;border:1px solid #cbd5e1;background:#ffffff;color:#1e293b;max-width:100%;overflow:hidden;text-overflow:ellipsis;}',
        '.ttyt-sor-tool.ok{border-color:#bbf7d0;background:#f0fdf4;color:#166534;}',
        '.ttyt-sor-tool.fail{border-color:#fecaca;background:#fef2f2;color:#991b1b;}',
        '.ttyt-sor-chart{border:1px solid #e2e8f0;border-radius:6px;background:#ffffff;position:relative;min-height:150px;overflow:hidden;}'
    ].join('');
    root.appendChild(style);

    var wrap = document.createElement('div');
    wrap.className = 'ttyt-sor-wrap';
    root.appendChild(wrap);

    // Üst satır: başlık, sağlık rozeti ve araç seti seçimi
    var top = document.createElement('div');
    top.className = 'ttyt-sor-top';
    wrap.appendChild(top);

    var brand = document.createElement('div');
    brand.className = 'ttyt-sor-brand';
    var titleSpan = document.createElement('span');
    titleSpan.textContent = 'Sor · Doğal Dil ile Kampüs Sorgusu';
    var badge = document.createElement('span');
    badge.className = 'ttyt-sor-badge';
    badge.textContent = 'Yerel AI kontrol ediliyor…';
    brand.appendChild(titleSpan);
    brand.appendChild(badge);
    top.appendChild(brand);

    var controls = document.createElement('div');
    controls.className = 'ttyt-sor-controls';
    var lblMode = document.createElement('label');
    lblMode.textContent = 'Araç seti:';
    var selMode = document.createElement('select');
    selMode.className = 'ttyt-sor-select';
    selMode.setAttribute('aria-label', 'Araç seti seçimi');
    [
        ['semantic', 'Anlamsal (semantic · 6 araç)'],
        ['thin', 'İnce REST (thin · 4 araç)']
    ].forEach(function (pair) {
        var opt = document.createElement('option');
        opt.value = pair[0];
        opt.textContent = pair[1];
        selMode.appendChild(opt);
    });
    controls.appendChild(lblMode);
    controls.appendChild(selMode);
    top.appendChild(controls);

    // Örnek soru düğmeleri
    var chips = document.createElement('div');
    chips.className = 'ttyt-sor-chips';
    [
        "Son 30 günde A Blok'ta en yüksek sıcaklık hangi cihazdaydı?",
        "Son 30 günde hangi binada en çok alarm oluştu?",
        "Son 30 günde K1 sıcaklık anomalisi alarmlarını açıkla",
        "Son 30 günde A Blok ile B Blok ortalama güç tüketimini karşılaştır"
    ].forEach(function (sample) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'ttyt-sor-chip';
        b.textContent = sample;
        b.addEventListener('click', function () {
            input.value = sample;
            self.submitQuestion();
        });
        chips.appendChild(b);
    });
    wrap.appendChild(chips);

    // Soru giriş formu
    var form = document.createElement('form');
    form.className = 'ttyt-sor-form';
    var input = document.createElement('input');
    input.type = 'text';
    input.className = 'ttyt-sor-input';
    input.maxLength = 2000;
    input.placeholder = "Örn: Dün A Blok'ta en yüksek sıcaklık hangi cihazdaydı?";
    input.setAttribute('aria-label', 'Kampüs verilerine doğal dilde soru sorun');
    var btn = document.createElement('button');
    btn.type = 'submit';
    btn.className = 'ttyt-sor-btn';
    btn.textContent = 'Sor';
    form.appendChild(input);
    form.appendChild(btn);
    form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        self.submitQuestion();
    });
    wrap.appendChild(form);

    // Gövde: sol (yanıt + çağrılan araçlar), sağ (SVG grafik)
    var body = document.createElement('div');
    body.className = 'ttyt-sor-body';
    wrap.appendChild(body);

    var left = document.createElement('div');
    left.className = 'ttyt-sor-left';
    body.appendChild(left);

    var answerBox = document.createElement('div');
    answerBox.className = 'ttyt-sor-answer muted';
    answerBox.textContent = 'Bir soru yazın ya da yukarıdaki hazır örneklerden birini seçin. Sorgular salt okunurdur ve oturum yetkinizle çalışır.';
    left.appendChild(answerBox);

    var toolsWrap = document.createElement('div');
    toolsWrap.className = 'ttyt-sor-tools';
    var toolsHdr = document.createElement('div');
    toolsHdr.className = 'ttyt-sor-tools-hdr';
    toolsHdr.textContent = 'Çağrılan araçlar';
    var toolList = document.createElement('div');
    toolList.className = 'ttyt-sor-tool-list';
    var emptyTool = document.createElement('span');
    emptyTool.className = 'ttyt-sor-tool';
    emptyTool.textContent = 'Henüz sorgu çalıştırılmadı';
    toolList.appendChild(emptyTool);
    toolsWrap.appendChild(toolsHdr);
    toolsWrap.appendChild(toolList);
    left.appendChild(toolsWrap);

    var chartHost = document.createElement('div');
    chartHost.className = 'ttyt-sor-chart';
    body.appendChild(chartHost);

    self._els = {
        badge: badge,
        selMode: selMode,
        input: input,
        btn: btn,
        answer: answerBox,
        toolList: toolList,
        chartHost: chartHost
    };

    self.drawChart(null);
    self.checkHealth();
};

self.typeParameters = function () {
    return {
        maxDatasources: 0,
        dataKeysOptional: true,
        hasDataPageLink: false
    };
};

self.onResize = function () {
    self.drawChart(self._lastChart);
};

self.onDataUpdated = function () {};

self.onDestroy = function () {
    if (self._aborter) {
        self._aborter.abort();
        self._aborter = null;
    }
};

self._readJwt = function () {
    try {
        var raw = window.localStorage.getItem('jwt_token') || window.sessionStorage.getItem('jwt_token') || '';
        raw = String(raw).trim();
        if (!raw) { return ''; }
        return /^bearer\s+/i.test(raw) ? raw : ('Bearer ' + raw);
    } catch (_e) {
        return '';
    }
};

self.checkHealth = function () {
    var badge = self._els && self._els.badge;
    if (!badge) { return; }
    fetch('/ai/health', { method: 'GET', headers: { 'Accept': 'application/json' } })
        .then(function (r) {
            var ct = (r.headers.get('content-type') || '').toLowerCase();
            if (!r.ok || ct.indexOf('application/json') === -1) {
                throw new Error('ters vekil dışı');
            }
            return r.json();
        })
        .then(function (h) {
            if (h && h.tb === 'ok') {
                badge.className = 'ttyt-sor-badge';
                badge.textContent = 'Yerel AI hazır (' + String(h.llm || 'ollama') + ')';
            } else {
                badge.className = 'ttyt-sor-badge err';
                badge.textContent = 'AI bağlı, veri servisi bekleniyor';
            }
        })
        .catch(function () {
            badge.className = 'ttyt-sor-badge err';
            if (window.location && window.location.port === '8080') {
                badge.textContent = 'Ters vekil gerekli (:80 / :8081)';
            } else {
                badge.textContent = 'AI servisine erişilemiyor';
            }
        });
};

self.submitQuestion = function () {
    var els = self._els;
    if (!els) { return; }
    var q = String(els.input.value || '').trim();
    if (!q) {
        els.input.focus();
        return;
    }
    var auth = self._readJwt();
    if (!auth) {
        els.answer.className = 'ttyt-sor-answer error';
        els.answer.textContent = 'Oturum anahtarı (JWT) bulunamadı. Lütfen yeniden giriş yapın.';
        return;
    }

    if (self._aborter) {
        self._aborter.abort();
    }
    self._aborter = typeof AbortController !== 'undefined' ? new AbortController() : null;

    els.btn.disabled = true;
    els.btn.textContent = 'Sorgulanıyor…';
    els.answer.className = 'ttyt-sor-answer muted';
    els.answer.textContent = 'Yerel dil modeli salt okunur araçlarla veriyi inceliyor…';

    var reqInit = {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Authorization': auth
        },
        body: JSON.stringify({
            question: q,
            toolset: els.selMode.value || 'semantic'
        })
    };
    if (self._aborter) {
        reqInit.signal = self._aborter.signal;
    }

    fetch('/ai/ask', reqInit)
        .then(function (resp) {
            var ct = (resp.headers.get('content-type') || '').toLowerCase();
            if (ct.indexOf('application/json') === -1) {
                if (window.location && window.location.port === '8080') {
                    throw new Error('Yapay zekâ servisi ters vekil üzerinden sunulur; lütfen http://localhost veya http://localhost:8081 adresinden açın.');
                }
                throw new Error('Beklenmeyen yanıt biçimi (HTTP ' + resp.status + ').');
            }
            return resp.json().then(function (payload) {
                if (!resp.ok) {
                    throw new Error((payload && payload.detail) ? String(payload.detail) : ('İstek başarısız (HTTP ' + resp.status + ')'));
                }
                return payload;
            });
        })
        .then(function (data) {
            els.answer.className = 'ttyt-sor-answer';
            els.answer.textContent = String((data && data.answer) || '');
            self.renderTools((data && data.tool_calls) || []);
            self._lastChart = (data && data.chart) || null;
            self.drawChart(self._lastChart);
        })
        .catch(function (err) {
            if (err && err.name === 'AbortError') { return; }
            els.answer.className = 'ttyt-sor-answer error';
            els.answer.textContent = 'Hata: ' + String((err && err.message) || err || 'Sorgu başarısız');
        })
        .finally(function () {
            els.btn.disabled = false;
            els.btn.textContent = 'Sor';
        });
};

self.renderTools = function (calls) {
    var list = self._els && self._els.toolList;
    if (!list) { return; }
    list.innerHTML = '';
    if (!calls || !calls.length) {
        var none = document.createElement('span');
        none.className = 'ttyt-sor-tool';
        none.textContent = 'Araç çağrılmadı (doğrudan yanıt)';
        list.appendChild(none);
        return;
    }
    calls.forEach(function (c, idx) {
        var chip = document.createElement('span');
        var ok = c && c.ok !== false;
        chip.className = 'ttyt-sor-tool ' + (ok ? 'ok' : 'fail');
        var argsText = '';
        try {
            var keys = Object.keys((c && c.arguments) || {});
            argsText = keys.map(function (k) {
                var v = c.arguments[k];
                return k + '=' + (typeof v === 'string' ? v : JSON.stringify(v));
            }).join(', ');
        } catch (_e) {
            argsText = '';
        }
        var label = (idx + 1) + '. ' + (ok ? '✓ ' : '✗ ') + String((c && c.name) || '?');
        if (argsText) { label += '(' + argsText + ')'; }
        if (!ok && c && c.error) { label += ' — ' + String(c.error); }
        chip.textContent = label;
        chip.title = label;
        list.appendChild(chip);
    });
};

self.drawChart = function (chart) {
    var host = self._els && self._els.chartHost;
    if (!host) { return; }
    host.innerHTML = '';
    var w = host.clientWidth || 320;
    var h = host.clientHeight || 170;
    var NS = 'http://www.w3.org/2000/svg';

    function el(name, attrs, parent) {
        var node = document.createElementNS(NS, name);
        Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
        if (parent) { parent.appendChild(node); }
        return node;
    }
    function num(v) {
        var x = parseFloat(v);
        return isFinite(x) ? x : null;
    }
    function clip(s, n) {
        var t = String(s == null ? '' : s);
        return t.length <= n ? t : (t.slice(0, n - 1) + '…');
    }

    var svg = el('svg', { width: w, height: h }, host);

    if (!chart || (!chart.items && !chart.series)) {
        var empty = el('text', { x: w / 2, y: h / 2, 'text-anchor': 'middle', fill: '#94a3b8', 'font-size': 12 }, svg);
        empty.textContent = 'Sorgu grafik ürettiğinde burada görünür';
        return;
    }

    var unit = chart.unit ? (' ' + String(chart.unit)) : '';
    var title = el('text', { x: 12, y: 18, fill: '#334155', 'font-size': 12, 'font-weight': 600 }, svg);
    title.textContent = clip(chart.title || 'Grafik', 58);

    // 1) Sütun / yatay çubuk grafiği (chart.type === 'bar')
    if (chart.type === 'bar' && Array.isArray(chart.items) && chart.items.length) {
        var items = chart.items.slice(0, 8).filter(function (it) { return num(it && it.value) !== null; });
        if (!items.length) { return; }
        var maxAbs = 0;
        items.forEach(function (it) {
            var a = Math.abs(num(it.value));
            if (a > maxAbs) { maxAbs = a; }
        });
        if (maxAbs <= 0) { maxAbs = 1; }

        var topY = 30, botY = h - 10;
        var labelW = Math.min(135, Math.max(85, Math.floor(w * 0.36)));
        var rightPad = 68;
        var barAreaW = Math.max(40, w - labelW - rightPad);
        var rowH = Math.max(16, Math.min(28, (botY - topY) / items.length));

        items.forEach(function (it, i) {
            var val = num(it.value);
            var y = topY + i * rowH;
            var bh = Math.max(10, rowH - 6);
            var bw = Math.max(3, Math.abs(val) / maxAbs * barAreaW);

            var lbl = el('text', {
                x: labelW - 8,
                y: y + bh / 2 + 4,
                'text-anchor': 'end',
                fill: '#334155',
                'font-size': 11
            }, svg);
            lbl.textContent = clip(it.label, 20);

            el('rect', {
                x: labelW,
                y: y,
                width: bw.toFixed(1),
                height: bh.toFixed(1),
                rx: 3,
                fill: i === 0 ? '#1976d2' : '#64b5f6'
            }, svg);

            var vtxt = el('text', {
                x: (labelW + bw + 6).toFixed(1),
                y: y + bh / 2 + 4,
                fill: '#0f172a',
                'font-size': 11,
                'font-weight': i === 0 ? 600 : 400
            }, svg);
            vtxt.textContent = Number(val.toFixed(2)) + unit;
        });
        return;
    }

    // 2) Zaman serisi çizgi grafiği (chart.type === 'line')
    if (chart.type === 'line' && Array.isArray(chart.series) && chart.series.length) {
        var m = { l: 48, r: 14, t: 28, b: 24 };
        var minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
        chart.series.forEach(function (s) {
            ((s && s.points) || []).forEach(function (p) {
                var tx = num(p && p[0]), vy = num(p && p[1]);
                if (tx !== null && vy !== null) {
                    if (tx < minX) { minX = tx; }
                    if (tx > maxX) { maxX = tx; }
                    if (vy < minY) { minY = vy; }
                    if (vy > maxY) { maxY = vy; }
                }
            });
        });
        if (!isFinite(minX) || !isFinite(minY)) { return; }
        var padY = (maxY - minY) * 0.1 || 1;
        minY -= padY;
        maxY += padY;
        function X(t) { return m.l + (t - minX) / (maxX - minX || 1) * Math.max(20, w - m.l - m.r); }
        function Y(v) { return h - m.b - (v - minY) / (maxY - minY || 1) * Math.max(20, h - m.t - m.b); }

        var g;
        for (g = 0; g <= 3; g++) {
            var gy = m.t + g * (h - m.t - m.b) / 3;
            el('line', { x1: m.l, x2: w - m.r, y1: gy, y2: gy, stroke: '#e2e8f0', 'stroke-width': 1 }, svg);
            var yl = el('text', { x: m.l - 6, y: gy + 4, 'text-anchor': 'end', fill: '#64748b', 'font-size': 10 }, svg);
            yl.textContent = (maxY - g * (maxY - minY) / 3).toFixed(1);
        }
        for (g = 0; g <= 2; g++) {
            var gx = m.l + g * (w - m.l - m.r) / 2;
            var tt = minX + g * (maxX - minX) / 2;
            var xl = el('text', {
                x: gx,
                y: h - 6,
                'text-anchor': g === 0 ? 'start' : (g === 2 ? 'end' : 'middle'),
                fill: '#64748b',
                'font-size': 10
            }, svg);
            xl.textContent = new Date(tt).toLocaleString('tr-TR', {
                timeZone: 'Europe/Istanbul',
                day: '2-digit',
                month: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
            });
        }

        var palette = ['#1976d2', '#2e7d32', '#e53935', '#8e24aa'];
        chart.series.forEach(function (s, idx) {
            var d = '';
            ((s && s.points) || []).forEach(function (p) {
                var tx = num(p && p[0]), vy = num(p && p[1]);
                if (tx === null || vy === null) { return; }
                d += (d ? 'L' : 'M') + X(tx).toFixed(1) + ' ' + Y(vy).toFixed(1);
            });
            if (!d) { return; }
            var attrs = {
                d: d,
                fill: 'none',
                stroke: palette[idx % palette.length],
                'stroke-width': idx === 0 ? 1.8 : 1.4,
                'stroke-linejoin': 'round'
            };
            if (idx > 0 || String((s && s.name) || '').indexOf('taban') !== -1) {
                attrs['stroke-dasharray'] = '5 4';
            }
            el('path', attrs, svg);
        });
    }
};
