"""Brief 015 (M121): voice signalling is validated before it is relayed or applied."""

from __future__ import annotations

import json

import pytest

from interactive_scrolling.voice.host import MAX_SIGNAL_BYTES, Bridge, validate_signal


def test_valid_signalling_messages_pass() -> None:
    assert validate_signal(json.dumps({"type": "offer", "sdp": "v=0"}))["type"] == "offer"
    assert validate_signal(json.dumps({"type": "ice", "candidate": {"candidate": "x"}}))
    assert validate_signal(json.dumps({"type": "bye"}))


@pytest.mark.parametrize(
    "msg",
    [
        {"type": "eval", "code": "alert(1)"},
        {"type": "offer"},
        {"type": "answer", "sdp": 5},
        {"type": "ice", "candidate": "not an object"},
        ["offer"],
    ],
)
def test_malformed_or_unknown_messages_are_refused(msg) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises((ValueError, TypeError)):
        validate_signal(json.dumps(msg))


def test_oversized_messages_are_refused_and_not_relayed() -> None:
    relayed: list[dict] = []
    bridge = Bridge(relayed.append)
    big = json.dumps({"type": "offer", "sdp": "x" * MAX_SIGNAL_BYTES})
    assert bridge.signal(big) is False and bridge.signal("{not json") is False
    assert bridge.signal(json.dumps({"type": "bye"})) is True
    assert relayed == [{"type": "bye"}]


def test_voice_link_needs_both_people_and_the_host_offers() -> None:
    from interactive_scrolling.voice.link import VoiceLink

    host, guest = VoiceLink(is_host=True), VoiceLink(is_host=False)
    assert host.should_join() is None  # nobody has turned voice on
    for msg in host.turn_on():
        guest.incoming(msg)
    assert host.should_join() is None and guest.should_join() is None  # the guest is still off
    for msg in guest.turn_on():
        host.incoming(msg)
    assert host.should_join() == "offer" and guest.should_join() == "answer"
    assert host.should_join() is None  # once
    for msg in guest.turn_off():
        assert host.incoming(msg) == {"kind": "off"}
    assert not host.active and not host.joined


def test_large_signalling_messages_travel_in_parts_and_are_validated() -> None:
    from interactive_scrolling.integrations.coop import protocol as p
    from interactive_scrolling.voice.link import MAX_PARTS, VoiceLink, VoiceLinkError, split

    sender, receiver = VoiceLink(is_host=True), VoiceLink(is_host=False)
    offer = {"type": "offer", "sdp": "v=0\r\n" + "a=candidate:1 1 udp 1 10.0.0.1 5000\r\n" * 90}
    parts = sender.outgoing(offer)
    assert len(parts) > 1
    for part in parts:  # every part fits a signed session message
        assert len(p.sign(b"k" * 32, {**part, "seq": 99, "ms": 1}).encode()) <= p.MAX_MESSAGE_BYTES
    results = [receiver.incoming(part) for part in reversed(parts)]
    assert results[-1] == {"kind": "signal", "msg": offer} and results[0] is None
    with pytest.raises(VoiceLinkError):
        split({"type": "offer", "sdp": "x" * 1200 * (MAX_PARTS + 1)}, 1)
    with pytest.raises(VoiceLinkError):  # a part claiming too many parts
        receiver.incoming({"type": "voice", "kind": "part", "vseq": 5, "i": 0, "n": 99, "data": ""})
    with pytest.raises(VoiceLinkError):  # reassembled, but not a valid signalling message
        receiver.incoming(
            {"type": "voice", "kind": "part", "vseq": 6, "i": 0, "n": 1, "data": '{"type":"eval"}'}
        )
    for k in range(10):  # incomplete messages are bounded
        receiver.incoming(
            {"type": "voice", "kind": "part", "vseq": 100 + k, "i": 0, "n": 2, "data": "x"}
        )
    assert len(receiver._parts) <= 4
