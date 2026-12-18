"""Paylaşılabilir sayfa için data.json ve görselleri hazırlar.
Kullanım: python build.py <similar.tsv> [--no-images]
"""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

REPO = Path("/home/user/rekabet-analizi")
sys.path.insert(0, str(REPO / "src"))
from rekabet.report import CERTAIN, add_authorized_comparison, summarize  # noqa: E402

SITE = Path("/tmp/share/site")
IMG = SITE / "img"
MKS = {"t": "trendyol", "h": "hepsiburada", "n": "n11"}


def rec(df, cols):
    df = df[[c for c in cols if c in df.columns]].replace({np.nan: None})
    return json.loads(df.to_json(orient="records", force_ascii=False))


def local_img(url, fetch, failed):
    if not url or not str(url).startswith("http"):
        return None
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    for ext in ("jpg", "png", "webp"):
        if (IMG / f"{h}.{ext}").exists():
            return f"img/{h}.{ext}"
    if not fetch:
        return None
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        ct = r.headers.get("content-type", "")
        ext = "webp" if "webp" in ct else "png" if "png" in ct else "jpg"
        (IMG / f"{h}.{ext}").write_bytes(r.content)
        return f"img/{h}.{ext}"
    except Exception as e:  # noqa: BLE001
        failed.append((url, str(e)[:80]))
        return None


def main():
    tsv = sys.argv[1]
    fetch = "--no-images" not in sys.argv
    IMG.mkdir(parents=True, exist_ok=True)
    failed = []
    proc = REPO / "data/processed"
    models = pd.read_csv(proc / "scope_models.csv", dtype={"conf_sku": str})
    prices = pd.read_csv(proc / "prices_latest.csv", dtype={"conf_sku": str, "ilan_kodu": str})
    for c in ["buybox", "yetkili_satici", "bizden_ucuz"]:
        prices[c] = prices[c].astype(str).str.lower().eq("true")
    summary = summarize(prices, models)
    prices = add_authorized_comparison(prices)
    day = str(prices["tarih"].iloc[0])

    pilot = pd.read_csv(REPO / "config/pilot1_models.csv", dtype=str)
    pilot["conf_sku"] = pilot["conf_sku"].str.zfill(18)
    models = models.merge(pilot.rename(columns={"not": "kisa"})[["conf_sku", "kisa"]], on="conf_sku", how="left")
    models["first"] = models["images"].str.split("|").str[0]
    models["img"] = [local_img(u, fetch, failed) for u in models["first"]]

    sim = pd.read_csv(tsv, sep="|", dtype={"k": str}, keep_default_na=False, quoting=3)
    sim = sim.rename(columns={"s": "benzerlik", "mk": "rakip_marka", "ad": "rakip_urun", "fy": "rakip_fiyat",
                              "fk": "fiyat_farki_yuzde", "cs": "cok_satan_sirasi", "dg": "degerlendirme"})
    sim["conf_sku"] = "000000000" + sim["k"].str.strip()
    sim["pazaryeri"] = sim["pz"].map(MKS)
    sim["rakip_url"] = sim["url"].map(lambda u: "" if not u else (u if u.startswith("http") else "https://www." + u if not u.startswith("www.") else "https://" + u))
    for c in ["benzerlik", "rakip_fiyat", "fiyat_farki_yuzde", "cok_satan_sirasi", "degerlendirme"]:
        sim[c] = pd.to_numeric(sim[c], errors="coerce")
    sim["img"] = [local_img(u, fetch, failed) for u in sim["img"]]

    data = {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).strftime("%d.%m.%Y %H:%M"),
        "priceDate": day,
        "models": rec(models, ["conf_sku", "title", "kisa", "category", "gender", "ref_price", "img"]),
        "summary": rec(summary, ["conf_sku", "pazaryeri", "durum", "referans_fiyat", "buybox_satici", "buybox_fiyat",
                                 "buybox_yetkili", "yetkili_en_dusuk", "yetkiliden_ucuz_satici_sayisi",
                                 "en_ucuz_yetkisiz_fark_yuzde"]),
        "sellers": rec(prices[prices["eslesme"].isin(CERTAIN)],
                       ["conf_sku", "pazaryeri", "satici", "son_fiyat", "buybox", "yetkili_satici", "yetkili_min_fiyat",
                        "yetkiliye_fark_yuzde", "yetkiliden_ucuz", "referans_fiyat", "fark_yuzde", "ilan_url",
                        "ilan_basligi"]),
        "possible": rec(prices[~prices["eslesme"].isin(CERTAIN)],
                        ["conf_sku", "pazaryeri", "satici", "son_fiyat", "ilan_url", "ilan_basligi"]),
        "similar": rec(sim, ["conf_sku", "benzerlik", "pazaryeri", "rakip_marka", "rakip_urun", "rakip_fiyat",
                             "fiyat_farki_yuzde", "cok_satan_sirasi", "degerlendirme", "rakip_url", "img"]),
    }
    (SITE / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("models", len(data["models"]), "summary", len(data["summary"]), "sellers", len(data["sellers"]),
          "possible", len(data["possible"]), "similar", len(data["similar"]))
    print("images", len(list(IMG.iterdir())), "failed", len(failed))
    for f in failed[:10]:
        print(" ", f)


if __name__ == "__main__":
    main()
