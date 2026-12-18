"""Ayar dosyalarını okur."""
from __future__ import annotations

import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"


def _load(name: str) -> dict:
    with open(CONFIG / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_settings() -> dict:
    return _load("settings.yaml")


def load_competitors() -> list[dict]:
    return _load("competitors.yaml").get("brands", [])


def load_authorized_sellers() -> dict[str, list[str]]:
    return {k: v or [] for k, v in _load("authorized_sellers.yaml").items()}


def normalize(text: str) -> str:
    """Satıcı/marka adlarını karşılaştırmak için: küçük harf, Türkçe karakter ve boşluk farkı yok."""
    text = (text or "").replace("İ", "i").replace("I", "ı").lower()
    text = text.translate(str.maketrans("ıçğöşü", "icgosu"))
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(text.split())


def is_authorized(marketplace: str, seller: str) -> bool:
    allowed = {normalize(s) for s in load_authorized_sellers().get(marketplace, [])}
    return normalize(seller) in allowed
