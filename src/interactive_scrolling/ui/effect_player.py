"""Plays custom effects (Brief 015.2, M143) over the app's own preview of the Short.

Bounded: one image and one sound at a time (a new effect replaces the running one; nothing
queues), every effect has a cooldown, durations are capped, and the layer passes the mouse
through so it never blocks a control. It is drawn over the app's own preview, never over an
embedded YouTube player (RMF: no overlays in front of a player), and it never covers the
emergency controls, which live outside the preview. With Reduced Motion a GIF shows its first
frame only.
"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QMovie, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from interactive_scrolling.effects.custom import CustomEffect, EffectStore, trigger_of
from interactive_scrolling.ui.motion_preference import reduced_motion


class EffectLayer(QLabel):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: transparent;")
        self.hide()


class _SoundWorker(QObject):
    """Plays effect sounds in its own thread. Measured (Brief 015.2): the first sound opens
    the Windows audio device synchronously, about 1 s; on the UI thread that froze the
    window once per session. Later sounds take about 13 ms."""

    @Slot(str, float)
    def play(self, path: str, volume: float) -> None:
        from PySide6.QtMultimedia import QSoundEffect

        old = getattr(self, "sound", None)
        if old is not None:
            old.stop()
        sound = QSoundEffect(self)
        sound.setSource(QUrl.fromLocalFile(path))
        sound.setVolume(volume)
        sound.play()
        self.sound = sound
        if old is not None:
            old.deleteLater()

    @Slot()
    def stop(self) -> None:
        sound = getattr(self, "sound", None)
        if sound is not None:
            sound.stop()


class _SoundBus(QObject):
    play = Signal(str, float)
    stop = Signal()


class EffectPlayer:
    def __init__(self, store: EffectStore, host: QWidget, clock=time.monotonic) -> None:  # type: ignore[no-untyped-def]
        self.store = store
        self.host = host
        self._clock = clock
        self.layer = EffectLayer(host)
        self._movie: QMovie | None = None
        self._sound = None
        self._last: dict[str, float] = {}
        self._played: set[str] = set()
        self._hide = QTimer()
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self.stop)
        self.sounds_requested = 0
        self.played: list[str] = []
        """Effect ids played (diagnostics and tests)."""

    # ------------------------------------------------------------------ triggers

    def on_outcome(self, outcome) -> list[str]:  # type: ignore[no-untyped-def]
        """A confirmed result (UI thread). Returns the ids of the effects it played."""
        trigger = trigger_of(outcome)
        if trigger is None:
            return []
        key = outcome.request_id or f"{outcome.action.value}:{outcome.at}"
        if key in self._played:
            return []  # one result, at most one effect
        self._played.add(key)
        if len(self._played) > 500:
            self._played.clear()
        started = []
        for effect in self.store.usable(trigger):
            if self.play(effect):
                started.append(effect.id)
                break  # one effect per event
        return started

    def play(self, effect: CustomEffect, preview: bool = False) -> bool:
        now = self._clock()
        if not preview and now - self._last.get(effect.id, -1e9) < effect.cooldown_s:
            return False
        self._last[effect.id] = now
        if effect.image:
            self._show_image(effect)
        if effect.sound:
            self._play_sound(effect)
        self.played.append(effect.id)
        return True

    # ------------------------------------------------------------------ drawing

    def _show_image(self, effect: CustomEffect) -> None:
        self.stop_image()
        path = self.store.folder / str(effect.image)
        area = self.host.rect()
        side = max(24, int(area.height() * effect.size_pct / 100))
        if path.suffix.lower() == ".gif" and not reduced_motion():
            movie = QMovie(str(path))
            movie.setCacheMode(QMovie.CacheMode.CacheAll)
            first = QPixmap(str(path))
            if not first.isNull():
                movie.setScaledSize(
                    first.size().scaled(QSize(side * 4, side), Qt.AspectRatioMode.KeepAspectRatio)
                )
            self.layer.setMovie(movie)
            movie.start()
            self._movie = movie
        else:
            pixmap = QPixmap(str(path))
            self.layer.setPixmap(
                pixmap.scaled(
                    side * 4,
                    side,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        height = side + 8
        y = {"top": 8, "bottom": area.height() - height - 8}.get(
            effect.position, (area.height() - height) // 2
        )
        self.layer.setGeometry(0, max(0, y), area.width(), height)
        self.layer.show()
        self.layer.raise_()
        self._hide.start(effect.duration_ms)

    def _play_sound(self, effect: CustomEffect) -> None:
        if self._sound is None:
            thread = QThread()
            thread.setObjectName("effect-sound")
            worker = _SoundWorker()
            worker.moveToThread(thread)
            bus = _SoundBus()
            bus.play.connect(worker.play)
            bus.stop.connect(worker.stop)
            thread.start()
            self._sound = (thread, worker, bus)
        self._sound[2].play.emit(
            str(Path(self.store.folder) / str(effect.sound)), float(effect.volume)
        )
        self.sounds_requested += 1

    def stop_image(self) -> None:
        self._hide.stop()
        if self._movie is not None:
            self._movie.stop()
            self._movie = None
        self.layer.clear()
        self.layer.hide()

    def stop(self) -> None:
        self.stop_image()

    def shutdown(self) -> None:
        self.stop()
        if self._sound is not None:
            thread, worker, bus = self._sound
            bus.stop.emit()
            thread.quit()
            thread.wait(2000)
            worker.deleteLater()
            self._sound = None
