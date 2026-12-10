# Kullanım envanteri (Görev C2)

Üretildi: 2026-12-03 23:12 +0300 · Kaynak: çalışan ThingsBoard CE (4.3.x) REST API'si, yalnızca okuma · Betik: `analiz/kullanim_envanteri.py` (tekrar çalıştırılabilir).

## Karar tablosu (ön envanter doğrulandı)

| Özellik | Ölçülen kanıt | Karar | Not |
|---|---|---|---|
| CoAP aktarımı | bu aktarımı kullanan profil/cihaz: 0 | KAPATILACAK | COAP_ENABLED=false, COAP_SERVER_ENABLED=false |
| LwM2M aktarımı | bu aktarımı kullanan profil/cihaz: 0 | KAPATILACAK | LWM2M_ENABLED=false |
| SNMP aktarımı | bu aktarımı kullanan profil/cihaz: 0 | KAPATILACAK | SNMP_ENABLED=false |
| Edge (uç örnekler) | edge sayısı: 0; EDGE türü kural zinciri: 1 (adlar: Edge Root Rule Chain) | KAPATILACAK | EDGES_ENABLED=false |
| OTA güncellemeleri | paket: 0, OTA atanmış profil: 0, cihaz: 0 | MENÜDEN GİZLENECEK | menü: Gelişmiş özellikler > OTA güncellemeleri |
| Sürüm kontrolü (git) | ayar: yok | MENÜDEN GİZLENECEK | menü: Gelişmiş özellikler > Sürüm kontrolü |
| Mobil uygulama merkezi | mobil uygulama kaydı: 0 | MENÜDEN GİZLENECEK | menü: Mobil uygulama merkezi |
| Ağ geçitleri | ağ geçidi işaretli cihaz: 0 | MENÜDEN GİZLENECEK | menü: Ağ geçitleri |
| Geofencing CF türü | GEOFENCING türü CF sayısı: 0 | MENÜDEN GİZLENECEK | CF tür seçicisinden GEOFENCING çıkarılır |
| Propagation CF türü | PROPAGATION türü CF sayısı: 0 | MENÜDEN GİZLENECEK | CF tür seçicisinden PROPAGATION çıkarılır |
| AI models ayarı ve AI request düğümü | AI modeli: 0, AI düğümü kullanan: 0 | AÇIK KALACAK (G3'te kullanılabilir) | gizlenmez |
| Bildirim merkezi | kural: 9, hedef: 4 | AÇIK KALACAK | gizlenmez |
| HTTP/MQTT aktarımı | cihaz aktarım türü: DEFAULT=226 | AÇIK KALACAK (kullanılıyor) | gizlenmez |
| Kendi kural düğümlerimiz | AnomalyDetectionNode / TelegramNode zincirlerde: var | AÇIK KALACAK (kullanılıyor) | gizlenmez |
| Calculated fields | ALARM=9, RELATED_ENTITIES_AGGREGATION=3, SCRIPT=1 | AÇIK KALACAK (kullanılıyor) | gizlenmez |

## Ham sayılar

### Varlıklar

| Ölçü | Sayı |
|---|---|
| Cihaz | 226 |
| Varlık (asset) | 4 |
| Cihaz profili | 10 |
| Pano | 6 |
| Kural zinciri (CORE) | 6 |
| Kural zinciri (EDGE) | 1 |
| Kural düğümü (toplam) | 28 |
| Widget (toplam) | 49 |
| OTA paketi | 0 |
| Edge örneği | 0 |
| Ağ geçidi cihazı | 0 |
| AI modeli | 0 |
| Bildirim kuralı | 9 |
| Bildirim hedefi | 4 |

### Kural zincirlerindeki düğüm türleri

| Düğüm türü (paket) | Adet |
|---|---|
| TbMsgTimeseriesNode  (telemetry) | 7 |
| TbMsgTypeSwitchNode  (filter) | 6 |
| AnomalyDetectionNode  (com.ttyt.rule.analytics) | 4 |
| TbLogNode  (action) | 4 |
| TbMsgAttributesNode  (telemetry) | 2 |
| TbSendRPCRequestNode  (rpc) | 2 |
| TelegramNode  (com.ttyt.rule.notification) | 2 |
| TbJsFilterNode  (filter) | 1 |

Zincir başına düğüm sayısı: Campus K1 chain=6, K1 anomaly chain=4, Load min chain=2, Root Rule Chain=6, Telegram alert chain=4, Thermostat=6

### Panolardaki widget paketleri

| Widget paketi | Adet |
|---|---|
| system.cards | 27 |
| system | 7 |
| system.charts | 7 |
| tenant | 4 |
| system.alarm_widgets | 3 |
| system.input_widgets | 1 |

Widget türleri: `system.cards.entities_table`×11, `system.cards.html_value_card`×8, `system.charts.basic_timeseries`×7, `system.cards.value_card`×5, `system.time_series_chart`×4, `system.alarm_widgets.alarms_table`×3, `system.cards.timeseries_table`×3, `system.map`×3, `tenant.capstone_anomaly_timeline`×3, `system.input_widgets.update_multiple_attributes`×1, `tenant.ttyt_sor_widget`×1

Panolar: Akıllı Kampüs, Firmware, Platform İzleme, Rule Engine Statistics, Software, Thermostats

### Calculated field türleri

| CF türü | Adet |
|---|---|
| ALARM | 9 |
| RELATED_ENTITIES_AGGREGATION | 3 |
| SCRIPT | 1 |

Toplama yöntemi: GET /api/calculatedField/{entityType}/{id}, varlık ve profil başına (ALARM için &type=ALARM)

CF listesi: ASSET_PROFILE: Building / Building power (sum of meters) (RELATED_ENTITIES_AGGREGATION); ASSET_PROFILE: Building / Building water flow (sum of meters) (RELATED_ENTITIES_AGGREGATION); ASSET_PROFILE: Campus / Campus power (sum of buildings) (RELATED_ENTITIES_AGGREGATION); DEVICE_PROFILE: campus-energy-meter / Power anomaly (K1) (ALARM); DEVICE_PROFILE: campus-env-sensor / High CO2 (ALARM); DEVICE_PROFILE: campus-env-sensor / Temperature anomaly (K1) (ALARM); DEVICE_PROFILE: campus-water-meter / Water flow anomaly (K1) (ALARM); DEVICE_PROFILE: capstone-anomaly / K0 anomaly score (SCRIPT); DEVICE_PROFILE: capstone-anomaly / Temperature anomaly K0 (ALARM); DEVICE_PROFILE: capstone-platform-monitor / Kural motoru yavaş (ALARM); DEVICE_PROFILE: capstone-platform-monitor / Platform heap yüksek (ALARM); DEVICE_PROFILE: thermostat / High Temperature (ALARM); DEVICE_PROFILE: thermostat / Low Humidity (ALARM)

### Alarm kuralları

| Kaynak | Sayı |
|---|---|
| Cihaz profili alarm kuralı (profileData.alarms) | 0 |
| ALARM türü calculated field | 9 |
| Toplam | 9 |

### Aktarım protokolleri

Cihaz profillerinde `transportType`: DEFAULT=10

Cihazlarda aktarım yapılandırma türü: DEFAULT=226

Varsayılan/MQTT dışı aktarım kullanan profil ya da cihaz: yok

Cihaz profilleri: campus-energy-meter, campus-env-sensor, campus-water-meter, capstone-anomaly, capstone-anomaly-k1, capstone-load-min, capstone-platform-monitor, capstone-telegram, default, thermostat

