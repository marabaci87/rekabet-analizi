"""Bilgisayardaki gerçek Chrome ile sayfa açan küçük yardımcı.

- Ayrı bir Chrome profili kullanır (kişisel profilinize dokunmaz), OneDrive dışında tutulur.
- Sayfalar arasında insan hızında rastgele bekler.
- Bir güvenlik/captcha sayfası görünürse, sizin çözmeniz için bir süre bekler; çözülmezse sayfayı atlar.
"""
from __future__ import annotations

import os
import random
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

JS_DIR = Path(__file__).parent / "js"
PROFILE_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "rekabet-analizi" / "chrome-profile"

BLOCK_MARKERS = ["just a moment", "güvenlik", "captcha", "robot olmadığınızı", "access denied",
                 "erişim engellendi", "are you a human"]


def load_js(name: str) -> str:
    return (JS_DIR / f"{name}.js").read_text(encoding="utf-8")


class Browser:
    def __init__(self, min_wait: float = 3.0, max_wait: float = 7.0, captcha_wait: int = 90,
                 headless: bool = False):
        self.min_wait, self.max_wait, self.captcha_wait = min_wait, max_wait, captcha_wait
        self.headless = headless
        self._pw = self._ctx = self.page = None

    def __enter__(self) -> "Browser":
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        kwargs = dict(user_data_dir=str(PROFILE_DIR), headless=self.headless, locale="tr-TR",
                      viewport={"width": 1366, "height": 900})
        try:
            self._ctx = self._pw.chromium.launch_persistent_context(channel="chrome", **kwargs)
        except Exception:  # Chrome yoksa Edge'i dene
            self._ctx = self._pw.chromium.launch_persistent_context(channel="msedge", **kwargs)
        self.page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
        return self

    def __exit__(self, *exc) -> None:
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()

    def _is_blocked(self) -> bool:
        try:
            title = (self.page.title() or "").lower()
            body = (self.page.inner_text("body", timeout=3000) or "")[:3000].lower()
        except Exception:
            return False
        return any(m in title for m in BLOCK_MARKERS) or (len(body) < 1500 and any(m in body for m in BLOCK_MARKERS))

    def open(self, url: str) -> str:
        """Sayfayı açar. Dönüş: 'ok', 'blocked' veya 'error'."""
        time.sleep(random.uniform(self.min_wait, self.max_wait))
        try:
            self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
            self.page.wait_for_timeout(random.randint(1500, 3000))
        except PWTimeout:
            return "error"
        except Exception:
            return "error"
        if self._is_blocked():
            print(f"  ! Güvenlik sayfası: {url}\n    Tarayıcıda doğrulamayı çözerseniz {self.captcha_wait} sn içinde devam eder.")
            deadline = time.time() + self.captcha_wait
            while time.time() < deadline:
                self.page.wait_for_timeout(3000)
                if not self._is_blocked():
                    return "ok"
            return "blocked"
        return "ok"

    def run_js(self, name: str):
        return self.page.evaluate(load_js(name))
