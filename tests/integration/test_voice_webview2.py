"""Brief 015 (M121): WebRTC voice in WebView2, end to end with synthetic audio.

Runs scripts/voice_probe_015.py: two voice pages on this computer, a generated tone as the
fake microphone (no real microphone is opened). Checks the safety properties, not quality.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(sys.platform != "win32", reason="WebView2 is Windows-only")
def test_voice_consent_encryption_mute_and_revocation(tmp_path) -> None:  # type: ignore[no-untyped-def]
    out = tmp_path / "probe.json"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "voice_probe_015.py"),
            "--seconds",
            "3",
            "--json",
            str(out),
        ],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if not out.exists():
        pytest.skip(f"WebView2 runtime not usable here: {result.stderr[-300:]}")
    report = json.loads(out.read_text(encoding="utf-8"))
    assert "error" not in report, report.get("error")
    steps, steady = report["steps"], report["steady"]
    # Joining never opens the microphone; without consent it is denied.
    assert steps["mic_without_consent"] == {"ok": False, "error": "NotAllowedError"}
    assert steps["after_join"]["A"]["micActive"] is False
    assert steps["connect_s"] is not None
    # WebRTC's own encryption is negotiated.
    assert steady["stats_B"]["dtlsState"] == "connected"
    assert steady["stats_B"]["srtpCipher"].startswith("SRTP_") or steady["stats_B"][
        "srtpCipher"
    ].startswith("AEAD_")
    assert steady["stats_B"]["codec"] == "audio/opus"
    assert steady["remote_level_median"] > 0.05 and steady["loss_total"] == 0
    # Mute, push-to-talk and revocation silence the friend; revocation ends capture.
    for key in ("mute_to_silence_s", "ptt_idle_silence_s", "revoke_to_silence_s"):
        assert steps[key] is not None and steps[key] < 2.0, key
    assert steps["revoke"]["state"] == "ended" and steps["after_revoke_A"]["micActive"] is False
    assert steps["re_enable_without_consent"]["ok"] is False
    assert steps["mic_selected"]["device_matches"] is True
    # Brief 015.2: a microphone that disappears stops capture and is reported.
    assert steps["after_device_removed_A"] == {"micActive": False, "micError": "device removed"}
    assert steps["device_removed_to_silence_s"] is not None
    assert steps["leave_to_friend_closed_s"] is not None
    # Only the microphone was ever asked for, and only granted while consent was on.
    assert {kind for kind, _ in report["permission_decisions"]} == {"Microphone"}
