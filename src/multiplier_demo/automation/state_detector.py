from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import TYPE_CHECKING, Iterable

from selenium.common.exceptions import StaleElementReferenceException, WebDriverException
from selenium.webdriver.common.by import By

from .selectors import RealCrashGameSelectors

if TYPE_CHECKING:
    from .session import BrowserSession


class GameState(str, Enum):
    """Coarse round phases observed in the Crash UI lifecycle."""

    BETTING = "BETTING"
    LIVE = "LIVE"
    CRASHED = "CRASHED"
    UNKNOWN = "UNKNOWN"


@dataclass(slots=True)
class RoundState:
    """Structured snapshot returned by the research state detector."""

    phase: GameState
    current_multiplier: Decimal | None = None
    countdown_value: Decimal | None = None
    history_list: list[Decimal] = field(default_factory=list)
    round_id: str | None = None


class RoundPhaseDetector:
    """
    Phase detector for a mirrored or replayed Crash UI.

    Detection rules are intentionally based on the research report instead of
    WebSocket interception:
    - BETTING: countdown is visible and actively decreasing.
    - LIVE: multiplier is above 1.00 and still growing.
    - CRASHED: multiplier is visible but no longer changing, or a crashed marker
      becomes visible in the replay harness.
    """

    _NUMBER_PATTERN = re.compile(r"(\d+(?:\.\d+)?)")
    _MULTIPLIER_PATTERN = re.compile(r"(\d+(?:[.,]\d+)?)\s*x", re.IGNORECASE)
    _ROUND_ID_PATTERN = re.compile(r"\b\d{5,}\b")

    def __init__(
        self,
        browser: BrowserSession,
        selectors: RealCrashGameSelectors,
        *,
        sample_count: int = 3,
        sample_interval_seconds: float = 0.25,
    ) -> None:
        self.browser = browser
        self.selectors = selectors
        self.sample_count = max(sample_count, 2)
        self.sample_interval_seconds = sample_interval_seconds

    def detect(self, history_limit: int = 20) -> RoundState:
        """Read the current DOM snapshot and infer the active round phase."""

        countdown_samples = self._sample_css_values(self.selectors.countdown)
        multiplier_samples = self._sample_css_values(self.selectors.multiplier)

        phase = self._infer_phase(
            countdown_samples=countdown_samples,
            multiplier_samples=multiplier_samples,
        )

        return RoundState(
            phase=phase,
            current_multiplier=multiplier_samples[-1] if multiplier_samples else None,
            countdown_value=countdown_samples[-1] if countdown_samples else None,
            history_list=self.parse_history(limit=history_limit),
            round_id=self._parse_round_id(),
        )

    def parse_history(self, limit: int = 20) -> list[Decimal]:
        """
        Parse the latest crash multipliers from the history table.

        The report mentions `.crash-history-table__row` and a text node
        containing `x`, so we first scope parsing to each row and then fall back
        to the broader XPath selector when needed.
        """

        values: list[Decimal] = []

        for row in self.browser.find_elements(self.selectors.history_rows):
            if not self._is_displayed(row):
                continue

            row_candidates = row.find_elements(By.XPATH, ".//*[contains(normalize-space(.), 'x')]")
            value = self._first_history_decimal_from_texts(element.text for element in row_candidates)

            if value is not None:
                values.append(value)

            if len(values) >= limit:
                return values[:limit]

        if values:
            return values[:limit]

        fallback_texts = (
            element.text for element in self.browser.find_elements_by_xpath(
                self.selectors.history_multiplier_value_xpath
            )
            if self._is_displayed(element)
        )

        for text in fallback_texts:
            value = self._extract_history_decimal_from_text(text)
            if value is None:
                continue
            values.append(value)
            if len(values) >= limit:
                break

        return values[:limit]

    def _infer_phase(
        self,
        *,
        countdown_samples: list[Decimal],
        multiplier_samples: list[Decimal],
    ) -> GameState:
        if self._is_betting(countdown_samples, multiplier_samples):
            return GameState.BETTING

        if self._is_live(multiplier_samples):
            return GameState.LIVE

        if self._has_crashed_marker():
            return GameState.CRASHED

        if self._is_crashed(multiplier_samples, countdown_samples):
            return GameState.CRASHED

        return GameState.UNKNOWN

    def _is_betting(
        self,
        countdown_samples: list[Decimal],
        multiplier_samples: list[Decimal],
    ) -> bool:
        if not countdown_samples:
            return False

        latest = countdown_samples[-1]
        is_decreasing = countdown_samples[0] > latest
        is_positive = latest > Decimal("0.00")
        live_now = self._is_live(multiplier_samples)

        return is_positive and (is_decreasing or not live_now)

    def _is_live(self, multiplier_samples: list[Decimal]) -> bool:
        if len(multiplier_samples) < 2:
            return False

        if multiplier_samples[-1] <= Decimal("1.00"):
            return False

        # `OnStart` transitions the counter from a static baseline into a
        # growing multiplier, so upward motion is the primary live-round signal.
        return multiplier_samples[-1] > multiplier_samples[0]

    def _is_crashed(
        self,
        multiplier_samples: list[Decimal],
        countdown_samples: list[Decimal],
    ) -> bool:
        if not multiplier_samples:
            return False

        latest = multiplier_samples[-1]
        if latest <= Decimal("1.00"):
            return False

        countdown_hidden = not countdown_samples or countdown_samples[-1] <= Decimal("0.00")
        multiplier_frozen = multiplier_samples[0] == multiplier_samples[-1]

        return countdown_hidden and multiplier_frozen

    def _has_crashed_marker(self) -> bool:
        # Some replay harnesses may expose a dedicated crashed marker, while the
        # observed real DOM often keeps the frozen multiplier visible instead.
        if self.selectors.crashed_badge == self.selectors.multiplier:
            return False
        return self.browser.is_visible(self.selectors.crashed_badge)

    def _sample_css_values(self, css_selector: str) -> list[Decimal]:
        samples: list[Decimal] = []

        for index in range(self.sample_count):
            text = self.browser.read_visible_text(css_selector, default="")
            value = self._extract_decimal_from_text(text)
            if value is not None:
                samples.append(value)

            if index < self.sample_count - 1:
                time.sleep(self.sample_interval_seconds)

        return samples

    def _parse_round_id(self) -> str | None:
        for element in self.browser.find_elements(self.selectors.history_rows):
            if not self._is_displayed(element):
                continue

            match = self._ROUND_ID_PATTERN.search(element.text)
            if match:
                return match.group(0)

        for element in self.browser.find_elements(self.selectors.round_id):
            if not self._is_displayed(element):
                continue

            match = self._ROUND_ID_PATTERN.search(element.text)
            if match:
                return match.group(0)

        return None

    def _first_history_decimal_from_texts(self, texts: Iterable[str]) -> Decimal | None:
        for text in texts:
            value = self._extract_history_decimal_from_text(str(text))
            if value is not None:
                return value
        return None

    def _extract_history_decimal_from_text(self, text: str) -> Decimal | None:
        match = self._MULTIPLIER_PATTERN.search(text.replace(",", "."))
        if not match:
            return None

        try:
            return Decimal(match.group(1))
        except InvalidOperation:
            return None

    def _extract_decimal_from_text(self, text: str) -> Decimal | None:
        match = self._NUMBER_PATTERN.search(text.replace(",", "."))
        if not match:
            return None

        try:
            return Decimal(match.group(1))
        except InvalidOperation:
            return None

    def _is_displayed(self, element: object) -> bool:
        try:
            return bool(getattr(element, "is_displayed")())
        except (StaleElementReferenceException, WebDriverException, TypeError):
            return False
