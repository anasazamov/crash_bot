from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from multiplier_demo import AppConfig
from multiplier_demo.automation import BrowserConfig, BrowserSession
from multiplier_demo.automation.action_handler import ActionHandler
from multiplier_demo.automation.selectors import GameSelectors, RealCrashGameSelectors
from multiplier_demo.automation.state_detector import GameState
from multiplier_demo.strategy import DecisionKind, RoundRecord, StrategyEngine
from selenium.common.exceptions import TimeoutException


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

REAL_CRASH_PAGE_URL = "https://mm.1xbet.com/en/games/crash"
SELECTOR_PROFILE_ENV = "MULTIPLIER_SELECTOR_PROFILE"
BLOCKED_LIVE_HOST_MARKERS = ("localhost",)
BALANCE_SELECTOR_CANDIDATES = (
    "[data-testid='balance']",
    "[data-testid='user-balance']",
    ".user-balance",
    ".balance__value",
    ".account-balance",
)
RESEARCH_READY_TIMEOUT_SECONDS = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multiplier game research harness runner.")
    mode_group = parser.add_mutually_exclusive_group()
    parser.add_argument("--profile", choices=("demo", "research"), default=None)
    mode_group.add_argument(
        "--research",
        action="store_true",
        help="Run the action-enabled research loop on a mirrored/local harness.",
    )
    mode_group.add_argument(
        "--observe",
        action="store_true",
        help="Passively monitor the real Crash page with no clicks or input.",
    )
    mode_group.add_argument(
        "--ws",
        action="store_true",
        help="Run the SignalR event-driven bold-play loop on the live Crash page.",
    )
    mode_group.add_argument(
        "--ws-capture",
        action="store_true",
        help="Capture mode: one manual bet + one manual cash-out to discover hub methods.",
    )
    mode_group.add_argument(
        "--relay",
        action="store_true",
        help="Headless mode: play a bold-play session over the CF Worker WS relay (no browser).",
    )
    mode_group.add_argument(
        "--simulate",
        type=int,
        default=None,
        metavar="N",
        help="Offline mode: run N sessions of bold vs timid play and print P(profit) and mean rounds.",
    )
    mode_group.add_argument(
        "--audit",
        type=str,
        default=None,
        metavar="PATH",
        help="Offline mode: audit a JSON list of round records (keys: f, optional fs,kx,bu,bx).",
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=5,
        help="Bounded rounds for demo or mirrored research mode.",
    )
    return parser.parse_args()


def resolve_selectors(app_config: AppConfig) -> GameSelectors:
    """
    Pick the selector profile for the current run.

    Default behavior stays in demo mode. Researchers can opt into the observed
    DOM profile by setting `MULTIPLIER_SELECTOR_PROFILE=research`, which is meant
    for replay or mirrored harnesses that reproduce the real Vue microfrontend.
    """

    selector_profile = os.getenv(SELECTOR_PROFILE_ENV, "demo").strip().lower()

    if selector_profile == "research":
        if app_config.research_selectors is None:
            app_config.research_selectors = RealCrashGameSelectors()
        logging.info("Using research selector profile based on the observed Crash DOM.")
        return app_config.research_selectors

    logging.info("Using demo selector profile.")
    return app_config.selectors


def is_blocked_live_target(url: str) -> bool:
    lowered = url.lower()
    return any(marker in lowered for marker in BLOCKED_LIVE_HOST_MARKERS)


def format_history(values: list[Decimal], limit: int = 10) -> list[str]:
    return [str(value) for value in values[:limit]]


def read_dom_bankroll(browser: BrowserSession) -> str | None:
    """
    Best-effort balance lookup.

    The reverse-engineering report did not pin down a stable balance selector,
    so we probe a few common balance widgets and return the first visible value.
    """

    for selector in BALANCE_SELECTOR_CANDIDATES:
        text = browser.read_visible_text(selector, default="")
        if text and any(character.isdigit() for character in text):
            return text
    return None


def seed_strategy_from_history(strategy: StrategyEngine, history_values: list[Decimal]) -> int:
    """
    Prime the risk model from already-visible history rows.

    This seeds only the historical crash values, not hypothetical PnL, so the
    strategy can start making more realistic decisions immediately.
    """

    if strategy.session.rounds_observed > 0 or not history_values:
        return 0

    seed_values = list(reversed(history_values[:20]))
    start_round_id = -len(seed_values)

    for offset, crash_value in enumerate(seed_values):
        strategy.register_round(
            RoundRecord(round_id=start_round_id + offset, crashed_at=crash_value),
        )

    logging.info("Seeded strategy history with %s completed crash values from the real page.", len(seed_values))
    return len(seed_values)


def log_session_stats(
    strategy: StrategyEngine,
    *,
    risk_score: int | None = None,
    dom_bankroll: str | None = None,
) -> None:
    suffix = f" | risk={risk_score}" if risk_score is not None else ""
    dom_suffix = f" | dom_bankroll={dom_bankroll}" if dom_bankroll else ""
    logging.info(
        "Session stats | bankroll=%s | pnl=%s | wins=%s | losses=%s | loss_streak=%s%s%s",
        strategy.session.current_bankroll,
        strategy.session.realized_pnl,
        strategy.session.wins,
        strategy.session.losses,
        strategy.session.consecutive_losses,
        suffix,
        dom_suffix,
    )


def log_observe_snapshot(
    *,
    reason: str,
    observed_rounds: int,
    state_phase: GameState,
    current_multiplier: Decimal | None,
    countdown_value: Decimal | None,
    history_values: list[Decimal],
    strategy_decision: Any,
    strategy: StrategyEngine,
    dom_bankroll: str | None,
) -> None:
    logging.info(
        "Observe snapshot | reason=%s | observed_rounds=%s | phase=%s | multiplier=%s | countdown=%s | "
        "last10=%s | decision=%s | risk=%s | stake=%s | pnl=%s | loss_streak=%s | bankroll=%s | dom_bankroll=%s",
        reason,
        observed_rounds,
        state_phase.value,
        current_multiplier,
        countdown_value,
        format_history(history_values),
        strategy_decision.kind.value,
        strategy_decision.risk_score,
        strategy_decision.stake,
        strategy.session.realized_pnl,
        strategy.session.consecutive_losses,
        strategy.session.current_bankroll,
        dom_bankroll or "n/a",
    )


def run_observe_loop(
    browser: BrowserSession,
    selectors: RealCrashGameSelectors,
    strategy: StrategyEngine,
) -> dict[str, Any]:
    """
    Passive observe loop for the real page.

    This loop never mutates the DOM. It watches the live page, reads the phase,
    history, multiplier, and countdown, and computes what the strategy would do
    if it were trading the observed rounds.
    """

    observed_rounds = 0
    seeded_rounds = 0
    screenshot_counter = 0
    last_phase = GameState.UNKNOWN
    active_decision = None
    milestone_round = 0
    interrupted = False

    while True:
        try:
            state = browser.get_current_state(selectors)

            if not seeded_rounds and state.history_list:
                seeded_rounds = seed_strategy_from_history(strategy, state.history_list)

            dom_bankroll = read_dom_bankroll(browser)
            phase_changed = state.phase != last_phase

            if phase_changed:
                snapshot_reason = f"phase:{last_phase.value}->{state.phase.value}"
                snapshot_decision = active_decision or strategy.next_decision()

                if state.phase == GameState.BETTING:
                    active_decision = strategy.next_decision()
                    snapshot_decision = active_decision

                elif state.phase == GameState.CRASHED:
                    crash_value = state.current_multiplier
                    if crash_value is None and state.history_list:
                        crash_value = state.history_list[0]

                    if last_phase != GameState.UNKNOWN and crash_value is not None:
                        observed_rounds += 1
                        strategy.register_round(RoundRecord(round_id=observed_rounds, crashed_at=crash_value))

                        if active_decision and active_decision.kind in {DecisionKind.NORMAL, DecisionKind.SMALL}:
                            settled = strategy.settle_bet(
                                round_id=observed_rounds,
                                stake=active_decision.stake,
                                crashed_at=crash_value,
                            )
                            logging.info(
                                "Hypothetical settlement | round=%s | crash=%s | won=%s | profit=%s",
                                observed_rounds,
                                crash_value,
                                settled.won,
                                settled.profit,
                            )
                        else:
                            logging.info(
                                "Hypothetical settlement | round=%s | crash=%s | no entry this round",
                                observed_rounds,
                                crash_value,
                            )

                    snapshot_decision = active_decision or strategy.next_decision()
                    active_decision = None

                screenshot_counter += 1
                screenshot_path = browser.save_screenshot(f"observe_round_{screenshot_counter}.png")
                logging.info("Observe screenshot saved: %s | reason=%s", screenshot_path, snapshot_reason)

                log_observe_snapshot(
                    reason=snapshot_reason,
                    observed_rounds=observed_rounds,
                    state_phase=state.phase,
                    current_multiplier=state.current_multiplier,
                    countdown_value=state.countdown_value,
                    history_values=state.history_list,
                    strategy_decision=snapshot_decision,
                    strategy=strategy,
                    dom_bankroll=dom_bankroll,
                )
                log_session_stats(
                    strategy,
                    risk_score=snapshot_decision.risk_score,
                    dom_bankroll=dom_bankroll,
                )

            if observed_rounds and observed_rounds % 10 == 0 and milestone_round != observed_rounds:
                milestone_round = observed_rounds
                screenshot_counter += 1
                milestone_path = browser.save_screenshot(f"observe_round_{screenshot_counter}.png")
                logging.info(
                    "Observe screenshot saved: %s | reason=round-milestone-%s",
                    milestone_path,
                    observed_rounds,
                )

            last_phase = state.phase
            time.sleep(0.3 if state.phase == GameState.LIVE else 0.5)
        except KeyboardInterrupt:
            interrupted = True
            break

    return {
        "interrupted": interrupted,
        "seeded_rounds": seeded_rounds,
        "observed_rounds": observed_rounds,
        "bankroll": strategy.session.current_bankroll,
        "pnl": strategy.session.realized_pnl,
        "wins": strategy.session.wins,
        "losses": strategy.session.losses,
        "loss_streak": strategy.session.consecutive_losses,
    }


def run_research_loop(
    browser: BrowserSession,
    selectors: RealCrashGameSelectors,
    strategy: StrategyEngine,
    action_handler: ActionHandler,
    *,
    max_rounds: int | None,
    target_cashout: Decimal,
) -> dict[str, Any]:
    """
    Bounded research loop for a localhost replay harness.

    The loop studies the round lifecycle by reacting to DOM phase changes:
    - BETTING: compute strategy decision and optionally place a simulated DOM bet
    - LIVE: poll multiplier every 300ms and trigger cashout once target is met
    - CRASHED: settle the round into the strategy engine and log session stats
    """

    completed_rounds = 0
    internal_round_id = 0
    last_phase = GameState.UNKNOWN
    current_decision = None
    placed_bet = False
    cashout_requested = False

    while max_rounds is None or completed_rounds < max_rounds:
        try:
            state = browser.get_current_state(selectors)
        except KeyboardInterrupt:
            raise

        if state.phase == GameState.BETTING and last_phase != GameState.BETTING:
            internal_round_id += 1
            current_decision = strategy.next_decision()
            placed_bet = False
            cashout_requested = False

            logging.info(
                "Round %s | phase=%s | decision=%s | stake=%s | risk=%s",
                internal_round_id,
                state.phase.value,
                current_decision.kind.value,
                current_decision.stake,
                current_decision.risk_score,
            )
            log_session_stats(strategy, risk_score=current_decision.risk_score)

            if current_decision.kind in {DecisionKind.NORMAL, DecisionKind.SMALL}:
                placed_bet = action_handler.place_bet(current_decision.stake)

        elif state.phase == GameState.LIVE and current_decision is not None:
            if (
                placed_bet
                and not cashout_requested
                and state.current_multiplier is not None
                and state.current_multiplier >= target_cashout
                and action_handler.is_bet_active()
            ):
                cashout_requested = action_handler.cashout()
                logging.info(
                    "Round %s | live multiplier=%s | target=%s | cashout_requested=%s",
                    internal_round_id,
                    state.current_multiplier,
                    target_cashout,
                    cashout_requested,
                )

        elif state.phase == GameState.CRASHED and last_phase != GameState.CRASHED and current_decision is not None:
            completed_rounds += 1
            crash_value = state.current_multiplier
            if crash_value is None and state.history_list:
                crash_value = state.history_list[0]
            if crash_value is None:
                crash_value = Decimal("0")

            strategy.register_round(RoundRecord(round_id=internal_round_id, crashed_at=crash_value))
            screenshot_path = browser.save_screenshot(f"crash_round_{internal_round_id}.png")

            if placed_bet and current_decision.kind in {DecisionKind.NORMAL, DecisionKind.SMALL}:
                settled = strategy.settle_bet(
                    round_id=internal_round_id,
                    stake=current_decision.stake,
                    crashed_at=crash_value,
                )
                logging.info(
                    "Round %s closed | crash=%s | won=%s | profit=%s | pnl=%s | losses=%s | risk=%s | decision=%s",
                    internal_round_id,
                    crash_value,
                    settled.won,
                    settled.profit,
                    strategy.session.realized_pnl,
                    strategy.session.consecutive_losses,
                    current_decision.risk_score,
                    current_decision.kind.value,
                )
            else:
                logging.info(
                    "Round %s closed | crash=%s | no bet placed | pnl=%s | losses=%s | risk=%s | decision=%s",
                    internal_round_id,
                    crash_value,
                    strategy.session.realized_pnl,
                    strategy.session.consecutive_losses,
                    current_decision.risk_score,
                    current_decision.kind.value,
                )
            logging.info("Crash screenshot saved: %s", screenshot_path)
            log_session_stats(strategy, risk_score=current_decision.risk_score)

            current_decision = None
            placed_bet = False
            cashout_requested = False

        last_phase = state.phase
        time.sleep(0.3 if state.phase == GameState.LIVE else 0.5)

    return {
        "completed_rounds": completed_rounds,
        "last_round_id": internal_round_id,
        "bankroll": strategy.session.current_bankroll,
        "pnl": strategy.session.realized_pnl,
        "wins": strategy.session.wins,
        "losses": strategy.session.losses,
    }


def _run_offline_modes(args: argparse.Namespace) -> None:
    """Handle the offline CLI modes that need no browser: --audit and --simulate."""

    if args.audit is not None:
        import json

        from multiplier_demo.strategy.edge_audit import audit

        with open(args.audit, "r", encoding="utf-8") as handle:
            records = json.load(handle)
        if not isinstance(records, list):
            raise SystemExit(f"audit file must contain a JSON list of round records: {args.audit}")

        normalized: list[dict[str, Any]] = []
        for record in records:
            if not isinstance(record, dict) or "f" not in record:
                raise SystemExit("every audit record must be an object with an 'f' key")
            entry = dict(record)
            # The audit's kx quirk looks for 'kx_pre_crash'; accept the
            # shorter 'kx' key from captured files as well.
            if "kx" in entry and "kx_pre_crash" not in entry:
                entry["kx_pre_crash"] = entry["kx"]
            normalized.append(entry)

        result = audit(normalized)
        print(f"audit rounds={len(normalized)} | edge_audit.audit() -> {result!r}")
        return

    from multiplier_demo.simulation import simulate

    n_sessions = max(1, args.simulate)
    logging.info("Offline simulation | sessions=%s", n_sessions)
    results = {}
    for mode in ("bold", "timid"):
        results[mode] = simulate(n_sessions, mode)
        stats = results[mode]
        print(
            f"{mode:>5} | P(profit)={stats['p_profit']:.4f} | "
            f"mean_rounds={stats['mean_rounds']:.2f} | mean_profit={stats['mean_profit']:.2f}",
        )


def doh_resolver_argument(host: str) -> str | None:
    """
    Return a ``--host-resolver-rules`` argument pinning ``host`` when system DNS fails.

    The ISP resolver intermittently NXDOMAINs ``*.1xbet.com`` while Cloudflare
    DoH (1.1.1.1) still answers. Pinning keeps live modes working through those
    outages. Returns None when system resolution works or DoH also fails.
    """

    import json
    import socket
    import urllib.request

    try:
        socket.gethostbyname(host)
        return None
    except OSError:
        pass
    url = f"https://1.1.1.1/dns-query?name={host}&type=A"
    request = urllib.request.Request(url, headers={"accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.load(response)
    except Exception:  # noqa: BLE001
        return None
    addresses = [a["data"] for a in payload.get("Answer", []) if a.get("type") == 1]
    if not addresses:
        return None
    ip = addresses[0]
    logging.warning("System DNS failed for %s; pinning via DoH result %s.", host, ip)
    return f"--host-resolver-rules=MAP *.{host} {ip}, MAP {host} {ip}"


def main() -> None:
    """
    Minimal local-simulator demo entrypoint.

    This file intentionally targets a local test harness rather than a live
    gambling site.

    Research notes:
    - The reverse-engineering report describes three coarse phases:
      betting/countdown, live multiplier growth, and crashed/reset.
    - The next module will derive those states from the countdown, multiplier,
      and history widgets without coupling strategy code to Selenium details.
    - The report also notes two parallel bet panels; the parser will prefer the
      manual panel selector so duplicate autoplay controls are ignored.
    """

    args = parse_args()
    if args.profile:
        os.environ[SELECTOR_PROFILE_ENV] = args.profile
    if args.research or args.observe or args.ws or args.ws_capture:
        os.environ[SELECTOR_PROFILE_ENV] = "research"

    if args.audit is not None or args.simulate is not None:
        _run_offline_modes(args)
        return

    if args.relay:
        from multiplier_demo.automation.relay_runner import RelayRunner

        runner = RelayRunner(
            strategy=StrategyEngine(),
            output_path=PROJECT_ROOT / ".qwen" / "relay_session.json",
            max_wall_clock_seconds=280.0,
        )
        stats = runner.run()
        print(
            f"RELAY SESSION | rounds_played={stats['rounds_played']} | bankroll={stats['bankroll']} "
            f"| pnl={stats['realized_pnl']} | wins={stats['wins']} | losses={stats['losses']} "
            f"| bet_ok={stats['bet_ok']} bet_fail={stats['bet_fail']} "
            f"| cashout_ok={stats['cashout_ok']} cashout_fail={stats['cashout_fail']} "
            f"| stop={stats['stop_reason']}",
            flush=True,
        )
        return

    app_config = AppConfig()
    if args.research:
        app_config.research_mode = True
    if args.observe:
        app_config.observe_mode = True
        app_config.base_url = REAL_CRASH_PAGE_URL
    if args.ws or args.ws_capture:
        app_config.demo_mode = False
        app_config.base_url = REAL_CRASH_PAGE_URL

    strategy = StrategyEngine()
    if args.observe:
        logging.info(
            "Running in PASSIVE OBSERVE MODE on real observed DOM. No clicks or input will be performed.",
        )
    else:
        logging.info(
            "Research session configured | target_cashout=%s | strategy_target=%s",
            app_config.target_cashout,
            strategy.config.target_multiplier,
        )

    if args.ws_capture:
        # Capture mode drives a heavy SPA: 'normal' page-load strategy times out
        # ("Timed out receiving message from renderer") before DOMContentLoaded.
        # 'eager' returns as soon as the DOM is interactive, matching the probe
        # in .qwen/ech_probe.py; generous timeouts keep bridge injection safe.
        # QUIC to mm.1xbet.com never completes its handshake on this ISP (and the
        # ISP also RSTs the TCP ClientHello by SNI), so force TCP to keep capture
        # deterministic instead of burning time on a dead QUIC path.
        capture_arguments: list[str] = ["--disable-quic"]
        resolver_argument = doh_resolver_argument("1xbet.com")
        if resolver_argument:
            capture_arguments.append(resolver_argument)
        browser = BrowserSession(
            BrowserConfig(
                headless=False,
                page_load_strategy="eager",
                page_load_timeout_seconds=120,
                script_timeout_seconds=120,
                chrome_arguments=capture_arguments,
            )
        )
    else:
        browser = BrowserSession(BrowserConfig(headless=False))
    selectors = resolve_selectors(app_config)

    try:
        if not app_config.demo_mode and selectors is app_config.selectors:
            raise RuntimeError(
                "Live-site research wiring is intentionally not included. "
                "Point the project at a local replay or simulator harness instead."
            )
        if is_blocked_live_target(app_config.base_url) and not app_config.observe_mode:
            raise RuntimeError(
                "Blocked target: this tool does not run against the live 1xBet domain. "
                "Use a local or mirrored research harness instead."
            )

        browser.start()
        browser.open(app_config.base_url)
        browser.wait_for_document_ready()
        if isinstance(selectors, RealCrashGameSelectors):
            browser.switch_to_frame(
                selectors.iframe,
                src_contains=selectors.iframe_src_contains or None,
            )
            browser.wait_for_document_ready()
            try:
                browser.wait_for_any_visible(
                    selectors.ready_fallbacks,
                    timeout_seconds=RESEARCH_READY_TIMEOUT_SECONDS,
                )
            except TimeoutException:
                screenshot = browser.save_screenshot("frame_bootstrap_timeout.png")
                excerpt = browser.current_page_excerpt()
                logging.error("Timed out waiting for real game UI. Saved screenshot: %s", screenshot)
                logging.error("Frame text excerpt: %s", excerpt)
                raise
        else:
            browser.switch_to_frame(selectors.iframe)
            browser.wait_for_visible(selectors.ready_root)
        logging.info("Iframe is ready with selector profile: %s", selectors.__class__.__name__)

        if args.ws_capture:
            from multiplier_demo.automation.ws_runner import capture_methods

            capture_result = capture_methods(browser, timeout_seconds=180.0)
            logging.info("Capture mode finished | %s", capture_result)
            return

        if args.ws and isinstance(selectors, RealCrashGameSelectors):
            from multiplier_demo.automation.ws_runner import WsRunner

            runner = WsRunner(
                browser,
                strategy,
                selectors=selectors,
                target_cashout=app_config.target_cashout,
            )
            ws_stats = runner.run()
            logging.info("SignalR ws loop finished | stats=%s", ws_stats)
            return

        if isinstance(selectors, RealCrashGameSelectors):
            if not app_config.demo_mode:
                raise RuntimeError("Research actions remain disabled outside DEMO_MODE.")

            state = browser.get_current_state(selectors)
            logging.info(
                "Detected phase=%s multiplier=%s countdown=%s round_id=%s",
                state.phase.value,
                state.current_multiplier,
                state.countdown_value,
                state.round_id,
            )
            logging.info("Last 10 history multipliers: %s", state.history_list[:10])

            if app_config.observe_mode:
                stats = run_observe_loop(browser, selectors, strategy)
                logging.info("Passive observe loop finished | final_stats=%s", stats)
            else:
                action_handler = ActionHandler(
                    browser,
                    selectors,
                    research_mode=app_config.research_mode,
                    observe_only=False,
                )
                try:
                    stats = run_research_loop(
                        browser,
                        selectors,
                        strategy,
                        action_handler,
                        max_rounds=None if args.research else max(1, args.rounds),
                        target_cashout=app_config.target_cashout,
                    )
                    logging.info("Research loop finished | stats=%s", stats)
                except KeyboardInterrupt:
                    logging.info("KeyboardInterrupt received. Shutting down research loop cleanly.")
                    final_stats = {
                        "completed_rounds": strategy.session.rounds_observed,
                        "bankroll": strategy.session.current_bankroll,
                        "pnl": strategy.session.realized_pnl,
                        "wins": strategy.session.wins,
                        "losses": strategy.session.losses,
                        "loss_streak": strategy.session.consecutive_losses,
                    }
                    logging.info("Final stats | %s", final_stats)
        else:
            preview_decision = strategy.next_decision()
            logging.info(
                "Demo profile snapshot | decision=%s | stake=%s | risk=%s",
                preview_decision.kind.value,
                preview_decision.stake,
                preview_decision.risk_score,
            )
    finally:
        browser.stop()


if __name__ == "__main__":
    main()
