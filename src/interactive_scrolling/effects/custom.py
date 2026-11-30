"""Custom meme, GIF and sound effects (Brief 015.2, M143): files, validation, storage, triggers.

Effects are local entertainment: the user picks an image (PNG, JPEG, GIF, WebP) and/or a sound
(WAV) and a confirmed event that plays it. Rules:

* A file is accepted only if its **content** is what its name says (signature check) and it
  decodes completely within bounds (size, dimensions, GIF frames, sound length). Nothing is
  executed; there is no script or HTML effect.
* Accepted files are **copied** into the data folder (``effects/``), so a later change to the
  original cannot change an effect, and they are never sent to anyone (local by default; remote
  sharing is not part of the product).
* A missing or damaged file makes its effect unavailable with a reason - it never crashes.
* Effects follow **confirmed** results only (``ActionOutcome.succeeded``): a rejected gesture or
  a failed action plays nothing, and one result plays an effect at most once.
"""

from __future__ import annotations

import json
import logging
import shutil
import uuid
import wave
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

log = logging.getLogger(__name__)

IMAGE_SUFFIXES = {
    ".png": b"\x89PNG",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".gif": b"GIF8",
    ".webp": b"RIFF",
}
SOUND_SUFFIXES = {".wav": b"RIFF"}
MAX_IMAGE_BYTES = 8 * 2**20
MAX_IMAGE_SIDE = 2048
MAX_GIF_FRAMES = 300
MAX_SOUND_BYTES = 4 * 2**20
MAX_SOUND_S = 8.0
MAX_EFFECTS = 50

TRIGGERS: dict[str, str] = {
    "next_short": "Next Short",
    "previous_short": "Previous Short",
    "like": "Like",
    "pause": "Pause",
    "resume": "Resume",
    "refresh": "Refresh",
    "speed": "Speed change",
    "auto_scroll": "Auto Scroll on / off",
}
"""Confirmed events that can play an effect (each is produced by a working action)."""
POSITIONS = ("center", "top", "bottom")


class EffectFileError(ValueError):
    pass


def validate_image(path: Path) -> dict:
    from PySide6.QtGui import QImageReader

    _check_file(path, IMAGE_SUFFIXES, MAX_IMAGE_BYTES)
    if path.suffix.lower() == ".webp" and path.read_bytes()[8:12] != b"WEBP":
        raise EffectFileError("not a WebP image")
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    size = reader.size()
    if not size.isValid() or size.width() < 1 or size.height() < 1:
        raise EffectFileError("the image cannot be read")
    if max(size.width(), size.height()) > MAX_IMAGE_SIDE:
        raise EffectFileError(f"the image is larger than {MAX_IMAGE_SIDE} pixels on a side")
    frames = max(1, reader.imageCount())
    if frames > MAX_GIF_FRAMES:
        raise EffectFileError(f"the animation has more than {MAX_GIF_FRAMES} frames")
    image = reader.read()
    if image.isNull():
        raise EffectFileError(f"the image is damaged ({reader.errorString()})")
    return {"width": size.width(), "height": size.height(), "frames": frames}


def validate_sound(path: Path) -> dict:
    _check_file(path, SOUND_SUFFIXES, MAX_SOUND_BYTES)
    try:
        with wave.open(str(path), "rb") as w:
            channels, width, rate, frames = (
                w.getnchannels(),
                w.getsampwidth(),
                w.getframerate(),
                w.getnframes(),
            )
            w.readframes(min(frames, rate))  # the data is really there
    except (wave.Error, EOFError, OSError) as exc:
        raise EffectFileError(f"the sound cannot be read ({exc})") from exc
    if channels not in (1, 2) or width not in (1, 2, 3, 4) or not 8000 <= rate <= 96000:
        raise EffectFileError("unsupported WAV format (PCM, mono or stereo)")
    duration = frames / rate
    if duration > MAX_SOUND_S:
        raise EffectFileError(f"the sound is longer than {MAX_SOUND_S:g} seconds")
    return {"seconds": round(duration, 2), "rate": rate, "channels": channels}


def _check_file(path: Path, allowed: dict[str, bytes], max_bytes: int) -> None:
    suffix = path.suffix.lower()
    if suffix not in allowed:
        raise EffectFileError(f"{suffix or 'this file type'} is not supported")
    if not path.is_file():
        raise EffectFileError("the file does not exist")
    size = path.stat().st_size
    if size == 0 or size > max_bytes:
        raise EffectFileError(f"the file must be under {max_bytes // 2**20} MB")
    with path.open("rb") as fh:
        head = fh.read(12)
    if not head.startswith(allowed[suffix]):
        raise EffectFileError("the file's content does not match its type")


@dataclass(frozen=True)
class CustomEffect:
    id: str
    name: str
    trigger: str
    image: str | None = None
    """File name inside the effects folder."""
    sound: str | None = None
    enabled: bool = True
    duration_ms: int = 1500
    size_pct: int = 35
    """Image height as a share of the area it appears over."""
    position: str = "center"
    volume: float = 0.8
    cooldown_s: float = 3.0

    def bounded(self) -> CustomEffect:
        return replace(
            self,
            name=self.name.strip()[:40] or "Effect",
            duration_ms=max(300, min(int(self.duration_ms), 6000)),
            size_pct=max(10, min(int(self.size_pct), 80)),
            position=self.position if self.position in POSITIONS else "center",
            volume=max(0.0, min(float(self.volume), 1.0)),
            cooldown_s=max(0.5, min(float(self.cooldown_s), 60.0)),
        )


@dataclass
class EffectStore:
    """``effects/effects.json`` plus the copied files, in the data folder."""

    folder: Path
    effects: list[CustomEffect] = field(default_factory=list)
    problems: dict[str, str] = field(default_factory=dict)
    """Effect id -> why it is unavailable (missing or damaged file)."""

    @classmethod
    def load(cls, folder: Path) -> EffectStore:
        store = cls(Path(folder))
        path = store.folder / "effects.json"
        if not path.is_file():
            return store
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            log.warning("Custom effects list unreadable (%s); starting empty", exc)
            return store
        for item in raw if isinstance(raw, list) else []:
            try:
                effect = CustomEffect(
                    **{k: item[k] for k in item if k in CustomEffect.__dataclass_fields__}
                )
            except TypeError:
                continue
            if effect.trigger not in TRIGGERS or not (effect.image or effect.sound):
                continue
            store.effects.append(effect.bounded())
        store.check_files()
        return store

    def check_files(self) -> None:
        self.problems.clear()
        for effect in self.effects:
            for name, check in ((effect.image, validate_image), (effect.sound, validate_sound)):
                if not name:
                    continue
                path = self.folder / name
                try:
                    check(path)
                except EffectFileError as exc:
                    self.problems[effect.id] = f"{name}: {exc}"

    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / "effects.json.tmp"
        tmp.write_text(json.dumps([asdict(e) for e in self.effects], indent=1), encoding="utf-8")
        tmp.replace(self.folder / "effects.json")

    def import_file(self, source: Path, kind: str) -> str:
        """Validate and copy a file; returns its name inside the effects folder."""
        source = Path(source)
        (validate_image if kind == "image" else validate_sound)(source)
        self.folder.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex[:12]}{source.suffix.lower()}"
        shutil.copyfile(source, self.folder / name)
        return name

    def add(self, effect: CustomEffect) -> CustomEffect:
        if len(self.effects) >= MAX_EFFECTS:
            raise EffectFileError(f"at most {MAX_EFFECTS} effects")
        if effect.trigger not in TRIGGERS:
            raise EffectFileError("unknown trigger")
        if not (effect.image or effect.sound):
            raise EffectFileError("an effect needs an image or a sound")
        effect = effect.bounded()
        self.effects.append(effect)
        self.save()
        return effect

    def update(self, effect: CustomEffect) -> None:
        self.effects = [effect.bounded() if e.id == effect.id else e for e in self.effects]
        self.save()

    def remove(self, effect_id: str) -> None:
        """Removes the effect and the files the app copied for it (never the user's originals)."""
        keep = [e for e in self.effects if e.id != effect_id]
        gone = [e for e in self.effects if e.id == effect_id]
        self.effects = keep
        self.save()
        used = {n for e in keep for n in (e.image, e.sound) if n}
        for effect in gone:
            for name in (effect.image, effect.sound):
                if name and name not in used:
                    (self.folder / name).unlink(missing_ok=True)

    def usable(self, trigger: str) -> list[CustomEffect]:
        return [
            e
            for e in self.effects
            if e.enabled and e.trigger == trigger and e.id not in self.problems
        ]


def new_effect(name: str, trigger: str, image: str | None, sound: str | None) -> CustomEffect:
    return CustomEffect(uuid.uuid4().hex[:12], name, trigger, image, sound)


def trigger_of(outcome) -> str | None:  # type: ignore[no-untyped-def]
    """The effect trigger of a confirmed result (``None``: nothing plays)."""
    if not outcome.succeeded:
        return None
    t = outcome.trigger
    if t == "play_pause":
        return {"paused": "pause", "playing": "resume"}.get(outcome.detail)
    return t if t in TRIGGERS else None
