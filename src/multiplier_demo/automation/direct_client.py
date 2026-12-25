"""Pure-python direct SignalR WebSocket client for 1xBet Crash.

Protocol facts (see .qwen\\protocol_facts.md):
- WS endpoint: wss://<host>/games-frame/sockets/crash?ref=1&gr=1357&whence=22
  &fcountry=192&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5&access_token=<JWT>
- SignalR JSON protocol v1; frames are split on the 0x1E record separator.
- Handshake: send {"protocol":"json","version":1}\\x1e, server replies {}\\x1e.
- Client invocations are flat: {"arguments":[...],"invocationId":"N",
  "target":"Bet","type":1}; invocationId increments per connection.
- Token: POST https://<host>/UserAuth/RefreshToken with
  {"RefreshToken":"<long-lived JWT>","Language":"uz_UZ"}; the response carries
  a fresh 20-minute Token and a new long-lived RefreshToken (rotation).

The pure helpers ``parse_frames`` and ``build_invocation`` are network-free
and unit-tested; the class handles token load/refresh/persist, the host
fallback chain, and target dispatch.
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

import websockets

# --- Protocol constants (verbatim from HAR / protocol_facts.md) ---
HOST_FALLBACK_CHAIN = ["s2zg0bhwgyuuin.com", "w.bw9iawxl.com", "neto4cdn.com"]
WS_PATH = "/games-frame/sockets/crash"
WS_QUERY = (
    "ref=1&gr=1357&whence=22&fcountry=192"
    "&appGuid=games-web-host-b2c-mob&lng=uz&v=1.5"
)
REFRESH_PATH = "/UserAuth/RefreshToken"
HANDSHAKE = b'{"protocol":"json","version":1}\x1e'
FRAME_SEP = b"\x1e"
APP_HEADERS = {
    "User-Agent": "org.xbet.client1-user-agent/1xbet-prod-v260.4.0",
    "X-Language": "uz",
    "Content-Type": "application/json; charset=utf-8",
}

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SESSION_FILE = _PROJECT_ROOT / ".qwen" / "direct_session.json"
DEFAULT_SEED_FILE = _PROJECT_ROOT / ".qwen" / "refresh_token.txt"


# ----------------------------------------------------------------------
# Pure helpers (no network; unit-tested)
# ----------------------------------------------------------------------

def parse_frames(data: bytes) -> list[dict]:
    """Split SignalR wire bytes on 0x1E and JSON-parse each non-empty frame."""

    frames: list[dict] = []
    for chunk in data.split(FRAME_SEP):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            parsed = json.loads(chunk)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            frames.append(parsed)
    return frames


def build_invocation(target: str, arguments: list[Any], inv_id: int) -> dict:
    """Build a SignalR JSON v1 invocation frame exactly as the HAR shows it.

    Shape (verbatim from HAR): {"arguments":[...],"invocationId":"N",
    "target":"Bet","type":1} -- invocationId is a STRING.
    """

    return {
        "arguments": arguments,
        "invocationId": str(inv_id),
        "target": target,
        "type": 1,
    }


def _jwt_exp(token: str) -> float | None:
    """Return the `exp` claim of a JWT as a unix timestamp, or None."""

    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        exp = claims.get("exp")
        return float(exp) if exp is not None else None
    except (IndexError, ValueError, json.JSONDecodeError):
        return None


def account_id_from_token(token: str) -> int | None:
    """Extract the numeric account id from the JWT `sub` claim ("50/<id>")."""

    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        sub = str(claims.get("sub", ""))
        return int(sub.rsplit("/", 1)[-1])
    except (IndexError, ValueError, json.JSONDecodeError):
        return None


# ----------------------------------------------------------------------
# Client
# ----------------------------------------------------------------------

class DirectCrashClient:
    """Direct SignalR WS client with token rotation and host fallback."""

    def __init__(
        self,
        session_file: Path | str = DEFAULT_SESSION_FILE,
        seed_file: Path | str = DEFAULT_SEED_FILE,
    ) -> None:
        self.session_file = Path(session_file)
        self.seed_file = Path(seed_file)
        self.access_token: str | None = None
        self.refresh_token: str | None = None
        self._inv_id = 0
        self._handlers: dict[str, list[Callable[[dict], None]]] = {}
        self.ws: Any = None
        self.connected_host: str | None = None

    # ---------------- token management ----------------

    def load_tokens(self) -> None:
        """Load tokens from the session file, seeding from refresh_token.txt."""

        if self.session_file.exists():
            try:
                data = json.loads(self.session_file.read_text(encoding="utf-8"))
                self.access_token = data.get("access_token")
                self.refresh_token = data.get("refresh_token")
            except (json.JSONDecodeError, OSError):
                pass
        if not self.refresh_token and self.seed_file.exists():
            seeded = self.seed_file.read_text(encoding="utf-8").strip()
            if seeded:
                self.refresh_token = seeded

    def persist(self) -> None:
        """Write current tokens to the session file (atomic-ish rewrite)."""

        payload = {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "obtained_at": time.time(),
        }
        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        self.session_file.write_text(json.dumps(payload), encoding="utf-8")

    def _token_is_fresh(self, skew_seconds: float = 60.0) -> bool:
        if not self.access_token:
            return False
        exp = _jwt_exp(self.access_token)
        if exp is None:
            return False
        return exp > time.time() + skew_seconds

    def refresh(self, host: str) -> None:
        """POST /UserAuth/RefreshToken; rotate access + refresh tokens."""

        if not self.refresh_token:
            raise RuntimeError("No refresh token available to POST /UserAuth/RefreshToken")
        print(f"[auth] Refreshing token via {host}...", flush=True)
        body = json.dumps(
            {"RefreshToken": self.refresh_token, "Language": "uz_UZ"}
        ).encode("utf-8")
        request = urllib.request.Request(
            f"https://{host}{REFRESH_PATH}", data=body, headers=dict(APP_HEADERS)
        )
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))
        if not data.get("Success"):
            err = data.get("Error", "unknown")
            code = data.get("ErrorCode", "?")
            print(f"[auth] RefreshToken FAILED: {err} (code={code})", flush=True)
            raise RuntimeError(f"RefreshToken call failed: {data}")
        value = data["Value"]
        self.access_token = value["Token"]
        # Rotation: the server hands back a NEW long-lived refresh token.
        if value.get("RefreshToken"):
            self.refresh_token = value["RefreshToken"]
        self.persist()
        print("[auth] Token refreshed and persisted OK", flush=True)

    def ensure_token(self, host: str) -> None:
        if not self._token_is_fresh():
            self.refresh(host)

    # ---------------- dispatch ----------------

    def register(self, target: str, callback: Callable[[dict], None]) -> None:
        """Register a callback for a server push target (e.g. "OnStart")."""

        self._handlers.setdefault(target, []).append(callback)

    def _dispatch(self, message: dict) -> None:
        target = message.get("target")
        # Combine handlers for specific target and wildcard "*"
        handlers = list(self._handlers.get(target, [])) + list(self._handlers.get("*", []))
        for callback in handlers:
            callback(message)

    # ---------------- connection ----------------

    def ws_url(self, host: str) -> str:
        return f"wss://{host}{WS_PATH}?{WS_QUERY}&access_token={self.access_token}"

    async def _handshake(self, timeout: float = 30.0) -> None:
        print("[ws] Sending handshake...", flush=True)
        await self.ws.send(HANDSHAKE.decode("utf-8"))
        # Server answers the handshake with an empty JSON object frame.
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise asyncio.TimeoutError("SignalR handshake timed out")
            raw = await asyncio.wait_for(self.ws.recv(), timeout=remaining)
            frames = parse_frames(raw if isinstance(raw, bytes) else raw.encode("utf-8"))
            if frames and frames[0] == {}:
                print("[ws] Handshake complete", flush=True)
                return

    async def connect(self, host: str | None = None, connect_timeout: float = 30.0) -> None:
        """Connect with the host fallback chain; reconnect on close.

        Blocks until the connection drops, then tries the next host. Raises
        only when every host in the chain fails.
        """

        self.load_tokens()
        hosts = [host] if host else list(HOST_FALLBACK_CHAIN)
        last_error: Exception | None = None
        for candidate in hosts:
            print(f"[ws] Trying host: {candidate}", flush=True)
            try:
                print(f"[ws] Ensuring token fresh for {candidate}...", flush=True)
                self.ensure_token(candidate)
                print(f"[ws] Token OK. Connecting WS to {candidate}...", flush=True)
                ws = await asyncio.wait_for(
                    websockets.connect(self.ws_url(candidate), max_size=2**22),
                    timeout=connect_timeout
                )
                try:
                    self.ws = ws
                    self.connected_host = candidate
                    print(f"[ws] Connected to {candidate}", flush=True)
                    await self._handshake()
                    await self._recv_loop()
                finally:
                    await ws.close()
                return  # clean close: done
            except Exception as exc:  # noqa: BLE001 - try next host
                print(f"[ws] Host {candidate} failed: {exc}", flush=True)
                last_error = exc
                self.ws = None
        raise RuntimeError(f"All hosts failed: {last_error}") from last_error

    async def _recv_loop(self) -> None:
        msg_count = 0
        async for raw in self.ws:
            data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
            for message in parse_frames(data):
                msg_count += 1
                target = message.get("target", "(no target)")
                # Debug: show first 10 messages full content, then only key events
                if msg_count <= 10:
                    # Truncate for readability
                    summary = str(message)[:200]
                    print(f"[ws] msg#{msg_count}: {summary}", flush=True)
                elif target in ("OnStart", "OnCrash", "OnCashouts", "Balance"):
                    print(f"[ws] msg#{msg_count} target={target}", flush=True)
                self._dispatch(message)

    # ---------------- invocations ----------------

    async def call(self, target: str, arguments: list[Any]) -> None:
        """Send one invocation with the per-connection invocationId counter."""

        if self.ws is None:
            raise RuntimeError("Not connected")
        frame = build_invocation(target, arguments, self._inv_id)
        self._inv_id += 1
        # SignalR JSON protocol: each frame must end with 0x1E separator
        payload = json.dumps(frame, separators=(",", ":")) + "\x1e"
        print(f"[ws] SEND: {target} inv={self._inv_id-1}", flush=True)
        await self.ws.send(payload)

    async def account(self, account_id: int) -> None:
        await self.call("Account", [{"activity": 30, "account": account_id}])

    async def bet(self, stage: int, amount: float | int | str, x: float) -> None:
        await self.call(
            "Bet", [{"i": 0, "stage": stage, "bet": amount, "x": x}]
        )

    async def cashout(self, stage: int) -> None:
        # Arguments UNKNOWN (guessed shape, see protocol_facts.md).
        await self.call("CashOut", [{"i": 0, "stage": stage}])