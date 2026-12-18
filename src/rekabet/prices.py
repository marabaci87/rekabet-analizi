"""Yöntem 1: Pazaryerlerinde fiyat, satıcı ve buy-box taraması.

Kullanım:
    python -m rekabet.prices                       # kapsamdaki tüm modeller, tüm pazaryerleri
    python -m rekabet.prices --marketplace trendyol --limit 2
Önce `python -m rekabet.feed` çalışmış olmalı (data/processed/scope_models.csv).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from urllib.parse import quote_plus

import pandas as pd

from rekabet.config import ROOT, is_authorized, load_settings, normalize
from rekabet.match import classify_match, is_candidate, search_queries

SEARCH_URL = {
    "trendyol": "https://www.trendyol.com/sr?q={q}",
    "hepsiburada": "https://www.hepsiburada.com/ara?q={q}",
    "n11": "https://www.n11.com/arama?q={q}",
}
SUPPORTED = list(SEARCH_URL)


def build_rows(model: dict, marketplace: str, url: str, product: dict, match_type: str,
               confidence: float, today: str) -> list[dict]:
    """Bir ürün sayfasındaki satıcıları rapor satırlarına çevirir."""
    ref = model.get("ref_price")
    rows = []
    for s in product.get("sellers", []):
        price = s.get("final_price") or s.get("list_price")
        diff = (price - ref) if (price and ref) else None
        rows.append({
            "tarih": today, "conf_sku": model["conf_sku"], "urun": model.get("title"),
            "kategori": model.get("category"), "referans_fiyat": ref,
            "pazaryeri": marketplace, "ilan_url": url, "ilan_basligi": product.get("title"),
            "ilan_kodu": product.get("product_code"), "eslesme": match_type, "guven": confidence,
            "satici": s.get("seller"), "satici_id": s.get("seller_id"),
            "liste_fiyati": s.get("list_price"), "son_fiyat": price,
            "buybox": bool(s.get("is_buybox")), "stokta": s.get("in_stock"),
            "yetkili_satici": is_authorized(marketplace, s.get("seller") or ""),
            "fark_tl": round(diff, 2) if diff is not None else None,
            "fark_yuzde": round(100 * diff / ref, 1) if diff is not None and ref else None,
            "bizden_ucuz": bool(diff is not None and diff < 0),
            "puan": product.get("rating"), "degerlendirme": product.get("rating_count"),
            "favori": product.get("favorite_count"),
            "gorsel": (product.get("images") or [""])[0],
        })
    return rows


def scrape_model(browser, model: dict, marketplace: str, today: str, max_products: int, log: list) -> list[dict]:
    seen, rows = set(), []
    for q in search_queries(model):
        status = browser.open(SEARCH_URL[marketplace].format(q=quote_plus(q)))
        log.append({"tarih": today, "conf_sku": model["conf_sku"], "pazaryeri": marketplace, "adim": "arama", "sorgu": q, "durum": status})
        if status != "ok":
            continue
        result = browser.run_js(f"{marketplace}_search") or {"items": []}
        is_barcode = q.isdigit()
        if is_barcode:  # barkod aramasında da reklam/alakasız ürünleri ele
            cands = [it for it in result["items"] if "reebok" in normalize(f"{it.get('brand', '')} {it.get('name', '')}")]
        else:
            cands = [it for it in result["items"] if is_candidate(model, it)]
        for it in cands[: max_products if not is_barcode else 3]:
            if it["url"] in seen or len(seen) >= max_products:
                continue
            seen.add(it["url"])
            st = browser.open(it["url"])
            log.append({"tarih": today, "conf_sku": model["conf_sku"], "pazaryeri": marketplace, "adim": "urun", "sorgu": it["url"], "durum": st})
            if st != "ok":
                continue
            product = browser.run_js(f"{marketplace}_product")
            if not product:
                continue
            mtype, conf = classify_match(model, product)
            if mtype == "yok":
                continue
            rows += build_rows(model, marketplace, it["url"], product, mtype, conf, today)
    return rows


def main() -> None:
    from rekabet.scrape.browser import Browser

    ap = argparse.ArgumentParser()
    ap.add_argument("--marketplace", choices=SUPPORTED, action="append")
    ap.add_argument("--limit", type=int, help="İlk N model (deneme için)")
    ap.add_argument("--max-products", type=int, default=6, help="Model başına açılacak en fazla ilan")
    args = ap.parse_args()

    settings = load_settings()
    today = dt.date.today().isoformat()
    proc = ROOT / settings["paths"]["processed"]
    models = pd.read_csv(proc / "scope_models.csv", dtype={"conf_sku": str, "barcodes": str}).fillna("")
    if args.limit:
        models = models.head(args.limit)
    markets = args.marketplace or [m for m in settings["marketplaces"] if m in SUPPORTED]

    rows, log = [], []
    with Browser() as browser:
        for mk in markets:
            for i, model in enumerate(models.to_dict("records"), 1):
                print(f"[{mk}] {i}/{len(models)} {model['title']}")
                try:
                    rows += scrape_model(browser, model, mk, today, args.max_products, log)
                except Exception as exc:  # bir model hata verirse diğerleri devam etsin
                    log.append({"tarih": today, "conf_sku": model["conf_sku"], "pazaryeri": mk, "adim": "hata", "sorgu": "", "durum": repr(exc)[:300]})

    raw_dir = ROOT / settings["paths"]["raw"] / today
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "prices.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    df = pd.DataFrame(rows).drop_duplicates(subset=["pazaryeri", "ilan_url", "satici"])
    df.to_csv(proc / "prices_latest.csv", index=False, encoding="utf-8-sig")
    df.to_csv(raw_dir / "prices.csv", index=False, encoding="utf-8-sig")
    logs = ROOT / settings["paths"]["logs"]
    logs.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(log).to_csv(logs / f"prices_{today}.csv", index=False, encoding="utf-8-sig")

    from rekabet.report import write_price_report
    out = write_price_report(df, models, pd.DataFrame(log), ROOT / settings["paths"]["outputs"], today)
    print(f"\n{len(df)} satıcı satırı yazıldı. Rapor: {out}")


if __name__ == "__main__":
    main()
