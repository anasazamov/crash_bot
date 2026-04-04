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
class RiskThresholds:
    """Thresholds that map risk score into an action."""

    normal_max: int = 35
    small_max: int = 60


@dataclass(slots=True)
class RiskWeights:
    """Weights used by the heuristic risk score model."""

    low_multiplier_window: int = 12
    volatility_window: int = 10
    low_multiplier_penalty: int = 45
    volatility_penalty: int = 20
    loss_streak_penalty: int = 18
    drawdown_penalty: int = 25
    deep_crash_penalty: int = 12
    recovery_bonus: int = 10


@dataclass(slots=True)
class StrategyConfig:
    """Configurable strategy settings for a simulator or paper-trading run."""

    target_multiplier: Decimal = field(default_factory=lambda: multiplier("1.70"))
    normal_bet: Decimal = field(default_factory=lambda: money("1.00"))
    small_bet: Decimal = field(default_factory=lambda: money("0.50"))
    session_take_profit: Decimal = field(default_factory=lambda: money("10.00"))
    session_stop_loss: Decimal = field(default_factory=lambda: money("5.00"))
    max_consecutive_losses: int = 4
    thresholds: RiskThresholds = field(default_factory=RiskThresholds)
    weights: RiskWeights = field(default_factory=RiskWeights)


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
