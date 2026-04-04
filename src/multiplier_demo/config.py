from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .automation.selectors import GameSelectors
from .strategy.models import StrategyConfig

DEMO_MODE = True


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
    target_cashout: Decimal = field(default_factory=lambda: Decimal("1.7"))
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
