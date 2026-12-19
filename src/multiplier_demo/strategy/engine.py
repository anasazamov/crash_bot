"""Bold-play strategy engine for the multiplier (crash) game.

Committed design (senior quant agent):

- B0 = starting bankroll; goal = GOAL_FACTOR * B0.
- stake = min((goal - bankroll) / (TARGET_MULT - 1), bankroll).
- Session loop: while bankroll < goal and bankroll > 0 and rounds < ROUND_CAP:
  place stake; the round is a WIN if crash >= TARGET_MULT (player cashes out
  at TARGET_MULT), else the stake is lost. Bankroll is updated via settle().

settle(bet, cashout_mult, crash) returns the gross payout:
``bet * cashout_mult`` when ``cashout_mult <= crash`` (cash-out landed before
the crash), otherwise ``-bet`` (the stake is lost).
"""

from __future__ import annotations

from decimal import Decimal

from ..config import CURRENCY, GOAL_FACTOR, HALT_N, HALT_P2, ROUND_CAP, TARGET_MULT
from .models import (
    BetDecision,
    DecisionKind,
    RoundRecord,
    SessionMetrics,
    SettledBet,
    StrategyConfig,
    money,
)

_TARGET_MINUS_ONE = Decimal(str(TARGET_MULT)) - Decimal("1.00")


class StrategyEngine:
    """Bold-play session engine with a crash-game settlement rule."""

    def __init__(
        self,
        config: StrategyConfig | None = None,
        session: SessionMetrics | None = None,
    ) -> None:
        self.config = config or StrategyConfig()
        if session is None:
            start = money(self.config.starting_bankroll)
            session = SessionMetrics(starting_bankroll=start, current_bankroll=start)
        self.session = session
        self.goal = money(Decimal(str(GOAL_FACTOR)) * self.session.starting_bankroll)
        self.rounds_played = 0
        # Round-3 HALT rule: set once n >= HALT_N and p2() < HALT_P2.
        self.halted = False

    # ------------------------------------------------------------------
    # Core committed algorithm
    # ------------------------------------------------------------------

    @staticmethod
    def settle(bet: Decimal, cashout_mult: Decimal, crash: Decimal) -> Decimal:
        """Gross payout for a bet: cash-out payout if cashed out in time, else -bet."""

        bet = Decimal(str(bet))
        cashout_mult = Decimal(str(cashout_mult))
        crash = Decimal(str(crash))
        if cashout_mult <= crash:
            return bet * cashout_mult
        return -bet

    def next_stake(self, bankroll: Decimal | None = None) -> Decimal:
        """Bold-play stake: min((goal - bankroll) / (TARGET_MULT - 1), bankroll)."""

        current = (
            money(bankroll) if bankroll is not None else self.session.current_bankroll
        )
        if current <= Decimal("0"):
            return money("0")
        needed = (self.goal - current) / _TARGET_MINUS_ONE
        return money(min(needed, current))

    # ------------------------------------------------------------------
    # Round-3 monitoring: RTP MLE, reach-2x rate, HALT rule
    # ------------------------------------------------------------------

    def _observe_crash(self, crash: Decimal) -> None:
        """Update the n / n0 / n2 counters and apply the HALT rule."""

        crash = Decimal(str(crash))
        self.session.n += 1
        if crash == Decimal("1.00"):
            self.session.n0 += 1
        if crash >= Decimal("2"):
            self.session.n2 += 1
        if self.session.n >= HALT_N and self.p2() < HALT_P2:
            self.halted = True

    def r_mle(self) -> float:
        """RTP maximum-likelihood estimate: 1.01 * (1 - n0 / n); 0 when n == 0."""

        n = self.session.n
        if n == 0:
            return 0.0
        return 1.01 * (1.0 - self.session.n0 / n)

    def p2(self) -> float:
        """Share of observed rounds with f >= 2; 0 when n == 0."""

        n = self.session.n
        if n == 0:
            return 0.0
        return self.session.n2 / n

    def should_stop_session(self) -> bool:
        """True when the session is over: goal, ruin, round cap, or HALT."""

        if self.halted:
            return True
        bankroll = self.session.current_bankroll
        if bankroll >= self.goal:
            return True
        if bankroll <= Decimal("0"):
            return True
        if self.rounds_played >= ROUND_CAP:
            return True
        return False

    def session_state(self) -> dict:
        """Snapshot of the bold-play session state."""

        return {
            "starting_bankroll": self.session.starting_bankroll,
            "bankroll": self.session.current_bankroll,
            "goal": self.goal,
            "rounds_played": self.rounds_played,
            "round_cap": ROUND_CAP,
            "wins": self.session.wins,
            "losses": self.session.losses,
            "halted": self.halted,
            "r_mle": self.r_mle(),
            "p2": self.p2(),
            "should_stop": self.should_stop_session(),
        }

    def play_round(
        self,
        crash: Decimal,
        cashout_mult: Decimal | None = None,
    ) -> SettledBet | None:
        """Run one session round: place the bold stake and settle against `crash`.

        Returns None when the session has already stopped.
        """

        if self.should_stop_session():
            return None
        stake = self.next_stake()
        target = (
            Decimal(str(cashout_mult))
            if cashout_mult is not None
            else Decimal(str(TARGET_MULT))
        )
        settled = self.settle_bet(
            round_id=self.session.bets_placed + 1,
            stake=stake,
            crashed_at=Decimal(str(crash)),
            cashout_mult=target,
        )
        self.rounds_played += 1
        return settled

    # ------------------------------------------------------------------
    # Compatibility API used by run_demo.py / history feed
    # ------------------------------------------------------------------

    def register_round(self, record: RoundRecord) -> None:
        self.session.history.append(record)
        self.session.rounds_observed += 1
        self._observe_crash(record.crashed_at)

    def settle_bet(
        self,
        round_id: int,
        stake: Decimal,
        crashed_at: Decimal,
        cashout_mult: Decimal | None = None,
    ) -> SettledBet:
        target = (
            Decimal(str(cashout_mult))
            if cashout_mult is not None
            else self.config.target_multiplier
        )
        stake = money(stake)
        payout = self.settle(stake, target, Decimal(str(crashed_at)))
        won = target <= Decimal(str(crashed_at))
        # settle() returns the gross payout on a win (stake already committed),
        # and the net -stake on a loss.
        profit = money(payout - stake) if won else money(payout)

        self.session.current_bankroll = money(self.session.current_bankroll + profit)
        self.session.realized_pnl = money(self.session.realized_pnl + profit)
        self.session.bets_placed += 1
        self._observe_crash(crashed_at)

        if won:
            self.session.wins += 1
            self.session.consecutive_losses = 0
        else:
            self.session.losses += 1
            self.session.consecutive_losses += 1

        settled = SettledBet(
            round_id=round_id,
            stake=stake,
            target_multiplier=target,
            crashed_at=Decimal(str(crashed_at)),
            won=won,
            profit=profit,
        )
        self.session.settled_bets.append(settled)
        return settled

    def next_decision(self) -> BetDecision:
        if self.should_stop_session():
            return BetDecision(
                kind=DecisionKind.STOP,
                stake=money("0"),
                target_multiplier=self.config.target_multiplier,
                risk_score=0,
                reasons=["Session stopped: goal reached, ruin, or round cap."],
                should_stop_session=True,
            )

        stake = self.next_stake()
        return BetDecision(
            kind=DecisionKind.NORMAL,
            stake=stake,
            target_multiplier=self.config.target_multiplier,
            risk_score=0,
            reasons=["Bold-play stake from bankroll/goal gap."],
        )