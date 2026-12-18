from pathlib import Path

from rekabet.config import is_authorized, normalize
from rekabet.feed import parse_variants, to_models

FIXTURE = Path(__file__).parent / "fixtures" / "feed_sample.xml"
FIELDS = ["web_price", "app_price", "price", "special_price", "app_special_price"]


def test_models_aggregate_variants_and_take_lowest_price():
    models = to_models(parse_variants(FIXTURE, FIELDS)).set_index("conf_sku")
    cl = models.loc["000000000101423679"]
    assert len(models) == 2
    assert cl["barcodes"] == "4065418342780|4065418342797"
    assert cl["ref_price"] == 4999.99          # en düşük fiyat, sıfırlar yok sayılır
    assert cl["sizes_in_stock"] == "39"
    assert cl["total_qty"] == 7
    assert cl["images"].split("|") == ["https://example.com/a_d1.jpg", "https://example.com/a_d2.jpg"]
    assert models.loc["000000000101553490", "mpns"] == "GZ5163"


def test_authorized_sellers_ignore_case_and_turkish_letters():
    assert normalize("İNSTREET") == normalize("Instreet")
    assert is_authorized("trendyol", "flo")
    assert is_authorized("n11", "İnstreet")
    assert not is_authorized("n11", "Reebok")
    assert not is_authorized("amazon", "FLO")
