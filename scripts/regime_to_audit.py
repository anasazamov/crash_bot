"""Convert canonical_rounds.csv (crash-house-regime-analysis) to the edge-audit JSON format.

Reads with stdlib csv only (no pandas) and writes .qwen/regime_rounds.json:
a JSON list of {"f": multiplier, "bu": total_bet_amount, "bx": total_cashout_amount,
"ts": round_ts_utc}. Rows with missing/invalid multiplier are skipped.
Prints row counts only.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

SRC = Path(r"D:\Crash Bot\crash-house-regime-analysis\outputs\canonical\canonical_rounds.csv")
DST = Path(__file__).resolve().parent.parent / ".qwen" / "regime_rounds.json"


def _parse_float(value: str):
    value = (value or "").strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def main() -> int:
    total = 0
    skipped = 0
    rounds = []
    with SRC.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            total += 1
            f = _parse_float(row.get("multiplier", ""))
            if f is None:
                skipped += 1
                continue
            rounds.append(
                {
                    "f": f,
                    "bu": _parse_float(row.get("total_bet_amount", "")),
                    "bx": _parse_float(row.get("total_cashout_amount", "")),
                    "ts": row.get("round_ts_utc", ""),
                }
            )
    DST.parent.mkdir(parents=True, exist_ok=True)
    with DST.open("w", encoding="utf-8") as handle:
        json.dump(rounds, handle)
    print(f"rows_read={total} rows_written={len(rounds)} rows_skipped={skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())