# Anti-slop depo incelemesi

Görev metnindeki 31 depo GitHub API'si (`gh api repos/...`) ile 19.12.2026'da kontrol edildi. Hiçbir depodan betik çalıştırılmadı, hiçbiri uygulamaya bağımlılık olarak eklenmedi, hiçbir dosya depoya kopyalanmadı.

## İçeriği okunup uygulananlar

| Depo | Commit | Okunan | Uygulanan |
|---|---|---|---|
| yucezerey/turkish-anti-ai-skill | 2abf2ffbba | SKILL.md | Türkçe metinlerde "-mAktAdIr" kalıbından, üçlü sıralama alışkanlığından, pazarlama sözcüklerinden ve uzun tireden kaçınma |
| durmazoguzhan/turkish-humanify | debe15f8bc | SKILL.md | Kısa, doğrudan, işlevsel arayüz metni; edilgen ve dolgu ifadeleri azaltma |
| jhuse25/anti-slop-design-skills (antislop-web) | cf80583a27 | SKILL.md | Gradyan, cam efekti, kart duvarı, dönen yükleme simgesi, sahte istatistik yok; tek vurgu rengi; tablolar ve düz formlar |
| hardikpandya/stop-slop | 8da1f03018 | SKILL.md | Belgelerde gereksiz giriş ve özet cümlelerini çıkarma, iddiayı ölçümle verme |

## İndirilip okunmayanlar

adeoyewole028/hallmark-design-skills (dcd6ac64b4) ve blader/humanizer (a7d8ee075f) SKILL.md dosyaları indirildi ama okunmadı; bunlardan bir kural uygulanmadı.

## Yalnız erişim ve üst veri kontrolü yapılanlar

Bu depoların içeriği okunmadı. Tablo GitHub API'sinden alınan varsayılan dal, lisans, son push tarihi ve HEAD commit'ini gösterir.

| Depo | Dal | Lisans | Son push | HEAD |
|---|---|---|---|---|
| petergyang/no-ai-slop | main | MIT | 2026-09-02 | 000650b156 |
| conorbronsdon/avoid-ai-writing | main | MIT | 2026-12-19 | e65f9c29fc |
| kimhons/humanize | main | NOASSERTION | 2026-05-08 | 6ea4a2aa4b |
| wpgaurav/claude-code-skills | master | MIT | 2026-12-15 | bb612b5d62 |
| westonhancock/unslop | main | MIT | 2026-10-13 | fc3ee0b270 |
| SalZaki/antislop | main | MIT | 2026-06-27 | b9c5b74dab |
| WolfurX/humanizer | main | NOASSERTION | 2026-11-26 | e7531d7b9f |
| AshwinSathian/humanize-writing-skill | main | MIT | 2026-11-30 | b28a65f954 |
| hurryingauto3/master-humanizer | main | MIT | 2026-08-05 | 542c2c5a22 |
| janus-tiu/pdf-design-skills | main | MIT | 2026-07-09 | 831fd1818f |
| nzeribe/claude-typeset | main | MIT | 2026-09-18 | 244dab076e |
| jamditis/claude-skills-journalism | master | MIT | 2026-12-09 | a3571988d7 |
| Julien339/pdf-builder-skill | master | MIT | 2026-07-24 | 699d275513 |
| PlayQodeX/report-skill | main | MIT | 2026-07-13 | 0508425ad2 |
| thtskaran/claude-skills | master | MIT | 2026-06-02 | e66e58c772 |
| anthropics/skills | main | API lisans bilgisi döndürmedi | 2026-12-17 | c82f95bc9d |
| K-Dense-AI/claude-scientific-writer | main | MIT | 2026-11-11 | 9820740d25 |
| ChanMeng666/academic-paper-review-skill | main | MIT | 2026-11-06 | acfef29c52 |
| dsatory/claude-sciencing | main | MIT | 2026-04-08 | 61f8467a8e |
| vale-cli/vale | v3 | MIT | 2026-12-19 | 818800f2a2 |
| Kozea/WeasyPrint | main | BSD-3-Clause | 2026-12-19 | 99a3b87b26 |
| typst/typst | main | Apache-2.0 | 2026-12-14 | 1af45c6794 |
| pikepdf/pikepdf | main | MPL-2.0 | 2026-12-18 | eb5e02c8c8 |
| qpdf/qpdf | main | Apache-2.0 | 2026-12-14 | 004d625cca |

## Erişilemeyen

| Depo | Sonuç |
|---|---|
| Cuuper22/anti-slop-design | 404 Not Found. Depo silinmiş, adı değişmiş veya özel olabilir. |

Toplam: 31 depo, 30 erişilebilir, 1 erişilemedi; 4'ünün içeriği okunup uygulandı.
