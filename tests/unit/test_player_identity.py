"""Brief 015 (M119): the player's application identity is configured, never invented."""

from __future__ import annotations

import json

from interactive_scrolling import product
from interactive_scrolling.ui.player_host import IDENTITY_HOSTS, needs_identity


def test_no_identity_by_default(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv(product.APP_ID_ENV, raising=False)
    monkeypatch.setattr(product, "_flags_paths", lambda: [tmp_path / "missing.json"])
    product.reset_cache()
    try:
        assert product.app_identity() is None
    finally:
        product.reset_cache()


def test_identity_from_flags_and_validation(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv(product.APP_ID_ENV, raising=False)
    flags = tmp_path / product.FLAGS_FILE
    flags.write_text(json.dumps({"youtube_app_id": "Example.App"}), encoding="utf-8")
    monkeypatch.setattr(product, "_flags_paths", lambda: [flags])
    product.reset_cache()
    try:
        assert product.app_identity() == "Example.App"
        monkeypatch.setenv(product.APP_ID_ENV, "bad id with spaces")
        assert product.app_identity() is None  # invalid values are never sent
    finally:
        product.reset_cache()


def test_identity_only_on_youtube_requests() -> None:
    assert needs_identity("https://www.youtube.com/iframe_api", IDENTITY_HOSTS)
    assert needs_identity("https://www.youtube.com/embed/abc", IDENTITY_HOSTS)
    assert needs_identity("https://youtube-nocookie.com/embed/x", IDENTITY_HOSTS)
    assert not needs_identity("https://i.ytimg.com/vi/x/hq.jpg", IDENTITY_HOSTS)
    assert not needs_identity("https://notyoutube.com/", IDENTITY_HOSTS)
    assert not needs_identity("http://127.0.0.1:5000/player", IDENTITY_HOSTS)
