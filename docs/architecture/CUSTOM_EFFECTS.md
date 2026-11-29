# Custom meme and sound effects — architecture (Brief 013, M101)

**Status: deferred. Architecture only, nothing implemented.** Brief 013 says: "If the P0
milestones remain unresolved, deliver only the architecture documentation and defer
implementation." The Motion Engine acceptance targets are not met (`BRIEF_013_REPORT.md`), so
no effect code was written.

## Purpose

A short, local, user-chosen image and/or sound when a Short is successfully changed, for the
entertainment-focused product direction.

## Event source (CP 101.2)

Effects listen only to **confirmed action results**, never to the gesture engine:

```
GestureEngine -> ActionDispatcher -> browser bridge -> ActionResult(outcome=COMPLETED,
                                                    action=NEXT/PREVIOUS, request_id)
                                                          |
                                                    EffectPlayer.on_result()
```

* Triggers: `ActionResult` with outcome *completed* and a verified Short change. The
  extension's `playback_seq` / video id changed (Brief 012 verification), so a rejected
  gesture, a failed command or an unconfirmed change never plays an effect.
* De-duplication: each `request_id` plays at most once (a bounded set of the last 64 ids), so a
  duplicate acknowledgement does not replay.
* Doomscroll Together: a Guest's shared action plays the effect only on the computer whose
  user configured it. Custom files are **never sent** to the other participant.

## Resources and bounds (CP 101.3)

| Item | Rule |
|---|---|
| Images | PNG, JPEG, GIF (animated GIF optional), at most 2 MB and 1024 × 1024, decoded once at import with Qt, re-validated on load |
| Sounds | WAV, or OGG if Qt Multimedia supports it on the target, at most 1 MB and 3 s |
| Storage | copied into the app data folder (`effects/`) under a random name; the original path is not kept |
| Executables or scripts | refused: only the listed types, checked by content signature, not only by extension |
| Queue | one effect at a time: a new trigger during an effect replaces it, never queues |
| Cooldown | configurable, default 2 s, minimum 0.5 s |
| Volume / duration / position | per effect, bounded (duration 0.3–3 s) |
| Missing or malformed file | the effect is disabled with a Settings message; never a crash |
| Shutdown | the player stops and releases audio before the camera pipeline stops |

## Where it is drawn

On the app's own windows only: the preview, the Studio, or a small always-on-top window
beside the browser. **Never over an embedded YouTube player** (RMF overlay rule,
`SHARED_FEED.md`), and never injected into the YouTube page.

## Not in scope

Music services, continuous background music, executable effect scripts, and automatic sharing
of custom media.
