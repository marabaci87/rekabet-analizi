# Reebok Rekabet Analizi

Reebok XML feed'indeki ürünleri Trendyol, Hepsiburada, N11 ve Amazon'da:
1. **Fiyat ve satıcı** açısından (yetkisiz/ucuz satıcılar, buy-box) karşılaştırır,
2. **Görsel benzerlik** ile rakip markaların çok satanları arasındaki benzer ürünleri bulur.

Sonuçlar filtrelenebilir bir dashboard ve Excel olarak `outputs/` klasörüne yazılır.

## Klasörler
| Klasör | İçerik |
|---|---|
| `config/` | Ayarlar: rakip markalar, yetkili satıcılar, pilot model listeleri |
| `src/rekabet/` | Kodlar |
| `data/raw/<tarih>/` | Günlük ham veriler (feed, tarama çıktıları) |
| `data/processed/` | Temizlenmiş tablolar |
| `data/images/` | İndirilen ürün görselleri |
| `outputs/` | Dashboard ve Excel çıktıları |
| `logs/` | Çalışma kayıtları |

## Ayarları değiştirmek
- **Rakip marka eklemek:** `config/competitors.yaml` dosyasına yeni bir `- name:` satırı ekleyin.
- **Yetkili satıcı:** `config/authorized_sellers.yaml`.
- **Kapsam (10 / 100 / tüm ürünler):** `config/settings.yaml` içindeki `scope` değeri (`pilot1`, `pilot2`, `all`).

## Çalıştırma (Windows)
`calistir.bat` dosyasına çift tıklayın. İlk çalıştırmada gerekli Python paketleri kurulur.
Tarama sırasında bilgisayarınızda ayrı bir Chrome penceresi açılır; kapatmayın. Bir site güvenlik
doğrulaması (captcha) gösterirse pencerede siz çözebilirsiniz, 90 saniye içinde çözülmezse o sayfa atlanır
ve raporun "Tarama Kaydi" sayfasında `blocked` olarak görünür.

Tek tek çalıştırmak için (klasörde, `.venv\Scripts\activate` sonrası, `set PYTHONPATH=src`):
- `python -m rekabet.feed` — feed'i indirir, kapsamdaki modelleri seçer
- `python -m rekabet.prices` — pazaryeri taraması (`--marketplace trendyol --limit 2` ile deneme)
- `python -m rekabet.competitors` — rakip çok satanlar + görsel benzerlik (`--skip-scrape` ile sadece benzerlik)
- `python -m rekabet.report` — son taramadan fiyat raporunu yeniden üretir
- `python -m rekabet.dashboard --open` — dashboard'u üretir ve tarayıcıda açar

## Sadece dashboard'u yenilemek
`dashboard_ac.bat` tarama yapmadan son verilerle dashboard'u üretip açar.

## Amazon
Amazon.com.tr otomatik sayfa erişimine izin vermediği için şimdilik kapsam dışında. Resmi yol Amazon'un
ürün API'leri (Product Advertising API / SP-API); pilot sonrası değerlendirilecek.

## Adımlar
1. Feed okuma ve pilot seçimi — `python -m rekabet.feed`  ✅
2. Pazaryeri fiyat/satıcı taraması — `python -m rekabet.prices` (Trendyol, Hepsiburada, N11)  ✅
3. Görsel benzerlik — `python -m rekabet.competitors` (CLIP modeli bilgisayarda yerel çalışır)  ✅
4. Dashboard — `python -m rekabet.dashboard --open` → `outputs/dashboard.html` (her tabloda "Excel'e aktar")  ✅
