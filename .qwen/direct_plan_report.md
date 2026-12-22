# Direct-reach plan report — 1xBet rotation domains (2026-12-22)

## STEP 1 — DoH TXT feed (w.bw9iawxl.com)
- Cloudflare DoH (https://cloudflare-dns.com/dns-query, accept: application/dns-json): **works** (Status 0, 1 answer).
- Google DoH (https://dns.google/resolve): **failed from this PC** (curl exit code 000, no response — blocked or unreachable).
- TXT data: `"zZEeMnhpR5ZeWPMd2VhiEve8RS/Q3cU7aU2NZjx4eRg2Qyc/QT6klzh/d0UjrEa4BylB1xBu6209caNIIKuAzw=="`
- Base64-decoded (raw and urlsafe identical): 48 bytes of **binary, not a plaintext host list**:
  `\xcd\x91\x1e2xiG\x96^X\xf3\x1d\xd9Xb\x12\xf7\xbcE/\xd0\xdd\xc5;iM\x8df<xy\x186C'?A>\xa4\x978\x7fwE#\xacF\xb8\x07)A\xd7\x10n\xebm=q\xa3H \xab\x80\xcf`
- Conclusion: the TXT feed is an encrypted/obfuscated blob (likely XOR/AES with a key embedded in the app), not directly usable as a hostname list without reversing the decode.

## STEP 2 — DoH A record
- s2zg0bhwgyuuin.com A record via Cloudflare DoH: **94.241.188.54**

## STEP 3 — Direct TLS/HTTP
- `curl --resolve s2zg0bhwgyuuin.com:443:94.241.188.54 https://s2zg0bhwgyuuin.com/games-frame/games/371` → **200, 3963 bytes**.
  Content: real Vue app shell, `<title>host-b2c-mob</title>` → **REAL** (not a block page).
- Plain DNS (no --resolve): **200**. ISP DNS (195.158.0.1) resolves s2zg0bhwgyuuin.com → 94.241.188.54 (same IP).
- Conclusion: rotation domain is reachable directly; ISP DNS does NOT poison this hostname.

## STEP 4 — HAR protocol extraction (HTTPToolkit_2026-12-22_16-00.har)
WS entry: `wss://s2zg0bhwgyuuin.com/games-frame/sockets/crash?ref=1&gr=1357&whence=22&fcountry=192&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5&access_token=<JWT>`
- 315 WS frames captured. Frames may contain MULTIPLE SignalR messages concatenated, separated by `\x1e` — parser must split on `\x1e`.
- Message shape (flat, NOT nested under "invocation"): `{"arguments":[...],"invocationId":"0","target":"Account","type":1}` (type 1 = client invocation).
- (b) Client invocations found in capture: **only `Account`**: `[{"activity": 30, "account": 1920508627}]`. **No Bet, CashOut, or Subscribe invocations exist in this HAR** (observation-only session; all 15 other sends are target-less handshake/ping frames).
- (c) Server pushes (type 1, flat):
  - OnStart: `{"type": 1, "target": "OnStart", "arguments": [{"l": 57593890, "ts": 1797936281900}]}`
  - OnCrash: `{"type": 1, "target": "OnCrash", "arguments": [{"l": 57593890, "f": 8.04, "ts": 1797936296994}]}`
  - (`l` = round/lobby id, `f` = crash factor, `ts` = ms timestamp)
- (d) JWT origin: **FOUND** — `POST https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken` (status 200) response body contains the token. JWT is ES256, claims: sub=50/1920508627, app=5cabc217161474bf_2, sid=01a29d29-3e21-7392-b945-3ec6396cbeee, xgr=1357, scope=all, nbf/exp span = 1200 s (20 min).

## STEP 5 — Direct WS upgrade test (.qwen\ws_direct_test.py, websockets 13.1)
- Connect to wss://s2zg0bhwgyuuin.com/games-frame/sockets/crash?<full query> with **verified default SSL context: SUCCESS** (no cert problem).
- After sending `{"protocol":"json","version":1}\x1e`, received **2 frames in 8 s**: `{}` then `{"type":7}` (SignalR Close). No OnRegistration / no game data.
- Cause: the captured JWT was **already expired** at test time (exp=1797937385; test ran 655 s past expiry). The WS handshake/TLS works directly; a fresh token from /UserAuth/RefreshToken is required for a live session.

## Verdict
Direct reachability from this PC: **confirmed** for DNS (ISP DNS resolves), HTTPS (200 real content), and WS upgrade (TLS verified, SignalR handshake answered). No CF Worker needed. Blocker for a pure-python client: obtain a fresh ES256 JWT via POST /UserAuth/RefreshToken (20-min TTL) and refresh periodically.