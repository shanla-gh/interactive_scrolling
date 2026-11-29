"""Doomscroll Studio webcam media (Brief 012, M85) over loopback with synthetic frames.

Synthetic pictures only (a gradient and a drawn hand): never the real webcam, which would
transmit whoever sits at the computer. One computer: this is not a two-computer test."""

from __future__ import annotations

import time

import numpy as np
import pytest

from interactive_scrolling.integrations.studio import media as m
from interactive_scrolling.integrations.studio import media_tls
from interactive_scrolling.integrations.studio.session import NO_TLS, StudioMedia, media_allowed
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401

KEY = b"k" * 32


def picture(seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    image = np.zeros((360, 640, 3), dtype=np.uint8)
    image[..., 0] = np.linspace(0, 255, 640, dtype=np.uint8)[None, :]
    image[..., 1] = rng.integers(0, 40)
    return image


def hand() -> np.ndarray:
    pts = np.zeros((21, 3), dtype=np.float32)
    pts[:, 0] = np.linspace(0.4, 0.6, 21)
    pts[:, 1] = np.linspace(0.7, 0.3, 21)
    return pts


def test_packets_are_signed_ordered_and_bounded() -> None:
    packet = m.pack(KEY, m.KIND_FRAME, 5, b"\xff\xd8data")
    assert m.unpack(KEY, packet, 4)[1] == 5
    with pytest.raises(m.MediaError):
        m.unpack(KEY, packet, 5)  # replayed
    with pytest.raises(m.MediaError):
        m.unpack(b"x" * 32, packet, 0)  # another session's key
    tampered = packet[:-1] + bytes([packet[-1] ^ 1])
    with pytest.raises(m.MediaError):
        m.unpack(KEY, tampered, 0)
    with pytest.raises(m.MediaError):
        m.unpack(KEY, m.pack(KEY, m.KIND_FRAME, 9, b"\xff\xd8" + b"0" * m.MAX_FRAME_BYTES), 0)


def test_share_modes_never_reveal_more_than_chosen() -> None:
    image = picture()
    assert m.compose(image, m.ShareMode.OFF) is None
    # Background removal without a person mask for this frame: nothing is sent.
    assert m.compose(image, m.ShareMode.BACKGROUND_REMOVED, [hand()], None) is None
    mask = np.zeros(image.shape[:2], dtype=np.uint8)
    removed = m.compose(image, m.ShareMode.BACKGROUND_REMOVED, None, mask)
    assert removed is not None and int(removed.max()) == 24  # all background
    skeleton = m.compose(image, m.ShareMode.SKELETON, [hand()])
    assert skeleton is not None
    # No camera picture in the skeleton view: the gradient's red channel is gone.
    assert int(skeleton[10, 600, 0]) == 24
    assert skeleton[:, :, 1].max() >= 200  # the drawn skeleton


def test_frames_round_trip_and_decode_limits() -> None:
    data = m.encode_frame(picture())
    assert len(data) < m.MAX_FRAME_BYTES
    out = m.decode_frame(data)
    assert out.shape == (180, 320, 3)
    with pytest.raises(m.MediaError):
        m.decode_frame(b"GIF89a")


def test_peer_drops_unsent_frames_and_stops_at_once_when_switched_off() -> None:
    sent: list[bytes] = []
    peer = m.MediaPeer(KEY, clock=lambda: time.monotonic())
    peer.set_mode(m.ShareMode.CAMERA)
    peer.attach(lambda b: (time.sleep(0.05), sent.append(b)))
    for i in range(30):
        peer._last_offer = -1e9  # the rate limit is tested separately
        peer.offer(picture(i))
    time.sleep(0.3)
    assert peer.stats.dropped_unsent > 0  # one frame in flight at most: the newest wins
    peer.set_mode(m.ShareMode.OFF)
    count = peer.stats.sent
    for i in range(5):
        peer._last_offer = -1e9
        assert not peer.offer(picture(i))
    time.sleep(0.2)
    assert peer.stats.sent == count
    peer.detach()


def test_rate_limit_caps_the_frame_rate() -> None:
    peer = m.MediaPeer(KEY)
    peer.set_mode(m.ShareMode.CAMERA)
    peer.attach(lambda b: None)
    queued = sum(peer.offer(picture()) for _ in range(50))
    assert queued == 1
    peer.detach()


def test_media_flows_both_ways_and_consent_withdrawal_clears_the_picture(pair) -> None:  # noqa: F811
    host, guest, code, _, _, guest_dispatcher = pair
    join(host, guest, code, guest_dispatcher)
    host_media, guest_media = StudioMedia(), StudioMedia()
    try:
        assert wait_until(
            lambda: (
                host_media.reconcile(host, None).available
                and guest_media.reconcile(None, guest).connected
            ),
            timeout_s=8,
        ), (host_media.reason, guest_media.reason)
        # Nothing is shared until each side switches it on.
        assert host_media.peer.remote_view()[0] == "not shared"
        host_media.set_mode(m.ShareMode.CAMERA)
        guest_media.set_mode(m.ShareMode.SKELETON)

        def pump() -> bool:
            host_media.peer._last_offer = -1e9
            guest_media.peer._last_offer = -1e9
            host_media.peer.offer(picture(1))
            guest_media.peer.offer(picture(2), [hand()])
            return (
                guest_media.peer.remote_view()[0] == "connected"
                and host_media.peer.remote_view()[0] == "connected"
            )

        assert wait_until(pump, timeout_s=5)
        _, image = guest_media.peer.remote_view()
        assert image is not None and image.shape[1] == 320
        assert host_media.peer.remote.mode == "skeleton"
        # The host withdraws consent: the guest's picture disappears without new frames.
        host_media.set_mode(m.ShareMode.OFF)
        assert wait_until(lambda: guest_media.peer.remote_view() == ("not shared", None))
        # Leaving the session ends the media channel.
        guest.disconnect()
        assert wait_until(lambda: not host_media.reconcile(host, None).connected, timeout_s=5)
    finally:
        host_media.stop("test end")
        guest_media.stop("test end")


class _LanHost:
    active = True
    port = 0
    bind = "127.0.0.1"

    def media_credentials(self):  # type: ignore[no-untyped-def]
        return b"s" * 32, "192.168.1.20", False


def test_plain_local_network_is_refused_without_encryption(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Brief 012 rule, kept for an installation without TLS (fail closed)."""
    monkeypatch.setattr(media_tls, "available", lambda: False)
    media = StudioMedia()
    status = media.reconcile(_LanHost(), None)
    assert not status.available and status.reason == NO_TLS
    assert media.peer is None


def test_plain_local_network_is_allowed_only_with_tls() -> None:
    """Brief 013: with TLS 1.3 the picture is encrypted, so a private LAN is allowed."""
    assert media_tls.available()
    assert media_allowed("local", tls=True) and not media_allowed("local", tls=False)
    assert media_allowed("vpn", tls=False) and media_allowed("loopback", tls=False)
    assert not media_allowed("public", tls=True)
    media = StudioMedia()
    try:
        status = media.reconcile(_LanHost(), None)
        assert status.available
        assert media._server is not None and media._server.tls  # type: ignore[union-attr]
    finally:
        media.stop("done")


def _tls_pair(fingerprint_override=None):  # type: ignore[no-untyped-def]
    server_peer, client_peer = m.MediaPeer(KEY), m.MediaPeer(KEY)
    server = m.MediaServer(server_peer, "127.0.0.1", 0, "127.0.0.1", tls=True)
    port = server.start()
    if fingerprint_override is not None:
        server.fingerprint = fingerprint_override
    client = m.MediaClient(client_peer, "127.0.0.1", port, tls=True)
    return server, client, server_peer, client_peer


def test_media_over_tls_round_trips_and_is_encrypted() -> None:
    server, client, server_peer, client_peer = _tls_pair()
    try:
        client.connect(timeout_s=5)
        assert client.cipher is not None and "TLSv1.3" in client.cipher
        assert wait_until(lambda: server.cipher is not None)
        server_peer.set_mode(m.ShareMode.CAMERA)
        client_peer.set_mode(m.ShareMode.CAMERA)
        assert wait_until(lambda: client_peer.remote.sharing and server_peer.remote.sharing)

        def flows() -> bool:
            server_peer._last_offer = -1e9
            client_peer._last_offer = -1e9
            server_peer.offer(picture())
            client_peer.offer(picture())
            return client_peer.remote.image is not None and server_peer.remote.image is not None

        assert wait_until(flows)
    finally:
        client.close()
        server.stop()


def test_a_relay_with_another_certificate_is_refused() -> None:
    """The hello covers the certificate fingerprint: a different certificate (a relay in the
    middle) never verifies, even with the right session key."""
    server, client, _sp, _cp = _tls_pair(fingerprint_override="0" * 64)
    try:
        with pytest.raises(m.MediaError):
            client.connect(timeout_s=5)
        assert wait_until(lambda: server.refused >= 1)
    finally:
        client.close()
        server.stop()


def test_a_plain_client_cannot_talk_to_a_tls_server() -> None:
    server_peer, client_peer = m.MediaPeer(KEY), m.MediaPeer(KEY)
    server = m.MediaServer(server_peer, "127.0.0.1", 0, "127.0.0.1", tls=True)
    port = server.start()
    try:
        with pytest.raises(m.MediaError):
            m.MediaClient(client_peer, "127.0.0.1", port, tls=False).connect(timeout_s=3)
    finally:
        server.stop()


def test_a_media_failure_leaves_the_session_alone() -> None:
    class Broken:
        active = True

        def media_credentials(self):  # type: ignore[no-untyped-def]
            raise RuntimeError("boom")

    media = StudioMedia()
    status = media.reconcile(Broken(), None)
    assert not status.available and "error" in status.reason and media.failures == 1


def test_a_30_fps_camera_gives_24_fps_and_a_slow_link_backs_off() -> None:
    """Brief 013 (M98): the rate credit, and the adaptive rate (synthetic clock)."""
    clock = [0.0]
    peer = m.MediaPeer(KEY, clock=lambda: clock[0])
    peer.set_mode(m.ShareMode.CAMERA)
    peer._send = lambda b: None  # no sender thread: every queued frame stays "unsent"
    queued = 0
    for i in range(300):  # 10 s of a 30 fps camera
        clock[0] = i / 30
        if peer.offer(picture()):
            queued += 1
            with peer._lock:
                peer._slot = None  # a fast link: sent before the next frame
    assert 235 <= queued <= 245  # about 24 per second
    assert peer.rate == m.MAX_FPS
    for i in range(300, 330):  # a link that never keeps up: every frame replaces an unsent one
        clock[0] = i / 30
        peer.offer(picture())
    assert peer.rate == m.MIN_FPS
    assert peer.stats.dropped_unsent > 0
