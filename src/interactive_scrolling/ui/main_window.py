"""Main application window: the cinema workspace (Brief 010).

Top bar: product, camera state, Black | White | Gray, Studio | Broadcast, Settings and Start /
Stop camera. Below it a three-pane splitter - the camera and gesture panel on the left, the
live YouTube Short in the centre and the collapsible Your session panel on the right - and the
technical diagnostics console at the bottom. Every feature option lives in Unified Settings
(``settings_window.py``); the window keeps only time-critical controls.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from interactive_scrolling import __version__
from interactive_scrolling.actions.types import ActionRecord, ActionStatus, ActionType, ControlMode
from interactive_scrolling.config.settings import AppSettings, CameraSettings, TogetherSettings
from interactive_scrolling.core.auxiliary import AuxiliaryWorker
from interactive_scrolling.core.diagnostics import ResourceMonitor
from interactive_scrolling.core.pipeline import (
    CameraFactory,
    CameraState,
    TrackerFactory,
    TrackerState,
    VisionPipeline,
)
from interactive_scrolling.core.stall_monitor import Stall, StallMonitor
from interactive_scrolling.cve.engine import ComputerVisionEngine, status_lines
from interactive_scrolling.gestures.explain import event_label
from interactive_scrolling.gestures.types import GestureEvent
from interactive_scrolling.integrations.youtube.protocol import PLAYBACK_RATES
from interactive_scrolling.product import release_stage
from interactive_scrolling.research.recorder import RecorderError
from interactive_scrolling.research.session import LiveResearchSession
from interactive_scrolling.services import ControlServices, offline_services
from interactive_scrolling.storage.settings_store import (
    CALIBRATION_REPAIR_NOTICE,
    MOTION_BOUNDS_NOTICE,
    MOTION_STYLE_NOTICE,
    VERTICAL_DIRECTION_NOTICE,
)
from interactive_scrolling.ui import theme
from interactive_scrolling.ui.bridge import PipelineBridge, QtLogHandler
from interactive_scrolling.ui.console import DiagnosticsConsole
from interactive_scrolling.ui.control_bar import ControlBar, SegmentedControl
from interactive_scrolling.ui.creator_overlay import CreatorOverlay
from interactive_scrolling.ui.effects_panel import CalibrationDialog, VisualBehaviorPanel
from interactive_scrolling.ui.gaze_controller import GazeController
from interactive_scrolling.ui.gesture_panels import GestureHistory, GesturePanel, outcome_banner
from interactive_scrolling.ui.hotkey import MOD_ALT, MOD_CONTROL, GlobalHotkey
from interactive_scrolling.ui.motion_preference import reduced_motion
from interactive_scrolling.ui.panels import MotionPanel, OverlayPanel, TrackingPanel
from interactive_scrolling.ui.preview_view import PreviewView
from interactive_scrolling.ui.report_panels import DailyReportPanel, PerformancePanel
from interactive_scrolling.ui.session_panel import (
    DEFAULT_WIDTH as SESSION_DEFAULT_WIDTH,
)
from interactive_scrolling.ui.session_panel import (
    MAX_WIDTH as SESSION_MAX_WIDTH,
)
from interactive_scrolling.ui.session_panel import (
    MIN_WIDTH as SESSION_MIN_WIDTH,
)
from interactive_scrolling.ui.session_panel import (
    STRIP_WIDTH,
    PanelDialog,
    SessionPanel,
    short_duration,
)
from interactive_scrolling.ui.settings_window import CameraSettingsForm, SettingsWindow
from interactive_scrolling.ui.sliding_toggle import theme_toggle
from interactive_scrolling.ui.studio_controller import StudioController
from interactive_scrolling.ui.theme import ElidedLabel, repolish
from interactive_scrolling.ui.together import TogetherPanel
from interactive_scrolling.ui.tray import TrayController
from interactive_scrolling.ui.video_view import VideoView
from interactive_scrolling.ui.voice_controller import VoiceController
from interactive_scrolling.ui.voice_panel import VoicePanel
from interactive_scrolling.ui.workspace_tabs import WorkspaceTabs
from interactive_scrolling.ui.wrapped import (
    WrappedData,
    WrappedDialog,
    render_wrapped,
    wrapped_from_report,
    wrapped_from_session,
)
from interactive_scrolling.ui.youtube_panel import YouTubePanel
from interactive_scrolling.vision.camera import CameraInfo
from interactive_scrolling.vision.compositing import MaskCompositor
from interactive_scrolling.visualization import palette
from interactive_scrolling.visualization.clown import ClownEffect, clown_stage
from interactive_scrolling.visualization.eye_overlay import EyeOverlay
from interactive_scrolling.visualization.hand_feedback import HandFeedback

log = logging.getLogger(__name__)

ProbeFunction = Callable[[], list[CameraInfo]]
SegmenterFactory = Callable[[], object]

UI_MODES = ("developer", "creator", "background")
LEFT_DEFAULT_WIDTH = 340
LEFT_MIN_WIDTH = 270
LEFT_MAX_WIDTH = 620
CINEMA_MIN_WIDTH = 300
THEMES = (
    ("black", "Black", "Dark theme"),
    ("white", "White", "Light theme"),
    ("gray", "Gray", "Neutral gray theme"),
)
PRESENTATION = (
    ("developer", "Studio", "The full application window"),
    (
        "creator",
        "Broadcast",
        "A small always-on-top camera window over the browser, for recording and streaming "
        "(OBS). Does not change gesture control.",
    ),
)
"""Presentation modes. They are independent of the control (safety) modes and never touch the
camera, the models or the dispatcher: one runtime, several views."""

_LOG_COLORS = {
    logging.WARNING: palette.ACCENT_AMBER,
    logging.ERROR: palette.ACCENT_RED,
    logging.CRITICAL: palette.ACCENT_RED,
}


class _ProbeSignals(QObject):
    finished = Signal(list)


class _ControlSignals(QObject):
    """Dispatcher notifications (any thread) marshalled to the UI thread."""

    record = Signal(object)
    mode = Signal(object, object, str)
    notice = Signal(object)
    gaze = Signal(str, object, object, bool)
    gaze_clear = Signal()


def broadcast_counters(session_s: float, report) -> str:  # type: ignore[no-untyped-def]
    """Session timer and today's executed actions for the Broadcast overlay."""
    minutes, seconds = divmod(int(max(0.0, session_s)), 60)
    text = f"Session {minutes}:{seconds:02d}"
    if report is not None:
        text += f"  ·  {sum(report.succeeded.values())} actions today"
    return text


class MainWindow(QMainWindow):
    speed_done = Signal(object, float)
    outcome = Signal(object)
    """Brief 015.2: an ActionOutcome from the router (any thread -> UI thread)."""
    auto_scroll_changed = Signal()
    _ui_call = Signal(object)
    """Brief 015.2: runs a job on the UI thread for a worker-thread action handler."""
    """Brief 015: (ActionResult, requested rate) of a playback-speed change."""
    research_changed = Signal()
    """Brief 015: a research recording started, ticked or stopped."""

    def __init__(
        self,
        settings: AppSettings,
        camera_factory: CameraFactory,
        tracker_factory: TrackerFactory | None,
        probe_cameras: ProbeFunction | None = None,
        resource_monitor: ResourceMonitor | None = None,
        services: ControlServices | None = None,
        register_hotkey: bool = False,
        segmenter_factory: SegmenterFactory | None = None,
        face_factory: SegmenterFactory | None = None,
        quit_on_close: bool = False,
    ) -> None:
        super().__init__()
        self._quit_on_close = quit_on_close
        self.ui_mode = "developer"
        self.settings = settings
        self.services = services or offline_services(settings.gestures)
        self._probe_cameras = probe_cameras
        self._resources = resource_monitor or ResourceMonitor()
        self._camera_state = CameraState.STOPPED
        self._session = 0
        self._last_resource_text = ""
        self._tick = 0

        self.setWindowTitle("Interactive Scrolling")
        self.resize(1360, 860)
        # Fits a 1366 x 768 laptop at 150 % scaling (about 910 x 510 logical pixels).
        self.setMinimumSize(860, 480)

        # UI responsiveness instrumentation (Integration Audit 003): a watchdog thread
        # attributes every UI stall to the running handler, GC and worker progress.
        self.stall_monitor = StallMonitor(on_stall=self._report_stall)
        self.bridge = PipelineBridge(self)
        # Brief 016A: the Computer Vision Engine owns the perception modules (camera, hand,
        # motion and gestures; optional face landmarks and segmentation on their own threads).
        self.cve = ComputerVisionEngine(
            listener=self.bridge,
            camera_factory=camera_factory,
            tracker_factory=tracker_factory,
            motion_settings=settings.motion,
            inference_max_width=settings.tracking.inference_max_width,
            gesture_engine=self.services.engine,
            on_gesture_event=self._on_gesture_event,
            progress=self.stall_monitor.worker_progress,
            segmenter_factory=segmenter_factory,
            face_factory=face_factory,
            on_face_result=lambda r: self.services.add_face(r.timestamp_ns / 1e9, r.value),
        )
        self.pipeline: VisionPipeline = self.cve.pipeline
        # Recognition diagnostics and the opt-in landmark recorder see every processed frame.
        self.pipeline.add_gesture_tap(self.services.gesture_tap)
        # Brief 015: research recording of a live session (off until started with consent).
        self.research = LiveResearchSession(self.research_folder())
        self.pipeline.add_processed_tap(self.research.observe)
        self.services.dispatcher.add_record_listener(self.research.on_action)
        self.services.dispatcher.add_mode_listener(self.research.on_mode)
        self.research_timer = QTimer(self)
        self.research_timer.setInterval(1000)
        self.research_timer.timeout.connect(self._research_tick)
        self._research_keys: list[GlobalHotkey] = []
        self._register_hotkeys = register_hotkey

        self.video = VideoView(settings.overlay)
        self.video.section = self.stall_monitor.section
        user_settings = self.services.user_settings
        self.video.set_appearance(user_settings.appearance)
        # Optional person segmentation (Broadcast transparency, Studio background removal) and
        # face landmarks (gaze, eye analytics, two effects): CVE modules that receive frames
        # only after hand tracking (read-only) and run only while a consumer needs them.
        self.segmenter: AuxiliaryWorker | None = self.cve.segmentation
        self.face_worker: AuxiliaryWorker | None = self.cve.face
        self.clown = ClownEffect()
        self.eyes = EyeOverlay()
        self.creator = CreatorOverlay(
            user_settings.creator, user_settings.appearance, self.segmenter
        )
        self.creator.want_segmentation = lambda wanted: self.cve.set_consumer(
            "segmentation", "broadcast", wanted
        )
        self.creator.mirrored = settings.mirror_preview
        # Brief 016A RGB hand feedback: one colour state for every view of the hands.
        self.hand_feedback = HandFeedback(reduced_motion=reduced_motion)
        self.hand_feedback.apply(user_settings.appearance)
        self.video.renderer.feedback = self.hand_feedback
        self.creator.renderer.feedback = self.hand_feedback
        self.creator.developer_requested.connect(lambda: self.set_ui_mode("developer"))
        self.creator.background_requested.connect(lambda: self.set_ui_mode("background"))
        self.creator.quit_requested.connect(self.close)
        self.creator.settings_changed.connect(
            lambda value: self.services.update_settings(creator=value)
        )
        self.creator.settings_requested.connect(self.open_broadcast_settings)
        self.video.extra_painters.append(self._paint_clown)
        self.creator.extra_painters.append(self._paint_clown)
        self.video.extra_painters.append(self._paint_eyes)
        self.creator.extra_painters.append(self._paint_eyes)
        self._update_face_worker()
        self.video.set_mirrored(settings.mirror_preview)
        self.video.renderer.trail_duration_s = settings.motion.trail_duration_s
        self.tracking_panel = TrackingPanel()
        self.motion_panel = MotionPanel()
        self.overlay_panel = OverlayPanel(settings.overlay, settings.mirror_preview)
        self.control_bar = ControlBar()
        self.control_bar.settings_requested.connect(self.open_gesture_settings)
        self.control_bar.practice_requested.connect(self.open_practice)
        self.control_bar.camera_settings_requested.connect(self.open_camera_settings)
        self.control_bar.layer_toggled.connect(self._toggle_layer)
        self.control_bar.set_layers(
            {
                "show_skeleton": settings.overlay.show_skeleton,
                "show_vectors": settings.overlay.show_vectors,
                "eyes": self.services.user_settings.effects.eye_overlay,
            }
        )
        self.gesture_panel = GesturePanel()
        self.history = GestureHistory()
        user = self.services.user_settings
        self.youtube_panel = YouTubePanel(user.pairing_token, user.bridge_port)
        self.today_panel = DailyReportPanel(user.analytics_enabled)
        self.performance_panel = PerformancePanel()
        self.coop_panel = TogetherPanel()
        # Brief 015: voice for Doomscroll Together (off until each person turns it on).
        self.voice = VoiceController(parent=self)
        self.services.on_voice = self.voice.on_session_message
        self.voice_panel = VoicePanel(self.voice)
        self.coop_panel.add_voice(self.voice_panel)
        # Brief 015.2 (M146): room text chat, in memory for the session only.
        from interactive_scrolling.ui.chat_panel import ChatController, ChatPanel

        self.chat = ChatController(parent=self)
        self.services.on_chat = self.chat.on_session_message
        self.chat_panel = ChatPanel(self.chat)
        self.coop_panel.add_voice(self.chat_panel)
        self.coop_panel.player_name = user.together.player_name or "Player 1"
        self.coop_panel.host_port = user.together.host_port
        self.coop_panel.renew_requested.connect(self._renew_invitation)
        self.coop_panel.host_requested.connect(self.host_coop)
        self.coop_panel.end_requested.connect(self.services.end_coop)
        self.coop_panel.approve_requested.connect(self._approve_guest)
        self.coop_panel.shared_control_changed.connect(self._set_shared_control)
        self.coop_panel.join_requested.connect(self.join_coop)
        self.coop_panel.leave_requested.connect(self.services.leave_coop)
        self.coop_panel.wrapped_requested.connect(self.open_duo_wrapped)
        self.coop_panel.join_signals.finished.connect(self._join_finished)
        self.visual_panel = VisualBehaviorPanel()
        self.visual_panel.calibrate_requested.connect(self.calibrate_eyes)
        self.visual_panel.settings_requested.connect(self.open_effects)
        # Device, resolution and frame-rate request (Settings, Camera). The camera request
        # widgets keep their historical names on the window.
        self.camera_form = CameraSettingsForm(settings.camera, self._probe_cameras is not None)
        self.camera_combo = self.camera_form.camera_combo
        self.resolution_combo = self.camera_form.resolution_combo
        self.scan_button = self.camera_form.scan_button
        self.scan_button.clicked.connect(self._scan_cameras)
        feed = self._preview_feed()
        self.preview = PreviewView(feed)
        self.preview.section = self.stall_monitor.section  # type: ignore[method-assign]
        appearance = user.appearance
        self.session_panel = SessionPanel(self.coop_panel, appearance.session_panel_expanded)
        self.session_panel.expanded_changed.connect(self._session_panel_toggled)
        # Brief 011: passive gaze over the Short (needs the preview and camera widgets).
        self.gaze_ui = GazeController(self)
        self._update_face_worker()  # a saved gaze view or sharing also needs the face worker
        self.session_panel.browser.setup_requested.connect(self.open_browser_setup)
        self.session_panel.browser.stop_preview_requested.connect(self.stop_preview)
        self.session_panel.today.report_requested.connect(self.open_report)
        self._dialogs: dict[str, QDialog] = {}

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_top_bar())
        # Brief 012: the solo workspace and the Doomscroll Studio workspace share the body.
        self.body_stack = QStackedWidget()
        self.body_stack.addWidget(self._build_body())
        self.studio = StudioController(self)
        self.body_stack.addWidget(self.studio.workspace)
        root.addWidget(self.body_stack, 1)
        root.addWidget(self._build_console())
        self.setCentralWidget(central)
        self.coop_panel.studio_requested.connect(self.open_studio)
        self.coop_panel.feed_sharing_changed.connect(self.services.set_feed_sharing)
        self.coop_panel.watch_requested.connect(self.open_shared_feed)
        self.shared_feed_window = None
        self.video.set_minimal(True)
        self._layout_timer = QTimer(self)
        self._layout_timer.setSingleShot(True)
        self._layout_timer.setInterval(400)
        self._layout_timer.timeout.connect(self._save_layout)
        self._layout_timer.timeout.connect(self._fit_rows)
        # Shorts commands may go to the previewed tab only while this app is in front.
        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._on_application_state)
        self.preview_timer = QTimer(self)
        self.preview_timer.setInterval(15)
        self.preview_timer.timeout.connect(self._refresh_preview)
        self.preview_timer.start()

        # Always queued: pipeline notifications may be emitted on the UI thread while the
        # pipeline holds its state lock; queuing keeps slots out of that critical section.
        queued = Qt.ConnectionType.QueuedConnection
        self.bridge.frame_ready.connect(self._on_frame_ready, queued)
        self.bridge.camera_state_changed.connect(self._on_camera_state, queued)
        self.bridge.tracker_state_changed.connect(self._on_tracker_state, queued)
        self.overlay_panel.changed.connect(self.video.update)
        self.overlay_panel.mirror_changed.connect(self._on_mirror_changed)

        self._control_signals = _ControlSignals()
        self._control_signals.record.connect(self._on_record, queued)
        self._control_signals.mode.connect(self._on_mode_changed, queued)
        self.services.dispatcher.add_record_listener(self._control_signals.record.emit)
        self.services.dispatcher.add_mode_listener(self._control_signals.mode.emit)
        self.creator.set_control_mode(self.services.dispatcher.mode)
        self.control_bar.mode_requested.connect(self.set_control_mode)
        self.control_bar.disable_requested.connect(self.emergency_disable)
        self.gesture_panel.settings_requested.connect(self.open_gesture_settings)
        self.gesture_panel.diagnostics_requested.connect(self.copy_diagnostics)
        self.gesture_panel.practice_requested.connect(self.open_practice)
        self.today_panel.enabled_changed.connect(self.services.set_analytics_enabled)
        self.today_panel.clear_requested.connect(self._clear_statistics)
        self.today_panel.pause_toggled.connect(self.services.pause_scrolling)
        self.today_panel.settings_requested.connect(self.open_wellbeing)
        self.today_panel.wrapped_requested.connect(self.open_wrapped)
        self.services.notice_listeners.append(self._control_signals.notice.emit)
        # Brief 011: a friend's gaze arrives on the network thread; drawn on the UI thread.
        self.services.on_remote_gaze = self._control_signals.gaze.emit
        self.services.on_remote_gaze_clear = self._control_signals.gaze_clear.emit
        self._control_signals.gaze.connect(
            lambda name, u, v, inside: self.gaze_ui.remote(name, u, v, inside, 0.0), queued
        )
        self._control_signals.gaze_clear.connect(lambda: self.gaze_ui.clear_remote(), queued)
        self._control_signals.notice.connect(self._on_notice, queued)
        self.escape_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.escape_shortcut.activated.connect(self.emergency_disable)
        self.hotkey = GlobalHotkey(self.emergency_disable)
        if register_hotkey and self.hotkey.register():
            QCoreApplication.instance().installNativeEventFilter(self.hotkey)
        self.control_bar.set_hotkey_hint(self.hotkey.label)
        self.tray = TrayController(self.hotkey.label, self)
        self.tray.start_camera.connect(self.start_camera)
        self.tray.stop_camera.connect(self.stop_camera)
        self.tray.disable_control.connect(self.emergency_disable)
        self.tray.mode_requested.connect(self.set_ui_mode)
        self.tray.quit_requested.connect(self.close)
        self.tray.broadcast_settings_requested.connect(self.open_broadcast_settings)
        self.tray.show()

        self.log_handler = QtLogHandler()
        self.log_handler.emitter.record.connect(self._append_log)
        package_logger = logging.getLogger("interactive_scrolling")
        package_logger.addHandler(self.log_handler)
        # The activity log always shows INFO events, independent of console verbosity
        # (console handlers keep their own level, see app.configure_logging).
        if package_logger.getEffectiveLevel() > logging.INFO:
            package_logger.setLevel(logging.INFO)

        self._probe_signals = _ProbeSignals()
        self._probe_signals.finished.connect(self._on_probe_finished)

        self.diagnostics_timer = QTimer(self)
        self.diagnostics_timer.setInterval(250)
        self.diagnostics_timer.timeout.connect(self._update_diagnostics)
        self.diagnostics_timer.start()
        self._update_diagnostics()
        self.status_timer = QTimer(self)
        self.status_timer.setInterval(500)
        self.status_timer.timeout.connect(self._update_control_status)
        self.status_timer.start()
        self._stats_tick = 0
        self._update_control_status()

        self.heartbeat_timer = QTimer(self)
        self.heartbeat_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.heartbeat_timer.setInterval(50)
        self.heartbeat_timer.timeout.connect(self.stall_monitor.beat)
        self.heartbeat_timer.start()
        self.stall_monitor.start()

        self.settings_window = SettingsWindow(self)
        self.set_focus_view(appearance.focus_view, save=False)
        app = QApplication.instance()
        active = theme.is_active()
        if app is not None and (
            (active and theme.tokens().name != appearance.theme)
            or (not active and appearance.theme != theme.DEFAULT_THEME)
        ):
            theme.set_theme(app, appearance.theme, first=self)
        # Themes are applied per window (child dialogs follow their parent).
        for widget in (self, self.creator, self.tray.menu, self.settings_window):
            theme.register(widget)
        self.services.start_activity()
        self._apply_camera_state(CameraState.STOPPED)
        log.info("interactive_scrolling %s started. All processing runs locally.", __version__)
        self.pipeline.launch()

    # ------------------------------------------------------------------ layout

    def _build_top_bar(self) -> QWidget:
        """Product name, camera state, theme, Studio / Broadcast, Settings and Start / Stop
        camera. Everything else is in Settings, the side panels or the console."""
        bar = QFrame()
        bar.setObjectName("topBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 8, 18, 8)
        layout.setSpacing(8)
        brand = self._brand = QLabel("Interactive Scrolling")
        brand.setObjectName("brand")
        layout.addWidget(brand)
        self.version_label = QLabel(f"{release_stage(__version__)} {__version__}")
        self.version_label.setObjectName("version")
        self.version_label.setToolTip("Beta version. All processing runs on this computer.")
        layout.addWidget(self.version_label)
        layout.addSpacing(18)
        # Brief 015.2 (CP 144.2, UI 2.0): workspace navigation on the left, display preferences
        # (theme, Studio / Broadcast) on the right. Switching never changes Off / Test / Live.
        self.workspace_control = WorkspaceTabs()
        self.workspace_control.selected.connect(lambda name: self.set_workspace(str(name)))
        layout.addWidget(self.workspace_control)
        layout.addSpacing(14)
        self.status_pill = QLabel()
        self.status_pill.setObjectName("cameraStatus")
        layout.addWidget(self.status_pill)
        # Brief 015: always visible while raw camera video is being recorded for research.
        self.research_label = QLabel()
        self.research_label.setObjectName("researchRecording")
        self.research_label.setStyleSheet("color: #ff453a; font-weight: 700; padding: 0 10px;")
        self.research_label.setVisible(False)
        layout.addWidget(self.research_label)
        layout.addStretch(1)

        # Brief 012: the Director-approved sliding toggle, Black - Gray - White.
        self.theme_control = theme_toggle()
        self.theme_control.set_value(self.services.user_settings.appearance.theme, animate=False)
        self.theme_control.selected.connect(lambda name: self.set_theme(str(name)))
        layout.addWidget(self.theme_control)
        layout.addSpacing(4)
        self.mode_control = SegmentedControl(list(PRESENTATION))
        self.mode_control.setAccessibleName("Presentation mode")
        self.mode_control.selected.connect(lambda mode: self.set_ui_mode(str(mode)))
        self.mode_buttons: dict[str, QPushButton] = dict(self.mode_control.buttons)  # type: ignore[arg-type]
        self.mode_control.set_value("developer")
        self.creator_button = self.mode_buttons["creator"]
        layout.addWidget(self.mode_control)
        layout.addSpacing(4)
        self.settings_button = QPushButton("Settings")
        self.settings_button.setObjectName("flatButton")
        self.settings_button.setToolTip(
            "All options: appearance, camera, gestures, eyes, effects, "
            "Broadcast, browser, Doomscroll Together, statistics"
        )
        self.settings_button.clicked.connect(lambda: self.open_settings())
        layout.addWidget(self.settings_button)
        self.start_button = QPushButton("Start camera")
        self.start_button.setObjectName("primaryButton")
        self.start_button.setMinimumWidth(118)
        self.start_button.clicked.connect(self._toggle_camera)
        layout.addWidget(self.start_button)
        self._top_bar = bar
        return bar

    def _build_body(self) -> QWidget:
        # ---- left: camera and gesture control
        left = QWidget()
        left.setObjectName("leftPanel")
        column = QVBoxLayout(left)
        column.setContentsMargins(18, 14, 14, 14)
        column.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(self._column_title("Your camera"))
        header.addStretch(1)
        self.hand_state = QLabel("")
        self.hand_state.setObjectName("dimHint")
        header.addWidget(self.hand_state)
        column.addLayout(header)
        column.addWidget(self.video)
        self.session_block = QWidget()
        block = QHBoxLayout(self.session_block)
        block.setContentsMargins(0, 4, 0, 2)
        caption = QLabel("Session time")
        caption.setObjectName("sectionTitle")
        caption.setToolTip("Scrolling time in the current scrolling session")
        block.addWidget(caption, 0, Qt.AlignmentFlag.AlignBottom)
        block.addStretch(1)
        self.session_clock = QLabel("0:00")
        self.session_clock.setObjectName("sessionClock")
        block.addWidget(self.session_clock)
        column.addWidget(self.session_block)
        line = QFrame()
        line.setObjectName("separator")
        column.addWidget(line)
        column.addWidget(self.control_bar)
        column.addStretch(1)
        self.left_scroll = QScrollArea()
        self.left_scroll.setWidget(left)
        self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # The emergency stop sits below the scrolling part: always visible, whatever the
        # window height (Brief 010 review: on short windows it scrolled out of view).
        self.left_column = QWidget()
        self.left_column.setObjectName("leftPanel")
        stack = QVBoxLayout(self.left_column)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        stack.addWidget(self.left_scroll, 1)
        stop_row = QHBoxLayout()
        stop_row.setContentsMargins(18, 6, 14, 12)
        stop_row.addWidget(self.control_bar.disable_button)
        stack.addLayout(stop_row)
        self.left_column.setMinimumWidth(LEFT_MIN_WIDTH)
        self.left_column.setMaximumWidth(LEFT_MAX_WIDTH)
        self._left_panel = left
        self.video.installEventFilter(self)

        # ---- centre: the live Short
        cinema = QWidget()
        cinema.setObjectName("cinema")
        stage = QVBoxLayout(cinema)
        stage.setContentsMargins(20, 16, 20, 10)
        stage.setSpacing(8)
        stage.addWidget(self.preview, 1)
        row = QHBoxLayout()
        self.preview_dot = QLabel("●")
        self.preview_dot.setObjectName("statusDot")
        row.addWidget(self.preview_dot)
        self.preview_info = ElidedLabel("")
        self.preview_info.setObjectName("hint")
        row.addWidget(self.preview_info, 1)
        # Brief 015 (M124): the Short's speed in the browser, YouTube's own speeds only.
        self.speed_combo = QComboBox()
        self.speed_combo.setAccessibleName("Playback speed")
        for rate in PLAYBACK_RATES:
            self.speed_combo.addItem(f"{rate:g}x", rate)
        self.speed_combo.setCurrentIndex(PLAYBACK_RATES.index(1.0))
        self.speed_combo.setToolTip("Speed of the Short in your browser")
        self.speed_combo.activated.connect(self._speed_chosen)
        self._desired_rate = 1.0
        self._rate_applied_for: str | None = None
        self.speed_done.connect(self._speed_result)
        row.addWidget(self.speed_combo)
        # Brief 015.2 (M141): Auto Scroll and Refresh, through the action router.
        self.auto_scroll_button = QPushButton("Auto Scroll")
        self.auto_scroll_button.setObjectName("flatButton")
        self.auto_scroll_button.setCheckable(True)
        self.auto_scroll_button.setAccessibleName("Auto Scroll")
        self.auto_scroll_button.clicked.connect(
            lambda on: self.services.auto_scroll.set_enabled(on, "button")
        )
        row.addWidget(self.auto_scroll_button)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("flatButton")
        self.refresh_button.setAccessibleName("Refresh the Short")
        self.refresh_button.setToolTip("Reload the Short's page in your browser")
        self.refresh_button.clicked.connect(self._refresh_clicked)
        row.addWidget(self.refresh_button)
        # UI 2.0 (progressive disclosure): while your microphone is on, mute / unmute it here.
        # Turning the microphone on stays in the Together panel, with its confirmation.
        self.mic_button = QPushButton("Mute")
        self.mic_button.setObjectName("flatButton")
        self.mic_button.setCheckable(True)
        self.mic_button.setAccessibleName("Mute your microphone")
        self.mic_button.setToolTip("Your microphone is on. Mute it without leaving voice.")
        self.mic_button.clicked.connect(self.voice.set_mute)
        self.mic_button.setVisible(False)
        row.addWidget(self.mic_button)
        self.voice.changed.connect(self._follow_mic_button)
        self.services.router.add_outcome_listener(self.outcome.emit)
        # Brief 015.2 (M143): the user's own memes, GIFs and sounds, on confirmed results only.
        from interactive_scrolling.effects.custom import EffectStore
        from interactive_scrolling.ui.effect_player import EffectPlayer

        self.effect_store = EffectStore.load(self._data_folder() / "effects")
        self.effect_player = EffectPlayer(self.effect_store, self.preview)
        self.outcome.connect(self.effect_player.on_outcome)
        self.services.auto_scroll.add_listener(self.auto_scroll_changed.emit)
        self.outcome.connect(self._on_outcome)
        self.auto_scroll_changed.connect(self._show_auto_scroll)
        self._show_auto_scroll()
        self.focus_button = QPushButton("Focus view")
        self.focus_button.setObjectName("flatButton")
        self.focus_button.setCheckable(True)
        self.focus_button.setToolTip("Show only the camera, the Short and gesture control")
        self.focus_button.toggled.connect(self.set_focus_view)
        row.addWidget(self.focus_button)
        self._paint_icons()
        stage.addLayout(row)
        self._strip_row = row
        cinema.setMinimumWidth(CINEMA_MIN_WIDTH)
        self.cinema = cinema
        # Compatibility: the Short column was called Now playing before Brief 010.
        self.now_playing = cinema

        # ---- the splitter: camera | Short | Your session
        self.workspace = QSplitter(Qt.Orientation.Horizontal)
        self.workspace.setObjectName("workspace")
        self.workspace.setChildrenCollapsible(False)
        self.workspace.setHandleWidth(1)
        self.workspace.addWidget(self.left_column)
        # Brief 015.2 (M144): the centre shows the Short (Doomscroll) or Watch Studio.
        from interactive_scrolling.ui.watch_panel import WatchPanel
        from interactive_scrolling.watch.controller import WatchController

        self.watch = WatchController(parent=self)
        self.services.on_watch = self.watch.on_session_message
        self.watch_panel = WatchPanel(self.watch)
        from interactive_scrolling.ui.responsive import CurrentPageStack

        self.center = CurrentPageStack()
        self.center.addWidget(cinema)
        # The panel scrolls rather than squeezing its content (UI 2.0 review at 200 %).
        self.watch_scroll = QScrollArea()
        self.watch_scroll.setWidgetResizable(True)
        self.watch_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.watch_scroll.setWidget(self.watch_panel)
        self.center.addWidget(self.watch_scroll)
        self.workspace.addWidget(self.center)
        self.workspace_name = "doomscroll"
        self._ui_call.connect(lambda job: job())
        for watch_action in (
            ActionType.WATCH_NEXT,
            ActionType.WATCH_PREVIOUS,
            ActionType.WATCH_SEEK_FORWARD,
            ActionType.WATCH_SEEK_BACK,
            ActionType.WATCH_TOGGLE_PLAYBACK,
        ):
            self.services.router.register_app_handler(
                watch_action,
                lambda source, a=watch_action: self._on_ui(lambda: self.watch.control(a, source)),
            )
        self.workspace.addWidget(self.session_panel)
        self.workspace.setStretchFactor(0, 0)
        self.workspace.setStretchFactor(1, 1)
        self.workspace.setStretchFactor(2, 0)
        self.workspace.splitterMoved.connect(lambda *_: self._layout_timer.start())
        self._apply_panel_widths()
        return self.workspace

    def eventFilter(self, watched, event) -> bool:  # type: ignore[no-untyped-def]
        # The camera keeps its picture's shape at the width of the left panel.
        if watched is self.video and event.type() == QEvent.Type.Resize:
            self._fit_camera()
        return super().eventFilter(watched, event)

    @staticmethod
    def _column_title(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    def _camera_aspect(self) -> float:
        frame = self.video.frame
        if frame is not None:
            h, w = frame.image_rgb.shape[:2]
            return w / max(1, h)
        width, height = self.resolution_combo.currentData()
        return width / max(1, height)

    def _fit_camera(self) -> None:
        """The camera view is as wide as the panel and as tall as the picture's aspect needs
        (no cropping: the whole image, hands at the edges included, stays visible)."""
        left = getattr(self, "_left_panel", None)
        if left is None:
            return
        width = max(200, self.video.width())
        height = round(width / self._camera_aspect())
        if self.video.height() != height:
            self.video.setFixedHeight(max(150, height))
            self.video.setMinimumWidth(200)

    def _apply_panel_widths(self) -> None:
        a = self.services.user_settings.appearance
        width = max(1, self.workspace.width())
        # Default widths shrink with narrow windows so the Short keeps the centre (a laptop at
        # 150 %); widths the user dragged are kept as they are.
        left_default = min(LEFT_DEFAULT_WIDTH, int(width * 0.27))
        right_default = min(SESSION_DEFAULT_WIDTH, int(width * 0.26))
        left = min(LEFT_MAX_WIDTH, max(LEFT_MIN_WIDTH, a.left_panel_width or left_default))
        if self.session_panel.expanded:
            right = a.session_panel_width or right_default
            right = min(SESSION_MAX_WIDTH, max(SESSION_MIN_WIDTH, right))
        else:
            right = STRIP_WIDTH
        total = max(self.workspace.width(), left + right + CINEMA_MIN_WIDTH)
        self.workspace.setSizes([left, total - left - right, right])
        handle = self.workspace.handle(2)
        if handle is not None:
            handle.setEnabled(self.session_panel.expanded)

    def _save_layout(self) -> None:
        sizes = self.workspace.sizes()
        if len(sizes) != 3 or not self.isVisible():
            return
        a = self.services.user_settings.appearance
        changes: dict[str, object] = {}
        if not a.focus_view and self.left_column.isVisible() and sizes[0] != a.left_panel_width:
            changes["left_panel_width"] = sizes[0]
        expanded = self.session_panel.expanded and self.session_panel.isVisible()
        if expanded and sizes[2] != a.session_panel_width:
            changes["session_panel_width"] = sizes[2]
        if changes:
            self.services.update_settings(appearance=replace(a, **changes))

    def reset_layout(self) -> None:
        """Default widths, Your session expanded, diagnostics collapsed, Focus view off."""
        a = self.services.user_settings.appearance
        self.services.update_settings(
            appearance=replace(
                a,
                left_panel_width=0,
                session_panel_width=0,
                session_panel_expanded=True,
                console_expanded=False,
                focus_view=False,
            )
        )
        self.set_focus_view(False, save=False)
        self.session_panel.set_expanded(True, notify=False)
        self.console.set_expanded(False, notify=False)
        self._apply_panel_widths()
        self.settings_window.refresh()
        log.info("Layout restored to the default.")

    def set_session_panel_expanded(self, expanded: bool) -> None:
        if self.session_panel.expanded != expanded:
            self.session_panel.set_expanded(expanded)
        elif expanded and self.focus_view:
            self.set_focus_view(False)

    def _session_panel_toggled(self, expanded: bool) -> None:
        """Collapsing only hides widgets: Together, its permissions and the preview go on."""
        a = self.services.user_settings.appearance
        if a.session_panel_expanded != expanded:
            self.services.update_settings(appearance=replace(a, session_panel_expanded=expanded))
        self._apply_panel_widths()
        self.settings_window.refresh()

    def set_console_expanded(self, expanded: bool) -> None:
        self.console.set_expanded(expanded)

    focus_view = False

    def set_focus_view(self, on: bool, save: bool = True) -> None:
        """Focus view: camera, Short and gesture control only. A layout preference, not a
        mode: nothing stops; Stop gesture control stays visible."""
        on = bool(on)
        self.focus_view = on
        self.session_panel.setVisible(not on)
        self.console.setVisible(not on)
        self.session_block.setVisible(not on)
        for widget in self.control_bar.secondary_widgets():
            widget.setVisible(not on)
        if self.focus_button.isChecked() != on:
            self.focus_button.blockSignals(True)
            self.focus_button.setChecked(on)
            self.focus_button.blockSignals(False)
        self.focus_button.setText("Exit focus view" if on else "Focus view")
        self._paint_icons()
        a = self.services.user_settings.appearance
        if save and a.focus_view != on:
            self.services.update_settings(appearance=replace(a, focus_view=on))
        settings_window = getattr(self, "settings_window", None)
        if settings_window is not None:
            settings_window.refresh()

    def open_studio(self) -> bool:
        """Open the Doomscroll Studio workspace (a session with an approved friend)."""
        if not self.studio.available():
            self.show_notice("Doomscroll Studio opens once your friend is connected and let in.")
            return False
        return self.studio.open()

    def set_theme(self, name: str) -> None:
        """Switch the theme at runtime. Only styles change: the camera, models, gesture
        control, browser capture and Doomscroll Together are not touched."""
        if name not in theme.THEMES:
            return
        app = QApplication.instance()
        with self.stall_monitor.section("theme switch"):
            if app is not None:
                theme.set_theme(app, name, first=self)
            a = self.services.user_settings.appearance
            if a.theme != name:
                self.services.update_settings(appearance=replace(a, theme=name))
            self.theme_control.set_value(name)
            self.studio.workspace.theme_control.set_value(name)
            self._paint_icons()
            self.creator.update()
            settings_window = getattr(self, "settings_window", None)
            if settings_window is not None:
                settings_window.refresh()
        log.info("Theme: %s", name)

    def _follow_mic_button(self) -> None:
        v = self.voice
        self.mic_button.setVisible(bool(v.voice_on and v.mic_on))
        self.mic_button.setChecked(v.muted)
        self.mic_button.setText("Unmute" if v.muted else "Mute")
        self.mic_button.setAccessibleName(
            "Unmute your microphone" if v.muted else "Mute your microphone"
        )
        self._paint_icons()

    def _paint_icons(self) -> None:
        """UI 2.0: the app's own line icons, in the current theme's colours."""
        from interactive_scrolling.ui import icons

        t = theme.THEMES.get(self.services.user_settings.appearance.theme)
        if t is None or not hasattr(self, "workspace_control"):
            return
        self.workspace_control.apply_theme(t.text_muted, t.accent)
        if hasattr(self, "watch_panel"):
            self.watch_panel.apply_theme(t.text_muted, t.on_accent)
        for attr, name in (
            ("auto_scroll_button", "auto_scroll"),
            ("refresh_button", "refresh"),
            ("focus_button", "focus"),
            ("mic_button", "mic_off" if self.voice.muted else "mic"),
        ):
            button = getattr(self, attr, None)
            if button is None:
                continue
            button.setIcon(icons.icon(name, t.accent if button.isChecked() else t.text_muted))
        self._fit_rows()

    def _fit_rows(self) -> None:
        """UI 2.0: at high scaling or in narrow windows, the top bar and the strip under the
        Short compact step by step instead of cutting words (``ui/responsive.py``)."""
        from interactive_scrolling.ui.responsive import fit_row

        bar = getattr(self, "_top_bar", None)
        row = getattr(self, "_strip_row", None)
        if bar is None or row is None or not hasattr(self, "mic_button"):
            return
        # These may shrink (their text-width minimum would otherwise set the window's minimum):
        # fit_row hides or compacts them before they could be cut.
        for widget, least in (
            (self.version_label, 1),
            (self._brand, 1),
            *((b, 34) for b in self.workspace_control.buttons.values()),
        ):
            widget.setMinimumWidth(least)
        fit_row(
            bar.layout(),
            bar.width(),
            [
                ([self.version_label], []),
                ([], list(self.workspace_control.buttons.values())),
                ([self._brand], []),
            ],
        )
        strip = [self.auto_scroll_button, self.refresh_button, self.mic_button, self.focus_button]
        for b in strip:
            b.setMinimumWidth(36)  # may shrink to its icon; fit_row then hides the text
        fit_row(row, self.cinema.contentsRect().width() - 2 * 8, [([], strip)])

    def _toggle_layer(self, field: str, on: bool) -> None:
        """Tracking-layer shortcut under the camera (the same options as Settings)."""
        if field == "eyes":
            self.set_eye_overlay(on)
            return
        box = self.overlay_panel.checkboxes.get(field)
        if box is not None and box.isChecked() != on:
            box.setChecked(on)  # updates OverlaySettings and repaints the view
        self.settings_window.refresh()

    def _build_console(self) -> QWidget:
        self.capture_fps_label = QLabel()
        self.processing_fps_label = QLabel()
        self.display_fps_label = QLabel()
        self.latency_label = QLabel()
        self.dropped_label = QLabel()
        self.resources_label = QLabel()
        self.stalls_label = QLabel()
        # In order of importance: narrow windows drop the last figures first.
        labels = [
            (self.capture_fps_label, "Frames per second delivered by the camera"),
            (self.latency_label, "Capture-to-result processing latency: mean / 95th percentile"),
            (self.resources_label, "Process CPU (share of all logical cores) and resident memory"),
            (self.processing_fps_label, "Frames per second through inference and motion analysis"),
            (self.display_fps_label, "Frames per second painted on screen"),
            (self.dropped_label, "Outdated frames skipped so latency cannot accumulate"),
            (
                self.stalls_label,
                f"Times the window did not respond for more than "
                f"{self.stall_monitor.threshold_ms:.0f} ms (measured by a watchdog thread)",
            ),
        ]
        for label, tip in labels:
            label.setToolTip(tip)
        self.camera_details = QLabel()
        self.eye_details = QLabel()
        for label in (self.camera_details, self.eye_details):
            label.setObjectName("consoleText")
            label.setFont(theme.mono_font(8.5))
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.connection_details = QLabel()
        self.connection_details.setObjectName("hint")
        self.connection_details.setWordWrap(True)
        self.connection_details.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.console = DiagnosticsConsole(
            [label for label, _ in labels],
            self.history,
            self.gesture_panel,
            [self.performance_panel],
            [self.connection_details],
            expanded=self.services.user_settings.appearance.console_expanded,
            camera=[self.camera_details],
            eyes=[self.eye_details],
            tracking=[self.tracking_panel, self.motion_panel],
        )
        self.activity_log = self.console.activity_log
        self.console.copy_requested.connect(self.copy_diagnostics)
        self.console.expanded_changed.connect(self._console_toggled)
        return self.console

    def _console_toggled(self, expanded: bool) -> None:
        appearance = self.services.user_settings.appearance
        if appearance.console_expanded != expanded:
            self.services.update_settings(appearance=replace(appearance, console_expanded=expanded))
        settings_window = getattr(self, "settings_window", None)
        if settings_window is not None:
            settings_window.refresh()

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._fit_rows()
        # The expanded console takes at most about a third of a short window.
        self.console.set_expanded_height(max(150, min(260, int(self.height() * 0.33))))
        a = self.services.user_settings.appearance
        if not a.left_panel_width or not a.session_panel_width:
            QTimer.singleShot(0, self._apply_panel_widths)

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().showEvent(event)
        QTimer.singleShot(0, self._fit_camera)
        # No control starts with keyboard focus: a focus ring on the first segment looked like
        # a second selected theme. Tab still reaches every control.
        central = self.centralWidget()
        if central is not None and QApplication.focusWidget() is None:
            central.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            central.setFocus(Qt.FocusReason.OtherFocusReason)

    # ------------------------------------------------------------------ dialogs

    def _dialog(self, key: str, factory: Callable[[], QDialog]) -> QDialog:
        dialog = self._dialogs.get(key)
        if dialog is None:
            dialog = factory()
            self._dialogs[key] = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def open_settings(self, page: str = "general") -> None:
        self.settings_window.open_page(page)

    def open_camera_settings(self) -> None:
        self.open_settings("camera")

    def open_browser_setup(self) -> None:
        self.open_settings("browser")

    def open_report(self) -> None:
        self._dialog(
            "report",
            lambda: PanelDialog("Today", [self.today_panel, self.visual_panel], self),
        )

    def open_broadcast_settings(self) -> None:
        self.open_settings("broadcast")

    def apply_creator(self, settings) -> None:  # type: ignore[no-untyped-def]
        self.creator.apply_settings(settings)
        self.services.update_settings(creator=settings)

    _apply_creator = apply_creator

    def apply_effects(self, effects) -> None:  # type: ignore[no-untyped-def]
        self.services.apply_effects(effects)
        self._update_face_worker()
        self.gaze_ui.apply_settings()
        self.control_bar.set_layers({"eyes": effects.eye_overlay})
        if effects.clown_preview_stage is not None:
            self.clown.jump_to_stage(effects.clown_preview_stage)

    _apply_effects = apply_effects

    def apply_appearance(self, appearance) -> None:  # type: ignore[no-untyped-def]
        self.hand_feedback.apply(appearance)
        self.video.set_appearance(appearance)
        self.creator.set_appearance(appearance)
        self.services.update_settings(appearance=appearance)

    def apply_gesture_settings(self, settings, mapping) -> None:  # type: ignore[no-untyped-def]
        self.services.apply_gesture_settings(settings)
        self.services.apply_mapping(mapping)
        log.info("Gesture settings saved.")

    def apply_together(self, settings: TogetherSettings) -> None:
        self.services.update_settings(together=settings)
        self.coop_panel.player_name = settings.player_name or "Player 1"
        self.coop_panel.host_port = settings.host_port

    def set_analytics_enabled(self, enabled: bool) -> None:
        self.services.set_analytics_enabled(enabled)
        box = self.today_panel.enabled
        if box.isChecked() != enabled:
            box.blockSignals(True)
            box.setChecked(enabled)
            box.blockSignals(False)

    def show_notice(self, text: str) -> None:
        self.control_bar.set_last(text)

    def stop_preview(self) -> None:
        controller = self.services.controller
        bridge = getattr(controller, "bridge", None)
        if bridge is not None and bridge.stop_preview():
            log.info("Live preview stopped from the app.")

    def _preview_feed(self):  # type: ignore[no-untyped-def]
        controller = self.services.controller
        bridge = getattr(controller, "bridge", None)
        return getattr(bridge, "preview", None)

    def _refresh_preview(self) -> None:
        if self.preview.isVisible() and self.isVisible():
            with self.stall_monitor.section("preview"):
                self.preview.refresh()

    def _on_application_state(self, state) -> None:  # type: ignore[no-untyped-def]
        controller = self.services.controller
        if controller is not None and hasattr(controller, "app_in_front"):
            controller.app_in_front = state == Qt.ApplicationState.ApplicationActive

    # ------------------------------------------------------------------ camera control

    def requested_camera_settings(self) -> CameraSettings:
        width, height = self.resolution_combo.currentData()
        base = self.settings.camera
        return CameraSettings(
            index=int(self.camera_combo.currentData()),
            width=width,
            height=height,
            fps=int(self.camera_form.fps_combo.currentData()),
            backend=base.backend,
        )

    def start_camera(self) -> bool:
        return self.pipeline.start_camera(self.requested_camera_settings())

    def stop_camera(self) -> None:
        self.pipeline.stop_camera()

    def _toggle_camera(self) -> None:
        if self._camera_state in (CameraState.RUNNING, CameraState.STARTING):
            self.stop_camera()
        elif not self.start_camera():
            log.warning("Camera is busy; try again in a moment.")

    def _on_camera_state(self, state: CameraState, message: str, session: int) -> None:
        self._session = session
        self._apply_camera_state(state)
        if state is CameraState.ERROR:
            log.error(message)
            if self.research.active:
                self.stop_research_recording("camera error")
            self.video.clear(f"Camera error\n\n{message}")
            self.creator.clear()
        elif state is CameraState.STOPPED:
            log.info(message)
            if self.research.active:
                self.stop_research_recording("camera stopped")
            self.video.clear("Camera is off.\n\nPress Start camera to begin.")
            self.creator.clear()
        elif state is CameraState.STARTING:
            log.info(message)
            self.video.clear(message)
        elif state is CameraState.RUNNING:
            log.info(message)

    def _apply_camera_state(self, state: CameraState) -> None:
        self._camera_state = state
        running = state in (CameraState.RUNNING, CameraState.STARTING)
        self.status_pill.setText(
            {
                CameraState.STOPPED: "●  Camera off",
                CameraState.STARTING: "●  Camera starting",
                CameraState.RUNNING: "●  Camera on",
                CameraState.STOPPING: "●  Camera stopping",
                CameraState.ERROR: "●  Camera error",
            }[state]
        )
        self.status_pill.setProperty("state", state.value)
        self.start_button.setText("Stop camera" if running else "Start camera")
        self.tray.update_state(
            state in (CameraState.RUNNING, CameraState.STARTING), self.services.dispatcher.mode
        )
        self.start_button.setProperty("running", running)
        self.start_button.setEnabled(state is not CameraState.STOPPING)
        idle = state in (CameraState.STOPPED, CameraState.ERROR)
        self.camera_form.set_idle(idle, self._probe_cameras is not None)
        for widget in (self.status_pill, self.start_button):
            repolish(widget)
        if not running:
            self.tracking_panel.update_tracking(None)
            self.motion_panel.update_motion(None, self.video.mirrored)

    def _on_tracker_state(self, state: TrackerState, message: str) -> None:
        self.tracking_panel.set_tracker_state(state, message)
        if state is TrackerState.UNAVAILABLE:
            log.error("Hand tracking unavailable: %s", message)
            self.video.set_status_text("TRACKING UNAVAILABLE")
        elif state is TrackerState.LOADING:
            self.video.set_status_text("LOADING MODEL")
        else:
            self.video.set_status_text("")
            if state is TrackerState.READY:
                log.info(message)

    def _on_frame_ready(self) -> None:
        with self.stall_monitor.section("frame update"):
            self._show_frame()

    def _show_frame(self) -> None:
        frame = self.bridge.take_latest()
        if frame is None:
            return
        # Discard frames from a stopped session so no stale image or landmarks remain.
        if frame.session != self._session or self._camera_state is not CameraState.RUNNING:
            return
        self._update_clown(frame)
        self.gaze_ui.on_frame(frame)
        self.video.set_frame(frame)
        self.studio.on_frame(frame)
        if self.creator.isVisible():
            self.creator.show_frame(frame)
        if self.console.showing:
            # Detail panels only while the console shows them (no hidden widget updates).
            self.tracking_panel.update_tracking(frame.tracking)
            self.motion_panel.update_motion(frame, self.video.mirrored)
            enabled = self.services.dispatcher.mode is not ControlMode.TRACKING_ONLY
            self.gesture_panel.show_frame(frame.gestures, enabled)
        practice = getattr(self, "practice_dialog", None)
        if practice is not None and practice.isVisible():
            practice.show_frame(frame)

    def _on_mirror_changed(self, mirrored: bool) -> None:
        self.settings.mirror_preview = mirrored
        self.video.set_mirrored(mirrored)
        self.creator.mirrored = mirrored
        if self.video.frame is not None:
            self.motion_panel.update_motion(self.video.frame, mirrored)

    # ------------------------------------------------------------------ gesture control

    def set_control_mode(self, mode: ControlMode) -> None:
        """Switch Tracking only / Gesture test / Live control (deliberate user action)."""
        self.services.dispatcher.set_mode(mode)
        self.control_bar.set_mode(self.services.dispatcher.mode)

    def emergency_disable(self) -> None:
        # Auto Scroll does not depend on the gesture mode, so the stop always reaches it
        # (Brief 015.2: with gestures off it would otherwise keep advancing).
        self.services.auto_scroll.emergency_off("emergency stop")
        if self.services.dispatcher.mode is not ControlMode.TRACKING_ONLY:
            self.services.dispatcher.emergency_disable()
        self.control_bar.set_mode(ControlMode.TRACKING_ONLY)

    def _on_mode_changed(self, old: ControlMode, new: ControlMode, reason: str) -> None:
        self.pipeline.set_gestures_enabled(new is not ControlMode.TRACKING_ONLY)
        self.control_bar.set_mode(new)
        self.creator.set_control_mode(new)
        self.tray.update_state(
            self._camera_state in (CameraState.RUNNING, CameraState.STARTING), new
        )
        if new is ControlMode.TRACKING_ONLY:
            self.gesture_panel.show_frame(None, enabled=False)
        if new is ControlMode.LIVE_CONTROL:
            log.warning(
                "LIVE CONTROL enabled: confirmed gestures will control YouTube Shorts "
                "and browser tabs."
            )

    def _on_gesture_event(self, event: GestureEvent) -> None:
        # Called on the processing thread; submitting never blocks.
        self.services.dispatcher.submit(event)

    def _on_record(self, record: ActionRecord) -> None:
        self.hand_feedback.on_record(record)  # Brief 016A: colour on confirmed actions only
        first = self.history.outcome_of(record.record_id) is None
        self.history.update_record(record)
        self.control_bar.show_record(record)
        self.gesture_panel.show_record(record)
        self.creator.show_record(record)
        if first:
            self.video.show_gesture(event_label(record.event.gesture, record.event.detector))
        if record.status.final and record.status is not ActionStatus.NOT_EXECUTED:
            # The final outcome replaces the gesture banner: immediate feedback first, then
            # the verified result (YouTube can take a second to load the next Short).
            self.video.show_gesture(*outcome_banner(record))
        if record.status.final or record.status is ActionStatus.DISPATCHED:
            gesture = event_label(record.event.gesture, record.event.detector)
            self.control_bar.set_last(
                f"{gesture} \u2192 {record.action.label}: {record.status.value}"
            )
            if record.status.final and record.status is not ActionStatus.NOT_EXECUTED:
                log.info(
                    "%s -> %s: %s%s",
                    event_label(record.event.gesture, record.event.detector),
                    record.action.label,
                    record.status.value,
                    f" ({record.reason})" if record.reason else "",
                )

    # ------------------------------------------------------------------ presentation modes

    def set_ui_mode(self, mode: str) -> None:
        """Developer (dashboard), creator (floating overlay) or background (tray only).

        Only windows are shown or hidden: the camera, models, gesture engine, dispatcher, browser
        bridge and statistics keep running unchanged, and the emergency shortcut stays active.
        """
        if mode not in UI_MODES:
            raise ValueError(f"unknown UI mode {mode!r}")
        if mode == "background" and not self.tray.available:
            log.warning("No system tray available; staying in the current mode.")
            return
        self.ui_mode = mode
        if mode in self.mode_buttons:
            self.mode_control.set_value(mode)
        if mode == "developer":
            self.creator.hide()
            self.showNormal()
            self.raise_()
            self.activateWindow()
        elif mode == "creator":
            self.creator.apply_settings(self.creator.settings, reposition=True)
            self.creator.show()
            self.hide()
        else:
            self.creator.hide()
            self.hide()
            self.tray.notify(
                "Interactive Scrolling is running in the background",
                "The tray icon shows the camera and control state. Right-click it for options.",
            )
        log.info("Presentation mode: %s", mode)

    # ------------------------------------------------------------------ face features

    def _update_face_worker(self) -> None:
        effects = self.services.user_settings.effects
        gaze = getattr(self, "gaze_ui", None)
        for consumer, wanted in (
            ("clown effect", effects.clown_enabled),
            ("eye analytics", effects.eye_analytics_enabled),
            ("eye overlay", effects.eye_overlay),
            ("gaze", gaze is not None and gaze.wanted),
        ):
            self.cve.set_consumer("face", consumer, wanted)
        if not effects.eye_overlay:
            self.eyes.reset()
        self.clown.set_makeup_opacity(effects.clown_makeup_opacity)
        if not effects.clown_enabled:
            self.clown.reset()

    def clown_stage(self) -> int:
        effects = self.services.user_settings.effects
        if effects.clown_preview_stage is not None:
            return effects.clown_preview_stage
        return clown_stage(self.services.current_session_s(), effects.clown_thresholds)

    def _update_clown(self, frame) -> None:  # type: ignore[no-untyped-def]
        effects = self.services.user_settings.effects
        if self.face_worker is None or not (effects.clown_enabled or effects.eye_overlay):
            return
        result = self.face_worker.latest()
        face = None
        if result is not None and MaskCompositor.usable(
            result.timestamp_ns, result.session, frame.capture_ns, frame.session
        ):
            face = result.value
        if effects.eye_overlay:
            self.eyes.update(face, frame.capture_ns)
        if not effects.clown_enabled:
            return
        self.clown.update(
            face.landmarks if face is not None else None, frame.capture_ns, self.clown_stage()
        )

    def _paint_eyes(self, painter, transform, frame) -> None:  # type: ignore[no-untyped-def]
        if self.services.user_settings.effects.eye_overlay:
            self.eyes.paint(painter, transform)

    def set_eye_overlay(self, enabled: bool) -> None:
        effects = self.services.user_settings.effects
        if effects.eye_overlay != enabled:
            self.apply_effects(replace(effects, eye_overlay=enabled))
        self.control_bar.set_layers({"eyes": enabled})
        self.settings_window.refresh()

    def _paint_clown(self, painter, transform, frame) -> None:  # type: ignore[no-untyped-def]
        if self.services.user_settings.effects.clown_enabled:
            self.clown.paint(painter, transform)

    def open_effects(self) -> None:
        self.open_settings("effects")

    def calibrate_eyes(self) -> None:
        if self.face_worker is None:
            log.warning("Face landmarks are not available in this build.")
            return
        worker = self.face_worker
        self.cve.set_consumer("face", "eye calibration", True)

        def latest():  # type: ignore[no-untyped-def]
            result = worker.latest()
            return result.value if result is not None else None

        dialog = CalibrationDialog(latest, self)
        dialog.exec()
        self.cve.set_consumer("face", "eye calibration", False)
        self._update_face_worker()
        result = dialog.result
        if result is not None and result.reliable:
            effects = replace(
                self.services.user_settings.effects,
                eye_baseline_yaw=round(result.baseline.yaw, 2),
                eye_baseline_pitch=round(result.baseline.pitch, 2),
                eye_baseline_gaze=round(result.baseline.gaze, 4),
            )
            self.services.apply_effects(effects)
            log.info("Eye analytics calibrated (%d samples).", result.samples)
        self.settings_window.refresh()

    def calibrate_gaze(self) -> bool:
        """Settings -> Eye tracking -> Calibrate (screen gaze, Brief 011)."""
        return self.gaze_ui.calibrate()

    def check_gaze_accuracy(self) -> bool:
        """Settings -> Eye tracking -> Accuracy check (points not used to calibrate)."""
        return self.gaze_ui.check_accuracy()

    def set_viewing_region(self) -> None:
        """Doomscroll Together guest: mark the shared Short on this screen."""
        from interactive_scrolling.ui.region_selector import RegionSelector

        selector = RegionSelector()
        selector.setGeometry(self.screen().geometry())
        selector.selected.connect(self._viewing_region_selected)
        self._region_selector = selector
        selector.show()
        selector.activateWindow()

    def _viewing_region_selected(self, region) -> None:  # type: ignore[no-untyped-def]
        self._region_selector = None
        if region is not None:
            self.gaze_ui.set_viewing_region(region)
            log.info("Doomscroll Together: shared Short marked on the screen.")
        self.settings_window.refresh()

    def gaze_share_status(self) -> str:
        text = self.services.gaze_share_state()
        if self.services.coop_status().role == "guest" and self.gaze_ui.viewing_region is None:
            text += " The shared Short is not marked yet, so nothing is sent."
        return text

    def wrapped_data(self, scope: str):  # type: ignore[no-untyped-def]
        """Real statistics for Doomscroll Wrapped, or ``None`` if none are available."""
        services = self.services
        humorous = services.user_settings.wellbeing.humorous_labels
        w = services.user_settings.wellbeing
        services.refresh_reports()
        if scope == "today":
            report = services.report
            eyes = (
                services.eye_report
                if services.user_settings.effects.eye_analytics_enabled
                else None
            )
            return wrapped_from_report(report, humorous, eyes) if report is not None else None
        start, session_s = services.current_session()
        analytics = services.analytics
        if start is None or analytics is None or not analytics.enabled:
            return None
        analytics.flush()
        counts = analytics.counts_between(start, services.wall_clock())
        if counts is None:
            return None
        return wrapped_from_session(
            session_s, counts[0], counts[1], w.daily_budget_min, w.session_limit_min, humorous
        )

    def open_wrapped(self, scope: str = "today") -> None:
        data = self.wrapped_data(scope)
        if data is None:
            log.warning(
                "No %s statistics for Doomscroll Wrapped (statistics off or no scrolling "
                "session in progress).",
                "daily" if scope == "today" else "session",
            )
            return
        image, _ = render_wrapped(data, self.services.user_settings.wellbeing.humorous_labels)
        name = f"doomscroll-wrapped-{datetime.now():%Y-%m-%d-%H%M}.png"
        WrappedDialog(image, name, self).exec()

    # ------------------------------------------------------------------ co-op

    def host_coop(self, name: str, port: int, bind: str = "0.0.0.0") -> None:
        try:
            self.services.host_coop(name, port, bind)
        except ValueError as exc:
            self.coop_panel.show_error(f"Could not start the session: {exc}")
            return
        except OSError as exc:
            log.warning("Co-op session could not listen: %s", exc)
            self.coop_panel.show_error(
                f"Could not start the session: port {port} is in use or the network address "
                "is not available. Try another port or network."
            )
            return
        self.coop_panel.show_error("")
        # The code is a credential for the session: it is shown in the panel, not logged.
        log.info("Doomscroll Together session started (port %d).", port)
        self._update_control_status()

    def _renew_invitation(self) -> None:
        if self.services.renew_coop_invitation() is not None:
            log.info("Doomscroll Together: new invitation code created.")
        self._update_control_status()

    def _approve_guest(self, approved: bool) -> None:
        host = getattr(self.services, "_coop_host", None)
        if host is None:
            return
        if approved or host.status().pending_approval:
            host.approve(approved)
        else:
            host.remove_guest()  # "Remove" for a guest who was already let in

    def open_shared_feed(self) -> None:
        """Guest (Brief 013): play the Host's Short from YouTube in the official player."""
        from interactive_scrolling.ui.shared_feed_window import SharedFeedWindow

        if self.shared_feed_window is None:
            self.shared_feed_window = SharedFeedWindow(self.services, self)
        self.shared_feed_window.show()
        self.shared_feed_window.raise_()

    def _set_shared_control(self, enabled: bool) -> None:
        host = getattr(self.services, "_coop_host", None)
        if host is not None:
            host.set_shared_control(enabled)

    def join_coop(self, name: str, address: str, port: int, code: str) -> None:
        signals = self.coop_panel.join_signals
        self.coop_panel.show_error("Connecting...")

        def run() -> None:
            from interactive_scrolling.integrations.coop.session import friendly_error

            try:
                self.services.join_coop(name, address, port, code)
            except Exception as exc:  # reported in the panel, never raised into Qt
                log.info("Doomscroll Together: joining failed: %s", exc)
                signals.finished.emit(friendly_error(exc))
                return
            signals.finished.emit("")

        threading.Thread(target=run, name="coop-join", daemon=True).start()

    def _join_finished(self, error: str) -> None:
        self.coop_panel.show_error(error)
        if not error:
            log.info("Joined the co-op session; waiting for the host to approve.")

    def open_duo_wrapped(self) -> None:
        status = self.services.coop_status()
        if status.role == "off" or not status.participants:
            log.warning("Duo Wrapped is available to the Host during or right after a session.")
            return
        host = getattr(self.services, "_coop_host", None)
        succeeded: dict[str, int] = {}
        for participant in host.participants.values() if host is not None else ():
            for action, count in participant.successes.items():
                succeeded[action] = succeeded.get(action, 0) + count
        data = WrappedData(
            scope="Co-op session",
            date_text=datetime.now().strftime("%a %d %b %Y"),
            scrolling_s=status.session_s,
            sessions=None,
            longest_s=None,
            next_previous=(succeeded.get("next_short", 0), succeeded.get("previous_short", 0)),
            tabs=(0, 0),
            likes=0,
            gestures=sum(c for _, _, c in status.participants),
            index=None,
            title="Scrolling, but make it social"
            if self.services.user_settings.wellbeing.humorous_labels
            else "",
            participants=tuple((n, c) for n, _, c in status.participants),
        )
        image, _ = render_wrapped(data, self.services.user_settings.wellbeing.humorous_labels)
        WrappedDialog(image, f"duo-wrapped-{datetime.now():%Y-%m-%d-%H%M}.png", self).exec()

    def open_wellbeing(self) -> None:
        self.open_settings("analytics")

    def _on_notice(self, notice) -> None:  # type: ignore[no-untyped-def]
        self.video.show_gesture(notice.title.upper(), palette.ACCENT_AMBER)
        self.tray.notify(notice.title, notice.text)

    def open_appearance(self) -> None:
        self.open_settings("appearance")

    # ------------------------------------------------------------------ research recording

    def research_folder(self) -> Path:
        folder = self.services.user_settings.research.folder
        return Path(folder) if folder else self._data_folder() / "research_recordings"

    def start_research_recording(
        self,
        consent: bool,
        conditions: str = "",
        role: str = "development",
        recording_id: str = "",
    ) -> str | None:
        """Start recording this live session for Computer Vision research. Returns an error
        text, or None when recording started."""
        if self._camera_state is not CameraState.RUNNING:
            return "Start the camera first."
        if self.research.active:
            return "A research recording is already running."
        self.research.root = self.research_folder()
        cam = self.requested_camera_settings()
        camera = {
            "index": cam.index,
            "backend": cam.backend.value,
            "size": [cam.width, cam.height],
            "fps": cam.fps,
            "note": "requested values; the delivered size and timing are in frames.jsonl",
        }
        try:
            self.research.start(
                consent=consent,
                max_minutes=self.services.user_settings.research.max_minutes,
                camera=camera,
                conditions=conditions,
                role=role,
                recording_id=recording_id,
            )
        except (RecorderError, OSError) as exc:
            return str(exc)
        self.research.on_mode(None, self.services.dispatcher.mode, "recording started")
        if self._register_hotkeys:
            for n, (key, kind) in enumerate((("M", "missed"), ("W", "wrong"), ("U", "unsure"))):
                hotkey = GlobalHotkey(lambda k=kind: self._research_mark(k), 0x4960 + n)
                if hotkey.register(MOD_CONTROL | MOD_ALT, ord(key), f"Ctrl+Alt+{key}"):
                    QCoreApplication.instance().installNativeEventFilter(hotkey)
                    self._research_keys.append(hotkey)
        self.research_timer.start()
        self._research_tick()
        self.research_label.setVisible(True)
        return None

    def stop_research_recording(self, reason: str = "stopped by you") -> dict:
        result = self.research.stop(reason)
        self.research_timer.stop()
        for hotkey in self._research_keys:
            hotkey.unregister()
            QCoreApplication.instance().removeNativeEventFilter(hotkey)
        self._research_keys.clear()
        self.research_label.setVisible(False)
        if result:
            log.info(
                "Research recording saved (%s): %s frames, %s dropped, %s markers.",
                reason,
                result.get("frames_written"),
                result.get("frames_dropped"),
                self.research.markers,
            )
            self.tray.notify("Research recording stopped", f"{reason}. Saved to {result['dir']}")
        self.research_changed.emit()
        return result

    def _research_mark(self, kind: str) -> None:
        if self.research.mark(kind):
            self.video.show_gesture(f"MARKED: {kind.upper()}", palette.ACCENT_AMBER)

    def _research_tick(self) -> None:
        reason = self.research.poll()
        if reason:
            self.stop_research_recording(reason)
            return
        elapsed, remaining = self.research.elapsed_s, self.research.remaining_s
        keys = " · Ctrl+Alt+M missed, W wrong, U unsure" if self._research_keys else ""
        self.research_label.setText(
            f"●  REC research {int(elapsed // 60)}:{int(elapsed % 60):02d} "
            f"(stops in {int(remaining // 60) + 1} min){keys}"
        )
        self.research_changed.emit()

    def _data_folder(self) -> Path:
        store = self.services.store
        if store is not None:
            return store.path.parent
        from interactive_scrolling.storage.paths import data_dir

        return data_dir()

    def _performance_summary(self) -> dict:
        summary: dict = {}
        mean = self.pipeline.gesture_ms_mean  # a property (Brief 016A fix)
        if mean is not None:
            summary["gesture_recognition_ms_mean"] = round(mean, 3)
        metrics = self.pipeline.metrics()
        for name in (
            "capture_fps",
            "processing_fps",
            "inference_ms",
            "latency_ms",
            "frames_dropped",
        ):
            value = getattr(metrics, name, None)
            if isinstance(value, int | float):
                summary[name] = round(float(value), 2)
        summary["ui_stalls"] = getattr(self.stall_monitor, "stall_count", None)
        truth = self.pipeline.frame_truth_snapshot()
        if truth is not None:
            summary["frame_truth"] = truth.as_dict()
        summary["vision_modules"] = [asdict(m) for m in self.cve.modules()]
        return summary

    def copy_diagnostics(self) -> None:
        """Copy the diagnostics report to the clipboard and save it next to the settings."""
        report = self.services.diagnostics_report(self._performance_summary())
        text = json.dumps(report, indent=2)
        QApplication.clipboard().setText(text)
        try:
            path = self.services.export_diagnostics(
                self._data_folder() / "diagnostics", self._performance_summary()
            )
            message = f"Diagnostics copied to the clipboard and saved as {path}"
        except OSError as exc:
            message = f"Diagnostics copied to the clipboard (saving failed: {exc})"
        log.info(message)
        self.control_bar.set_last(message)
        self.last_diagnostics_text = text

    def open_practice(self) -> None:
        from interactive_scrolling.ui.practice_dialog import PracticeDialog

        existing = getattr(self, "practice_dialog", None)
        if existing is not None and existing.isVisible():
            existing.raise_()
            existing.activateWindow()
            return
        dialog = PracticeDialog(self.services, self._data_folder(), self)
        self.practice_dialog = dialog
        dialog.finished.connect(lambda _: setattr(self, "practice_dialog", None))
        dialog.show()

    def open_getting_started(self) -> None:
        from interactive_scrolling.ui.getting_started import GettingStartedDialog

        existing = getattr(self, "getting_started", None)
        if existing is not None and existing.isVisible():
            existing.raise_()
            return
        user = self.services.user_settings
        dialog = GettingStartedDialog(user.pairing_token, self.hotkey.label, self)
        dialog.start_camera_requested.connect(self.start_camera)
        dialog.practice_requested.connect(self.open_practice)
        dialog.finished.connect(lambda _: self._getting_started_closed(dialog))
        self.getting_started = dialog
        dialog.show()

    def _getting_started_closed(self, dialog) -> None:  # type: ignore[no-untyped-def]
        self.getting_started = None
        done = dialog.dont_show.isChecked()
        appearance = self.services.user_settings.appearance
        if appearance.getting_started_done != done:
            from dataclasses import replace

            self.services.update_settings(appearance=replace(appearance, getting_started_done=done))
        self.settings_window.refresh()

    def show_getting_started_if_new(self) -> None:
        """First start: show the guide once (real application only)."""
        if not self.services.user_settings.appearance.getting_started_done:
            self.open_getting_started()

    def show_startup_notices(self) -> None:
        """One-time notices from settings migrations (e.g. the new scroll direction)."""
        store = self.services.store
        if store is None or not store.migrations:
            return
        titles = {
            VERTICAL_DIRECTION_NOTICE: "SCROLL DIRECTION UPDATED",
            CALIBRATION_REPAIR_NOTICE: "CALIBRATION RESET - PLEASE RECALIBRATE",
            MOTION_STYLE_NOTICE: "SWIPES NOW WORK WITH ANY HAND SHAPE",
            MOTION_BOUNDS_NOTICE: "SWIPE CALIBRATION ADJUSTED",
        }
        notices = [m for m in store.migrations if m in titles]
        for notice in notices:
            self.video.show_gesture(titles[notice], palette.ACCENT_AMBER)
            self.control_bar.set_last(notice)
            self.tray.notify("Interactive Scrolling", notice)
        store.migrations = [m for m in store.migrations if m not in notices]

    def open_gesture_settings(self) -> None:
        self.open_settings("gestures")

    def clear_statistics(self) -> None:
        self._clear_statistics()

    def _clear_statistics(self) -> None:
        analytics = self.services.analytics
        if analytics is not None and analytics.clear():
            log.info("Local statistics deleted.")
        self.services.refresh_reports()
        self._stats_tick = 0
        self._update_control_status()

    def _update_control_status(self) -> None:
        with self.stall_monitor.section("control status"):
            self._refresh_control_status()

    def _refresh_control_status(self) -> None:
        controller = self.services.controller
        status = controller.status() if controller is not None else None
        self.youtube_panel.show_status(status)
        feed = self.preview.feed
        preview = feed.status() if feed is not None else None
        self.session_panel.browser.show_status(status, preview)
        self.preview.set_status(preview, status is not None and status.connections > 0)
        self._update_preview_capture(status)
        self._follow_speed(status)
        self._follow_auto_scroll(status)
        self._follow_neighbours(status)
        self._follow_watch()
        self._show_preview_state(status, preview)
        self.gaze_ui.on_status(status)
        try:
            self.services.publish_feed(status)
        except Exception:
            log.debug("Shared Feed: could not send the state", exc_info=True)
        # Reports are computed on the services' activity thread; the UI only displays them.
        services = self.services
        analytics = services.analytics
        self.session_panel.today.show_values(
            services.current_session_s(),
            services.report,
            "" if analytics is not None and analytics.enabled else "Statistics are off.",
        )
        self.today_panel.show_report(
            services.report,
            services.current_session_s(),
            services.user_settings.wellbeing.humorous_labels,
            analytics.error if analytics is not None else "statistics are off in this session",
        )
        self.today_panel.show_pause(
            services.wellbeing.scrolling_paused, services.wellbeing.pause_reason
        )
        self.performance_panel.show_report(services.performance)
        coop = services.coop_status()
        self.session_panel.show_coop(coop)
        self.voice.sync_session(coop.role, coop.approved, coop.peer, services.voice_send())
        session_s = services.current_session_s()
        self.session_clock.setText(short_duration(session_s))
        self.connection_details.setText(self._connection_text(status, preview, coop))
        if self.creator.isVisible():
            self.creator.counters_text = broadcast_counters(
                services.current_session_s(), services.report
            )
        effects = services.user_settings.effects
        self.visual_panel.show_report(
            effects.eye_analytics_enabled,
            effects.eye_baseline_yaw is not None,
            services.eye_report,
        )
        self._stats_tick += 1

    # ------------------------------------------------------------------ playback speed

    def _speed_chosen(self, index: int) -> None:
        rate = float(self.speed_combo.itemData(index))
        self._desired_rate = rate
        self._rate_applied_for = None
        self._apply_speed(rate)

    def _apply_speed(self, rate: float) -> None:
        controller = self.services.controller
        if controller is None:
            return
        import uuid

        def run() -> None:
            try:
                result = controller.set_playback_rate(rate, uuid.uuid4().hex)
            except Exception as exc:
                from interactive_scrolling.actions.types import ActionResult, ActionStatus

                result = ActionResult(ActionStatus.FAILED, str(exc))
            self.speed_done.emit(result, rate)

        threading.Thread(target=run, name="playback-speed", daemon=True).start()

    def _speed_result(self, result, rate: float) -> None:  # type: ignore[no-untyped-def]
        if result.status.value in ("succeeded", "no change"):
            log.info("Playback speed %gx (%s).", rate, result.detail or "confirmed")
        else:
            log.warning("Playback speed %gx: %s", rate, result.reason or result.status.value)

    # ------------------------------------------------------------------ Auto Scroll, Refresh

    # ------------------------------------------------------------------ workspaces

    def set_workspace(self, name: str) -> None:
        """Doomscroll or Watch: changes what the centre shows and what gestures mean there.
        It never changes Off / Test / Live (switching cannot start live control)."""
        if name not in ("doomscroll", "watch"):
            return
        self.workspace_name = name
        self.center.setCurrentIndex(1 if name == "watch" else 0)
        self.center.updateGeometry()
        if self.workspace_control.value != name:
            self.workspace_control.set_value(name, animate=False)
        self._paint_icons()
        self._apply_workspace_mapping()
        log.info("Workspace: %s", "Watch Studio" if name == "watch" else "Doomscroll")

    def _apply_workspace_mapping(self) -> None:
        from interactive_scrolling.watch.routing import mapping_for

        wanted = mapping_for(
            self.workspace_name, self.services.user_settings.mapping, self.watch.mode
        )
        if self.services.dispatcher.mapping != wanted:
            self.services.dispatcher.set_mapping(wanted)

    def _on_ui(self, job):  # type: ignore[no-untyped-def]
        """Run ``job`` on the UI thread and return its result (worker-thread handlers)."""
        import threading as _t

        from interactive_scrolling.actions.types import ActionResult

        if _t.current_thread() is _t.main_thread():
            return job()
        box: list = []
        done = _t.Event()

        def run() -> None:
            try:
                box.append(job())
            finally:
                done.set()

        self._ui_call.emit(run)
        if not done.wait(3.0):
            return ActionResult(ActionStatus.UNKNOWN, "the window did not answer in time")
        return box[0]

    def _follow_watch(self) -> None:
        coop = self.services.coop_status()
        active = coop.role in ("host", "guest") and coop.approved
        self.chat.sync_session(active, coop.peer, self.services.chat_send() if active else None)
        name = self.services.user_settings.together.player_name or "Player 1"
        self.watch.sync_session(
            coop.role, coop.approved, name, coop.peer, self.services.watch_send()
        )
        self.watch.guest_may_control = lambda: self.services.coop_status().shared_control
        if self.workspace_name == "watch":
            self._apply_workspace_mapping()

    def _follow_neighbours(self, status) -> None:  # type: ignore[no-untyped-def]
        """Brief 015.2 (M142): previous / next previews from frames this computer already
        showed. A frame is kept only once the same Short was seen on two status refreshes, so
        the first frames of the next Short are not filed under the previous one."""
        from interactive_scrolling.integrations.youtube.feed_history import FeedHistory

        history = getattr(self, "_feed_history", None)
        if history is None:
            history = self._feed_history = FeedHistory()
            self._feed_seen = None
        feed = getattr(status, "feed", None) if status is not None else None
        video = feed[0] if feed else None
        image = self.preview.image
        if image is None:
            history.clear()
            self._feed_seen = None
            self.preview.set_neighbours(None, None)
            return
        if video is not None and video == self._feed_seen:
            history.remember(video, image)
        self._feed_seen = video
        history.moved_to(video)
        self.preview.set_neighbours(history.previous(), history.next())

    def _follow_auto_scroll(self, status) -> None:  # type: ignore[no-untyped-def]
        auto = self.services.auto_scroll
        auto.set_allowed(self.services.coop_status().role != "guest")
        feed = getattr(status, "feed", None) if status is not None else None
        auto.observe(
            feed[0] if feed else None,
            getattr(status, "loops", 0) or 0,
            feed[1] if feed else None,
            getattr(status, "ad", None),
        )

    def _show_auto_scroll(self) -> None:
        auto = self.services.auto_scroll
        self.auto_scroll_button.blockSignals(True)
        self.auto_scroll_button.setChecked(auto.enabled)
        self.auto_scroll_button.blockSignals(False)
        self.auto_scroll_button.setText("Auto Scroll: on" if auto.enabled else "Auto Scroll")
        self.auto_scroll_button.setEnabled(auto.allowed)
        self.auto_scroll_button.setToolTip(auto.message)
        self._paint_icons()

    def _refresh_clicked(self) -> None:
        if getattr(self, "_refreshing", False):
            return  # one refresh at a time (a flag: the text may be hidden in icon-only rows)
        if self.services.router.request(ActionType.REFRESH_FEED, "button"):
            self._refreshing = True
            self.refresh_button.setText("Refreshing...")
            self._fit_rows()

    def _on_outcome(self, outcome) -> None:  # type: ignore[no-untyped-def]
        if outcome.action is ActionType.REFRESH_FEED and outcome.source == "button":
            self._refreshing = False
            self.refresh_button.setText("Refresh")
            self._fit_rows()
            if outcome.succeeded:
                log.info("Refreshed the Short's page.")
            else:
                log.warning("Refresh: %s", outcome.reason or outcome.status.value)
        if outcome.action is ActionType.NEXT_SHORT and outcome.source == "auto":
            log.info("Auto Scroll: %s %s", outcome.status.value, outcome.reason)
        if outcome.action is ActionType.TOGGLE_AUTO_SCROLL:
            self._show_auto_scroll()

    def _follow_speed(self, status) -> None:  # type: ignore[no-untyped-def]
        """Show the speed YouTube really plays; re-apply the chosen speed once to each new
        Short if YouTube started it at another speed."""
        guest = self.services.coop_status().role == "guest"
        rate = getattr(status, "rate", None) if status is not None else None
        feed = getattr(status, "feed", None) if status is not None else None
        self.speed_combo.setEnabled(not guest and rate is not None)
        if guest:
            self.speed_combo.setToolTip("Your friend's browser plays the feed")
            return
        if rate is None or feed is None:
            self.speed_combo.setToolTip("Speed of the Short in your browser (no Short active)")
            return
        self.speed_combo.setToolTip(f"Speed of the Short in your browser: YouTube plays {rate:g}x")
        video = feed[0]
        if abs(rate - self._desired_rate) > 0.01 and video != self._rate_applied_for:
            self._rate_applied_for = video
            self._apply_speed(self._desired_rate)

    def _update_preview_capture(self, status) -> None:  # type: ignore[no-untyped-def]
        """Brief 015: ask the browser for preview frames as large as they are painted."""
        feed = self.preview.feed
        if feed is None:
            return
        from interactive_scrolling.integrations.youtube.preview import capture_config

        painted = self.preview.frame_rect().height() * self.preview.devicePixelRatioF()
        viewport = None
        browser_video = getattr(status, "browser_video", None) if status is not None else None
        if browser_video is not None:
            _, (_sx, _sy, _ow, _oh, iw, ih, dpr) = browser_video
            viewport = (iw * dpr, ih * dpr)
        profile = self.services.user_settings.appearance.preview_quality
        feed.set_config(*capture_config(profile, painted, viewport))

    def _show_preview_state(self, status, preview) -> None:  # type: ignore[no-untyped-def]
        """One line under the Short: live (with its frame rate), waiting, off or no browser."""
        if preview is not None and preview.live:
            state, text = "ok", f"Live from your browser · {preview.fps:.0f} fps"
        elif preview is not None and preview.connected:
            state, text = "warn", "Live preview paused: the tab is not showing a Short"
        elif status is None or status.connections == 0:
            state, text = "error", "Browser not connected"
        else:
            state, text = "", "Live preview off"
        if self.preview_dot.property("state") != state:
            self.preview_dot.setProperty("state", state)
            repolish(self.preview_dot)
        self.preview_info.setText(text)

    def _connection_text(self, status, preview, coop) -> str:  # type: ignore[no-untyped-def]
        """Technical connection details for the console (no codes, tokens or URLs)."""
        lines = []
        if status is not None:
            lines.append(
                f"Browser bridge: {'listening' if status.listening else 'stopped'}, "
                f"{status.connections} connection(s) {', '.join(status.browsers)}; "
                f"Shorts target: {'ready' if status.ready else status.reason}"
                f"{' (preview tab, app in front)' if status.via_preview else ''}"
            )
        if preview is not None and preview.connected:
            transport = f"{preview.transport_ms:.0f} ms" if preview.transport_ms else "—"
            lines.append(
                f"Live preview: {preview.state}, {preview.fps:.1f} fps received, browser-to-app "
                f"transport {transport} (median), {preview.frames} frames, "
                f"{preview.skipped} skipped by the browser, {self.preview.decoded} decoded"
            )
        elif preview is not None:
            lines.append(f"Live preview: off{f' ({preview.reason})' if preview.reason else ''}")
        if coop.role != "off":
            rtt = f"{coop.rtt_ms:.0f} ms" if coop.rtt_ms is not None else "—"
            confirm = f"{coop.confirm_ms:.0f} ms" if coop.confirm_ms is not None else "—"
            bind = f", listening on {coop.bind}:{coop.port}" if coop.bind else ""
            lines.append(
                f"Doomscroll Together: {coop.role}, {coop.state}{bind}; network round trip "
                f"{rtt}; last action confirmed after {confirm} (network and host execution, "
                "not screen sharing)"
            )
        else:
            lines.append("Doomscroll Together: no session")
        return "\n".join(lines)

    # ------------------------------------------------------------------ camera scan

    def _scan_cameras(self) -> None:
        if self._probe_cameras is None:
            return
        self.scan_button.setEnabled(False)
        self.scan_button.setText("Scanning...")
        log.info("Scanning for cameras...")
        probe = self._probe_cameras
        signals = self._probe_signals

        def run() -> None:
            try:
                found = probe()
            except Exception:
                log.exception("Camera scan failed")
                found = []
            signals.finished.emit(found)

        threading.Thread(target=run, name="camera-scan", daemon=True).start()

    def _on_probe_finished(self, cameras: list[CameraInfo]) -> None:
        self.scan_button.setText("Scan")
        self.scan_button.setEnabled(self._camera_state in (CameraState.STOPPED, CameraState.ERROR))
        if not cameras:
            log.warning("No cameras found.")
            return
        selected = self.camera_combo.currentData()
        self.camera_combo.clear()
        for camera in cameras:
            self.camera_combo.addItem(camera.label, camera.index)
        position = self.camera_combo.findData(selected)
        self.camera_combo.setCurrentIndex(max(0, position))
        log.info("Found %d camera(s): %s", len(cameras), ", ".join(c.label for c in cameras))

    # ------------------------------------------------------------------ diagnostics

    def _update_diagnostics(self) -> None:
        with self.stall_monitor.section("diagnostics"):
            self._refresh_diagnostics()

    def _refresh_diagnostics(self) -> None:
        m = self.pipeline.metrics()
        self._tick += 1

        def fmt(value: float | None, unit: str, digits: int = 1) -> str:
            return f"{value:.{digits}f} {unit}" if value is not None else "—"

        live = m.camera_state is CameraState.RUNNING
        self.capture_fps_label.setText(f"CAM {m.capture_fps:4.1f} FPS")
        self.processing_fps_label.setText(f"PROC {m.processing_fps:4.1f} FPS")
        display = self.video.display_rate.rate() if live else 0.0
        self.display_fps_label.setText(f"VIEW {display:4.1f} FPS")
        if live and m.latency_ms is not None:
            self.latency_label.setText(
                f"LATENCY {fmt(m.latency_ms, 'ms')} (p95 {fmt(m.latency_p95_ms, 'ms', 0)})"
            )
        else:
            self.latency_label.setText("LATENCY —")
        self.dropped_label.setText(f"DROPPED {m.frames_dropped}")
        stalls = self.stall_monitor
        self.stalls_label.setText(
            f"UI STALLS {stalls.stall_count}"
            + (f" (max {stalls.max_stall_ms:.0f} ms)" if stalls.stall_count else "")
        )
        if self._tick % 4 == 1:
            sample = self._resources.sample()
            self._last_resource_text = (
                f"CPU {sample.cpu_percent_of_machine:4.1f}%  RAM {sample.rss_mb:.0f} MB"
            )
        self.resources_label.setText(self._last_resource_text)
        self.console.fit_summary()
        self._show_hand_state(live)
        if self.console.showing:
            self.performance_panel.show_live(m, self.pipeline.gesture_ms_mean if live else None)
            # The camera and eye details live in the Tracking tab (three tabs since Brief 015;
            # the refresh still waited for the old "Camera" and "Eye tracking" tabs, so both
            # stayed empty - found and fixed in Brief 016A).
            if self.console.current_tab() == "Tracking":
                self.camera_details.setText(self._camera_text(m, live))
                self.eye_details.setText(self._eye_text())
        if self.camera_form.isVisible():
            requested = int(self.camera_form.fps_combo.currentData())
            if live:
                self.camera_form.show_measured(
                    f"{m.capture_fps:.1f} fps delivered (requested {requested})",
                    f"Processing {m.processing_fps:.1f} frames per second, latency "
                    f"{fmt(m.latency_ms, 'ms')}, {m.frames_dropped} outdated frames skipped.",
                )
            else:
                self.camera_form.show_measured("Camera off")

    def _camera_text(self, m, live: bool) -> str:  # type: ignore[no-untyped-def]
        requested = self.requested_camera_settings()
        lines = [
            f"Requested      {requested.width}x{requested.height} at {requested.fps} fps "
            f"(device {requested.index})",
        ]
        engine = ["", *status_lines(self.cve.modules(), self.pipeline.frame_truth_snapshot())]
        if not live:
            lines.append("Camera         off")
            return chr(10).join(lines + engine)
        lines += [
            f"Delivered      {m.frame_width}x{m.frame_height}, {m.capture_fps:.1f} fps measured",
            f"Processed      {m.processing_fps:.1f} fps (hand inference "
            f"{m.inference_ms:.1f} ms mean)"
            if m.inference_ms is not None
            else f"Processed      {m.processing_fps:.1f} fps",
            f"Frames         {m.frames_captured} captured, {m.frames_processed} processed, "
            f"{m.frames_dropped} outdated skipped (bounded two-frame buffer)",
            f"Latency        capture to result {m.latency_ms or 0:.1f} ms mean, "
            f"p95 {m.latency_p95_ms or 0:.0f} ms",
            f"Displayed      {self.video.display_rate.rate():.1f} fps on screen",
        ]
        # Brief 016A: the engine's modules and the camera's frame truth (measured only).
        return chr(10).join(lines + engine)

    def _eye_text(self) -> str:
        effects = self.services.user_settings.effects
        worker = self.face_worker
        if worker is None:
            return "Face landmarks: not available in this build."
        lines = [
            f"Face landmarks  {worker.state}"
            + (f" ({worker.message})" if worker.message else "")
            + f", {worker.processed} frames processed, "
            + (
                f"{worker.inference.mean():.1f} ms mean"
                if worker.inference.mean() is not None
                else "no timing yet"
            ),
            f"Features on     overlay {'yes' if effects.eye_overlay else 'no'}, analytics "
            f"{'yes' if effects.eye_analytics_enabled else 'no'}, clown "
            f"{'yes' if effects.clown_enabled else 'no'}",
            "Baseline        "
            + ("screen-facing baseline set" if effects.eye_baseline_yaw is not None else "none"),
        ]
        estimate = self.eyes.estimate if effects.eye_overlay else None
        if estimate is None:
            lines.append("Estimate        none (overlay off, no face, or tracking lost)")
        else:
            lines += [
                f"Head pose       yaw {estimate.head_yaw_deg:+.0f} deg, pitch "
                f"{estimate.head_pitch_deg:+.0f} deg, roll {estimate.head_roll_deg:+.0f} deg",
                f"Gaze estimate   yaw {estimate.gaze_yaw_deg:+.0f} deg, pitch "
                f"{estimate.gaze_pitch_deg:+.0f} deg (estimate, not a measured line of sight)",
                f"Quality         {estimate.quality:.2f} "
                f"({'shown' if estimate.usable else 'hidden: below 0.35'})",
            ]
        lines.append(self.gaze_ui.diagnostics())
        return chr(10).join(lines)

    def _show_hand_state(self, live: bool) -> None:
        frame = self.video.frame
        if not live or frame is None:
            text = ""
        elif frame.tracking.hand_count:
            hands = frame.tracking.hand_count
            text = f"● {hands} hand{'s' if hands > 1 else ''} in view"
        else:
            text = "No hand in view"
        if self.hand_state.text() != text:
            self.hand_state.setText(text)

    def _report_stall(self, stall: Stall) -> None:
        # Called on the watchdog thread; logging is thread safe and reaches the UI queued.
        level = logging.WARNING if stall.duration_ms >= 250 else logging.DEBUG
        log.log(level, "%s", stall.summary())

    def _append_log(self, text: str, level: int) -> None:
        color = QColor(_LOG_COLORS.get(level, palette.TEXT_MUTED)).name()
        self.activity_log.appendHtml(f'<span style="color:{color}">{_escape(text)}</span>')

    # ------------------------------------------------------------------ shutdown

    def closeEvent(self, event: QCloseEvent) -> None:
        self.services.dispatcher.emergency_disable()
        if self.research.active:
            self.stop_research_recording("application closed")
        self.voice.shutdown()
        self.watch.shutdown()
        self.effect_player.shutdown()
        self.creator.close()
        self.preview_timer.stop()
        for dialog in self._dialogs.values():
            dialog.close()
        self.settings_window.close()
        self.tray.hide()
        self.studio.shutdown()
        self.hotkey.unregister()
        self.status_timer.stop()
        self.diagnostics_timer.stop()
        self.heartbeat_timer.stop()
        self.stall_monitor.stop()
        logging.getLogger("interactive_scrolling").removeHandler(self.log_handler)
        self.cve.shutdown(timeout_s=5.0)  # optional modules, then the pipeline
        self.services.shutdown()
        event.accept()
        if self._quit_on_close:
            # The overlay and tray must not keep a process alive without its pipeline.
            QCoreApplication.quit()


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
