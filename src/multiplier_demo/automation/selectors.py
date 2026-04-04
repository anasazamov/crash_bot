from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class GameSelectors:
    """
    Selector bundle for a multiplier-game UI.

    This project stays in demo/research-safe mode by default. The selectors below
    target a local simulator harness and are intentionally safe to ship.

    The field names are shaped around the reverse-engineering report so the next
    modules can reason about the same concepts:
    - iframe host shell
    - multiplier counter
    - countdown / betting phase
    - manual bet panel versus duplicate panels
    - history rows / multiplier pills
    - live cashout control

    If you later connect this to a non-production research harness that mirrors
    the observed DOM shape, you can swap these values in one place without
    touching the parser or strategy logic.
    """

    iframe: str = "iframe[data-testid='multiplier-game-frame']"
    ready_root: str = "[data-testid='multiplier-app-root']"
    game_root: str = "[data-testid='multiplier-game-shell']"
    multiplier: str = "[data-testid='live-multiplier']"
    countdown: str = "[data-testid='round-countdown']"
    history_section: str = "[data-testid='history-table']"
    bet_input: str = "input[data-testid='bet-input']"
    play_button: str = "button[data-testid='play-button']"
    cashout_button: str = "button[data-testid='cashout-button']"
    history_rows: str = "[data-testid='history-row']"
    history_multiplier_value: str = "[data-testid='history-multiplier']"
    bet_panels: str = "[data-testid='bet-panel']"
    manual_bet_panel: str = "[data-testid='bet-panel'][data-mode='manual']"
    autoplay_toggle: str = "[data-testid='autoplay-toggle']"
    state_badge: str = "[data-testid='round-state']"
    crashed_badge: str = "[data-testid='round-state'][data-state='crashed']"
    live_chart: str = "[data-testid='multiplier-chart']"
    round_id: str = "[data-testid='round-id']"
    iframe_src_contains: str = ""

    # Some controls are easier to identify by text than by CSS class in replay
    # harnesses, so we keep optional XPath hooks here as well.
    cashout_button_xpath: str = (
        "//button[contains(translate(normalize-space(.), "
        "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'cash out')]"
    )

    # Documentation-only notes that map selector concepts back to the research
    # report. The runtime does not depend on them, but they are useful context
    # while iterating on state detection and history parsing.
    source_notes: dict[str, str] = field(
        default_factory=lambda: {
            "iframe": "Report section 3: runtime iframe inside the Vue host shell.",
            "multiplier": "Report section 8: .crash-game__counter shows live coefficient.",
            "countdown": "Report section 8: .crash-timer__counter reflects betting countdown.",
            "history_rows": "Report section 8: history table rows hold previous round data.",
            "manual_bet_panel": "Report section 8: two bet blocks exist; target the manual one.",
            "cashout_button": "Derived control: appears only during live rounds in research harnesses.",
        }
    )


@dataclass(slots=True)
class RealCrashGameSelectors(GameSelectors):
    """
    Observed selector profile for a replay harness that mirrors the real Crash UI.

    These selectors come directly from sections 3 and 8 of the reverse-engineering report.
    They are kept separate from `GameSelectors` so demo mode can stay safe and simple,
    while research mode can study a recorded or mirrored DOM lifecycle.
    """

    iframe: str = "iframe.games-project-frame__item"
    ready_root: str = ".crash-wrapper"
    game_root: str = ".crash__game.crash-game"
    multiplier: str = ".crash-game__counter"
    countdown: str = ".crash-timer__counter"
    history_section: str = ".crash-history"
    bet_input: str = "input#bet-input[data-testid='bet-input']"
    play_button: str = "button.crash-bet-btn--play[data-testid='game-play-btn']"
    cashout_button: str = "button[class*='cashout'], .crash-bet-btn--cashout"
    history_rows: str = ".crash-history-table__row"
    history_multiplier_value: str = ".crash-history-table__row"
    bet_panels: str = ".crash-bet"
    manual_bet_panel: str = ".crash-bet"
    autoplay_toggle: str = ".crash-bet-btn--autobet"
    state_badge: str = ".crash-game__counter, .crash-timer__counter"
    crashed_badge: str = ".crash-game__counter"
    live_chart: str = ".crash-game__svg"
    round_id: str = ".crash-history-table__row"
    iframe_src_contains: str = "/games-frame/games/"
    ready_fallbacks: tuple[str, ...] = (
        ".crash-wrapper",
        ".crash__game.crash-game",
        ".crash-bet",
        ".crash-history",
        ".crash-game__timeline",
        ".crash-game__counter",
    )

    # The report confirms that the primary action control can be rendered twice
    # because there are two bet blocks. The parser should scope input/button reads
    # to `manual_bet_panel_xpath` first, then fall back to the first visible match.
    manual_bet_panel_xpath: str = (
        "(//*[contains(@class,'crash-bet')]"
        "[.//input[@id='bet-input'] and "
        ".//button[contains(@class,'crash-bet-btn--play')]])[1]"
    )
    play_button_fallback: str = ".crash-bet-btn--play"
    chart_timeline: str = ".crash-game__timeline"
    chart_svg: str = ".crash-game__svg"
    cashout_button_xpath: str = (
        "//button[contains(translate(normalize-space(.), "
        "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'cash out')]"
    )
    history_multiplier_value_xpath: str = (
        "//*[contains(@class,'crash-history-table__row')]"
        "//*[contains(normalize-space(.), 'x')]"
    )

    source_notes: dict[str, str] = field(
        default_factory=lambda: {
            "iframe": "Section 3: iframe.games-project-frame__item is the live game frame.",
            "ready_root": "Section 8: .crash-wrapper is the main game wrapper after SPA render.",
            "game_root": "Section 8: .crash__game.crash-game marks the central game container.",
            "multiplier": "Section 8: .crash-game__counter shows the live coefficient.",
            "countdown": "Section 8: .crash-timer__counter shows betting countdown values.",
            "history_rows": "Section 8: .crash-history-table__row contains previous rounds.",
            "bet_input": "Section 8: input#bet-input[data-testid='bet-input'] is the amount input.",
            "play_button": "Section 8: .crash-bet-btn--play is the place-bet control.",
            "manual_bet_panel_xpath": "Section 8: two panels render; first manual block is preferred.",
            "cashout_button_xpath": "Derived research selector for the dynamic live-round cash-out action.",
        }
    )
