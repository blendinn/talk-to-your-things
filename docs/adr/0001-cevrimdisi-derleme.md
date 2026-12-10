# ADR-0001: Özel Kural Düğümleri İçin Çevrimdışı Derleme ve Birim Test Hattı

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-03
- **İlgili Bileşenler:** `capstone/build.sh`, `anomali-dugumu`, `telegram-dugumu`

## Bağlam

Projede taban platform `v4.4.0.2` çekirdek koduna dokunulmadan, platformun `extensions/` mekanizmasıyla yüklenen özel kural motoru düğümleri (`anomaly-node` ve `telegram-node`) geliştirilmektedir. Standart taban platform eklenti geliştirme akışı (`rule-node-examples` `release-4.4` dalı) Maven tabanlıdır ve üst POM ile çekirdek API bağımlılıklarını çözmek için taban platform'un kendi Artifactory sunucusuna (`https://repo.thingsboard.io/artifactory/libs-release-public`, `54.69.119.201`) ihtiyaç duyar.

Faz 0 kurulum ve doğrulama çalışmaları sırasında (21 Kasım 2026) `repo.thingsboard.io` sunucusunun erişilemez olduğu saptanmıştır: hem yerel geliştirme makinesinden (Windows ve WSL2) yapılan istekler bağlantı zaman aşımıyla (`Connect timed out`) sonuçlanmış hem de farklı bir ağdan yapılan denemede bağlantı reddedilmiştir (`arsiv/faz0/ciktilar/p0-maven-hata.txt`, `arsiv/NOTLAR.md` Bölüm 6). Sorun yerel ağ kaynaklı değil, üretici sunucusu kaynaklıdır.

Depo adresini yalnızca Maven Central'a (`repo1.maven.org`) yönlendirmek veya yerel taban platform kaynak klonunu (`/opt/tbsrc/thingsboard`, `v4.4.0.2`) doğrudan derlemek de mümkün değildir; çünkü ana depo aşağıda listelenen ve **Maven Central'da bulunmayan (HTTP 404 dönen) 4 özel artifact** için `repo.thingsboard.io` sunucusuna zorunlu bağımlıdır (`arsiv/NOTLAR.md` Bölüm 6):

1. `org.thingsboard.langchain4j:langchain4j-bom:1.16.1-TB1` — taban platform'un kendi `langchain4j` çatalına (fork) ait BOM tanımı (`type=pom`, `scope=import`)
2. `org.thingsboard.ai:common:2.1.6` — taban platform AI istemci ortak kütüphanesi
3. `org.thingsboard.client:thingsboard-pe-client:4.4.0` — taban platform PE istemci kütüphanesi (`scope=test`)
4. `org.thingsboard:tbel:1.2.10` — taban platform Expression Language (TBEL) betik motoru

Buna ek olarak özel düğümlerin ihtiyaç duyduğu `org.thingsboard:thingsboard:pom:4.4.0.2` üst POM'u ve `rule-engine-api`, `common/data`, `common/message`, `common/dao-api` modülleri de Maven Central'da yayımlanmamaktadır. Sonuç olarak `repo.thingsboard.io` kapalıyken ne örnek düğüm deposu ne de ana depo Maven ile derlenebilmektedir.

## Karar

Özel kural düğümlerinin derlenmesi ve birim testlerinin koşulması için Maven ve dış ağ erişimi gerektirmeyen, kurulu platform paketini kaynak alan tekil çevrimdışı derleme betiği (`capstone/build.sh`) benimsenmiştir:

1. **Deterministik bağımlılık çıkarma:** WSL2 Ubuntu üzerinde kurulu resmi `.deb` paketindeki `/usr/share/thingsboard/bin/thingsboard.jar` arşivinin `BOOT-INF/lib/*.jar` dizininde yer alan 583 çalışma zamanı JAR dosyası (çekirdek taban platform modülleri, Lombok `1.18.46` ve Jackson `2.21.7` dahil), her derleme çalışmasında `mktemp -d` ile açılan geçici bir klasöre alfabetik (`LC_ALL=C`) sırada çıkarılır ve iş bitiminde otomatik silinir.
2. **Çevrimdışı derleme (`javac --release 25`):** `anomali-dugumu` ve `telegram-dugumu` kaynak kodları, kurulu platformla birebir aynı Java sürümü (OpenJDK 25) ve Lombok annotation processor kullanılarak deterministik sınıf yoluyla derlenir.
3. **Çevrimdışı birim test koşumu:** Ortamda önceden indirilip SHA-1 özeti doğrulanmış yerel JUnit Platform Console Standalone (`6.1.3`, `/opt/tools-dl/`) başlatıcısı kullanılır; internetten indirme yapılmaz. Her düğüm için toplam/geçen/kalan test özeti basılır ve herhangi bir test veya derleme hatasında betik sıfır olmayan kodla çıkar.
4. **Yalıtılmış paketleme (deploy etmeme):** Üretilen JAR dosyaları sabit zaman damgasıyla (`jar --date=2026-01-01T00:00:00Z`) yalnızca her düğümün kendi yerel `target/` klasörüne (`anomali-dugumu/target/anomaly-node.jar` ve `telegram-dugumu/target/telegram-node.jar`) yazılır; çalışan taban platform servisine veya `/usr/share/thingsboard/extensions/` dizinine dokunulmaz.

## Sonuçlar

### Olumlu sonuçlar

- **Tam dış-ağ bağımsızlığı:** `repo.thingsboard.io` kesintileri geliştirme, doğrulama ve regresyon testlerini durduramaz.
- **Çalışma zamanı sürüm uyumu:** Derleme doğrudan hedef sunucunun `thingsboard.jar` içindeki kütüphanelerle yapıldığı için çalışma zamanında sürüm çatışması (`NoSuchMethodError`, `UnsupportedClassVersionError`) riski sıfırlanır.
- **Hızlı ve deterministik geri bildirim:** Bağımlılık çıkarma, iki düğümün derlenmesi, toplam 25 birim testin (`anomaly-node` 11, `telegram-node` 14) koşulması ve tekrar üretilebilir JAR paketlemesi saniyeler içinde tamamlanır.

### Bedeli ve sınırlamalar

- **Ortam önkoşulu:** Derleme betiğinin çalışması için makinede kurulu `/usr/share/thingsboard/bin/thingsboard.jar` arşivine, OpenJDK 25'e ve önceden temin edilmiş `junit-platform-console-standalone` JAR dosyasına ihtiyaç vardır; taban platform paketi bulunmayan çıplak bir CI ortamında doğrudan çalışmaz.
- **Maven denetimlerinin eksikliği:** `maven-enforcer-plugin` bağımlılık kuralları, lisans başlığı denetimleri ve IDE'lerin standart `pom.xml` üzerinden otomatik sınıf yolu çözümlemesi kullanılamaz (`anomali-dugumu/pom.xml` dosyası Maven ile doğrulanmamıştır).
- **Test kapsamı sınırı:** `thingsboard.jar` bir üretim çalışma zamanı paketi olduğu için Mockito ve `spring-boot-starter-test` gibi yalnızca test kapsamındaki kütüphaneleri içermez. Bu nedenle `TbContext` sahtelemesi (mocking) gerektiren düğüm sarmalayıcı sınıfları (`AnomalyDetectionNode`, `TelegramNode`) birim test yerine saf Java çekirdek sınıfları (`AnomalyDetector`, `TelegramClient`, `MessageRateLimiter`) üzerinden birim testle ve çalışan taban platform üzerinde uçtan uca senaryolarla doğrulanmaktadır.

### İleride Maven'a dönüş koşulu

Aşağıdaki koşulların tamamı sağlandığında standart Maven derlemesine (`mvn clean verify`) geçilebilir:

1. `repo.thingsboard.io` sunucusunun yeniden kararlı biçimde erişilebilir olması veya taban platform'un yukarıdaki 4 özel artifact ile çekirdek modüllerini Maven Central / GitHub Packages üzerinde yayımlaması.
2. Sunucu erişilebilirken her düğüm için `mvn dependency:go-offline` çalıştırılarak yerel `~/.m2/repository` önbelleğinin (veya kurum içi bir Artifactory/Nexus yansımasının) tekrar kesinti yaşanması ihtimaline karşı yedeklenmesi.
3. Her iki düğümün POM tanımlarının `mvn clean test package` ile tüm birim testlerini geçmesi ve üretilen JAR paketlerinin platforma yüklenmeden önce eski çevrimdışı/PoC JAR kopyalarının `extensions/` altından temizlenerek sınıf çakışması olmadığının doğrulanması.

## Alternatifler

1. **Yerel taban platform kaynak klonunu (`/opt/tbsrc/thingsboard`) `mvn clean install -DskipTests` ile derleyip yerel `.m2` deposunu doldurmak:**
   Reddedildi. Ana deponun kendisi de Maven Central'da yer almayan 4 özel artifact'ı (`langchain4j-bom:1.16.1-TB1`, `org.thingsboard.ai:common:2.1.6`, `thingsboard-pe-client:4.4.0`, `tbel:1.2.10`) `repo.thingsboard.io` üzerinden çekmeye çalıştığı için çevrimdışı ortamda ilk aşamada başarısız olmaktadır.
2. **`thingsboard.jar` içindeki 583 JAR dosyasını betikle `mvn install:install-file` kullanarak yerel `~/.m2` deposuna tek tek yüklemek:**
   Reddedildi (`arsiv/PLAN-AI-PANEL.md` Bölüm 5). Çıkarılan JAR'ların tamamında üst POM hiyerarşisi (`org.thingsboard:thingsboard:pom:4.4.0.2`) ve geçişli POM meta verileri bulunmamakta; sahte POM üretimi yüksek bakım maliyeti doğurmakta ve test kapsamı bağımlılıklarını yine sağlamamaktadır.
3. **Özel Java düğümü yazmaktan vazgeçip tüm iş mantığını TBEL / Calculated Field ile gerçeklemek:**
   Reddedildi. Faz 1 ve Faz 4 ölçümleri, Calculated Field yolunun yüksek ileti hızlarında cihaz başına örnek kaçırdığını, durumlu algoritmaları (harmonik/hat RLS + CUSUM) doğal biçimde desteklemediğini ve Telegram gibi dış HTTP entegrasyonlarını çekirdekte barındırmadığını göstermiştir.

## Güncelleme Notu: taban platform 4.3.1.9 ve Java 17 Geçişi (Faz A)

Projenin Apache 2.0 lisanslı **taban platform `v4.3.1.9`** tabanına taşınmasıyla birlikte (Faz A, Görev A2), bu ADR'deki çevrimdışı derleme mimarisi korunmuş ve çalışma zamanı sürümüne uyarlanmıştır:

- **Java 17 hedefi (`--release 17`):** taban platform `4.3.1.9` çekirdek ve API sınıfları Java 17 (`major=61`) ile derlendiği için `build.sh`, `anomali-dugumu/build-offline.sh` ve `telegram-dugumu/build-offline.sh` betiklerinde `JAVA_HOME` varsayılanı `/usr/lib/jvm/java-17-openjdk-amd64`, derleyici hedefi ise `javac --release 17` olarak güncellenmiştir.
- **Aynı `TB_FAT_JAR` yolu:** taban platform `4.3.1.9` `.deb` paketi de `/usr/share/thingsboard/bin/thingsboard.jar` yolunu kullandığından bağımlılık çıkarma mekanizması değişmemiştir; `BOOT-INF/lib/*.jar` arşivinden 4.3 çalışma zamanı kütüphaneleri deterministik olarak çıkarılmaya devam eder (`build-offline.sh` betikleri için `/opt/tbsrc/tb-libs` dizini de `ops/migrate-to-43.sh` tarafından 4.3 kütüphaneleriyle yenilenir).
- **`ComponentType` 4.3 uyumu:** taban platform `4.4`'te eklenen `ComponentType.ANALYTICS` enum sabiti `4.3.1.9` API'sinde yer almadığından (`ENRICHMENT, FILTER, TRANSFORMATION, ACTION, EXTERNAL, FLOW`), gelen telemetri mesajını türetilmiş anomali alanlarına dönüştüren `AnomalyDetectionNode` düğümünün bileşen türü `ComponentType.TRANSFORMATION` olarak güncellenmiştir.

