"""DoH fixed DNS; now hitting ERR_QUIC_PROTOCOL_ERROR. Test forcing TCP / retry."""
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
# Real-page markers (crash game host page / iframe).
REAL_MARKERS = ("games-frame", "games-project-frame", "crash-bet", "bet-input")


def is_error_page(src: str) -> bool:
    low = src.lower()
    return ("не удается получить доступ" in low or "err_" in low
            or "can't reach this site" in low)


def run(label: str, extra_args: list[str], reload_on_error: bool) -> None:
    print(f"\n=== {label} ===")
    udd = Path(tempfile.mkdtemp(prefix="ech_quic_"))
    (udd / "Local State").write_text(
        json.dumps({"dns_over_https": {"mode": "secure", "templates": DOH_TEMPLATE}})
    )
    opts = Options()
    opts.add_argument(f"--user-data-dir={udd}")
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1440,1100")
    opts.page_load_strategy = "eager"
    for a in extra_args:
        opts.add_argument(a)
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    try:
        attempts = 3 if reload_on_error else 1
        for i in range(attempts):
            err = None
            try:
                driver.get(TARGET)
            except Exception as exc:  # noqa: BLE001
                err = f"{type(exc).__name__}: {str(exc)[:120]}"
            time.sleep(8)
            src = driver.page_source or ""
            low = src.lower()
            real = any(m in low for m in REAL_MARKERS)
            print(f"  attempt {i}: open_error={err} body={len(src)}b real={real}")
            if real:
                try:
                    print(f"    title={driver.title!r}")
                    print(f"    body_text[:200]={driver.find_element('css selector','body').text[:200]!r}")
                except Exception:  # noqa: BLE001
                    pass
                return
            if not reload_on_error:
                break
        # Final diagnostic.
        try:
            print(f"    final body_text[:200]={driver.find_element('css selector','body').text[:200]!r}")
        except Exception:  # noqa: BLE001
            pass
    finally:
        driver.quit()
        shutil.rmtree(udd, ignore_errors=True)


def main() -> None:
    run("A: DoH + reload-on-error (TCP fallback retry)", [], reload_on_error=True)
    run("B: DoH + --disable-quic", ["--disable-quic"], reload_on_error=False)
    run("C: DoH + --disable-quic + reload", ["--disable-quic"], reload_on_error=True)


if __name__ == "__main__":
    main()