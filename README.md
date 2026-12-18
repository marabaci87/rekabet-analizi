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

## Adımlar
1. Feed okuma ve pilot seçimi — `python -m rekabet.feed`  ✅
2. Pazaryeri fiyat/satıcı taraması — yakında
3. Görsel benzerlik — yakında
4. Dashboard ve Excel — yakında
