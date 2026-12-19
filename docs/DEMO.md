# Canlı demo adımları

Hazırlık: `docker compose up -d --build`, ardından demo verisini sıfırlayın:

```sh
docker compose exec api python -m app.seed --reset
```

Tarayıcıda http://127.0.0.1:3000 açın. Bütün demo hesaplarının parolası `Demo1234!`. Kullanıcı değiştirmek için sol alttaki **Çıkış**'ı kullanın. Bu adımların tamamı `frontend/e2e/scenario1.spec.ts` ve `scenario2.spec.ts` içinde otomatik olarak da çalıştırılır.

## Senaryo 1: eksik bildirimi, engellenen kapanış ve başarılı devir

Paket: **DVR-YYYY-002 · 2026–2027 yönetim dönemi devri** (Ece Yıldız → Mert Aydın). Maddeler: kurumsal e-posta hesabı, Instagram hesabı (yüksek risk, denetçi onayı zorunlu), İletişim ve Sosyal Medya projesinin bilgisi.

1. **ece@kkyt.example** ile girin. Devir paketleri → DVR-…-002. Üç madde için **Teslim beyanı ver** → Onayla. Proje maddesinde "Teslim edilen proje bilgisi" açılır: aşama, açık işler, kararlar, tarihler, bağlantılar.
2. **mert@kkyt.example** ile girin. E-posta ve proje maddesinde **Teslimi doğrula**. Instagram maddesinde **Eksik bildir**, gerekçe: "İki adımlı doğrulama kodları teslim edilmedi".
3. **deniz@kkyt.example** ile girin. Paketin üstünde "Kapatılamaz." kutusu eksik kontrolleri sayar, **Paketi kapat** pasiftir. Risk: Instagram maddesi eksik bildirimiyle 100 puana çıkar.
4. **ece** ile girin. Instagram maddesinde **Düzeltip yeniden teslim et**, açıklama: "Yedek kodlar mühürlü zarfla teslim edildi". Revizyon 2 olur, önceki onaylar geçersizdir.
5. **mert**: Instagram için **Teslimi doğrula**.
6. **selin@kkyt.example** (BT): e-posta ve Instagram için **Erişimin kaldırıldığını onayla (manuel)**. Formdaki not bunun bir insan beyanı olduğunu söyler. Proje maddesinde BT onayı gerekmez.
7. **can@kkyt.example** (denetçi): Instagram için **Denetçi onayı ver**.
8. **deniz**: engel kalmamıştır. **Paketi kapat** → onaylayın. Birincil sorumluluklar ve proje sorumluluğu Mert'e geçer. **PDF raporu** ile Türkçe rapor iner.
9. Dijital varlıklar listesinde Instagram'ın birincil sorumlusu Mert Aydın, Projeler listesinde İletişim ve Sosyal Medya'nın sorumlusu Mert Aydın görünür. Denetim geçmişinde her adım kişi ve zamanıyla listelenir.

## Senaryo 2: gecikmiş paket ve riskli varlıklar

1. **deniz** ile girin. Genel bakışta "Gecikmiş devir: 1", paket listesinde "Gecikmiş (5 gün)".
2. Paket **DVR-YYYY-001 · Bahar Hackathonu dosya ve hesap devri** (Ece → Ada): "Etkinlik bilet sistemi hesabı" maddesi eksik bildirilmiş, kapatılamaz.
3. Bildirimler: gecikme bildirimi ve e-posta durumu.
4. Dijital varlıklar → Risk: Yüksek filtresi. Bir varlığı açın: risk tablosu hangi ölçütün kaç puan eklediğini gösterir.

## Yetki ve izolasyon gösterimi

- **mert** ile girin: Denetim geçmişi menüde yoktur, `/audit` adresi "Denetim geçmişini yalnızca yönetici ve denetçi görüntüleyebilir." hatası verir. Varlık listesinde yalnız kendi varlıkları ve atandığı paketteki varlıklar görünür.
- **selin** iki kurumda üyedir; sol üstteki kurum seçicisiyle Doğu Yakası Robotik Ekibi'ne geçince ana kurumun verisi görünmez.
