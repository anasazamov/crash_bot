# Builds .qwen\protocol_facts.md and prints Bet/CashOut findings.
import json, collections

HAR = r'D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har'
MD = r'D:\Crash Bot\crash_bot\.qwen\protocol_facts.md'
FACTS = r'D:\Crash Bot\crash_bot\.qwen\har_facts.txt'

h = json.load(open(HAR, encoding='utf-8'))

def get_msgs(e):
    ms = e.get('_webSocketMessages')
    if ms:
        return ms
    txt = e.get('response', {}).get('content', {}).get('text', '')
    try:
        j = json.loads(txt)
        if isinstance(j, list):
            return j
    except Exception:
        pass
    out = []
    for p in txt.split('\x1e'):
        p = p.strip()
        if p:
            try:
                out.append(json.loads(p))
            except Exception:
                pass
    return out

def is_send(m):
    t = m.get('type')
    return t in (0, 'send', 'Send')

def payload(m):
    d = m.get('data')
    if isinstance(d, dict):
        return [d]
    if not isinstance(d, str):
        return []
    res = []
    for part in d.split('\x1e'):
        part = part.strip()
        if part:
            try:
                res.append(json.loads(part))
            except Exception:
                pass
    return res

counts = collections.Counter()
first = {}
for e in h['log']['entries']:
    if 'sockets/crash' not in e['request']['url']:
        continue
    for m in get_msgs(e):
        for p in payload(m):
            if not isinstance(p, dict) or 'target' not in p:
                continue
            t = p['target']
            direction = 'send' if is_send(m) else 'recv'
            counts[(direction, t)] += 1
            if direction == 'send' and t not in first:
                first[t] = json.dumps(p, separators=(',', ':'))

lines = ['=== CLIENT->SERVER SEND COUNTS (crash sockets) ===']
for (d, t), c in sorted(counts.items()):
    if d == 'send':
        lines.append('SEND %s x%d' % (t, c))
lines.append('')
lines.append('=== FIRST VERBATIM SEND PER TARGET (cap 600 chars) ===')
for t, s in first.items():
    lines.append('--- target=%s ---' % t)
    lines.append(s[:600])
lines.append('')
extract_block = '\n'.join(lines)
print(extract_block[:3000])

static = open(FACTS, encoding='utf-8').read()
doc = []
doc.append('# Protocol facts for pure-python SignalR WS client (1xBet Crash)')
doc.append('')
doc.append('## 1. POST /UserAuth/RefreshToken (verbatim from HAR)')
doc.append('')
doc.append('```')
doc.append(static)
doc.append('```')
doc.append('')
doc.append('## 2. Client->server WS invocations extracted from HAR (crash sockets)')
doc.append('')
doc.append('```')
doc.append(extract_block)
doc.append('```')
doc.append('')
doc.append('## 3. Prior repo captures / notes')
doc.append('')
doc.append('- grep for literal "target":"Bet" / "target":"CashOut" in .qwen, artifacts, tests, scripts: NO verbatim Bet/CashOut invocation objects found (HAR stores WS payloads with escaped quotes).')
doc.append('- .qwen\\har_report.md addendum (same HAR): target counts incl. Bet 5, OnCashout 1, Subscribe 5, Account 3 (sends+recvs).')
doc.append('- .qwen\\har_report.md: notification-service socket first send: {"arguments":[{"Accounts":[1920508627],"Balance":1}],"invocationId":"0","target":"Subscribe","type":1}')
doc.append('- .qwen\\direct_plan_report.md: message shape is FLAT (not nested under "invocation"): {"arguments":[...],"invocationId":"0","target":"Account","type":1}; server events e.g. {"type":1,"target":"OnStart","arguments":[{"l":57593890,"ts":1797936281900}]}, {"type":1,"target":"OnCrash","arguments":[{"l":57593890,"f":8.04,"ts":1797936296994}]}')
doc.append('- Handshake: send {"protocol":"json","version":1}\\x1e, receive {} then invocations; ping {"type":6}.')
doc.append('- Other saved WS URLs (older sessions, mm.1xbet.com host): scripts\\ws_collector.py:13 and src\\multiplier_demo\\automation\\relay_runner.py:44 use wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5')
doc.append('')
doc.append('## 4. Old browser-session argument construction (src\\multiplier_demo\\automation)')
doc.append('')
doc.append('- ws_bridge.py:620 call_hub(method, *args): injects JS that finds window.__crashConnection (or scans globals for obj with invoke+on) and runs conn.invoke.apply(conn, arguments[0]) with [method, *args]; returns {"ok":bool,"result"|"error":...}.')
doc.append('- action_handler.py place_bet(amount): self.ws_bridge.call_hub(self.bet_method, amount) -> hub invoke Bet-style method with ONE argument = the Decimal amount; falls back to DOM input+Play click on failure.')
doc.append('- action_handler.py cashout(): self.ws_bridge.call_hub(self.cashout_method) -> ONE argument only (method name), no args; DOM XPath/CSS click fallback.')
doc.append('- bet_method/cashout_method names are DISCOVERED at runtime: ws_bridge patches conn.invoke/send, logs {method,args} into window.__crashInvokes, extract_hub_methods() matches names via markers ("bet" / "cashout","cash_out","cash-out") with excludes (getbet, betlist, onbet, betupdate / getcashout, cashoutslist, oncashout); wait_for_capture() waits for a manual bet+cashout. So the repo never hardcoded Bet/CashOut argument shapes.')
doc.append('- Tracked server events (ws_bridge TRACKED_EVENTS): OnRegistration, OnStage, OnBetting, OnBets, OnStart, OnCashouts, OnProfits, OnCrash.')
doc.append('')

open(MD, 'w', encoding='utf-8').write('\n'.join(doc))
print('WROTE', MD)