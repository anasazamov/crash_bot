"""Network-free tests for the direct SignalR WS client helpers."""

from __future__ import annotations

import json

from multiplier_demo.automation.direct_client import (
    DirectCrashClient,
    build_invocation,
    parse_frames,
)


def test_parse_frames_splits_on_0x1e_and_parses() -> None:
    wire = (
        b'{"type":1,"target":"OnStart","arguments":[{"l":57593890}]}\x1e'
        b'{}\x1e'
        b'{"type":1,"target":"OnCrash","arguments":[{"l":57593890,"f":8.04}]}\x1e'
    )
    frames = parse_frames(wire)
    assert len(frames) == 3
    assert frames[0]["target"] == "OnStart"
    assert frames[0]["arguments"][0]["l"] == 57593890
    assert frames[1] == {}
    assert frames[2]["arguments"][0]["f"] == 8.04


def test_parse_frames_ignores_empty_and_invalid_chunks() -> None:
    wire = b'\x1e{"a":1}\x1e\x1enot json\x1e'
    assert parse_frames(wire) == [{"a": 1}]


def test_build_invocation_matches_har_shape_exactly() -> None:
    # Verbatim from HAR: {"arguments":[{"i":0,"stage":57594742,"bet":3000,"x":2}],
    # "invocationId":"1","target":"Bet","type":1}
    frame = build_invocation(
        "Bet", [{"i": 0, "stage": 57594742, "bet": 3000, "x": 2}], 1
    )
    assert frame == {
        "arguments": [{"i": 0, "stage": 57594742, "bet": 3000, "x": 2}],
        "invocationId": "1",
        "target": "Bet",
        "type": 1,
    }
    # invocationId must serialize as a string, keys in HAR order is not
    # required but the round-trip through JSON must preserve the shape.
    assert json.loads(json.dumps(frame))["invocationId"] == "1"


def test_token_persistence_round_trip(tmp_path) -> None:
    seed_file = tmp_path / "refresh_token.txt"
    session_file = tmp_path / "direct_session.json"
    seed_file.write_text("LONG_LIVED_REFRESH_TOKEN", encoding="utf-8")

    client = DirectCrashClient(session_file=session_file, seed_file=seed_file)
    client.load_tokens()
    assert client.refresh_token == "LONG_LIVED_REFRESH_TOKEN"
    assert client.access_token is None

    client.access_token = "ACCESS"
    client.persist()
    assert session_file.exists()

    reloaded = DirectCrashClient(session_file=session_file, seed_file=seed_file)
    reloaded.load_tokens()
    assert reloaded.refresh_token == "LONG_LIVED_REFRESH_TOKEN"
    assert reloaded.access_token == "ACCESS"