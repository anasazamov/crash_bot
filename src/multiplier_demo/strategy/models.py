from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Sequence


def money(value: str | int | float | Decimal) -> Decimal:
    """Normalize numeric values into 2-decimal money precision."""

    return Decimal(str(value)).quantize(Decimal("0.01"))


def multiplier(value: str | int | float | Decimal) -> Decimal:
    """Normalize multiplier values into 2-decimal precision."""

    return Decimal(str(value)).quantize(Decimal("0.01"))


class DecisionKind(str, Enum):
    NORMAL = "NORMAL"
    SMALL = "SMALL"
    SKIP = "SKIP"
    STOP = "STOP"


@dataclass(slots=True)
class StrategyConfig:
    """Configurable strategy settings for a simulator or paper-trading run.

    Bold-play session: stake is derived from the bankroll/goal gap, so the
    only tunables are the cash-out target and the starting bankroll.
    """

    target_multiplier: Decimal = field(default_factory=lambda: multiplier("2.00"))
    starting_bankroll: Decimal = field(default_factory=lambda: money("87.00"))


@dataclass(slots=True)
class RoundRecord:
    """A settled round from the history feed or simulator."""

    round_id: int
    crashed_at: Decimal
    observed_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc),
    )


@dataclass(slots=True)
class BetDecision:
    """Output from the strategy engine for the next round."""

    kind: DecisionKind
    stake: Decimal
    target_multiplier: Decimal
    risk_score: int
    reasons: list[str] = field(default_factory=list)
    should_stop_session: bool = False


@dataclass(slots=True)
class SettledBet:
    """Result of a previously placed simulated bet."""

    round_id: int
    stake: Decimal
    target_multiplier: Decimal
    crashed_at: Decimal
    won: bool
    profit: Decimal
    settled_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc),
    )


@dataclass(slots=True)
class SessionMetrics:
    """Aggregated session state used by the strategy engine."""

    starting_bankroll: Decimal = field(default_factory=lambda: money("100.00"))
    current_bankroll: Decimal = field(default_factory=lambda: money("100.00"))
    realized_pnl: Decimal = field(default_factory=lambda: money("0.00"))
    rounds_observed: int = 0
    bets_placed: int = 0
    wins: int = 0
    losses: int = 0
    consecutive_losses: int = 0
    # Round-3 monitoring counters (committed design):
    # n = observed rounds, n0 = rounds with f == 1.00, n2 = rounds with f >= 2.
    n: int = 0
    n0: int = 0
    n2: int = 0
    history: list[RoundRecord] = field(default_factory=list)
    settled_bets: list[SettledBet] = field(default_factory=list)

    @property
    def peak_bankroll(self) -> Decimal:
        peak = self.starting_bankroll
        running_balance = self.starting_bankroll
        for bet in self.settled_bets:
            running_balance = money(running_balance + bet.profit)
            peak = max(peak, running_balance)
        return money(peak)

    @property
    def drawdown(self) -> Decimal:
        return money(max(self.peak_bankroll - self.current_bankroll, Decimal("0.00")))

    def recent_history(self, limit: int) -> Sequence[RoundRecord]:
        return self.history[-limit:]
