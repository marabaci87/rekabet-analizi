import pandas as pd

from rekabet.match import classify_match, is_candidate, search_queries, title_score
from rekabet.prices import build_rows
from rekabet.report import add_authorized_comparison, summarize, write_price_report

MODEL = {"conf_sku": "000000000101553490", "title": "Reebok CLUB C REVENGE Beyaz Unisex Sneaker",
         "model": "CLUB C REVENGE", "color": "Beyaz", "category": "Ayakkabı>Sneaker",
         "barcodes": "4066756409289|4066756409463", "ref_price": 5499.99}

# Trendyol'daki gerçek bir ilandan (2026-12-18) kısaltılmış örnek
PRODUCT = {"title": "Reebok CLUB C REVENGE Unısex Spor Ayakkabı", "brand": "Reebok", "product_code": "ID5001",
           "barcodes": ["4066756409463", "4066756409333"], "images": ["https://img/1.jpg"],
           "rating": 4.0, "rating_count": 266, "favorite_count": 12805,
           "sellers": [
               {"seller": "BOYNER", "seller_id": "528", "list_price": 2499.99, "final_price": 2499.99, "is_buybox": True, "in_stock": True},
               {"seller": "Sporline", "seller_id": "1", "list_price": 2919.8, "final_price": 2919.8, "is_buybox": False, "in_stock": True},
               {"seller": "Reebok", "seller_id": "2", "list_price": 5499.99, "final_price": 5499.99, "is_buybox": False, "in_stock": True},
           ]}


def test_search_queries_start_with_barcodes():
    assert search_queries(MODEL) == ["4066756409289", "4066756409463", "Reebok CLUB C REVENGE Beyaz"]


def test_barcode_match_is_certain():
    assert classify_match(MODEL, PRODUCT) == ("barkod", 1.0)


def test_name_match_needs_model_and_color():
    p = {**PRODUCT, "barcodes": [], "title": "Reebok Club C Revenge Beyaz Sneaker"}
    assert classify_match(MODEL, p)[0] == "isim"
    assert classify_match(MODEL, {**p, "title": "Reebok Club C Revenge Siyah"})[0] == "yok"
    assert classify_match(MODEL, {**p, "title": "Nike Club C Revenge Beyaz", "brand": "Nike"})[0] == "yok"


def test_candidate_filter():
    assert is_candidate(MODEL, {"brand": "Reebok", "name": "CLUB C REVENGE Unısex Spor Ayakkabı"})
    assert not is_candidate(MODEL, {"brand": "Reebok", "name": "Classic Leather Beyaz"})
    assert not is_candidate(MODEL, {"brand": "Reebok", "name": "Club C 85 Vintage"})


def test_rows_flag_unauthorized_and_cheaper_sellers():
    rows = pd.DataFrame(build_rows(MODEL, "trendyol", "https://x", PRODUCT, "barkod", 1.0, "2026-12-18"))
    boyner = rows.set_index("satici").loc["BOYNER"]
    assert boyner["buybox"] and not boyner["yetkili_satici"] and boyner["bizden_ucuz"]
    assert boyner["fark_yuzde"] == -54.5
    assert rows.set_index("satici").loc["Reebok", "yetkili_satici"]


def test_summary_and_excel(tmp_path):
    rows = pd.DataFrame(build_rows(MODEL, "trendyol", "https://x", PRODUCT, "barkod", 1.0, "2026-12-18"))
    models = pd.DataFrame([MODEL, {**MODEL, "conf_sku": "999", "title": "Bulunamayan"}])
    s = summarize(rows, models).set_index("conf_sku")
    assert s.loc[MODEL["conf_sku"], "buybox_satici"] == "BOYNER"
    assert s.loc[MODEL["conf_sku"], "yetkisiz_satici_sayisi"] == 2
    assert s.loc[MODEL["conf_sku"], "yetkili_en_dusuk"] == 5499.99
    assert s.loc["999", "durum"] == "bulunamadi"
    # Yetkili en düşük 5499.99: BOYNER ve Sporline ondan ucuz, Reebok yetkili olduğu için sayılmaz
    assert s.loc[MODEL["conf_sku"], "yetkiliden_ucuz_satici_sayisi"] == 2
    assert s.loc[MODEL["conf_sku"], "en_ucuz_yetkisiz_fark_yuzde"] == -54.5
    path = write_price_report(rows, models, pd.DataFrame([{"durum": "ok"}]), tmp_path, "2026-12-18")
    assert path.exists()


def test_no_authorized_seller_means_no_authorized_alert():
    p = {**PRODUCT, "sellers": [s for s in PRODUCT["sellers"] if s["seller"] != "Reebok"]}
    rows = add_authorized_comparison(pd.DataFrame(build_rows(MODEL, "n11", "https://x", p, "barkod", 1.0, "d")))
    assert not rows["yetkiliden_ucuz"].any()
    assert rows["bizden_ucuz"].all()


def test_name_match_rejects_other_variants_genders_and_codes():
    m = {**MODEL, "model": "CLASSIC LEATHER", "gender": "Kadın", "conf_sku": "000000000101423679"}
    base = {**PRODUCT, "barcodes": []}
    ok = lambda t: classify_match(m, {**base, "title": t})[0]
    assert ok("Reebok Classic Leather Kadın Beyaz Spor Ayakkabı") == "isim"
    assert ok("Reebok CLASSIC LEATHER WINTERIZED WRN Beyaz") == "yok"
    assert ok("Reebok Classıc Leather Erkek Beyaz Sneaker") == "yok"
    assert ok("Reebok Classic Leather Beyaz Kadın Sneaker 000000000101424141") == "yok"
    assert ok("Reebok Classic Leather Beyaz Kadın Sneaker 000000000101423679") == "kod"


def test_alerts_use_only_certain_matches():
    good = build_rows(MODEL, "trendyol", "https://a", PRODUCT, "barkod", 1.0, "d")
    cheap = {**PRODUCT, "sellers": [{"seller": "X", "seller_id": "9", "list_price": 100, "final_price": 100, "is_buybox": False, "in_stock": True}]}
    maybe = build_rows(MODEL, "trendyol", "https://b", cheap, "isim", 0.7, "d")
    s = summarize(pd.DataFrame(good + maybe), pd.DataFrame([MODEL])).iloc[0]
    assert s["yetkiliden_ucuz_satici_sayisi"] == 2 and s["olasi_ilan_sayisi"] == 1
    assert s["en_dusuk_satici"] == "BOYNER"
