from pathlib import Path

import numpy as np
import pandas as pd

import rekabet.similarity as simmod
from rekabet.competitors import category_term, compute_similarity, gender_term, keep_item, queries_for

MODEL = {"conf_sku": "1", "title": "Reebok CLUB C REVENGE Beyaz Unisex Sneaker", "gender": "Unisex",
         "category_leaf": "Sneaker", "category": "Ayakkabı>Sneaker", "ref_price": 5000.0,
         "images": "https://img/reebok.jpg|https://img/r2.jpg"}
NIKE = {"name": "Nike", "search": ["nike"], "aliases": ["nike"]}
INDITEX = {"name": "Inditex", "search": ["zara", "stradivarius"], "aliases": ["zara", "stradivarius"]}


def test_queries_use_gender_category_and_search_terms():
    assert gender_term("Kadın") == "kadın" and gender_term("Unisex") == "" and gender_term("Erkek Çocuk") == "çocuk"
    assert category_term("Kısa Kol T-shirt") == "t-shirt"
    qs = queries_for({**MODEL, "gender": "Kadın"}, [NIKE, INDITEX])
    assert [q["query"] for q in qs] == ["nike kadın sneaker", "zara kadın sneaker", "stradivarius kadın sneaker"]
    assert queries_for(MODEL, [NIKE])[0]["query"] == "nike sneaker"


def test_keep_item_brand_and_age_group():
    assert keep_item({"brand": "Nike", "name": "Court Vision Low"}, NIKE, MODEL)
    assert not keep_item({"brand": "Nike", "name": "Court Borough Low 2 (GS) Çocuk"}, NIKE, MODEL)
    assert not keep_item({"brand": "Lumberjack", "name": "Nike'a benzer sneaker"}, {**NIKE, "aliases": ["nikee"]}, MODEL)
    assert keep_item({"brand": "", "name": "Zara Kadın Sneaker"}, INDITEX, MODEL)
    assert keep_item({"brand": "Nike", "name": "Court Borough GS Çocuk"}, NIKE, {**MODEL, "gender": "Kız Çocuk"})


class FakeEmbedder:
    # Görsel adına göre sabit vektör: reebok ~ a ile çok benzer, b ile az benzer; r2 (detay çekimi) c'ye benzer
    VEC = {"reebok": [1, 0, 0], "r2": [0, 0, 1], "a": [0.9, 0.1, 0], "b": [0, 1, 0], "c": [0, 0.1, 0.95]}

    def embed(self, paths):
        v = np.array([self.VEC[Path(p).stem] for p in paths], dtype=float)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_similarity_ranks_most_similar_first(monkeypatch, tmp_path):
    names = {"https://img/reebok.jpg": "reebok", "https://img/r2.jpg": "r2", "https://img/a.jpg": "a",
             "https://img/b.jpg": "b", "https://img/c.jpg": "c"}
    monkeypatch.setattr(simmod, "download_image", lambda u, d: tmp_path / f"{names[u]}.jpg" if u in names else None)
    monkeypatch.setattr(simmod, "ClipEmbedder", FakeEmbedder)
    pool = pd.DataFrame([
        {"conf_sku": "1", "pazaryeri": "trendyol", "rakip_marka": "Nike", "rakip_urun": "B", "rakip_fiyat": 4000,
         "cok_satan_sirasi": 1, "degerlendirme": 10, "puan": 4.5, "rakip_url": "u-b", "rakip_gorsel": "https://img/b.jpg"},
        {"conf_sku": "1", "pazaryeri": "trendyol", "rakip_marka": "Puma", "rakip_urun": "A", "rakip_fiyat": 2500,
         "cok_satan_sirasi": 3, "degerlendirme": 5, "puan": 4.0, "rakip_url": "u-a", "rakip_gorsel": "https://img/a.jpg"},
    ])
    sim = compute_similarity(pd.DataFrame([MODEL]), pool, top_k=1, min_score=0.0, img_dir=tmp_path)
    assert list(sim["rakip_urun"]) == ["A", "B"]
    assert sim.iloc[0]["en_benzer_k"] and not sim.iloc[1]["en_benzer_k"]
    assert sim.iloc[0]["fiyat_farki_yuzde"] == -50.0


def test_best_of_own_images_and_color_penalty(monkeypatch, tmp_path):
    from rekabet.similarity import color_penalty
    assert color_penalty("Siyah", "Nike Club Tee Beyaz") == 0.05
    assert color_penalty("Siyah", "Nike Club Tee Black") == 0.0
    assert color_penalty("Siyah", "Nike Club Tee") == 0.0
    names = {"https://img/reebok.jpg": "reebok", "https://img/r2.jpg": "r2", "https://img/c.jpg": "c", "https://img/a.jpg": "a"}
    monkeypatch.setattr(simmod, "download_image", lambda u, d: tmp_path / f"{names[u]}.jpg" if u in names else None)
    monkeypatch.setattr(simmod, "ClipEmbedder", FakeEmbedder)
    pool = pd.DataFrame([
        {"conf_sku": "1", "pazaryeri": "n11", "rakip_marka": "Nike", "rakip_urun": "C Beyaz", "rakip_fiyat": 1,
         "cok_satan_sirasi": 1, "degerlendirme": 1, "puan": 1, "rakip_url": "u-c", "rakip_gorsel": "https://img/c.jpg"},
        {"conf_sku": "1", "pazaryeri": "n11", "rakip_marka": "Puma", "rakip_urun": "A Siyah", "rakip_fiyat": 1,
         "cok_satan_sirasi": 2, "degerlendirme": 1, "puan": 1, "rakip_url": "u-a", "rakip_gorsel": "https://img/a.jpg"},
    ])
    sim = compute_similarity(pd.DataFrame([{**MODEL, "color": "Siyah"}]), pool, 5, 0.0, tmp_path).set_index("rakip_urun")
    # c, ikinci Reebok görseline (r2) çok benziyor -> görsel benzerliği yüksek, ama renk farklı -> ceza
    assert sim.loc["C Beyaz", "gorsel_benzerlik"] > 0.99 and sim.loc["C Beyaz", "renk_cezasi"] == 0.05
    assert sim.loc["A Siyah", "renk_cezasi"] == 0.0
