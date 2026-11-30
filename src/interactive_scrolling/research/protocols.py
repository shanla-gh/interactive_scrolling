# ruff: noqa: E501 - prompt texts are kept whole
"""Recording protocols for Computer Vision Evolution data collection (Brief 015, M133).

One source of truth for ``scripts/research_record_015.py`` and the Director Data Collection
Guide. A protocol is a list of steps; each step is a timed prompt (``label`` is the *prompted*
intent: it seeds annotations as ``source="prompt"``, which the Director confirms or corrects -
prompts are never assumed to be performed perfectly) or a gaze target sequence. ``free``
protocols (natural scrolling, negative activity) run for a chosen number of minutes with
manual markers only.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Step:
    label: str
    seconds: float
    text: str
    targets: tuple[tuple[float, float], ...] = ()
    """Gaze steps: target positions as fractions of the screen (x, y), shown in order."""


@dataclass(frozen=True)
class Protocol:
    id: str
    title: str
    purpose: str
    steps: tuple[Step, ...] = ()
    free: bool = False
    gaze: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def seconds(self) -> float:
        return sum(s.seconds for s in self.steps)


REST = Step("ordinary_activity", 4, "Rest your hands normally (no gestures).")
GRID9 = tuple((x, y) for y in (0.15, 0.5, 0.85) for x in (0.15, 0.5, 0.85))

PROTOCOLS: dict[str, Protocol] = {
    "P00": Protocol(
        "P00",
        "Preflight",
        "Camera, light and framing check; measures the real frame rate. Not training data.",
        (
            Step("ordinary_activity", 10, "Sit as you normally scroll. Show one hand, then rest."),
            Step("intended_up", 10, "Point and swipe UP three times, at your normal speed."),
        ),
    ),
    "P01": Protocol(
        "P01",
        "Upward strokes and their natural returns",
        "Fast and slow upward finger strokes with the natural way back: the phase-lock material "
        "(a missed up whose return is read as down).",
        (
            REST,
            Step(
                "intended_up",
                20,
                "Swipe UP, then let the finger come back however it naturally does. 6 times, normal speed.",
            ),
            REST,
            Step("intended_up", 20, "Quick FLICKS up with the finger (wrist still). 6 times."),
            REST,
            Step("intended_up", 20, "SLOW, clear swipes up. 4 times."),
            REST,
            Step(
                "intended_up",
                20,
                "Scroll UP rhythmically as when skipping Shorts, 8 times in a row.",
            ),
        ),
    ),
    "P02": Protocol(
        "P02",
        "Downward and horizontal strokes",
        "Down, left and right with natural returns, both speeds.",
        (
            REST,
            Step("intended_down", 20, "Swipe DOWN, let the finger return naturally. 6 times."),
            REST,
            Step("intended_down", 20, "Scroll DOWN rhythmically, 6 times in a row."),
            REST,
            Step("intended_left", 15, "Swipe to YOUR LEFT, 5 times."),
            REST,
            Step("intended_right", 15, "Swipe to YOUR RIGHT, 5 times."),
        ),
    ),
    "P03": Protocol(
        "P03",
        "Reset, reversal and recovery",
        "Distinguish a natural return from a deliberate opposite command; a deliberately missed "
        "first stroke and what happens next; the hand entering and leaving the picture.",
        (
            REST,
            Step("intended_up", 20, "UP, pause one second, then a clear DOWN. Repeat 4 times."),
            REST,
            Step(
                "ambiguous",
                20,
                "Make a SMALL, half-hearted up that should not count, then a real UP. 4 times.",
            ),
            REST,
            Step("intended_up", 15, "Bring your hand INTO the picture already moving up, 4 times."),
            REST,
            Step(
                "intended_up",
                15,
                "Swipe UP while your OTHER hand briefly passes in front of it, 3 times.",
            ),
            REST,
            Step(
                "ordinary_activity",
                15,
                "Move your hand in and out of the picture without gestures.",
            ),
        ),
    ),
    "P04": Protocol(
        "P04",
        "Whole hand, distance and amplitude",
        "Whole-hand directional motion (open, relaxed, fist) and the same finger stroke at two "
        "distances and two sizes.",
        (
            REST,
            Step("intended_up", 15, "Whole hand, open palm: move UP 4 times."),
            Step("intended_down", 15, "Whole hand, any shape: move DOWN 4 times."),
            REST,
            Step("intended_up", 15, "Lean back (about 30 cm further): finger swipes UP, 4 times."),
            Step("intended_up", 15, "Lean in (about 20 cm closer): finger swipes UP, 4 times."),
            REST,
            Step("intended_up", 15, "Very SMALL but intended swipes UP, 5 times."),
            Step("intended_up", 15, "LARGE swipes UP, 4 times."),
            REST,
            Step("intended_up", 15, "RELAXED, lazy swipes UP, as when tired. 5 times."),
            Step("intended_down", 15, "RELAXED, lazy swipes DOWN. 5 times."),
        ),
    ),
    "P05": Protocol(
        "P05",
        "Static gestures and new gesture candidates",
        "Open palm and half-heart (existing), circles and double fists (Brief 016 research), and "
        "the ordinary hand movements they must not be confused with.",
        (
            REST,
            Step("open_palm", 15, "Show an OPEN PALM, hold one second, lower. 4 times."),
            Step("half_heart", 15, "Show the HALF-HEART, hold, lower. 4 times."),
            REST,
            Step(
                "circle_cw",
                20,
                "Draw CLOCKWISE circles with the FINGER, 4 times (natural circles).",
            ),
            Step("circle_ccw", 20, "Draw COUNTER-CLOCKWISE circles with the FINGER, 4 times."),
            Step("circle_cw", 20, "Whole hand: CLOCKWISE circles, 3 times."),
            Step("circle_ccw", 20, "Whole hand: COUNTER-CLOCKWISE circles, 3 times."),
            REST,
            Step(
                "double_fist_right",
                20,
                "RIGHT hand: open, close, open, close (a double fist). 4 times.",
            ),
            Step("double_fist_left", 20, "LEFT hand: double fist, 4 times."),
            Step(
                "ordinary_activity",
                20,
                "Open and close your hands casually, as people do without meaning anything.",
            ),
        ),
    ),
    "P06": Protocol(
        "P06",
        "Gesture arbitration conflicts",
        "Moments where two gestures could both be read: the material for deciding which wins.",
        (
            REST,
            Step("open_palm", 15, "Open your palm WHILE moving the hand upward, 3 times."),
            Step("intended_up", 15, "Swipe UP and end with an open hand, 3 times."),
            REST,
            Step(
                "circle_cw", 20, "Start a CLOCKWISE finger circle with an upward stroke, 3 times."
            ),
            Step("intended_up", 15, "Swipe UP with a slight curve (not a circle), 4 times."),
            REST,
            Step(
                "double_fist_right",
                15,
                "RIGHT-hand double fist while the hand drifts sideways, 3 times.",
            ),
            Step("half_heart", 15, "Form the HALF-HEART while moving the hand slightly, 3 times."),
        ),
    ),
    "N01": Protocol(
        "N01",
        "Ordinary activity (negative)",
        "Real behaviour with no commands intended: typing, phone, drinking, headphones, face, "
        "talking with hands, reaching, chair moves, resting.",
        free=True,
        notes=(
            "Do whatever you would normally do at the desk. Press M if you notice a gesture you did intend.",
        ),
    ),
    "S01": Protocol(
        "S01",
        "Natural scrolling session",
        "Real Shorts viewing with your natural motion. Mark every missed or wrong command with "
        "the keys (M = missed, W = wrong, U = unsure).",
        free=True,
        notes=(
            "Runs in Test Mode by default: the app records what it would have done but does not act.",
        ),
    ),
    "G01": Protocol(
        "G01",
        "Gaze targets (nine regions)",
        "Known on-screen targets with raw face video: spatial accuracy ground truth.",
        (
            Step(
                "gaze_targets", 40, "Look at each dot until it moves. Keep your head still.", GRID9
            ),
            Step(
                "gaze_targets",
                40,
                "Same dots, now move your head slowly while looking at each dot.",
                GRID9,
            ),
        ),
        gaze=True,
    ),
    "G02": Protocol(
        "G02",
        "Gaze: distance, closure and looking away",
        "Look-away and eye-closure examples and two viewing distances.",
        (
            Step("gaze_targets", 25, "Lean back about 30 cm and look at each dot.", GRID9),
            Step(
                "gaze_look_away", 10, "Look AWAY from the screen (out of the window, at the desk)."
            ),
            Step(
                "gaze_targets",
                20,
                "Keep looking at the centre dot and slowly turn your head left, right, up and down.",
                ((0.5, 0.5),),
            ),
            Step("gaze_eyes_closed", 6, "Close your eyes."),
            Step(
                "gaze_off_video", 10, "Look at the screen but OUTSIDE the video (corners, taskbar)."
            ),
        ),
        gaze=True,
    ),
}
