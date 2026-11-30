# ruff: noqa: E501 - evidence text cards and chart titles are kept on one line each
"""Brief 014 evidence: charts and cards drawn from the measurement files in ``reports/b14``.

Every item states its data: development recordings (replayed landmarks), the independent
H013-01 evaluation, synthetic tests, or one-computer measurements. Output goes to ``--out``
(``screenshots/brief014``, never committed) with an ``INDEX.md`` mapping the 32 evidence items
of the brief to files.

Usage: python scripts/capture_014.py --out screenshots/brief014
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "reports" / "b14"
INDEX: list[tuple[str, str, str]] = []


def load(name: str):  # type: ignore[no-untyped-def]
    p = R / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def save(fig, out: Path, name: str, items: str, note: str) -> None:  # type: ignore[no-untyped-def]
    fig.tight_layout()
    fig.savefig(out / name, dpi=110)
    plt.close(fig)
    INDEX.append((items, name, note))


def card(out: Path, name: str, items: str, title: str, lines: list[str], note: str) -> None:
    fig = plt.figure(figsize=(11, 0.9 + 0.3 * len(lines)))
    fig.text(0.02, 0.93, title, fontsize=13, weight="bold", va="top")
    for i, line in enumerate(lines):
        fig.text(
            0.02,
            0.82 - i * (0.78 / max(len(lines), 1)),
            line,
            fontsize=9.5,
            va="top",
            family="monospace",
        )
    save(fig, out, name, items, note)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)

    inv = load("recording_inventory.json") or {}
    lines = []
    for path, r in inv.items():
        lines.append(
            f"{Path(path).name}: {r['frames']} frames, {r['duration_s']} s, {r['fps']} fps, sha256 {r['sha256'][:12]}"
        )
        if "labels" in r:
            lines.append(
                f"   frames with a hand {r['frames_with_hand']}, two hands {r['frames_two_hands']}, intervals median {r['interval_ms']['median']} ms p95 {r['interval_ms']['p95']} max {r['interval_ms']['max']} ms"
            )
        else:
            lines.append("   " + r["note"])
    lines += ["No new gaze recording. Landmarks only (no images) in every hand recording."]
    card(
        out,
        "01_02_inventory_and_separation.png",
        "1, 2",
        "New recording inventory and dataset separation",
        [
            *lines,
            "Development: the two s13 sessions. Independent: H013-01 (run once, frozen commit c1f2cf8).",
            "Historical regression set: the four recordings of Briefs 006-013 (gate pinned to them).",
        ],
        "manifests",
    )

    base = load("baseline_dev14.json") or {}
    hold = load("holdout_H013-01.json") or {}
    if base:
        fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
        dirs = ["up", "down", "left", "right"]
        for k, (key, tag) in enumerate(
            (
                ("default | recorded", "development, default"),
                ("personal | recorded", "development, personal"),
            )
        ):
            pd = base[key]["per_direction"]
            axes[0].bar(
                [i + k * 0.27 for i in range(4)], [pd[d]["recall"] for d in dirs], 0.27, label=tag
            )
            axes[1].bar(
                [i + k * 0.27 for i in range(4)],
                [pd[d]["precision"] or 0 for d in dirs],
                0.27,
                label=tag,
            )
        if hold:
            pd = hold["default"]["per_direction"]
            axes[0].bar(
                [i + 2 * 0.27 for i in range(4)],
                [pd[d]["recall"] for d in dirs],
                0.27,
                label="H013-01 independent, default",
            )
            axes[1].bar(
                [i + 2 * 0.27 for i in range(4)],
                [pd[d]["precision"] or 0 for d in dirs],
                0.27,
                label="H013-01 independent, default",
            )
        for ax, t in zip(axes, ("recall", "precision"), strict=True):
            ax.axhline(0.95, color="#c33", ls="--", lw=1)
            ax.set_xticks([i + 0.27 for i in range(4)])
            ax.set_xticklabels(dirs)
            ax.set_title(f"{t} per direction (target 0.95 dashed)")
        axes[0].legend(fontsize=8)
        save(
            fig,
            out,
            "03_13_14_baseline_and_independent.png",
            "3, 13, 14, 19",
            "development replay + independent H013-01 (engine 0.13 = frozen candidate)",
        )
    card(
        out,
        "04_05_06_failure_timelines.png",
        "4, 5, 6",
        "Failure timelines (development data, frame level)",
        [
            "Rhythmic up (right hand): 2.320 up rejected (pose 0.33/0.5) -> 3.023 DOWN (its return)",
            "   -> every later real up rejected as 'return of previous swipe' -> 5 Down, 0 Up.",
            "Left (left hand): first left not_armed -> its return fires RIGHT -> 5 Right, 0 Left.",
            "Down with return: down committed as horizontal -> 'diagonal' -> its return fires UP.",
            "Duplicates: time-aligned scoring finds 0 strokes with two events; the prompt-based",
            "   'duplicates' are extra repetitions (flick up: 9 upward strokes for a prompt of 5).",
            "Full traces: scripts/motion_trace_013.py <recording> --label <label> --events-only",
        ],
        "development recordings",
    )
    strokes = load("strokes_dev14.json") or []
    if strokes:
        fig, axes = plt.subplots(1, 3, figsize=(15, 4))
        for ax, f, t in zip(
            axes,
            ("amp", "peak", "dur"),
            ("amplitude (palms)", "peak speed (palms/s)", "duration (s)"),
            strict=True,
        ):
            for kind in ("stroke", "return"):
                vals = [
                    r[f]
                    for r in strokes
                    if r["point"] == "tip" and r["kind"] == kind and r["dir"] in ("up", "down")
                ]
                ax.hist(vals, bins=30, alpha=0.5, label=kind, range=(0, 3 if f != "peak" else 30))
            ax.set_title(t)
            ax.legend()
        fig.suptitle(
            "6 / 7. Stroke vs return (fingertip, vertical, development data): amplitude identical, speed overlaps; pairwise stroke faster 83 %"
        )
        save(fig, out, "06_07_stroke_vs_return.png", "6, 7", "development recordings")
    card(
        out,
        "07_08_09_10_architectures.png",
        "7, 8, 9, 10, 17",
        "Finger / whole-hand / hybrid / alternative architectures (development data, default)",
        [
            "profile   correct  wrong  neg/150s     |  experiment                     correct wrong  neg",
            "default     71      22      8          |  X2 arbiter v1/v2/v3             59/62/63 18/21/18  7",
            "personal    71      23      9          |  X3 pose other / any              69/73  37/42  11/14",
            "finger      67      22      3          |  X1 open-palm whole hand            72     22     8",
            "hybrid      73      22      3          |  X5 re-commit direction             68     22     8",
            "                                       |  X7 distance 0.6 / 0.7            73/72  24/24   8/9",
            "Z pose-free segmentation: 54/52/47 correct, 44-54 false events in 150 s (rejected)",
            "F logistic model, session-separated: 75 % vs speed rule 77-80 % (rejected)",
            "Full ledger: docs/benchmarks/MOTION_EXPERIMENTS_014.md",
        ],
        "development recordings",
    )
    card(
        out,
        "11_12_tracking_and_camera.png",
        "11, 12",
        "Tracking backend and camera timing",
        [
            "Camera (Brief 013 probe): every mode delivers about 30 fps (60/120 claimed, not delivered).",
            "New recordings: 30.0 fps overall; intervals median 32 ms, p95 50 ms, max 86 ms; 5 % > 50 ms.",
            "Hand present in 55-100 % of the frames of failing segments (left-hand rhythm: 233/421).",
            "Alternative hand models: not evaluated (minimum hardware; no image data for offline tests).",
            "Optical flow / image assistance: not evaluable (landmark-only recordings).",
        ],
        "recordings + Brief 013 probe",
    )
    neg = (base or {}).get("default | recorded", {}).get("negatives_by", {})
    card(
        out,
        "15_negative_activity.png",
        "15",
        "Negative activity (recognitions, not executed actions)",
        [
            f"development default: {sum(neg.values())} in 150 s ({base['default | recorded']['negatives_per_min'] if base else '-'} per minute): {neg}",
            "development finger/hybrid: 3 in 150 s (1.2 per minute)",
            f"independent H013-01: {hold['default']['negatives'] if hold else '-'} in {hold['default']['negative_s'] if hold else '-'} s",
            "No 30-minute negative recording exists: the 30-minute target cannot be assessed.",
        ],
        "development + independent",
    )
    if base:
        lat = base["default | recorded"]["latency_s"]
        card(
            out,
            "16_latency.png",
            "16",
            "Latency decomposition (development data, default)",
            [
                f"stroke start -> qualified: median {lat['duration']['median']} s, p95 {lat['duration']['p95']} s",
                f"qualified -> confirmed (decision): median {lat['decision']['median']} s, p95 {lat['decision']['p95']} s, max {lat['decision']['max']} s",
                "   Up: 0/47 waited. Down: 43/46 waited (median 0.37 s): the flick-recovery rule",
                f"confirm (sum): p95 {lat['confirm']['p95']} s, p99 {lat['confirm']['p99']} s",
                "capture -> engine 10.1 ms median; dispatch -> verified 150.6 ms (scripted browser) (Brief 013 replay)",
            ],
            "development replay",
        )
    if hold:
        card(
            out,
            "18_19_frozen_and_independent.png",
            "18, 19",
            "Frozen candidate and the independent H013-01 result",
            [
                f"commit {hold['commit'][:10]}  recording sha256 {hold['sha256'][:16]}  rules: {hold['rules']}",
                f"default:  {hold['default']['correct']}/{hold['default']['expected']} correct, wrong {hold['default']['wrong']}, true dup 0, negatives {hold['default']['negatives']} in {hold['default']['negative_s']} s",
                f"          aligned {hold['default']['aligned']}",
                f"personal: {hold['personal']['correct']}/{hold['personal']['expected']} correct, wrong {hold['personal']['wrong']}",
                "Whole-hand 0/8, rhythmic up 1/6, left 2/4 (3 wrong). Run once; not used for tuning.",
            ],
            "independent evaluation",
        )
    look = load("gaze_lookaway.json") or {}
    if look:
        fig, ax = plt.subplots(figsize=(10, 4.5))
        margins = list(look)
        for seg in ("look_away", "transitions", "head_moves_eyes_fixed", "corners", "distance_far"):
            ax.plot(
                [float(m) for m in margins],
                [look[m]["live_shown"].get(seg) for m in margins],
                marker="o",
                label=seg,
            )
        ax.set_xlabel("calibrated-range margin (shipped 0.5)")
        ax.set_ylabel("share of observations with a visible point")
        ax.legend(fontsize=8)
        ax.set_title(
            "20 / 21. Look-away vs on-screen visibility (development protocol-2 recording)"
        )
        save(fig, out, "20_21_gaze_lookaway.png", "20, 21", "development recording (aggregate)")
    card(
        out,
        "22_normal_mode.png",
        "22",
        "Normal Mode mapping",
        [
            "Unchanged since Brief 013; tests pass (synthetic geometry + real Chromium). Physical check pending."
        ],
        "tests",
    )
    wv = load("webview2_player.json") or []
    card(
        out,
        "23_webview2_vs_webengine.png",
        "23",
        "WebView2 vs Qt WebEngine (official player, 5 public Shorts, this computer)",
        [
            "                    WebView2            Qt WebEngine",
            "played              5/5                 5/5",
            "first playing       0.78-3.1 s          0.65-2.2 s",
            "pause / resume      0.022 / 0.27-0.30   0.03 / 0.28-0.30 s",
            "memory              0.80-0.90 GB        0.56-0.77 GB",
            "package             +about 4 MB         +about 300 MB",
            f"WebView2 rows measured: {sum(1 for r in wv if 'video' in r)}; frozen build plays (5.6 s cold)",
        ],
        "real YouTube via the official player",
    )
    for i, name in enumerate(("shared_feed_sync2.json", "shared_feed_sync3.json"), 1):
        d = load(name)
        if not d:
            continue
        s = d["samples"]
        fig, ax = plt.subplots(figsize=(11, 4))
        ax.plot([x["t"] for x in s], [x["host_pos"] for x in s], label="Host (simulated timeline)")
        ax.plot(
            [x["t"] for x in s], [x["guest_pos"] for x in s], label="Guest WebView2 player (real)"
        )
        ax.set_xlabel("s")
        ax.set_ylabel("position (s)")
        ax.legend()
        ax.set_title(
            f"24 / 25. Shared Feed sync run {i}: median error {d['position_error_s']['median']} s, pause {d['pause_propagation_s']} s, change {d['video_change_to_playing_s']} s"
        )
        save(
            fig,
            out,
            f"24_25_shared_feed_sync_run{i}.png",
            "24, 25",
            "real Guest player, simulated Host timeline, one computer",
        )
    stress = (
        (R / "session_tls_stress.txt").read_text(encoding="utf-8").strip()
        if (R / "session_tls_stress.txt").is_file()
        else "-"
    )
    card(
        out,
        "26_encrypted_session.png",
        "26",
        "Encrypted session (Co-op protocol 2)",
        [
            "Every session channel over TLS 1.3; certificate fingerprint inside both authentication MACs.",
            "Tests: plain client refused; relay certificate refused; replay/forgery closes the session;",
            "       25 sequential encrypted joins without a stall.",
            f"Stress (200 sequential connects, tickets off): {stress}",
            "Before disabling TLS 1.3 session tickets: 3 of 40 connects stalled until the timeout.",
            "Automated checks on one computer; no external security audit.",
        ],
        "integration tests + stress",
    )
    card(
        out,
        "27_to_30_media_voice_dual_effects.png",
        "27, 28, 29, 30",
        "Webcam, voice, Dual Feed, effects",
        [
            "27 Webcam: unchanged since Brief 013 (24 fps each way on loopback, TLS 1.3); see PERFORMANCE_014.",
            "28 Voice: deferred - architecture only (docs/architecture/VOICE_ARCHITECTURE.md).",
            "29 Dual Feed: deferred - RMF allows one autoplaying player per screen (design conflict).",
            "30 Custom effects: deferred - P0 motion unresolved (CUSTOM_EFFECTS.md).",
        ],
        "status",
    )
    card(
        out,
        "31_32_performance_and_installer.png",
        "31, 32",
        "Combined performance and installer",
        ["See docs/benchmarks/PERFORMANCE_014.md and reports/b14/selftest.txt / build.log."],
        "pointer",
    )
    lines = ["# Brief 014 evidence", "", "| Items | File | Data |", "|---|---|---|"]
    lines += [f"| {i} | `{n}` | {note} |" for i, n, note in INDEX]
    (out / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(INDEX)} files written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
