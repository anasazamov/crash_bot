from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .automation.selectors import GameSelectors

DEMO_MODE = True

# --- Cloudflare Worker relay proxy (empty = direct connection) ---
PROXY_URL = ""

# --- Committed algorithm constants (senior quant design, do not redesign) ---
# Defined before the strategy import below: strategy.edge_audit/engine import
# these constants, and importing .strategy triggers this module's import chain.
RTP = 0.97
TARGET_MULT = 2.0
GOAL_FACTOR = 1.5
ROUND_CAP = 10
CURRENCY = 87
KS_PVAL_FAIL = 0.05
CORR_THRESH = 0.03
EXPLOIT_R2 = 0.02
# --- Round-3 monitoring / HALT rule (committed design) ---
# Halt the session once n >= HALT_N rounds are observed and the share of
# rounds reaching 2x (p2 = n2/n) stays below HALT_P2.
HALT_N = 5000
HALT_P2 = 0.465

# --- SignalR hub method names (placeholder defaults) ---
# Capture mode (automation.ws_runner.capture_methods) overwrites these with the
# names discovered from window.__crashInvokes. The placeholders below are
# guesses only; DOM clicks remain the fallback until capture has run.
BET_METHOD = "Bet"          # live-probed 2026-12-19 via WS relay: PlaceBet -> HubException "Method does not exist"; Bet -> ok
CASHOUT_METHOD = "CashOut"  # live-probed: CashOut ok (cashOut also accepted, case-insensitive hub?)
# Prefix-mode WS relay: append urlencoded wss:// target, e.g. RELAY_WS_URL + quote("wss://mm.1xbet.com/games-frame/sockets/crash?...")
# See scripts/ws_collector.py for a working headless client (no browser needed).
RELAY_WS_URL = "wss://crash-relay.crashbot-relay.workers.dev/r/"

from .strategy.models import StrategyConfig  # noqa: E402


@dataclass(slots=True)
class AppConfig:
    """
    Top-level application configuration.

    `DEMO_MODE` is intentionally enabled by default. The default target remains
    a local simulator or replay harness rather than a live gambling site.
    """

    demo_mode: bool = DEMO_MODE
    base_url: str = "https://mm.1xbet.com/en/games/crash"
    research_mode: bool = False
    observe_mode: bool = False
    log_dir: Path = field(default_factory=lambda: Path("logs"))
    selectors: GameSelectors = field(default_factory=GameSelectors)
    research_selectors: GameSelectors | None = None
    target_cashout: Decimal = field(default_factory=lambda: Decimal("2.0"))
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
