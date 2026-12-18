"""Etkileşimli dashboard: son tarama sonuçlarından tek dosyalık bir HTML üretir (outputs/dashboard.html).

Kullanım:
    python -m rekabet.dashboard           # üretir
    python -m rekabet.dashboard --open    # üretir ve tarayıcıda açar
İnternet bağlantısı gerektirmez (görseller hariç); veriler dosyanın içine gömülür.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import webbrowser
from pathlib import Path

import numpy as np
import pandas as pd

from rekabet.config import ROOT, load_settings
from rekabet.report import CERTAIN, add_authorized_comparison, summarize

TEMPLATE = Path(__file__).parent / "templates" / "dashboard.html"


def _records(df: pd.DataFrame, cols: list[str]) -> list[dict]:
    if df is None or df.empty:
        return []
    df = df[[c for c in cols if c in df.columns]].replace({np.nan: None})
    return json.loads(df.to_json(orient="records", force_ascii=False))


def _read(path: Path, **kw) -> pd.DataFrame:
    return pd.read_csv(path, **kw) if path.exists() else pd.DataFrame()


def update_history(summary: pd.DataFrame, proc: Path, day: str) -> pd.DataFrame:
    """Günlük özet geçmişini (buy-box, en düşük fiyat vb.) biriktirir; aynı günün kaydı yenilenir."""
    path = proc / "history_summary.csv"
    hist = _read(path, dtype={"conf_sku": str})
    cur = summary.assign(tarih=day)
    if not hist.empty:
        hist = hist[hist["tarih"] != day]
    hist = pd.concat([hist, cur], ignore_index=True)
    hist.to_csv(path, index=False, encoding="utf-8-sig")
    return hist


def build(settings: dict) -> Path:
    proc = ROOT / settings["paths"]["processed"]
    out_dir = ROOT / settings["paths"]["outputs"]
    out_dir.mkdir(parents=True, exist_ok=True)

    models = _read(proc / "scope_models.csv", dtype={"conf_sku": str}).fillna("")
    prices = _read(proc / "prices_latest.csv", dtype={"conf_sku": str, "ilan_kodu": str})
    for col in ["buybox", "yetkili_satici", "bizden_ucuz"]:
        if col in prices:
            prices[col] = prices[col].astype(str).str.lower().eq("true")
    sim = _read(proc / "similar_latest.csv", dtype={"conf_sku": str})

    day = str(prices["tarih"].iloc[0]) if len(prices) else dt.date.today().isoformat()
    summary = summarize(prices, models) if len(prices) else pd.DataFrame()
    prices = add_authorized_comparison(prices) if len(prices) else prices
    hist = update_history(summary, proc, day) if len(summary) else pd.DataFrame()
    if len(models):
        models["gorsel"] = models["images"].str.split("|").str[0]

    data = {
        "generated": dt.datetime.now().strftime("%d.%m.%Y %H:%M"),
        "priceDate": day,
        "models": _records(models, ["conf_sku", "title", "category", "gender", "ref_price", "total_qty",
                                    "order_count", "gorsel", "url"]),
        "summary": _records(summary, list(summary.columns)),
        "sellers": _records(prices[prices["eslesme"].isin(CERTAIN)] if len(prices) else prices,
                            ["conf_sku", "urun", "pazaryeri", "satici", "son_fiyat", "liste_fiyati", "buybox",
                             "yetkili_satici", "yetkili_min_fiyat", "yetkiliye_fark_yuzde", "yetkiliden_ucuz",
                             "referans_fiyat", "fark_yuzde", "bizden_ucuz", "stokta", "eslesme", "ilan_url",
                             "ilan_basligi"]),
        "possible": _records(prices[~prices["eslesme"].isin(CERTAIN)] if len(prices) else prices,
                             ["conf_sku", "urun", "pazaryeri", "satici", "son_fiyat", "yetkili_satici",
                              "ilan_url", "ilan_basligi"]),
        "similar": _records(sim, ["conf_sku", "urun", "referans_fiyat", "reebok_gorsel", "benzerlik_sirasi",
                                  "benzerlik", "pazaryeri", "rakip_marka", "rakip_urun", "rakip_fiyat",
                                  "fiyat_farki_yuzde", "cok_satan_sirasi", "degerlendirme", "rakip_url",
                                  "rakip_gorsel"]),
        "history": _records(hist, ["tarih", "conf_sku", "pazaryeri", "buybox_satici", "buybox_yetkili",
                                   "buybox_fiyat", "en_dusuk_fiyat", "yetkili_en_dusuk",
                                   "yetkiliden_ucuz_satici_sayisi"]),
        "reports": sorted([p.name for p in out_dir.glob("*.xlsx")], reverse=True)[:10],
    }
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "/*__DATA__*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    path = out_dir / "dashboard.html"
    path.write_text(html, encoding="utf-8")
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--open", action="store_true", help="Üretilen dashboard'u tarayıcıda aç")
    args = ap.parse_args()
    path = build(load_settings())
    print(f"Dashboard: {path}")
    if args.open:
        webbrowser.open(path.resolve().as_uri())


if __name__ == "__main__":
    main()
