"""The voice child process (Brief 015, M121): ``--voice-host PORT TOKEN``.

WebView2 runs the voice page in its own process, as for the Shared Feed player: Qt and
WebView2 are not mixed in one process, and a crash of the audio stack cannot take the app down.
The process connects back to the app over loopback with a one-time token, then follows line
commands and reports status about four times a second.

Commands (app -> process): ``join {role}``, ``signal {msg}``, ``mic {on, device}``,
``mute {on}``, ``friend_mute {on}``, ``volume {value}``, ``speaker {device}``, ``ptt {on}``,
``talk {down}``, ``leave``, ``quit``. Reports (process -> app): ``signal {msg}``,
``status {...}``, ``devices [...]``, ``mic {ok, error}``.

The microphone permission is the app's decision (``host.install_permission_gate``): granted
only between a ``mic on`` and the next ``mic off`` / ``leave`` / ``quit``. When the app's
connection ends, the process leaves and quits, so capture never outlives the session.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import threading
import time

TEST_FAKE_AUDIO_ENV = "INTERACTIVE_SCROLLING_VOICE_FAKE_AUDIO"
"""Tests only: a WAV file used as a fake microphone (Chromium's fake media devices)."""


def browser_arguments() -> str:
    # Real host addresses in ICE candidates (instead of mDNS ".local" names, which only resolve
    # on the same LAN): the candidates go only to the authenticated friend inside the encrypted
    # session, and a VPN path (e.g. 100.64.0.0/10) needs them even before a microphone is on.
    args = [
        "--autoplay-policy=no-user-gesture-required",
        "--disable-features=WebRtcHideLocalIpsWithMdns",
    ]
    fake = os.environ.get(TEST_FAKE_AUDIO_ENV)
    if fake:
        args += [
            "--use-fake-device-for-media-stream",
            f'--use-file-for-fake-audio-capture="{fake}"',
        ]
    return " ".join(args)


def run(port: int, token: str) -> int:
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = browser_arguments()
    import webview

    from interactive_scrolling.voice import host

    sock = socket.create_connection(("127.0.0.1", port), timeout=5)
    sock.settimeout(None)
    send_lock = threading.Lock()

    def report(msg: dict) -> None:
        with send_lock, contextlib.suppress(OSError):
            sock.sendall((json.dumps(msg) + "\n").encode())

    report({"token": token})
    consent = threading.Event()
    host.install_permission_gate(consent.is_set)
    pages = host.PageServer()
    window = webview.create_window(
        "Voice - Interactive Scrolling",
        pages.url,
        js_api=host.Bridge(lambda msg: report({"signal": msg})),
        width=320,
        height=160,
        x=-4000,
        y=-4000,
        hidden=False,
    )
    state = {"quit": False, "n": 0}

    def js(code: str):  # type: ignore[no-untyped-def]
        try:
            return window.evaluate_js(code)
        except Exception:
            return None

    def call(fn: str, *args, timeout: float = 10.0):  # type: ignore[no-untyped-def]
        state["n"] += 1
        cid = f"p{state['n']}"
        arg_text = "".join(", " + json.dumps(a) for a in args)
        js(f"voice.call({json.dumps(cid)}, {json.dumps(fn)}{arg_text})")
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            r = js(f"voice.result({json.dumps(cid)})")
            if r and not r.get("pending"):
                return r.get("value", r)
            time.sleep(0.01)
        return {"timeout": True}

    def stop_capture() -> None:
        consent.clear()
        call("revoke")

    def commands() -> None:
        reader = sock.makefile("r", encoding="utf-8")
        while not js("window.voice && voice.ready"):
            time.sleep(0.05)
        report({"ready": True})
        try:
            for raw in reader:
                try:
                    msg = json.loads(raw)
                except ValueError:
                    continue
                cmd = msg.get("cmd")
                if cmd == "join":
                    call("join", "offer" if msg.get("role") == "offer" else "answer")
                elif cmd == "signal":
                    try:
                        signal = host.validate_signal(json.dumps(msg.get("msg")))
                    except (ValueError, TypeError):
                        continue
                    call("signal", signal)
                elif cmd == "mic":
                    if msg.get("on"):
                        consent.set()
                        result = call("enableMic", str(msg.get("device") or ""))
                        if not (isinstance(result, dict) and result.get("ok")):
                            consent.clear()
                        report({"mic": result})
                        report({"devices": call("devices")})
                    else:
                        stop_capture()
                        report({"mic": {"ok": False, "off": True}})
                elif cmd == "mute":
                    js(f"voice.mute({json.dumps(bool(msg.get('on')))})")
                elif cmd == "friend_mute":
                    js(f"voice.muteFriend({json.dumps(bool(msg.get('on')))})")
                elif cmd == "volume":
                    value = msg.get("value")
                    if isinstance(value, int | float):
                        js(f"voice.volume({float(value)})")
                elif cmd == "speaker":
                    call("speaker", str(msg.get("device") or ""))
                elif cmd == "ptt":
                    js(f"voice.pushToTalk({json.dumps(bool(msg.get('on')))})")
                elif cmd == "talk":
                    js(f"voice.talk({json.dumps(bool(msg.get('down')))})")
                elif cmd == "devices":
                    report({"devices": call("devices")})
                elif cmd == "leave":
                    stop_capture()
                    js("voice.leave('left')")
                elif cmd == "quit":
                    break
        except OSError:
            pass
        # The app is gone or asked to quit: capture ends with it.
        stop_capture()
        js("voice.leave('closed')")
        state["quit"] = True
        window.destroy()

    def reports() -> None:
        while not state["quit"]:
            st = js("window.voice ? voice.status() : null")
            if isinstance(st, dict):
                report({"status": st})
            time.sleep(0.25)

    def started() -> None:
        threading.Thread(target=commands, daemon=True).start()
        threading.Thread(target=reports, daemon=True).start()

    webview.start(started, gui="edgechromium", private_mode=True)
    pages.stop()
    with contextlib.suppress(OSError):
        sock.close()
    return 0
