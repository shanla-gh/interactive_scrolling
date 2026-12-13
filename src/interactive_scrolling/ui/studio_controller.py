"""Doomscroll Studio in the main window (Brief 012, M84/M85/M87): opening and closing the
workspace, the webcam media channel, the activity bar and the diagnostics strip.

Only real measurements are shown: successful shared actions per participant (the Host's
attribution, not recognized gestures), the latest action and its verified outcome, received
media frames per second and their age. A failure here never stops the camera, gestures, local
YouTube control, the Co-op session or the emergency stop (``StudioMedia`` catches it).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import cv2
import numpy as np
from PySide6.QtCore import QObject, QTimer

from interactive_scrolling.integrations.studio.media import ShareMode
from interactive_scrolling.integrations.studio.session import INSECURE, StudioMedia
from interactive_scrolling.ui.studio_workspace import StudioWorkspace

if TYPE_CHECKING:
    from interactive_scrolling.ui.main_window import MainWindow

log = logging.getLogger(__name__)

TICK_MS = 100
VIEW_MS = 30
"""Brief 013 (M98): the friend's picture is redrawn on its own fast timer (the 100 ms tick
showed at most 10 frames per second); a frame is converted only when a new one arrived."""
SHORT_HOST = "Shared Short: your browser's live preview (your friend watches it via screen sharing)"
SHORT_GUEST = (
    "Shared Short: watch your host's feed in your screen-sharing app. An integrated feed is not "
    "available: YouTube's terms do not allow retransmitting a Short to another person."
)


def _clock(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class StudioController(QObject):
    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self.window = window
        self.workspace = StudioWorkspace()
        self.media = StudioMedia()
        self.is_open = False
        self._moved: list[tuple[object, object, int]] = []
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.view_timer = QTimer(self)
        self.view_timer.setInterval(VIEW_MS)
        self.view_timer.timeout.connect(self._show_remote)
        self._shown: tuple[str, int] | None = None
        self.remote_frames_shown = 0
        w = self.workspace
        w.leave_studio_requested.connect(self.close)
        w.leave_session_requested.connect(self.leave_session)
        w.settings_requested.connect(lambda: window.open_settings("together"))
        w.share_mode_changed.connect(self.set_share_mode)
        w.gaze_share_changed.connect(self._gaze_share)
        w.shared_control_changed.connect(self._shared_control)
        w.theme_control.selected.connect(lambda name: window.set_theme(str(name)))

    # ------------------------------------------------------------------ open / close

    def available(self) -> bool:
        status = self.window.services.coop_status()
        if status.role == "host":
            return status.peer is not None and status.approved
        if status.role == "guest":
            return status.approved
        return False

    def _move(self, widget, target_layout, index: int = -1) -> None:  # type: ignore[no-untyped-def]
        parent_layout = widget.parentWidget().layout() if widget.parentWidget() else None
        origin = None
        if parent_layout is not None:
            origin = (parent_layout, parent_layout.indexOf(widget))
        self._moved.append((widget, origin[0] if origin else None, origin[1] if origin else -1))
        if index < 0:
            target_layout.addWidget(widget)
        else:
            target_layout.insertWidget(index, widget)

    def open(self) -> bool:
        if self.is_open:
            return True
        w = self.window
        ws = self.workspace
        # The window's camera view, Short preview and emergency stop move in (one of each).
        self._move(w.video, ws.camera_slot)
        self._move(w.preview, ws.short_slot, 1)
        self._move(w.control_bar.disable_button, ws.stop_slot)
        # One header: the Studio's (theme, Settings, Leave) plus the camera button.
        self._move(w.start_button, ws.header_row, ws.header_row.indexOf(ws.settings_button))
        w._top_bar.setVisible(False)
        ws.theme_control.set_value(w.services.user_settings.appearance.theme, animate=False)
        from interactive_scrolling.product import gaze_available

        ws.gaze_box.setVisible(gaze_available())
        ws.gaze_box.blockSignals(True)
        ws.gaze_box.setChecked(w.services.user_settings.effects.gaze_share)
        ws.gaze_box.blockSignals(False)
        w.body_stack.setCurrentWidget(ws)
        self.is_open = True
        self.timer.start()
        self.view_timer.start()
        self.tick()
        log.info("Doomscroll Studio opened")
        return True

    def close(self) -> None:
        if not self.is_open:
            return
        # Leaving the workspace stops sharing this camera: its switch is no longer visible.
        self.workspace.share_box.setChecked(False)
        self.set_share_mode(ShareMode.OFF)
        for widget, layout, index in reversed(self._moved):
            if layout is not None:
                layout.insertWidget(index, widget)  # type: ignore[attr-defined]
        self._moved.clear()
        self.window._top_bar.setVisible(True)
        self.window.body_stack.setCurrentIndex(0)
        self.is_open = False
        self.timer.stop()
        self.view_timer.stop()
        self.window._fit_camera()
        log.info("Doomscroll Studio closed")

    def leave_session(self) -> None:
        services = self.window.services
        status = services.coop_status()
        self.close()
        self.media.stop("left the session")
        if status.role == "host":
            services.end_coop()
        else:
            services.leave_coop()

    def shutdown(self) -> None:
        self.timer.stop()
        self.view_timer.stop()
        self.media.stop("application closing")

    # ------------------------------------------------------------------ choices

    def set_share_mode(self, mode: ShareMode) -> None:
        self.media.set_mode(mode)
        cve = getattr(self.window, "cve", None)
        if cve is not None:
            # Brief 016A: one consumer among others; the Broadcast overlay's own need no longer
            # switches this off (it used to, freezing a background-removed share).
            cve.set_consumer("segmentation", "studio sharing", mode is ShareMode.BACKGROUND_REMOVED)

    def _gaze_share(self, enabled: bool) -> None:
        from dataclasses import replace

        services = self.window.services
        effects = services.user_settings.effects
        services.update_settings(effects=replace(effects, gaze_share=enabled))
        services.set_gaze_sharing(enabled)

    def _shared_control(self, enabled: bool) -> None:
        host = getattr(self.window.services, "_coop_host", None)
        if host is not None and host.active:
            host.set_shared_control(enabled)

    # ------------------------------------------------------------------ frames

    def on_frame(self, frame) -> None:  # type: ignore[no-untyped-def]
        """Each displayed camera frame: offered to the media channel when sharing (cheap
        when not: one attribute check)."""
        peer = self.media.peer
        if peer is None or not peer.sharing:
            return
        hands = [h.landmarks for h in frame.tracking.hands]
        mask = None
        if peer.mode is ShareMode.BACKGROUND_REMOVED:
            mask = self._mask_for(frame)
        peer.offer(frame.image_rgb, hands, mask)

    def _mask_for(self, frame) -> np.ndarray | None:  # type: ignore[no-untyped-def]
        from interactive_scrolling.vision.compositing import MaskCompositor

        segmenter = getattr(self.window, "segmenter", None)
        result = segmenter.latest() if segmenter is not None else None
        if result is None or not MaskCompositor.usable(
            result.timestamp_ns, result.session, frame.capture_ns, frame.session
        ):
            return None
        mask = np.asarray(result.value, dtype=np.float32)
        h, w = frame.image_rgb.shape[:2]
        if mask.shape[:2] != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)
        return mask

    # ------------------------------------------------------------------ periodic update

    def _show_remote(self) -> str:
        peer = self.media.peer
        if peer is None or not self.is_open:
            return "unavailable"
        state, image = peer.remote_view()
        key = (state, peer.stats.received)
        if key != self._shown:
            self._shown = key
            self.workspace.remote_view.set_frame(state, image)
            if image is not None and state == "connected":
                self.remote_frames_shown += 1
        return state

    def tick(self) -> None:
        w = self.window
        services = w.services
        host = getattr(services, "_coop_host", None)
        guest = getattr(services, "_coop_guest", None)
        media = self.media.reconcile(host, guest)
        if not self.is_open:
            return
        ws = self.workspace
        status = services.coop_status()
        if status.role == "off" or (status.role == "host" and status.peer is None):
            self.close()
            return
        hosting = status.role == "host"
        peer_name = status.peer or "Friend"
        ws.short_label.setText(SHORT_HOST if hosting else SHORT_GUEST)
        ws.connection.setText(
            f"Connected with {peer_name}" + (f" ({status.rtt_ms:.0f} ms)" if status.rtt_ms else "")
            if not status.reconnecting
            else "Reconnecting..."
        )
        ws.friend.title.setText(f"FRIEND - {peer_name}".upper())
        # You.
        ws.you_camera.setText(w._camera_state.value.replace("_", " "))
        mode = self.media.mode
        if mode is ShareMode.OFF:
            ws.you_sharing.setText("camera not shared")
        elif not media.available:
            ws.you_sharing.setText("not possible: " + (media.reason or "not connected"))
        else:
            ws.you_sharing.setText(f"sharing: {mode.label.lower()}")
        ws.you_gesture.setText(services.dispatcher.mode.label)
        # Friend.
        peer = self.media.peer
        if media.reason == INSECURE:
            ws.remote_view.set_frame("insecure", None)
            ws.friend_camera.setText("not possible on this network")
        elif peer is None:
            ws.remote_view.set_frame("unavailable", None)
            ws.friend_camera.setText(media.reason or "not connected")
        else:
            ws.friend_camera.setText(self._show_remote())
        ws.friend_gaze.setText(services.gaze_share_state().replace("Sharing: ", ""))
        if hosting:
            ws.shared_control.setVisible(True)
            ws.friend_permissions.setText(
                "next, previous, play / pause" if status.shared_control else "off"
            )
        else:
            ws.shared_control.setVisible(False)
            ws.friend_permissions.setText("the host's feed")
        # Activity: successful shared actions, as attributed by the Host.
        totals = {name: n for name, _, n in status.participants}
        mine = next((n for name, role, n in status.participants if role == status.role), 0)
        theirs = sum(totals.values()) - mine
        last = status.last
        last_text = "—"
        if last is not None:
            last_text = f"{last.action.replace('_', ' ')} by {last.by}: {last.outcome}"
        ws.show_activity(
            {
                "time": _clock(status.session_s),
                "shared": str(sum(totals.values())),
                "you": str(mine),
                "friend": str(theirs),
                "last": last_text,
            }
        )
        # Diagnostics.
        fps = w.pipeline.metrics().processing_fps
        gaze = w.gaze_ui.engine.last.state if getattr(w, "gaze_ui", None) else "off"
        net = "media off"
        if peer is not None:
            s = peer.stats
            age = sorted(s.age_ms)[len(s.age_ms) // 2] if s.age_ms else None
            net = f"camera in {s.receive_fps():.1f}/s" + (
                f", {age:.0f} ms" if age is not None else ""
            )
        ws.show_diagnostics(
            f"FPS {fps:.0f}" if fps else "FPS —",
            f"Gaze {gaze}",
            f"Network {net}",
        )
