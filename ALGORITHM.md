# Crash Bot — Committed Algorithm

## Game model
1xBet Crash: the multiplier rises from 1.00x; the crash point is pre-determined.
Cashing out before the crash wins `bet * multiplier`; otherwise the bet is lost.

Model (assumption, industry-standard Spribe/BC-style):
- `h = HMAC_SHA256(server_seed, client_seed:nonce)`
- `r = int(h[:13], 16) / 2^52`
- `crash = max(1.00, floor(100 * RTP / (1 - r)) / 100)` with `RTP = 0.97`
- `P(crash >= k) = 0.97 / k`

Rounds are i.i.d.; the server seed is revealed only after the round, so
prediction from the stream is impossible. EV of any cash-out target = -3% * bet.

## Committed strategy (Fable 5.2, round 2): BOLD PLAY
Dubins–Savage result: under subfair games, bold play maximizes the probability
of reaching a goal. Constants:
- `TARGET_MULT = 2.0`
- `GOAL_FACTOR = 1.5` (take-profit = 1.5 * B0)
- `ROUND_CAP = 10`
- `stake = min((goal - bankroll) / (TARGET_MULT - 1), bankroll)`
- Win iff `crash >= TARGET_MULT`

Simulation (N=10000): bold `P(profit) = 0.647`, mean rounds 2.03;
timid (flat 0.5% stake, target 1.70, 300 rounds) `P(profit) = 0.267`.
EV remains -3%: bold play wins more sessions, but losing sessions lose everything.

## Edge audit (phase 1)
- KS test of observed crash distribution vs CDF `1 - 0.97/x` (p > 0.05 => no edge).
- Quirk tests: `fs` leak (R² > 0.02), kx pre-crash leak, bet-size dependence
  (|Spearman| > 0.03), instant-1.00x excess > 5pp, seed-reuse HMAC replay,
  demo-vs-live KS.
- Run: `python run_demo.py --audit rounds.json`

## Architecture
- SignalR WebSocket: `wss://mm.1xbet.com/games-frame/sockets/crash`, driven by
  `ws_bridge.py` monkey-patching `HubConnection` `invoke`/`send` and `on()` handlers.
- Events: `OnRegistration`, `OnStage`, `OnBetting`, `OnBets`, `OnStart`,
  `OnCashouts`, `OnProfits`, `OnCrash(f)`.
- Bet/cash-out hub methods are captured at runtime via `--ws-capture`;
  placeholders `BET_METHOD="PlaceBet"`, `CASHOUT_METHOD="CashOut"` in `config.py`.
- DOM fallback selectors: `#bet-input`, `.crash-bet-btn--play`.

## How to run
- `python run_demo.py --simulate 10000` — offline simulation
- `python run_demo.py --audit PATH` — edge audit on recorded rounds
- `python run_demo.py --ws-capture` — capture hub method names live
- Existing demo / research / observe modes remain available.
- Tests: `python -m pytest tests -q`

## Known constraints
- This machine's ISP blocks `*.1xbet.com` (TLS reset on 443 SNI), so live
  capture/backtest must run on an unblocked network or VPN.
- `settle()` pays the actual cash-out: `bet * cashout` if `cashout <= crash`,
  else `-bet`.

## Round 3 findings
- `bx` <-> `f` Spearman rho = +0.852 is **mechanical survivorship**: cash-outs
  can only settle below the final crash `f`, so a final-`bx` correlation with
  `f` carries no predictive information.
- `bu` is flat vs `f` (rho = -0.011): the bet-size field carries no signal.
- KS test rejects the RTP-implied shape: p = 3.85e-16 (shape deviation, not
  just tail).
- RTP MLE = 1.01 * (1 - n0/n) = 0.9745 vs tail estimate 2 * P(f >= 2) = 0.9642.
- Keep `TARGET_MULT = 2.0`: empirical P(reach 1.5 * B0) = 0.6425.
- HALT rule: stop the session once n >= 5000 observed rounds and
  p2 = n2/n < 0.465 (engine `halted` flag; `config.HALT_N` / `config.HALT_P2`).
- `c(m)` cashout feature (`edge_audit.cashout_feature`,
  `edge_audit.test_cashout_predictive`) is pending live data: adopt only if
  p < 0.001 on >= 20k rounds. It needs live-stream incremental cashout diffs
  (`OnCashouts`/`OnProfits`), which `ws_bridge` now carries on round records.