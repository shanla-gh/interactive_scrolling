# ruff: noqa: E501 - UI texts
"""Annotation window for research recordings (Brief 015, CP 131.1-131.2).

Shows a recording frame by frame with the tracked landmarks, a timeline of the engine's events,
prompts and markers, and the list of suspicious moments from the automatic analysis. The
Director sets an in and an out point, chooses what was *intended* and how sure the label is, and
saves. Labels go to ``annotations.json``; the raw video and sidecar are never modified.

Keys: Space play / pause, Left / Right one frame, Shift+Left / Right one second, I in point,
O out point, Enter add the annotation, Delete remove the selected one.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from interactive_scrolling.research import analysis
from interactive_scrolling.research.annotations import CLASSES, LABELS, Annotation, AnnotationStore
from interactive_scrolling.research.replay import RecordingReader

HAND_LINKS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)


class FrameView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.image: QImage | None = None
        self.hands: list = []
        self.caption = ""
        self.setMinimumSize(480, 270)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#111"))
        if self.image is None:
            return
        iw, ih = self.image.width(), self.image.height()
        s = min(self.width() / iw, self.height() / ih)
        w, h = iw * s, ih * s
        x0, y0 = (self.width() - w) / 2, (self.height() - h) / 2
        p.drawImage(self.rect().adjusted(int(x0), int(y0), -int(x0), -int(y0)), self.image)
        for hand in self.hands:
            pts = [QPointF(x0 + lm[0] * w, y0 + lm[1] * h) for lm in hand["lm"]]
            p.setPen(QPen(QColor("#30d158"), 2))
            for a, b in HAND_LINKS:
                p.drawLine(pts[a], pts[b])
            p.setPen(QPen(QColor("#ffd60a"), 6))
            p.drawPoint(pts[8])
        p.setPen(QColor("#fff"))
        p.drawText(10, 20, self.caption)


class Annotator(QWidget):
    def __init__(self, recording: Path) -> None:
        super().__init__()
        self.reader = RecordingReader(recording)
        self.records = self.reader.written
        if not self.records:
            raise ValueError("the recording has no video frames")
        self.store = AnnotationStore(recording)
        self.t0 = self.records[0]["capture_ns"]
        self.in_ns: int | None = None
        self.out_ns: int | None = None
        self.setWindowTitle(f"Annotate {recording.name}")
        root = QHBoxLayout(self)
        split = QSplitter()
        root.addWidget(split)
        left = QWidget()
        lv = QVBoxLayout(left)
        self.view = FrameView()
        lv.addWidget(self.view, 1)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, len(self.records) - 1)
        self.slider.valueChanged.connect(self.show_frame)
        lv.addWidget(self.slider)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        lv.addWidget(self.info)
        row = QHBoxLayout()
        self.label = QComboBox()
        self.label.addItems(LABELS)
        self.cls = QComboBox()
        self.cls.addItems(CLASSES)
        for text, slot in (
            ("In (I)", self.set_in),
            ("Out (O)", self.set_out),
            ("Add (Enter)", self.add),
            ("Play (Space)", self.toggle_play),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addWidget(self.label)
        row.addWidget(self.cls)
        lv.addLayout(row)
        split.addWidget(left)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.addWidget(QLabel("Annotations (double-click to jump)"))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(
            lambda item: self.jump(item.data(Qt.ItemDataRole.UserRole)[1])
        )
        rv.addWidget(self.list, 2)
        b = QPushButton("Delete selected")
        b.clicked.connect(self.delete_selected)
        rv.addWidget(b)
        b = QPushButton("Import prompts as drafts")
        b.clicked.connect(self.import_prompts)
        rv.addWidget(b)
        rv.addWidget(QLabel("Suspicious moments (automatic, not proven failures)"))
        self.suspicious = QListWidget()
        self.suspicious.itemDoubleClicked.connect(
            lambda item: self.jump(item.data(Qt.ItemDataRole.UserRole))
        )
        rv.addWidget(self.suspicious, 3)
        split.addWidget(right)
        for f in analysis.suspicious([dict(r) for r in self.records]):
            item = QListWidgetItem(f"{self.sec(f['t_ns']):7.2f} s  {f['kind']}: {f['detail']}")
            item.setData(Qt.ItemDataRole.UserRole, f["clip"][0])
            self.suspicious.addItem(item)
        self.timer = QTimer(self)
        self.timer.timeout.connect(
            lambda: self.slider.setValue(min(self.slider.value() + 1, self.slider.maximum()))
        )
        for key, slot in (
            ("Space", self.toggle_play),
            ("Right", lambda: self.step(1)),
            ("Left", lambda: self.step(-1)),
            ("Shift+Right", lambda: self.step(30)),
            ("Shift+Left", lambda: self.step(-30)),
            ("I", self.set_in),
            ("O", self.set_out),
            ("Return", self.add),
            ("Delete", self.delete_selected),
        ):
            QShortcut(QKeySequence(key), self, activated=slot)
        self.refresh_list()
        self.show_frame(0)
        self.resize(1300, 760)

    def sec(self, t_ns: int) -> float:
        return (t_ns - self.t0) / 1e9

    def jump(self, t_ns: int) -> None:
        i = min(range(len(self.records)), key=lambda k: abs(self.records[k]["capture_ns"] - t_ns))
        self.slider.setValue(i)

    def step(self, n: int) -> None:
        self.slider.setValue(max(0, min(self.slider.maximum(), self.slider.value() + n)))

    def toggle_play(self) -> None:
        if self.timer.isActive():
            self.timer.stop()
        else:
            self.timer.start(33)

    def show_frame(self, i: int) -> None:
        r = self.records[i]
        rgb = self.reader.frame(r)
        h, w = rgb.shape[:2]
        self.view.image = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.view.hands = r.get("hands", [])
        e = r.get("engine") or {}
        ev = ", ".join(x["gesture"] for x in e.get("events", []))
        rej = e.get("rejection")
        here = ", ".join(f"{a.label} ({a.cls})" for a in self.store.at(r["capture_ns"]))
        self.view.caption = (
            f"{self.sec(r['capture_ns']):.2f} s  frame {r['id']}  {('EVENT ' + ev) if ev else ''}"
        )
        self.info.setText(
            f"pose {e.get('pose')} · candidates {e.get('candidates')} · "
            f"rejection {rej['gesture'] + ' ' + str(rej['code']) + ': ' + rej['reason'] if rej else '-'} · "
            f"labels here: {here or '-'} · in {self.sec(self.in_ns) if self.in_ns else '-'} out {self.sec(self.out_ns) if self.out_ns else '-'}"
        )
        self.view.update()

    def current_ns(self) -> int:
        return self.records[self.slider.value()]["capture_ns"]

    def set_in(self) -> None:
        self.in_ns = self.current_ns()
        self.show_frame(self.slider.value())

    def set_out(self) -> None:
        self.out_ns = self.current_ns()
        self.show_frame(self.slider.value())

    def add(self) -> None:
        if self.in_ns is None or self.out_ns is None:
            self.info.setText("Set an in point (I) and an out point (O) first.")
            return
        a, b = sorted((self.in_ns, self.out_ns))
        self.store.add(Annotation(a, b, self.label.currentText(), self.cls.currentText()))
        self.store.save()
        self.in_ns = self.out_ns = None
        self.refresh_list()

    def delete_selected(self) -> None:
        item = self.list.currentItem()
        if item is None:
            return
        self.store.remove(item.data(Qt.ItemDataRole.UserRole)[0])
        self.store.save()
        self.refresh_list()

    def import_prompts(self) -> None:
        """Prompted steps become *draft* annotations (class ``ambiguous``) to confirm or fix:
        a prompt says what was asked, not what was performed."""
        prompts = [
            e for e in self.reader.events if e.get("kind") == "prompt" and e.get("label") in LABELS
        ]
        end = self.records[-1]["capture_ns"]
        for k, p in enumerate(prompts):
            if p["t_ns"] >= end:  # asked after the last written frame: nothing to label
                continue
            stop = min(prompts[k + 1]["t_ns"], end) if k + 1 < len(prompts) else end
            self.store.add(
                Annotation(
                    p["t_ns"],
                    stop,
                    p["label"],
                    "ambiguous",
                    note=f"draft from prompt: {p.get('text', '')}",
                    source="prompt",
                )
            )
        self.store.save()
        self.refresh_list()

    def refresh_list(self) -> None:
        self.list.clear()
        for a in self.store.items:
            item = QListWidgetItem(
                f"{self.sec(a.start_ns):7.2f}-{self.sec(a.end_ns):7.2f} s  {a.label}  [{a.cls}] {a.note[:40]}"
            )
            item.setData(Qt.ItemDataRole.UserRole, (a.id, a.start_ns))
            self.list.addItem(item)

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self.reader.close()
        super().closeEvent(event)
