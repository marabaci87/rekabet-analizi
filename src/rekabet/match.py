"""Feed modeli ile pazaryeri ürününü eşleştirme kuralları (tarayıcıdan bağımsız, test edilebilir)."""
from __future__ import annotations

import re

from rekabet.config import normalize

STOP = {"reebok", "unisex", "kadin", "erkek", "cocuk", "sneaker", "ayakkabi", "ayakkabisi", "spor", "kosu",
        "kisa", "kol", "t-shirt", "tshirt", "sweatshirt", "esofman", "alti", "ustu", "mont", "outdoor"}


def model_tokens(model_name: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+", normalize(model_name))
    return [t for t in toks if t not in STOP]


def search_queries(row: dict, max_barcodes: int = 2) -> list[str]:
    """Bir model için pazaryerinde denenecek aramalar: önce barkodlar, sonra model adı + renk."""
    barcodes = [b for b in str(row.get("barcodes") or "").split("|") if b][:max_barcodes]
    name = " ".join(x for x in ["Reebok", row.get("model") or "", row.get("color") or ""] if x).strip()
    return barcodes + [name]


def title_score(model_name: str, color: str, title: str) -> float:
    """Model adındaki kelimelerin ne kadarının başlıkta geçtiği (0-1). Renk geçiyorsa küçük bonus."""
    toks = model_tokens(model_name)
    if not toks:
        return 0.0
    t = normalize(title)
    words = set(re.findall(r"[a-z0-9]+", t))
    hit = sum(1 for k in toks if k in words)
    score = hit / len(toks)
    if color and normalize(color) in t:
        score += 0.1
    return min(score, 1.0)


def is_candidate(row: dict, item: dict, min_score: float = 0.75) -> bool:
    """Arama sonucundaki bir ürün, ürün sayfası açılmaya değer mi?"""
    text = f"{item.get('brand', '')} {item.get('name', '')}"
    if "reebok" not in normalize(text) and item.get("brand"):
        return False
    return title_score(row.get("model", ""), "", text) >= min_score


# Model adına eklendiğinde farklı bir ürünü gösteren kelimeler (bizim model adımızda yoksa eşleşmeyi reddeder)
VARIANT_WORDS = {"vintage", "winterized", "winterize", "wrn", "gtx", "gore", "mid", "high", "hi", "crp", "crop",
                 "double", "ltd", "platform", "stacked", "3p", "85", "pump", "slip", "sandal", "terlik", "bot"}
GENDER_CONFLICT = {
    "kadin": {"erkek", "cocuk", "kiz", "bebek"},
    "erkek": {"kadin", "cocuk", "kiz", "bebek"},
    "unisex": {"cocuk", "bebek"},
}
FEED_CODE = re.compile(r"0000000001\d{8}")


def _name_conflict(row: dict, title: str) -> str | None:
    """İsimle eşleşmede ürünün farklı olduğunu gösteren bir işaret varsa nedenini döndürür."""
    t = normalize(title)
    words = set(re.findall(r"[a-z0-9]+", t))
    ours = set(model_tokens(row.get("model", "")))
    extra = (VARIANT_WORDS & words) - ours
    if extra:
        return "farkli varyant: " + ",".join(sorted(extra))
    gender = normalize(row.get("gender", "")).split()[0] if row.get("gender") else ""
    if "cocuk" in normalize(row.get("gender", "")):
        if not ({"cocuk", "kiz", "bebek"} & words):
            return "cocuk urunu degil"
    elif gender in GENDER_CONFLICT and GENDER_CONFLICT[gender] & words:
        return "cinsiyet farkli"
    codes = set(FEED_CODE.findall(title)) - {str(row.get("conf_sku", ""))}
    if codes:
        return "baska Reebok/FLO urun kodu"
    return None


def classify_match(row: dict, product: dict) -> tuple[str, float]:
    """Ürün sayfasını feed modeliyle karşılaştırır.

    Dönüş: (eşleşme türü, güven). Türler: 'barkod' (kesin), 'isim' (olası), 'yok'.
    """
    ours = {b for b in str(row.get("barcodes") or "").split("|") if b}
    theirs = set(product.get("barcodes") or [])
    if ours & theirs:
        return "barkod", 1.0
    if "reebok" not in normalize(f"{product.get('brand', '')} {product.get('title', '')}"):
        return "yok", 0.0
    title = f"{product.get('title', '')} {product.get('product_code', '')}"
    if str(row.get("conf_sku", "")) and str(row.get("conf_sku")) in title:
        return "kod", 0.95          # ilan başlığında/kodunda bizim FLO model kodumuz geçiyor
    if _name_conflict(row, title):
        return "yok", 0.0
    score = title_score(row.get("model", ""), "", product.get("title", ""))
    color = normalize(row.get("color", ""))
    if score >= 0.99 and color and color in normalize(product.get("title", "")):
        return "isim", 0.7          # model adı ve renk tutuyor ama barkod doğrulanamadı
    return "yok", round(score, 2)
