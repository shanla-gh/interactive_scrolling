"""Doomscroll Studio webcam media (Brief 012, M85): mutual, opt-in, bounded.

Transport (CP 83.3, docs/architecture/MEDIA_TRANSPORT.md): a second WebSocket next to the
Co-op session, on the Host's session port + 1, carrying small JPEG frames in both directions.
Chosen for the first implementation over WebRTC (aiortc + PyAV add about 60 MB and an FFmpeg
build to the package, and need ICE/DTLS plumbing that LAN / private-VPN use does not), over
Qt Multimedia (no network transport) and over GStreamer (a large runtime). It reuses the
existing private-network rules, the session code and the ``websockets`` dependency.

Security
    * Only between the approved Guest and the Host of a running Co-op session, and only over
      an encrypted private network (VPN range, e.g. Tailscale) or on one computer: the frames
      themselves are authenticated, not encrypted (no cipher library in the package yet), so a
      plain local network is refused - the same rule as gaze sharing (Brief 011).
    * The media key is derived from the Co-op session key (``HMAC(session key, "media-v1")``);
      the handshake proves both sides know it without sending it.
    * Every packet carries a strictly increasing sequence number and an HMAC-SHA256 over its
      header and payload; modified, forged, replayed and oversized packets are dropped.
    * JPEG only, at most ``MAX_FRAME_BYTES`` and ``MAX_DIMENSION`` pixels; decoded with OpenCV.

Consent and lifecycle
    * Sharing is off until the participant switches it on; joining a session sends nothing.
    * Switching it off drops the pending frame at once and tells the other side, which clears
      the picture. No frame is sent after that (checked before every send).
    * One frame in flight at most per direction: the newest frame replaces an unsent one
      (bounded, never a backlog); the receiver keeps only the newest decoded frame.

What is shared is chosen by the sender (``ShareMode``): the camera picture, the camera picture
with the background removed (only when a person mask exists for that frame - otherwise the
frame is not sent, so the room is never revealed by surprise) or the hand skeleton alone on a
dark background (no camera picture at all).
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import logging
import secrets
import struct
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum

import cv2
import numpy as np
from websockets.exceptions import ConnectionClosed, InvalidHandshake, InvalidURI
from websockets.sync.client import ClientConnection, connect
from websockets.sync.server import Server, ServerConnection, serve

from interactive_scrolling.integrations.studio import media_tls

log = logging.getLogger(__name__)


def _serve_quietly(server) -> None:  # type: ignore[no-untyped-def]
    """``serve_forever`` that ends quietly on an intentional stop. On Windows, shutting down
    closes the listening socket; if that happens while ``select()`` waits on it, websockets
    raises WinError 10038 outside its own guard (the browser bridge handles it the same way)."""
    with contextlib.suppress(OSError, ValueError):
        server.serve_forever()


MAGIC = b"ISM1"
KIND_FRAME = 1
KIND_STATE = 2
HEADER = struct.Struct(">4sBQQ")
"""magic, kind, sequence, sender time (ms since the epoch)."""
MAC_BYTES = 32
MAX_FRAME_BYTES = 60_000
MAX_DIMENSION = 640
FRAME_WIDTH = 320
"""Shared frames are scaled to this width (the aspect ratio is kept)."""
JPEG_QUALITY = 60
MAX_FPS = 24.0
"""Brief 013 (M98): target rate (Brief 012: a fixed 10, about 8.6 delivered). The sender
adapts below it (``MIN_FPS``) when frames are still unsent when the next one is ready - a
slow link or a busy computer - and climbs back slowly."""
MIN_FPS = 8.0
RATE_DOWN = 0.85
RATE_UP = 0.25
"""frames per second added per frame sent without a drop."""
BURST = 2.0
"""Rate credit cap (frames). Below 2 a 30 fps camera loses credit and sends 22.5 instead of
24 fps. Never a backlog: each frame only replaces the one unsent slot."""
STALE_S = 1.5
"""A remote picture older than this is shown as "reconnecting"."""
HANDSHAKE_TIMEOUT_S = 5.0
PORT_OFFSET = 1
MAX_INVALID = 20


class ShareMode(Enum):
    OFF = "off"
    CAMERA = "camera"
    BACKGROUND_REMOVED = "background_removed"
    SKELETON = "skeleton"

    @property
    def label(self) -> str:
        return {
            ShareMode.OFF: "Not shared",
            ShareMode.CAMERA: "Camera picture",
            ShareMode.BACKGROUND_REMOVED: "Camera picture, background removed",
            ShareMode.SKELETON: "Hand skeleton only (no camera picture)",
        }[self]


def media_key(session_key: bytes) -> bytes:
    return hmac.new(session_key, b"media-v1", hashlib.sha256).digest()


def _mac(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha256).digest()


def pack(key: bytes, kind: int, seq: int, payload: bytes, t_ms: int | None = None) -> bytes:
    header = HEADER.pack(MAGIC, kind, seq, int(time.time() * 1000) if t_ms is None else t_ms)
    return header + _mac(key, header + payload) + payload


class MediaError(ValueError):
    pass


def unpack(key: bytes, data: bytes, last_seq: int) -> tuple[int, int, int, bytes]:
    """(kind, seq, sender ms, payload) of a valid packet; ``MediaError`` otherwise."""
    if not isinstance(data, bytes | bytearray) or len(data) < HEADER.size + MAC_BYTES:
        raise MediaError("not a media packet")
    if len(data) > HEADER.size + MAC_BYTES + MAX_FRAME_BYTES:
        raise MediaError("packet too large")
    header = bytes(data[: HEADER.size])
    magic, kind, seq, t_ms = HEADER.unpack(header)
    if magic != MAGIC or kind not in (KIND_FRAME, KIND_STATE):
        raise MediaError("unknown packet")
    mac = bytes(data[HEADER.size : HEADER.size + MAC_BYTES])
    payload = bytes(data[HEADER.size + MAC_BYTES :])
    if not hmac.compare_digest(mac, _mac(key, header + payload)):
        raise MediaError("bad signature")
    if seq <= last_seq:
        raise MediaError("replayed or reordered packet")
    return kind, seq, t_ms, payload


def encode_frame(image_rgb: np.ndarray, width: int = FRAME_WIDTH) -> bytes:
    h, w = image_rgb.shape[:2]
    if w != width:
        image_rgb = cv2.resize(
            image_rgb, (width, max(1, round(h * width / w))), interpolation=cv2.INTER_AREA
        )
    ok, jpeg = cv2.imencode(
        ".jpg", cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
    )
    if not ok:
        raise MediaError("could not encode the frame")
    data = jpeg.tobytes()
    if len(data) > MAX_FRAME_BYTES:
        raise MediaError("frame too large")
    return data


def decode_frame(data: bytes) -> np.ndarray:
    if not data.startswith(b"\xff\xd8"):
        raise MediaError("not a JPEG frame")
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise MediaError("undecodable frame")
    h, w = image.shape[:2]
    if w > MAX_DIMENSION or h > MAX_DIMENSION:
        raise MediaError("frame too large")
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


HAND_LINKS = (
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10),
    (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17), (17, 18),
    (18, 19), (19, 20),
)  # fmt: skip


def compose(
    image_rgb: np.ndarray,
    mode: ShareMode,
    hands: list[np.ndarray] | None = None,
    mask: np.ndarray | None = None,
    skeleton: bool = True,
) -> np.ndarray | None:
    """The picture to share for ``mode`` (RGB, the camera's size), or ``None`` when the mode
    cannot be honoured for this frame (background removal without a person mask)."""
    if mode is ShareMode.OFF:
        return None
    h, w = image_rgb.shape[:2]
    if mode is ShareMode.SKELETON:
        out = np.full((h, w, 3), 24, dtype=np.uint8)
    elif mode is ShareMode.BACKGROUND_REMOVED:
        if mask is None or mask.shape[:2] != (h, w):
            return None
        alpha = (mask.astype(np.float32) / (255.0 if mask.dtype == np.uint8 else 1.0))[..., None]
        out = (image_rgb.astype(np.float32) * alpha + 24 * (1 - alpha)).astype(np.uint8)
    else:
        out = image_rgb.copy()
    if (skeleton or mode is ShareMode.SKELETON) and hands:
        for landmarks in hands:
            pts = [(int(x * w), int(y * h)) for x, y in landmarks[:, :2]]
            for a, b in HAND_LINKS:
                cv2.line(out, pts[a], pts[b], (80, 200, 140), 2, cv2.LINE_AA)
            for p in pts:
                cv2.circle(out, p, 3, (240, 240, 240), -1, cv2.LINE_AA)
    return out


@dataclass
class MediaStats:
    sent: int = 0
    dropped_unsent: int = 0
    """Frames replaced by a newer one before they could be sent (bounded queue)."""
    skipped_no_mask: int = 0
    received: int = 0
    rejected: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    encode_ms: deque = field(default_factory=lambda: deque(maxlen=120))
    decode_ms: deque = field(default_factory=lambda: deque(maxlen=120))
    age_ms: deque = field(default_factory=lambda: deque(maxlen=120))
    """Receive time minus the sender's clock (meaningful on one computer or synced clocks)."""
    recv_times: deque = field(default_factory=lambda: deque(maxlen=60))

    def receive_fps(self) -> float:
        t = self.recv_times
        if len(t) < 2 or t[-1] <= t[0]:
            return 0.0
        return (len(t) - 1) / (t[-1] - t[0])


@dataclass
class RemoteState:
    sharing: bool = False
    mode: str = ShareMode.OFF.value
    image: np.ndarray | None = None
    received_at: float | None = None
    connected: bool = False


class MediaPeer:
    """One side of the media connection: sends this participant's frames when allowed and
    keeps the newest frame of the other side. Transport-agnostic (``attach`` a send callable
    from a connection)."""

    def __init__(self, key: bytes, clock: Callable[[], float] = time.monotonic) -> None:
        self.key = key
        self._clock = clock
        self.mode = ShareMode.OFF
        self.stats = MediaStats()
        self.remote = RemoteState()
        self._lock = threading.Lock()
        self._slot: bytes | None = None
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._send: Callable[[bytes], None] | None = None
        self._out_seq = 0
        self._in_seq = 0
        self._last_offer = -1e9
        self._credit = 0.0
        self.rate = MAX_FPS
        """Current adaptive send rate (frames per second)."""
        self._invalid = 0
        self._sender: threading.Thread | None = None
        self.on_remote: Callable[[], None] | None = None
        """Called (network thread) when the remote picture or state changed."""

    # ------------------------------------------------------------------ connection

    def attach(self, send: Callable[[bytes], None]) -> None:
        with self._lock:
            self._send = send
            self._slot = None
        self.remote.connected = True
        self._stop.clear()
        self._sender = threading.Thread(target=self._sender_loop, name="studio-media", daemon=True)
        self._sender.start()
        self._send_state()

    def detach(self) -> None:
        with self._lock:
            self._send = None
            self._slot = None
        self._stop.set()
        self._wake.set()
        if self._sender is not None and self._sender is not threading.current_thread():
            self._sender.join(timeout=2)
        self._sender = None
        self.remote = RemoteState()
        if self.on_remote is not None:
            self.on_remote()

    # ------------------------------------------------------------------ sending

    def set_mode(self, mode: ShareMode) -> None:
        """Switch what is shared. ``OFF`` drops the pending frame immediately."""
        with self._lock:
            self.mode = mode
            if mode is ShareMode.OFF:
                self._slot = None
        self._send_state()

    @property
    def sharing(self) -> bool:
        return self.mode is not ShareMode.OFF

    def offer(
        self,
        image_rgb: np.ndarray,
        hands: list[np.ndarray] | None = None,
        mask: np.ndarray | None = None,
    ) -> bool:
        """A new camera frame (any thread). Rate-limited to the adaptive ``rate`` (at most
        ``MAX_FPS``; a credit, so a 30 fps camera gives 24 fps, not every other frame); the
        newest frame replaces an unsent one. Returns whether a frame was queued."""
        mode = self.mode
        if mode is ShareMode.OFF or self._send is None:
            return False
        now = self._clock()
        gain = max(0.0, now - self._last_offer) * self.rate
        # After a pause (``BURST`` frame intervals or more) exactly one frame; otherwise the
        # credit accumulates, so camera timing jitter does not lower the rate.
        self._credit = 1.0 if gain >= BURST else min(BURST, self._credit + gain)
        self._last_offer = now
        if self._credit < 1.0 - 1e-6:
            return False
        picture = compose(image_rgb, mode, hands, mask)
        if picture is None:
            self.stats.skipped_no_mask += 1
            return False
        t0 = time.perf_counter()
        data = encode_frame(picture)
        self.stats.encode_ms.append((time.perf_counter() - t0) * 1000)
        with self._lock:
            if self.mode is not mode or self._send is None:
                return False  # switched off while encoding: never send this frame
            if self._slot is not None:
                self.stats.dropped_unsent += 1
                self.rate = max(MIN_FPS, self.rate * RATE_DOWN)
            else:
                self.rate = min(MAX_FPS, self.rate + RATE_UP)
            self._slot = data
        self._credit -= 1.0
        self._wake.set()
        return True

    def _sender_loop(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            with self._lock:
                data, self._slot = self._slot, None
                send = self._send
                sharing = self.mode is not ShareMode.OFF
            if data is None or send is None or not sharing:
                continue
            with self._lock:
                self._out_seq += 1
                seq = self._out_seq
            packet = pack(self.key, KIND_FRAME, seq, data)
            try:
                send(packet)
            except Exception:
                return
            self.stats.sent += 1
            self.stats.bytes_sent += len(packet)

    def _send_state(self) -> None:
        with self._lock:
            send = self._send
            self._out_seq += 1
            seq = self._out_seq
        if send is None:
            return
        payload = json.dumps({"sharing": self.sharing, "mode": self.mode.value}).encode()
        with contextlib.suppress(Exception):
            send(pack(self.key, KIND_STATE, seq, payload))

    # ------------------------------------------------------------------ receiving

    def receive(self, data: bytes) -> bool:
        """A packet from the other side (network thread). Returns whether it was accepted."""
        try:
            kind, seq, t_ms, payload = unpack(self.key, data, self._in_seq)
            if kind == KIND_STATE:
                state = json.loads(payload.decode())
                sharing, mode = state.get("sharing"), state.get("mode")
                if not isinstance(sharing, bool) or mode not in {m.value for m in ShareMode}:
                    raise MediaError("bad state")
                self._in_seq = seq
                self.remote.sharing, self.remote.mode = sharing, mode
                if not sharing:
                    self.remote.image = None  # consent withdrawn: the picture goes at once
                    self.remote.received_at = None
            else:
                if not self.remote.sharing:
                    raise MediaError("frame while not sharing")
                t0 = time.perf_counter()
                image = decode_frame(payload)
                self.stats.decode_ms.append((time.perf_counter() - t0) * 1000)
                self._in_seq = seq
                self.remote.image = image
                self.remote.received_at = self._clock()
                self.stats.received += 1
                self.stats.bytes_received += len(data)
                self.stats.recv_times.append(self._clock())
                self.stats.age_ms.append(time.time() * 1000 - t_ms)
        except (MediaError, ValueError, UnicodeDecodeError) as exc:
            self.stats.rejected += 1
            self._invalid += 1
            log.debug("Studio media: dropped a packet (%s)", exc)
            return False
        if self.on_remote is not None:
            self.on_remote()
        return True

    def remote_view(self) -> tuple[str, np.ndarray | None]:
        """("connected" / "not shared" / "reconnecting" / "unavailable", picture)."""
        r = self.remote
        if not r.connected:
            return "unavailable", None
        if not r.sharing:
            return "not shared", None
        if r.received_at is None or self._clock() - r.received_at > STALE_S:
            return "reconnecting", r.image
        return "connected", r.image


# ====================================================================== connections


def _hello_mac(key: bytes, role: str, *nonces: str) -> str:
    return hmac.new(key, "|".join((role, *nonces)).encode(), hashlib.sha256).hexdigest()


class MediaServer:
    """Host side: accepts the one approved Guest's media connection."""

    def __init__(
        self, peer: MediaPeer, bind: str, port: int, guest_ip: str, tls: bool = False
    ) -> None:
        self.peer = peer
        self.bind = bind
        self.port = port
        self.guest_ip = guest_ip
        self.tls = tls
        """Brief 013: TLS 1.3 with the certificate bound to the session key (media_tls)."""
        self.fingerprint = ""
        self.cipher: str | None = None
        self._server: Server | None = None
        self._thread: threading.Thread | None = None
        self._conn: ServerConnection | None = None
        self.refused = 0

    def start(self) -> int:
        ssl_context = None
        if self.tls:
            ssl_context, self.fingerprint = media_tls.server_context()
        self._server = serve(
            self._handle,
            self.bind,
            self.port,
            ssl=ssl_context,
            max_size=HEADER.size + MAC_BYTES + MAX_FRAME_BYTES,
            ping_interval=2.0,
            ping_timeout=4.0,
        )
        self.port = self._server.socket.getsockname()[1]
        self._thread = threading.Thread(
            target=_serve_quietly, args=(self._server,), name="studio-media-host", daemon=True
        )
        self._thread.start()
        return self.port

    def stop(self) -> None:
        conn = self._conn
        if conn is not None:
            with contextlib.suppress(Exception):
                conn.close()
        if self._server is not None:
            self._server.shutdown()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None
        self.peer.detach()

    def _handle(self, connection: ServerConnection) -> None:
        remote = connection.remote_address
        ip = str(remote[0]) if remote else ""
        if ip != self.guest_ip or self._conn is not None:
            self.refused += 1
            connection.close(4003, "not the approved guest")
            return
        key = self.peer.key
        try:
            hello = json.loads(connection.recv(timeout=HANDSHAKE_TIMEOUT_S))
            nonce = hello.get("nonce")
            if not (isinstance(nonce, str) and len(nonce) == 32):
                raise MediaError("bad hello")
            # The fingerprint of this server's certificate is part of both signatures: a hello
            # made through a relay (another certificate) never verifies (media_tls).
            fp = self.fingerprint
            if not hmac.compare_digest(
                str(hello.get("mac", "")), _hello_mac(key, "guest", nonce, fp)
            ):
                raise MediaError("bad hello signature")
            mine = secrets.token_hex(16)
            connection.send(
                json.dumps({"nonce": mine, "mac": _hello_mac(key, "host", nonce, mine, fp)})
            )
        except (MediaError, ValueError, TimeoutError, ConnectionClosed):
            self.refused += 1
            with contextlib.suppress(Exception):
                connection.close(4001, "unauthorized")
            return
        self._conn = connection
        if self.tls:
            self.cipher = media_tls.cipher(connection.socket)
        self.peer.attach(connection.send)
        invalid = 0
        try:
            for raw in connection:
                if isinstance(raw, str) or not self.peer.receive(raw):
                    invalid += 1
                    if invalid >= MAX_INVALID:
                        connection.close(1008, "too many invalid packets")
                        break
        except ConnectionClosed:
            pass
        finally:
            self._conn = None
            self.peer.detach()


class MediaClient:
    """Guest side: connects to the Host's media endpoint."""

    def __init__(self, peer: MediaPeer, host: str, port: int, tls: bool = False) -> None:
        self.peer = peer
        self.host = host
        self.port = port
        self.tls = tls
        self.cipher: str | None = None
        self._ws: ClientConnection | None = None
        self._thread: threading.Thread | None = None
        self.error: str | None = None

    def connect(self, timeout_s: float = 5.0) -> None:
        key = self.peer.key
        try:
            scheme = "wss" if self.tls else "ws"
            ws = connect(
                f"{scheme}://{self.host}:{self.port}/media",
                ssl=media_tls.client_context() if self.tls else None,
                open_timeout=timeout_s,
                max_size=HEADER.size + MAC_BYTES + MAX_FRAME_BYTES,
                ping_interval=2.0,
                ping_timeout=4.0,
            )
            fp = ""
            if self.tls:
                fp = media_tls.peer_fingerprint(ws.socket) or ""
                if not fp:
                    ws.close()
                    raise MediaError("the media connection is not encrypted")
                self.cipher = media_tls.cipher(ws.socket)
            nonce = secrets.token_hex(16)
            ws.send(json.dumps({"nonce": nonce, "mac": _hello_mac(key, "guest", nonce, fp)}))
            welcome = json.loads(ws.recv(timeout=HANDSHAKE_TIMEOUT_S))
            theirs = welcome.get("nonce")
            expected = _hello_mac(key, "host", nonce, str(theirs), fp)
            if not hmac.compare_digest(str(welcome.get("mac", "")), expected):
                ws.close()
                raise MediaError("the host could not prove the session key")
        except (OSError, InvalidHandshake, InvalidURI, TimeoutError, ConnectionClosed) as exc:
            self.error = f"media connection failed ({exc.__class__.__name__})"
            raise MediaError(self.error) from exc
        self._ws = ws
        self.peer.attach(ws.send)
        self._thread = threading.Thread(target=self._reader, name="studio-media-guest", daemon=True)
        self._thread.start()

    def _reader(self) -> None:
        ws = self._ws
        if ws is None:
            return
        try:
            for raw in ws:
                if not isinstance(raw, str):
                    self.peer.receive(raw)
        except ConnectionClosed:
            pass
        finally:
            self.peer.detach()

    def close(self) -> None:
        ws, self._ws = self._ws, None
        if ws is not None:
            with contextlib.suppress(Exception):
                ws.close()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=3)
        self.peer.detach()
