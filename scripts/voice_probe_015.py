# ruff: noqa: E501 - report lines
"""Brief 015 (M121): measure WebRTC voice inside WebView2 with synthetic audio.

Two voice pages (peer A and peer B) run in WebView2 on this computer. Chromium's fake media
device (``--use-fake-device-for-media-stream``) replaces the microphone with a generated beep,
so **no real microphone is opened and nothing of a person is captured**. Signalling is
relayed in-process (in the product: over the encrypted session). Measured:

* connection set-up time, the negotiated encryption (DTLS / SRTP) and codec;
* that joining does not open the microphone (permission gate denies without consent);
* time from enabling the microphone to audio at the friend;
* mute, push-to-talk, friend mute, volume; consent revocation (track ended, audio stops);
* round-trip time, jitter, loss, jitter-buffer delay; CPU and memory of the WebView2 processes.

This is a single-computer loopback measurement: it says nothing about conversational quality,
echo cancellation with real speakers, or internet paths. Not a physical validation.

Usage:
    python scripts/voice_probe_015.py --json reports/b15/voice_probe.json
"""

from __future__ import annotations

import argparse
import contextlib
import ipaddress
import json
import os
import statistics
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--json", type=Path)
    parser.add_argument("--seconds", type=float, default=15.0, help="steady-state measurement")
    parser.add_argument("--show", action="store_true", help="show the two windows")
    args = parser.parse_args()
    # Synthetic audio only; autoplay without a page gesture (the app's own switch is the gesture).
    # A continuous 440 Hz tone as the fake microphone (Chromium's default fake device only
    # beeps once a second, which would make "silence after mute" meaningless).
    import tempfile
    import wave

    import numpy as np

    tone = Path(tempfile.mkdtemp(prefix="voice_probe_")) / "tone.wav"
    rate = 48000
    samples = (0.3 * np.sin(2 * np.pi * 440 * np.arange(rate * 5) / rate) * 32767).astype("<i2")
    with wave.open(str(tone), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
        "--use-fake-device-for-media-stream "
        f'--use-file-for-fake-audio-capture="{tone}" '
        "--autoplay-policy=no-user-gesture-required "
        "--disable-features=WebRtcHideLocalIpsWithMdns"  # as the voice process
    )
    import psutil
    import webview

    from interactive_scrolling.voice import host

    consent = threading.Event()
    host.install_permission_gate(consent.is_set)
    pages = host.PageServer()
    windows: dict[str, object] = {}
    relay_log: list[str] = []

    def relay_to(target: str):  # type: ignore[no-untyped-def]
        def relay(msg: dict) -> None:
            relay_log.append(msg["type"])
            if msg["type"] == "ice":
                fields = str(msg["candidate"].get("candidate", "")).split()
                address = fields[4] if len(fields) > 4 else ""
                kind = fields[7] if len(fields) > 7 else "?"
                try:  # the address itself is not kept (private network information)
                    private = ipaddress.ip_address(address).is_private
                    shown = "private address" if private else "public address"
                except ValueError:
                    shown = "mDNS name" if address.endswith(".local") else "other"
                report.setdefault("candidates", []).append(f"{kind}: {shown}")
            text = json.dumps(msg)
            threading.Thread(
                target=lambda: windows[target].evaluate_js(f"voice.signal({text})"), daemon=True
            ).start()

        return relay

    geometry = {"x": -3000, "y": -3000} if not args.show else {}
    windows["A"] = webview.create_window(
        "Voice A", pages.url, js_api=host.Bridge(relay_to("B")), width=320, height=200, **geometry
    )
    windows["B"] = webview.create_window(
        "Voice B", pages.url, js_api=host.Bridge(relay_to("A")), width=320, height=200, **geometry
    )
    report: dict = {"steps": {}, "notes": []}

    def js(name: str, code: str):  # type: ignore[no-untyped-def]
        return windows[name].evaluate_js(code)

    def wait(cond, timeout: float = 10.0, step: float = 0.02):  # type: ignore[no-untyped-def]
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            value = cond()
            if value:
                return time.perf_counter() - t0
            time.sleep(step)
        return None

    def status(name: str) -> dict:
        return js(name, "voice.status()") or {}

    counter = [0]

    def call(name: str, fn: str, *fn_args, timeout: float = 10.0):  # type: ignore[no-untyped-def]
        counter[0] += 1
        cid = f"c{counter[0]}"
        js(
            name,
            f"voice.call({json.dumps(cid)}, {json.dumps(fn)}{''.join(', ' + json.dumps(a) for a in fn_args)})",
        )
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            r = js(name, f"voice.result({json.dumps(cid)})")
            if r and not r.get("pending"):
                return r.get("value", r)
            time.sleep(0.01)
        return {"timeout": True}

    def run() -> None:
        try:
            ok = wait(
                lambda: (
                    js("A", "window.voice && voice.ready")
                    and js("B", "window.voice && voice.ready")
                ),
                20,
            )
            report["steps"]["pages_ready_s"] = ok
            # 1. Without consent the microphone is denied, and joining opens nothing.
            denied = call("A", "enableMic")
            report["steps"]["mic_without_consent"] = denied
            call("B", "join", "answer")
            call("A", "join", "offer")
            report["steps"]["connect_s"] = wait(
                lambda: (
                    status("A").get("connection") == "connected"
                    and status("B").get("connection") == "connected"
                ),
                15,
            )
            report["steps"]["after_join"] = {"A": status("A"), "B": status("B")}
            report["steps"]["signalling_messages"] = {t: relay_log.count(t) for t in set(relay_log)}
            # 2. Explicit activation: consent switch on, then the microphone.
            consent.set()
            t0 = time.perf_counter()
            enabled = call("A", "enableMic", "", False)  # tone sent unprocessed (see the page)
            report["steps"]["mic_enable"] = enabled
            heard = wait(lambda: (status("B").get("levels") or {}).get("remote", 0) > 0.01, 10)
            # From the switch (permission, capture start, first packets) to sound at the friend.
            report["steps"]["switch_to_remote_audio_s"] = (
                round(time.perf_counter() - t0, 3) if heard is not None else None
            )
            report["steps"]["mic_enable_B"] = call("B", "enableMic")  # default: voice processing on
            report["devices"] = call("A", "devices")  # labels are visible after the grant
            wait(lambda: (status("A").get("levels") or {}).get("remote", 0) > 0.01, 10)
            # 3. Steady state: stats, levels, CPU.
            procs = [p for p in psutil.Process().children(recursive=True)]
            for p in procs:
                with contextlib.suppress(psutil.Error):
                    p.cpu_percent(None)
            psutil.Process().cpu_percent(None)
            levels, rtts, jit, speaking = [], [], [], 0
            t_end = time.perf_counter() + args.seconds
            first = call("B", "stats") or {}
            while time.perf_counter() < t_end:
                st = status("B")
                levels.append((st.get("levels") or {}).get("remote", 0))
                speaking += bool((st.get("speaking") or {}).get("remote"))
                s = call("B", "stats") or {}
                if s.get("rtt") is not None:
                    rtts.append(s["rtt"])
                if s.get("jitter") is not None:
                    jit.append(s["jitter"])
                time.sleep(0.25)
            last = call("B", "stats") or {}
            cpu = sum(
                p.cpu_percent(None) for p in procs if p.is_running()
            ) + psutil.Process().cpu_percent(None)
            mem = (
                sum(p.memory_info().rss for p in procs if p.is_running())
                + psutil.Process().memory_info().rss
            )
            recv = (last.get("packetsReceived") or 0) - (first.get("packetsReceived") or 0)
            jb = None
            if (
                last.get("jitterBufferEmittedCount")
                and first.get("jitterBufferEmittedCount") is not None
            ):
                d_delay = last["jitterBufferDelay"] - first["jitterBufferDelay"]
                d_count = last["jitterBufferEmittedCount"] - first["jitterBufferEmittedCount"]
                jb = round(d_delay / d_count * 1000, 1) if d_count else None
            report["steady"] = {
                "seconds": args.seconds,
                "stats_B": last,
                "packets_per_s": round(recv / args.seconds, 1),
                "kbit_per_s_incl_rtp_headers": round(
                    (
                        (last.get("bytesReceived") or 0)
                        + (last.get("headerBytesReceived") or 0)
                        - (first.get("bytesReceived") or 0)
                        - (first.get("headerBytesReceived") or 0)
                    )
                    * 8
                    / 1000
                    / args.seconds,
                    1,
                ),
                "loss_total": last.get("packetsLost"),
                "rtt_ms_median": round(statistics.median(rtts) * 1000, 2) if rtts else None,
                "jitter_ms_median": round(statistics.median(jit) * 1000, 2) if jit else None,
                "jitter_buffer_ms": jb,
                "remote_level_median": round(statistics.median(levels), 4) if levels else None,
                "speaking_share": round(speaking / max(1, len(levels)), 2),
                "cpu_percent_one_core_all_webview_processes": round(cpu, 1),
                "cpu_percent_of_machine": round(cpu / psutil.cpu_count(), 2),
                "rss_mb_all": round(mem / 2**20),
                "webview_processes": len(procs),
            }
            # 4. Mute: the friend hears silence.
            js("A", "voice.mute(true)")
            report["steps"]["mute_to_silence_s"] = wait(
                lambda: (status("B").get("levels") or {}).get("remote", 1) < 0.005, 5
            )
            js("A", "voice.mute(false)")
            report["steps"]["unmute_to_audio_s"] = wait(
                lambda: (status("B").get("levels") or {}).get("remote", 0) > 0.01, 5
            )
            # 5. Push-to-talk.
            js("A", "voice.pushToTalk(true)")
            report["steps"]["ptt_idle_silence_s"] = wait(
                lambda: (status("B").get("levels") or {}).get("remote", 1) < 0.005, 5
            )
            js("A", "voice.talk(true)")
            report["steps"]["ptt_talk_audio_s"] = wait(
                lambda: (status("B").get("levels") or {}).get("remote", 0) > 0.01, 5
            )
            js("A", "voice.talk(false)")
            js("A", "voice.pushToTalk(false)")
            # 6. Friend mute and volume (local playback only).
            report["steps"]["friend_mute"] = (
                js("B", "voice.muteFriend(true)") is True and status("B").get("remoteMuted") is True
            )
            js("B", "voice.muteFriend(false)")
            report["steps"]["volume_set"] = js("B", "voice.volume(0.4)")
            report["steps"]["speaker_default"] = call("B", "speaker", "")
            # Device selection: a specific microphone and a specific speaker.
            inputs = [
                d
                for d in report["devices"] or []
                if d["kind"] == "audioinput" and d["id"] != "default"
            ]
            outputs = [
                d
                for d in report["devices"] or []
                if d["kind"] == "audiooutput" and d["id"] != "default"
            ]
            if inputs and outputs:
                call("A", "revoke")
                picked = call("A", "enableMic", inputs[0]["id"], False)
                report["steps"]["mic_selected"] = {
                    "requested": inputs[0]["label"],
                    "result_ok": picked.get("ok"),
                    "device_matches": (picked.get("settings") or {}).get("deviceId")
                    == inputs[0]["id"],
                }
                report["steps"]["mic_switch_to_audio_s"] = wait(
                    lambda: (status("B").get("levels") or {}).get("remote", 0) > 0.01, 5
                )
                report["steps"]["speaker_selected"] = {
                    "requested": outputs[0]["label"],
                    **call("B", "speaker", outputs[0]["id"]),
                }
            # 6b. Brief 015.2: the microphone disappears mid-call (the track's "ended" event, as
            # when a USB microphone is unplugged): capture stops, the app is told, the friend
            # hears silence.
            js("A", "V.track && V.track.dispatchEvent(new Event('ended'))")
            report["steps"]["device_removed_to_silence_s"] = wait(
                lambda: (status("B").get("levels") or {}).get("remote", 1) < 0.005, 5
            )
            report["steps"]["after_device_removed_A"] = {
                k: status("A").get(k) for k in ("micActive", "micError")
            }
            call("A", "enableMic", "", False)  # the user turns it on again (consent still on)
            wait(lambda: (status("B").get("levels") or {}).get("remote", 0) > 0.01, 5)
            # 7. Consent revoked: capture stops now.
            consent.clear()
            report["steps"]["revoke"] = call("A", "revoke")
            report["steps"]["revoke_to_silence_s"] = wait(
                lambda: (status("B").get("levels") or {}).get("remote", 1) < 0.005, 5
            )
            report["steps"]["after_revoke_A"] = status("A")
            report["steps"]["re_enable_without_consent"] = call("A", "enableMic")
            # 8. Leaving ends the friend's connection.
            js("A", "voice.leave('probe end')")
            report["steps"]["leave_to_friend_closed_s"] = wait(
                lambda: (
                    status("B").get("connection") in ("closed", "none", "disconnected", "failed")
                ),
                10,
            )
            report["permission_decisions"] = [list(d) for d in host.decisions]
            report["events_A"] = js("A", "voice.drain()")
            report["events_B"] = js("B", "voice.drain()")
        except Exception as exc:
            report["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            for w in list(windows.values()):
                w.destroy()

    webview.start(
        lambda: threading.Thread(target=run, daemon=True).start(),
        gui="edgechromium",
        private_mode=True,
    )
    pages.stop()
    text = json.dumps(report, indent=1, default=str)
    print(text[:4000])
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
    return 0 if "error" not in report else 1


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
    raise SystemExit(main())
