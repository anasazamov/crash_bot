"""Map netlog event-type IDs to names and trace the main-frame + QUIC outcome."""
import json

PATH = r"D:\Crash Bot\crash_bot\.qwen\netlog_now.json"
doc = json.load(open(PATH, encoding="utf-8", errors="replace"))
consts = doc.get("constants", {})
events = doc.get("events", [])

print("constant_keys:", sorted(consts.keys()))

# Look for any list/dict that maps event type ids -> names.
for key, val in consts.items():
    if isinstance(val, list) and val and all(isinstance(x, str) for x in val):
        print(f"  LIST constant '{key}' len={len(val)} sample={val[:5]}")
    if isinstance(val, dict):
        # maybe {name: id}
        sample = list(val.items())[:3]
        print(f"  DICT constant '{key}' sample={sample}")