# Brief 015: Director validation checklist (0.15.0b1)

Nothing here is required for Brief 015 to end, and none of it asks for recordings. The data
collection for Computer Vision Evolution has its own guide
(`docs/research/DIRECTOR_DATA_COLLECTION_GUIDE_016.md`) and starts with Brief 016. Each item
names what was verified automatically and what only a person can judge.

Start the app: `.venv\Scripts\python.exe -m interactive_scrolling` (or the build in
`dist\InteractiveScrolling`). Then pair the browser extension: Settings › Browser, then
Reload the extension in edge://extensions; it is now version **0.6.3**.

| # | Check | How | Automated evidence | Only you can judge |
|---|---|---|---|---|
| 1 | Live preview sharpness | Open a Short and start the preview in the extension. Compare the preview with the browser at the same size | frames sized to the painted area (474×842), measured | whether it looks as sharp as the browser |
| 2 | Playback speed | Choose 1.5x under the Short. Swipe to the next Short | real YouTube: applied, kept, reported; the next Short starts at 1x and the app re-applies once | whether the speed feels right and the switch is fast enough |
| 3 | Settings search | Settings, type "speed", "camera", "research" | every result opens a visible control (tested) | whether the results make sense |
| 4 | Diagnostics | Open Diagnostics: Tracking / Performance / System & Logs | three tabs, no settings inside (tested) | whether you find what you look for |
| 5 | Reduced Motion | Windows Settings › Accessibility › Visual effects › Animation effects off; switch the theme | the toggle no longer slides (tested) | – |
| 6 | Research recording (optional; records your face) | Settings › Privacy & system › Research recording. Choose the folder on E:, a 10-minute limit and the consent box. Start, watch the red REC sign, press Ctrl+Alt+U once with the browser in front, then Stop | the whole flow is tested with a synthetic camera | whether the consent text is clear, whether Ctrl+Alt+U works with the browser in front (not testable here) |
| 7 | Voice (needs a second computer and a friend) | `docs/architecture/MULTIPLAYER_CONNECTIVITY_015.md` §5 | the voice stack is tested on one computer with a generated tone | everything about real conversation: latency, echo, quality, firewall prompts |
| 8 | Packaged build | `dist\InteractiveScrolling-0.15.0b1-windows-x64.zip`: unzip and run `InteractiveScrolling.exe --self-test` | self-test PASS on this computer | a clean computer (not available here) |

## Decisions only the Director can make

1. **Application identity** (`docs/architecture/PLAYER_IDENTITY_015.md`):
   * the package Name and publisher;
   * a signing route (a paid trusted-signing service; no purchase was made);
   * authorising the Windows SDK and a self-signed test certificate.

   Until then the Shared Feed stays a development feature.
2. **Brief 015.2 or Brief 016** (the report recommends Brief 015.2).
3. **When to collect data** with the guide, and whether to include the optional iPhone takes.
4. Whether any TURN / STUN service may be used for friends on different networks (the
   current recommendation is a private VPN such as Tailscale, with nothing to buy).
