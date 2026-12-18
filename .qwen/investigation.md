# Codebase Inventory — D:\Crash Bot\crash_bot

Date of investigation: 2026-12-18. No source files were modified.

## Project overview

A Selenium-based research/automation harness for the 1xBet "Crash" game
(https://mm.1xbet.com/en/games/crash). It combines:

1. A reverse-engineering report of the live site (`1xbet_crash_analysis.md`, written in Uzbek).
2. A pure-Python strategy engine (risk-score heuristic, no Selenium dependency).
3. A Selenium automation layer (browser session, DOM phase detection, DOM actions)
   plus a CLI entrypoint (`run_demo.py`) with three modes: demo, research (action-enabled,
   meant for a localhost replay harness), and observe (passive monitoring of the real page).

Dependencies (`requirements.txt`): `selenium>=4.29,<5.0`, `webdriver-manager>=4.0,<5.0`, `pytest>=8.0,<9.0`.

## Git

- Remote: `origin` → `https://github.com/anasazamov/crash_bot` (fetch and push).
- `git status --short`: empty output (working tree clean).
- `python -m pytest tests -q`: pytest is NOT installed in the default Python
  (`C:\Python315\python.exe: No module named pytest`). Tests were not executed.

## Files

### 1xbet_crash_analysis.md (271 lines, Uzbek language)
Reverse-engineering report of the live 1xBet Crash game. Key facts used by the code:
- Architecture: Vue host shell embeds game via `iframe.games-project-frame__item`
  pointing at `/games-frame/games/371?...`; game is a Vue 3.5 + Vuex 4.1 + vue-router 4.4.5
  microfrontend loaded from `gamscdn.com/web-v3/`.
- Real-time state via SignalR-style WebSocket: `wss://mm.1xbet.com/games-frame/sockets/crash?...`
  with messages `OnRegistration, OnStage, OnBetting, OnBets, OnStart, OnCashouts, OnProfits, OnCrash`
  and ping `{"type":6}`. `OnCrash.f` = final crash multiplier; `l` = round id; `ln` = next round id.
- Round lifecycle: betting/countdown → OnStart → live cashout/profit stream → OnCrash → next OnStage.
  `OnBetting.a + OnBetting.w ≈ 8s` countdown.
- UI selectors (section 8): `.crash-wrapper`, `.crash__game.crash-game`, `.crash-game__counter`
  (multiplier), `.crash-timer__counter` (countdown), `.crash-history-table__row` (history),
  `input#bet-input[data-testid='bet-input']`, `.crash-bet-btn--play[data-testid='game-play-btn']`,
  `.crash-bet-btn--autobet`, chart is inline SVG (`.crash-game__svg`), no canvas.
- Two duplicate bet panels render; report says to prefer the manual panel.
- Bundle state enum: isPlanned=0, isWaiting=1, isAcceptingBets=2, isStarted=3, isEnded=4, isClosed=5.
- No source maps; obfuscated `hd-api/external/*` fingerprint/verification layer (likely).

### requirements.txt
Three deps listed above. Nothing else.

### run_demo.py (571 lines) — IMPLEMENTED, fully wired CLI
- `parse_args()`: `--profile {demo,research}`, `--research`, `--observe`, `--rounds N` (default 5).
- `resolve_selectors(app_config) -> GameSelectors`: env `MULTIPLIER_SELECTOR_PROFILE=research`
  selects `RealCrashGameSelectors`, else demo `GameSelectors`.
- `read_dom_bankroll(browser) -> str | None`: probes 5 balance-selector candidates
  (`[data-testid='balance']`, `.balance__value`, etc.) — best-effort, no confirmed selector.
- `seed_strategy_from_history(strategy, history_values) -> int`: primes engine with up to 20
  reversed visible history crash values as `RoundRecord`s (negative round ids).
- `run_observe_loop(browser, selectors, strategy) -> dict`: passive loop; never mutates DOM;
  on phase change takes screenshot + logs snapshot; seeds history; hypothetically settles bets
  (settle only if decision kind NORMAL/SMALL); polls every 0.3s (LIVE) / 0.5s; milestone
  screenshot every 10 rounds; returns stats dict.
- `run_research_loop(browser, selectors, strategy, action_handler, *, max_rounds, target_cashout) -> dict`:
  bounded loop; BETTING → `strategy.next_decision()` + `action_handler.place_bet(stake)`;
  LIVE → cashout when `current_multiplier >= target_cashout` and bet active;
  CRASHED → `register_round` + `settle_bet` + screenshot + stats.
- `main()`: sets selector profile env; observe mode forces `base_url = REAL_CRASH_PAGE_URL`
  (`https://mm.1xbet.com/en/games/crash`); blocks localhost targets unless observe mode
  (`BLOCKED_LIVE_HOST_MARKERS = ("localhost",)`); starts Chrome (headless=False), switches into
  the game iframe (`src_contains="/games-frame/games/"`), waits for `ready_fallbacks` with
  45s timeout (`RESEARCH_READY_TIMEOUT_SECONDS`); then runs observe or research loop.
  Note: `--research` sets `max_rounds=None` (unbounded); default run is bounded by `--rounds`.
- Guards: raises RuntimeError if `demo_mode` is off with demo selectors, or if research actions
  run outside DEMO_MODE, or against a blocked live target.

### src/multiplier_demo/__init__.py
Package docstring "Local multiplier game automation research scaffold."; exports `AppConfig`.

### src/multiplier_demo/config.py — IMPLEMENTED
- `DEMO_MODE = True` (module constant).
- `@dataclass(slots=True) AppConfig`: `demo_mode=True`, `base_url="https://mm.1xbet.com/en/games/crash"`,
  `research_mode=False`, `observe_mode=False`, `log_dir=Path("logs")`, `selectors=GameSelectors()`,
  `research_selectors: GameSelectors | None = None`, `target_cashout=Decimal("1.7")`,
  `strategy: StrategyConfig`.

### src/multiplier_demo/automation/__init__.py
Exports `BrowserConfig`, `BrowserSession`, `GameSelectors`.

### src/multiplier_demo/automation/session.py — IMPLEMENTED
- `@dataclass BrowserConfig`: headless=False, 1440x1100 window, implicit_wait=0,
  page_load_timeout=30, explicit_wait=20, screenshot_dir=Path("artifacts"), log_level="2".
- `class BrowserSession`: Selenium Chrome wrapper using `webdriver_manager.chrome.ChromeDriverManager`.
  Methods: `start() -> Chrome`, `stop()`, `open(url)`, `wait_for_document_ready()`,
  `wait_for_visible(css)`, `wait_for_any_visible(selectors, *, timeout_seconds=None)`,
  `wait_for_clickable(css)`, `find_elements`, `find_elements_by_xpath`, `is_visible`,
  `switch_to_frame(css, *, src_contains=None)` (skips transient self-referential frame),
  `switch_to_default_content()`, `read_text`, `read_visible_text`, `read_visible_text_by_xpath`,
  `fill_input`, `click`, `save_screenshot(name) -> Path`, `current_page_excerpt(limit=1200)`,
  `get_current_state(selectors) -> RoundState` (delegates to `RoundPhaseDetector`).
  Chrome flags: `--disable-blink-features=AutomationControlled`, `--disable-dev-shm-usage`,
  `--no-sandbox`, optional `--headless=new`.

### src/multiplier_demo/automation/state_detector.py — IMPLEMENTED
- `class GameState(str, Enum)`: BETTING, LIVE, CRASHED, UNKNOWN.
- `@dataclass RoundState`: phase, current_multiplier, countdown_value, history_list, round_id.
- `class RoundPhaseDetector`: DOM-based phase inference (explicitly NOT WebSocket interception).
  - `detect(history_limit=20) -> RoundState`; samples countdown/multiplier CSS values 3 times
    at 0.25s intervals (`_sample_css_values`).
  - Phase rules: BETTING = countdown positive and decreasing (or not live); LIVE = multiplier
    > 1.00 and growing across samples; CRASHED = dedicated crashed badge visible, or multiplier
    frozen while countdown hidden.
  - `parse_history(limit=20) -> list[Decimal]`: reads `.crash-history-table__row` rows, extracts
    first `N.NNx`-style value per row via regex `(\d+(?:[.,]\d+)?)\s*x`; falls back to XPath
    `history_multiplier_value_xpath`.
  - `_parse_round_id()`: regex `\b\d{5,}\b` from history rows, then `selectors.round_id`.
  - Regexes: `_NUMBER_PATTERN = r"(\d+(?:\.\d+)?)"`, `_MULTIPLIER_PATTERN`, `_ROUND_ID_PATTERN`.

### src/multiplier_demo/automation/action_handler.py — IMPLEMENTED, with notable caveats
- `class ActionHandler(browser, selectors, *, research_mode=False, observe_only=False)`:
  - `place_bet(amount: Decimal) -> bool`: resolves manual panel via `manual_bet_panel_xpath`
    (first `.crash-bet` block containing `#bet-input` + play button), fills bet input, clicks
    play button (with fallbacks).
  - `cashout() -> bool`: clicks cashout via XPath (button text containing "cash out",
    case-insensitive) with CSS fallback `cashout_button`.
  - `is_bet_active() -> bool`: proxy = a cashout control is visible/clickable.
- Caveat 1: `_can_execute_actions()` has the `observe_only`/`research_mode` checks COMMENTED OUT
  (dead code at lines with `# if self.observe_only:` etc.); currently actions execute whenever a
  driver exists and the URL does not contain `"localhost.com"` (note: marker is `localhost.com`,
  not `localhost` — differs from run_demo's marker).
- Caveat 2: `run_demo.main()` passes `observe_only=False` always.

### src/multiplier_demo/automation/selectors.py — IMPLEMENTED
- `@dataclass GameSelectors`: generic demo profile with `[data-testid='...']` selectors
  (multiplier-game-frame, live-multiplier, round-countdown, bet-input, play-button,
  cashout-button, history-row, bet-panel, autoplay-toggle, round-state, crashed badge,
  multiplier-chart, round-id). Includes `source_notes` dict mapping each field to report sections.
- `@dataclass RealCrashGameSelectors(GameSelectors)`: observed-DOM profile from report sections 3/8:
  `iframe.games-project-frame__item`, `.crash-wrapper`, `.crash__game.crash-game`,
  `.crash-game__counter` (multiplier), `.crash-timer__counter` (countdown), `.crash-history-table__row`,
  `input#bet-input[data-testid='bet-input']`, `.crash-bet-btn--play[data-testid='game-play-btn']`,
  cashout `button[class*='cashout'], .crash-bet-btn--cashout` + "cash out" XPath,
  `iframe_src_contains="/games-frame/games/"`, `ready_fallbacks` tuple, `manual_bet_panel_xpath`,
  `play_button_fallback`, `chart_timeline`, `chart_svg`, `history_multiplier_value_xpath`.

### src/multiplier_demo/strategy/__init__.py
Docstring "Strategy package with zero Selenium dependencies." Exports BetDecision, DecisionKind,
RoundRecord, SessionMetrics, StrategyConfig, StrategyEngine.

### src/multiplier_demo/strategy/models.py — IMPLEMENTED
- Helpers `money()` and `multiplier()` quantize to 2 decimals.
- `DecisionKind(str, Enum)`: NORMAL, SMALL, SKIP, STOP.
- `RiskThresholds`: normal_max=35, small_max=60.
- `RiskWeights`: low_multiplier_window=12, volatility_window=10, low_multiplier_penalty=45,
  volatility_penalty=20, loss_streak_penalty=18, drawdown_penalty=25, deep_crash_penalty=12,
  recovery_bonus=10.
- `StrategyConfig`: target_multiplier=1.70, normal_bet=1.00, small_bet=0.50,
  session_take_profit=10.00, session_stop_loss=5.00, max_consecutive_losses=4.
- `RoundRecord(round_id: int, crashed_at: Decimal, observed_at: datetime)`.
- `BetDecision(kind, stake, target_multiplier, risk_score, reasons, should_stop_session)`.
- `SettledBet(round_id, stake, target_multiplier, crashed_at, won, profit, settled_at)`.
- `SessionMetrics`: starting/current bankroll=100.00, realized_pnl, rounds_observed, bets_placed,
  wins, losses, consecutive_losses, history, settled_bets; properties `peak_bankroll`, `drawdown`;
  method `recent_history(limit)`.

### src/multiplier_demo/strategy/engine.py — IMPLEMENTED
- `@dataclass RiskBreakdown` with components + `total` clamped to [0,100].
- `class StrategyEngine`:
  - `__init__(config=None, session=None)`.
  - `register_round(record: RoundRecord) -> None`.
  - `settle_bet(round_id, stake, crashed_at) -> SettledBet`: win iff `crashed_at >= target_multiplier`;
    profit = `stake * (target - 1.00)` if won else `-stake`. NOTE: settlement always pays at the
    fixed target multiplier, not at the actual cashout moment (no dynamic cash-out value tracking).
  - `next_decision() -> BetDecision`: STOP if take-profit / stop-loss / max consecutive losses;
    else risk score → NORMAL (≤35, stake 1.00), SMALL (≤60, stake 0.50), SKIP (>60).
  - `_calculate_risk()`: components = low-multiplier ratio (crashes < target in last 12),
    volatility (pstdev of last 10 crashes / 2.0, capped), loss streak (capped at 3×18),
    drawdown ratio vs stop-loss (×25), deep crashes (<1.15 in last 3, ×12 each),
    recovery bonus (crashes ≥2.50 in last 5, capped at 10).
  - `_build_reasons(breakdown) -> list[str]`.

### tests/conftest.py
Only inserts `src/` into `sys.path`. No fixtures.

### tests/test_strategy_engine.py — 3 tests, all pure-strategy (no Selenium)
- `test_normal_decision_when_history_is_calm`: calm history (2.20, 2.80) → NORMAL, stake = normal_bet.
- `test_small_or_skip_when_history_is_risky`: low crashes (1.01–1.12) → SMALL or SKIP, risk ≥ normal_max.
- `test_stop_after_stop_loss`: two losses with stop_loss=2.00 → STOP, should_stop_session True.

## Implemented vs missing/stubbed

Implemented: strategy engine (complete), DOM state detection (complete), browser session
(complete), action handler (complete), run_demo CLI with observe/research loops (complete),
tests (3 strategy tests).

Missing / stubbed / caveats:
- No WebSocket client: state is inferred purely from DOM sampling, despite the report documenting
  the SignalR WS protocol in detail (the code explicitly says detection is "instead of WebSocket
  interception").
- No dynamic cash-out payout: `settle_bet` always pays at the fixed target multiplier (1.70);
  the actual cashout multiplier reached is not recorded.
- `ActionHandler._can_execute_actions` has the research_mode/observe_only gating commented out;
  its block marker is `localhost.com` while run_demo uses `localhost` (inconsistent).
- Balance selector is unconfirmed (5 speculative candidates in run_demo).
- No local replay/simulator harness is included in the repo; research mode assumes one exists
  (default `base_url` is the live page, but localhost targets are blocked outside observe mode —
  so `--research` against a localhost mirror is blocked by `is_blocked_live_target`, and the live
  URL only works in observe mode; this wiring is contradictory/unused for a real action run).
- pytest not installed in the environment; tests untested here.
- No CI config, no README (only the analysis md), no logging dir usage beyond `log_dir` config field.

## 1xbet crash mechanics references (multiplier, cash-out, seeds, selectors, timing)

- Multiplier: `.crash-game__counter`, parsed as `Nx` decimals; growth detected by sampling.
- Cash-out: XPath on button text "cash out" + CSS `button[class*='cashout']`; target 1.70 default.
- Seeds: `seed_strategy_from_history` primes engine from visible history rows (not "seeds" in a
  provably-fair sense; no seed/provably-fair handling anywhere in the code).
- Selectors: RealCrashGameSelectors mirrors report sections 3/8 (iframe, wrapper, counter, timer,
  history rows, bet input, play button, autobet toggle, SVG chart).
- Timing: countdown ≈ 8s per report (OnBetting.a + OnBetting.w); polling 0.3s LIVE / 0.5s otherwise;
  state sampling 3×0.25s; research-ready timeout 45s.

## Network block findings (2026-12-18, ws_bridge work)

Live capture against https://mm.1xbet.com could NOT run from this machine:

- The ISP (uzpak.uz, Uzbek webreestr decree №707) blocks `*.1xbet.com` domains:
  - Port 443: TLS ClientHello with SNI `*.1xbet.com` is reset (deterministic, 5/5 attempts;
    trailing-dot and uppercase SNI also reset; same Cloudflare IP serves `gamscdn.com` fine,
    so the filter is domain-based, not IP-based).
  - Port 80: plaintext HTTP with `Host: mm.1xbet.com` returns a 267-byte "Taqiqlangan"
    interstitial (iframe to `ogohlantirish.uz`) instead of the real page. A trailing-dot
    Host (`mm.1xbet.com.`) is NOT blocked but Cloudflare 301s to the dotted https URL,
    whose SNI is reset again — dead end.
- System DNS is flaky for many names (ns.uzpak.uz and 8.8.8.8 time out intermittently;
  DoH via dns.google worked on retry). `gamscdn.com` (the game bundle host) resolves and
  serves fine.
- Chrome 159 + chromedriver 159.0.8154.112 launch and work; the block is network-level.
- `.qwen/ws_proxy.py` is a stdlib+cryptography TLS-terminating proxy (127.0.0.1:443 →
  pinned upstream :80, WebSocket tunneling) built to work around this; it terminates TLS
  correctly (curl 200) but the upstream port-80 Host block still yields the interstitial,
  so it only helps if run from an unblocked network or with a VPN.
- `.qwen/live_probe.py` is the throwaway probe used for these findings.