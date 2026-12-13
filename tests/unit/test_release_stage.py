"""The version label names the real release stage (Brief 016A: 0.16.0a1 was shown as "beta")."""

from __future__ import annotations

import pytest

from interactive_scrolling import __version__
from interactive_scrolling.product import release_stage


@pytest.mark.parametrize(
    ("version", "stage"),
    [
        ("0.16.0a1", "alpha"),
        ("0.15.2b1", "beta"),
        ("1.0.0rc2", "release candidate"),
        ("1.0.0", "release"),
        ("1.0.0.post1", "release"),
    ],
)
def test_stage_follows_the_version(version: str, stage: str) -> None:
    assert release_stage(version) == stage


def test_this_build_is_an_alpha() -> None:
    assert __version__ == "0.16.0a1"
    assert release_stage(__version__) == "alpha"
