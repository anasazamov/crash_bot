# Protocol facts for pure-python SignalR WS client (1xBet Crash)

## 1. POST /UserAuth/RefreshToken (verbatim from HAR)

```
=== POST /UserAuth/RefreshToken ===
METHOD: POST
URL: https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken
--- REQUEST HEADERS (cap 20) ---
X-Language: uz_UZ
X-Whence: 22
X-Referral: 1
X-Group: 1357
X-BundleId: org.xbet.client1
AppGuid: 5cabc217161474bf_2
X-FCountry: 192
User-Agent: org.xbet.client1-user-agent/1xbet-prod-v260.4.0
Version: 1xbet-prod-v260.4.0
X-DeviceManufacturer: Xiaomi
X-DeviceModel: 21121119SG
X-Request-Guid: 1_5cabc217161474bf_2_1797936182745_31_260_-2132575451
connection: keep-alive
X-Country: 192
Accept-Encoding: br, gzip
Content-Type: application/json; charset=utf-8
Content-Length: 534
Host: s2zg0bhwgyuuin.com
--- REQUEST BODY (postData) ---
{"RefreshToken":"eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvMTVlMjVkNDU3NTBlZjc3N2Y4MDE1NTE1M2JmZGE0ZDU4MjUzMTc5MmM5ODEzYjA3ZWE2MTMxZDljYTliNjQwMiIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzUwNTAsImV4cCI6MjE0NTkwNjAwMCwiaWF0IjoxNzk3OTM1MDUwfQ.SITHDG6-BGhxpBGPVHj0yCZFzhN-G85dfkfEDd0eVatBLcZEZY_6XOkjo4JclulWxr_TjEcsm73FCsdKkJaPvA","Language":"uz_UZ"}
--- RESPONSE BODY (first 800 chars) ---
{"Success":true,"Value":{"Token":"eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvZmNhZjA1ZmUwZTYyZWY5MzlhYTFiMWE3YTg4ZTRiNzZhM2FjYWQwODc0NDQ3MjZhNjQyYjA0ZjI0NjBhNzBjNCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MTc5NzkzNzM4NSwiaWF0IjoxNzk3OTM2MTg1fQ.brOXFQryngXxfDUq0cghPtocSfQ1ly6CnWsz6mwVQKd4RGGz4YvzzKuf2jJEJjq37RKLffHwpt-8EdWlB_8fQA","RefreshToken":"eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvY2RiZGZmYjdhMzc1NGFjM2RlODJmOWYyNzA3MDU4OWNlMGU3MTQ2ZDA5MzM2YTRjYjU4MGE3MTNkZWRjMjZjOCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5L

=== WS REQUEST URL (full, verbatim) ===
wss://s2zg0bhwgyuuin.com/games-frame/sockets/crash?ref=1&gr=1357&whence=22&fcountry=192&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5&access_token=eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvZmNhZjA1ZmUwZTYyZWY5MzlhYTFiMWE3YTg4ZTRiNzZhM2FjYWQwODc0NDQ3MjZhNjQyYjA0ZjI0NjBhNzBjNCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MTc5NzkzNzM4NSwiaWF0IjoxNzk3OTM2MTg1fQ.brOXFQryngXxfDUq0cghPtocSfQ1ly6CnWsz6mwVQKd4RGGz4YvzzKuf2jJEJjq37RKLffHwpt-8EdWlB_8fQA

=== WS REQUEST URL (full, verbatim) ===
wss://s2zg0bhwgyuuin.com/games-frame/sockets/crash?ref=1&gr=1357&whence=22&fcountry=192&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5&access_token=eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvZmNhZjA1ZmUwZTYyZWY5MzlhYTFiMWE3YTg4ZTRiNzZhM2FjYWQwODc0NDQ3MjZhNjQyYjA0ZjI0NjBhNzBjNCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MTc5NzkzNzM4NSwiaWF0IjoxNzk3OTM2MTg1fQ.brOXFQryngXxfDUq0cghPtocSfQ1ly6CnWsz6mwVQKd4RGGz4YvzzKuf2jJEJjq37RKLffHwpt-8EdWlB_8fQA

=== WS REQUEST URL (full, verbatim) ===
wss://s2zg0bhwgyuuin.com/games-frame/sockets/crash?ref=1&gr=1357&whence=22&fcountry=192&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5&access_token=eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvZmNhZjA1ZmUwZTYyZWY5MzlhYTFiMWE3YTg4ZTRiNzZhM2FjYWQwODc0NDQ3MjZhNjQyYjA0ZjI0NjBhNzBjNCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MTc5NzkzNzM4NSwiaWF0IjoxNzk3OTM2MTg1fQ.brOXFQryngXxfDUq0cghPtocSfQ1ly6CnWsz6mwVQKd4RGGz4YvzzKuf2jJEJjq37RKLffHwpt-8EdWlB_8fQA

```

## 2. Client->server WS invocations extracted from HAR (crash sockets)

```
=== CLIENT->SERVER SEND COUNTS (crash sockets) ===
SEND Account x3
SEND Bet x5

=== FIRST VERBATIM SEND PER TARGET (cap 600 chars) ===
--- target=Account ---
{"arguments":[{"activity":30,"account":1920508627}],"invocationId":"0","target":"Account","type":1}
--- target=Bet ---
{"arguments":[{"i":0,"stage":57594742,"bet":3000,"x":2}],"invocationId":"1","target":"Bet","type":1}

```

## 3. Prior repo captures / notes

- grep for literal "target":"Bet" / "target":"CashOut" in .qwen, artifacts, tests, scripts: NO verbatim Bet/CashOut invocation objects found (HAR stores WS payloads with escaped quotes).
- .qwen\har_report.md addendum (same HAR): target counts incl. Bet 5, OnCashout 1, Subscribe 5, Account 3 (sends+recvs).
- .qwen\har_report.md: notification-service socket first send: {"arguments":[{"Accounts":[1920508627],"Balance":1}],"invocationId":"0","target":"Subscribe","type":1}
- .qwen\direct_plan_report.md: message shape is FLAT (not nested under "invocation"): {"arguments":[...],"invocationId":"0","target":"Account","type":1}; server events e.g. {"type":1,"target":"OnStart","arguments":[{"l":57593890,"ts":1797936281900}]}, {"type":1,"target":"OnCrash","arguments":[{"l":57593890,"f":8.04,"ts":1797936296994}]}
- Handshake: send {"protocol":"json","version":1}\x1e, receive {} then invocations; ping {"type":6}.
- Other saved WS URLs (older sessions, mm.1xbet.com host): scripts\ws_collector.py:13 and src\multiplier_demo\automation\relay_runner.py:44 use wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5

## 4. Old browser-session argument construction (src\multiplier_demo\automation)

- ws_bridge.py:620 call_hub(method, *args): injects JS that finds window.__crashConnection (or scans globals for obj with invoke+on) and runs conn.invoke.apply(conn, arguments[0]) with [method, *args]; returns {"ok":bool,"result"|"error":...}.
- action_handler.py place_bet(amount): self.ws_bridge.call_hub(self.bet_method, amount) -> hub invoke Bet-style method with ONE argument = the Decimal amount; falls back to DOM input+Play click on failure.
- action_handler.py cashout(): self.ws_bridge.call_hub(self.cashout_method) -> ONE argument only (method name), no args; DOM XPath/CSS click fallback.
- bet_method/cashout_method names are DISCOVERED at runtime: ws_bridge patches conn.invoke/send, logs {method,args} into window.__crashInvokes, extract_hub_methods() matches names via markers ("bet" / "cashout","cash_out","cash-out") with excludes (getbet, betlist, onbet, betupdate / getcashout, cashoutslist, oncashout); wait_for_capture() waits for a manual bet+cashout. So the repo never hardcoded Bet/CashOut argument shapes.
- Tracked server events (ws_bridge TRACKED_EVENTS): OnRegistration, OnStage, OnBetting, OnBets, OnStart, OnCashouts, OnProfits, OnCrash.
