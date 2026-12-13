# ruff: noqa: E501 - guide texts
"""Generate docs/research/DIRECTOR_DATA_COLLECTION_GUIDE_016.md (Brief 015, M133).

Step lists, durations and commands come from ``research/protocols.py``, so the guide cannot
drift from what the recording script prompts. Edit ``guide_text.md`` (the prose) or the plan
below, then run:

    .venv\\Scripts\\python.exe scripts\\research_guide_016\\make_guide.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from interactive_scrolling.research.protocols import PROTOCOLS  # noqa: E402

GB_PER_MIN = 0.3  # measured 253-286 MB/min for real 720p30 webcam frames
PY = r".venv\Scripts\python.exe"
REC = rf"{PY} scripts\research_record_015.py"
OUT = r"E:\interactive_scrolling\research_recordings"

LIGHT = {
    "L1": "L1 ordinary room light (ceiling light on, curtains as usual)",
    "L2": "L2 daylight from the window, no lamp",
    "L3": "L3 evening: room light plus a desk lamp pointed at the wall or at your face from the front-side (not into the camera)",
}

CAMERA_LAPTOP = "Integrated laptop webcam (camera index 0, Media Foundation)"
CONNECT_LAPTOP = (
    "Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app)."
)
POSITION = "Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens"
DISTANCE = "About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand)"
FRAMING = "Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt"
# Brief 016A: accept on *unique* images per second; a camera that repeats frames passes a
# delivered-rate check while the engine sees half the observations.
FPS_CHECK = (
    "At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. "
    "F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** "
    "and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light "
    "and record again"
)


def minutes(seconds: float) -> float:
    return seconds / 60


def storage(seconds: float, factor: float = 1.0) -> str:
    gb = minutes(seconds) * GB_PER_MIN * factor
    return f"about {gb * 1024:.0f} MB" if gb < 1 else f"about {gb:.1f} GB"


def steps_text(pid: str) -> tuple[str, str, str]:
    p = PROTOCOLS[pid]
    moves, order, reps = [], [], []
    for n, s in enumerate(p.steps, 1):
        order.append(f"{n}. ({s.seconds:.0f} s) {s.text}")
        if s.label != "ordinary_activity" or "Rest" not in s.text:
            moves.append(s.label)
        import re

        m = re.search(r"(\d+) times", s.text)
        if m:
            reps.append(f"{s.label} x{m.group(1)}")
    return (
        "As prompted on screen, step by step (the list below is exactly what the window shows)",
        "<br>".join(order),
        ", ".join(reps) or "see the prompts",
    )


CARDS: list[dict] = []


def card(**k: str) -> None:
    CARDS.append(k)


def protocol_card(
    rid: str,
    pid: str,
    role: str,
    objective: str,
    light: str,
    extra_args: str = "",
    speed: str = "",
    reset: str = "",
    retake: str = "",
    session: str = "",
    conditions: str = "",
) -> None:
    p = PROTOCOLS[pid]
    seconds = p.seconds + 3 + (1 if p.gaze else 0)
    moves, order, reps = steps_text(pid)
    role_args = "" if role == "development" else f" --role {role}"
    gaze = " --gaze-consent" if p.gaze else ""
    cond = {
        "L1": "laptop camera, room light",
        "L2": "laptop camera, daylight",
        "L3": "laptop camera, desk lamp",
    }[light] + (f", {conditions}" if conditions else "")
    cmd = f'{REC} --protocol {pid} --id {rid}{role_args} --conditions "{cond}" --consent{gaze}{extra_args}'
    label = {
        "development": "Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one",
        "validation": "As development: drafts from prompts, confirmed in the annotation tool in Brief 016; M / W / U keys during recording",
        "holdout": "Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen",
    }[role]
    card(
        id=rid,
        session=session,
        objective=objective + f" Protocol {pid}: {p.purpose}",
        role=role,
        camera=CAMERA_LAPTOP,
        connection=CONNECT_LAPTOP,
        resolution="1280x720 (the default)",
        fps="30 (the default; this webcam delivers 30 at most, measured)",
        fps_check=FPS_CHECK,
        position=POSITION,
        distance=DISTANCE if pid != "P04" else DISTANCE + "; step 4-5 move as prompted",
        framing=FRAMING
        if not p.gaze
        else "Face centred and fully visible, both eyes clear of glare; hands not needed",
        lighting=LIGHT[light],
        duration=f"{seconds:.0f} s ({p.seconds:.0f} s of prompts + {seconds - p.seconds:.0f} s start{' and sync flashes' if p.gaze else ''})",
        movements=moves,
        order=order,
        reps=reps,
        speed=speed
        or "Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app",
        reset=reset
        or "Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app",
        labeling=label,
        command=cmd,
        filename=f"{rid}\\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json"
        + (", gaze_calibration.json" if p.gaze else ""),
        directory=OUT,
        verification=f"{PY} scripts\\research_dataset_015.py verify {rid}  →  '{rid}: ok'",
        storage=storage(seconds),
        retake=retake
        or "Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2",
    )


# ------------------------------------------------------------------ the plan

protocol_card(
    "D016-00",
    "P00",
    "development",
    "Preflight: camera, light, framing and the measured frame rate on the day. Not used as training data.",
    "L1",
    session="0",
)
DEV = [
    (
        "D016-01",
        "P01",
        "The phase-lock material: upward strokes with their natural returns at four speeds.",
    ),
    ("D016-02", "P02", "Down, left and right strokes, single and rhythmic, with natural returns."),
    (
        "D016-03",
        "P03",
        "Natural return versus deliberate opposite, missed-stroke recovery, entering, occlusion, leaving.",
    ),
    ("D016-04", "P04", "Whole-hand motion, distance, amplitude, relaxed versus deliberate."),
    (
        "D016-05",
        "P05",
        "Existing static gestures and the Brief 016 candidates (circles, double fists) with their look-alikes.",
    ),
    ("D016-06", "P06", "Arbitration conflicts between gestures."),
]
for rid, pid, obj in DEV:
    protocol_card(rid, pid, "development", obj, "L1", session="A")
protocol_card(
    "D016-07",
    "P01",
    "development",
    "Both hands: the upward strokes and their returns with your OTHER hand (the engine must not depend on which hand scrolls).",
    "L1",
    session="A",
    conditions="other hand",
)
protocol_card(
    "D016-G1",
    "G01",
    "development",
    "Gaze spatial accuracy (nine regions), still and moving head.",
    "L1",
    session="A",
)
protocol_card(
    "D016-G2",
    "G02",
    "development",
    "Gaze at distance, head rotation, look-away, eyes closed, off-video.",
    "L1",
    session="A",
)
VAL = [
    ("V016-01", "P01", "Validation of upward strokes in different light."),
    ("V016-02", "P02", "Validation of down and horizontal strokes in different light."),
    ("V016-03", "P05", "Validation of static gestures and candidates in different light."),
]
for rid, pid, obj in VAL:
    protocol_card(rid, pid, "validation", obj, "L2", session="B")
protocol_card(
    "V016-G1", "G01", "validation", "Gaze accuracy under a desk lamp (lighting).", "L3", session="B"
)
HOLD = [
    ("H016-01", "P01", "Independent evaluation of upward strokes and the phase lock."),
    ("H016-02", "P02", "Independent evaluation of down and horizontal strokes."),
    ("H016-03", "P03", "Independent evaluation of returns, reversal and recovery."),
    ("H016-04", "P05", "Independent evaluation of static gestures and the new candidates."),
]
for rid, pid, obj in HOLD:
    protocol_card(rid, pid, "holdout", obj, "L1", session="C")
protocol_card(
    "H016-G1",
    "G01",
    "holdout",
    "Independent gaze evaluation after a fresh calibration (never used for fitting).",
    "L1",
    session="C",
)
protocol_card(
    "H016-G2",
    "G02",
    "holdout",
    "Independent gaze evaluation of distance, rotation, look-away and closure.",
    "L1",
    session="C",
)


def negative_card(rid: str, role: str, mins: int, session: str, what: str, light: str) -> None:
    seconds = mins * 60 + 3
    role_args = "" if role == "development" else f" --role {role}"
    card(
        id=rid,
        session=session,
        objective=f"Ordinary activity with no commands intended (false-recognition exposure). {what}",
        role=role,
        camera=CAMERA_LAPTOP,
        connection=CONNECT_LAPTOP,
        resolution="1280x720",
        fps="30",
        fps_check=FPS_CHECK,
        position=POSITION,
        distance=DISTANCE,
        framing=FRAMING,
        lighting=LIGHT[light],
        duration=f"{mins} min (+3 s start)",
        movements=[what],
        order=[
            "Do these in any order, at your own pace, each several times: type on the keyboard; pick up and use your phone; drink from a glass or cup; adjust headphones or glasses; touch your face and hair; talk with your hands (a phone call or explaining something aloud); reach for something on the desk; move or turn the chair; rest; open and close your hands without meaning anything"
        ],
        reps="Each activity at least twice; nothing intentionally gesture-like",
        speed="Natural, unhurried; do not avoid moves that look like gestures, that is what is being measured",
        reset="Not applicable",
        labeling="No prompts: the whole recording is ordinary activity. Press M only if you did make an intended gesture by accident",
        command=f'{REC} --protocol N01 --minutes {mins} --id {rid}{role_args} --conditions "{what}" --consent',
        filename=f"{rid}\\ (folder)",
        directory=OUT,
        verification=f"{PY} scripts\\research_dataset_015.py verify {rid}",
        storage=storage(seconds),
        retake="Technical failures only (as above). Do not retake because the activity felt unnatural",
    )


negative_card("D016-N1", "development", 10, "A", "hands busy in view: desk activity", "L1")
negative_card("V016-N1", "validation", 5, "B", "hands busy in view: desk activity", "L2")
negative_card("H016-N1", "holdout", 10, "C", "hands busy in view: desk activity", "L1")
negative_card(
    "H016-N2",
    "holdout",
    10,
    "C",
    "hands mostly out of view: talking, phone below the desk, leaning back",
    "L1",
)


def live_card(rid: str, role: str, session: str, light: str) -> None:
    use_as = {"development": "Development data", "holdout": "Independent evaluation (holdout)"}[
        role
    ]
    card(
        id=rid,
        session=session,
        objective="Natural Shorts scrolling in Live mode with real consequences: how the engine behaves in real use (phase-lock rate, return errors, missed commands).",
        role=role,
        camera=CAMERA_LAPTOP,
        connection=CONNECT_LAPTOP,
        resolution="1280x720 (Settings > Camera, the default)",
        fps="30 (default)",
        fps_check="Settings > Advanced > Research recording shows after stopping: 'N frames, D dropped, F fps (unique U fps)'. Accept **U >= 25** and D <= 1 %",
        position=POSITION,
        distance=DISTANCE,
        framing=FRAMING,
        lighting=LIGHT[light],
        duration="10 minutes (Stop after: 10 minutes; it stops by itself)",
        movements=["Scroll YouTube Shorts with gestures exactly as you normally would"],
        order=["Watch and scroll as you like: skip, go back, pause, like. No prompts"],
        reps="Whatever you naturally do (usually 60-150 strokes in 10 minutes)",
        speed="Natural; do not slow down or exaggerate to help the app",
        reset="Natural",
        labeling="Press Ctrl+Alt+M when a gesture was missed, Ctrl+Alt+W when the app did something you did not intend, Ctrl+Alt+U when unsure (system-wide shortcuts, like the emergency Ctrl+Alt+D; the REC sign lists them when they are active). Check once at the start: press Ctrl+Alt+U with the browser in front and look for 'MARKED' on the camera view. Every action and its result is recorded automatically. "
        + (
            "Annotated in Brief 016."
            if role != "holdout"
            else "Not watched or annotated before the freeze."
        ),
        command=rf"{PY} -m interactive_scrolling   (then in the app: Start camera; Settings > Advanced > Research recording: Folder {OUT}, Stop after 10 minutes, Use as '{use_as}', Recording id {rid}, tick the consent box, Start research recording; set Gesture control to Live; open Shorts in the paired browser)",
        filename=f"{rid}\\ (folder)",
        directory=OUT
        + " (choose it once with Choose...; the default folder is on drive C:, which is nearly full)",
        verification=f"{PY} scripts\\research_dataset_015.py verify {rid}",
        storage=storage(600),
        retake="Technical failures only: browser not connected, camera stopped, recording stopped early by low disk space. A session full of misrecognitions is exactly the data needed: keep it",
    )


live_card("D016-S1", "development", "A", "L1")
live_card("H016-S1", "holdout", "C", "L1")


def iphone_card(rid: str, pid: str, objective: str) -> None:
    p = PROTOCOLS[pid]
    seconds = p.seconds + 10
    card(
        id=rid,
        session="A (optional)",
        objective=objective,
        role="development",
        camera="iPhone main (1x) rear camera, or the front camera if you prefer to see yourself; same one for all three",
        connection="None while recording: the iPhone records on its own (offline). Afterwards copy the .MOV to the PC with the cable (File Explorer > Apple iPhone > Internal Storage > DCIM) and import it (command)",
        resolution="1080p HD (Settings > Camera > Record Video)",
        fps="60 (same setting); the import reports the real rate from the file's own timestamps",
        fps_check="The import prints 'N frames, F fps measured from the file's timestamps'. Accept F >= 50",
        position="Phone in a stand or leaning against something stable just above or beside the laptop camera, landscape, looking at you from roughly the same angle; do not hold it",
        distance=DISTANCE,
        framing=FRAMING if not p.gaze else "Face fully visible",
        lighting=LIGHT["L1"],
        duration=f"{seconds:.0f} s (start the phone, then the laptop recording; stop the phone after the laptop finishes)",
        movements=[
            "The laptop protocol " + pid + " runs at the same time; the phone simply films it"
        ],
        order=[
            "Start the phone recording; start the laptop command; "
            + (
                "when 'Get ready' appears, CLAP once clearly in front of both cameras; "
                if not p.gaze
                else "the protocol's white sync flash at the start and end aligns the two videos; "
            )
            + "perform the protocol; stop the phone after the laptop window says Done"
        ],
        reps="As the protocol",
        speed="As the protocol",
        reset="As the protocol",
        labeling="The laptop take's labels transfer to the phone video through the clap / flash alignment (Brief 016)",
        command=f'{PY} scripts\\research_import_015.py "<path to the copied .MOV>" --id {rid} --protocol {pid} --camera "iPhone, 1080p60" --conditions "same sitting as the laptop take" --consent',
        filename=f"{rid}\\ (folder); the original .MOV stays where you copied it",
        directory=OUT,
        verification=f"{PY} scripts\\research_dataset_015.py verify {rid}",
        storage=storage(seconds, 4.3)
        + " for the imported copy (1080p60 is about 4x the 720p30 rate) plus the original .MOV (about 0.1-0.2 GB per minute)",
        retake="Phone fell or moved, the clap is not visible to both cameras, or the phone stopped. The laptop take still counts on its own",
    )


iphone_card(
    "I016-01",
    "P01",
    "Camera comparison: the same upward strokes filmed at 60 fps by the iPhone and at 30 fps by the laptop (record together with D016-01)",
)
iphone_card(
    "I016-02",
    "P05",
    "Camera comparison for circles and double fists (record together with D016-05)",
)
iphone_card("I016-03", "G01", "Camera comparison for gaze (record together with D016-G1)")

FIELDS = [
    ("id", "1. Recording ID"),
    ("objective", "2. Research objective"),
    ("role", "3. Dataset role"),
    ("camera", "4. Camera"),
    ("connection", "5. Connection method"),
    ("resolution", "6. Requested resolution"),
    ("fps", "7. Requested FPS"),
    ("fps_check", "8. Actual FPS verification"),
    ("position", "9. Camera position"),
    ("distance", "10. Camera distance"),
    ("framing", "11. Framing"),
    ("lighting", "12. Lighting"),
    ("duration", "13. Exact duration"),
    ("movements", "14. Exact movements"),
    ("order", "15. Movement order"),
    ("reps", "16. Repetitions"),
    ("speed", "17. Speed variation"),
    ("reset", "18. Natural reset"),
    ("labeling", "19. Labelling method"),
    ("command", "20. PowerShell command"),
    ("filename", "21. Expected output"),
    ("directory", "22. Output directory"),
    ("verification", "23. Verification"),
    ("storage", "24. Estimated storage"),
    ("retake", "25. Retake only if"),
]


def cell(value: object) -> str:
    if isinstance(value, list):
        value = "<br>".join(str(v) for v in value)
    text = str(value).replace("|", "\\|")
    return text


TIERS = {
    "Essential": (
        "D016-00",
        "D016-01",
        "D016-02",
        "D016-03",
        "D016-05",  # Brief 016A: the only real circles and double fists
        "D016-N1",
        "D016-S1",
        "H016-01",
        "H016-02",
        "H016-03",
        "H016-N1",
        "H016-N2",
        "H016-S1",
    ),
    "High value": (
        "D016-06",
        "D016-07",
        "D016-G1",
        "D016-G2",
        "H016-04",
        "H016-G1",
        "H016-G2",
        "V016-01",
        "V016-02",
        "V016-03",
        "V016-N1",
    ),
    "Optional": ("D016-04", "V016-G1", "I016-01", "I016-02", "I016-03"),
}
TIER_OF = {rid: tier for tier, ids in TIERS.items() for rid in ids}
TIER_LABEL = {"D016-05": "Essential since Brief 016A"}


def render_card(c: dict) -> str:
    lines = [
        f"#### {c['id']}  ({TIER_LABEL.get(c['id'], TIER_OF.get(c['id'], 'Optional'))}; session {c['session']}, {c['role']})",
        "",
        "| Field | Value |",
        "|---|---|",
    ]
    for key, title in FIELDS:
        value = c[key]
        if key == "command":
            value = f"`{value}`"
        if key == "movements" and isinstance(value, list):
            value = ", ".join(dict.fromkeys(value))
        lines.append(f"| {title} | {cell(value)} |")
    return "\n".join(lines) + "\n"


def _seconds(c: dict) -> float:
    import re

    d = c["duration"]
    n = float(re.match(r"(\d+)", d).group(1))
    return n * 60 if "min" in d.split("(")[0] else n


def total(session: str) -> tuple[float, float]:
    secs = 0.0
    for c in CARDS:
        if c["session"] != session:
            continue
        d = c["duration"]
        import re

        if "min" in d.split("(")[0]:
            secs += float(re.match(r"(\d+)", d).group(1)) * 60
        else:
            secs += float(re.match(r"(\d+)", d).group(1))
    return secs / 60, secs / 60 * GB_PER_MIN


rows = []
for s in ("0", "A", "B", "C"):
    m, gb = total(s)
    rows.append((s, m, gb))
iph_m = (
    sum(float(c["duration"].split(" ")[0]) for c in CARDS if c["session"] == "A (optional)") / 60
)

body = Path(__file__).with_name("guide_text.md").read_text(encoding="utf-8")


def length(m: float) -> str:
    return f"{m * 60:.0f} s" if m < 1 else f"{m:.0f} min"


summary = "\n".join(f"| {s} | {length(m)} | {gb:.1f} GB |" for s, m, gb in rows)
summary += f"\n| A, optional iPhone | {iph_m:.0f} min (filmed during D016-01, D016-05, D016-G1) | about {iph_m * GB_PER_MIN * 4.3 + iph_m * 0.15:.1f} GB |"
missing = [c["id"] for c in CARDS if c["id"] not in TIER_OF]
assert not missing, f"cards without a tier: {missing}"
priority = "\n".join(
    f"| {tier} | {', '.join(ids)} | {round(sum(_seconds(c) for c in CARDS if c['id'] in ids) / 60)} min |"
    for tier, ids in TIERS.items()
)
total_m = sum(m for _, m, _ in rows)
body = (
    body.replace("{{PRIORITY}}", priority)
    .replace("{{SUMMARY}}", summary)
    .replace("{{TOTAL_MIN}}", f"{total_m:.0f}")
    .replace("{{TOTAL_GB}}", f"{total_m * GB_PER_MIN:.0f}")
)
cards_by_session = {}
for c in CARDS:
    cards_by_session.setdefault(c["session"], []).append(render_card(c))
for key, marker in (
    ("0", "{{CARDS_0}}"),
    ("A", "{{CARDS_A}}"),
    ("B", "{{CARDS_B}}"),
    ("C", "{{CARDS_C}}"),
    ("A (optional)", "{{CARDS_I}}"),
):
    body = body.replace(marker, "\n".join(cards_by_session[key]))
(ROOT / "docs" / "research" / "DIRECTOR_DATA_COLLECTION_GUIDE_016.md").write_text(
    body, encoding="utf-8", newline="\n"
)
print(
    len(CARDS),
    "cards;",
    [(s, round(m, 1), round(gb, 1)) for s, m, gb in rows],
    "iphone",
    round(iph_m, 1),
)
