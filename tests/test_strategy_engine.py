from decimal import Decimal

from multiplier_demo.strategy import DecisionKind, RoundRecord, StrategyConfig, StrategyEngine


def test_normal_decision_when_history_is_calm() -> None:
    engine = StrategyEngine()
    engine.register_round(RoundRecord(round_id=1, crashed_at=Decimal("2.20")))
    engine.register_round(RoundRecord(round_id=2, crashed_at=Decimal("2.80")))

    decision = engine.next_decision()

    assert decision.kind is DecisionKind.NORMAL
    assert decision.stake == engine.config.normal_bet


def test_small_or_skip_when_history_is_risky() -> None:
    config = StrategyConfig()
    engine = StrategyEngine(config=config)

    for index, value in enumerate(["1.01", "1.03", "1.08", "1.10", "1.12"], start=1):
        engine.register_round(RoundRecord(round_id=index, crashed_at=Decimal(value)))

    decision = engine.next_decision()

    assert decision.kind in {DecisionKind.SMALL, DecisionKind.SKIP}
    assert decision.risk_score >= config.thresholds.normal_max


def test_stop_after_stop_loss() -> None:
    config = StrategyConfig(session_stop_loss=Decimal("2.00"))
    engine = StrategyEngine(config=config)

    engine.settle_bet(round_id=1, stake=Decimal("1.00"), crashed_at=Decimal("1.05"))
    engine.settle_bet(round_id=2, stake=Decimal("1.00"), crashed_at=Decimal("1.10"))

    decision = engine.next_decision()

    assert decision.kind is DecisionKind.STOP
    assert decision.should_stop_session is True
