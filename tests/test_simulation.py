from __future__ import annotations

import math
import random
from decimal import Decimal

import pytest

from multiplier_demo.config import GOAL_FACTOR, ROUND_CAP, RTP, TARGET_MULT
from multiplier_demo.simulation import (
    crash_generator,
    run_session_bold,
    run_session_timid,
    simulate,
)
from multiplier_demo.strategy.engine import StrategyEngine
from multiplier_demo.strategy.models import money


class _SeqRng:
    """Deterministic stand-in for random.Random with a fixed r sequence."""

    def __init__(self, values: list[float]) -> None:
        self._values = list(values)

    def random(self) -> float:
        return self._values.pop(0)


def _crash_for(r: float) -> Decimal:
    if r >= 1.0:
        return Decimal("1.00")
    return Decimal(str(max(1.00, math.floor(100.0 * RTP / (1.0 - r)) / 100.0)))


def test_crash_generator_matches_committed_model() -> None:
    rng = random.Random(1234)
    samples = [crash_generator(rng) for _ in range(20000)]
    assert all(c >= 1.0 for c in samples)
    # P(crash >= 2.00) = RTP / 2.00 = 0.485 under the committed model.
    rate = sum(1 for c in samples if c >= 2.0) / len(samples)
    assert abs(rate - RTP / TARGET_MULT) < 0.02


def test_bold_p_profit_in_sane_range() -> None:
    stats = simulate(2000, "bold", rng=random.Random(42))
    assert 0.55 <= stats["p_profit"] <= 0.75
    assert stats["mean_rounds"] > 0
    assert stats["sessions"] == 2000


def test_timid_p_profit_lower_than_bold() -> None:
    bold = simulate(2000, "bold", rng=random.Random(7))
    timid = simulate(2000, "timid", rng=random.Random(7))
    assert timid["p_profit"] < bold["p_profit"]
    # Timid plays at most 300 rounds.
    assert timid["mean_rounds"] <= 300


def test_bold_settlement_matches_strategy_engine() -> None:
    # Deterministic r sequence (loss, win, loss, win, ...) against the
    # committed crash model, cross-checked round-by-round with StrategyEngine.
    r_values = [0.1, 0.9] * 5
    crashes = [_crash_for(r) for r in r_values]

    sim_profit, sim_rounds, sim_goal = run_session_bold(
        money("87.00"), _SeqRng(list(r_values)),
    )

    engine = StrategyEngine()
    for crash in crashes:
        if engine.should_stop_session():
            break
        engine.play_round(crash)

    assert sim_rounds == engine.rounds_played
    assert sim_goal == (engine.session.current_bankroll >= engine.goal)
    assert sim_profit == money(engine.session.current_bankroll - engine.session.starting_bankroll)


def test_bold_respects_round_cap_and_ruin() -> None:
    # All losses (r = 0 -> crash 1.00): 87 -> 43.50 -> 0, session ends at ruin.
    profit, rounds, reached = run_session_bold(money("87.00"), _SeqRng([0.0] * 50))
    assert rounds == 2
    assert profit == money("-87.00")
    assert reached is False

    # All wins (r = 0.99 -> crash 97.00): stake 43.50 lifts 87 -> 130.50 = goal.
    profit, rounds, reached = run_session_bold(money("87.00"), _SeqRng([0.99] * 50))
    assert rounds == 1
    assert reached is True
    assert profit == money("43.50")

    # Cap is honored: alternating loss/win oscillates 87 <-> 43.50 and never
    # reaches the goal within ROUND_CAP rounds.
    profit, rounds, reached = run_session_bold(money("87.00"), _SeqRng([0.1, 0.9] * 20))
    assert rounds == ROUND_CAP
    assert reached is False


def test_timid_flat_stake_and_target() -> None:
    # Target 1.70: crash 1.94 (r=0.5) wins, crash 1.61 (r=0.4) loses.
    assert _crash_for(0.5) >= Decimal("1.70")
    assert _crash_for(0.4) < Decimal("1.70")

    stake = money(money("87.00") * Decimal("0.005"))
    assert stake == Decimal("0.44")

    # All wins (crash 97.00): full 300 rounds; each round's profit is
    # quantized per round: money(0.44 * 0.70) = 0.31, so 300 * 0.31 = 93.00.
    profit, rounds, survived = run_session_timid(money("87.00"), _SeqRng([0.99] * 300))
    assert rounds == 300
    assert survived is True
    assert profit == money(money(stake * Decimal("0.70")) * 300) == Decimal("93.00")

    # All losses: flat stake busts the bankroll before the round cap.
    profit, rounds, survived = run_session_timid(money("87.00"), _SeqRng([0.0] * 300))
    assert rounds == 198  # 87.00 / 0.44 -> ruin on the 198th loss
    assert survived is False
    assert profit == money("-87.12")


def test_simulate_rejects_bad_mode() -> None:
    with pytest.raises(ValueError):
        simulate(1, "yolo")
    with pytest.raises(ValueError):
        simulate(0, "bold")


def test_goal_factor_consistency() -> None:
    assert GOAL_FACTOR == 1.5
    profit, rounds, reached = run_session_bold(money("87.00"), _SeqRng([0.99] * 50))
    assert reached and rounds == 1
    # One win at stake (goal - bankroll) lands exactly on GOAL_FACTOR * bankroll0.
    assert money("87.00") + profit == money(Decimal(str(GOAL_FACTOR)) * money("87.00"))