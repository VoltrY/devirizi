# Devirİzi Tasarım Sistemi

Devirİzi bir **dijital kayıt defteri ve devir kontrol merkezi**dir. Arayüz; kimin neden sorumlu olduğunu, sorumluluğun kime geçtiğini ve bu geçişin hangi kontrollerle doğrulandığını okunaklı biçimde göstermek için vardır. Görsel karakteri süs öğeleri değil; kayıt satırları, sorumluluk zinciri ve zaman damgalı geçmiş belirler.

## 1. İlkeler

1. **Kayıt önce gelir.** Ana yüzey tablolar, tanım listeleri ve zaman çizelgeleridir. Kart yalnızca gerçekten ayrı bir bağlam olduğunda kullanılır.
2. **Durum rengi anlam taşır.** Yeşil, sarı, kırmızı yalnızca gerçek durum bildirir: onaylandı, bekliyor/orta risk, eksik/gecikmiş/yüksek risk. Dekoratif renk kullanılmaz.
3. **Her bilgi bir kaynağa bağlanır.** Varlık, proje, kişi ve devir adları tıklanabilir bağlantıdır; kullanıcı ilişkiyi zincir boyunca izleyebilir.
4. **Neden görünür.** Risk puanı gerekçeleriyle, kapanış engeli eksik kontrol listesiyle, eksik bildirimi gerekçesiyle gösterilir.
5. **İnsan beyanı açıkça etiketlenir.** Sistem üçüncü taraf erişimini kaldırmaz; BT kontrolü "manuel beyan" olarak adlandırılır.

## 2. Renk belirteçleri

| Belirteç | Değer | Kullanım |
|---|---|---|
| `--bg` | `#F5F5F1` | Uygulama arka planı (kırık beyaz) |
| `--surface` | `#FFFFFF` | Tablo, panel, form yüzeyi |
| `--surface-muted` | `#FAFAF7` | Tablo başlığı, satır vurgusu, salt okunur alan |
| `--ink` | `#202421` | Ana metin |
| `--ink-2` | `#727871` | İkincil metin, etiketler |
| `--ink-3` | `#9CA19A` | Pasif metin, yer tutucu |
| `--line` | `#E0E3DD` | Çizgi ve ayrımlar |
| `--line-strong` | `#C9CEC6` | Form kenarı, odak dışı kontrol |
| `--brand` | `#244B3B` | Marka ve birincil aksiyon (koyu orman yeşili) |
| `--brand-hover` | `#1B3A2D` | Birincil aksiyon üzerine gelme |
| `--brand-tint` | `#E8EFEA` | Seçili gezinme öğesi, seçili satır |
| `--ok` / `--ok-tint` | `#2F6B3F` / `#E6F0E7` | Onaylandı, kapalı, düşük risk |
| `--warn` / `--warn-tint` | `#8A5A00` / `#FBF1DC` | Bekliyor, orta risk, yaklaşan tarih |
| `--danger` / `--danger-tint` | `#A1301F` / `#F8E6E2` | Eksik, gecikmiş, yüksek risk, hata |
| `--info` / `--info-tint` | `#2D5873` / `#E5EEF3` | Teslim edildi (karar bekleniyor) |

Mor, mavi-mor geçişler, gradient, cam efekti ve parlama kullanılmaz.

## 3. Tipografi

- **Geist Sans**: tüm arayüz metni. Gövde 13.5px / 20px; tablo 13px; etiket 12px.
- **Geist Mono**: yalnızca kayıt kimlikleri (`VRL-0007`, `DVR-2026-001`), tarih-saat damgaları ve hesap e-postaları. Uzun metinde kullanılmaz.
- Sayısal değerler `font-variant-numeric: tabular-nums` ile hizalanır.
- Başlık ölçeği: sayfa başlığı 20px/600, bölüm başlığı 14px/600, alt başlık 12px/500 büyük harf değil.
- Pazarlama sloganı yoktur. Sayfa başlığı ne olduğunu söyler: "Dijital Varlıklar", "DVR-2026-001 · Yönetim dönemi devri".

## 4. Boşluk, sınır ve köşe

- 4px tabanlı ölçek: 4, 8, 12, 16, 24, 32.
- Köşe yarıçapı: kontroller 6px, paneller 8px. Rozet ve durum etiketi 4px. Büyük yuvarlak kart yok.
- Sınırlar 1px `--line`. Gölge yalnızca açılır menü ve diyalogda (`0 8px 24px rgb(32 36 33 / .10)`).
- Tablo satır yüksekliği 40px; yoğun tablo 36px. Hücre iç boşluğu 12px yatay.

## 5. Yerleşim

- **Sol gezinme 220px.** Üstte Devirİzi işareti ve kurum seçici; ortada dokuz bölüm; altta aktif kullanıcı, rol ve çıkış.
- **Üst şerit 52px.** Breadcrumb, bağlamsal arama (yalnızca aranabilir sayfalarda), sayfanın ana aksiyonu.
- **İçerik genişliği** en fazla 1240px; detay sayfaları sol ana sütun + 320px sağ bilgi sütunu.
- **390px mobil:** gezinme üst çubuktaki menü düğmesiyle açılan çekmeceye dönüşür; tablolar önemli sütunları koruyup diğerlerini satır altına alır; detay sütunları alt alta dizilir. Yatay sayfa kaydırması yoktur.

## 6. Bileşenler

| Bileşen | Kural |
|---|---|
| Tablo | Başlık satırı `--surface-muted`, 12px `--ink-2`. Sıralanabilir sütunda ok işareti. Satır tıklanınca detay. |
| Tanım listesi | Etiket solda 140px `--ink-2`, değer sağda. Detay sayfalarının ana yapısı. |
| Durum etiketi | Nokta + metin. Renkli zemin yalnızca kritik durumlarda (Eksik, Gecikmiş, Yüksek). |
| Risk göstergesi | Sayı (tabular) + düzey. Detayda gerekçe satırları ve her satırın puan katkısı. |
| Kontrol satırı | Kontrol adı · yapan kişi · zaman damgası · durum. Eksik kontrol açıkça "Bekleniyor" yazar. |
| Sorumluluk zinciri | Devreden → devralan iki sütunlu şerit; ortada aktarım çizgisi. |
| Zaman çizelgesi | Dikey ince çizgi, olay başına bir satır, mono zaman damgası. |
| Buton | Birincil: `--brand` zemin, beyaz metin. İkincil: beyaz zemin, `--line-strong` kenar. Tehlikeli: `--danger` metin. Yükseklik 32px. |
| Form | Etiket üstte, yardım metni altta, hata kırmızı metin + kenar. Zorunlu alan işaretlenir. |
| Diyalog | En fazla 520px, başlık + açıklama + form + aksiyonlar sağda. |

## 7. Durumlar

Her sayfa dört durumu ayrı tasarlar:

- **Yükleniyor:** gerçek tablo iskeletiyle aynı ölçülerde soluk satırlar; döner simge yok.
- **Boş:** neyin boş olduğu ve yapılabilecek tek gerçek aksiyon ("Henüz devir paketi yok · Yeni devir").
- **Hata:** sunucunun döndürdüğü açıklama + "Tekrar dene". Başarısız yazma başarılı gibi gösterilmez.
- **Yetkisiz:** hangi rolün gerektiği ve kimden istenebileceği. Başka kurum kaydı için "bulunamadı" gösterilir (varlığı ifşa edilmez).

## 8. Logo

Birbirine bağlanan iki kayıt çizgisi: üstteki çizgi devredeni, alttaki devralanı temsil eder; dikey bağlantı aktarımı, alt çizginin sonundaki nokta doğrulamayı gösterir. Tek renk (`--brand`), 20px ızgarada 2px çizgi. Kaynak: `frontend/src/components/Logo.tsx`, `frontend/public/favicon.svg`.

## 9. Yasaklar

Mor-mavi gradient, glassmorphism, büyük yuvarlatılmış kartlar, her bilgiyi kutuya koymak, renkli ikon zeminleri, işlevsiz rozet, parlayan animasyon, emoji, anlamsız grafik, sahte istatistik, pazarlama sloganı, işlevsiz buton. Grafik yalnızca gerçek bir veri ilişkisini (örn. paket içindeki kontrol ilerlemesi) gösterdiğinde kullanılır.

## 10. Metin dili

Türkçe, kısa ve işlem odaklı. "Teslim beyanı ver", "Eksik bildir", "Erişimin kaldırıldığını onayla (manuel)". Tarih biçimi `30.11.2026`, saatli kayıt `30.11.2026 14:05`. Durum adları sabit: Bekliyor, Teslim Edildi, Eksik, Onaylandı; paket: Açık, Kapalı, Gecikmiş (türetilmiş gösterge).
