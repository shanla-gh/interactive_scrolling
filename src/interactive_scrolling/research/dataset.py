"""Dataset manifests, session-level splits and independent-holdout protection (CP 131.4).

``dataset.json`` (in the recordings root) lists every recording with its role, session group
and the SHA-256 of its files:

* roles: ``development``, ``validation``, ``holdout`` (independent final evaluation);
* splits are by **session group** (one recording session, or a group the Director names): two
  parts of one correlated session never land in different roles;
* a holdout is opened only through ``open_holdout`` with a **freeze record** (the frozen code
  commit and a hash of the evaluation configuration), and every opening is logged in the
  manifest. A second opening with a different freeze is refused - the result of the first
  opening is the independent evaluation; afterwards the recording counts as development data.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

ROLES = ("development", "validation", "holdout")
MANIFEST = "dataset.json"


class DatasetError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Dataset:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.path = self.root / MANIFEST
        self.data = (
            json.loads(self.path.read_text(encoding="utf-8"))
            if self.path.is_file()
            else {"format": 1, "recordings": {}}
        )

    @property
    def recordings(self) -> dict:
        return self.data["recordings"]

    def register(
        self, recording_id: str, role: str, group: str, conditions: dict | None = None
    ) -> dict:
        if role not in ROLES:
            raise DatasetError(f"role must be one of {ROLES}")
        directory = self.root / recording_id
        if not directory.is_dir():
            raise DatasetError(f"no recording {recording_id}")
        others = {
            r["role"]
            for k, r in self.recordings.items()
            if r["group"] == group and k != recording_id
        }
        if others and others != {role}:
            raise DatasetError(
                f"session group {group!r} already has role(s) {sorted(others)}: one group must not "
                "be split across roles (correlated data would leak into the evaluation)"
            )
        existing = self.recordings.get(recording_id)
        if existing and existing.get("opened") and role == "holdout":
            raise DatasetError(
                "this holdout was already opened; it cannot become independent again"
            )
        files = {
            p.name: _sha256(p)
            for p in sorted(directory.iterdir())
            if p.is_file() and p.name not in ("annotations.json",)
        }
        entry = {
            "role": role,
            "group": group,
            "conditions": conditions or {},
            "files": files,
            "registered": datetime.now().isoformat(timespec="seconds"),
            "opened": (existing or {}).get("opened", []),
        }
        self.recordings[recording_id] = entry
        self.save()
        return entry

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def ids(self, role: str) -> list[str]:
        return sorted(k for k, r in self.recordings.items() if r["role"] == role)

    def development_paths(self) -> list[Path]:
        """Recordings that may be inspected and tuned on (never holdouts)."""
        return [self.root / k for k in self.ids("development")]

    def verify(self, recording_id: str) -> list[str]:
        entry = self.recordings[recording_id]
        problems = []
        for name, digest in entry["files"].items():
            path = self.root / recording_id / name
            if not path.is_file():
                problems.append(f"missing {name}")
            elif _sha256(path) != digest:
                problems.append(f"changed since registration: {name}")
        return problems

    def open_holdout(self, recording_id: str, frozen_commit: str, config_hash: str) -> Path:
        entry = self.recordings.get(recording_id)
        if entry is None or entry["role"] != "holdout":
            raise DatasetError(f"{recording_id} is not a registered holdout")
        if not frozen_commit or not config_hash:
            raise DatasetError("freeze the candidate and the evaluation rules first")
        problems = self.verify(recording_id)
        if problems:
            raise DatasetError(f"holdout changed since registration: {problems}")
        opened = entry.setdefault("opened", [])
        if opened and (opened[0]["commit"], opened[0]["config"]) != (frozen_commit, config_hash):
            raise DatasetError(
                "this holdout was already evaluated with another frozen candidate: it is no "
                "longer independent (use a fresh holdout)"
            )
        opened.append(
            {
                "commit": frozen_commit,
                "config": config_hash,
                "at": datetime.now().isoformat(timespec="seconds"),
            }
        )
        self.save()
        return self.root / recording_id


def _named_holdout(path: Path) -> bool:
    return path.name.lower().startswith("holdout") or path.parent.name.lower() == "holdout"


def holdout_of(recording_dir: Path) -> bool:
    """Whether ``recording_dir`` is an independent holdout: registered as one in the dataset
    beside it (``dataset.json``), or named like the legacy ones (``recordings/holdout/...``).
    Tools that look at data refuse it unless the frozen final evaluation is requested."""
    recording_dir = Path(recording_dir)
    if _named_holdout(recording_dir):
        return True
    if not (recording_dir.parent / "dataset.json").is_file():
        return False
    entry = Dataset(recording_dir.parent).recordings.get(recording_dir.name)
    return bool(entry and entry["role"] == "holdout")
