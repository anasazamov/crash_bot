import asyncio, ssl, json, sys
import websockets

URL = "wss://s2zg0bhwgyuuin.com/games-frame/sockets/crash?ref=1&gr=1357&whence=22&fcountry=192&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5&access_token=eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvZmNhZjA1ZmUwZTYyZWY5MzlhYTFiMWE3YTg4ZTRiNzZhM2FjYWQwODc0NDQ3MjZhNjQyYjA0ZjI0NjBhNzBjNCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MTc5NzkzNzM4NSwiaWF0IjoxNzk3OTM2MTg1fQ.brOXFQryngXxfDUq0cghPtocSfQ1ly6CnWsz6mwVQKd4RGGz4YvzzKuf2jJEJjq37RKLffHwpt-8EdWlB_8fQA"

frames = []

async def main():
    for label, ctx in (("verified cert", ssl.create_default_context()),
                       ("unverified", ssl._create_unverified_context())):
        try:
            async with websockets.connect(URL, ssl=ctx, open_timeout=15) as ws:
                print(f"CONNECTED ({label})")
                await run(ws, frames)
            break
        except ssl.SSLError as ex:
            print("cert fail:", str(ex)[:120], "-> retry unverified")
            continue

async def run(ws, frames):
    await ws.send('{"protocol":"json","version":1}\x1e')
    try:
        async for msg in ws:
            for part in msg.split("\x1e"):
                part = part.strip()
                if not part:
                    continue
                frames.append(part)
                if len(frames) >= 12:
                    break
            if len(frames) >= 12:
                break
    except websockets.exceptions.ConnectionClosed:
        pass
    except asyncio.TimeoutError:
        pass

async def timed():
    try:
        await asyncio.wait_for(main(), timeout=8)
    except asyncio.TimeoutError:
        print("8s window ended")

asyncio.run(timed())
print("frames received:", len(frames))
for f in frames[:3]:
    print("FRAME:", f[:120])
targets = []
for f in frames:
    try:
        d = json.loads(f)
        targets.append(d.get("target", "?"))
    except Exception:
        targets.append("?")
print("targets:", targets)