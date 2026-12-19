# Kararlar ve belgelerden farklar

Belgeler çeliştiğinde Yazılım İsterleri Raporu v1.2 (SRS) esas alındı. Aşağıdaki her madde bir kararı, gerekçesini ve hangi belgeden ayrıldığını yazar.

## Kapsam

**1. Proje bilgisi devri maddesi.** SRS sınıf modeli (Şekil 8) "her devir maddesi tek varlığa bağlıdır" der. TEYDEB raporu ise paketin "varlıkları ve proje kayıtlarını" topladığını ve kapanışın "proje bilgisinin kabulüne" bağlandığını söyler; görev metni de projenin bilgisinin yeni sorumluya devredilmesini istiyor. Bu yüzden maddeye isteğe bağlı `project_id` eklendi (`asset_id` veya `project_id`, ikisinden biri zorunlu, veritabanı kısıtı `ck_item_asset_or_project`).
- Proje maddesi yalnız teslim ve devralan doğrulaması ister. BT ve denetçi onayı dış hesap erişimiyle ilgili olduğu için proje maddesinde istenmez.
- Teslim anında projenin aşaması, sorumlusu, açık işleri, kararları, tarihleri ve bağlantıları onay kaydına JSON olarak saklanır. PDF raporu bu kaydı basar.
- Teslimden sonra proje bilgisi değişirse madde Bekliyor'a döner, revizyon artar, teslim ve kabul geçersiz olur. Devralan değişmiş bilgiyi kabul etmemiş olur.
- Kapanışta proje sorumluluğu, yalnız devreden kişi projenin sorumlusuysa devralana geçer.

**2. Proje yöneticisi rolü.** SRS aktör listesinde ve UC-03/04/05'te "Proje yöneticisi" var, ilk kodda rol yoktu. `manager` rolü eklendi: proje, varlık ve paket oluşturup düzenler; üye yönetemez, paket kapatamaz, denetim geçmişini görmez (UC-11 ve UC-12 kurum yöneticisi ve denetçiye aittir).

**3. Ekip üyesinin görünürlüğü.** İ-03 nesne izni ister. Ekip üyesi bütün envanteri görmez: kendi sorumlu olduğu varlıklar, taraf olduğu paketlerdeki varlıklar ve bunlarla ilişkili projeler. Başka üyenin kişi görünümünü açamaz. Diğer roller kurumun bütün envanterini görür.

**4. BT onayı devralan doğrulamasından sonra.** SRS aktivite diyagramı (Şekil 9) sırayı "devralan kabul eder → BT manuel erişim onayı → gerekirse denetçi" olarak verir. İlk kod BT ve denetçi onayını kabulden önce de alıyordu. Sunucu artık sırayı zorunlu tutar (409 `acceptance_required`, `checks_required`).

**5. Gecikme bildirimi istek anında üretilir.** Arka plan işçisi (Celery, cron) eklenmedi. Genel bakış veya bildirimler ekranı açıldığında son tarihi geçmiş paketler için bildirim bir kez oluşturulur (tekilleştirme anahtarıyla). Bekleyen e-postalar da aynı anda gönderilir. Kimse uygulamayı açmazsa bildirim gecikir; bu OPEN_ISSUES'ta yazılı.

**6. Varlık-proje çoklu bağı kaldırıldı.** İlk şemada kullanılmayan `asset_project_links` tablosu vardı. SRS her varlığı tek projeye bağlar; tablo migration 0003'te kaldırıldı.

**7. Kaldırılan uçlar.** Arayüzde karşılığı olmayan ve SRS'te istenmeyen uçlar kaldırıldı: parola değiştirme, oturum listesi, ayrı kapanış ön kontrolü (paket detayı engelleri zaten döndürür), kurum adı düzenleme. İlk kurulum için `app.create_org` komutu eklendi; üretimde demo verisi yüklenmediğinden başka bir yol yoktu.

**8. Yenileme tarihi.** İ-05b "varsa giriş e-postasını ve yenileme tarihini" ister; ilk şemada yenileme tarihi yoktu. `assets.renewal_date` eklendi. Riske etki etmez, çünkü İ-16a'da ölçüt değildir.

## Belgeler arası çelişkiler

**TEYDEB İ-21.** TEYDEB raporu İ-21'i "API davranışı ve ortak doğrulama kuralları" olarak sınıflar. SRS v1.2'de İ-21 "üçüncü taraf erişim onaylarını insan beyanı olarak etiketleme"dir. SRS esas alındı; API davranışı A-02 kapsamında karşılandı.

**Kod planı (DevirIzi_Kod_Plani.md).** Plan `repositories`, `schemas`, `core` katmanları ve `app/(workspace)` klasör yapısı öngörür. Dört kişilik ekibin okuyabilmesi için daha düz bir yapı seçildi: `routes` (HTTP), `services` (devir kuralı, risk, bildirim, PDF, denetim), `models`, `views` (yanıt biçimi). Ayrı depo veya fabrika katmanı yok. Plan dosyası kaynak belge olduğu için değiştirilmedi.

## Enterprise Architect diyagramlarıyla farklar

EA dosyaları depoda yok; diyagramlar yalnız SRS PDF'inde (sayfa 6, 15, 16, 17). Uygulama ile farklar:

| Diyagram | Fark |
|---|---|
| Şekil 4 use-case | Uygulama aynı 14 kullanım durumunu karşılar. Ek olarak proje bilgisi devri UC-05/06/07 içinde yer alır. |
| Şekil 8 sınıf modeli | `Organization.id`, `User.id` UUID çizilmiş; uygulamada tamsayı. `Project.openWork: Text` tek alan çizilmiş; uygulamada ayrı `ProjectEntry` tablosu (iş, karar, tarih, bağlantı). `HandoverItem` tek varlığa bağlı çizilmiş; uygulamada varlık veya proje. `Approval.valid: Boolean` yerine `invalidated_at` zamanı ve `revision`. `Asset.accessLevel: String` yerine `privileged: Boolean` (SRS risk kuralı yalnız ayrıcalıklı/değil ayrımını kullanır). Diyagramda olmayan `Notification`, `UserSession`, `ProjectEntry` tabloları var. |
| Şekil 9 aktivite | Akış aynı. Proje maddesinde "BT: manuel erişim onayı" ve "Denetçi: ek onay" adımları atlanır. |
| Şekil 10 sekans | Aynı: yetki denetimi ve satır kilidi, 409 eksik kontrol listesi veya tek transaction ile kapanış. |

## Tasarım

**Renk karşıtlığı.** DESIGN.md'deki ikincil metin rengi `--ink-2: #727871`, kırık beyaz zeminde 4,14:1 ve tablo başlığı zemininde 4,33:1 ile WCAG AA'nın (4,5:1) altında kalıyordu. `#5F655E`'ye koyulaştırıldı (beyazda 5,98:1, zeminde 5,47:1). `--ink-3` (2,6:1) metin için kullanılmıyor, yalnız çizgi ve pasif öğede. Diğer renkler değişmedi.

**Logo.** Sunumdaki logo görseli (`DevirIzi_Gorsel_Sunum.pptx` içindeki ilk görsel) `frontend/public/logo.png` olarak kopyalandı, simge dosyaları ondan kırpıldı. Sunum dosyasına dokunulmadı.

**Yükleme durumu.** Dönen simge yerine tablonun içinde "Yükleniyor…" satırı gösterilir; sayfa yerleşimi veri gelince kaymaz.
