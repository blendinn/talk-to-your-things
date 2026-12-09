# Ollama Yerel Yapay Zekâ Altyapısı (`ops/ollama.md`)

Bu belge, **Talk to Your Things** platformunun yerel dil modeli sunucusu olan **Ollama** kurulumunu, bellek planlamasını, güvenlik kısıtlarını ve işletim komutlarını açıklar (Yol Haritası — Faz F, Görev F1).

---

## Güncel kurulum (7 Aralık 2026): Windows Ollama, ekran kartında

Aşağıdaki 1–3. bölümler WSL içindeki işlemci kurulumunu anlatır ve **artık geçerli değildir**; geri dönüş için tutulur.

- Model Windows'taki Ollama'da AMD Radeon RX 9060 XT üzerinde çalışır (`ollama ps`: `100% GPU`). Ollama yalnızca `127.0.0.1:11434` dinler.
- `%USERPROFILE%\.wslconfig` içinde `networkingMode=mirrored`: WSL'deki `127.0.0.1` Windows'taki Ollama'ya ulaşır. Eski dosya: `.wslconfig.ttyt-yedek`. Değişiklikten sonra `wsl --shutdown` gerekir.
- WSL'deki `ollama.service` kapatıldı (`systemctl disable ollama`); aynı portu kullanır.
- Kullanıcı ortam değişkeni `OLLAMA_KEEP_ALIVE=30m`: model son istekten 30 dakika sonra ekran kartı belleğinden (4,6 GB) çıkar. Bu ayar makinedeki tüm Ollama modellerini etkiler.
- Ollama Windows açılışında başlar (Başlangıç klasöründeki `Ollama.lnk`).
- Mirrored kipte ThingsBoard'un 8080 ve 1883 portlarına yerel ağdan erişimi Hyper-V güvenlik duvarının varsayılanı (`DefaultInboundAction: Block`) engeller; bu varsayılanı değiştirmeyin.
- Geri dönüş: `.wslconfig` yedeğini geri koyun, `wsl --shutdown`, ardından WSL'de `systemctl enable --now ollama`.

---

## 1. Konum Kararı: Neden WSL2 İçi Kurulum?

Makine donanımı Windows 11 üzerinde **32 GB RAM** (`34.187.644.928` bayt), **Intel Core i5-14400F** (16 mantıksal iş parçacığı, AVX2 + AVX-VNNI) ve **AMD Radeon RX 9060 XT** şeklindedir. WSL2 varsayılan **NAT** ağ kipinde çalıştığından iki seçenek değerlendirilmiştir:

| Ölçüt | Windows Ana Makine (`ollama.exe`) | WSL2 Ubuntu 24.04 (`ollama.service`) — **Seçilen** |
|---|---|---|
| `127.0.0.1:11434` erişimi | WSL2 NAT içinden `127.0.0.1` Windows'a ulaşmaz; WSL köprü IP'sine (`172.27.240.1`) bağlamak "yalnızca `127.0.0.1`" kuralını deler. | Hem `ttyt-api` (`127.0.0.1:8000`) hem de ThingsBoard CE 4.3 `AI request` düğümü (`127.0.0.1:8080`) aynı Linux loopback üzerinden doğrudan `127.0.0.1:11434` adresine erişir. |
| Dış ağ izolasyonu | Ek güvenlik duvarı kuralı gerekir. | `OLLAMA_HOST=127.0.0.1:11434` ile yalnızca yerel geri döngü dinlenir; Windows LAN IP'sinden (`192.168.1.124:11434`) bağlantı reddedilir. |
| Servis yaşam döngüsü | Masaüstü oturumuna bağlıdır. | `systemd` altında `postgresql`, `thingsboard`, `ttyt-api` ve `nginx` ile birlikte otomatik başlar. |
| Bellek uyumu | Paylaşımlı sanal bellek sınırı belirsiz. | `.wslconfig` ile 22 GB RAM + 8 GB takas alanı ayrılarak tüm bileşenler aynı anda rahatça sığar. |

---

## 2. Bellek Planlaması ve `.wslconfig`

`C:\Users\abdul\.wslconfig` dosyası aşağıdaki bütçeye göre yapılandırılmıştır:

```ini
[wsl2]
memory=22GB
swap=8GB
processors=16
localhostForwarding=true
```

### Eşzamanlı Bellek Bütçesi (WSL2)

| Bileşen | Beklenen / Ölçülen RSS | Açıklama |
|---|---:|---|
| ThingsBoard CE 4.3.1.9 | ~1,1 – 1,6 GiB | OpenJDK 17 (`-Xms512M -Xmx1536M`) |
| PostgreSQL 16 + `nginx` + `ttyt-api` | ~0,2 – 0,3 GiB | Veritabanı, ters vekil ve FastAPI |
| Ollama (`qwen2.5:7b` veya `qwen2.5:3b`) | ~2,3 – 5,3 GiB | Q4_K_M nicemleme + 4096 bağlam KV önbelleği |
| **Toplam eşzamanlı kullanım** | **~3,6 – 7,2 GiB** | `.wslconfig` ile ayrılan 22 GB (`free -h`: `21Gi` toplam RAM + `8.0Gi` takas) sınırının çok altında |

> **Not:** İlk model karşılaştırması sırasında WSL belleği 15,5 GiB iken dahi ~8 GiB boş bellek kalmış; WSL yeniden başlatıldıktan sonra `.wslconfig` sınırı (`22 GB` RAM + `8 GB` takas) aktif olarak devreye girmiştir.

---

## 3. Kurulum ve Güvenlik Sıkılaştırması

Ollama `v0.40.19` resmi kurulum betiğiyle `/usr/local/bin/ollama` ve `/usr/local/lib/ollama` altına kurulmuş; `systemd` drop-in dosyası (`/etc/systemd/system/ollama.service.d/ttyt-local.conf`) ile sıkılaştırılmıştır:

```ini
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_NO_CLOUD=true"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="OLLAMA_KEEP_ALIVE=-1"
```

- **`OLLAMA_HOST=127.0.0.1:11434`:** Kimlik doğrulaması olmayan Ollama sunucusunun `0.0.0.0` veya dış ağ arayüzlerini dinlemesini kesin olarak engeller.
- **`OLLAMA_NO_CLOUD=true`:** Bulut yönlendirmesini kapatır; tüm çıkarım yerel makinede kalır.
- **`OLLAMA_MAX_LOADED_MODELS=1`:** Bellekte aynı anda tek model tutarak ThingsBoard ve PostgreSQL ile bellek çekişmesini önler.
- **`OLLAMA_KEEP_ALIVE=-1`:** Model 5 dakika sonra bellekten atılmaz. `ttyt-api` açılışta modeli ısıtır; Ollama tek başına yeniden başlatılırsa `ttyt-api` de yeniden başlatılmalıdır.

### Kurulumu Tekrar Çalıştırma / Doğrulama (WSL `root`)

```bash
# 1) Servis ve dinleme adresi kontrolü
systemctl status ollama --no-pager
ss -lnt | grep 11434
# Beklenen: LISTEN 0 4096 127.0.0.1:11434 0.0.0.0:*

# 2) Yüklü modeller ve OpenAI uyumlu /v1 uç noktası kontrolü
ollama list
curl -sS http://127.0.0.1:11434/v1/models
```

### Windows Tarafından Dış Ağ Reddi Doğrulaması (PowerShell)

```powershell
# Yerel geri döngü çalışmalı:
Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/version"

# Yerel ağ (LAN) IP adresinden 11434 bağlantısı reddedilmeli:
$lanIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -eq 'Ethernet' }).IPAddress
Test-NetConnection -ComputerName $lanIp -Port 11434
# Beklenen: TcpTestSucceeded : False
```

---

## 4. Varsayılan Model ve Karşılaştırma

10 soruluk Türkçe kampüs IoT araç çağırma mini karşılaştırması `ttyt-api/bench/model_secimi.py` ile koşturulmuş, ayrıntılı sonuçlar [`ttyt-api/bench/model-secimi.md`](../ttyt-api/bench/model-secimi.md) dosyasına kaydedilmiştir.

- **Varsayılan sağlayıcı:** `LLM_PROVIDER=ollama`
- **Varsayılan yerel model:** `OLLAMA_MODEL=gemma4:12b` (düşünme kapalı, `OLLAMA_REASONING_EFFORT=none` varsayılan; 101 soruluk ölçümde 101/101 — bkz. `ttyt-api/bench/model-deneme/`; eski varsayılan `qwen2.5:7b`: 95/101) (`http://127.0.0.1:11434/v1`)
- **Bulut karşılaştırma modeli (RQ2 için):** `ANTHROPIC_MODEL=claude-sonnet-5-5` (`LLM_PROVIDER=anthropic` seçildiğinde)
