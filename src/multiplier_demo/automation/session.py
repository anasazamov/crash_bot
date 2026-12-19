from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver import Chrome
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from .selectors import RealCrashGameSelectors
from .state_detector import RoundPhaseDetector, RoundState


@dataclass(slots=True)
class BrowserConfig:
    """Browser bootstrap settings for a local simulator or test harness."""

    headless: bool = False
    window_width: int = 1440
    window_height: int = 1100
    implicit_wait_seconds: int = 0
    page_load_timeout_seconds: int = 30
    script_timeout_seconds: int = 30
    explicit_wait_seconds: int = 20
    # "normal" | "eager" | "none". "eager" returns from driver.get() as soon as
    # the DOM is interactive, which suits heavy SPA pages and early script
    # injection (e.g. the SignalR ws_bridge).
    page_load_strategy: str = "normal"
    # Extra Chrome command-line arguments (e.g. --host-resolver-rules=...).
    chrome_arguments: list[str] = field(default_factory=list)
    screenshot_dir: Path = field(default_factory=lambda: Path("artifacts"))
    log_level: Literal["0", "1", "2", "3"] = "2"


class BrowserSession:
    """Small Selenium wrapper with iframe-aware helpers."""

    def __init__(self, config: BrowserConfig | None = None) -> None:
        self.config = config or BrowserConfig()
        self.driver: Chrome | None = None
        self._bridge = None  # lazy ws_bridge.WsBridge instance

    def start(self) -> Chrome:
        if self.driver is not None:
            return self.driver

        options = Options()
        options.add_argument(f"--window-size={self.config.window_width},{self.config.window_height}")
        options.add_argument(f"--log-level={self.config.log_level}")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        from ..config import PROXY_URL

        if PROXY_URL:
            options.add_argument(f"--proxy-server={PROXY_URL}")
        for extra_argument in self.config.chrome_arguments:
            options.add_argument(extra_argument)
        if self.config.headless:
            options.add_argument("--headless=new")

        options.page_load_strategy = self.config.page_load_strategy

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        driver.implicitly_wait(self.config.implicit_wait_seconds)
        driver.set_page_load_timeout(self.config.page_load_timeout_seconds)
        driver.set_script_timeout(self.config.script_timeout_seconds)
        self.driver = driver
        return driver

    def stop(self) -> None:
        if self.driver is None:
            return
        self.driver.quit()
        self.driver = None
        self._bridge = None

    def open(self, url: str) -> None:
        self._require_driver().get(url)

    def wait_for_document_ready(self) -> None:
        driver = self._require_driver()
        WebDriverWait(driver, self.config.explicit_wait_seconds).until(
            lambda current: current.execute_script("return document.readyState") == "complete"
        )

    def wait_for_visible(self, css_selector: str) -> WebElement:
        driver = self._require_driver()
        return WebDriverWait(driver, self.config.explicit_wait_seconds).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, css_selector))
        )

    def wait_for_any_visible(
        self,
        css_selectors: list[str] | tuple[str, ...],
        *,
        timeout_seconds: int | None = None,
    ) -> WebElement:
        driver = self._require_driver()
        timeout = timeout_seconds or self.config.explicit_wait_seconds

        def first_visible(current: Chrome) -> WebElement | bool:
            for css_selector in css_selectors:
                for element in current.find_elements(By.CSS_SELECTOR, css_selector):
                    try:
                        if element.is_displayed():
                            return element
                    except WebDriverException:
                        continue
            return False

        return WebDriverWait(driver, timeout).until(first_visible)

    def wait_for_clickable(self, css_selector: str) -> WebElement:
        driver = self._require_driver()
        return WebDriverWait(driver, self.config.explicit_wait_seconds).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, css_selector))
        )

    def find_elements(self, css_selector: str) -> list[WebElement]:
        return self._require_driver().find_elements(By.CSS_SELECTOR, css_selector)

    def find_elements_by_xpath(self, xpath: str) -> list[WebElement]:
        return self._require_driver().find_elements(By.XPATH, xpath)

    def is_visible(self, css_selector: str) -> bool:
        try:
            return any(element.is_displayed() for element in self.find_elements(css_selector))
        except WebDriverException:
            return False

    def switch_to_frame(self, css_selector: str, *, src_contains: str | None = None) -> WebElement:
        driver = self._require_driver()
        parent_url = driver.current_url

        def locate_ready_frame(current: Chrome) -> WebElement | bool:
            for frame in current.find_elements(By.CSS_SELECTOR, css_selector):
                try:
                    src = (frame.get_attribute("src") or "").strip()
                except WebDriverException:
                    continue

                if src_contains and src_contains not in src:
                    continue

                # Avoid switching too early into the transient self-referential frame.
                if src and src == parent_url:
                    continue

                return frame
            return False

        frame = WebDriverWait(driver, self.config.explicit_wait_seconds).until(locate_ready_frame)
        driver.switch_to.frame(frame)
        return frame

    def switch_to_default_content(self) -> None:
        self._require_driver().switch_to.default_content()

    def read_text(self, css_selector: str, default: str = "") -> str:
        try:
            return self.wait_for_visible(css_selector).text.strip()
        except TimeoutException:
            return default

    def read_visible_text(self, css_selector: str, default: str = "") -> str:
        try:
            for element in self.find_elements(css_selector):
                if element.is_displayed():
                    return element.text.strip()
        except WebDriverException:
            return default
        return default

    def read_visible_text_by_xpath(self, xpath: str, default: str = "") -> str:
        try:
            for element in self.find_elements_by_xpath(xpath):
                if element.is_displayed():
                    return element.text.strip()
        except WebDriverException:
            return default
        return default

    def fill_input(self, css_selector: str, value: str) -> None:
        element = self.wait_for_visible(css_selector)
        element.clear()
        element.send_keys(value)

    def click(self, css_selector: str) -> None:
        self.wait_for_clickable(css_selector).click()

    def save_screenshot(self, name: str) -> Path:
        driver = self._require_driver()
        self.config.screenshot_dir.mkdir(parents=True, exist_ok=True)
        path = self.config.screenshot_dir / name
        driver.save_screenshot(str(path))
        return path

    def current_page_excerpt(self, limit: int = 1200) -> str:
        driver = self._require_driver()
        try:
            body_text = driver.find_element(By.TAG_NAME, "body").text
        except WebDriverException:
            return ""
        return body_text[:limit]

    def get_current_state(self, selectors: RealCrashGameSelectors) -> RoundState:
        detector = RoundPhaseDetector(self, selectors)
        return detector.detect()

    # ------------------------------------------------------------------
    # SignalR WebSocket bridge glue (thin wrappers around ws_bridge.WsBridge)
    # ------------------------------------------------------------------

    def _ws_bridge(self, selectors: RealCrashGameSelectors | None = None):
        from .ws_bridge import WsBridge

        if self._bridge is None:
            self._bridge = WsBridge(self, selectors)
        return self._bridge

    def install_ws_bridge(self, selectors: RealCrashGameSelectors | None = None) -> str:
        """Inject the SignalR capture script into the game iframe."""

        return self._ws_bridge(selectors).install()

    def drain_ws_events(self, selectors: RealCrashGameSelectors | None = None) -> list:
        """Return new SignalR server events since the last drain."""

        return self._ws_bridge(selectors).drain_events()

    def call_hub(self, method: str, *args, selectors: RealCrashGameSelectors | None = None):
        """Execute ``conn.invoke(method, *args)`` via execute_script."""

        return self._ws_bridge(selectors).call_hub(method, *args)

    def _require_driver(self) -> Chrome:
        if self.driver is None:
            raise RuntimeError("BrowserSession.start() must be called before using the driver.")
        return self.driver
