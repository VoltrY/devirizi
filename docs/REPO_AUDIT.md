# Depo denetimi

Başlangıç noktası: `b971dd7` (Backend: FastAPI API, PostgreSQL veri modeli, Alembic migration'ları ve demo seed).

## Başlangıçta olan

- `backend/`: FastAPI uygulaması, SQLAlchemy modelleri, 2 Alembic migration'ı (şema ve değiştirilemez denetim tablosu), demo seed, PDF fontları, `conftest.py`. Test dosyası yoktu.
- `DESIGN.md` (renk, tipografi, bileşen kuralları), `DevirIzi_Kod_Plani.md` (plan).
- Kökte izlenmeyen dosyalar: `DevirIzi_Claude_Master.md`, `DevirIzi_Gorsel_Sunum.pptx`, `sunum_v2.md`, üç PDF (fizibilite, isterler, TEYDEB; `.gitignore` ile dışarıda, kişisel bilgi içerir).

Başlangıç kontrolü: test imajı derlendi, migration'lar ve seed çalıştı, demo girişi 200 döndü, genel bakış sayıları (30 varlık, 2 açık, 1 gecikmiş, 5 yüksek risk) doğrulandı.

## Eksik olan

| Eksik | Yapılan |
|---|---|
| Arayüz yoktu | `frontend/` Next.js uygulaması, 10 ekran |
| Docker Compose ve Dockerfile yoktu | `compose.yaml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example` |
| Test yoktu | 116 backend, 10 Playwright testi |
| Proje bilgisi (aşama, açık iş, karar, tarih, bağlantı) ve proje devri yoktu | Migration 0003, `ProjectEntry`, proje maddesi |
| Proje yöneticisi rolü yoktu | `manager` rolü |
| Yenileme tarihi yoktu | `assets.renewal_date` |
| E-posta yeniden denemesi yoktu | `notifications.email_attempts`, en çok 5 deneme |
| BT ve denetçi onayı kabulden önce alınabiliyordu | Sıra sunucuda zorunlu |
| Üretim kurulumunda ilk yönetici oluşturulamıyordu | `app.create_org` |
| Yedek, geri yükleme, smoke, performans betiği yoktu | `scripts/` |
| README ve belgeler yoktu | `README.md`, `docs/` |

## Sadeleştirilen

- Kullanılmayan sabit listeleri ve `AssetProjectLink` modeli kaldırıldı.
- E-posta adaptör sınıfları iki düz fonksiyona indirildi (`write_to_outbox`, `send_smtp`).
- Arayüzde karşılığı olmayan uçlar kaldırıldı (parola değiştirme, oturum listesi, kapanış ön kontrolü, kurum adı düzenleme).
- Genel bakış yanıtı dört sayıya ve üç listeye indirildi.

## Korunan

Kurum kapsamı denetimi, CSRF ve origin kontrolü, Argon2id, oturum iptali, satır kilitleri, kısmi benzersiz indeksler, değiştirilemez denetim tetikleyicisi, tek transaction kapanış ve gizli değer reddi olduğu gibi kaldı.

## Bağımlılıklar

Backend: fastapi, uvicorn, sqlalchemy, alembic, psycopg, argon2-cffi, reportlab. Test: pytest, httpx, pypdf. Frontend: next, react, react-dom, geist. Geliştirme: typescript, eslint, eslint-config-next, @playwright/test, tip paketleri. Anti-slop depolarından hiçbiri bağımlılık olarak eklenmedi.
