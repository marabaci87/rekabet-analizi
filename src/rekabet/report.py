"""Fiyat taramasının özet tablosu ve Excel raporu."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def summarize(prices: pd.DataFrame, models: pd.DataFrame) -> pd.DataFrame:
    """Model x pazaryeri özeti: buy-box, en düşük fiyat, yetkisiz/ucuz satıcı sayısı."""
    cols = ["conf_sku", "urun", "kategori", "referans_fiyat", "pazaryeri", "ilan_sayisi", "satici_sayisi",
            "buybox_satici", "buybox_fiyat", "buybox_yetkili", "en_dusuk_fiyat", "en_dusuk_satici",
            "en_dusuk_fark_yuzde", "yetkili_en_dusuk", "yetkisiz_satici_sayisi", "bizden_ucuz_satici_sayisi",
            "durum"]
    if prices.empty:
        return pd.DataFrame(columns=cols)
    out = []
    for (sku, mk), g in prices.groupby(["conf_sku", "pazaryeri"]):
        g = g[g["son_fiyat"].notna()]
        bb = g[g["buybox"]].sort_values("son_fiyat").head(1)
        low = g.sort_values("son_fiyat").head(1)
        auth = g[g["yetkili_satici"]]
        ref = g["referans_fiyat"].iloc[0] if len(g) else None
        out.append({
            "conf_sku": sku, "urun": g["urun"].iloc[0] if len(g) else "", "kategori": g["kategori"].iloc[0] if len(g) else "",
            "referans_fiyat": ref, "pazaryeri": mk,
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
            "durum": "bulundu",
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
    risky = prices[(~prices["yetkili_satici"]) & (prices["bizden_ucuz"])] if not prices.empty else prices
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Ozet", index=False)
        risky.sort_values("fark_yuzde").to_excel(xw, sheet_name="Yetkisiz ve Ucuz", index=False) if not risky.empty \
            else pd.DataFrame({"bilgi": ["Bizden ucuz yetkisiz satıcı bulunmadı"]}).to_excel(xw, sheet_name="Yetkisiz ve Ucuz", index=False)
        prices.to_excel(xw, sheet_name="Tum Saticilar", index=False)
        log.to_excel(xw, sheet_name="Tarama Kaydi", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in list(col)[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
    return path
