"""Görsel benzerlik: ürün fotoğraflarını CLIP modeliyle vektöre çevirip kosinüs benzerliği hesaplar.

Model bilgisayarda yerel çalışır (ücretsiz). İlk çalıştırmada model dosyası (~600 MB) bir kez indirilir.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import requests

MODEL_NAME = "openai/clip-vit-base-patch32"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) rekabet-analizi/0.1"}


def image_path(url: str, cache_dir: Path) -> Path:
    ext = ".png" if url.lower().split("?")[0].endswith(".png") else ".jpg"
    return cache_dir / (hashlib.sha1(url.encode()).hexdigest()[:20] + ext)


def download_image(url: str, cache_dir: Path) -> Path | None:
    """Görseli önbelleğe indirir (varsa tekrar indirmez)."""
    if not url:
        return None
    path = image_path(url, cache_dir)
    if path.exists() and path.stat().st_size > 0:
        return path
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        if not r.headers.get("content-type", "image").startswith("image"):
            return None
        path.write_bytes(r.content)
        return path
    except requests.RequestException:
        return None


class ClipEmbedder:
    """Görselleri normalize edilmiş vektörlere çevirir."""

    def __init__(self, model_name: str = MODEL_NAME):
        import torch
        from transformers import CLIPModel, CLIPProcessor

        self.torch = torch
        self.model = CLIPModel.from_pretrained(model_name).eval()
        self.processor = CLIPProcessor.from_pretrained(model_name)

    def embed(self, paths: list[Path], batch: int = 16) -> np.ndarray:
        from PIL import Image

        out = []
        for i in range(0, len(paths), batch):
            imgs = []
            for p in paths[i:i + batch]:
                with Image.open(p) as im:
                    imgs.append(_pad_square(im.convert("RGB")))
            with self.torch.no_grad():
                inputs = self.processor(images=imgs, return_tensors="pt")
                feats = self.model.get_image_features(**inputs)
            out.append(feats.numpy())
        vecs = np.vstack(out) if out else np.zeros((0, 512))
        return vecs / np.clip(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9, None)


def _pad_square(im):
    """Geniş/uzun görselleri kırpmadan beyaz zeminle kareye tamamlar (ürünün tamamı modele girsin)."""
    from PIL import Image

    w, h = im.size
    side = max(w, h)
    canvas = Image.new("RGB", (side, side), (255, 255, 255))
    canvas.paste(im, ((side - w) // 2, (side - h) // 2))
    return canvas


def top_k(query: np.ndarray, pool: np.ndarray, k: int = 5) -> list[tuple[int, float]]:
    """query (d,) ile pool (n, d) arasındaki en benzer k öğenin (indeks, skor) listesi."""
    if len(pool) == 0:
        return []
    sims = pool @ query
    order = np.argsort(-sims)[:k]
    return [(int(i), float(sims[i])) for i in order]
