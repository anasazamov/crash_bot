"""Capture a Chrome net-log under DoH + forced ECH to see if ECH engages."""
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
HERE = Path(__file__).resolve().parent
NETLOG = HERE / "netlog_ech.json"


def main() -> None:
    udd = Path(tempfile.mkdtemp(prefix="ech_netlog_"))
    (udd / "Local State").write_text(
        json.dumps({"dns_over_https": {"mode": "secure", "templates": DOH_TEMPLATE}})
    )
    if NETLOG.exists():
        NETLOG.unlink()
    opts = Options()
    opts.add_argument(f"--user-data-dir={udd}")
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1440,1100")
    opts.add_argument("--disable-quic")
    opts.add_argument("--enable-features=EncryptedClientHello")
    opts.add_argument(f"--log-net-log={NETLOG}")
    opts.page_load_strategy = "eager"
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    try:
        err = None
        try:
            driver.get(TARGET)
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {str(exc)[:120]}"
        time.sleep(8)
        print(f"open_error={err}")
        print(f"title={driver.title!r}")
        print(f"body={len(driver.page_source or '')}b")
    finally:
        driver.quit()  # flushes the net-log
        shutil.rmtree(udd, ignore_errors=True)

    if not NETLOG.exists():
        print("NO NETLOG WRITTEN")
        return
    text = NETLOG.read_text(encoding="utf-8", errors="replace")
    print(f"netlog size={len(text)}b")
    for p in ["encrypted_client_hello", "EncryptedClientHello", "ech", "ECH",
              "cloudflare-ech", "grease", "public_name"]:
        print(f"  token {p!r}: {text.count(p)} occurrences")


if __name__ == "__main__":
    main()