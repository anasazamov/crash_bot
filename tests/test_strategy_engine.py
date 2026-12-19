from decimal import Decimal

from multiplier_demo.config import GOAL_FACTOR, HALT_N, HALT_P2, ROUND_CAP, TARGET_MULT
from multiplier_demo.strategy import DecisionKind, RoundRecord, StrategyConfig, StrategyEngine


def make_engine(bankroll: str = "100.00") -> StrategyEngine:
    config = StrategyConfig(starting_bankroll=Decimal(bankroll))
    return StrategyEngine(config=config)


# ----------------------------------------------------------------------
# Bold stake rule
# ----------------------------------------------------------------------


def test_bold_stake_is_goal_gap_over_target_minus_one() -> None:
    engine = make_engine("100.00")
    # goal = 1.5 * 100 = 150; stake = (150 - 100) / (2 - 1) = 50
    assert engine.next_stake() == Decimal("50.00")


def test_bold_stake_is_capped_by_bankroll() -> None:
    engine = make_engine("10.00")
    # goal = 15; needed = 5, but stake cannot exceed bankroll... needed < bankroll here
    assert engine.next_stake() == Decimal("5.00")

    broke = make_engine("3.00")
    # goal = 4.50; needed = 1.50 -> fine
    assert broke.next_stake() == Decimal("1.50")

    # When the goal gap needs more than the bankroll, stake == bankroll.
    deep = make_engine("1.00")
    # goal = 1.50; needed = 0.50 -> fine
    assert deep.next_stake() == Decimal("0.50")

    # Force a case where needed > bankroll: bankroll just above zero with goal far away.
    engine = make_engine("100.00")
    engine.session.current_bankroll = Decimal("0.40")
    # goal = 150; needed = 149 > 0.40 -> stake capped at bankroll
    assert engine.next_stake() == Decimal("0.40")


def test_stake_zero_when_ruined() -> None:
    engine = make_engine("100.00")
    engine.session.current_bankroll = Decimal("0.00")
    assert engine.next_stake() == Decimal("0.00")


# ----------------------------------------------------------------------
# Settle correctness
# ----------------------------------------------------------------------


def test_settle_pays_gross_when_cashout_before_crash() -> None:
    assert StrategyEngine.settle(Decimal("10"), Decimal("2.0"), Decimal("2.5")) == Decimal("20.0")


def test_settle_boundary_cashout_equal_crash_is_a_win() -> None:
    assert StrategyEngine.settle(Decimal("10"), Decimal("2.0"), Decimal("2.0")) == Decimal("20.0")


def test_settle_loses_stake_when_cashout_after_crash() -> None:
    assert StrategyEngine.settle(Decimal("10"), Decimal("2.0"), Decimal("1.5")) == Decimal("-10")


def test_settle_bet_updates_bankroll_on_win_and_loss() -> None:
    engine = make_engine("100.00")

    won = engine.settle_bet(
        round_id=1, stake=Decimal("50.00"), crashed_at=Decimal("2.40"), cashout_mult=Decimal("2.0")
    )
    assert won.won is True
    assert won.profit == Decimal("50.00")
    assert engine.session.current_bankroll == Decimal("150.00")

    lost = engine.settle_bet(
        round_id=2, stake=Decimal("50.00"), crashed_at=Decimal("1.30"), cashout_mult=Decimal("2.0")
    )
    assert lost.won is False
    assert lost.profit == Decimal("-50.00")
    assert engine.session.current_bankroll == Decimal("100.00")


def test_settle_bet_loses_when_cashout_above_crash() -> None:
    engine = make_engine("100.00")
    settled = engine.settle_bet(
        round_id=1, stake=Decimal("10.00"), crashed_at=Decimal("1.99"), cashout_mult=Decimal("2.00")
    )
    assert settled.won is False
    assert settled.profit == Decimal("-10.00")
    assert engine.session.current_bankroll == Decimal("90.00")


# ----------------------------------------------------------------------
# Session stop conditions
# ----------------------------------------------------------------------


def test_session_stops_when_goal_reached() -> None:
    engine = make_engine("100.00")
    settled = engine.play_round(crash=Decimal("2.00"))
    assert settled is not None
    assert engine.session.current_bankroll == engine.goal == Decimal("150.00")
    assert engine.should_stop_session() is True
    assert engine.play_round(crash=Decimal("5.00")) is None

    decision = engine.next_decision()
    assert decision.kind is DecisionKind.STOP
    assert decision.should_stop_session is True


def test_session_stops_on_ruin() -> None:
    engine = make_engine("100.00")
    # Lose the full bold stake repeatedly until ruin.
    while not engine.should_stop_session():
        engine.play_round(crash=Decimal("1.01"))
    assert engine.session.current_bankroll == Decimal("0.00")
    assert engine.should_stop_session() is True
    assert engine.next_decision().kind is DecisionKind.STOP


def test_session_stops_at_round_cap() -> None:
    engine = make_engine("100.00")
    # Alternate win/loss so the bankroll oscillates between 50 and 100:
    # neither goal (150) nor ruin (0) is reached, so the cap must stop it.
    crashes = [Decimal("1.01"), Decimal("2.00")] * (ROUND_CAP // 2)
    for crash in crashes:
        assert engine.play_round(crash=crash) is not None
    assert engine.rounds_played == ROUND_CAP
    assert engine.should_stop_session() is True
    assert engine.play_round(crash=Decimal("1.01")) is None


def test_play_round_wins_at_target_multiplier() -> None:
    engine = make_engine("100.00")
    settled = engine.play_round(crash=Decimal("2.00"))
    assert settled is not None and settled.won is True
    assert settled.profit == Decimal("50.00")


# ----------------------------------------------------------------------
# Compatibility API used by run_demo.py
# ----------------------------------------------------------------------


def test_next_decision_returns_bold_stake_while_session_active() -> None:
    engine = make_engine("100.00")
    decision = engine.next_decision()
    assert decision.kind is DecisionKind.NORMAL
    assert decision.stake == Decimal("50.00")
    assert decision.target_multiplier == Decimal("2.00")


def test_register_round_tracks_history() -> None:
    engine = make_engine("100.00")
    engine.register_round(RoundRecord(round_id=1, crashed_at=Decimal("2.20")))
    assert engine.session.rounds_observed == 1
    assert len(engine.session.history) == 1


def test_goal_matches_configured_factor() -> None:
    engine = make_engine("87.00")
    assert engine.goal == Decimal(str(GOAL_FACTOR * 87.0)).quantize(Decimal("0.01"))
    assert Decimal(str(TARGET_MULT)) == Decimal("2.0")


# ----------------------------------------------------------------------
# Round-3 monitoring: r_mle / p2 / HALT rule
# ----------------------------------------------------------------------


def test_r_mle_and_p2_zero_without_rounds() -> None:
    engine = make_engine("100.00")
    assert engine.r_mle() == 0.0
    assert engine.p2() == 0.0
    assert engine.halted is False


def test_r_mle_and_p2_math() -> None:
    engine = make_engine("100.00")
    for i, crash in enumerate(["1.00", "1.50", "2.00", "3.00"], start=1):
        engine.register_round(RoundRecord(round_id=i, crashed_at=Decimal(crash)))
    # n=4, n0=1 (f==1.00), n2=2 (f>=2)
    assert engine.session.n == 4
    assert engine.session.n0 == 1
    assert engine.session.n2 == 2
    assert abs(engine.r_mle() - 1.01 * (1.0 - 1 / 4)) < 1e-12
    assert abs(engine.p2() - 0.5) < 1e-12


def test_halt_rule_halts_when_p2_below_threshold() -> None:
    engine = make_engine("100.00")
    # Synthetic state: HALT_N - 1 rounds observed, 2300 reached 2x.
    engine.session.n = HALT_N - 1
    engine.session.n2 = 2300
    engine.session.n0 = 2000
    assert engine.halted is False
    # One more sub-2x round pushes n to HALT_N with p2 = 2300/5000 = 0.46 < 0.465.
    engine.register_round(RoundRecord(round_id=HALT_N, crashed_at=Decimal("1.50")))
    assert engine.session.n == HALT_N
    assert engine.p2() < HALT_P2
    assert engine.halted is True
    assert engine.should_stop_session() is True
    assert engine.play_round(crash=Decimal("2.00")) is None


def test_halt_rule_does_not_halt_when_p2_at_or_above_threshold() -> None:
    engine = make_engine("100.00")
    engine.session.n = HALT_N - 1
    engine.session.n2 = 2330
    engine.session.n0 = 1900
    engine.register_round(RoundRecord(round_id=HALT_N, crashed_at=Decimal("1.50")))
    # p2 = 2330/5000 = 0.466 >= 0.465 -> no halt.
    assert engine.session.n == HALT_N
    assert engine.halted is False
    assert engine.should_stop_session() is False


def test_halt_rule_not_applied_below_halt_n() -> None:
    engine = make_engine("100.00")
    engine.session.n = HALT_N - 2
    engine.session.n2 = 0
    engine.register_round(RoundRecord(round_id=HALT_N - 1, crashed_at=Decimal("1.00")))
    # n = HALT_N - 1 < HALT_N even though p2 = 0.
    assert engine.halted is False