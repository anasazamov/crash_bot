import sys, time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

# Rewrite variant: navigate Chrome directly at the worker's PREFIX url with rewrite=1.
# No --proxy-server (Workers can't do CONNECT). Real Chrome UA so 1xbet serves the
# real page, and the worker rewrites mm.1xbet.com / https://1xbet.com -> worker prefix
# so the SPA's own JS reconnects through the worker.
WORKER = sys.argv[1] if len(sys.argv) > 1 else "https://crash-relay.crashbot-relay.workers.dev"
TARGET = sys.argv[2] if len(sys.argv) > 2 else "https://1xbet.com"
OUT = r"D:\Crash Bot\crash_bot\.qwen\chrome_relay.txt"

import urllib.parse
prefix = WORKER + "/r/" + urllib.parse.quote(TARGET, safe="") + "?rewrite=1"

opts = Options()
opts.page_load_strategy = "eager"
opts.add_argument("--ignore-certificate-errors")
opts.add_argument("--disable-gpu")
opts.add_argument("--headless=new")
opts.add_argument("--window-size=1280,900")

lines = [f"prefix_url={prefix}"]
verdict = "ERROR"
drv = None
try:
    drv = webdriver.Chrome(options=opts)
    drv.get(prefix)
    time.sleep(12)
    html = drv.page_source
    lines.append(f"url={drv.current_url}")
    lines.append(f"title={drv.title}")
    lines.append(f"len={len(html)}")
    low = html.lower()
    markers = [m for m in ("crash", "multiplier", "1xbet", "aviator", "game", "signalr") if m in low]
    lines.append(f"markers={markers}")
    interstitial = any(s in low for s in ("just a moment", "cf-chl", "checking your browser", "blockpage", "enable javascript and cookies"))
    lines.append(f"interstitial={interstitial}")
    if interstitial:
        verdict = "INTERSTITIAL"
    elif len(html) > 50000 and "crash" in low:
        verdict = "REAL"
    elif len(html) > 20000:
        verdict = "PARTIAL"
    else:
        verdict = "ERROR"
    lines.append(f"verdict={verdict}")
except Exception as e:
    lines.append(f"exception={type(e).__name__}: {e}")
    verdict = "ERROR"
finally:
    if drv:
        drv.quit()

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print(verdict)