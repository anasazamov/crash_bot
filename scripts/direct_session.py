"""Live bold-play session over the direct SignalR WS client (no browser).

Flow: connect -> Account -> on each OnStart place the bold stake with
auto-cashout x=TARGET_MULT -> settle on OnCrash (using the cashout multiple
from OnCashouts when it matches our bet, else TARGET_MULT) -> record rounds to
artifacts\\direct_rounds_<UTCts>.json -> stop after --rounds N or the engine
HALT rule.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from multiplier_demo.automation.direct_client import (  # noqa: E402
    HOST_FALLBACK_CHAIN,
    DirectCrashClient,
    account_id_from_token,
)
from multiplier_demo.config import TARGET_MULT  # noqa: E402
from multiplier_demo.strategy.engine import StrategyEngine  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Direct WS bold-play session.")
    parser.add_argument("--rounds", type=int, default=20, help="Stop after N rounds.")
    parser.add_argument("--host", default=None, help="Force a specific WS host.")
    parser.add_argument("--timeout", type=int, default=1200, help="Overall seconds.")
    parser.add_argument(
        "--hours",
        type=float,
        default=None,
        help="Continuous mode: run until this many hours elapsed (overrides --rounds cap).",
    )
    return parser.parse_args()


def find_cashout_mult(cashouts_message: dict, stage: int, stake: Decimal) -> Decimal | None:
    """Extract our bet's cashout multiple from an OnCashouts push, if present.

    The OnCashouts argument shape is not pinned down in the HAR; this tries the
    plausible shapes (list of dicts, dict keyed by stage) and matches on stage
    and stake. Returns None when no match is found.
    """

    args = cashouts_message.get("arguments") or []
    candidates: list = []
    for arg in args:
        if isinstance(arg, list):
            candidates.extend(item for item in arg if isinstance(item, dict))
        elif isinstance(arg, dict):
            candidates.append(arg)
    for item in candidates:
        if int(item.get("stage", item.get("l", -1))) != stage:
            continue
        bet = item.get("bet")
        if bet is not None and Decimal(str(bet)) != stake:
            continue
        x = item.get("x", item.get("cashout"))
        if x is not None:
            return Decimal(str(x))
        return Decimal(str(TARGET_MULT))
    return None


async def run_session(args: argparse.Namespace) -> int:
    engine = StrategyEngine()
    client = DirectCrashClient()
    rounds: list[dict] = []
    current: dict | None = None  # pending bet for the live round
    started_at = datetime.now(timezone.utc)
    ts = started_at.strftime("%Y%m%d_%H%M%S")

    # Continuous mode: run until the wall-clock deadline, ignore round cap/halt.
    continuous = args.hours is not None and args.hours > 0
    deadline = (
        time.monotonic() + args.hours * 3600.0 if continuous else None
    )

    # ---- logging: artifacts\session_<ts>.log ----
    log_path = PROJECT_ROOT / "artifacts" / f"session_{ts}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("direct_session")
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)

    # ---- real balance tracking ----
    real_balance: Decimal | None = None
    starting_balance: Decimal | None = None

    def on_balance(message: dict) -> None:
        nonlocal real_balance, starting_balance
        arg = (message.get("arguments") or [{}])[0]
        if not isinstance(arg, dict) or "v" not in arg:
            return
        value = Decimal(str(arg["v"]))
        if starting_balance is None:
            starting_balance = value
        real_balance = value
        pnl = real_balance - starting_balance
        logger.info(
            "balance=%s pnl=%s rounds_played=%d", real_balance, pnl, engine.rounds_played
        )

    def on_start(message: dict) -> None:
        nonlocal current
        arg = (message.get("arguments") or [{}])[0]
        stage = int(arg.get("l", -1))
        if current is not None or stage < 0:
            return
        if not continuous and (engine.should_stop_session() or engine.rounds_played >= args.rounds):
            return
        stake = engine.next_stake()
        if stake <= Decimal("0"):
            return
        current = {"l": stage, "stake": stake, "cashout_mult": Decimal(str(TARGET_MULT))}
        asyncio.ensure_future(client.bet(stage, float(stake), TARGET_MULT))

    def on_cashouts(message: dict) -> None:
        if current is None:
            return
        arg = (message.get("arguments") or [{}])[0]
        stage = int(arg.get("l", arg.get("stage", current["l"]))) if isinstance(arg, dict) else current["l"]
        mult = find_cashout_mult(message, current["l"], current["stake"])
        if mult is not None:
            current["cashout_mult"] = mult

    def on_crash(message: dict) -> None:
        nonlocal current
        arg = (message.get("arguments") or [{}])[0]
        stage = int(arg.get("l", -1))
        crash = Decimal(str(arg.get("f")))
        if current is None or stage != current["l"]:
            return
        stake = current["stake"]
        cashout_mult = current["cashout_mult"]
        settled = engine.settle_bet(
            round_id=engine.rounds_played + 1,
            stake=stake,
            crashed_at=crash,
            cashout_mult=cashout_mult,
        )
        engine.rounds_played += 1
        won = settled.won
        rounds.append(
            {
                "l": stage,
                "crash": float(crash),
                "stake": float(stake),
                "cashout_mult": float(cashout_mult),
                "won": won,
                "bankroll": float(engine.session.current_bankroll),
            }
        )
        line = (
            f"round {engine.rounds_played}: f={crash} stake={stake} "
            f"x={cashout_mult} {'WIN' if won else 'LOSS'} bankroll={engine.session.current_bankroll}"
        )
        if real_balance is not None and starting_balance is not None:
            line += f" real_balance={real_balance} pnl={real_balance - starting_balance}"
        print(line, flush=True)
        logger.info("%s", line)
        current = None

    client.register("OnStart", on_start)
    client.register("OnCashouts", on_cashouts)
    client.register("OnCrash", on_crash)
    client.register("Balance", on_balance)

    async def driver() -> None:
        """Connect, and in continuous mode reconnect on any drop until deadline."""
        backoff = 5.0
        while True:
            if deadline is not None and time.monotonic() >= deadline:
                return
            try:
                await client.connect(args.host)
            except Exception as exc:  # noqa: BLE001 - network blip / all hosts down
                logger.warning("connection failed: %s; retrying in %.0fs", exc, backoff)
                print(f"WARNING: connection failed: {exc}; retrying in {backoff:.0f}s", flush=True)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2.0, 60.0)
                continue
            # connect() returned: clean close or non-continuous single shot.
            if not continuous:
                return
            logger.info("connection closed; reconnecting")
            print("Connection closed; reconnecting...", flush=True)
            backoff = 5.0

    async def balance_refresher() -> None:
        """Re-send Account every ~10 min; the server answers with a Balance push."""
        while True:
            await asyncio.sleep(600)
            if account_id is None or client.ws is None:
                continue
            try:
                await client.account(account_id)
                logger.info("periodic Account call sent (balance refresh)")
            except Exception as exc:  # noqa: BLE001
                logger.warning("periodic Account call failed: %s", exc)

    print("[direct_session] Loading tokens...", flush=True)
    client.load_tokens()
    print(f"[direct_session] RT loaded: {bool(client.refresh_token)}, AT loaded: {bool(client.access_token)}", flush=True)
    account_id = account_id_from_token(client.refresh_token or "")
    if account_id is None:
        print("WARNING: could not derive account id from token; skipping Account call.", flush=True)
    else:
        print(f"[direct_session] Account ID: {account_id}", flush=True)
        # Account must be sent right after handshake; wrap connect to do it.
        import websockets

        async def connect_with_account(host: str | None = None, connect_timeout: float = 30.0) -> None:
            client.load_tokens()
            hosts = [host] if host else list(HOST_FALLBACK_CHAIN)
            last_error: Exception | None = None
            for candidate in hosts:
                print(f"[session] Trying host: {candidate}", flush=True)
                try:
                    print(f"[session] Ensuring token for {candidate}...", flush=True)
                    client.ensure_token(candidate)
                    print(f"[session] Connecting WS to {candidate}...", flush=True)
                    ws = await asyncio.wait_for(
                        websockets.connect(client.ws_url(candidate), max_size=2**22),
                        timeout=connect_timeout
                    )
                    try:
                        client.ws = ws
                        client.connected_host = candidate
                        print(f"[session] Connected to {candidate}", flush=True)
                        await client._handshake()
                        print(f"[session] Sending Account({account_id})...", flush=True)
                        await client.account(account_id)
                        print("[session] Account sent, entering recv loop", flush=True)
                        await client._recv_loop()
                    finally:
                        await ws.close()
                    return
                except Exception as exc:  # noqa: BLE001
                    print(f"[session] Host {candidate} failed: {exc}", flush=True)
                    last_error = exc
                    client.ws = None
            raise RuntimeError(f"All hosts failed: {last_error}") from last_error

        client.connect = connect_with_account  # type: ignore[method-assign]

    refresher = asyncio.create_task(balance_refresher())
    try:
        if continuous:
            remaining = max(deadline - time.monotonic(), 1.0)
            await asyncio.wait_for(driver(), timeout=remaining)
        else:
            await asyncio.wait_for(driver(), timeout=args.timeout)
    except (asyncio.TimeoutError, KeyboardInterrupt):
        print("Session interrupted/timeout; writing partial rounds.")
        logger.info("session interrupted/timeout")
    finally:
        refresher.cancel()

    out_path = PROJECT_ROOT / "artifacts" / f"direct_rounds_{ts}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rounds, indent=2), encoding="utf-8")

    session = engine.session
    delta = session.current_bankroll - session.starting_bankroll
    real_line = ""
    if real_balance is not None and starting_balance is not None:
        real_line = (
            f"real_balance={real_balance} starting_balance={starting_balance} "
            f"real_pnl={real_balance - starting_balance}"
        )
        logger.info("final %s", real_line)
    print("--- summary ---")
    print(f"rounds_played={engine.rounds_played} n={session.n} n0={session.n0} n2={session.n2}")
    print(f"p2={engine.p2():.4f} bankroll_delta={delta} final_bankroll={session.current_bankroll}")
    if real_line:
        print(real_line)
    print(f"halted={engine.halted} rounds_file={out_path} log_file={log_path}")
    return 0


def main() -> None:
    print("[direct_session] Starting...", flush=True)
    args = parse_args()
    print(f"[direct_session] args: rounds={args.rounds}, host={args.host}, timeout={args.timeout}s", flush=True)
    raise SystemExit(asyncio.run(run_session(args)))


if __name__ == "__main__":
    main()