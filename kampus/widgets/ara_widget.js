// Talk to Your Things (Görev G2) -- Özel widget: "Ara" AI arama (tür: static).
// JWT yalnızca `X-Authorization` başlığıyla `/ai/search` ucuna gider; metinler textContent ile yazılır.

self.onInit = function () {
    var root = self.ctx.$container[0];
    root.innerHTML = '';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'height:100%;display:flex;align-items:center;gap:16px;padding:0 4px;box-sizing:border-box;';
    var heading = document.createElement('h1');
    heading.textContent = 'Kampüs Özeti';
    heading.style.cssText = 'margin:0;font-size:24px;font-weight:600;white-space:nowrap;color:#0f172a;';
    var form = document.createElement('form');
    form.style.cssText = 'display:flex;gap:8px;flex:1;max-width:640px;min-width:0;';
    var input = document.createElement('input');
    input.maxLength = 500;
    input.setAttribute('aria-label', 'Arama cümlesi');
    input.placeholder = "Ara: örn. B Blok'ta alarmı olan sıcaklık sensörleri";
    input.style.cssText = 'flex:1;min-width:0;padding:7px 10px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;';
    var button = document.createElement('button');
    button.type = 'submit';
    button.textContent = 'Ara';
    button.style.cssText = 'padding:7px 16px;border:0;border-radius:6px;background:#0f766e;color:#fff;cursor:pointer;';
    // Açılır sonuç penceresi gövdeye eklenir: widget kutusu taşan içeriği kırpar.
    var panel = document.createElement('div');
    panel.style.cssText = 'display:none;position:fixed;z-index:1000;max-height:60vh;overflow:auto;box-sizing:border-box;padding:8px 12px;background:#fff;border:1px solid #cbd5e1;border-radius:8px;box-shadow:0 8px 24px rgba(15,23,42,.18);font-size:13px;color:#0f172a;';
    var status = document.createElement('div');
    status.setAttribute('role', 'status');
    status.style.color = '#475569';
    var list = document.createElement('ul');
    list.style.cssText = 'list-style:none;margin:0;padding:0;';
    panel.append(status, list);
    form.append(input, button);
    wrap.append(heading, form);
    root.appendChild(wrap);
    document.body.appendChild(panel);

    function place() {
        var box = form.getBoundingClientRect();
        panel.style.left = box.left + 'px';
        panel.style.top = (box.bottom + 4) + 'px';
        panel.style.width = box.width + 'px';
    }
    function show() { place(); panel.style.display = 'block'; }
    function hide() { panel.style.display = 'none'; }
    function onPointer(event) { if (!panel.contains(event.target) && !form.contains(event.target)) { hide(); } }
    function onKey(event) { if (event.key === 'Escape') { hide(); } }
    function onMove() { if (panel.style.display !== 'none') { place(); } }
    document.addEventListener('mousedown', onPointer);
    document.addEventListener('keydown', onKey);
    window.addEventListener('scroll', onMove, true);
    window.addEventListener('resize', onMove);
    input.addEventListener('focus', function () { if (status.textContent) { show(); } });
    self.cleanup = function () {
        document.removeEventListener('mousedown', onPointer);
        document.removeEventListener('keydown', onKey);
        window.removeEventListener('scroll', onMove, true);
        window.removeEventListener('resize', onMove);
        panel.remove();
    };

    form.addEventListener('submit', function (event) {
        event.preventDefault();
        var query = input.value.trim();
        if (!query) { return; }
        var token = window.localStorage.getItem('jwt_token') || window.sessionStorage.getItem('jwt_token') || '';
        button.disabled = true;
        status.textContent = 'Aranıyor…';
        list.textContent = '';
        show();
        fetch('/ai/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Authorization': 'Bearer ' + token },
            body: JSON.stringify({ query: query })
        }).then(function (resp) {
            return resp.json().then(function (body) {
                if (!resp.ok) { throw new Error(typeof body.detail === 'string' ? body.detail : 'Arama başarısız (' + resp.status + ')'); }
                return body;
            });
        }).then(function (hits) {
            status.textContent = hits.length ? hits.length + ' sonuç' : 'Sonuç bulunamadı';
            hits.forEach(function (hit) {
                var item = document.createElement('li');
                item.style.cssText = 'padding:6px 0;border-bottom:1px solid #e2e8f0;';
                var link = document.createElement('a');
                link.href = /^\/entities\/(devices|assets)\/[0-9a-fA-F-]{36}$/.test(hit.link) ? hit.link : '#';
                link.target = '_blank';
                link.rel = 'noopener';
                link.textContent = hit.name;
                link.style.cssText = 'color:#0f766e;font-weight:600;';
                var why = document.createElement('div');
                why.textContent = hit.why;
                why.style.cssText = 'color:#475569;font-size:12px;';
                item.append(link, why);
                list.appendChild(item);
            });
        }).catch(function (err) {
            status.textContent = err.message;
        }).then(function () {
            button.disabled = false;
        });
    });
};

self.onDestroy = function () {
    if (self.cleanup) { self.cleanup(); }
};
