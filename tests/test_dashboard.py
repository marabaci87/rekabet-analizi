import json
import re

import pandas as pd

import rekabet.dashboard as dash
from tests.test_prices import MODEL, PRODUCT
from rekabet.prices import build_rows


def test_dashboard_embeds_data(tmp_path, monkeypatch):
    proc, out = tmp_path / "p", tmp_path / "o"
    proc.mkdir()
    rows = pd.DataFrame(build_rows(MODEL, "trendyol", "https://x", PRODUCT, "barkod", 1.0, "2026-12-19"))
    rows.to_csv(proc / "prices_latest.csv", index=False)
    pd.DataFrame([{**MODEL, "images": "https://img/a.jpg", "total_qty": 3, "order_count": 1, "url": "u",
                   "gender": "Unisex"}]).to_csv(proc / "scope_models.csv", index=False)
    monkeypatch.setattr(dash, "ROOT", tmp_path)
    path = dash.build({"paths": {"processed": "p", "outputs": "o"}})
    html = path.read_text(encoding="utf-8")
    data = json.loads(re.search(r"const DATA = (\{.*?\});\n", html, re.S).group(1))
    assert data["summary"][0]["buybox_satici"] == "BOYNER"
    assert len(data["sellers"]) == 3 and data["history"][0]["tarih"] == "2026-12-19"
    # Aynı gün tekrar üretilince geçmiş çoğalmaz
    dash.build({"paths": {"processed": "p", "outputs": "o"}})
    assert len(pd.read_csv(proc / "history_summary.csv")) == 1
