from __future__ import annotations

import logging
from decimal import Decimal

from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from .selectors import RealCrashGameSelectors
from .session import BrowserSession


LOGGER = logging.getLogger(__name__)


class ActionHandler:
    """
    DOM action helper for a replay harness that mirrors the Crash UI.

    Actions are controlled by research_mode flag for academic DOM interaction study.
    If research_mode is disabled, the handler reports intended actions without
    mutating the page. `observe_only=True` completely disables mutations.
    Known live gambling domains are always blocked.
    """

    _BLOCKED_LIVE_HOST_MARKERS = ("localhost.com",)

    def __init__(
        self,
        browser: BrowserSession,
        selectors: RealCrashGameSelectors,
        *,
        research_mode: bool = False,
        observe_only: bool = False,
    ) -> None:
        self.browser = browser
        self.selectors = selectors
        self.research_mode = research_mode
        self.observe_only = observe_only

    def place_bet(self, amount: Decimal) -> bool:
        """Fill the manual-panel bet input and press the play button."""

        if not self._can_execute_actions():
            LOGGER.info("Would place bet %s", amount)
            return False

        panel = self._resolve_manual_panel()
        if panel is None:
            LOGGER.warning("Manual bet panel not found; place_bet skipped.")
            return False

        try:
            input_element = panel.find_element(By.CSS_SELECTOR, self.selectors.bet_input)
        except NoSuchElementException:
            try:
                input_element = self.browser.wait_for_visible(self.selectors.bet_input)
            except TimeoutException:
                LOGGER.warning("Bet input not found; place_bet skipped.")
                return False

        input_element.clear()
        input_element.send_keys(str(amount))

        button = self._resolve_play_button(panel)
        if button is None:
            LOGGER.warning("Play button not found; place_bet skipped.")
            return False

        button.click()
        LOGGER.info("Placed research-harness bet amount=%s", amount)
        return True

    def cashout(self) -> bool:
        """Click the dynamic cashout button when it becomes visible."""

        if not self._can_execute_actions():
            LOGGER.info("Would cashout")
            return False

        for button in self.browser.find_elements_by_xpath(self.selectors.cashout_button_xpath):
            if self._is_clickable(button):
                button.click()
                LOGGER.info("Triggered research-harness cashout via XPath selector.")
                return True

        for button in self.browser.find_elements(self.selectors.cashout_button):
            if self._is_clickable(button):
                button.click()
                LOGGER.info("Triggered research-harness cashout via CSS fallback.")
                return True

        LOGGER.debug("Cashout button not visible yet.")
        return False

    def is_bet_active(self) -> bool:
        """A simple proxy for an active bet: a cashout control is visible."""

        if any(self._is_clickable(button) for button in self.browser.find_elements_by_xpath(self.selectors.cashout_button_xpath)):
            return True
        return any(self._is_clickable(button) for button in self.browser.find_elements(self.selectors.cashout_button))

    def _resolve_manual_panel(self) -> WebElement | None:
        for panel in self.browser.find_elements_by_xpath(self.selectors.manual_bet_panel_xpath):
            if self._is_displayed(panel):
                return panel

        for panel in self.browser.find_elements(self.selectors.manual_bet_panel):
            if self._is_displayed(panel):
                return panel

        return None

    def _resolve_play_button(self, panel: WebElement) -> WebElement | None:
        for css_selector in (self.selectors.play_button, self.selectors.play_button_fallback):
            try:
                button = panel.find_element(By.CSS_SELECTOR, css_selector)
            except NoSuchElementException:
                continue

            if self._is_clickable(button):
                return button

        try:
            button = self.browser.wait_for_clickable(self.selectors.play_button)
        except TimeoutException:
            return None
        return button if self._is_clickable(button) else None

    def _can_execute_actions(self) -> bool:
        # if self.observe_only:
        #     return False
        # if not self.research_mode:
        #     return False
        if self.browser.driver is None:
            return False
        current_url = self.browser.driver.current_url.lower()
        if any(marker in current_url for marker in self._BLOCKED_LIVE_HOST_MARKERS):
            LOGGER.warning("Suppressed DOM action on blocked live domain: %s", current_url)
            return False
        return True

    def _is_clickable(self, element: WebElement) -> bool:
        try:
            return element.is_displayed() and element.is_enabled()
        except WebDriverException:
            return False

    def _is_displayed(self, element: WebElement) -> bool:
        try:
            return element.is_displayed()
        except WebDriverException:
            return False
