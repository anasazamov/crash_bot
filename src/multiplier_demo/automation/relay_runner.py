"""Headless bold-play runner over the CF Worker WS relay (no browser).

Reuses the connection/handshake/Guest path proven by ``scripts/ws_collector.py``:

- Connect to ``RELAY_WS_URL + quote(mm.1xbet.com crash WS)`` with the
  ``Origin: https://mm.1xbet.com`` header (the worker requires it).
- SignalR JSON handshake, then the anonymous ``Guest`` call.
- ``OnBetting`` -> invoke ``BET_METHOD`` ("Bet") with the captured arg shape
  ``{amount, currency, l}`` using the bold-play stake from the strategy engine.
- The captured Bet shape carries no autocashout field, so the runner also
  invokes ``CASHOUT_METHOD`` ("CashOut", ``{l}``) once the live multiplier
  crosses ``TARGET_MULT``. The live multiplier is tracked from the ``k``
  (multiplier) field of the incremental ``OnCashouts``/``OnProfits`` ``q``
  rows streamed during the round.
- ``OnCrash`` -> settle through the engine, update the bankroll, record the
  round; stop on goal / ruin / ROUND_CAP / HALT.

The mm.1xbet.com server sometimes closes the socket mid-session (observed
close code 1000 after ~16s); the runner reconnects and resumes, keeping the
engine state. Rounds in flight during a drop are simply not played.

Played rounds are written to ``.qwen/relay_session.json`` using the
``live_rounds.json`` schema (``f, bu, bx, ts, cashout_diffs``).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from ..config import BET_METHOD, CASHOUT_METHOD, CURRENCY, RELAY_WS_URL, TARGET_MULT
from ..strategy import RoundRecord, StrategyEngine

LOGGER = logging.getLogger(__name__)

MM_WS_URL = (
    "wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55"
    "&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5"
)
DEFAULT_OUTPUT = Path(__file__).resolve().parents[3] / ".qwen" / "relay_session.json"
RECV_TIMEOUT_SECONDS = 5.0
MAX_RECONNECTS = 8
RECONNECT_DELAY_SECONDS = 2.0


def relay_url(base: str = RELAY_WS_URL) -> str:
    """Build the full worker URL: relay prefix + urlencoded mm.1xbet.com WS."""

    return base + urllib.parse.quote(MM_WS_URL, safe="")


def _ts_str(value: Any) -> str:
    if isinstance(value, (int, float)) and value > 1e12:
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).__str__()
    if isinstance(value, (int, float)) and value > 1e9:
        return datetime.fromtimestamp(value, tz=timezone.utc).__str__()
    return datetime.now(timezone.utc).__str__()


def _grab(data: Any, key: str) -> Any:
    if not isinstance(data, dict):
        return None
    if key in data:
        return data[key]
    inner = data.get("v")
    if isinstance(inner, dict) and key in inner:
        return inner[key]
    return None


class RelayRunner:
    """Event-driven bold-play session over the headless WS relay."""

    def __init__(
        self,
        strategy: StrategyEngine | None = None,
        *,
        output_path: Path | str | None = None,
        max_wall_clock_seconds: float | None = None,
        bet_method: str = BET_METHOD,
        cashout_method: str = CASHOUT_METHOD,
        target_mult: Decimal | None = None,
    ) -> None:
        self.strategy = strategy or StrategyEngine()
        self.output_path = Path(output_path) if output_path is not None else DEFAULT_OUTPUT
        self.max_wall_clock_seconds = max_wall_clock_seconds
        self.bet_method = bet_method
        self.cashout_method = cashout_method
        self.target_mult = (
            Decimal(str(target_mult)) if target_mult is not None else Decimal(str(TARGET_MULT))
        )
        self.played: list[dict[str, Any]] = []
        self.bet_ok_count = 0
        self.bet_fail_count = 0
        self.cashout_ok_count = 0
        self.cashout_fail_count = 0
        self.reconnects = 0

    # ------------------------------------------------------------------

    def run(self) -> dict[str, Any]:
        """Run the session synchronously; returns the final session state."""

        return asyncio.run(self._run_async())

    async def _run_async(self) -> dict[str, Any]:
        import websockets
        from websockets.exceptions import ConnectionClosed

        started = time.monotonic()
        stop_reason = "session stopped"

        while not self.strategy.should_stop_session():
            if (
                self.max_wall_clock_seconds
                and time.monotonic() - started > self.max_wall_clock_seconds
            ):
                stop_reason = "wall-clock"
                break
            try:
                reason = await self._connection_loop()
            except ConnectionClosed as exc:
                rcvd = exc.rcvd
                LOGGER.warning(
                    "Relay closed by server (code=%s reason=%r); reconnect %d/%d",
                    getattr(rcvd, "code", None),
                    getattr(rcvd, "reason", ""),
                    self.reconnects + 1,
                    MAX_RECONNECTS,
                )
                reason = "reconnect"
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("Relay error: %s: %s", type(exc).__name__, exc)
                reason = "recv error"

            if reason != "reconnect":
                stop_reason = reason
                break
            self.reconnects += 1
            if self.reconnects > MAX_RECONNECTS:
                stop_reason = "reconnect limit"
                break
            await asyncio.sleep(RECONNECT_DELAY_SECONDS)

        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as handle:
            json.dump(self.played, handle)
        LOGGER.info("Wrote %d played rounds to %s", len(self.played), self.output_path)

        stats = self.strategy.session_state()
        stats["realized_pnl"] = self.strategy.session.realized_pnl
        stats["stop_reason"] = stop_reason
        stats["reconnects"] = self.reconnects
        stats["bet_ok"] = self.bet_ok_count
        stats["bet_fail"] = self.bet_fail_count
        stats["cashout_ok"] = self.cashout_ok_count
        stats["cashout_fail"] = self.cashout_fail_count
        return stats

    # ------------------------------------------------------------------

    async def _connection_loop(self) -> str:
        """One connection attempt; returns why it ended ('session stopped' | 'reconnect')."""

        import websockets

        url = relay_url()
        LOGGER.info("Relay runner connecting (headless, no browser): %s", url[:110])
        ws = await websockets.connect(
            url,
            origin="https://mm.1xbet.com",
            max_size=2**22,
            open_timeout=20,
        )
        buf = ""
        pending: dict[str, Any] | None = None
        guest_sent = [False]

        async def send(obj: dict[str, Any]) -> None:
            await ws.send(json.dumps(obj) + "\x1e")

        def handle(m: dict[str, Any]) -> None:
            nonlocal pending
            if m.get("type") == 6:
                # SignalR ping: answer it so the server keeps the socket open.
                asyncio.ensure_future(send({"type": 6}))
                return
            if m.get("type") == 3:
                error = m.get("error")
                if error:
                    LOGGER.warning(
                        "Hub invocation error id=%s: %s",
                        m.get("invocationId"),
                        str(error)[:160],
                    )
                return
            target = m.get("target") or ("HANDSHAKE" if not m.get("type") else "")
            if target == "HANDSHAKE" and not guest_sent[0]:
                guest_sent[0] = True
                asyncio.ensure_future(
                    send(
                        {
                            "arguments": [{"activity": 30, "currency": CURRENCY}],
                            "invocationId": "0",
                            "target": "Guest",
                            "type": 1,
                        },
                    ),
                )
                return
            args = m.get("arguments")
            data = args[0] if isinstance(args, list) and args and isinstance(args[0], dict) else {}
            round_id = data.get("l")
            if not isinstance(round_id, int):
                return

            if target == "OnBetting" and pending is None and not self.strategy.should_stop_session():
                stake = self.strategy.next_stake()
                if stake > Decimal("0"):
                    pending = {
                        "l": round_id,
                        "stake": stake,
                        "cashout_sent": False,
                        "max_k": Decimal("0"),
                        "bu": 0.0,
                        "bx": 0.0,
                        "ts": None,
                        "cashout_diffs": [],
                    }
                    asyncio.ensure_future(
                        send(
                            {
                                "arguments": [
                                    {"amount": float(stake), "currency": CURRENCY, "l": round_id},
                                ],
                                "invocationId": f"bet-{round_id}",
                                "target": self.bet_method,
                                "type": 1,
                            },
                        ),
                    )
                return

            if pending is None or pending["l"] != round_id:
                return

            if target == "OnStart":
                pending["ts"] = _ts_str(data.get("ts"))
            elif target in ("OnCashouts", "OnProfits"):
                rows = data.get("q")
                if isinstance(rows, list):
                    if len(pending["cashout_diffs"]) < 100:
                        pending["cashout_diffs"].extend(rows[:20])
                    for row in rows:
                        if isinstance(row, dict) and isinstance(row.get("k"), (int, float)):
                            k = Decimal(str(row["k"]))
                            if k > pending["max_k"]:
                                pending["max_k"] = k
                    if not pending["cashout_sent"] and pending["max_k"] >= self.target_mult:
                        pending["cashout_sent"] = True
                        asyncio.ensure_future(
                            send(
                                {
                                    "arguments": [{"l": round_id}],
                                    "invocationId": f"cash-{round_id}",
                                    "target": self.cashout_method,
                                    "type": 1,
                                },
                            ),
                        )
            elif target == "OnBets":
                bid = data.get("bid")
                if bid is not None and not pending["bu"]:
                    pending["bu"] = bid
            elif target == "OnBet":
                ok = data.get("ok")
                if ok is True:
                    self.bet_ok_count += 1
                elif ok is False:
                    self.bet_fail_count += 1
                    LOGGER.warning("Bet rejected for round %s: %s", round_id, data.get("et"))
            elif target == "OnCashout":
                ok = data.get("ok")
                if ok is True:
                    self.cashout_ok_count += 1
                elif ok is False:
                    self.cashout_fail_count += 1
                    LOGGER.warning("CashOut rejected for round %s: %s", round_id, data.get("et"))

            if target == "OnCrash":
                self._settle(round_id, data, pending)
                pending = None
                if self.strategy.should_stop_session():
                    LOGGER.info("Session stop check: %s", self.strategy.session_state())

        def handle_raw(text: str) -> None:
            nonlocal buf
            buf += text
            while "\x1e" in buf:
                chunk, buf = buf.split("\x1e", 1)
                chunk = chunk.strip()
                if not chunk:
                    continue
                try:
                    handle(json.loads(chunk))
                except (ValueError, TypeError) as exc:
                    LOGGER.debug("Relay parse error: %s", exc)

        try:
            await send({"protocol": "json", "version": 1})
            while not self.strategy.should_stop_session():
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=RECV_TIMEOUT_SECONDS)
                except asyncio.TimeoutError:
                    continue
                except Exception:  # noqa: BLE001 - ConnectionClosed propagates to caller
                    raise
                handle_raw(msg if isinstance(msg, str) else msg.decode("utf-8", "replace"))
            return "session stopped"
        finally:
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------

    def _settle(self, round_id: int, data: dict[str, Any], pending: dict[str, Any] | None) -> None:
        raw_f = data.get("f")
        try:
            crash = Decimal(str(raw_f))
        except (InvalidOperation, ValueError, TypeError):
            crash = Decimal("0")

        self.strategy.register_round(RoundRecord(round_id=round_id, crashed_at=crash))

        bu = pending["bu"] if pending else 0.0
        bx = pending["bx"] if pending else 0.0
        for key in ("bu", "bx"):
            val = _grab(data, key)
            if val is not None:
                if key == "bu":
                    bu = val
                else:
                    bx = val

        if pending is not None and pending["l"] == round_id:
            stake = pending["stake"]
            settled = self.strategy.settle_bet(
                round_id=round_id,
                stake=stake,
                crashed_at=crash,
                cashout_mult=self.target_mult,
            )
            number = self.strategy.rounds_played
            result = "WIN " if settled.won else "LOSS"
            print(
                f"round {number} | f={crash} | stake={stake} | {result} "
                f"profit={settled.profit} | bankroll={self.strategy.session.current_bankroll}",
                flush=True,
            )
        else:
            print(
                f"round {round_id} | f={crash} | no bet | "
                f"bankroll={self.strategy.session.current_bankroll}",
                flush=True,
            )

        self.played.append(
            {
                "f": float(crash),
                "bu": bu,
                "bx": bx,
                "ts": (pending or {}).get("ts") or _ts_str(data.get("ts")),
                "cashout_diffs": (pending or {}).get("cashout_diffs", []),
            },
        )