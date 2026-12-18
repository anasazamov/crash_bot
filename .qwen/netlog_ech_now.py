"""Launch Chrome (DoH-preseeded) with netlog, navigate to the crash page, then
analyze the netlog for: DoH queries, HTTPS-RR (type 65) results, and ECH
accept/reject + outer SNI. Prints a compact verdict."""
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
NETLOG = Path(__file__).resolve().parent / "netlog_tcp.json"


def main() -> None:
    udd = Path(tempfile.mkdtemp(prefix="ech_netlog_"))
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
    opts.add_argument("--window-size=1440,1100")
    opts.add_argument(f"--log-net-log={NETLOG}")
    opts.add_argument("--net-log-capture-mode=IncludeCookieAndSocketDetails")
    opts.page_load_strategy = "eager"
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    err = None
    try:
        try:
            driver.get(TARGET)
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {str(exc)[:140]}"
        time.sleep(10)
        print(f"open_error={err}")
        print(f"title={driver.title!r}")
        src = driver.page_source or ""
        print(f"body_len={len(src)}")
        low = src.lower()
        for m in ("games-frame", "bet-input", "taqiqlangan", "ogohlantirish", "err_connection_reset", "err_quic"):
            print(f"  marker {m!r}: {m in low}")
    finally:
        driver.quit()
        shutil.rmtree(udd, ignore_errors=True)

    analyze()


def analyze() -> None:
    d = json.load(open(NETLOG, encoding="utf-8"))
    ev = d["events"]
    const = d.get("constants", {})
    let = const.get("logEventTypes") or {}
    id2name = {}
    if isinstance(let, dict):
        for k, v in let.items():
            try:
                id2name[int(v)] = k
            except (ValueError, TypeError):
                pass

    def tname(e):
        t = e.get("type")
        return id2name.get(t, str(t)) if isinstance(t, int) else str(t)

    print("\n===== DoH / HTTPS-RR / ECH evidence =====")
    doh_hits = 0
    httpsrr_hits = 0
    ech_hits = 0
    for e in ev:
        tn = tname(e)
        s = json.dumps(e.get("params", {}))
        up = tn.upper()
        if "DOH" in up or "DNS_OVER_HTTPS" in up:
            doh_hits += 1
            if doh_hits <= 8:
                print(f"[DoH] {tn}: {s[:220]}")
        if "1XBET" in s and ("HTTPS" in s or "SVCB" in s or "TYPE65" in s or "65" in s):
            httpsrr_hits += 1
            if httpsrr_hits <= 6:
                print(f"[HTTPSRR] {tn}: {s[:260]}")
        if "ECH" in up or "ech_status" in s.lower() or "encrypted_client_hello" in s.lower():
            ech_hits += 1
            if ech_hits <= 10:
                print(f"[ECH] {tn}: {s[:260]}")
    print(f"\ncounts: doh={doh_hits} httpsrr={httpsrr_hits} ech={ech_hits}")

    # SSL hello/connect events for 1xbet sockets.
    print("\n===== 1xbet SSL events =====")
    hits = 0
    for e in ev:
        tn = tname(e)
        s = json.dumps(e.get("params", {}))
        if "1xbet" not in s:
            continue
        if "SSL" not in tn.upper() and "HELLO" not in tn.upper() and "CONNECT" not in tn.upper():
            continue
        hits += 1
        print(f"== {tn} == {s[:400]}")
        if hits >= 8:
            break
    print(f"1xbet ssl events: {hits}")


if __name__ == "__main__":
    main()