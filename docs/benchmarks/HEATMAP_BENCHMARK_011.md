# Heatmap benchmark 011

`scripts/benchmark_heatmap.py` (deterministic, scripted input; no person, no camera).
Report: `reports/b11_heatmap.json` (local). Architecture: `docs/architecture/HEATMAP.md`.

## Behaviour

| Check | Expected | Result |
|---|---|---|
| Time weighting: 2 s at A, then 1 s at B; A's share of A + B | 0.667 | **0.659** (kernel tails overlap slightly) |
| Frame-rate independence: 3 s at 15 vs 30 observations per second | identical shares | max share difference **0.0**; accumulated 2.93 s vs 2.97 s |
| Current-Short mode: a new verified Short | reset to empty | **reset** |
| Recent mode: A's weight after one half-life (20 s) looking at B | 0.5 | **0.500** |
| Combined: 60 s of me at A, 6 s of my friend at B | 0.5 / 0.5 | **0.500 / 0.500** |
| Outside the Short, invalid, stale observations | add nothing | tested (`test_gaze_heatmap.py`) |

## Peak position under estimate noise

A 4 s fixation at (0.5, 0.4) with Gaussian scatter of the given size (share of the Short),
30 repetitions; the kernel width follows the error as in the app (minimum 0.08).

| Estimate error | Kernel sigma | Median distance of the heatmap peak from the fixation |
|---|---|---|
| 0.05 | 0.08 | 0.006 |
| 0.10 | 0.10 | 0.015 |
| 0.15 | 0.15 | 0.035 |
| 0.25 | 0.25 | 0.040 |

Averaging over time places the hot spot much closer to the true fixation than single
estimates are, *if* the error is random scatter. A systematic offset (a calibration bias)
moves the whole heatmap and cannot be removed by accumulation; only the accuracy check
reveals it.

## Visual quality (Brief 011 review of rendered screenshots)

* 9 x 16 cells looked blocky when scaled up over the Short; the grid is now 27 x 48 (the
  kernel, not the grid, sets the spatial precision).
* With a constant alpha floor every visited area tinted the whole Short; densities below 12 %
  of the peak are now transparent and alpha grows with density.
* Screenshots: `screenshots/brief011/final/08_heatmap.png`, `09_point_and_heatmap.png`,
  `10a/10b` (opacity 30 % / 85 %), `11_heatmap_reset.png`, `17_heatmap_mine/friend.png`,
  `18_heatmap_combined.png` (scripted positions, labelled synthetic).

## Cost

| Step | Median | p95 |
|---|---|---|
| `Heatmap.add` | 0.013 ms | 0.015 ms |
| `normalized` | 0.003 ms | 0.003 ms |
| `combined` (two maps) | 0.013 ms | 0.014 ms |
| Colouring 27 x 48 cells, vectorized | 0.078 ms | 0.083 ms |
| Colouring per cell (previous implementation) | 0.647 ms | 0.744 ms |
| Heat image rebuild | 0.085 ms | 0.095 ms |
| Layer paint 1080 x 1920, heatmap / point + heatmap / combined (new image every paint) | 1.10 / 1.18 / 1.27 ms | 2.01 / 2.63 / 2.66 ms |

In the full application the heat image is rebuilt only when the data changed (at most at the
face-model rate plus the friend's 10 per second).
