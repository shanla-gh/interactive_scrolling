
"""Settings for custom memes, GIFs and sounds (Brief 015.2, M143)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from interactive_scrolling.effects.custom import (
    POSITIONS,
    TRIGGERS,
    CustomEffect,
    EffectFileError,
    EffectStore,
    new_effect,
)

IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.gif *.webp)"
SOUND_FILTER = "WAV sounds (*.wav)"


class EffectDialog(QDialog):
    """Add or edit one effect. Files are validated and copied when chosen."""

    def __init__(
        self, store: EffectStore, effect: CustomEffect | None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Custom effect")
        self.store = store
        self.effect = effect
        self.image = effect.image if effect else None
        self.sound = effect.sound if effect else None
        form = QFormLayout(self)
        self.name = QLineEdit(effect.name if effect else "")
        self.name.setMaxLength(40)
        form.addRow("Name", self.name)
        self.trigger = QComboBox()
        for key, label in TRIGGERS.items():
            self.trigger.addItem(label, key)
        if effect:
            self.trigger.setCurrentIndex(self.trigger.findData(effect.trigger))
        form.addRow("Plays when", self.trigger)
        self.image_label = QLabel(self._file_text(self.image))
        image_row = QHBoxLayout()
        image_row.addWidget(self.image_label, 1)
        for text, slot in (
            ("Choose...", lambda: self._choose("image")),
            ("None", lambda: self._clear("image")),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            image_row.addWidget(b)
        form.addRow("Image or GIF", image_row)
        self.sound_label = QLabel(self._file_text(self.sound))
        sound_row = QHBoxLayout()
        sound_row.addWidget(self.sound_label, 1)
        for text, slot in (
            ("Choose...", lambda: self._choose("sound")),
            ("None", lambda: self._clear("sound")),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            sound_row.addWidget(b)
        form.addRow("Sound", sound_row)
        self.size = QSpinBox()
        self.size.setRange(10, 80)
        self.size.setSuffix(" % of the preview height")
        self.size.setValue(effect.size_pct if effect else 35)
        form.addRow("Size", self.size)
        self.position = QComboBox()
        for p in POSITIONS:
            self.position.addItem(p.capitalize(), p)
        if effect:
            self.position.setCurrentIndex(self.position.findData(effect.position))
        form.addRow("Position", self.position)
        self.duration = QDoubleSpinBox()
        self.duration.setRange(0.3, 6.0)
        self.duration.setSingleStep(0.1)
        self.duration.setSuffix(" s")
        self.duration.setValue((effect.duration_ms if effect else 1500) / 1000)
        form.addRow("Shown for", self.duration)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(int((effect.volume if effect else 0.8) * 100))
        self.volume.setAccessibleName("Sound volume")
        form.addRow("Sound volume", self.volume)
        self.cooldown = QDoubleSpinBox()
        self.cooldown.setRange(0.5, 60.0)
        self.cooldown.setSuffix(" s")
        self.cooldown.setValue(effect.cooldown_s if effect else 3.0)
        form.addRow("At most every", self.cooldown)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @staticmethod
    def _file_text(name: str | None) -> str:
        return "none" if not name else "chosen"

    def _choose(self, kind: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a file", "", IMAGE_FILTER if kind == "image" else SOUND_FILTER
        )
        if path:
            self.use_file(Path(path), kind)

    def use_file(self, path: Path, kind: str) -> bool:
        try:
            name = self.store.import_file(path, kind)
        except EffectFileError as exc:
            QMessageBox.warning(self, "Custom effect", f"{path.name} cannot be used: {exc}.")
            return False
        if kind == "image":
            self.image = name
            self.image_label.setText(path.name)
        else:
            self.sound = name
            self.sound_label.setText(path.name)
        return True

    def _clear(self, kind: str) -> None:
        if kind == "image":
            self.image = None
            self.image_label.setText("none")
        else:
            self.sound = None
            self.sound_label.setText("none")

    def result_effect(self) -> CustomEffect:
        base = self.effect or new_effect("", "next_short", None, None)
        return replace(
            base,
            name=self.name.text() or "Effect",
            trigger=str(self.trigger.currentData()),
            image=self.image,
            sound=self.sound,
            size_pct=self.size.value(),
            position=str(self.position.currentData()),
            duration_ms=int(self.duration.value() * 1000),
            volume=self.volume.value() / 100,
            cooldown_s=self.cooldown.value(),
        ).bounded()

    def _accept(self) -> None:
        if not (self.image or self.sound):
            QMessageBox.information(self, "Custom effect", "Choose an image, a GIF or a sound.")
            return
        self.accept()


class EffectsSection(QWidget):
    """The list in Settings: add, edit, preview, enable and remove effects."""

    def __init__(self, store: EffectStore, player, parent: QWidget | None = None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        self.store = store
        self.player = player
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        hint = QLabel(
            "Your own images, GIFs and sounds play when an action succeeds (never for a rejected "
            "gesture). They stay on this computer and are never sent to your friend."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)
        self.list = QListWidget()
        self.list.setAccessibleName("Custom effects")
        self.list.setMaximumHeight(140)
        root.addWidget(self.list)
        row = QHBoxLayout()
        self.buttons = {}
        for text, slot in (
            ("Add...", self.add),
            ("Edit...", self.edit),
            ("Preview", self.preview),
            ("Remove", self.remove),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
            self.buttons[text] = b
        self.enabled = QCheckBox("On")
        self.enabled.toggled.connect(self._enabled)
        row.addWidget(self.enabled)
        row.addStretch(1)
        root.addLayout(row)
        self.list.currentRowChanged.connect(lambda _r: self._sync())
        self.refresh()

    def selected(self) -> CustomEffect | None:
        item = self.list.currentItem()
        if item is None:
            return None
        effect_id = item.data(Qt.ItemDataRole.UserRole)
        return next((e for e in self.store.effects if e.id == effect_id), None)

    def refresh(self) -> None:
        current = self.selected()
        self.list.clear()
        for e in self.store.effects:
            problem = self.store.problems.get(e.id)
            state = f"unavailable: {problem}" if problem else ("on" if e.enabled else "off")
            item = QListWidgetItem(f"{e.name} - {TRIGGERS[e.trigger]} ({state})")
            item.setData(Qt.ItemDataRole.UserRole, e.id)
            self.list.addItem(item)
            if current is not None and e.id == current.id:
                self.list.setCurrentItem(item)
        self._sync()

    def _sync(self) -> None:
        effect = self.selected()
        for key in ("Edit...", "Preview", "Remove"):
            self.buttons[key].setEnabled(effect is not None)
        self.enabled.setEnabled(effect is not None)
        self.enabled.blockSignals(True)
        self.enabled.setChecked(bool(effect and effect.enabled))
        self.enabled.blockSignals(False)

    def add(self) -> None:
        dialog = EffectDialog(self.store, None, self)
        if dialog.exec():
            try:
                self.store.add(dialog.result_effect())
            except EffectFileError as exc:
                QMessageBox.warning(self, "Custom effect", str(exc))
            self.store.check_files()
            self.refresh()

    def edit(self) -> None:
        effect = self.selected()
        if effect is None:
            return
        dialog = EffectDialog(self.store, effect, self)
        if dialog.exec():
            self.store.update(dialog.result_effect())
            self.store.check_files()
            self.refresh()

    def preview(self) -> None:
        effect = self.selected()
        if effect is not None and effect.id not in self.store.problems:
            self.player.play(effect, preview=True)

    def remove(self) -> None:
        effect = self.selected()
        if effect is not None:
            self.store.remove(effect.id)
            self.refresh()

    def _enabled(self, on: bool) -> None:
        effect = self.selected()
        if effect is not None:
            self.store.update(replace(effect, enabled=on))
            self.refresh()
