// Talk to Your Things (Görev G2) -- Özel widget: "Ara" AI arama (tür: static).
// JWT yalnızca `X-Authorization` başlığıyla `/ai/search` ucuna gider; metinler textContent ile yazılır.

self.onInit = function () {
    var root = self.ctx.$container[0];
    root.innerHTML = '';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'height:100%;display:flex;flex-direction:column;gap:8px;padding:8px 10px;box-sizing:border-box;overflow:auto;font-size:13px;color:#0f172a;';
    var form = document.createElement('form');
    form.style.cssText = 'display:flex;gap:8px;';
    var input = document.createElement('input');
    input.maxLength = 500;
    input.setAttribute('aria-label', 'Arama cümlesi');
    input.placeholder = "Örn. B Blok'ta son 1 saatte alarmı olan sıcaklık sensörleri";
    input.style.cssText = 'flex:1;min-width:0;padding:7px 10px;border:1px solid #cbd5e1;border-radius:6px;';
    var button = document.createElement('button');
    button.type = 'submit';
    button.textContent = 'Ara';
    button.style.cssText = 'padding:7px 16px;border:0;border-radius:6px;background:#0f766e;color:#fff;cursor:pointer;';
    var status = document.createElement('div');
    status.setAttribute('role', 'status');
    status.style.color = '#475569';
    var list = document.createElement('ul');
    list.style.cssText = 'list-style:none;margin:0;padding:0;';
    form.append(input, button);
    wrap.append(form, status, list);
    root.appendChild(wrap);

    form.addEventListener('submit', function (event) {
        event.preventDefault();
        var query = input.value.trim();
        if (!query) { return; }
        var token = window.localStorage.getItem('jwt_token') || window.sessionStorage.getItem('jwt_token') || '';
        button.disabled = true;
        status.textContent = 'Aranıyor…';
        list.textContent = '';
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
