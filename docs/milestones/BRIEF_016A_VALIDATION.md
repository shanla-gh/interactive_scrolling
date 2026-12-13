# Brief 016A: Director validation checklist (0.16.0a1)

Nothing here asks for recordings: data collection has its own guide
(`docs/research/DIRECTOR_DATA_COLLECTION_GUIDE_016.md`). Each item names what was verified
automatically and what only a person can judge.

**Update:**

1. `git pull` (once the commits are pushed).
2. `.venv\Scripts\python.exe -m pip install -e .` (no new dependencies).
3. Start the app: `.venv\Scripts\python.exe -m interactive_scrolling`. The title shows
   **alpha 0.16.0a1**.
4. **No browser extension reload is needed**: it is still 0.7.0.

| # | Check | How | Automated evidence | Only you can judge |
|---|---|---|---|---|
| 1 | RGB hand feedback | Live Control: swipe to the next Short. The hand overlay changes colour when the Short really changed | 18 tests: confirmed results only; no change on refusals, failures, guests or duplicates; 475 ms drop-not-queue cooldown; at most about 2 changes per second; no fade under Reduced Motion; overlay pixels checked. 48 changes in the combined workload at 30 fps. Paint cost unchanged (483 µs median either way). | whether you notice it without being distracted |
| 2 | Gesture Test | Switch to Gesture Test and swipe | the colour stays; the bones turn dashed for half a second (tested) | whether "dashed = test" is understandable |
| 3 | Modes and palette | Settings > Appearance > Visual effects > **Hand colour feedback**: Unified, Split, Static; edit the palette; Default | invalid palettes are refused with a message; Static uses the "Skeleton style" colour; a colour you chose before 0.16 is kept (tested) | the default palette |
| 4 | Vision engine status | Diagnostics > Tracking with the camera on | module status and frame truth come from measurements; "-" when not measured (tested) | – |
| 5 | **Your camera's real frame rate** | Diagnostics > Tracking > "Frame truth" in evening room light, then in daylight | the exact-repeat detector (bit-identical frames; tests with real repeating and reused buffers) | **the actual numbers**: Brief 016A could not open the camera (refused by this environment's permission system). One command measures it with all three methods and stores nothing: `CAMERA_PERFORMANCE_016.md` §1 |
| 6 | Copy diagnostics | Diagnostics > Copy diagnostics | it raised an error before 0.16; now it copies, including the engine modules and frame truth (regression test) | – |
| 7 | Studio share with Broadcast | Studio: share your webcam with the background removed, then hide the Broadcast overlay | sharing keeps running (regression test; before 0.16 share frames stopped) | – |
| 8 | Packaged build | `dist\InteractiveScrolling-0.16.0a1-windows-x64.zip`: unzip and run `InteractiveScrolling.exe --self-test` | self-test PASS with an empty data folder | a clean computer (not available here) |

## Before recording (data collection)

1. Read §13 of the guide (one page): what changed for you.
2. The pilot (D016-00) first. Every take is now accepted on **unique** fps (U ≥ 25), which
   the script prints at the end.
3. **D016-05 is now Essential** (+3 min): it holds the only real circles and double fists.

## Decisions only the Director can make

1. **Circular Refresh** needs an interaction decision before more engineering. Geometry
   alone gives about 2 false circles per minute in ordinary hand use (`MOTION_LIFECYCLE_RESEARCH_016.md` §7).
   Options:
   - a short pause before the circle;
   - a dedicated hand pose;
   - one and a half turns.
2. **Double Fist** (right = speed 1× / 1.5×, left = Auto Scroll): the candidate produced
   0 false events in 19.6 min. Whether to pursue it depends on D016-05.
3. **Watch Studio**: a 016B prototype of the player inside the Studio (in-process WebView2),
   with the separate window kept as the fallback. The probe works; YouTube playback in it is
   untested.
4. **Application identity**: still blocks the Shared Feed, Watch Studio release and the Dual
   Feed (unchanged since 015.2).
