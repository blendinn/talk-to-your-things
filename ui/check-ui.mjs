// Giriş sonrası ekranların doğrulaması: başsız Edge/Chrome + DevTools protokolü (ek bağımlılık yok, Node 22+).
// Oturum, projenin yerel ayarındaki (arsiv/faz1/config.local.env) test hesabıyla REST üzerinden açılır;
// parola ve token ekrana ya da dosyaya yazılmaz.
//   node ui/check-ui.mjs            -> ui/results/*.png + sayfalarda "ThingsBoard" taraması
//   node ui/check-ui.mjs --ask      -> ayrıca "Ara" kutusunda örnek bir arama yapar
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const base = process.env.TTYT_UI_URL || 'http://localhost';
const outDir = join(here, 'results');
const browser = process.env.BROWSER_BIN || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const env = Object.fromEntries(
  readFileSync(join(here, '..', 'kampus', 'config.local.env'), 'utf8')
    .split(/\r?\n/).filter((l) => /^\s*[A-Z_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf('=')).trim(), l.slice(l.indexOf('=') + 1).trim().replace(/^["']|["']$/g, '')]),
);
const login = await fetch(`${base}/api/auth/login`, {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: env.TB_USERNAME, password: env.TB_PASSWORD }),
});
if (!login.ok) throw new Error(`giriş başarısız: ${login.status}`);
const { token, refreshToken } = await login.json();
const api = async (path) => (await fetch(base + path, { headers: { 'X-Authorization': `Bearer ${token}` } })).json();

const profile = mkdtempSync(join(tmpdir(), 'ttyt-ui-'));
const proc = spawn(browser, ['--headless=new', '--disable-gpu', '--no-first-run', '--remote-debugging-port=9333',
  `--user-data-dir=${profile}`, '--window-size=1600,1100', 'about:blank'], { stdio: 'ignore' });
let failed = false;
try {
  let page;
  for (let i = 0; i < 50 && !page; i += 1) {
    await sleep(300);
    page = await fetch('http://127.0.0.1:9333/json').then((r) => r.json()).then((l) => l.find((t) => t.type === 'page')).catch(() => null);
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0;
  const waiting = new Map();
  const errors = [];
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id) waiting.get(msg.id)?.(msg);
    else if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.exception?.description?.split('\n')[0]);
  };
  const send = (method, params = {}) => new Promise((resolve) => {
    id += 1;
    waiting.set(id, (msg) => resolve(msg.result));
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result.value;
  const shot = async (name) => writeFileSync(join(outDir, `${name}.png`), Buffer.from((await send('Page.captureScreenshot')).data, 'base64'));

  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1100, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: `${base}/login` });
  await sleep(4000);
  const expires = (jwt) => JSON.parse(Buffer.from(jwt.split('.')[1], 'base64url')).exp * 1000;
  await evaluate(`Object.entries(${JSON.stringify({
    jwt_token: token, jwt_token_expiration: String(expires(token)),
    refresh_token: refreshToken, refresh_token_expiration: String(expires(refreshToken)),
  })}).forEach(([k, v]) => localStorage.setItem(k, v)); true`);

  mkdirSync(outDir, { recursive: true });
  const dashboards = (await api('/api/tenant/dashboards?pageSize=50&page=0')).data;
  const idOf = (title) => dashboards.find((d) => d.title === title)?.id.id;
  const pages = [['ana-pano', '/home'], ['panolar', '/dashboards'], ['kural-zincirleri', '/ruleChains'],
    ['cihazlar', '/entities/devices'], ['kampus-panosu', `/dashboards/${idOf('Akıllı Kampüs')}`]];
  for (const [name, path] of pages) {
    await send('Page.navigate', { url: base + path });
    await sleep(12000);
    await shot(name);
    const info = await evaluate(`({ url: location.pathname, hits: (document.body.innerText.match(/.{0,30}thingsboard.{0,30}/gi) || []).slice(0, 5),
      broken: (document.body.innerText.match(/(widget error|hata:|cannot read|undefined)/gi) || []).slice(0, 5), title: document.title })`);
    if (info.hits.length) failed = true;
    console.log(name, JSON.stringify(info));
  }

  if (process.argv.includes('--ask')) {
    await send('Page.navigate', { url: `${base}/home` });
    await sleep(12000);
    const typed = await evaluate(`(() => { const i = document.querySelector('input[aria-label="Arama cümlesi"]'); if (!i) return false;
      i.value = "B Blok'taki sıcaklık sensörleri"; i.form.requestSubmit(); i.scrollIntoView({ block: 'center' }); return true; })()`);
    await sleep(45000);
    await shot('ara-sonucu');
    console.log('ara', typed, await evaluate(`(document.querySelector('input[aria-label="Arama cümlesi"]')?.closest('div').innerText || '').slice(0, 300)`));
  }
  console.log('js hataları', errors.slice(0, 8));
  ws.close();
} finally {
  proc.kill();
  await sleep(1500);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* tarayıcı kilidi: geçici klasör kalır */ }
}
process.exit(failed ? 1 : 0);
