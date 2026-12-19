"""SignalR WebSocket bridge for the 1xBet Crash game.

Committed design (do not redesign):

- Primary action path: monkey-patch the page's SignalR HubConnection
  ``invoke``/``send`` to discover bet/cash-out hub methods; DOM click stays
  as the fallback.
- Phase/multiplier data: wrap the hub's ``on()`` handlers so server events are
  queued into ``window.__crashEvents`` for Python to drain, instead of (or in
  addition to) DOM polling.

The JavaScript below is injected into the game iframe. It first tries to patch
``HubConnection.prototype`` (when the @microsoft/signalr bundle exposes it on
``window.signalR``), then scans the iframe's global objects for a live
connection instance (anything exposing ``invoke`` + ``on``) and patches that
instance. All captured data is capped so the page cannot grow unbounded.

The Python side of this module is deliberately pure: parsing, normalization and
invoke-log extraction are plain functions over JSON that can be unit-tested
without a browser. The Selenium glue (``WsBridge``) is thin.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any, Iterable

from .selectors import RealCrashGameSelectors

if TYPE_CHECKING:  # pragma: no cover - avoid circular import with session.py
    from .session import BrowserSession

LOGGER = logging.getLogger(__name__)

# Server -> client events worth queuing (report section 3).
TRACKED_EVENTS: tuple[str, ...] = (
    "OnRegistration",
    "OnStage",
    "OnBetting",
    "OnBets",
    "OnStart",
    "OnCashouts",
    "OnProfits",
    "OnCrash",
)

# OnRegistration fields kept verbatim (report section 3).
REGISTRATION_FIELDS: tuple[str, ...] = (
    "kx", "fs", "v", "p", "t", "d", "s", "bid", "won",
)

# Cap for the in-page capture arrays; mirrors the JS constant.
INVOKE_CAP = 200
EVENT_CAP = 500

# Name heuristics for discovering the bet / cash-out hub methods from the
# captured invoke log. Case-insensitive substring matching.
_BET_NAME_MARKERS = ("bet",)
_CASHOUT_NAME_MARKERS = ("cashout", "cash_out", "cash-out")
_BET_NAME_EXCLUDE = ("getbet", "betlist", "betslist", "onbet", "betupdate")
_CASHOUT_NAME_EXCLUDE = ("getcashout", "cashoutslist", "oncashout")


# ----------------------------------------------------------------------
# JavaScript injection script
# ----------------------------------------------------------------------

JS_INJECT_SCRIPT = r"""
(function () {
  var CAP_INVOKES = 200;
  var CAP_EVENTS = 500;
  var TRACKED = ['OnRegistration','OnStage','OnBetting','OnBets','OnStart',
                 'OnCashouts','OnProfits','OnCrash'];
  var w = window;
  if (!w.__crashInvokes) { w.__crashInvokes = []; }
  if (!w.__crashEvents) { w.__crashEvents = []; }
  if (w.__crashBridgeInstalled) { return 'already-installed'; }
  w.__crashBridgeInstalled = true;

  if (typeof w.__crashSeq !== 'number') { w.__crashSeq = 0; }
  function pushCap(arr, item, cap) {
    item.seq = w.__crashSeq++;
    arr.push(item);
    if (arr.length > cap) { arr.splice(0, arr.length - cap); }
  }

  function looksLikeConnection(obj) {
    return !!obj
      && (typeof obj === 'object' || typeof obj === 'function')
      && typeof obj.invoke === 'function'
      && typeof obj.on === 'function';
  }

  function patchConnection(conn) {
    if (!conn || conn.__crashPatched) { return false; }
    try {
      var origInvoke = conn.invoke;
      conn.invoke = function (method) {
        var args = Array.prototype.slice.call(arguments, 1);
        try {
          pushCap(w.__crashInvokes, {method: String(method), args: args}, CAP_INVOKES);
        } catch (e) { /* ignore serialization issues */ }
        return origInvoke.apply(conn, arguments);
      };
      if (typeof conn.send === 'function') {
        var origSend = conn.send;
        conn.send = function (method) {
          var args = Array.prototype.slice.call(arguments, 1);
          try {
            pushCap(w.__crashInvokes, {method: String(method), args: args}, CAP_INVOKES);
          } catch (e) { /* ignore */ }
          return origSend.apply(conn, arguments);
        };
      }
      var origOn = conn.on;
      conn.on = function (eventName, handlers) {
        try {
          if (TRACKED.indexOf(String(eventName)) !== -1 && typeof handlers === 'function') {
            var wrapped = function () {
              var payload = arguments[0];
              try {
                pushCap(w.__crashEvents, {event: String(eventName), payload: payload}, CAP_EVENTS);
              } catch (e) { /* ignore */ }
              return handlers.apply(this, arguments);
            };
            return origOn.call(conn, eventName, wrapped);
          }
        } catch (e) { /* ignore */ }
        return origOn.apply(conn, arguments);
      };
      conn.__crashPatched = true;
      w.__crashConnection = conn;
      return true;
    } catch (e) {
      return false;
    }
  }

  // Strategy 1: patch the prototype before the bundle creates connections.
  try {
    var sr = w.signalR;
    if (sr && sr.HubConnection && sr.HubConnection.prototype) {
      var proto = sr.HubConnection.prototype;
      if (!proto.__crashPatched) {
        var pInvoke = proto.invoke;
        proto.invoke = function (method) {
          var args = Array.prototype.slice.call(arguments, 1);
          try {
            pushCap(w.__crashInvokes, {method: String(method), args: args}, CAP_INVOKES);
          } catch (e) { /* ignore */ }
          return pInvoke.apply(this, arguments);
        };
        var pSend = proto.send;
        if (typeof pSend === 'function') {
          proto.send = function (method) {
            var args = Array.prototype.slice.call(arguments, 1);
            try {
              pushCap(w.__crashInvokes, {method: String(method), args: args}, CAP_INVOKES);
            } catch (e) { /* ignore */ }
            return pSend.apply(this, arguments);
          };
        }
        var pOn = proto.on;
        proto.on = function (eventName, handlers) {
          try {
            if (TRACKED.indexOf(String(eventName)) !== -1 && typeof handlers === 'function') {
              var self = this;
              var wrapped = function () {
                var payload = arguments[0];
                try {
                  pushCap(w.__crashEvents, {event: String(eventName), payload: payload}, CAP_EVENTS);
                } catch (e) { /* ignore */ }
                return handlers.apply(self, arguments);
              };
              return pOn.call(self, eventName, wrapped);
            }
          } catch (e) { /* ignore */ }
          return pOn.apply(this, arguments);
        };
        proto.__crashPatched = true;
      }
    }
  } catch (e) { /* signalr global not exposed; fall through to instance scan */ }

  // Strategy 2: find the live connection object by scanning globals.
  function scanForConnection() {
    var keys = [];
    try { keys = Object.getOwnPropertyNames(w); } catch (e) { return null; }
    for (var i = 0; i < keys.length; i++) {
      var key = keys[i];
      if (key.indexOf('__crash') === 0) { continue; }
      var value;
      try { value = w[key]; } catch (e) { continue; }
      if (looksLikeConnection(value)) { return value; }
    }
    // Some bundles keep the connection one level deep (e.g. window.app.connection).
    for (var j = 0; j < keys.length; j++) {
      var k2 = keys[j];
      if (k2.indexOf('__crash') === 0) { continue; }
      var v2;
      try { v2 = w[k2]; } catch (e) { continue; }
      if (v2 && (typeof v2 === 'object' || typeof v2 === 'function') && looksLikeConnection(v2.connection)) {
        return v2.connection;
      }
      if (v2 && (typeof v2 === 'object' || typeof v2 === 'function') && looksLikeConnection(v2.hubConnection)) {
        return v2.hubConnection;
      }
      if (v2 && (typeof v2 === 'object' || typeof v2 === 'function') && looksLikeConnection(v2._connection)) {
        return v2._connection;
      }
    }
    return null;
  }

  var conn = scanForConnection();
  if (conn) { patchConnection(conn); }

  // Keep retrying for late-created connections (SPA re-mounts, reconnects).
  var attempts = 0;
  var timer = setInterval(function () {
    attempts += 1;
    if (attempts > 120) { clearInterval(timer); return; }
    var candidate = scanForConnection();
    if (candidate && !candidate.__crashPatched) { patchConnection(candidate); }
  }, 500);

  return 'installed';
})()
"""


# ----------------------------------------------------------------------
# Pure parsing / normalization (no browser required)
# ----------------------------------------------------------------------


@dataclass(slots=True)
class NormalizedEvent:
    """One server event normalized for Python consumers."""

    event: str
    fields: dict[str, Any] = field(default_factory=dict)
    round_id: str | None = None


@dataclass(slots=True)
class RoundRecordWS:
    """Round summary built from OnRegistration + OnCrash payloads."""

    f: Decimal | None = None
    fs: Any = None
    kx: Any = None
    bu: Any = None
    bx: Any = None
    # Incremental (mult, amount) cash-out diffs streamed live via
    # OnCashouts/OnProfits during the round, in arrival order. Feeds
    # edge_audit.cashout_feature; the final bx alone is survivorship.
    cashout_diffs: list[tuple[Decimal, Decimal]] = field(default_factory=list)


# Candidate keys for the incremental cash-out row payload (`q`), which is not
# fully documented upstream (q[].u / q[].v / q[].k / q[].win). First present
# key wins; rows missing either side are skipped.
_CASHOUT_MULT_KEYS: tuple[str, ...] = ("m", "mult", "multiplier", "k")
_CASHOUT_AMOUNT_KEYS: tuple[str, ...] = ("a", "amount", "win", "w", "v")


def _extract_cashout_diffs(fields: dict[str, Any]) -> list[tuple[Decimal, Decimal]]:
    """Pull (mult, amount) pairs out of an OnCashouts/OnProfits payload.

    Tolerant by design: reads the incremental row list ``q`` and maps each row
    through the candidate key lists above. Unparseable rows are skipped.
    """

    rows = fields.get("q")
    if not isinstance(rows, Iterable) or isinstance(rows, (str, bytes)):
        return []
    diffs: list[tuple[Decimal, Decimal]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        mult = None
        amount = None
        for key in _CASHOUT_MULT_KEYS:
            if row.get(key) is not None:
                mult = row[key]
                break
        for key in _CASHOUT_AMOUNT_KEYS:
            if row.get(key) is not None:
                amount = row[key]
                break
        if mult is None or amount is None:
            continue
        try:
            diffs.append((Decimal(str(mult)), Decimal(str(amount))))
        except (InvalidOperation, ValueError, TypeError):
            continue
    return diffs


def _to_dict(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        return payload
    return {}


def parse_events(raw: Any) -> list[NormalizedEvent]:
    """
    Normalize raw ``window.__crashEvents`` entries.

    Accepts the JSON value returned by ``execute_script`` (a list of
    ``{event, payload}`` dicts, or a JSON string of the same) and produces
    ``NormalizedEvent`` dicts of ``{event, fields}`` with the round id ``l``
    extracted when present.
    """

    if raw is None:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return []
    if not isinstance(raw, Iterable):
        return []

    events: list[NormalizedEvent] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = item.get("event")
        if not isinstance(name, str) or not name:
            continue
        fields = _to_dict(item.get("payload"))
        round_id = None
        round_value = fields.get("l")
        if round_value is not None:
            round_id = str(round_value)
        events.append(NormalizedEvent(event=name, fields=fields, round_id=round_id))
    return events


def build_round_record(events: Iterable[NormalizedEvent]) -> RoundRecordWS:
    """
    Build a round record from normalized events.

    ``f`` comes from the latest ``OnCrash`` payload; ``fs``, ``kx``, ``v.bu``
    and ``v.bx`` come from the latest ``OnRegistration`` snapshot.
    ``cashout_diffs`` accumulates the incremental ``(mult, amount)`` pairs
    streamed by ``OnCashouts``/``OnProfits`` in arrival order.
    """

    record = RoundRecordWS()
    for event in events:
        if event.event in ("OnCashouts", "OnProfits"):
            record.cashout_diffs.extend(_extract_cashout_diffs(event.fields))
        elif event.event == "OnCrash":
            crash_value = event.fields.get("f")
            if crash_value is not None:
                try:
                    record.f = Decimal(str(crash_value))
                except (InvalidOperation, ValueError, TypeError):
                    pass
        elif event.event == "OnRegistration":
            fields = event.fields
            if "fs" in fields:
                record.fs = fields.get("fs")
            if "kx" in fields:
                record.kx = fields.get("kx")
            v = fields.get("v")
            if isinstance(v, dict):
                record.bu = v.get("bu")
                record.bx = v.get("bx")
    return record


def _arg_shape(args: Any) -> list[Any]:
    """Describe each argument's JSON type without exposing full values."""

    shape: list[Any] = []
    if not isinstance(args, Iterable):
        return shape
    for arg in args:
        if isinstance(arg, dict):
            shape.append({"type": "object", "keys": sorted(arg.keys())})
        elif isinstance(arg, list):
            shape.append({"type": "array", "len": len(arg)})
        elif isinstance(arg, bool):
            shape.append({"type": "boolean"})
        elif isinstance(arg, (int, float)):
            shape.append({"type": "number"})
        elif isinstance(arg, str):
            shape.append({"type": "string"})
        elif arg is None:
            shape.append({"type": "null"})
        else:
            shape.append({"type": "unknown"})
    return shape


def _is_bet_method(name: str) -> bool:
    lowered = name.lower()
    if any(marker in lowered for marker in _BET_NAME_EXCLUDE):
        return False
    return any(marker in lowered for marker in _BET_NAME_MARKERS)


def _is_cashout_method(name: str) -> bool:
    lowered = name.lower()
    if any(marker in lowered for marker in _CASHOUT_NAME_EXCLUDE):
        return False
    return any(marker in lowered for marker in _CASHOUT_NAME_MARKERS)


def extract_hub_methods(raw_invokes: Any) -> dict[str, Any]:
    """
    Extract ``(bet_method, cashout_method, arg_shapes)`` from the invoke log.

    ``raw_invokes`` is the JSON value of ``window.__crashInvokes`` (a list of
    ``{method, args}`` entries, or a JSON string of the same). The result is a
    dict with keys ``bet_method``, ``cashout_method`` (names or None) and
    ``arg_shapes`` mapping every discovered method name to the list of
    argument-shape descriptions seen for it.
    """

    if raw_invokes is None:
        raw_invokes = []
    if isinstance(raw_invokes, str):
        try:
            raw_invokes = json.loads(raw_invokes)
        except (ValueError, TypeError):
            raw_invokes = []
    if not isinstance(raw_invokes, Iterable):
        raw_invokes = []

    arg_shapes: dict[str, list[Any]] = {}
    bet_method: str | None = None
    cashout_method: str | None = None

    for item in raw_invokes:
        if not isinstance(item, dict):
            continue
        method = item.get("method")
        if not isinstance(method, str) or not method:
            continue
        args = item.get("args")
        shape = _arg_shape(args)
        bucket = arg_shapes.setdefault(method, [])
        if shape not in bucket:
            bucket.append(shape)

        if _is_cashout_method(method) and cashout_method is None:
            cashout_method = method
        if _is_bet_method(method) and bet_method is None:
            bet_method = method

    return {
        "bet_method": bet_method,
        "cashout_method": cashout_method,
        "arg_shapes": arg_shapes,
    }


# ----------------------------------------------------------------------
# Config persistence for capture mode
# ----------------------------------------------------------------------

_BET_METHOD_RE = re.compile(r"^BET_METHOD\s*=.*$", re.MULTILINE)
_CASHOUT_METHOD_RE = re.compile(r"^CASHOUT_METHOD\s*=.*$", re.MULTILINE)


def update_config_methods(
    config_path: Any,
    bet_method: str | None,
    cashout_method: str | None,
) -> bool:
    """
    Write discovered BET_METHOD / CASHOUT_METHOD into config.py.

    Replaces existing assignments when present, otherwise appends a new block.
    Returns True when the file was modified.
    """

    from pathlib import Path

    path = Path(config_path)
    text = path.read_text(encoding="utf-8")
    changed = False

    bet_line = f'BET_METHOD = "{bet_method}"' if bet_method else None
    cashout_line = f'CASHOUT_METHOD = "{cashout_method}"' if cashout_method else None

    if bet_line and _BET_METHOD_RE.search(text):
        new_text = _BET_METHOD_RE.sub(bet_line, text, count=1)
        changed = changed or new_text != text
        text = new_text
    if cashout_line and _CASHOUT_METHOD_RE.search(text):
        new_text = _CASHOUT_METHOD_RE.sub(cashout_line, text, count=1)
        changed = changed or new_text != text
        text = new_text

    additions: list[str] = []
    if bet_line and not _BET_METHOD_RE.search(text):
        additions.append(bet_line)
    if cashout_line and not _CASHOUT_METHOD_RE.search(text):
        additions.append(cashout_line)
    if additions:
        text = text.rstrip("\n") + "\n\n# --- Discovered SignalR hub methods (capture mode) ---\n" + "\n".join(additions) + "\n"
        changed = True

    if changed:
        path.write_text(text, encoding="utf-8")
    return changed


# ----------------------------------------------------------------------
# Thin Selenium glue
# ----------------------------------------------------------------------


class WsBridge:
    """Selenium glue around the injected SignalR capture script."""

    def __init__(
        self,
        browser: BrowserSession,
        selectors: RealCrashGameSelectors | None = None,
        *,
        auto_frame: bool = True,
    ) -> None:
        self.browser = browser
        self.selectors = selectors or RealCrashGameSelectors()
        self.auto_frame = auto_frame
        self._last_event_seq = -1

    # -- injection ------------------------------------------------------

    def install(self) -> str:
        """Inject the capture script into the current frame (or game iframe)."""

        driver = self.browser._require_driver()
        if self.auto_frame:
            try:
                self.browser.switch_to_frame(
                    self.selectors.iframe,
                    src_contains=self.selectors.iframe_src_contains or None,
                )
            except Exception:  # noqa: BLE001 - frame may not exist yet
                LOGGER.debug("Game iframe not found; injecting into current frame.")
        result = driver.execute_script(JS_INJECT_SCRIPT)
        if self.auto_frame:
            try:
                self.browser.switch_to_default_content()
            except Exception:  # noqa: BLE001
                pass
        LOGGER.info("SignalR bridge install result: %s", result)
        return str(result)

    # -- draining ---------------------------------------------------------

    def _read_array(self, global_name: str) -> list[Any]:
        driver = self.browser._require_driver()
        if self.auto_frame:
            try:
                self.browser.switch_to_frame(
                    self.selectors.iframe,
                    src_contains=self.selectors.iframe_src_contains or None,
                )
            except Exception:  # noqa: BLE001
                pass
        try:
            raw = driver.execute_script("return window.%s || [];" % global_name)
        finally:
            if self.auto_frame:
                try:
                    self.browser.switch_to_default_content()
                except Exception:  # noqa: BLE001
                    pass
        if not isinstance(raw, list):
            return []
        return raw

    def drain_events(self) -> list[NormalizedEvent]:
        """Return new server events since the last drain call.

        Entries carry a monotonic ``seq`` assigned by the injection script, so
        draining stays correct even when the in-page array is capped and old
        entries are spliced away.
        """

        raw = self._read_array("__crashEvents")
        fresh = [
            item
            for item in raw
            if isinstance(item, dict)
            and isinstance(item.get("seq"), (int, float))
            and item["seq"] > self._last_event_seq
        ]
        if fresh:
            self._last_event_seq = max(item["seq"] for item in fresh)
        return parse_events(fresh)

    def read_invokes(self) -> list[Any]:
        """Return all captured invoke entries (full log, not incremental)."""

        return self._read_array("__crashInvokes")

    def extract_methods(self) -> dict[str, Any]:
        """Run invoke-log extraction over the captured invocations."""

        return extract_hub_methods(self.read_invokes())

    # -- hub actions -------------------------------------------------------

    def call_hub(self, method: str, *args: Any) -> dict[str, Any] | None:
        """
        Execute ``conn.invoke(method, *args)`` in the game frame.

        Returns the response dict ``{"ok": bool, "result"|"error": ...}``, or
        None when the script itself could not run (e.g. no driver).
        """

        driver = self.browser._require_driver()
        if self.auto_frame:
            self.browser.switch_to_frame(
                self.selectors.iframe,
                src_contains=self.selectors.iframe_src_contains or None,
            )
        script = """
        var conn = window.__crashConnection || null;
        if (!conn) {
          var keys = Object.getOwnPropertyNames(window);
          for (var i = 0; i < keys.length; i++) {
            var v;
            try { v = window[keys[i]]; } catch (e) { continue; }
            if (v && typeof v.invoke === 'function' && typeof v.on === 'function') { conn = v; break; }
          }
        }
        if (!conn) { return {ok: false, error: 'no connection found'}; }
        try {
          var result = conn.invoke.apply(conn, arguments[0]);
          return {ok: true, result: result === undefined ? null : result};
        } catch (e) {
          return {ok: false, error: String(e)};
        }
        """
        try:
            response = driver.execute_script(script, [method, *args])
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Hub invoke %s raised: %s", method, exc)
            return None
        finally:
            if self.auto_frame:
                try:
                    self.browser.switch_to_default_content()
                except Exception:  # noqa: BLE001
                    pass
        if not isinstance(response, dict):
            return {"ok": False, "error": f"unexpected response: {response!r}"}
        if not response.get("ok"):
            LOGGER.warning("Hub invoke %s failed: %s", method, response.get("error"))
        return response


def wait_for_capture(
    bridge: WsBridge,
    *,
    timeout_seconds: float = 120.0,
    poll_seconds: float = 1.0,
) -> dict[str, Any]:
    """
    Capture mode: wait until the invoke log contains a bet AND a cash-out
    method, then extract them.

    The human performs one manual minimum bet and one manual cash-out through
    the existing DOM controls; this function only reads the captured log.
    """

    deadline = time.monotonic() + timeout_seconds
    last: dict[str, Any] = {"bet_method": None, "cashout_method": None, "arg_shapes": {}}
    while time.monotonic() < deadline:
        last = bridge.extract_methods()
        if last.get("bet_method") and last.get("cashout_method"):
            return last
        time.sleep(poll_seconds)
    return last