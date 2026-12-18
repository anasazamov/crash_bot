"""Throwaway ECH bypass probe (single-run spec).

Launches Chrome via the project's BrowserSession, navigates to https://1xbet.com,
classifies the result as REAL / INTERSTITIAL / ERROR, prints ONLY that one-line
classification, and writes details to .qwen\ech_probe_result.txt.

Pass --ech to add --enable-features=EncryptedClientHello to the Chrome options.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "src"))

from multiplier_demo.automation.session import BrowserConfig, BrowserSession

URL = "https://1xbet.com"
RESULT_FILE = HERE / "ech_probe_result.txt"

INTERSTITIAL_MARKERS = ("taqiqlangan", "ogohlantirish")
CRASH_MARKERS = ("crash", "games-frame", "multiplier", "cashout")


def main() -> None:
    use_ech = "--ech" in sys.argv
    args = ["--enable-features=EncryptedClientHello"] if use_ech else []
    cfg = BrowserConfig(
        headless=True,
        page_load_timeout_seconds=40,
        explicit_wait_seconds=25,
        page_load_strategy="eager",
        chrome_arguments=args,
    )
    browser = BrowserSession(cfg)
    classification = "ERROR"
    details = ""
    try:
        browser.start()
        d = browser.driver
        try:
            browser.open(URL)
        except Exception as exc:  # noqa: BLE001
            details = f"open_error={type(exc).__name__}: {str(exc)[:200]}"
        time.sleep(6)
        try:
            title = d.title
        except Exception:  # noqa: BLE001
            title = "?"
        try:
            src = d.page_source or ""
        except Exception as exc:  # noqa: BLE001
            src = ""
            details = f"page_source_error={exc}"
        low = src.lower()
        n = len(src)
        body_first300 = src[:300]
        if any(m in low for m in INTERSTITIAL_MARKERS) or n < 1024:
            classification = "INTERSTITIAL"
        elif any(m in low for m in CRASH_MARKERS) or n > 50_000:
            classification = "REAL"
        else:
            classification = "ERROR"
        details = (
            f"ech_flag={use_ech}\n"
            f"title={title!r}\n"
            f"body_length={n}\n"
            f"first_300={body_first300!r}\n"
            + details
        )
    except Exception as exc:  # noqa: BLE001
        classification = "ERROR"
        details = f"fatal={type(exc).__name__}: {str(exc)[:300]}"
    finally:
        try:
            browser.stop()
        except Exception:  # noqa: BLE001
            pass
    RESULT_FILE.write_text(details, encoding="utf-8")
    print(classification)


if __name__ == "__main__":
    main()