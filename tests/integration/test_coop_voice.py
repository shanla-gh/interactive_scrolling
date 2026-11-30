"""Brief 015 (M121): voice messages inside the encrypted Doomscroll Together session."""

from __future__ import annotations

import pytest

from interactive_scrolling.voice.link import VoiceLink
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture


def test_voice_waits_for_approval_and_crosses_the_session_both_ways(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    at_host, at_guest = [], []
    host.on_voice, guest.on_voice = at_host.append, at_guest.append
    join(host, guest, code, guest_dispatcher, approve=False)
    assert guest.send_voice({"type": "voice", "kind": "ready"}) is False
    assert host.send_voice({"type": "voice", "kind": "ready"}) is False
    host.approve()
    assert wait_until(lambda: guest.approved)
    link_h, link_g = VoiceLink(is_host=True), VoiceLink(is_host=False)
    offer = {"type": "offer", "sdp": "v=0\r\n" + "a=x\r\n" * 700}
    for part in link_h.outgoing(offer):
        assert host.send_voice(part)
    assert wait_until(lambda: len(at_guest) == len(link_h.outgoing(offer)))
    got = [link_g.incoming(m) for m in at_guest]
    assert got[-1] == {"kind": "signal", "msg": offer}
    assert guest.send_voice({"type": "voice", "kind": "ready"})
    assert wait_until(
        lambda: (
            at_host
            == [
                {"type": "voice", "kind": "ready", "seq": at_host[0]["seq"], "ms": at_host[0]["ms"]}
            ]
            if at_host
            else False
        )
    )


def test_malformed_and_flooding_voice_messages_are_refused(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    at_host = []
    host.on_voice = at_host.append
    join(host, guest, code, guest_dispatcher)
    guest.send_voice({"type": "voice", "kind": "dance"})
    guest.send_voice({"type": "voice", "kind": "part", "vseq": 1, "i": 3, "n": 2, "data": "x"})
    for _ in range(60):
        guest.send_voice({"type": "voice", "kind": "ready"})
    wait_until(lambda: len(at_host) >= 40, timeout_s=3)
    assert all(m["kind"] == "ready" for m in at_host)
    assert len(at_host) <= 40  # the per-second cap


@pytest.mark.parametrize("unused", [None])
def test_voice_link_ignores_the_session_sequence_field(unused) -> None:
    link = VoiceLink(is_host=False)
    part = VoiceLink(is_host=True).outgoing({"type": "bye"})[0]
    # The session adds its own seq / ms / mac; the part keeps its own vseq.
    assert link.incoming({**part, "seq": 77, "ms": 5}) == {"kind": "signal", "msg": {"type": "bye"}}
