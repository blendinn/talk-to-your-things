// Capstone Faz 3 -- ThingsBoard özel widget: "Anomali zaman çizgisi" (tür: timeseries)
// Veri anahtarları SIRAYLA: 1) ölçüm, 2) taban çizgisi (baseline), 3) anomali bayrağı (0/1).
// Ölçümü ve taban çizgisini çizer, bayrak 1 olan ardışık aralıkları kırmızı bantla, o noktaları daire ile işaretler.
// Yalnızca saf DOM/SVG kullanır (dış bağımlılık yok).

self.onInit = function () {
    var root = self.ctx.$container[0];
    root.innerHTML = '';
    root.style.position = 'relative';
    self.host = document.createElement('div');
    self.host.style.cssText = 'position:absolute;left:0;top:0;right:0;bottom:0;';
    root.appendChild(self.host);
    self.draw();
};

self.typeParameters = function () {
    return {
        maxDatasources: 1,
        dataKeysOptional: false
    };
};

self.onResize = function () { self.draw(); };
self.onDataUpdated = function () { self.draw(); };
self.onDestroy = function () {};

self.draw = function () {
    var host = self.host;
    if (!host) { return; }
    var w = host.clientWidth, h = host.clientHeight;
    host.innerHTML = '';
    if (w < 80 || h < 60) { return; }
    var NS = 'http://www.w3.org/2000/svg';
    function el(name, attrs, parent) {
        var e = document.createElementNS(NS, name);
        Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
        if (parent) { parent.appendChild(e); }
        return e;
    }
    function num(v) { var x = parseFloat(v); return isNaN(x) ? null : x; }

    var svg = el('svg', { width: w, height: h }, host);
    var data = self.ctx.data || [];
    var val = (data[0] && data[0].data) || [];
    var base = (data[1] && data[1].data) || [];
    var flag = (data[2] && data[2].data) || [];
    if (!val.length) {
        var t0 = el('text', { x: w / 2, y: h / 2, 'text-anchor': 'middle', fill: '#888', 'font-size': 13 }, svg);
        t0.textContent = 'Veri yok (zaman penceresini kontrol edin)';
        return;
    }

    var m = { l: 50, r: 12, t: 26, b: 26 };
    var minX = val[0][0], maxX = val[val.length - 1][0];
    var minY = Infinity, maxY = -Infinity;
    val.concat(base).forEach(function (p) {
        var y = num(p[1]);
        if (y !== null) { if (y < minY) { minY = y; } if (y > maxY) { maxY = y; } }
    });
    var padY = (maxY - minY) * 0.08 || 1;
    minY -= padY; maxY += padY;
    function X(t) { return m.l + (t - minX) / (maxX - minX || 1) * (w - m.l - m.r); }
    function Y(v) { return h - m.b - (v - minY) / (maxY - minY || 1) * (h - m.t - m.b); }

    // ızgara ve eksenler
    var i, gy, gx;
    for (i = 0; i <= 4; i++) {
        gy = m.t + i * (h - m.t - m.b) / 4;
        el('line', { x1: m.l, x2: w - m.r, y1: gy, y2: gy, stroke: '#e0e0e0', 'stroke-width': 1 }, svg);
        var yl = el('text', { x: m.l - 6, y: gy + 4, 'text-anchor': 'end', fill: '#666', 'font-size': 11 }, svg);
        yl.textContent = (maxY - i * (maxY - minY) / 4).toFixed(1);
    }
    for (i = 0; i <= 3; i++) {
        gx = m.l + i * (w - m.l - m.r) / 3;
        var tt = minX + i * (maxX - minX) / 3;
        var xl = el('text', { x: gx, y: h - 8, 'text-anchor': i === 0 ? 'start' : (i === 3 ? 'end' : 'middle'), fill: '#666', 'font-size': 10 }, svg);
        xl.textContent = new Date(tt).toLocaleString('tr-TR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
    }

    // anomali bantları (ardışık bayrak 1 aralıkları)
    var fl = {};
    flag.forEach(function (p) { var f = num(p[1]); fl[p[0]] = f !== null && f >= 0.5; });
    var count = 0, runs = 0, start = null;
    for (i = 0; i < val.length; i++) {
        var on = !!fl[val[i][0]];
        if (on) { count++; if (start === null) { start = i; } }
        if (start !== null && (!on || i === val.length - 1)) {
            var endI = on ? i : i - 1;
            var x0 = X(val[start][0]) - 2, x1 = X(val[endI][0]) + 2;
            el('rect', { x: x0, y: m.t, width: Math.max(4, x1 - x0), height: h - m.t - m.b, fill: 'rgba(229,57,53,0.16)' }, svg);
            runs++;
            start = null;
        }
    }

    function path(points, color, width, dash) {
        var d = '';
        points.forEach(function (p) {
            var y = num(p[1]);
            if (y === null) { return; }
            d += (d ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(y).toFixed(1);
        });
        if (!d) { return; }
        var attrs = { d: d, fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linejoin': 'round' };
        if (dash) { attrs['stroke-dasharray'] = dash; }
        el('path', attrs, svg);
    }
    var cVal = (data[0] && data[0].dataKey && data[0].dataKey.color) || '#1976d2';
    var cBase = (data[1] && data[1].dataKey && data[1].dataKey.color) || '#2e7d32';
    path(base, cBase, 1.5, '5 4');
    path(val, cVal, 1.6);

    // anomali noktaları
    val.forEach(function (p) {
        var y = num(p[1]);
        if (fl[p[0]] && y !== null) {
            el('circle', { cx: X(p[0]), cy: Y(y), r: 3, fill: '#e53935' }, svg);
        }
    });

    // başlık / özet
    var lblVal = (data[0] && data[0].dataKey && (data[0].dataKey.label || data[0].dataKey.name)) || 'değer';
    var lblBase = (data[1] && data[1].dataKey && (data[1].dataKey.label || data[1].dataKey.name)) || 'taban çizgisi';
    var info = el('text', { x: m.l, y: 15, fill: '#444', 'font-size': 12 }, svg);
    info.textContent = lblVal + '  |  ' + lblBase + ' (kesikli)  |  anomali: ' + count + ' örnek, ' + runs + ' aralık';
};
