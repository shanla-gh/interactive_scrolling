# Product features of Brief 015 (M120, M123–M128): done, designed, deferred

The brief's own rule applies throughout: a feature that cannot be completed properly is
deferred with its blocker, never shipped as a placeholder or an inert switch. Nothing below
marked "deferred" has any control in the app.

| Milestone | Result |
|---|---|
| M120 Shared Feed completion | **extended**: playback speed and ownership added (below); reliability as in Brief 014; still a development feature, because the player identity is blocked (PLAYER_IDENTITY_015) |
| M123 Previous / next previews | **deferred**: blocker below |
| M124 Playback speed | **done**, verified on real YouTube |
| M124 Auto Scroll, Refresh, action registry | **deferred** with designs (below) |
| M124 Gesture arbitration | **documented** (§3) |
| M125 Custom meme / GIF / sound effects | **deferred** (§4) |
| M126 Watch Studio (conditional) | **not started**: its conditions (identity, Shared Feed maturity) are not met |
| M127 Dual Feed (conditional) | **not started**: it needs two autoplaying embedded players, which conflicts with the one-active-player rule and the missing identity |
| M128 Room text chat (P2) | **deferred** (§5) |

## 1. Playback speed (M124) and Shared Feed speed (M120)

**Solo.**

* A speed control under the Short offers YouTube's own speeds, 0.25×–2×. Nothing else is
  ever requested: the protocol, the service worker and the page each refuse other values.
* The extension (0.6.3) sets the rate on the active Short only. It refuses during an
  advertisement and answers with the rate **read back** from the video element.
* Every page state report carries the element's actual rate. The control's tooltip says
  what YouTube really plays.
* **Measured on youtube.com** (30 November 2026, `tests/live`):
  * 1.5× was applied, kept for 3 s and reported back;
  * the **next Short starts at 1× again**. The app therefore re-applies the chosen speed
    once to each new Short that starts at another speed. It never loops: if YouTube
    refuses, the app shows the real rate and stops.
* This changes local playback speed in the user's own browser, as YouTube's own menu does.
  It does not touch stream quality or advertisements.

**Shared Feed.**

* The Host's message carries `rate` (the real rate, 0.25–2) and `owner` (the Host's name).
* A speed change is sent at once. The Guest's expected position advances at that rate.
* The Guest's official player sets the rate through the IFrame API (`setPlaybackRate`, which
  YouTube documents as not guaranteed) and reports `getPlaybackRate`.
* Messages from older versions default to 1×. Impossible rates are refused.
* Ownership is explicit: the feed is the Host's, the Guest follows, and the Guest's own
  speed control is disabled.

## 2. Deferred M124 items: designs

**Auto Scroll** (default off, explicit enable, never silently resumes):

* Shorts loop, so "finished" means the position wraps from near the end to the start.
  The page would report `duration` with each state. The app detects a wrap with position
  above 90 % of the duration, followed by a position under 1 s.
* The next Short is requested **through the dispatcher** (source `auto`), so admission
  checks, wellbeing pauses, emergency disable and the action log apply. It is Live mode
  only.
* Enabling it is a session switch. Emergency disable turns it off and it stays off until
  the user enables it again. A guest never auto-scrolls a host. The Shared Feed host may
  auto-scroll its own feed, and guests follow.
* **Why deferred:** the wrap detection must be verified on the live site (Shorts with ads,
  very short Shorts, user seeks). Its interaction with gesture commands needs its own
  arbitration rule (a gesture within 1 s of a wrap wins). Both need more than this run
  had left.

**Refresh:** reload the active Shorts tab when a Short is stuck.

* A tab command `reload_tab`, under the same targeting rules as tab switching: the
  previewed tab or the active Shorts tab only.
* It is never a shared action. A guest can never reload the host's browser; the
  session's `SHARED_ACTIONS` set already enforces this.
* Deferred: it needs extension and protocol work and browser tests, like speed. No
  partial version was shipped.

**Gesture action registry** (no new recognition):

* Today `ActionType` plus `DEFAULT_MAPPING` covers six gestures.
* The registry would describe each action:
  * its parameters (for example speed steps);
  * whether it is shareable in a session;
  * whether it needs a Short;
  * its confirmation and readback;
  * its UI label.

  New gestures from Brief 016 (circles, double fists) would then map to registered
  actions.
* **No control for the future gestures exists or will exist before they are
  recognized.**

## 3. Gesture arbitration (M124)

The current engine decides one gesture per hand at a time. Rules that hold now (frozen
engine):

1. **One control hand.** A tracked hand becomes the control hand. A hand change within
   1 s is reported (and flagged by the research analysis as `hand_change`).
2. **Static poses before motion.** Open palm (pause / play) and half-heart (like) require
   the pose to be held. A moving hand is rejected for them (`hand_moving`).
3. **Directional strokes need the pointing pose.** Index swipes reject non-pointing hands
   (`pose`). Whole-hand directional motion is research material, not a command.
4. **Returns are not commands.** After a stroke, the opposite direction within the return
   window is suppressed (`return`). This is where the phase lock arises: a missed stroke
   makes its return look like a command. Brief 016 will study it with the new data.
5. **Cooldown.** After a command, the same hand is not armed for a short time
   (`cooldown`, `not_armed`).
6. **Live over automatic.** A user gesture always wins over automatic actions (Auto Scroll,
   when it exists).
7. **Host over guest.** In a session, a guest's shared action goes through the host's
   admission and shared cooldown. Simultaneous gestures execute once.

**For Brief 016's new gestures:**

* A circle begins like a swipe, so a swipe must not be committed while a circle is
  possible. This is a latency trade-off, to be measured with protocol P06.
* A double fist resembles casual opening and closing (P05's look-alike step), so it needs
  a negative-activity false-rate target before it gets any mapping.

## 4. Custom effects (M125): deferred

The design is constrained by the brief:

* user-provided image, GIF and sound files only (never scripts), validated by type and
  size, decoded by Qt;
* stored in the data folder, never committed;
* played locally only (remote sharing is not authorised);
* triggered only by functioning events (a confirmed command, a session milestone), never
  by a mere motion candidate.

Deferred: building it properly (file validation, decoding safety, playback in Broadcast
Mode, tests) did not fit after the P0 work. The existing built-in effects are unchanged.

## 5. Room text chat (M128, P2): deferred

The design: messages inside the encrypted session; plain text only, no links, no markup
(no web message format); at most 300 characters; rate-limited like voice; shown only in
the session panel; kept in memory only and gone when the session ends. Deferred as P2,
after voice.

## 6. Previous / next previews (M123): deferred

YouTube exposes the neighbouring Shorts only through the page's own feed. Showing them
would need either:

* reading the page's next item, a personalised recommendation (the brief forbids inventing
  or extracting personalised recommendations by unsupported means); or
* additional embedded players (forbidden: no extra hidden or autoplaying players).

The only supported option is the previous Short, which the user has already seen: its id
is known from the session history. A static thumbnail of it (YouTube's public thumbnail
URL) could be shown. That is a small feature for the redesign (UI 2.0), not a reason to
touch the next one.
