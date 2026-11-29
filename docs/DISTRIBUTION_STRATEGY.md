# Private development and public distribution — Brief 013, CP 102.3

## Current policy (from Brief 013)

* `https://github.com/shanla-gh/interactive_scrolling` is a **private development
  repository**. Authorised development work (source, tests, development scripts,
  documentation, benchmarks, audit reports, build configuration) is pushed there normally,
  with the owner's Git identity, no assistant attribution and no force-push.
* The Director intends to create a **separate public distribution repository later**. It has
  not been created, and no assistant may create it, publish source, publish downloadable
  releases or change repository visibility.
* The earlier open-source distribution strategy is **not assumed to be approved** any more.

## What never goes into either repository

Private recordings (`recordings/`), screenshots (`screenshots/`), reports with personal
measurements (`reports/`), personal calibration data, credentials, raw face images, network
secrets and unrelated personal files. These folders are git-ignored. Every commit is checked
with `git status` before it is made.

## Licences

Making the repository private does not cancel licences or permissions already granted for
earlier public versions. Third-party obligations stay with every copy:
`docs/THIRD_PARTY_NOTICES.md` (MediaPipe models under Apache-2.0, PySide6 / Qt under the LGPL
with replaceable libraries, OpenCV, numpy, psutil, websockets and, new in 0.13,
cryptography under Apache-2.0 OR BSD-3-Clause). A public distribution must ship these notices
and the LGPL source offer for Qt.

## Two-repository model (proposal for the Director's decision)

| | Private development repository | Public distribution repository (future) |
|---|---|---|
| Content | everything authorised above, history, audits, research tools | release notes, installer download, user guides, licences and notices; source only if the Director decides |
| Builds | development builds (gaze research on) | public builds: `scripts\build.ps1 -PublicBuild` (gaze hidden) |
| Who publishes | engineering, by push | the Director only |
| Gate | CI green, brief validation | Director acceptance, signing decision, policy review (YouTube RMF, `SHARED_FEED.md`) |

Open decisions for the Director: whether the public repository carries source; the licence
for any public source; code signing (no certificate has been bought); whether Qt WebEngine
(Shared Feed player, about +350 MB uncompressed) goes into public builds.
