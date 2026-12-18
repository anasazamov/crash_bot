"""Throwaway probe: force Chrome DoH so ECH can bypass the ISP block.

Root cause found earlier: the ISP blocks BOTH plaintext DNS and TLS-SNI for
*.1xbet.com. ECH alone is not enough because Chrome can't fetch the HTTPS/SVCB
record (which carries the ech= config) if it can't resolve the name. So we must
force Chrome onto DNS-over-HTTPS.

The registry policy path (HKCU/HKLM SOFTWARE\\Policies\\Google\\Chrome) is
read-only here (no elevation), so we instead pre-seed the user-data-dir's
"Local State" file with the dns_over_https pref, per Claude's guidance:
    {"dns_over_https": {"mode": "secure", "templates": "https://cloudflare-dns.com/dns-query{?dns}"}}

Primary signal = the exception raised by driver.get():
  - ERR_NAME_NOT_RESOLVED  -> DNS still blocked (DoH not engaged)
  - ERR_CONNECTION_RESET   -> DNS ok but SNI still RST (ECH not engaged)
  - no exception + real DOM -> SUCCESS (DoH + ECH both working)
"""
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
TARGETS = ["https://1xbet.com", "https://mm.1xbet.com/en/games/crash"]
REAL_MARKERS = ("games-frame", "crash", "1xbet")


def build_options(user_data_dir: Path, extra_args: list[str] | None = None) -> Options:
    opts = Options()
    opts.add_argument(f"--user-data-dir={user_data_dir}")
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1440,1100")
    opts.page_load_strategy = "eager"
    for a in extra_args or []:
        opts.add_argument(a)
    return opts


def launch(opts: Options) -> webdriver.Chrome:
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=opts)


def probe(label: str, seed_local_state: bool, extra_args: list[str] | None = None) -> None:
    print(f"\n=== {label} ===")
    udd = Path(tempfile.mkdtemp(prefix="ech_doh_"))
    if seed_local_state:
        (udd / "Local State").write_text(
            json.dumps({"dns_over_https": {"mode": "secure", "templates": DOH_TEMPLATE}})
        )
        print(f"    seeded Local State in {udd}")
    driver = launch(build_options(udd, extra_args))
    try:
        for url in TARGETS:
            open_error = None
            try:
                driver.get(url)
            except Exception as exc:  # noqa: BLE001
                open_error = f"{type(exc).__name__}: {str(exc)[:140]}"
            time.sleep(5)
            try:
                title = driver.title
            except Exception:  # noqa: BLE001
                title = "?"
            try:
                src = driver.page_source or ""
            except Exception:  # noqa: BLE001
                src = ""
            low = src.lower()
            real = any(m in low for m in REAL_MARKERS) and len(src) > 20000
            print(f"    {url}")
            print(f"      open_error={open_error}")
            print(f"      title={title!r}  body={len(src)}b  real_markers={real}")
    finally:
        driver.quit()
        shutil.rmtree(udd, ignore_errors=True)


def main() -> None:
    # A: Local State pre-seed (DoH secure) -> should fix DNS + enable ECH.
    probe("A: Local State DoH pre-seed", seed_local_state=True)

    # B: control - no DoH, expect DNS failure (confirms the block is still there).
    probe("B: control, no DoH", seed_local_state=False)


if __name__ == "__main__":
    main()