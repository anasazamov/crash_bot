"""Strategy package with zero Selenium dependencies."""

from .edge_audit import audit, crash_from_seed, ks_test_rtp, spearman
from .engine import StrategyEngine
from .models import (
    BetDecision,
    DecisionKind,
    RoundRecord,
    SessionMetrics,
    StrategyConfig,
)

__all__ = [
    "BetDecision",
    "DecisionKind",
    "RoundRecord",
    "SessionMetrics",
    "StrategyConfig",
    "StrategyEngine",
    "audit",
    "crash_from_seed",
    "ks_test_rtp",
    "spearman",
]
