"""Diagnostics: the collapsible technical console at the bottom of Studio Mode.

Collapsed, it is one line: the live performance figures and the latest action. Expanded, it
shows the gesture history and log, the recognition state, performance and tracking figures,
and browser / preview / Doomscroll Together diagnostics. The application works the same in
both states; the gesture safety state is always visible in the strip under the camera.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

EXPANDED_HEIGHT = 230


def _scroll(widgets: list[QWidget], horizontal: bool = False) -> QScrollArea:
    page = QWidget()
    layout = QHBoxLayout(page) if horizontal else QVBoxLayout(page)
    layout.setContentsMargins(4, 6, 4, 6)
    layout.setSpacing(18)
    for widget in widgets:
        layout.addWidget(widget, 1 if horizontal else 0)
    layout.addStretch(0 if horizontal else 1)
    scroll = QScrollArea()
    scroll.setWidget(page)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    return scroll


class DiagnosticsConsole(QFrame):
    expanded_changed = Signal(bool)
    copy_requested = Signal()

    def __init__(
        self,
        stat_labels: list[QLabel],
        history: QWidget,
        recognition: QWidget,
        performance: list[QWidget],
        connections: list[QWidget],
        expanded: bool = False,
        tracking: list[QWidget] | None = None,
        camera: list[QWidget] | None = None,
        eyes: list[QWidget] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("console")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 4, 16, 6)
        root.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(14)
        self.toggle = QPushButton()
        self.toggle.setObjectName("flatButton")
        self.toggle.clicked.connect(lambda: self.set_expanded(not self.expanded))
        header.addWidget(self.toggle)
        self.stat_labels = list(stat_labels)
        stats = QWidget()
        stats.setObjectName("consoleStats")
        stats_layout = QHBoxLayout(stats)
        stats_layout.setContentsMargins(0, 0, 0, 0)
        stats_layout.setSpacing(14)
        for label in stat_labels:
            stats_layout.addWidget(label)
        stats_layout.addStretch(1)
        stats.setMinimumWidth(0)
        stats.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.stats = stats
        header.addWidget(stats, 1)
        self.copy_button = QPushButton("Copy diagnostics")
        self.copy_button.setObjectName("flatButton")
        self.copy_button.setToolTip(
            "Copy a report for a problem description (no images, URLs, codes or tokens)"
        )
        self.copy_button.clicked.connect(self.copy_requested)
        header.addWidget(self.copy_button)
        root.addLayout(header)

        self.activity_log = QPlainTextEdit()
        self.activity_log.setObjectName("activityLog")
        self.activity_log.setReadOnly(True)
        self.activity_log.setMaximumBlockCount(500)
        # Brief 015 (CP 134.7): three tabs, observation only (no configuration here).
        # Tracking: what the camera, hand, motion, gaze and recognition do, with the events.
        tracking_page = QSplitter(Qt.Orientation.Horizontal)
        tracking_page.setChildrenCollapsible(False)
        tracking_page.addWidget(history)
        tracking_page.addWidget(
            _scroll([recognition, *(tracking or []), *(camera or []), *(eyes or [])])
        )
        tracking_page.setSizes([450, 550])
        # System & Logs: the application log and the browser / session connections.
        system_page = QSplitter(Qt.Orientation.Horizontal)
        system_page.setChildrenCollapsible(False)
        system_page.addWidget(self.activity_log)
        system_page.addWidget(_scroll(connections))
        system_page.setSizes([600, 400])

        self.tabs = QTabWidget()
        self.tabs.addTab(tracking_page, "Tracking")
        self.tabs.addTab(_scroll(performance, horizontal=True), "Performance")
        self.tabs.addTab(system_page, "System && Logs")
        root.addWidget(self.tabs)
        self.expanded = not expanded
        self.set_expanded(expanded, notify=False)

    def set_expanded(self, expanded: bool, notify: bool = True) -> None:
        if expanded == self.expanded:
            return
        self.expanded = expanded
        self.tabs.setVisible(expanded)
        self.toggle.setText("▾  Diagnostics" if expanded else "▸  Diagnostics")
        self.toggle.setToolTip(
            "Hide the technical details"
            if expanded
            else "Show gesture history, log, recognition, performance and connection details"
        )
        self.setFixedHeight(self.expanded_height if expanded else self.sizeHint().height())
        if notify:
            self.expanded_changed.emit(expanded)

    expanded_height = EXPANDED_HEIGHT

    def set_expanded_height(self, height: int) -> None:
        if height != self.expanded_height:
            self.expanded_height = height
            if self.expanded:
                self.setFixedHeight(height)

    def _fit_collapsed(self) -> None:
        if not self.expanded:
            height = self.sizeHint().height()
            if height != self.height():
                self.setFixedHeight(height)

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().showEvent(event)
        self._fit_collapsed()

    def changeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        # Brief 015 review: the collapsed height was fixed before the theme's padding applied,
        # clipping the strip's text; re-fit after every style or font change (themes, DPI).
        super().changeEvent(event)
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange):
            QTimer.singleShot(0, self._fit_collapsed)

    def fit_summary(self) -> None:
        """Show as many summary figures as fit, in order of importance (narrow windows drop
        the last ones instead of clipping text)."""
        available = self.stats.width()
        used = 0
        spacing = self.stats.layout().spacing()
        for label in self.stat_labels:
            need = label.sizeHint().width() + spacing
            fits = used + need <= available
            if label.isVisibleTo(self.stats) != fits:
                label.setVisible(fits)
            if fits:
                used += need

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self.fit_summary()

    @property
    def showing(self) -> bool:
        """Expanded and on screen: only then are the detail tabs refreshed."""
        return self.expanded and self.isVisible()

    def current_tab(self) -> str:
        return self.tabs.tabText(self.tabs.currentIndex())

    def sizeHint(self):  # type: ignore[no-untyped-def]
        hint = super().sizeHint()
        if not getattr(self, "expanded", True):
            margins = self.layout().contentsMargins()
            hint.setHeight(self.toggle.sizeHint().height() + margins.top() + margins.bottom())
        return hint
