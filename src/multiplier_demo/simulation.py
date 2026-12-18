"""Offline simulator for the committed crash-game algorithm (stdlib only).

This module reproduces the committed design without any browser or network:

- ``crash_generator`` samples crash points from the committed provably-fair
  model: ``r`` uniform in ``[0, 1)`` and
  ``crash = max(1.00, floor(100 * RTP / (1 - r)) / 100)``.
- ``run_session_bold`` implements the committed bold-play loop exactly as
  ``strategy.engine.StrategyEngine`` does:
  ``stake = min((goal - bankroll) / (TARGET_MULT - 1), bankroll)``, a round
  wins when ``crash >= TARGET_MULT``, ``goal = GOAL_FACTOR * bankroll0``, and
  the session is capped at ``ROUND_CAP`` rounds.
- ``run_session_timid`` is the contrast strategy: flat 0.5% stake, cash-out
  target 1.70, 300 rounds, stop early on ruin.
- ``simulate`` aggregates ``n_sessions`` runs of either mode.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from typing import Any

from .config import GOAL_FACTOR, ROUND_CAP, RTP, TARGET_MULT
from .strategy.models import StrategyConfig, money

_TARGET_MINUS_ONE = Decimal(str(TARGET_MULT)) - Decimal("1.00")

# Timid contrast strategy constants.
TIMID_TARGET_MULT = Decimal("1.70")
TIMID_STAKE_FRACTION = Decimal("0.005")
TIMID_ROUNDS = 300


def crash_generator(rng: random.Random | None = None) -> float:
    """Sample one crash point from the committed RTP model.

    ``r`` is uniform in ``[0, 1)`` and
    ``crash = max(1.00, floor(100 * RTP / (1 - r)) / 100)``.
    """

    source = rng if rng is not None else random
    r = source.random()
    if r >= 1.0:
        return 1.00
    return max(1.00, math.floor(100.0 * RTP / (1.0 - r)) / 100.0)


def run_session_bold(
    bankroll: Decimal | str | float,
    rng: random.Random,
) -> tuple[Decimal, int, bool]:
    """Run one committed bold-play session.

    Mirrors ``StrategyEngine``: stake is
    ``min((goal - bankroll) / (TARGET_MULT - 1), bankroll)``, the round wins
    when ``crash >= TARGET_MULT``, and the session stops on goal, ruin, or
    ``ROUND_CAP``.

    Returns ``(profit, rounds, reached_goal)`` with money values quantized to
    2 decimals, matching the engine's ``money()`` normalization.
    """

    start = money(bankroll)
    goal = money(Decimal(str(GOAL_FACTOR)) * start)
    current = start
    rounds = 0
    target = Decimal(str(TARGET_MULT))

    while current < goal and current > 0 and rounds < ROUND_CAP:
        stake = money(min((goal - current) / _TARGET_MINUS_ONE, current))
        crash = Decimal(str(crash_generator(rng)))
        if crash >= target:
            # Engine settle(): gross payout stake * target, profit = payout - stake.
            profit = money(stake * (target - Decimal("1.00")))
        else:
            profit = -stake
        current = money(current + profit)
        rounds += 1

    return money(current - start), rounds, current >= goal


def run_session_timid(
    bankroll: Decimal | str | float,
    rng: random.Random,
) -> tuple[Decimal, int, bool]:
    """Run one timid-contrast session: flat 0.5% stake, target 1.70, 300 rounds.

    Stops early when the bankroll is exhausted. Returns
    ``(profit, rounds, survived)`` where ``survived`` is True when the session
    ended with a positive bankroll.
    """

    start = money(bankroll)
    stake = money(start * TIMID_STAKE_FRACTION)
    target = TIMID_TARGET_MULT
    current = start
    rounds = 0

    while rounds < TIMID_ROUNDS and current > 0:
        crash = Decimal(str(crash_generator(rng)))
        if crash >= target:
            profit = money(stake * (target - Decimal("1.00")))
        else:
            profit = -stake
        current = money(current + profit)
        rounds += 1

    return money(current - start), rounds, current > 0


def simulate(
    n_sessions: int,
    mode: str = "bold",
    *,
    bankroll: Decimal | str | float | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Run ``n_sessions`` of ``mode`` ("bold" or "timid") and aggregate results.

    Returns a dict with ``p_profit`` (share of sessions with profit > 0),
    ``mean_rounds``, and ``mean_profit`` (float).
    """

    if mode not in ("bold", "timid"):
        raise ValueError(f"unknown simulation mode: {mode!r}")
    if n_sessions <= 0:
        raise ValueError("n_sessions must be positive")

    runner = run_session_bold if mode == "bold" else run_session_timid
    source = rng if rng is not None else random.Random()
    start_bankroll = (
        money(bankroll) if bankroll is not None else StrategyConfig().starting_bankroll
    )

    winners = 0
    total_rounds = 0
    total_profit = Decimal("0.00")
    for _ in range(n_sessions):
        profit, rounds, _reached = runner(start_bankroll, source)
        total_profit += profit
        total_rounds += rounds
        if profit > 0:
            winners += 1

    return {
        "mode": mode,
        "sessions": n_sessions,
        "p_profit": winners / n_sessions,
        "mean_rounds": total_rounds / n_sessions,
        "mean_profit": float(total_profit / n_sessions),
    }


__all__ = [
    "crash_generator",
    "run_session_bold",
    "run_session_timid",
    "simulate",
    "TIMID_TARGET_MULT",
    "TIMID_STAKE_FRACTION",
    "TIMID_ROUNDS",
]