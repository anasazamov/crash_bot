"""Generic Selenium automation helpers for a local simulator."""

from .session import BrowserConfig, BrowserSession
from .selectors import GameSelectors

__all__ = ["BrowserConfig", "BrowserSession", "GameSelectors"]
