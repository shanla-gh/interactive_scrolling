# Windows release candidate (M11)

## Packaging approach

PyInstaller one-folder build (`packaging/interactive_scrolling.spec`, `scripts/build.ps1`):
`InteractiveScrolling.exe` plus an `_internal` folder with Python, PySide6, MediaPipe, OpenCV,
the three verified models, the browser extension, `LICENSE`, `THIRD_PARTY_NOTICES.md` and the
Apache 2.0 license text. Users do not need Python. One folder (not one file) because a
one-file build unpacks ~365 MB to a temporary folder on every start; an installer (MSIX/Inno
Setup) was not added for the release candidate: unzip-and-run is simpler and needs no admin
rights or signing.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
# -> dist\InteractiveScrolling\InteractiveScrolling.exe
# -> dist\InteractiveScrolling-0.3.0rc1-windows-x64.zip
```

Not signed: Windows SmartScreen may warn on first start ("More info" -> "Run anyway").

## Clean-environment validation (2026-11-26, development machine)

Build copied to a new folder outside the repository, `LOCALAPPDATA` pointed to an empty
temporary folder (fresh user data), no `PYTHONPATH`:

| Check | Result |
|---|---|
| Build size | 365 MB (one folder) |
| `InteractiveScrolling.exe --self-test` | PASS, exit code 0: three models found inside the build and verified (SHA-256); hand, segmentation and face inference on a synthetic image offline; settings file and statistics database created |
| First self-test (before the fix) | FAIL: `No module named 'matplotlib'` - MediaPipe imports it at import time and the spec had excluded it. Fixed in the spec, rebuilt, passed. |
| GUI start | main window shown after < 10 s, 230 MB working set |
| Graceful close | exit code 0 within 15 s, no process left |

Limits of this validation: same machine and Windows installation (system DLLs, Visual C++
runtime and camera drivers present); the camera and the browser extension were not exercised
from the packaged build. A second, clean Windows computer is part of the Director checklist
(section 8). Browser extension installation stays manual (*Load unpacked*); it is not published
to any extension store.

## Brief 004 (0.4.0b1)

Rebuilt 2026-11-27: `dist\InteractiveScrolling-0.4.0b1-windows-x64.zip`; `--self-test` with an
empty data folder PASS (three models verified, hand/segmentation/face inference ok, settings and
statistics created). Same machine; the second-computer check remains open.

## Brief 016A (0.16.0a1)

Rebuilt 2026-12-13: `dist\InteractiveScrolling-0.16.0a1-windows-x64.zip` (166.4 MB; 405 MB
unpacked; browser extension 0.7.0 inside, unchanged). `--self-test` with an empty data folder
PASS (`reports/b16a/selftest.txt`). No new runtime dependency. Same machine; the
second-computer and clean-machine checks remain open. Not signed; alpha, not released, nothing
uploaded.

## Brief 012 (0.12.0b1)

Rebuilt 2026-11-29: `dist\InteractiveScrolling-0.12.0b1-windows-x64.zip` (157.8 MB, browser
extension 0.6.0 inside); `--self-test` with an empty data folder PASS. No new runtime
dependency (Studio media uses websockets and OpenCV). Installer scripts unchanged from Brief 011.
Same machine; the second-computer and clean-machine checks remain open. Not signed; beta, not
released.

## Brief 011 (0.11.0b1)

Rebuilt 2026-11-29: `dist\InteractiveScrolling-0.11.0b1-windows-x64.zip` (157.7 MB). New: a
per-user installer in the release folder (`Install.cmd`, `installer\`, `VERSION`), tested in an
isolated location; `--self-test` with an empty data folder PASS. Same machine; the
second-computer check remains open. Not signed; beta, not released. Details:
`docs/WINDOWS_DISTRIBUTION.md`.

## Brief 010 (0.10.0b1)

Rebuilt 2026-11-29: `dist\InteractiveScrolling-0.10.0b1-windows-x64.zip` (157.6 MB, browser
extension 0.5.1 inside); `--self-test` on a copy in a new folder with an empty data folder PASS.
Same machine; the second-computer check remains open. Not signed; beta, not released.

## Brief 009 (0.9.0b1)

Rebuilt 2026-11-28: `dist\InteractiveScrolling-0.9.0b1-windows-x64.zip`; `--self-test` with an
empty data folder PASS. Same machine; the second-computer check remains open.

## Brief 008 (0.8.0b1)

Rebuilt 2026-11-28: `dist\InteractiveScrolling-0.8.0b1-windows-x64.zip` (157 MB, browser
extension 0.5.0 inside); `--self-test` with an empty data folder PASS. Same machine; the
second-computer check remains open.

## Brief 007 (0.7.0b1)

Rebuilt 2026-11-27: `dist\InteractiveScrolling-0.7.0b1-windows-x64.zip`; `--self-test` with an
empty data folder PASS. Same machine; the second-computer check remains open.

## Brief 006 (0.6.0b1)

Rebuilt 2026-11-27: `dist\InteractiveScrolling-0.6.0b1-windows-x64.zip`; `--self-test` with an
empty data folder PASS. Same machine; the second-computer check remains open.

## Brief 005 (0.5.0b1)

Rebuilt 2026-11-27: `dist\InteractiveScrolling-0.5.0b1-windows-x64.zip`; `--self-test` with an
empty data folder PASS. Same machine; the second-computer check remains open.

## Release status

0.3.0rc1 is a **release candidate**, not a stable release. No release tag was created and
nothing was uploaded. A stable 1.0 requires the Director acceptance checklist
(`docs/milestones/DIRECTOR_ACCEPTANCE_CHECKLIST.md`).
