"""Confirm what the DoH-preseeded Chrome actually loaded for the crash page."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

DOH_TEMPLATE = "https://cloudflare-dns.com/dns-query{?dns}"
TARGET = "https://mm.1xbet.com/en/games/crash"


def main() -> None:
    udd = Path(tempfile.mkdtemp(prefix="ech_confirm_"))
    (udd / "Local State").write_text(
        json.dumps({"dns_over_https": {"mode": "secure", "templates": DOH_TEMPLATE}})
    )
    opts = Options()
    opts.add_argument(f"--user-data-dir={udd}")
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-quic")
    opts.add_argument("--enable-features=EncryptedClientHello")
    opts.add_argument("--window-size=1440,1100")
    opts.page_load_strategy = "eager"
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    try:
        err = None
        try:
            driver.get(TARGET)
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {str(exc)[:140]}"
        print(f"open_error={err}")
        time.sleep(12)  # let the SPA + iframe render
        print(f"current_url={driver.current_url!r}")
        print(f"title={driver.title!r}")
        src = driver.page_source or ""
        print(f"body_len={len(src)}")
        # Body text snippet.
        try:
            body_text = driver.find_element("css selector", "body").text
            print(f"body_text[:400]={body_text[:400]!r}")
        except Exception as exc:  # noqa: BLE001
            print(f"body_text error: {exc}")
        # Iframes present on the host page.
        frames = driver.find_elements("css selector", "iframe")
        print(f"iframe_count={len(frames)}")
        for i, f in enumerate(frames[:5]):
            try:
                print(f"  iframe[{i}] src={f.get_attribute('src')!r}")
            except Exception:  # noqa: BLE001
                pass
        # Crash markers in the top document.
        low = src.lower()
        for marker in ("games-frame", "crash", "games-project-frame", "bet-input",
                       "game-play-btn", "taqiqlangan", "ogohlantirish"):
            print(f"  marker {marker!r}: {marker in low}")
        # Dump first 600 chars of raw HTML for inspection.
        print(f"html_head={src[:600]!r}")
    finally:
        driver.quit()
        shutil.rmtree(udd, ignore_errors=True)


if __name__ == "__main__":
    main()