# Windows distribution (Brief 011, M77)

State of the Windows build, the per-user installer, code signing and browser extension
distribution. Beta; nothing is published.

## Current build

| Item | State |
|---|---|
| Packaging | PyInstaller one-folder build (`packaging/interactive_scrolling.spec`, `scripts/build.ps1`): `InteractiveScrolling.exe` + `_internal` (Python, PySide6, MediaPipe, OpenCV, the three verified models, the browser extension, licenses). 369 MB unpacked, 157.7 MB zipped. No Python, Git or PowerShell knowledge needed to run it. |
| Release folder (0.11.0b1) | `InteractiveScrolling.exe`, `_internal\`, `Install.cmd`, `installer\install.ps1`, `installer\uninstall.ps1`, `VERSION`, readme and licenses inside `_internal` |
| Runtime dependencies | bundled; the Microsoft Visual C++ runtime DLLs that PyInstaller collects; Windows 10/11 x64 |
| Models | bundled and checked by size and SHA-256 at start (`--self-test` verifies them) |
| Configuration | `%LOCALAPPDATA%\interactive_scrolling` (settings, statistics, gaze calibration, diagnostics); never inside the program folder, so upgrades and reinstalls keep it |
| Offline start | yes: no network needed (models bundled); the browser extension talks to the app on 127.0.0.1 |
| Self-test | `InteractiveScrolling.exe --self-test` with an empty data folder: **PASS** (2026-11-29, 0.11.0b1: three models verified; hand, segmentation and face inference ok; settings and statistics created) |

## 0.14.0b1 package (Brief 014, CP 116.6)

| Item | State |
|---|---|
| Size | 380 MiB unpacked, **164.6 MB zip** (0.13.0b1: 161.5 MB) |
| Dependency changes | added pywebview 6.2.1 (BSD-3-Clause) with pythonnet 3.2.1, clr_loader 0.3.1, bottle 0.13.5, proxy_tools 0.1.0 (MIT) and the Microsoft WebView2 SDK DLLs (BSD-3-Clause-form licence permitting redistribution); about 4 MB |
| Runtime requirement | the Microsoft Edge WebView2 Runtime for the Shared Feed player (part of Windows 11; most Windows 10 computers; not bundled). Without it the Guest is told to use screen sharing; everything else works |
| Qt WebEngine | still excluded |
| Self-test | `--self-test`, empty data folder: **PASS** (models verified, inference ok, media encryption ok, gaze available) |
| Shared Feed player in the frozen build | `InteractiveScrolling.exe --shared-feed-player` connects back and plays a public Short (3.4 s from cold) |
| Signing | unsigned (no certificate bought) |
| Clean-machine verification | not done |
| Published | no |

## 0.13.0b1 package (Brief 013, CP 103.5)

| Item | State |
|---|---|
| Size | 378 MB unpacked, **161.5 MB zipped** (0.12.0b1: 157.8 MB). +10 MB unpacked for `cryptography` (bundled OpenSSL) |
| Dependency changes | added cryptography 50.0.2 (Apache-2.0 OR BSD-3-Clause; cffi and pycparser were already present); PyInstaller's cryptography hook and OpenSSL runtime hook applied |
| Qt WebEngine | **excluded** (`packaging/interactive_scrolling.spec`). The first 0.13 build pulled it in through the Shared Feed player's import (666 MB unpacked, 279 MB zipped), so it was excluded and the package rebuilt. Including it is the Director's decision |
| Self-test | `InteractiveScrolling.exe --self-test`, empty data folder: **PASS**. Three models verified; hand, segmentation and face inference ok; **media encryption ok (TLS 1.3 certificate created)**; gaze available |
| Public build flag | with `product_flags.json` `{"gaze": false}` next to the executable (what `build.ps1 -PublicBuild` writes): self-test **PASS**, gaze "hidden (build without gaze)" |
| Installation requirements | unchanged: Windows 10/11 x64, per-user installer, no administrator rights |
| Signing | **unsigned** (no certificate bought) |
| Clean-machine verification | **not done** (needs a second computer) |
| Published | no |

## Per-user installer (new in 0.11.0b1)

`Install.cmd` (double-click) runs `installer\install.ps1`:

* installs to `%LOCALAPPDATA%\Programs\InteractiveScrolling` - **no administrator rights**;
* copies into a staging folder first and swaps it in, so a failed copy leaves the old
  version; refuses while the app runs from that folder;
* Start Menu shortcut, optional desktop shortcut (`Install.cmd -DesktopShortcut`);
* an *Apps* entry for the current user only (HKCU), so it can be uninstalled from Windows
  Settings -> Apps;
* upgrade = run the newer installer: program files replaced, settings and earlier shortcuts
  kept, `install.json` records the previous version;
* prints where to load the browser extension from.

`installer\uninstall.ps1` (also what the Apps entry runs) removes the program folder, the
shortcuts it created and the Apps entry; keeps settings unless `-RemoveUserData`. The
extension is removed in the browser.

Why not MSI / MSIX / Inno Setup now: they need extra build software (not installed on the
development machine without approval) and give the best result only when signed. The script
installer needs nothing extra, works per user, and can be replaced by a signed MSIX or Inno
Setup installer once signing is decided.

### Installer test (2026-11-29, isolated location)

Program folder, Start Menu and desktop folders redirected to `E:\is_tmp\install_test`, the
Apps entry to a test registry key (`HKCU\Software\InteractiveScrollingInstallerTest`,
removed afterwards); the Director's real installation, Start Menu and Apps list untouched.

| Step | Result |
|---|---|
| Install with desktop shortcut | files, both shortcuts (target verified), Apps entry (name, version 0.11.0b1, location, uninstall command), `install.json` |
| Installed `--self-test` | exit 0 |
| Reinstall (upgrade path) without `-DesktopShortcut` | "Updated 0.11.0b1 -> 0.11.0b1"; first run lost track of the earlier desktop shortcut (uninstall would have left it) -> **fixed**: earlier shortcuts are kept and recorded; retested |
| Uninstall through the Apps entry's own command (the script copies itself out of the folder it removes) | program folder, both shortcuts and the Apps entry removed; user settings kept |
| Uninstall with `-RemoveUserData` (on a fake data folder) | data folder removed |

Not tested: a second, clean Windows computer (other DLLs, no development tools), a user
without the Visual C++ runtime, Windows 10. The clean-machine claim stays open.

## Code signing

The build is **not signed**. Consequences: Windows SmartScreen shows "Windows protected your
PC" on first start of a downloaded copy ("More info" -> "Run anyway"); some antivirus products
treat unsigned PyInstaller builds with suspicion. The PowerShell installer scripts are unsigned
too; `Install.cmd` runs them with `-ExecutionPolicy Bypass` for that one process (no system
setting is changed). Users should only run builds from the project's own source.

Requirements for signing (CA/Browser Forum baseline): an organization- or individual-validated
identity, and the private key in hardware (token, HSM or a cloud signing service) since June
2023. SmartScreen reputation is built per file over downloads; a new certificate starts with
none.

| Option | Reported cost (third-party sources, not verified with the vendors; November 2026) | Notes |
|---|---|---|
| Microsoft Azure Artifact Signing (formerly Trusted Signing), Basic | about USD 9.99 per month (5,000 signatures) | cloud key, no token; individual developers reportedly only in the US and Canada; organizations need validation |
| OV code-signing certificate (Sectigo, SSL.com, DigiCert via resellers) | about USD 130-550 per year, plus a hardware token (about USD 95-380) or a cloud key service | the usual route for individuals elsewhere |
| EV code-signing certificate | higher; sources disagree on whether it still gives immediate SmartScreen reputation | not needed for a beta |

Sources: [Azure Artifact Signing pricing (my-ssl.com)](https://my-ssl.com/learn/azure-trusted-signing-vs-code-signing-certificate),
[devclass, January 2026](https://www.devclass.com/security/2026/01/14/code-signing-windows-apps-may-be-easier-and-more-secure-with-new-azure-artifact-service/4079554),
[shattered.io comparison](https://shattered.io/code-signing-certificate-azure-artifact-signing-vs-ssl-com-digicert-sectigo-2026/),
[SSL Dragon code signing](https://www.ssldragon.com/ssl-certificates/code-signing/),
[dawloom cost overview](https://dawloom.com/blog/code-signing-certificate-cost/).
Check the vendor's own price and eligibility before deciding. Nothing was purchased.

Recommendation: for a public beta, Azure Artifact Signing if the Director is eligible;
otherwise an OV certificate with a cloud key. Sign `InteractiveScrolling.exe`, the installer
scripts (or a signed MSIX/Inno Setup installer instead of them) and keep the same publisher
identity so reputation accumulates.

## Browser extension

* Installed manually: `edge://extensions` or `chrome://extensions` -> Developer mode -> Load
  unpacked -> `<install folder>\_internal\browser_extension`. The installer prints this path.
* After an app upgrade the extension folder moves with the program files; the browser keeps
  loading it from the same path, but a changed extension needs *Reload* on the extensions
  page (Settings -> Browser says so, and the browser status reads "browser extension is
  outdated; reload it in the extensions page" when the protocol no longer matches).
* Store publication (Edge Add-ons, Chrome Web Store) is not done in this brief. It would remove
  Developer mode and give automatic updates; it needs a developer account, a privacy policy
  (the extension sends preview pictures only to 127.0.0.1) and review.

### Chrome

Google Chrome 158 is installed on the development machine. Branded Chrome no longer loads
unpacked extensions from the command line (`--load-extension` is ignored; verified
2026-11-29), so the automated browser tests use Edge. The extension itself uses only Chromium
extension APIs that Chrome supports. Chrome needs a manual check (Load unpacked): pairing,
live preview, gesture actions, reconnection after closing and reopening Chrome, extension
reload - the steps are in `docs/milestones/BRIEF_011_VALIDATION.md`.

## Remaining for ordinary users

1. A clean-machine test of the zip and installer (second Windows computer).
2. Signing (decision and purchase by the Director).
3. A signed MSIX or Inno Setup installer (optional once signed).
4. Extension store publication or a documented manual install (current).
5. A download location (GitHub release) - not created; nothing is published.
