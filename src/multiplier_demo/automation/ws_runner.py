"""Event-driven runner for the live 1xBet Crash game over the SignalR bridge.

This module is importable on its own (a worker can wire it into any CLI):

- ``capture_methods()``  — capture mode: the human performs ONE manual minimum
  bet and ONE manual cash-out via the existing DOM controls; the discovered
  BET_METHOD / CASHOUT_METHOD names and arg shapes are printed and stored in
  ``config.py``.
- ``WsRunner.run()``     — loop that drains ``__crashEvents``, places bets via
  the captured hub method (DOM fallback) on ``OnBetting``, cashes out at the
  target multiplier, and settles rounds on ``OnCrash`` through the bold-play
  strategy engine, respecting goal / ruin / ROUND_CAP.
"""

from __future__ import annotations

import logging
import re
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

from ..config import BET_METHOD, CASHOUT_METHOD, TARGET_MULT
from ..strategy import RoundRecord, StrategyEngine
from .action_handler import ActionHandler
from .selectors import RealCrashGameSelectors
from .session import BrowserConfig, BrowserSession
from .ws_bridge import (
    WsBridge,
    update_config_methods,
    wait_for_capture,
)

LOGGER = logging.getLogger(__name__)

GAME_URL = "https://mm.1xbet.com/en/games/crash"
CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.py"
READY_TIMEOUT_SECONDS = 45
POLL_SECONDS = 0.25


def open_game(browser: BrowserSession, selectors: RealCrashGameSelectors) -> None:
    """Open the live Crash page and switch into the game iframe."""

    browser.open(GAME_URL)
    browser.wait_for_document_ready()
    browser.switch_to_frame(
        selectors.iframe,
        src_contains=selectors.iframe_src_contains or None,
    )
    browser.wait_for_document_ready()
    browser.wait_for_any_visible(selectors.ready_fallbacks, timeout_seconds=READY_TIMEOUT_SECONDS)


def capture_methods(
    browser: BrowserSession | None = None,
    *,
    timeout_seconds: float = 120.0,
    config_path: Path = CONFIG_PATH,
) -> dict[str, Any]:
    """
    Capture mode CLI path.

    Opens the game, injects the bridge, then waits while the human performs one
    manual minimum bet and one manual cash-out. Prints and stores the
    discovered BET_METHOD / CASHOUT_METHOD names plus arg shapes.
    """

    own_browser = browser is None
    # 'eager' avoids renderer timeouts on the heavy SPA page during capture.
    browser = browser or BrowserSession(
        BrowserConfig(
            headless=False,
            page_load_strategy="eager",
            page_load_timeout_seconds=120,
            script_timeout_seconds=120,
        )
    )
    selectors = RealCrashGameSelectors()
    try:
        if own_browser:
            browser.start()
        open_game(browser, selectors)

        bridge = WsBridge(browser, selectors)
        bridge.install()
        LOGGER.info(
            "Capture mode: perform ONE manual minimum bet, then ONE manual cash-out "
            "(waiting up to %.0fs)...",
            timeout_seconds,
        )
        result = wait_for_capture(bridge, timeout_seconds=timeout_seconds)

        bet_method = result.get("bet_method")
        cashout_method = result.get("cashout_method")
        LOGGER.info("Discovered BET_METHOD=%s", bet_method)
        LOGGER.info("Discovered CASHOUT_METHOD=%s", cashout_method)
        LOGGER.info("Arg shapes: %s", result.get("arg_shapes"))

        if bet_method or cashout_method:
            changed = update_config_methods(config_path, bet_method, cashout_method)
            LOGGER.info("config.py updated with discovered methods: %s", changed)
        else:
            LOGGER.warning(
                "No bet/cash-out hub methods captured; keeping placeholder defaults "
                "in config.py (BET_METHOD=%r, CASHOUT_METHOD=%r).",
                BET_METHOD,
                CASHOUT_METHOD,
            )
        return result
    finally:
        if own_browser:
            browser.stop()


class WsRunner:
    """SignalR-event-driven bold-play loop for the live game."""

    def __init__(
        self,
        browser: BrowserSession,
        strategy: StrategyEngine | None = None,
        *,
        selectors: RealCrashGameSelectors | None = None,
        target_cashout: Decimal | None = None,
        poll_seconds: float = POLL_SECONDS,
        max_wall_clock_seconds: float | None = None,
    ) -> None:
        self.browser = browser
        self.selectors = selectors or RealCrashGameSelectors()
        self.strategy = strategy or StrategyEngine()
        self.target_cashout = (
            Decimal(str(target_cashout)) if target_cashout is not None else Decimal(str(TARGET_MULT))
        )
        self.poll_seconds = poll_seconds
        self.max_wall_clock_seconds = max_wall_clock_seconds
        self.bridge = WsBridge(browser, self.selectors)
        self.actions = ActionHandler(browser, self.selectors)
        self.bet_method = BET_METHOD
        self.cashout_method = CASHOUT_METHOD

    # ------------------------------------------------------------------

    def run(self) -> dict[str, Any]:
        """Run until the strategy session stops (goal / ruin / ROUND_CAP)."""

        self.bridge.install()
        started = time.monotonic()
        bet_placed_round: str | None = None
        stake = Decimal("0")
        cashout_requested = False
        last_event_index = -1

        while not self.strategy.should_stop_session():
            if self.max_wall_clock_seconds and time.monotonic() - started > self.max_wall_clock_seconds:
                LOGGER.info("Wall-clock limit reached; stopping loop.")
                break

            new_events = self.bridge.drain_events()
            for event in new_events:
                last_event_index += 1
                if event.event == "OnBetting" and bet_placed_round is None:
                    stake = self.strategy.next_stake()
                    if stake > Decimal("0"):
                        bet_placed_round = event.round_id
                        cashout_requested = False
                        placed = self._place_bet(stake)
                        LOGGER.info(
                            "BETTING | round=%s | stake=%s | placed=%s",
                            event.round_id,
                            stake,
                            placed,
                        )
                elif event.event == "OnCrash" and bet_placed_round is not None:
                    crash = None
                    raw_f = event.fields.get("f")
                    if raw_f is not None:
                        try:
                            crash = Decimal(str(raw_f))
                        except Exception:  # noqa: BLE001
                            crash = None
                    if crash is None:
                        crash = Decimal("0")
                    self.strategy.register_round(
                        RoundRecord(round_id=len(self.strategy.session.settled_bets) + 1, crashed_at=crash),
                    )
                    settled = self.strategy.settle_bet(
                        round_id=len(self.strategy.session.settled_bets),
                        stake=stake,
                        crashed_at=crash,
                        cashout_mult=self.target_cashout,
                    )
                    LOGGER.info(
                        "CRASHED | round=%s | f=%s | won=%s | profit=%s | bankroll=%s",
                        bet_placed_round,
                        crash,
                        settled.won,
                        settled.profit,
                        self.strategy.session.current_bankroll,
                    )
                    bet_placed_round = None
                    stake = Decimal("0")
                    cashout_requested = False

            # Cash-out check during the live round: poll the DOM multiplier.
            if bet_placed_round is not None and not cashout_requested:
                multiplier = self._read_multiplier()
                if multiplier is not None and multiplier >= self.target_cashout:
                    cashout_requested = self._cashout()
                    LOGGER.info(
                        "Cashout requested | round=%s | multiplier=%s | target=%s | ok=%s",
                        bet_placed_round,
                        multiplier,
                        self.target_cashout,
                        cashout_requested,
                    )

            time.sleep(self.poll_seconds)

        stats = self.strategy.session_state()
        LOGGER.info("WsRunner finished | %s", stats)
        return stats

    # ------------------------------------------------------------------

    def _place_bet(self, stake: Decimal) -> bool:
        """Primary: captured hub method. Fallback: DOM play button."""

        if self.bet_method:
            result = self.bridge.call_hub(self.bet_method, stake)
            if result is not None and result.get("ok"):
                return True
            LOGGER.warning("Hub bet %s failed; falling back to DOM.", self.bet_method)
        return self.actions.place_bet(stake)

    def _cashout(self) -> bool:
        """Primary: captured hub method. Fallback: DOM cash-out click."""

        if self.cashout_method:
            result = self.bridge.call_hub(self.cashout_method)
            if result is not None and result.get("ok"):
                return True
            LOGGER.warning("Hub cashout %s failed; falling back to DOM.", self.cashout_method)
        return self.actions.cashout()

    def _read_multiplier(self) -> Decimal | None:
        text = self.browser.read_visible_text(self.selectors.multiplier, default="")
        match = _MULT_PATTERN.search(text.replace(",", "."))
        if not match:
            return None
        try:
            return Decimal(match.group(1))
        except Exception:  # noqa: BLE001
            return None


_MULT_PATTERN = re.compile(r"(\d+(?:\.\d+)?)")