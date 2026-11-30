"""Brief 015 (M121): Doomscroll Together voice end to end on one computer.

Host and Guest sessions (TLS 1.3 over loopback), each with its own VoiceController and voice
process (WebView2). The microphones are Chromium fake devices playing a generated tone: no real
microphone is opened. Verifies the lifecycle and that audio crosses, not conversation quality.
"""

from __future__ import annotations

import sys
import wave

import numpy as np
import pytest

from interactive_scrolling.ui.voice_controller import VoiceController
from interactive_scrolling.ui.webview2_player import available
from interactive_scrolling.voice.process import TEST_FAKE_AUDIO_ENV
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or not available(), reason="needs the WebView2 runtime"
)


def _tone(path) -> None:  # type: ignore[no-untyped-def]
    rate = 48000
    samples = (0.3 * np.sin(2 * np.pi * 440 * np.arange(rate * 5) / rate) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())


def test_two_people_talk_over_the_session(pair, qtbot, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    tone = tmp_path / "tone.wav"
    _tone(tone)
    monkeypatch.setenv(TEST_FAKE_AUDIO_ENV, str(tone))
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    join(host, guest, code, guest_dispatcher)
    vh, vg = VoiceController(), VoiceController()
    host.on_voice, guest.on_voice = vh.on_session_message, vg.on_session_message
    try:
        assert vh.set_voice(True) is not None  # not attached to a session yet
        vh.sync_session("host", True, "Player 2", host.send_voice)
        vg.sync_session("guest", True, "Host", guest.send_voice)
        assert vh.set_mic(True) == "Turn voice on first."
        assert vh.set_voice(True) is None
        qtbot.wait(1500)
        assert vh.status.get("connection") in (None, "none", "new")  # alone: no call yet
        assert vg.set_voice(True) is None
        qtbot.waitUntil(
            lambda: (
                vh.status.get("connection") == "connected"
                and vg.status.get("connection") == "connected"
            ),
            timeout=30_000,
        )
        # Connected, but nobody's microphone is on.
        assert not vh.status.get("micActive") and not vg.status.get("micActive")
        assert vh.set_mic(True) is None  # the Host speaks
        qtbot.waitUntil(
            lambda: (vg.status.get("levels") or {}).get("remote", 0) > 0.01, timeout=15_000
        )
        # The Host's own report arrives every 250 ms: the Guest may hear it first.
        qtbot.waitUntil(lambda: vh.status.get("micActive") is True, timeout=5000)
        # The input meter shows a level (after its first 50 ms tick; the Host's microphone
        # uses noise suppression, which damps the steady test tone, so only "above zero").
        qtbot.waitUntil(lambda: (vh.status.get("levels") or {}).get("local", 0) > 0, timeout=5000)
        # Brief 015.2: push-to-talk - silence until the button is held.
        vh.push_to_talk(True)
        qtbot.waitUntil(
            lambda: (vg.status.get("levels") or {}).get("remote", 1) < 0.005, timeout=10_000
        )
        vh.talk(True)
        qtbot.waitUntil(
            lambda: (vg.status.get("levels") or {}).get("remote", 0) > 0.01, timeout=10_000
        )
        vh.talk(False)
        qtbot.waitUntil(
            lambda: (vg.status.get("levels") or {}).get("remote", 1) < 0.005, timeout=10_000
        )
        vh.push_to_talk(False)
        qtbot.waitUntil(
            lambda: (vg.status.get("levels") or {}).get("remote", 0) > 0.01, timeout=10_000
        )
        # The Guest turns voice off: the Host's microphone stops.
        vg.set_voice(False)
        qtbot.waitUntil(lambda: not vh.status.get("micActive"), timeout=10_000)
        assert vh.mic_on is False and "turned voice off" in vh.message
        # The session ends: voice ends completely on the Host.
        vh.sync_session("off", False, None, None)
        assert not vh.attached and vh.process is None and not vh.voice_on
    finally:
        vh.shutdown()
        vg.shutdown()
    assert wait_until(lambda: True)
