# Operasyon Betikleri (`ops/`)

Bu klasör, **Talk to Your Things** platformunun kurulum, sürüm geçişi ve işletim betiklerini içerir.

## `migrate-to-43.sh` — ThingsBoard CE 4.3.1.9 Tabanına Geçiş (Görev A1)

ThingsBoard `4.4.0.2` kurulumunu yedekleyip doğruladıktan sonra Apache 2.0 lisanslı **ThingsBoard CE `4.3.1.9`** ve **OpenJDK 17** tabanına geçiş yapar. Tekrar çalıştırılabilir (idempotent) olarak tasarlanmıştır ve servis işlemlerini `/tmp/ttyt-tb.lock` kilidi (`flock`) altında yürütür.

### Yaptığı İşlemler

1. **İndirme ve Ön Doğrulama:**
   - Resmi GitHub sürümünden `thingsboard-4.3.1.9.deb` paketini (`/opt/tbdl/`) SHA-256 özetiyle doğrular.
   - `v4.3.1.9` etiketinin sığ klonunu `/opt/tbsrc/thingsboard-4.3` dizinine alır.
   - Kaldırma işleminden önce `LICENSE` dosyasının **Apache License 2.0** olduğunu, Java 17 derleme hedefini ve yerleşik AI (`AiModelController`, `TbAiNode`, `OLLAMA`) bileşenlerini denetler; lisans Apache 2.0 değilse hiçbir şeye dokunmadan durur.
2. **4.4 Yedeği ve Geri Yükleme Doğrulaması (`/opt/ttyt-yedek/4.4/`):**
   - PostgreSQL `thingsboard` veritabanını (`pg_dump -Fc`), `/etc/thingsboard/conf`, `/usr/share/thingsboard/conf/public`, `/usr/share/thingsboard/extensions`, `/var/log/thingsboard` ve `/opt/tbsrc/tb-libs` dizinlerini yedekler.
   - Veritabanı yedeğini geçici boş bir veritabanına (`thingsboard_yedek_dogrulama`) `pg_restore` ile geri yükleyip tablo ve varlık sayılarını karşılaştırır, özeti `/opt/ttyt-yedek/4.4/dogrulama-ozeti.txt` dosyasına yazar ve geçici veritabanını siler.
3. **OpenJDK 17 ve ThingsBoard CE 4.3.1.9 Kurulumu:**
   - `openjdk-17-jdk-headless` ve `openjdk-17-jre-headless` paketlerini kurar ve varsayılan Java 17 olarak ayarlar.
   - 4.4 paketini ve 4.4'e ait `conf/public` / `extensions` katmanlarını temizler, `thingsboard-4.3.1.9.deb` paketini kurar ve 4.3 bağımlılık JAR'larını `/opt/tbsrc/tb-libs` altına çıkarır.
   - `/etc/thingsboard/conf/thingsboard.conf` dosyasından 4.4'e özgü geliştirme kipi ve lisans anahtarı değişkenlerini kaldırır; PostgreSQL bağlantısını, `JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64` ayarını, `PLUGINS_SCAN_PACKAGES` (`com.ttyt` dahil) tanımını ve Faz 4 Prometheus metrik ayarlarını (`METRICS_ENDPOINTS_EXPOSE=prometheus`, `TB_QUEUE_RULE_ENGINE_PROMETHEUS_STATS_ENABLED=true`) uygular.
   - Sıfır `thingsboard` veritabanı oluşturup `/usr/share/thingsboard/bin/install/install.sh --loadDemo` ile şemayı ve demo kiracıyı kurar.
4. **Çalışma Zamanı Doğrulaması:**
   - `http://localhost:8080/login` ve `http://localhost:8080/actuator/prometheus` uçlarının HTTP `200` döndüğünü ve günlüklerde lisans ya da `"Development mode"` satırı bulunmadığını doğrular.

### Kullanım (WSL, `root`)

```bash
# Yalnızca 4.4 yedeğini al ve boş veritabanında geri yükleyerek doğrula:
bash ops/migrate-to-43.sh --backup-only

# Tam geçiş (yedek doğrulaması + OpenJDK 17 + 4.3.1.9 kurulumu + doğrulama):
bash ops/migrate-to-43.sh

# Yalnızca çalışan 4.3.1.9 servisini doğrula:
bash ops/migrate-to-43.sh --verify-only
```

---

## `reset-sysadmin-password.sh` — Sistem Yöneticisi (`SYS_ADMIN`) Parola Sıfırlama

Yerel PostgreSQL veritabanındaki `SYS_ADMIN` kullanıcısının parolasını etkileşimli olarak (`bcrypt` özetiyle, kabuk geçmişine veya düz metin dosyaya yazmadan) günceller. Önceki özet `/opt/tbsrc/sysadmin-cred-yedek.txt` dosyasına (`0600` izinle) yedeklenir.

```bash
# WSL, root (varsayılan e-posta kurulumdaki SYS_ADMIN hesabıdır):
bash ops/reset-sysadmin-password.sh [e-posta]
```
