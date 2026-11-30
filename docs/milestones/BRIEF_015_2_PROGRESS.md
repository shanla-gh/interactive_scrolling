# Brief 015.2 progress (Product & Design Evolution II)

Resumable execution state. Update at every checkpoint; continue from **Next action**.
Nothing listed as done here is unverified.

## Baseline (2026-11-30)

| Item | State |
|---|---|
| Version | 0.15.0b1 |
| HEAD | `5c13370`; **origin/main = 5c13370** (the Director pushed Brief 015; 0 unpushed) |
| Working tree | clean |
| Tests (Brief 015 final) | 1044 passed (2 runs), 1043 + 1 intermittent browser failure (1 run) |
| Disk | C: 22 GB free (96 % full) - nothing heavy on C:; E: 806 GB free |
| RAM | 15.6 GB, about 4 GB free while working |
| Engine | frozen since Brief 014 (`gestures/`, `motion/`, `gaze/`, `vision/` untouched) |

## Execution order (dependencies first)

1. M136 baseline and this tracker.
2. M137 intermittent browser failure (P0): root cause before more browser work.
3. M141 action registry, Auto Scroll, Refresh (P0): the routing foundation that effects,
   Watch and the UI depend on.
4. M138 video quality, M139 identity / Shared Feed (P0).
5. M140 voice evolution, M147 multiplayer (P0).
6. M148 research lab verification, M149 guide review (P0).
7. M143 custom effects, M142 previews (P1).
8. M150 UI 2.0 and Settings consolidation (P0, built on the above).
9. M144 Watch Studio, M145 Dual Feed (P1, conditional), M146 chat (P2).
10. M151 integration, performance, packaging; Audit 018; documents.

## Milestone tracker

| Milestone | Status | Evidence |
|---|---|---|
| M136 Baseline | done | this file |
| M137 Intermittent browser failure | not started | |
| M138 Video quality | not started | |
| M139 Identity and Shared Feed | not started | |
| M140 Voice evolution | not started | |
| M141 Action registry, Auto Scroll, Refresh | not started | |
| M142 Previews and transitions | not started | |
| M143 Custom effects | not started | |
| M144 Watch Studio | not started | |
| M145 Dual Feed | not started | |
| M146 Room text chat | not started | |
| M147 Multiplayer reliability | not started | |
| M148 Research lab verification | not started | |
| M149 Data collection guide review | not started | |
| M150 UI 2.0 | not started | |
| M151 Integration and packaging | not started | |

## Latest verified commit

`5c13370` (Brief 015).

## Outstanding problems

- Intermittent browser tests (pre-existing; M137).

## Next action

M137: reproduce the intermittent browser failure with an event timeline.
