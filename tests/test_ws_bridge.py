"""Pure-function tests for the SignalR ws_bridge (no browser required)."""

from __future__ import annotations

import json
from decimal import Decimal

from multiplier_demo.automation.ws_bridge import (
    JS_INJECT_SCRIPT,
    build_round_record,
    extract_hub_methods,
    parse_events,
    update_config_methods,
)


# ----------------------------------------------------------------------
# Event parsing / normalization
# ----------------------------------------------------------------------


def test_parse_events_normalizes_crash_payload() -> None:
    raw = [{"event": "OnCrash", "payload": {"l": 11725578, "f": 1.24, "ts": 99}}]
    events = parse_events(raw)
    assert len(events) == 1
    assert events[0].event == "OnCrash"
    assert events[0].fields["f"] == 1.24
    assert events[0].round_id == "11725578"


def test_parse_events_accepts_json_string_payload() -> None:
    raw = json.dumps([{"event": "OnBetting", "payload": {"l": 5, "a": 5998, "w": 2000}}])
    events = parse_events(raw)
    assert len(events) == 1
    assert events[0].event == "OnBetting"
    assert events[0].fields["a"] == 5998


def test_parse_events_ignores_garbage() -> None:
    assert parse_events(None) == []
    assert parse_events("not json") == []
    assert parse_events([{"nope": 1}, {"event": ""}, "string-item"]) == []


def test_parse_events_keeps_full_registration_field_set() -> None:
    payload = {
        "kx": 1.99,
        "fs": "seedhash",
        "v": {"bu": 10, "bx": 20},
        "p": 1,
        "t": 2,
        "d": 3,
        "s": 3,
        "bid": 4,
        "won": 5,
    }
    events = parse_events([{"event": "OnRegistration", "payload": payload}])
    assert len(events) == 1
    fields = events[0].fields
    for key in ("kx", "fs", "v", "p", "t", "d", "s", "bid", "won"):
        assert key in fields


# ----------------------------------------------------------------------
# Round record building
# ----------------------------------------------------------------------


def test_build_round_record_from_registration_and_crash() -> None:
    raw = [
        {
            "event": "OnRegistration",
            "payload": {
                "kx": 1.99,
                "fs": "seedhash",
                "v": {"bu": 10, "bx": 20},
                "s": 3,
            },
        },
        {"event": "OnCrash", "payload": {"l": 9, "f": 2.5}},
    ]
    record = build_round_record(parse_events(raw))
    assert record.f == Decimal("2.5")
    assert record.fs == "seedhash"
    assert record.kx == 1.99
    assert record.bu == 10
    assert record.bx == 20


def test_build_round_record_empty_events() -> None:
    record = build_round_record([])
    assert record.f is None
    assert record.fs is None
    assert record.kx is None
    assert record.bu is None
    assert record.bx is None
    assert record.cashout_diffs == []


def test_build_round_record_carries_incremental_cashout_diffs() -> None:
    raw = [
        {"event": "OnCashouts", "payload": {"l": 9, "q": [{"m": 1.3, "a": 4.0}]}},
        {"event": "OnProfits", "payload": {"l": 9, "q": [{"mult": 1.8, "amount": 6.5}]}},
        {"event": "OnCrash", "payload": {"l": 9, "f": 2.5}},
    ]
    record = build_round_record(parse_events(raw))
    assert record.f == Decimal("2.5")
    assert record.cashout_diffs == [
        (Decimal("1.3"), Decimal("4.0")),
        (Decimal("1.8"), Decimal("6.5")),
    ]


# ----------------------------------------------------------------------
# Invoke-log extraction
# ----------------------------------------------------------------------


def test_extract_hub_methods_finds_bet_and_cashout() -> None:
    raw = [
        {"method": "Guest", "args": [{"activity": 30, "currency": 87}]},
        {"method": "PlaceBet", "args": [1.0, 87]},
        {"method": "CashOut", "args": [123456]},
        {"method": "GetBets", "args": []},
    ]
    result = extract_hub_methods(raw)
    assert result["bet_method"] == "PlaceBet"
    assert result["cashout_method"] == "CashOut"
    assert result["arg_shapes"]["PlaceBet"] == [[{"type": "number"}, {"type": "number"}]]
    # GetBets is excluded from bet detection but still recorded in arg_shapes.
    assert result["arg_shapes"]["GetBets"] == [[]]


def test_extract_arg_shape_records_object_keys() -> None:
    raw = [{"method": "PlaceBet", "args": [{"amount": 1, "currency": 87}]}]
    result = extract_hub_methods(raw)
    assert result["arg_shapes"]["PlaceBet"] == [
        [{"type": "object", "keys": ["amount", "currency"]}]
    ]


def test_extract_hub_methods_handles_json_string_and_garbage() -> None:
    assert extract_hub_methods(None)["bet_method"] is None
    assert extract_hub_methods("not json")["cashout_method"] is None
    result = extract_hub_methods(json.dumps([{"method": "makeBet", "args": ["x"]}]))
    assert result["bet_method"] == "makeBet"


def test_extract_hub_methods_no_match() -> None:
    raw = [{"method": "Guest", "args": []}]
    result = extract_hub_methods(raw)
    assert result["bet_method"] is None
    assert result["cashout_method"] is None


# ----------------------------------------------------------------------
# Config persistence
# ----------------------------------------------------------------------


def test_update_config_methods_replaces_existing(tmp_path) -> None:
    cfg = tmp_path / "config.py"
    cfg.write_text('BET_METHOD = "Old"\nCASHOUT_METHOD = "OldCo"\n', encoding="utf-8")
    changed = update_config_methods(cfg, "NewBet", "NewCash")
    assert changed
    text = cfg.read_text(encoding="utf-8")
    assert 'BET_METHOD = "NewBet"' in text
    assert 'CASHOUT_METHOD = "NewCash"' in text
    assert "Old" not in text


def test_update_config_methods_appends_when_missing(tmp_path) -> None:
    cfg = tmp_path / "config.py"
    cfg.write_text("X = 1\n", encoding="utf-8")
    changed = update_config_methods(cfg, "HubBet", None)
    assert changed
    text = cfg.read_text(encoding="utf-8")
    assert 'BET_METHOD = "HubBet"' in text
    assert "CASHOUT_METHOD" not in text


def test_update_config_methods_noop_when_nothing_to_write(tmp_path) -> None:
    cfg = tmp_path / "config.py"
    cfg.write_text("X = 1\n", encoding="utf-8")
    assert update_config_methods(cfg, None, None) is False


# ----------------------------------------------------------------------
# Injection script sanity + config constants
# ----------------------------------------------------------------------


def test_inject_script_contains_capture_hooks() -> None:
    assert "__crashInvokes" in JS_INJECT_SCRIPT
    assert "__crashEvents" in JS_INJECT_SCRIPT
    assert "OnRegistration" in JS_INJECT_SCRIPT
    assert "OnCrash" in JS_INJECT_SCRIPT
    assert "invoke" in JS_INJECT_SCRIPT
    assert "HubConnection" in JS_INJECT_SCRIPT


def test_config_has_placeholder_method_constants() -> None:
    from multiplier_demo import config

    assert isinstance(config.BET_METHOD, str) and config.BET_METHOD
    assert isinstance(config.CASHOUT_METHOD, str) and config.CASHOUT_METHOD