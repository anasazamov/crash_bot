from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import pstdev

from .models import (
    BetDecision,
    DecisionKind,
    RoundRecord,
    SessionMetrics,
    SettledBet,
    StrategyConfig,
    money,
)


@dataclass(slots=True)
class RiskBreakdown:
    low_multiplier_component: int
    volatility_component: int
    loss_streak_component: int
    drawdown_component: int
    deep_crash_component: int
    recovery_bonus_component: int

    @property
    def total(self) -> int:
        return max(
            0,
            min(
                100,
                self.low_multiplier_component
                + self.volatility_component
                + self.loss_streak_component
                + self.drawdown_component
                + self.deep_crash_component
                - self.recovery_bonus_component,
            ),
        )


class StrategyEngine:
    """Heuristic decision engine for a local multiplier-game simulator."""

    def __init__(
        self,
        config: StrategyConfig | None = None,
        session: SessionMetrics | None = None,
    ) -> None:
        self.config = config or StrategyConfig()
        self.session = session or SessionMetrics()

    def register_round(self, record: RoundRecord) -> None:
        self.session.history.append(record)
        self.session.rounds_observed += 1

    def settle_bet(self, round_id: int, stake: Decimal, crashed_at: Decimal) -> SettledBet:
        won = crashed_at >= self.config.target_multiplier
        gross_profit = stake * (self.config.target_multiplier - Decimal("1.00"))
        profit = gross_profit if won else -stake
        normalized_profit = money(profit)

        self.session.current_bankroll = money(self.session.current_bankroll + normalized_profit)
        self.session.realized_pnl = money(self.session.realized_pnl + normalized_profit)
        self.session.bets_placed += 1

        if won:
            self.session.wins += 1
            self.session.consecutive_losses = 0
        else:
            self.session.losses += 1
            self.session.consecutive_losses += 1

        settled = SettledBet(
            round_id=round_id,
            stake=money(stake),
            target_multiplier=self.config.target_multiplier,
            crashed_at=crashed_at,
            won=won,
            profit=normalized_profit,
        )
        self.session.settled_bets.append(settled)
        return settled

    def next_decision(self) -> BetDecision:
        stop_reason = self._session_stop_reason()
        if stop_reason:
            return BetDecision(
                kind=DecisionKind.STOP,
                stake=money("0"),
                target_multiplier=self.config.target_multiplier,
                risk_score=100,
                reasons=[stop_reason],
                should_stop_session=True,
            )

        breakdown = self._calculate_risk()
        risk_score = breakdown.total
        reasons = self._build_reasons(breakdown)

        if risk_score <= self.config.thresholds.normal_max:
            return BetDecision(
                kind=DecisionKind.NORMAL,
                stake=self.config.normal_bet,
                target_multiplier=self.config.target_multiplier,
                risk_score=risk_score,
                reasons=reasons,
            )

        if risk_score <= self.config.thresholds.small_max:
            return BetDecision(
                kind=DecisionKind.SMALL,
                stake=self.config.small_bet,
                target_multiplier=self.config.target_multiplier,
                risk_score=risk_score,
                reasons=reasons,
            )

        return BetDecision(
            kind=DecisionKind.SKIP,
            stake=money("0"),
            target_multiplier=self.config.target_multiplier,
            risk_score=risk_score,
            reasons=reasons,
        )

    def _session_stop_reason(self) -> str | None:
        if self.session.realized_pnl >= self.config.session_take_profit:
            return "Session take-profit reached."
        if abs(min(self.session.realized_pnl, Decimal("0.00"))) >= self.config.session_stop_loss:
            return "Session stop-loss reached."
        if self.session.consecutive_losses >= self.config.max_consecutive_losses:
            return "Maximum consecutive losses reached."
        return None

    def _calculate_risk(self) -> RiskBreakdown:
        weights = self.config.weights
        target = self.config.target_multiplier

        recent_window = list(self.session.recent_history(weights.low_multiplier_window))
        recent_values = [round_.crashed_at for round_ in recent_window]

        if recent_values:
            low_count = sum(1 for value in recent_values if value < target)
            low_ratio = low_count / len(recent_values)
            low_multiplier_component = round(low_ratio * weights.low_multiplier_penalty)
        else:
            low_multiplier_component = 0

        volatility_window = [
            float(round_.crashed_at)
            for round_ in self.session.recent_history(weights.volatility_window)
        ]
        volatility_component = 0
        if len(volatility_window) >= 3:
            normalized_std = min(pstdev(volatility_window) / 2.0, 1.0)
            volatility_component = round(normalized_std * weights.volatility_penalty)

        loss_streak_component = min(
            self.session.consecutive_losses * weights.loss_streak_penalty,
            weights.loss_streak_penalty * 3,
        )

        drawdown_component = 0
        if self.config.session_stop_loss > 0:
            drawdown_ratio = min(
                float(self.session.drawdown / self.config.session_stop_loss),
                1.0,
            )
            drawdown_component = round(drawdown_ratio * weights.drawdown_penalty)

        deep_crashes = [
            round_ for round_ in self.session.recent_history(3) if round_.crashed_at < Decimal("1.15")
        ]
        deep_crash_component = len(deep_crashes) * weights.deep_crash_penalty

        recovery_rounds = [
            round_ for round_ in self.session.recent_history(5) if round_.crashed_at >= Decimal("2.50")
        ]
        recovery_bonus_component = min(
            len(recovery_rounds) * weights.recovery_bonus,
            weights.recovery_bonus,
        )

        return RiskBreakdown(
            low_multiplier_component=low_multiplier_component,
            volatility_component=volatility_component,
            loss_streak_component=loss_streak_component,
            drawdown_component=drawdown_component,
            deep_crash_component=deep_crash_component,
            recovery_bonus_component=recovery_bonus_component,
        )

    def _build_reasons(self, breakdown: RiskBreakdown) -> list[str]:
        reasons: list[str] = []

        if breakdown.low_multiplier_component:
            reasons.append(
                f"Recent crashes under target increased risk by {breakdown.low_multiplier_component}."
            )
        if breakdown.volatility_component:
            reasons.append(
                f"Recent multiplier volatility added {breakdown.volatility_component} risk points."
            )
        if breakdown.loss_streak_component:
            reasons.append(
                f"Loss streak added {breakdown.loss_streak_component} risk points."
            )
        if breakdown.drawdown_component:
            reasons.append(
                f"Session drawdown added {breakdown.drawdown_component} risk points."
            )
        if breakdown.deep_crash_component:
            reasons.append(
                f"Very low recent crashes added {breakdown.deep_crash_component} risk points."
            )
        if breakdown.recovery_bonus_component:
            reasons.append(
                f"Recent recovery rounds reduced risk by {breakdown.recovery_bonus_component}."
            )
        if not reasons:
            reasons.append("Risk model is calm; no penalty signals were detected.")

        return reasons
