import json, os, datetime
p = r'C:\Users\UltraPC\.claude\projects\D--Crash-Bot-crash-bot\761e4121-ccda-4265-a422-0f25d85b50c6.jsonl'
lines = open(p, encoding='utf-8').read().splitlines()
print('lines', len(lines))
print('mtime', datetime.datetime.fromtimestamp(os.path.getmtime(p)))
users, assistants, touched, ts_first, ts_last = [], [], set(), None, None
for l in lines:
    try: d = json.loads(l)
    except: continue
    t = d.get('timestamp')
    if t:
        ts_first = ts_first or t; ts_last = t
    if d.get('type') == 'user':
        c = d.get('message', {}).get('content')
        if isinstance(c, str): txt = c
        elif isinstance(c, list): txt = ' '.join(x.get('text','') for x in c if isinstance(x, dict) and x.get('type')=='text')
        else: txt = ''
        txt = txt.strip()
        if txt and not txt.startswith('<'): users.append((t, txt[:150]))
    if d.get('type') == 'assistant':
        c = d.get('message', {}).get('content') or []
        for x in c:
            if not isinstance(x, dict): continue
            if x.get('type') == 'text' and x.get('text','').strip():
                assistants.append((t, x['text'].strip()[:200]))
            if x.get('type') == 'tool_use':
                inp = x.get('input', {})
                fp = inp.get('file_path') or inp.get('notebook_path')
                if fp: touched.add(('file', fp))
                cmd = inp.get('command')
                if cmd and any(k in cmd for k in ('src', 'scripts', 'git', 'move', 'rename', 'relay', 'tests')):
                    touched.add(('cmd', cmd[:160]))
print('ts_first', ts_first, 'ts_last', ts_last)
print('--- USER MSGS', len(users))
for u in users[:10]: print(u)
print('--- LAST 3 ASSISTANT')
for a in assistants[-3:]: print(a)
print('--- TOUCHED', len(touched))
for x in sorted(touched)[:60]: print(x)