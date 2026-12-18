"""Yöntem 2: Rakip markaların çok satanları arasında Reebok modellerine görsel olarak en benzer ürünler.

Kullanım:
    python -m rekabet.competitors                 # topla + benzerlik hesapla + rapor
    python -m rekabet.competitors --skip-scrape   # son toplanan rakip listesiyle sadece benzerlik/rapor
Önce `python -m rekabet.feed` çalışmış olmalı.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
from urllib.parse import quote_plus

import pandas as pd

from rekabet.config import ROOT, load_competitors, load_settings, normalize

BESTSELLER_URL = {
    "trendyol": "https://www.trendyol.com/sr?q={q}&sst=BEST_SELLER",
    "hepsiburada": "https://www.hepsiburada.com/ara?q={q}&siralama=coksatan",
    "n11": "https://www.n11.com/arama?q={q}&srt=SALES_VOLUME",
}
CATEGORY_TERMS = {
    "sneaker": "sneaker", "koşu ayakkabısı": "koşu ayakkabısı", "outdoor ayakkabı": "outdoor ayakkabı",
    "outdoor bot": "bot", "sweatshirt": "sweatshirt", "eşofman altı": "eşofman altı",
    "eşofman üstü": "eşofman üstü", "kısa kol t-shirt": "t-shirt", "mont": "mont", "tayt": "tayt",
    "sırt çantası": "sırt çantası", "şort": "şort", "yağmurluk": "yağmurluk",
}
KID_WORDS = {"cocuk", "gs", "genc", "bebek", "junior", "jr", "ps", "td", "kiz", "erkek cocuk", "kids", "youth"}


def gender_term(gender: str) -> str:
    g = normalize(gender)
    if "cocuk" in g:
        return "çocuk"
    if g.startswith("kadin"):
        return "kadın"
    if g.startswith("erkek"):
        return "erkek"
    return ""  # unisex: cinsiyet yazmadan ara


def category_term(leaf: str) -> str:
    return CATEGORY_TERMS.get((leaf or "").strip().lower(), (leaf or "").strip().lower())


def queries_for(model: dict, brands: list[dict]) -> list[dict]:
    """Bir Reebok modeli için (marka, arama metni) listesi."""
    out = []
    g, c = gender_term(model.get("gender", "")), category_term(model.get("category_leaf", ""))
    for b in brands:
        for term in b.get("search") or [b["name"]]:
            q = " ".join(x for x in [term, g, c] if x)
            out.append({"brand": b["name"], "query": q})
    return out


def keep_item(item: dict, brand: dict, model: dict) -> bool:
    """Çok satanlar listesindeki ürün bu rakip markanın mı ve aynı yaş grubunda mı?"""
    text = normalize(f"{item.get('brand', '')} {item.get('name', '')}")
    aliases = [normalize(a) for a in (brand.get("aliases") or [brand["name"]])]
    if not any(re.search(rf"(^|[^a-z]){re.escape(a)}([^a-z]|$)", text) for a in aliases):
        return False
    words = set(re.findall(r"[a-z]+", text))
    is_kid_model = "cocuk" in normalize(model.get("gender", ""))
    has_kid = bool(KID_WORDS & words) or "erkek cocuk" in text or "kiz cocuk" in text
    return has_kid if is_kid_model else not has_kid


def collect(browser, models: pd.DataFrame, markets: list[str], top_n: int, today: str, log: list) -> pd.DataFrame:
    brands = {b["name"]: b for b in load_competitors()}
    cache: dict[tuple[str, str], list[dict]] = {}
    rows = []
    for mk in markets:
        for model in models.to_dict("records"):
            for q in queries_for(model, list(brands.values())):
                key = (mk, q["query"])
                if key not in cache:
                    status = browser.open(BESTSELLER_URL[mk].format(q=quote_plus(q["query"])))
                    log.append({"tarih": today, "pazaryeri": mk, "sorgu": q["query"], "durum": status})
                    cache[key] = (browser.run_js(f"{mk}_bestsellers") or []) if status == "ok" else []
                    print(f"[{mk}] {q['query']}: {len(cache[key])} ürün ({status})")
                kept = [it for it in cache[key] if keep_item(it, brands[q["brand"]], model)][:top_n]
                for it in kept:
                    rows.append({"tarih": today, "conf_sku": model["conf_sku"], "pazaryeri": mk, "rakip_marka": q["brand"],
                                 "sorgu": q["query"], "cok_satan_sirasi": it.get("rank"), "rakip_urun": it.get("name"),
                                 "rakip_marka_ilan": it.get("brand"), "rakip_fiyat": it.get("price"),
                                 "degerlendirme": it.get("reviews"), "puan": it.get("rating"),
                                 "rakip_url": it.get("url"), "rakip_gorsel": it.get("image")})
    return pd.DataFrame(rows)


def compute_similarity(models: pd.DataFrame, pool: pd.DataFrame, top_k: int, min_score: float, img_dir,
                       max_own_images: int = 4) -> pd.DataFrame:
    """Her rakip görselini Reebok modelinin feed'deki görsellerinin (en fazla 4) her biriyle karşılaştırır ve en
    yüksek benzerliği alır; böylece yakın plan detay fotoğrafı yüzünden sonuç bozulmaz. Rakip adında farklı bir
    renk geçiyorsa küçük bir ceza puanı düşülür."""
    from rekabet.similarity import ClipEmbedder, color_penalty, download_image

    pool = pool.copy()
    pool["img_path"] = [download_image(u, img_dir / "rakip") for u in pool["rakip_gorsel"].fillna("")]
    models = models.copy()
    own_urls = [[u for u in str(x or "").split("|") if u][:max_own_images] for x in models["images"]]
    models["img_url"] = [u[0] if u else "" for u in own_urls]
    models["img_paths"] = [[p for p in (download_image(u, img_dir / "reebok") for u in urls) if p] for urls in own_urls]
    models["img_path"] = [ps[0] if ps else None for ps in models["img_paths"]]

    own_all = {p for ps in models["img_paths"] for p in ps}
    uniq = sorted({p for p in pool["img_path"].dropna()} | own_all, key=str)
    print(f"{len(uniq)} görsel için benzerlik vektörü hesaplanıyor...")
    emb = ClipEmbedder()
    vecs = dict(zip(uniq, emb.embed(uniq))) if uniq else {}

    out = []
    for m in models.to_dict("records"):
        cand = pool[(pool["conf_sku"] == m["conf_sku"]) & pool["img_path"].notna()]
        cand = cand.drop_duplicates(subset=["rakip_url"])
        if not m["img_paths"] or cand.empty:
            continue
        own = [vecs[p] for p in m["img_paths"]]
        raw = [max(float(vecs[p] @ q) for q in own) for p in cand["img_path"]]
        pen = [color_penalty(m.get("color", ""), name or "") for name in cand["rakip_urun"]]
        cand = cand.assign(gorsel_benzerlik=raw, renk_cezasi=pen, benzerlik=[r - c for r, c in zip(raw, pen)])
        cand = cand[cand["benzerlik"] >= min_score].sort_values("benzerlik", ascending=False)
        ref = m.get("ref_price") or None
        for rank, r in enumerate(cand.to_dict("records"), 1):
            price = r.get("rakip_fiyat")
            out.append({
                "conf_sku": m["conf_sku"], "urun": m["title"], "kategori": m.get("category"),
                "referans_fiyat": ref, "reebok_gorsel": m["img_url"],
                "benzerlik_sirasi": rank, "benzerlik": round(r["benzerlik"], 3),
                "gorsel_benzerlik": round(r["gorsel_benzerlik"], 3), "renk_cezasi": r["renk_cezasi"],
                "pazaryeri": r["pazaryeri"], "rakip_marka": r["rakip_marka"], "rakip_urun": r["rakip_urun"],
                "rakip_fiyat": price,
                "fiyat_farki_yuzde": round(100 * (price - ref) / ref, 1) if (price and ref) else None,
                "cok_satan_sirasi": r["cok_satan_sirasi"], "degerlendirme": r["degerlendirme"], "puan": r["puan"],
                "rakip_url": r["rakip_url"], "rakip_gorsel": r["rakip_gorsel"], "en_benzer_k": rank <= top_k,
            })
    return pd.DataFrame(out)


def write_report(sim: pd.DataFrame, pool: pd.DataFrame, log: pd.DataFrame, out_dir, today: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"benzer_urunler_{today}.xlsx"
    top = sim[sim["en_benzer_k"]] if not sim.empty else sim
    per_brand = (sim.sort_values("benzerlik", ascending=False).groupby(["conf_sku", "rakip_marka"]).head(1)
                 .sort_values(["conf_sku", "benzerlik"], ascending=[True, False])) if not sim.empty else sim
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        top.to_excel(xw, sheet_name="En Benzer Rakipler", index=False)
        per_brand.to_excel(xw, sheet_name="Marka Bazinda En Benzer", index=False)
        sim.to_excel(xw, sheet_name="Tum Benzerlikler", index=False)
        pool.drop(columns=["img_path"], errors="ignore").to_excel(xw, sheet_name="Rakip Cok Satanlar", index=False)
        log.to_excel(xw, sheet_name="Tarama Kaydi", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in list(col)[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 50)
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--marketplace", choices=list(BESTSELLER_URL), action="append")
    ap.add_argument("--limit", type=int, help="İlk N model (deneme için)")
    ap.add_argument("--skip-scrape", action="store_true", help="Son rakip listesini kullan, tarama yapma")
    args = ap.parse_args()

    settings = load_settings()
    sim_cfg = settings.get("similarity", {})
    today = dt.date.today().isoformat()
    proc = ROOT / settings["paths"]["processed"]
    models = pd.read_csv(proc / "scope_models.csv", dtype={"conf_sku": str, "barcodes": str}).fillna("")
    if args.limit:
        models = models.head(args.limit)
    markets = args.marketplace or [m for m in settings["marketplaces"] if m in BESTSELLER_URL]

    log = []
    if args.skip_scrape:
        pool = pd.read_csv(proc / "competitors_latest.csv", dtype={"conf_sku": str})
    else:
        from rekabet.scrape.browser import Browser
        with Browser() as browser:
            pool = collect(browser, models, markets, int(sim_cfg.get("bestseller_top_n", 20)), today, log)
        pool.to_csv(proc / "competitors_latest.csv", index=False, encoding="utf-8-sig")
        raw = ROOT / settings["paths"]["raw"] / today
        raw.mkdir(parents=True, exist_ok=True)
        pool.to_csv(raw / "competitors.csv", index=False, encoding="utf-8-sig")
    print(f"{len(pool)} rakip çok satan satırı.")

    sim = compute_similarity(models, pool, int(sim_cfg.get("top_k", 5)), float(sim_cfg.get("min_score", 0)),
                             ROOT / settings["paths"]["images"])
    sim.to_csv(proc / "similar_latest.csv", index=False, encoding="utf-8-sig")
    out = write_report(sim, pool, pd.DataFrame(log), ROOT / settings["paths"]["outputs"], today)
    print(f"Rapor: {out}")


if __name__ == "__main__":
    main()
