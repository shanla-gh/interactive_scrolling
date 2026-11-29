"""Doomscroll Studio session glue (Brief 012, M83/M85): starts, stops and reconciles the
optional webcam media channel with the Co-op session.

Responsibilities are kept apart (CP 83.2): the Co-op session (``coop.session``) owns
participants, approval, authentication and control commands; gaze telemetry stays in
``coop.gaze``; this module owns only webcam media. ``reconcile`` is called periodically from
the UI thread; it never blocks for long (the Guest's connect has a short timeout and runs in a
worker thread) and a media failure never touches the camera, gesture recognition, local
YouTube control, the Co-op session or the emergency stop.

The media channel exists only while an approved Guest is connected over an encrypted private
network (VPN) or on one computer. Sharing stays off until each participant switches it on.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

from interactive_scrolling.integrations.coop.session import network_kind
from interactive_scrolling.integrations.studio import media_tls
from interactive_scrolling.integrations.studio.media import (
    PORT_OFFSET,
    MediaClient,
    MediaError,
    MediaPeer,
    MediaServer,
    ShareMode,
    media_key,
)

log = logging.getLogger(__name__)

INSECURE = (
    "Webcam sharing needs an encrypted private network (for example Tailscale) or both "
    "players on this computer; it is not available over a plain local network."
)
NO_TLS = (
    "Webcam sharing over a local network needs encryption, which is missing from this "
    "installation; use an encrypted private network (for example Tailscale)."
)


def media_allowed(kind: str, tls: bool) -> bool:
    """Brief 013: with TLS (media_tls) the picture is encrypted, so a private local network
    is allowed too; without it only an encrypted VPN or this computer (Brief 012). Public
    addresses never reach this point (the session refuses them)."""
    if kind in ("vpn", "loopback"):
        return True
    return kind == "local" and tls


@dataclass(frozen=True)
class StudioMediaStatus:
    available: bool
    reason: str
    connected: bool
    role: str


class StudioMedia:
    def __init__(self) -> None:
        self.peer: MediaPeer | None = None
        self._server: MediaServer | None = None
        self._client: MediaClient | None = None
        self._key: bytes | None = None
        self._mode = ShareMode.OFF
        self._connecting = False
        self.reason = "no Doomscroll Together session"
        self.role = "off"
        self._lock = threading.Lock()
        self.failures = 0

    # ------------------------------------------------------------------ local consent

    @property
    def mode(self) -> ShareMode:
        return self._mode

    def set_mode(self, mode: ShareMode) -> None:
        """This participant's choice; applied at once (``OFF`` stops sending immediately)."""
        self._mode = mode
        peer = self.peer
        if peer is not None:
            peer.set_mode(mode)

    # ------------------------------------------------------------------ lifecycle

    def reconcile(self, host, guest) -> StudioMediaStatus:  # type: ignore[no-untyped-def]
        """Bring the media channel in line with the Co-op session (UI thread)."""
        try:
            if host is not None and host.active:
                return self._reconcile_host(host)
            if guest is not None and guest.connected:
                return self._reconcile_guest(guest)
            self.stop("no Doomscroll Together session")
        except Exception as exc:  # optional media must never break the session
            self.failures += 1
            log.warning("Studio media failed: %s", exc)
            self.stop(f"webcam sharing stopped after an error ({exc.__class__.__name__})")
        return self.status()

    def _reconcile_host(self, host) -> StudioMediaStatus:  # type: ignore[no-untyped-def]
        self.role = "host"
        creds = host.media_credentials()
        if creds is None:
            self.stop("waiting for an approved friend")
            return self.status()
        session_key, guest_ip, _secure = creds
        tls = media_tls.available()
        if not media_allowed(network_kind(guest_ip), tls):
            self.stop(INSECURE if tls else NO_TLS)
            return self.status()
        key = media_key(session_key)
        if self._server is not None and key == self._key:
            return self.status()
        self.stop("")
        self._key = key
        self.peer = MediaPeer(key)
        self.peer.set_mode(self._mode)
        bind = "127.0.0.1" if guest_ip.startswith("127.") else (host.bind or "0.0.0.0")
        self._server = MediaServer(self.peer, bind, host.port + PORT_OFFSET, guest_ip, tls=tls)
        self._server.start()
        self.reason = ""
        return self.status()

    def _reconcile_guest(self, guest) -> StudioMediaStatus:  # type: ignore[no-untyped-def]
        self.role = "guest"
        creds = guest.media_credentials()
        if creds is None:
            self.stop("waiting for the host's approval")
            return self.status()
        session_key, address, port, _secure = creds
        tls = media_tls.available()
        if not media_allowed(network_kind(address), tls):
            self.stop(INSECURE if tls else NO_TLS)
            return self.status()
        key = media_key(session_key)
        if (
            self._client is not None
            and key == self._key
            and self.peer is not None
            and self.peer.remote.connected
        ):
            return self.status()
        if self._connecting:
            return self.status()
        self.stop("")
        self._key = key
        self.peer = MediaPeer(key)
        self.peer.set_mode(self._mode)
        client = MediaClient(self.peer, address, port + PORT_OFFSET, tls=tls)
        self._client = client
        self._connecting = True

        def run() -> None:
            try:
                client.connect(timeout_s=3.0)
                self.reason = ""
            except MediaError as exc:
                self.failures += 1
                self.reason = f"webcam connection not available yet ({exc})"
            finally:
                self._connecting = False

        threading.Thread(target=run, name="studio-media-connect", daemon=True).start()
        return self.status()

    def stop(self, reason: str) -> None:
        with self._lock:
            server, self._server = self._server, None
            client, self._client = self._client, None
            peer, self.peer = self.peer, None
            self._key = None
        if server is not None:
            server.stop()
        if client is not None:
            client.close()
        if peer is not None:
            peer.detach()
        if reason:
            self.reason = reason

    def status(self) -> StudioMediaStatus:
        peer = self.peer
        connected = peer is not None and peer.remote.connected
        return StudioMediaStatus(
            available=self.peer is not None and not self.reason,
            reason=self.reason,
            connected=connected,
            role=self.role,
        )
