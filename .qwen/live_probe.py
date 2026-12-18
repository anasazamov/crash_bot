"""Throwaway probe: launch Chrome, open the Crash page, inject the bridge, drain events."""
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

logging.basicConfig(level=logging.INFO)

from multiplier_demo.automation.session import BrowserConfig, BrowserSession
from multiplier_demo.automation.selectors import RealCrashGameSelectors
from multiplier_demo.automation.ws_bridge import WsBridge

selectors = RealCrashGameSelectors()
browser = BrowserSession(BrowserConfig(
    headless=True,
    page_load_timeout_seconds=90,
    explicit_wait_seconds=45,
    page_load_strategy="eager",
    chrome_arguments=[
        # Local TLS proxy (.qwen/ws_proxy.py) works around the network's
        # SNI-based reset of *.1xbet.com:443.
        "--host-resolver-rules=MAP mm.1xbet.com 127.0.0.1",
        "--ignore-certificate-errors",
    ],
))
try:
    browser.start()
    try:
        browser.open("https://mm.1xbet.com/en/games/crash")
    except Exception as exc:
        print("OPEN_TIMEOUT (continuing):", exc)
    browser.wait_for_document_ready()
    time.sleep(15)
    d = browser.driver
    print("TITLE:", d.title)
    print("URL:", d.current_url)
    frames = d.find_elements("css selector", "iframe")
    print("IFRAME_COUNT:", len(frames))
    for f in frames[:10]:
        print("IFRAME:", f.get_attribute("class"), "|", (f.get_attribute("src") or "")[:120])
    browser.save_screenshot("probe_page.png")
    browser.switch_to_frame(selectors.iframe, src_contains=selectors.iframe_src_contains or None)
    browser.wait_for_document_ready()
    try:
        browser.wait_for_any_visible(selectors.ready_fallbacks, timeout_seconds=45)
    except Exception as exc:
        print("READY_TIMEOUT:", exc)
    bridge = WsBridge(browser, selectors)
    print("INSTALL:", bridge.install())
    time.sleep(10)
    events = bridge.drain_events()
    print("EVENT_COUNT:", len(events))
    for ev in events[:12]:
        print("EVENT:", ev.event, {k: ev.fields.get(k) for k in ("l", "f", "s", "kx") if k in ev.fields})

    # Simulate capture mode: one DOM bet, wait for live, one DOM cash-out.
    from multiplier_demo.automation.action_handler import ActionHandler
    from decimal import Decimal

    actions = ActionHandler(browser, selectors)
    browser.switch_to_frame(selectors.iframe, src_contains=selectors.iframe_src_contains or None)
    print("PLACE_BET:", actions.place_bet(Decimal("1")))
    time.sleep(10)
    print("CASHOUT:", actions.cashout())
    time.sleep(8)

    events = bridge.drain_events()
    print("EVENT_COUNT2:", len(events))
    for ev in events[:20]:
        print("EVENT2:", ev.event, {k: ev.fields.get(k) for k in ("l", "f", "s") if k in ev.fields})
    invokes = bridge.read_invokes()
    print("INVOKE_COUNT:", len(invokes))
    for inv in invokes[:20]:
        print("INVOKE:", inv)
    print("METHODS:", bridge.extract_methods())
finally:
    browser.stop()