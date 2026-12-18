"""Reebok XML feed'ini indirir ve model (confSku) düzeyinde tabloya çevirir.

Kullanım:
    python -m rekabet.feed                 # feed'i indirir, tüm modelleri yazar
    python -m rekabet.feed --file feed.xml # yerel dosyadan okur
"""
from __future__ import annotations

import argparse
import datetime as dt
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
import requests

from rekabet.config import ROOT, load_settings

IMAGE_FIELDS = ["image_link", "media_gallery1", "media_gallery2",
                "media_gallery3", "media_gallery4", "square_image"]


def download_feed(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=120, headers={"User-Agent": "rekabet-analizi/0.1"})
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def _num(text: str | None) -> float | None:
    try:
        value = float((text or "").replace(",", "."))
    except ValueError:
        return None
    return value if value > 0 else None


def parse_variants(xml_path: Path, price_fields: list[str]) -> pd.DataFrame:
    """Her <item> (beden varyantı) için bir satır döndürür."""
    rows = []
    for _, item in ET.iterparse(xml_path, events=("end",)):
        if item.tag != "item":
            continue
        get = lambda tag: (item.findtext(tag) or "").strip()
        prices = {f: _num(item.findtext(f)) for f in price_fields}
        valid = [p for p in prices.values() if p is not None]
        rows.append({
            "conf_sku": get("confSku"),
            "sku": get("sku"),
            "barcode": get("barkod"),
            "mpn": get("mpn"),
            "title": get("title"),
            "model": (item.findtext("descriptionTable/model") or "").strip(),
            "color": get("color"),
            "gender": get("gender"),
            "season": get("season"),
            "category": get("breadcrumb"),
            "category_leaf": get("breadcrumb_end"),
            "size": get("size"),
            "qty": int(_num(get("qty")) or 0),
            "in_stock": get("is_in_stock") == "1",
            "order_count": int(_num(get("order_count")) or 0),
            "favorite_count": int(_num(get("favorite_count")) or 0),
            "ref_price": min(valid) if valid else None,
            **{f"price_{k}": v for k, v in prices.items()},
            "images": "|".join(dict.fromkeys(u for u in (get(f) for f in IMAGE_FIELDS) if u)),
            "url": get("url"),
        })
        item.clear()
    return pd.DataFrame(rows)


def to_models(variants: pd.DataFrame) -> pd.DataFrame:
    """Beden varyantlarını model (confSku) düzeyinde birleştirir."""
    join = lambda s: "|".join(sorted({x for x in s if x}))
    grouped = variants.groupby("conf_sku", sort=False)
    models = grouped.agg(
        title=("title", "first"),
        model=("model", "first"),
        color=("color", "first"),
        gender=("gender", "first"),
        season=("season", "first"),
        category=("category", "first"),
        category_leaf=("category_leaf", "first"),
        barcodes=("barcode", join),
        mpns=("mpn", join),
        sizes_in_stock=("size", lambda s: "|".join(s[variants.loc[s.index, "in_stock"]])),
        size_count=("size", "nunique"),
        total_qty=("qty", "sum"),
        order_count=("order_count", "max"),
        favorite_count=("favorite_count", "max"),
        ref_price=("ref_price", "min"),
        ref_price_max=("ref_price", "max"),
        images=("images", "first"),
        url=("url", "first"),
    ).reset_index()
    models["feed_date"] = dt.date.today().isoformat()
    return models


def select_scope(models: pd.DataFrame, settings: dict) -> pd.DataFrame:
    scope = settings.get("scope", "all")
    if scope == "all":
        return models
    pilot = pd.read_csv(ROOT / settings["pilot_files"][scope], dtype=str)
    wanted = pilot["conf_sku"].str.strip().tolist()
    missing = sorted(set(wanted) - set(models["conf_sku"]))
    if missing:
        print(f"UYARI: feed'de bulunamayan pilot modeller: {', '.join(missing)}")
    return models[models["conf_sku"].isin(wanted)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, help="Yerel XML dosyası (indirmek yerine)")
    args = parser.parse_args()

    settings = load_settings()
    today = dt.date.today().isoformat()
    raw_dir = ROOT / settings["paths"]["raw"] / today
    out_dir = ROOT / settings["paths"]["processed"]
    out_dir.mkdir(parents=True, exist_ok=True)

    xml_path = args.file or download_feed(settings["feed"]["url"], raw_dir / "feed.xml")
    variants = parse_variants(xml_path, settings["feed"]["price_fields"])
    models = to_models(variants)
    scoped = select_scope(models, settings)

    variants.to_csv(out_dir / "feed_variants.csv", index=False, encoding="utf-8-sig")
    models.to_csv(out_dir / "feed_models.csv", index=False, encoding="utf-8-sig")
    scoped.to_csv(out_dir / "scope_models.csv", index=False, encoding="utf-8-sig")
    print(f"{len(variants)} varyant, {len(models)} model okundu. "
          f"Kapsam ({settings.get('scope')}): {len(scoped)} model -> {out_dir / 'scope_models.csv'}")


if __name__ == "__main__":
    main()
