# Brief 014: Director validation checklist

Version 0.14.0b1. All steps run on your computer; nothing is uploaded.

## 0. Update (PowerShell, in `E:\interactive_scrolling`)

```powershell
git pull
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m interactive_scrolling
```

`requirements.txt` adds **pywebview 6.2.1** and its dependencies (pythonnet, clr_loader,
bottle, proxy_tools) for the Shared Feed player. **The browser extension is unchanged (0.6.1):
no reload needed.**

**Both computers need 0.14.0b1 for Doomscroll Together:** the session is now encrypted
(protocol 2). A 0.13 app cannot join a 0.14 session, and the 0.14 app says so.

## 1. Motion (nothing changed in recognition; please confirm nothing got worse)

The engine you use is the same as in 0.13. Brief 014 measured it on your new recordings and
found where it fails. The fixes tried did not help enough to ship (`docs/benchmarks/
MOTION_EXPERIMENTS_014.md`).

## 2. Shared Feed with the built-in YouTube player (two computers on the same network)

1. Host: start a Doomscroll Together session, let the friend in, and tick **"Let my friend play
   the same Short from YouTube"**.
2. Guest: press **"Watch the same Short here"**. A separate YouTube player window opens after
   a few seconds (Microsoft Edge WebView2, already part of Windows 11). It starts muted; use
   YouTube's own volume control.
3. Host: scroll, pause and resume in your browser.
   **Expected:** the Guest's window follows within about one second, with less than half a
   second of position difference once both play.
4. Minimize the Guest's player window. **Expected:** it pauses (no playback in the background).

**Please report:** the delay you notice, whether an ad appeared, and any "player error" text.

## 3. Encrypted session and gaze on a home network

* The whole session is now encrypted (TLS 1.3). Gaze sharing therefore also works on a plain
  home network, not only over Tailscale (both consents still required).

## 4. Recordings that would help next (only these)

Close the app first (one camera).

**a) A fresh independent motion recording.** H013-01 has now been used. About 6 minutes:

```powershell
.venv\Scripts\python.exe scripts\record_gestures.py --session 13 --hand right --holdout H014-01
```

**b) Longer ordinary activity without gestures** (the 30-minute target cannot be measured with
2 minutes). Ten minutes, in two sittings if you like:

```powershell
.venv\Scripts\python.exe scripts\record_gestures.py --session negatives --minutes 10
```

**c) One held-out gaze recording**, to confirm the look-away setting found in this brief.
About 4 minutes:

```powershell
.venv\Scripts\python.exe scripts\record_gaze.py --note "normal light, held out B14"
```

## 5. Decisions requested

1. **Application identity for YouTube (Shared Feed):** YouTube asks desktop apps to identify
   themselves with a registered app ID (for Windows: an MSIX package identity name). The app
   has none yet, so the Shared Feed stays a development feature until you decide on packaging
   (MSIX or Store).
2. **Interaction change for scrolling series** (motion engine): the data shows that a missed
   first stroke can flip a whole series (Up → Down). Options that need your decision: a short
   held pointing pose before the first stroke of a series, or accepting that an open-palm
   whole-hand movement is a swipe (it currently conflicts with Play/Pause).
3. **Dual Feed:** YouTube allows only one auto-playing player per screen, so the second feed
   would need its own play click.
4. B–F endurance runs: still unauthorised.
5. The 219 `is-*` temporary folders: still there, deleted only on your instruction.
