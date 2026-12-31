# Kullanım kılavuzu

## Giriş ve oturum

E-posta ve parolanızla girin. Oturum en çok 8 saat sürer; süre dolunca giriş sayfasına dönersiniz. Birden fazla kurumda üyeyseniz sol üstteki seçiciden kurum değiştirirsiniz. Ekranda yalnız seçili kurumun verisi görünür. Mobilde menü sağ üstteki **Menü** düğmesindedir.

## Roller

| Rol | Yapabildikleri |
|---|---|
| Kurum yöneticisi | Üye ekleme, rol değiştirme, pasifleştirme; proje, varlık ve paket işlemleri; paketi kapatma; PDF ve denetim geçmişi |
| Proje yöneticisi | Proje, varlık ve devir paketi oluşturma ve düzenleme |
| Ekip üyesi | Kendi varlıklarını, sorumlusu olduğu projeleri ve taraf olduğu paketleri görür. Sorumlusu olduğu projenin bilgisini günceller. Atandığı pakette teslim beyanı verir veya teslimi doğrular |
| BT sorumlusu | Devralan doğruladıktan sonra eski erişimin kaldırıldığını beyan eder |
| Danışman / denetçi | Yüksek riskli maddeye ek onay verir; PDF ve denetim geçmişini görür |

Yetkiler sunucuda denetlenir. Yetkiniz olmayan düğmeler görünmez; adres çubuğundan denenen işlem reddedilir ve denetim geçmişine yazılır.

## Genel bakış

Dört sayı: toplam varlık, açık devir, gecikmiş devir, yüksek riskli varlık. Altında sizin yapmanız gereken işler (**Bekleyen işlerim**), devam eden paketler ve yüksek riskli varlıklar gerekçesiyle listelenir.

## Entegrasyonlar

Soldaki menüden açılan sayfa, planlanan uygulamaları (Slack, Microsoft Teams, Jira ve diğerleri) kategorilere göre listeler. Bağlantılar henüz geliştirilmedi: düğmeler "Yakında" yazar ve dış servislere veri gönderilmez.

## Projeler

Proje listesinde aşama, sorumlu, açık iş sayısı ve en yakın kritik tarih görünür. Proje sayfasında dört bölüm var: açık işler, karar notları, kritik tarihler, doküman bağlantıları. Her bölümün altındaki düğmeyle kayıt eklenir. İşler onay kutusuyla tamamlandı işaretlenir. Bağlantılar yalnız http veya https adresi olabilir.

Proje sorumlusunu yalnız kurum yöneticisi veya proje yöneticisi değiştirir. Proje açık bir devir paketindeyse sorumlu değiştirilemez; sorumluluk paket kapanınca aktarılır.

## Dijital varlıklar

Arama kutusu ad, kod, platform ve e-postada arar. Tür, proje, sorumlu ve risk düzeyine göre filtrelenir. **Yeni varlık** formunda zorunlu alanlar `*` ile işaretlidir.

Notlar alanına parola, erişim anahtarı veya token yazmayın; parolaya benzeyen değer içeren kayıt reddedilir. Birincil sorumlu kendi varlığında yalnız platform, adres, giriş e-postası, tarihler ve notları değiştirebilir. **Bilgiler güncel, doğrula** düğmesi son doğrulama tarihini bugüne çeker.

### Risk puanı

| Ölçüt | Puan |
|---|---|
| Ayrıcalıklı (yönetici düzeyi) erişim | +30 |
| İkinci sorumlu yok | +20 |
| Hiç doğrulanmamış veya son doğrulama en az 90 gün önce | +20 |
| Açık devirde eksik bildirilmiş kontrol | +30 |

0-39 Düşük, 40-69 Orta, 70-100 Yüksek. Varlık sayfasındaki tablo hangi ölçütün uygulandığını gösterir.

## Devir paketi

1. **Oluşturma** (kurum veya proje yöneticisi): başlık, devreden, devralan, son tarih. Devredenin birincil sorumlu olduğu varlıklar listelenir; başka açık pakette olan varlık seçilemez ve nedeni yazılır. İsterseniz projenin bilgisini de pakete eklersiniz.
2. **Teslim** (devreden): her madde için **Teslim beyanı ver**. Proje maddesinde o anki proje bilgisi kaydedilir ve pakette "Teslim edilen proje bilgisi" altında görünür.
3. **Doğrulama** (devralan): **Teslimi doğrula** veya gerekçe yazarak **Eksik bildir** (en az 5 karakter). Onaylanmış maddeye de paket açıkken eksik bildirilebilir.
4. **Yeniden teslim** (devreden): eksik maddede **Düzeltip yeniden teslim et**, düzeltme açıklaması zorunlu. Revizyon numarası artar, önceki onaylar geçersiz olur.
5. **BT beyanı**: varlık maddelerinde, devralan doğruladıktan sonra. Bu bir insan beyanıdır; Devirİzi dış platformda işlem yapmaz.
6. **Denetçi onayı**: risk puanı pakette bir kez 70 ve üstüne çıkan maddede zorunludur. Puan sonradan düşse de paket kapanana kadar kalkmaz.
7. **Kapanış** (kurum yöneticisi): eksik kontrol varsa paketin üstünde "Kapatılamaz." kutusu eksikleri sayar ve düğme pasiftir. Kapanışta varlıkların birincil sorumluluğu devralana geçer. Devreden projenin sorumlusuysa proje sorumluluğu da devralana geçer. Kapalı paket değiştirilemez.
8. **PDF raporu**: kurum yöneticisi ve denetçi paket sayfasından indirir.

Son tarihi geçen açık paket **Gecikmiş** olarak gösterilir, ilgililere bir kez bildirim gider. Paket kendiliğinden kapanmaz.

## Bildirimler

Atama, teslim sonrası onay bekleme, eksik bildirimi ve gecikmede bildirim oluşur. E-posta sütunu gönderim durumunu gösterir; gönderilemeyen e-posta en çok 5 kez yeniden denenir. Bildirim tek tek veya toplu olarak okundu işaretlenir.

## Kurum ve üyeler

Kurum yöneticisi üye ekler (ilk parola en az 10 karakter, kişiye ayrı kanaldan iletilir), rol değiştirir, üyeyi pasifleştirir. Pasifleştirilen üyenin açık oturumları kapanır. Yönetici kendi rolünü düşüremez ve kendini pasifleştiremez. Üye adına tıklayınca kişinin projeleri, açık işleri, varlıkları ve devirleri tek sayfada görünür; ekip üyesi yalnız kendi sayfasını açabilir.

## Denetim geçmişi

Kurum yöneticisi ve denetçi görür. İşlem, kişi, sonuç ve tarih aralığına göre filtrelenir. Başarılı işlemlerin yanında engellenen ve reddedilen denemeler de kaydedilir. Kayıtlar veritabanı düzeyinde değiştirilemez ve silinemez.
