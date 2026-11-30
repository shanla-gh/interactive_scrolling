"""Theme tokens (Brief 010): three complete themes with accessible contrast."""

from __future__ import annotations

from dataclasses import fields

import pytest

from interactive_scrolling.ui.theme import THEMES, Tokens, stylesheet


def luminance(color: str) -> float:
    value = color.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_three_themes_with_every_token() -> None:
    assert set(THEMES) == {"black", "white", "gray"}
    for theme in THEMES.values():
        for f in fields(Tokens):
            if f.name == "name":
                continue
            value = getattr(theme, f.name)
            assert value.startswith("#") and len(value) == 7, (theme.name, f.name)


@pytest.mark.parametrize("name", ["black", "white", "gray"])
@pytest.mark.parametrize(
    ("foreground", "background", "minimum"),
    [
        ("text", "bg", 7.0),
        ("text", "surface_alt", 7.0),
        ("text_muted", "bg", 4.5),
        ("text_muted", "surface_alt", 4.5),
        ("text_subtle", "bg", 4.5),
        ("text_subtle", "surface_alt", 4.5),
        ("success", "bg", 4.5),
        ("warning", "bg", 4.5),
        ("danger", "bg", 4.5),
        ("danger", "danger_bg", 4.5),
        ("on_accent", "accent", 4.5),
        ("tooltip_text", "tooltip_bg", 4.5),
        ("text", "selected", 4.5),
        ("text_disabled", "bg", 2.9),
        ("focus", "bg", 3.0),
    ],
)
def test_contrast(name: str, foreground: str, background: str, minimum: float) -> None:
    t = THEMES[name]
    ratio = contrast(getattr(t, foreground), getattr(t, background))
    assert ratio >= minimum, f"{name}: {foreground} on {background} is {ratio:.2f}"


def test_themes_are_visibly_distinct() -> None:
    backgrounds = [luminance(t.bg) for t in THEMES.values()]
    for i, a in enumerate(backgrounds):
        for b in backgrounds[i + 1 :]:
            assert contrast_from_luminance(a, b) >= 1.8


def contrast_from_luminance(a: float, b: float) -> float:
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


def test_stylesheet_uses_only_its_theme_colours() -> None:
    import re

    for theme in THEMES.values():
        sheet = stylesheet(theme)
        own = {getattr(theme, f.name) for f in fields(Tokens) if f.name != "name"}
        used = set(re.findall(r"(?<![\w-])#[0-9a-f]{6}(?![0-9a-zA-Z])", sheet))
        assert used <= own, (theme.name, used - own)


def test_reduced_motion_moves_the_theme_toggle_instantly(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Brief 015 (CP 134.8): with Windows' animation effects off, nothing slides."""
    from interactive_scrolling.ui.motion_preference import ENV
    from interactive_scrolling.ui.sliding_toggle import theme_toggle

    monkeypatch.setenv(ENV, "1")
    toggle = theme_toggle()
    qtbot.addWidget(toggle)
    toggle.show()
    toggle.select("white")
    assert toggle._animation.state() != toggle._animation.State.Running
    assert toggle._pos == float(toggle.keys.index("white"))
    monkeypatch.setenv(ENV, "0")
    toggle.select("black")
    assert toggle._animation.state() == toggle._animation.State.Running
