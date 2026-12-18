# 1xBet Crash — SignalR Protocol Facts (extracted from 1xbet_crash_analysis.md)

Source: `D:\Crash Bot\crash_bot\1xbet_crash_analysis.md` (reverse-engineering report), plus
`src/multiplier_demo/config.py` and `src/multiplier_demo/automation/selectors.py`.
Everything below is what the report actually observed; gaps are marked **NOT DOCUMENTED**.

## 1. Transport / connection

- **WebSocket URL (Observed):**
  `wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5`
  - `gr=830` = game id (confirmed by `/games-frame/project` returning `{id:830, referenceId:1, whenceId:55}`), `ref=1` = referenceId, `whence=55` = platform id, `fcountry=192`, `v=1.5` = protocol version.
- **Protocol:** SignalR JSON protocol. Framing: messages terminated with `\u001e` (RS).
  - Client init: `{"protocol":"json","version":1}\u001e` → server replies `{}\u001e`.
  - Ping/heartbeat: `{"type":6}` both directions.
  - Invocation ack: `{"type":3,"invocationId":...,"result":...}`.
- **Handshake:** `Origin: https://mm.1xbet.com`; server responds `Access-Control-Allow-Origin: https://mm.1xbet.com`, `Access-Control-Allow-Credentials: true`. No subprotocol header observed. Cookies (`PAY_SESSION`, `SESSION`, `auid`) are sent (credentials enabled).
- Client library: `@microsoft/signalr`-style (`HubConnectionBuilder`, `JsonHubProtocol`, `HttpTransportType.WebSockets`) found in gamscdn chunk `71504097...js`.
- The game runs inside `iframe.games-project-frame__item` (`/games-frame/games/371?co=192&cu=87&lg=en&wh=55&tzo=5`); the WS is opened by the iframe SPA, not the host page.

## 2. Client → server calls

- **`Guest` (Observed):** `{"arguments":[{"activity":30,"currency":87}],"invocationId":"0","target":"Guest","type":1}` — sent right after handshake. `activity=30`, `currency=87` (currency id; matches `cu=87` in iframe URL). This is the only observed client invocation.
- **Bet placement / cash-out hub methods: NOT DOCUMENTED.** The report explicitly states bet/cashout action payloads were "intentionally not triggered in passive mode"; event names exist in the bundle but no active action schema is claimed. So there is no confirmed hub method name or argument list for placing a bet or cashing out.
  - Fallback (from selectors.py / report §8): DOM automation — `input#bet-input[data-testid='bet-input']`, play button `.crash-bet-btn--play[data-testid='game-play-btn']`, autoplay `.crash-bet-btn--autobet`, cash-out via XPath `//button[...contains 'cash out']`. Note: two bet blocks render; scope to the first manual panel.
  - Next step for exploit agent: trigger a bet/cashout with devtools and capture `target` names, or grep the crash bundle `https://gamscdn.com/web-v3/mfs/game-crash/Crash-Desktop.79313455.0e934c38574a.js` (~33 KB) for `.send(` / hub method strings.

## 3. Server → client event stream (round lifecycle)

Observed sequence: `OnRegistration` → `OnStage` → `OnBetting` → repeated `OnBets` → `OnStart` → `OnCashouts`/`OnProfits` stream → `OnCrash` → next `OnStage`.

| Event | Direction | Observed fields | Meaning (report) |
|---|---|---|---|
| `OnRegistration` | in | `ok,u,l,ln,s,a,w,p,t,d,n,bid,won,kx,fs,v,q` | Join/registration snapshot. `s=3` seen during an active round (state code). `l` current round id, `ln` next round id. Full semantics of `d,t,kx,v.bu,v.bx,p,s` **NOT DOCUMENTED**. |
| `OnStage` | in | `l,ln,ts` | Announces current round id `l` and next round id `ln` + timestamp `ts`. |
| `OnBetting` | in | `l,a,w,ts` | Betting window opens. `a` + `w` are two countdown time components (observed `a=5998 w=2000`, sum ≈ 8 s; measured `OnBetting → OnStart` delta ≈ 7.8 s). |
| `OnBets` | in | `l,bid,n,q` | Bet updates during betting phase. `bid` = total bet volume, `n` = player/bet count, `q` = incremental row diffs. |
| `OnStart` | in | `l,ts[,z]` | Round starts; optional `z` field seen once (semantics unknown). |
| `OnCashouts` | in | `l,won,d,n,q` | Cash-out updates during live round; `won` tracks total winnings; `q` row diffs (mapping of `q[].u/.v/.k/.win` only partially correlated, **NOT DOCUMENTED**). |
| `OnProfits` | in | `l,q` | Profit updates during live round. |
| `OnCrash` | in | `l,f,ts` | Round crash. `f` = final crash multiplier (e.g. `f=1.24`), matches UI counter. |
| ping | in/out | `type:6` | Heartbeat. |

## 4. Crash point / seeds / provably-fair

- **Crash point is NOT leaked before the round.** No field carrying the upcoming crash value appears in `OnRegistration`, `OnStage`, `OnBetting`, `OnStart` (fields are only ids/counts/timestamps). The crash multiplier `f` arrives only in `OnCrash` — i.e., after the round ends. Nothing in the report suggests the crash point is derivable in advance.
- **Seeds / nonce / server-seed hash: NOT DOCUMENTED.** The report never mentions server seed, server seed hash, client seed, nonce, or any provably-fair scheme. Candidate unexplained fields that could hide seed material: `kx`, `fs`, `v.bu`, `v.bx`, `s`, `p`, `t`, `d` in `OnRegistration` (all marked "Unclear" in the report). These need active-session inspection.
- **Round ids** (`l`, `ln`) are sequential integers (observed `l=11725578`, `ln=11725600` — note the gap; `ln` is not simply `l+1`, so next-round ids may skip or batch).

## 5. Round timing

- Betting window ≈ 8 s total (`a`+`w` countdown components, e.g. 5998 ms + 2000 ms; observed transition ~7.8 s).
- Live round duration: not fixed in the report (depends on crash point); UI timer counts `3 → 2 → 1` before start.
- After crash: graph freezes/resets, timer restarts, next `OnStage` arrives.

## 6. RTP / house edge

- **NOT DOCUMENTED.** No RTP or house-edge number appears anywhere in the report.

## 7. Demo vs live mode

- The report does not distinguish demo vs live game modes. `DEMO_MODE = True` in `config.py` refers to this repo targeting a local simulator/replay harness by default, not to a 1xBet demo mode. `base_url = https://mm.1xbet.com/en/games/crash`, default `target_cashout = 1.7`.

## 8. State machine enum (from bundle, Observed)

`isPlanned=0`, `isWaiting=1`, `isAcceptingBets=2`, `isStarted=3`, `isEnded=4`, `isClosed=5`.
Likely mapping: `isAcceptingBets` = countdown, `isStarted` = live multiplier, `isEnded` = crashed. Correlates with `OnRegistration.s` (`s=3` during active round).

## 9. Other useful facts

- All round-bound messages carry `l` (round id) — use it to correlate events and dedupe.
- No HTTP polling for game state; everything live is on the WS.
- Chart is SVG (`.crash-game__svg`), multiplier counter `.crash-game__counter`, countdown `.crash-timer__counter`, history rows `.crash-history-table__row` (Date/Time/Round ID/Bet/Odds/Win).
- Session cookies (`PAY_SESSION`, `SESSION`, `auid`) + `Origin` header are required for the WS handshake (credentials enabled).
- No SSE, no source maps, no explicit anti-debug found.