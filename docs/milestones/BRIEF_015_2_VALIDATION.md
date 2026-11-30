# Brief 015.2: Director validation checklist (0.15.2b1)

Nothing here is required for Brief 015.2 to end, and nothing here asks for recordings: data
collection has its own guide (`docs/research/DIRECTOR_DATA_COLLECTION_GUIDE_016.md`). Each
item names what was verified automatically and what only a person can judge.

**Update:**

1. `git pull` (once the commits are pushed).
2. `.venv\Scripts\python.exe -m pip install -e .` (no new dependencies).
3. Start the app: `.venv\Scripts\python.exe -m interactive_scrolling`.
4. **Reload the browser extension** in edge://extensions. It is now version **0.7.0**: Auto
   Scroll and Refresh need it.

| # | Check | How | Automated evidence | Only you can judge |
|---|---|---|---|---|
| 1 | Auto Scroll | Under the Short, switch **Auto Scroll** on and let a Short play to its end | Real YouTube: a 28.7 s Short counted as played through, then the next Short. Never during an ad. Off after two failures and on emergency stop. | whether the moment of moving on feels right |
| 2 | Refresh | Press **Refresh** under the Short | Real YouTube: the page reloads and Shorts is ready again | – |
| 3 | Previous / next previews | Scroll a few Shorts forward and back | strips appear only for Shorts already seen (tested) | whether they help or distract |
| 4 | Custom effects | Settings > Appearance > Effects: Add an image, GIF or WAV for "Next Short". Then swipe up in Live | plays once per confirmed result, with a cooldown; the first sound no longer freezes the window (measured) | whether it is fun and not annoying |
| 5 | Workspaces and Watch Studio | Click **Watch** at the top left, paste a YouTube link, Add to queue | The official player plays in its own window. Gestures: right / left seek 10 s, open palm play / pause (tested with a gesture in the window). | the layout and the player window; it stays a development feature until the app identity exists |
| 6 | UI at your scaling | Use the app at your usual Windows scaling, then try 175 % or 200 % | 72 renders at 100-200 %, no cut text | whether it looks right on your screen |
| 7 | Settings 2.0 | Settings: six categories; search "speed", "effects", "research" | every section opens in its category (tested) | whether you find things |
| 8 | Voice, chat, Watch together (needs a second computer and a friend) | `docs/architecture/MULTIPLAYER_CONNECTIVITY_015.md` §5. After joining: voice (Hold to talk, Mute), chat, Watch with a shared queue | tested on one computer with generated audio and real sessions | everything about real conversation and two networks |
| 9 | Packaged build | `dist\InteractiveScrolling-0.15.2b1-windows-x64.zip`: unzip and run `InteractiveScrolling.exe --self-test` | self-test PASS with an empty data folder | a clean computer (not available here) |

## Decisions only the Director can make

1. **Application identity** (`docs/architecture/PLAYER_IDENTITY_015.md`). Choose a signing
   route, or authorize a self-signed test certificate. Three features wait for it: the
   Shared Feed, Watch Studio and the Dual Feed redesign.
2. **Data collection**: when to record the *Essential* set, starting with the pilot, and
   whether to add the High-value and iPhone recordings.
3. **Brief 016**: the report recommends starting it once the essential recordings exist.
