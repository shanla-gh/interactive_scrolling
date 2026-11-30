"""Brief 015.2 (M143): custom memes, GIFs and sounds."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

from interactive_scrolling.actions.registry import ActionOutcome
from interactive_scrolling.actions.types import ActionStatus, ActionType
from interactive_scrolling.effects.custom import (
    EffectFileError,
    EffectStore,
    new_effect,
    trigger_of,
    validate_image,
    validate_sound,
)


def png(path: Path, w: int = 64, h: int = 48) -> Path:
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("#ff8800"))
    assert img.save(str(path))
    return path


def wav(path: Path, seconds: float = 0.5) -> Path:
    rate = 16000
    data = (0.3 * np.sin(np.arange(int(rate * seconds)) / 5) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return path


def test_files_are_checked_by_content_and_bounds(tmp_path, qapp) -> None:  # type: ignore[no-untyped-def]
    assert validate_image(png(tmp_path / "a.png"))["width"] == 64
    assert validate_sound(wav(tmp_path / "a.wav"))["seconds"] == 0.5
    fake = tmp_path / "evil.png"
    fake.write_bytes(b"MZ\x90\x00" + b"\x00" * 100)  # an executable renamed to .png
    with pytest.raises(EffectFileError, match="content"):
        validate_image(fake)
    with pytest.raises(EffectFileError, match="not supported"):
        validate_image((tmp_path / "x.exe").resolve())
    broken = tmp_path / "broken.png"
    broken.write_bytes(png(tmp_path / "ok.png").read_bytes()[:40])  # truncated
    with pytest.raises(EffectFileError):
        validate_image(broken)
    with pytest.raises(EffectFileError, match="longer"):
        validate_sound(wav(tmp_path / "long.wav", seconds=9.0))
    with pytest.raises(EffectFileError, match="larger"):
        validate_image(png(tmp_path / "big.png", w=3000, h=10))


def test_store_copies_files_reports_missing_ones_and_removes_only_its_copies(
    tmp_path, qapp
) -> None:  # type: ignore[no-untyped-def]
    original = png(tmp_path / "meme.png")
    store = EffectStore.load(tmp_path / "effects")
    name = store.import_file(original, "image")
    effect = store.add(new_effect("Meme", "next_short", name, None))
    assert (tmp_path / "effects" / name).is_file() and original.is_file()
    again = EffectStore.load(tmp_path / "effects")
    assert again.usable("next_short") == [effect]
    (tmp_path / "effects" / name).unlink()
    again = EffectStore.load(tmp_path / "effects")
    assert again.usable("next_short") == [] and "does not exist" in again.problems[effect.id]
    again.remove(effect.id)
    assert again.effects == [] and original.is_file()  # the user's own file is never touched


def test_only_confirmed_results_trigger_and_pause_resume_are_told_apart() -> None:
    ok = ActionOutcome(ActionType.NEXT_SHORT, ActionStatus.SUCCEEDED, "gesture")
    assert trigger_of(ok) == "next_short"
    for status in (
        ActionStatus.REJECTED,
        ActionStatus.FAILED,
        ActionStatus.UNKNOWN,
        ActionStatus.NO_CHANGE,
    ):
        assert trigger_of(ActionOutcome(ActionType.NEXT_SHORT, status, "gesture")) is None
    play = ActionOutcome(
        ActionType.TOGGLE_PLAYBACK, ActionStatus.SUCCEEDED, "gesture", detail="paused"
    )
    assert trigger_of(play) == "pause"
    assert (
        trigger_of(ActionOutcome(ActionType.NEXT_BROWSER_TAB, ActionStatus.SUCCEEDED, "gesture"))
        is None
    )


def test_player_plays_once_per_result_respects_cooldown_and_never_blocks_the_mouse(
    tmp_path, qtbot
) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QWidget

    from interactive_scrolling.ui.effect_player import EffectPlayer

    host = QWidget()
    host.resize(400, 700)
    qtbot.addWidget(host)
    store = EffectStore.load(tmp_path / "fx")
    image = store.import_file(png(tmp_path / "m.png"), "image")
    effect = store.add(new_effect("M", "like", image, None))
    now = [10.0]
    player = EffectPlayer(store, host, clock=lambda: now[0])
    liked = ActionOutcome(ActionType.LIKE_SHORT, ActionStatus.SUCCEEDED, "gesture", request_id="r1")
    assert player.on_outcome(liked) == [effect.id]
    assert player.layer.isVisibleTo(host)
    assert player.layer.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert player.on_outcome(liked) == []  # the same result again: nothing
    second = ActionOutcome(
        ActionType.LIKE_SHORT, ActionStatus.SUCCEEDED, "gesture", request_id="r2"
    )
    assert player.on_outcome(second) == []  # inside the cooldown
    now[0] += effect.cooldown_s + 0.1
    assert player.on_outcome(second) == []  # an old result never plays later
    third = ActionOutcome(ActionType.LIKE_SHORT, ActionStatus.SUCCEEDED, "gesture", request_id="r4")
    assert player.on_outcome(third) == [effect.id]
    rejected = ActionOutcome(
        ActionType.LIKE_SHORT, ActionStatus.REJECTED, "gesture", request_id="r3"
    )
    now[0] += 10
    assert player.on_outcome(rejected) == []
    qtbot.waitUntil(lambda: not player.layer.isVisibleTo(host), timeout=effect.duration_ms + 2000)
    player.shutdown()


def test_the_first_effect_sound_never_freezes_the_window(tmp_path, qtbot) -> None:  # type: ignore[no-untyped-def]
    """Brief 015.2: opening the audio device took about 1 s on the UI thread the first time."""
    import time

    from PySide6.QtCore import QTimer
    from PySide6.QtMultimedia import QMediaDevices
    from PySide6.QtWidgets import QWidget

    from interactive_scrolling.effects.custom import CustomEffect
    from interactive_scrolling.ui.effect_player import EffectPlayer

    if not QMediaDevices.audioOutputs():
        pytest.skip("no audio output on this computer")
    store = EffectStore.load(tmp_path / "effects")
    effect = store.add(
        CustomEffect(
            id="s",
            name="s",
            trigger="next_short",
            image=None,
            sound=store.import_file(wav(tmp_path / "a.wav"), "sound"),
            enabled=True,
        )
    )
    host = QWidget()
    qtbot.addWidget(host)
    player = EffectPlayer(store, host)
    gaps: list[float] = []
    last = [time.perf_counter()]

    def tick() -> None:
        now = time.perf_counter()
        gaps.append(now - last[0])
        last[0] = now

    timer = QTimer()
    timer.timeout.connect(tick)
    timer.start(10)
    qtbot.wait(300)
    gaps.clear()
    player._play_sound(effect)
    qtbot.wait(2000)
    timer.stop()
    player.shutdown()
    assert player.sounds_requested == 1
    assert max(gaps) < 0.3, f"the window froze for {max(gaps) * 1000:.0f} ms"
