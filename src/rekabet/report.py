"""Fiyat taramasının özet tablosu ve Excel raporu."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def add_authorized_comparison(prices: pd.DataFrame) -> pd.DataFrame:
    """Her satıra, aynı model ve pazaryerindeki yetkili satıcıların en düşük fiyatını ve ona göre farkı ekler.

    'bizden_ucuz' feed referans fiyatına göre, 'yetkiliden_ucuz' ise yetkili satıcıların o pazaryerindeki
    en düşük fiyatına göre hesaplanır (yalnızca yetkisiz satıcılar için işaretlenir).
    """
    if prices.empty:
        return prices.assign(yetkili_min_fiyat=None, yetkiliye_fark_yuzde=None, yetkiliden_ucuz=False)
    df = prices.copy()
    sure = df["eslesme"].isin(["barkod", "kod"]) if "eslesme" in df else True
    auth_min = (df[sure & df["yetkili_satici"] & df["son_fiyat"].notna()]
                .groupby(["conf_sku", "pazaryeri"])["son_fiyat"].min().rename("yetkili_min_fiyat"))
    df = df.drop(columns=[c for c in ["yetkili_min_fiyat"] if c in df]).join(auth_min, on=["conf_sku", "pazaryeri"])
    diff = df["son_fiyat"] - df["yetkili_min_fiyat"]
    df["yetkiliye_fark_yuzde"] = (100 * diff / df["yetkili_min_fiyat"]).round(1)
    df["yetkiliden_ucuz"] = (~df["yetkili_satici"]) & diff.lt(0).fillna(False)
    return df


CERTAIN = {"barkod", "kod"}


def summarize(prices: pd.DataFrame, models: pd.DataFrame) -> pd.DataFrame:
    """Model x pazaryeri özeti: buy-box, en düşük fiyat, yetkisiz/ucuz satıcı sayısı."""
    cols = ["conf_sku", "urun", "kategori", "referans_fiyat", "pazaryeri", "ilan_sayisi", "satici_sayisi",
            "buybox_satici", "buybox_fiyat", "buybox_yetkili", "en_dusuk_fiyat", "en_dusuk_satici",
            "en_dusuk_fark_yuzde", "yetkili_en_dusuk", "yetkisiz_satici_sayisi", "bizden_ucuz_satici_sayisi",
            "yetkiliden_ucuz_satici_sayisi", "en_ucuz_yetkisiz_fark_yuzde", "olasi_ilan_sayisi", "durum"]
    if prices.empty:
        return pd.DataFrame(columns=cols)
    prices = add_authorized_comparison(prices)
    out = []
    for (sku, mk), g_all in prices.groupby(["conf_sku", "pazaryeri"]):
        # Uyarılar yalnızca kesin eşleşmelerden (barkod/kod) hesaplanır; isim eşleşmeleri ayrıca sayılır
        g = g_all[g_all["eslesme"].isin(CERTAIN) & g_all["son_fiyat"].notna()]
        bb = g[g["buybox"]].sort_values("son_fiyat").head(1)
        low = g.sort_values("son_fiyat").head(1)
        auth = g[g["yetkili_satici"]]
        out.append({
            "conf_sku": sku, "urun": g_all["urun"].iloc[0], "kategori": g_all["kategori"].iloc[0],
            "referans_fiyat": g_all["referans_fiyat"].iloc[0], "pazaryeri": mk,
            "ilan_sayisi": g["ilan_url"].nunique(), "satici_sayisi": g["satici"].nunique(),
            "buybox_satici": bb["satici"].iloc[0] if len(bb) else "",
            "buybox_fiyat": bb["son_fiyat"].iloc[0] if len(bb) else None,
            "buybox_yetkili": bool(bb["yetkili_satici"].iloc[0]) if len(bb) else None,
            "en_dusuk_fiyat": low["son_fiyat"].iloc[0] if len(low) else None,
            "en_dusuk_satici": low["satici"].iloc[0] if len(low) else "",
            "en_dusuk_fark_yuzde": low["fark_yuzde"].iloc[0] if len(low) else None,
            "yetkili_en_dusuk": auth["son_fiyat"].min() if len(auth) else None,
            "yetkisiz_satici_sayisi": g.loc[~g["yetkili_satici"], "satici"].nunique(),
            "bizden_ucuz_satici_sayisi": g.loc[g["bizden_ucuz"], "satici"].nunique(),
            "yetkiliden_ucuz_satici_sayisi": g.loc[g["yetkiliden_ucuz"], "satici"].nunique(),
            "en_ucuz_yetkisiz_fark_yuzde": g.loc[g["yetkiliden_ucuz"], "yetkiliye_fark_yuzde"].min()
            if g["yetkiliden_ucuz"].any() else None,
            "olasi_ilan_sayisi": g_all.loc[~g_all["eslesme"].isin(CERTAIN), "ilan_url"].nunique(),
            "durum": "bulundu" if len(g) else "sadece olasi eslesme",
        })
    summary = pd.DataFrame(out, columns=cols)
    # Hiç bulunamayan model x pazaryeri kombinasyonlarını da göster
    found = set(zip(summary["conf_sku"], summary["pazaryeri"]))
    missing = []
    for m in models.to_dict("records"):
        for mk in sorted(prices["pazaryeri"].unique()):
            if (m["conf_sku"], mk) not in found:
                missing.append({"conf_sku": m["conf_sku"], "urun": m.get("title"), "kategori": m.get("category"),
                                "referans_fiyat": m.get("ref_price"), "pazaryeri": mk, "durum": "bulunamadi"})
    return pd.concat([summary, pd.DataFrame(missing, columns=cols)], ignore_index=True)


def write_price_report(prices: pd.DataFrame, models: pd.DataFrame, log: pd.DataFrame, out_dir: Path, today: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"fiyat_raporu_{today}.xlsx"
    summary = summarize(prices, models)
    prices = add_authorized_comparison(prices)
    certain = prices[prices["eslesme"].isin(CERTAIN)] if not prices.empty else prices
    risky = certain[certain["yetkiliden_ucuz"]] if not certain.empty else certain
    below_feed = certain[(~certain["yetkili_satici"]) & (certain["bizden_ucuz"])] if not certain.empty else certain
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Ozet", index=False)
        for name, df, sort_col, empty_msg in [
            ("Yetkiliden Ucuz", risky, "yetkiliye_fark_yuzde", "Yetkili satıcılardan ucuz satan yetkisiz satıcı yok"),
            ("Feed Fiyatindan Ucuz", below_feed, "fark_yuzde", "Feed fiyatının altında satan yetkisiz satıcı yok"),
        ]:
            (df.sort_values(sort_col) if not df.empty else pd.DataFrame({"bilgi": [empty_msg]})).to_excel(
                xw, sheet_name=name, index=False)
        prices.to_excel(xw, sheet_name="Tum Saticilar", index=False)
        log.to_excel(xw, sheet_name="Tarama Kaydi", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in list(col)[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
    return path


def main() -> None:
    """Son taramadan (data/processed/prices_latest.csv) raporu yeniden üretir; tarama yapmaz."""
    import datetime as dt

    from rekabet.config import ROOT, load_settings

    settings = load_settings()
    proc = ROOT / settings["paths"]["processed"]
    prices = pd.read_csv(proc / "prices_latest.csv", dtype={"conf_sku": str})
    for col in ["buybox", "yetkili_satici", "bizden_ucuz"]:
        prices[col] = prices[col].astype(str).str.lower().eq("true")
    models = pd.read_csv(proc / "scope_models.csv", dtype={"conf_sku": str}).fillna("")
    today = str(prices["tarih"].iloc[0]) if len(prices) else dt.date.today().isoformat()
    log_path = ROOT / settings["paths"]["logs"] / f"prices_{today}.csv"
    log = pd.read_csv(log_path) if log_path.exists() else pd.DataFrame()
    print(write_price_report(prices, models, log, ROOT / settings["paths"]["outputs"], today))


if __name__ == "__main__":
    main()
