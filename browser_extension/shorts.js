// YouTube Shorts page logic: read the state of the active Short and perform one action with
// confirmation. Loaded as a content script on www.youtube.com only. No data leaves the page
// except the small state/result objects passed to the extension's service worker.
//
// Selectors verified against the live YouTube Shorts page (Chrome 158, Nov 2026). YouTube
// changes its markup over time; every action therefore confirms its effect from page state
// and reports "unknown" or "failed" rather than assuming success.
(function () {
  "use strict";

  const SHORTS_PATH = /^\/shorts\/([A-Za-z0-9_-]{6,})/;

  function videoIdFromLocation() {
    const match = SHORTS_PATH.exec(window.location.pathname);
    return match ? match[1] : null;
  }

  function isVisible(element) {
    return !!element && element.getClientRects().length > 0 && element.offsetParent !== null;
  }

  function activeVideo() {
    const candidates = [
      ...document.querySelectorAll("ytd-reel-video-renderer[is-active] video"),
      ...document.querySelectorAll("#shorts-player video"),
    ];
    return candidates.find((v) => v.clientWidth > 0 && v.clientHeight > 0) || null;
  }

  function likeButton() {
    const scoped = document.querySelector(
      "ytd-reel-video-renderer[is-active] like-button-view-model button[aria-pressed]"
    );
    if (scoped) return scoped;
    const all = [...document.querySelectorAll("like-button-view-model button[aria-pressed]")];
    return all.find(isVisible) || all[0] || null;
  }

  function navigationButton(direction) {
    const host = document.querySelector(`#navigation-button-${direction}`);
    return host ? host.querySelector("button") : null;
  }

  function signedIn() {
    if (document.querySelector("#avatar-btn, button#avatar-btn")) return true;
    if (document.querySelector('a[aria-label="Sign in"], a[href*="accounts.google.com/ServiceLogin"]'))
      return false;
    return null;
  }

  function videoRect(video) {
    // Area of the playing Short in viewport CSS pixels (used to crop the live preview so the
    // rest of the page is never sent), clipped to the viewport.
    if (!video) return null;
    // YouTube's video element can be wider than the rounded player that shows it; the player
    // box is what the user sees.
    const player = video.closest(".html5-video-player, #shorts-player") || video;
    const v = video.getBoundingClientRect();
    const p = player.getBoundingClientRect();
    const r = {
      left: Math.max(v.left, p.left),
      top: Math.max(v.top, p.top),
      right: Math.min(v.right, p.right),
      bottom: Math.min(v.bottom, p.bottom),
    };
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const x = Math.max(0, r.left);
    const y = Math.max(0, r.top);
    const w = Math.min(vw, r.right) - x;
    const h = Math.min(vh, r.bottom) - y;
    if (w < 16 || h < 16) return null;
    return { x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h), vw, vh };
  }

  // Brief 012: every play / pause of any video on the page increments this, so the app can
  // order a state report against a command result (which of the two is newer). It starts at
  // the page's load time (ms), so it also keeps growing across a reload of the tab.
  let playbackSeq = Date.now();
  document.addEventListener("play", () => { playbackSeq += 1; }, true);
  document.addEventListener("pause", () => { playbackSeq += 1; }, true);

  function windowGeometry() {
    // Brief 013: where this page sits on the screen, so the app can tell where the user's gaze
    // falls on the Short when the Short is watched in the browser (not in the app's preview).
    // screenX / outerWidth are device-independent pixels; innerWidth and the video rectangle are
    // CSS pixels (they include the browser zoom, which devicePixelRatio reveals).
    return {
      sx: window.screenX,
      sy: window.screenY,
      ow: window.outerWidth,
      oh: window.outerHeight,
      iw: window.innerWidth,
      ih: window.innerHeight,
      dpr: Math.round(window.devicePixelRatio * 1000) / 1000,
    };
  }

  // Brief 015.2 (Auto Scroll): a Short does not end - YouTube sets loop=true and the video
  // seeks back to 0 (measured on youtube.com, Nov 2026: no "ended" event, a seeking/seeked pair
  // after a position within 0.2 s of the duration). A wrap from the last second to the start of
  // the same Short counts as one completed play-through.
  let loopVideo = null;
  let loopCount = 0;
  let lastTime = 0;
  let lastDuration = 0;
  document.addEventListener("timeupdate", (event) => {
    const v = event.target;
    if (!(v instanceof HTMLVideoElement) || v !== activeVideo()) return;
    lastTime = v.currentTime;
    lastDuration = v.duration;
  }, true);
  document.addEventListener("seeking", (event) => {
    const v = event.target;
    if (!(v instanceof HTMLVideoElement) || v !== activeVideo()) return;
    const id = videoIdFromLocation();
    if (id !== loopVideo) {
      loopVideo = id;
      loopCount = 0;
    }
    if (v.loop && Number.isFinite(lastDuration) && lastDuration > 0 && lastTime >= lastDuration - 1.0 && v.currentTime < 1.0) {
      loopCount += 1;
    }
    lastTime = v.currentTime;
  }, true);

  function readState() {
    const id = videoIdFromLocation();
    const video = id ? activeVideo() : null;
    const like = id ? likeButton() : null;
    return {
      is_shorts: id !== null,
      video_id: id,
      visible: document.visibilityState === "visible",
      has_video: video !== null,
      // YouTube ignores navigation until the active video has loaded (verified on the live
      // site), so actions wait for HAVE_CURRENT_DATA.
      video_ready: video !== null && video.readyState >= 2,
      paused: video ? video.paused : null,
      position: video && Number.isFinite(video.currentTime) ? Math.round(video.currentTime * 10) / 10 : null,
      rate: video && Number.isFinite(video.playbackRate) ? video.playbackRate : null,
      duration: video && Number.isFinite(video.duration) && video.duration > 0 ? Math.round(video.duration * 100) / 100 : null,
      loops: id !== null && id === loopVideo ? loopCount : 0,
      ad: video ? adShowing(video) : null,
      playback_seq: playbackSeq,
      liked: like ? like.getAttribute("aria-pressed") === "true" : null,
      signed_in: id ? signedIn() : null,
      can_previous: id ? navigationAvailable("up") : null,
      can_next: id ? navigationAvailable("down") : null,
      video_rect: videoRect(video),
      window: windowGeometry(),
    };
  }

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  let navigatedSinceLoad = false;

  async function waitFor(predicate, timeoutMs, stepMs = 40) {
    const deadline = performance.now() + timeoutMs;
    while (performance.now() < deadline) {
      const value = predicate();
      if (value) return value;
      await sleep(stepMs);
    }
    return predicate();
  }

  function result(outcome, reason, extra) {
    return Object.assign({ outcome, reason: reason || "" }, extra || {});
  }

  function isDisabled(button) {
    return button.disabled || button.getAttribute("aria-disabled") === "true";
  }

  function isHiddenHost(direction) {
    // At the first Short of a feed YouTube keeps the "previous" button in the layout but hides
    // its host (aria-hidden, visibility: hidden, opacity 0); a click on it does nothing
    // (verified on the live site, Nov 2026).
    const host = document.querySelector(`#navigation-button-${direction}`);
    if (!host) return true;
    const aria = host.getAttribute("aria-hidden");
    if (aria !== null && aria !== "false") return true;
    const style = getComputedStyle(host);
    return style.visibility === "hidden" || style.display === "none" || Number(style.opacity) === 0;
  }

  function boundaryReason(direction) {
    return direction === "up" ? "already at the first Short" : "no next Short available";
  }

  function navigationAvailable(direction) {
    const button = navigationButton(direction);
    return !!button && isVisible(button) && !isDisabled(button) && !isHiddenHost(direction);
  }

  async function navigate(direction, timeoutMs) {
    const started = performance.now();
    // YouTube ignores navigation until the active video has loaded; a gesture made while the
    // next Short is still loading waits for it (bounded) instead of failing.
    const ready = await waitFor(() => {
      const video = activeVideo();
      return video !== null && video.readyState >= 2;
    }, Math.min(1500, timeoutMs / 2));
    if (!ready) return result("rejected", "the Short is still loading");
    if (!navigatedSinceLoad) {
      // Brief 010: right after the Shorts page loads, YouTube ignored a click on the next
      // button sent while the first Short's playback had not yet advanced (live site: 4 of 5
      // such attempts failed, 0 of 7 once playback had run 0.2 s). Wait for that, bounded,
      // before the first navigation only; later swipes are not delayed. No retry is sent, so
      // a navigation can never happen twice.
      await waitFor(() => {
        const video = activeVideo();
        return video === null || video.paused || video.currentTime >= 0.15;
      }, Math.min(1000, timeoutMs / 3));
    }
    const before = videoIdFromLocation();
    const button = navigationButton(direction);
    if (!navigationAvailable(direction)) return result("rejected", boundaryReason(direction));
    button.click();
    timeoutMs = Math.max(200, timeoutMs - (performance.now() - started));
    const changed = await waitFor(() => {
      const now = videoIdFromLocation();
      return now && now !== before ? now : null;
    }, timeoutMs);
    if (changed) {
      navigatedSinceLoad = true;
      return result("succeeded", "", { video_id_before: before, video_id_after: changed });
    }
    return result("failed", "the active Short did not change", { video_id_before: before });
  }

  function dismissSignInDialog() {
    const dialog = [...document.querySelectorAll("ytd-modal-with-title-and-button-renderer, [role=dialog]")]
      .find((el) => isVisible(el) && /sign in/i.test(el.innerText || ""));
    if (!dialog) return false;
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    const backdrop = document.querySelector("tp-yt-iron-overlay-backdrop.opened");
    if (backdrop) backdrop.click();
    return true;
  }

  async function like(timeoutMs) {
    const button = await waitFor(likeButton, Math.min(1000, timeoutMs));
    if (!button) return result("failed", "like button not found");
    if (button.getAttribute("aria-pressed") === "true") {
      return result("no_change", "already liked");
    }
    if (signedIn() === false) {
      // Clicking would only open YouTube's sign-in prompt; never attempt authentication.
      return result("rejected", "not signed in to YouTube");
    }
    button.click();
    const liked = await waitFor(() => button.isConnected && button.getAttribute("aria-pressed") === "true", timeoutMs);
    if (liked) return result("succeeded", "", { liked: true });
    if (dismissSignInDialog()) return result("rejected", "YouTube asked to sign in");
    return result("unknown", "like state did not confirm within the time limit");
  }

  function adShowing(video) {
    // YouTube marks its player while an advertisement plays; playback is not ours to change.
    const player = video.closest(".html5-video-player");
    return !!player && player.classList.contains("ad-showing");
  }

  async function togglePlayback(timeoutMs, expectPaused) {
    const video = activeVideo();
    if (!video) return result("rejected", "no active video");
    if (adShowing(video)) return result("rejected", "an advertisement is playing");
    const wasPaused = video.paused;
    if (typeof expectPaused === "boolean" && wasPaused !== expectPaused) {
      // Brief 012: the command was decided on a state that no longer holds (a duplicate or
      // delayed command, or the user changed it): do nothing rather than toggle back.
      return result("no_change", wasPaused ? "already paused" : "already playing", {
        paused: wasPaused,
        playback_seq: playbackSeq,
      });
    }
    try {
      if (wasPaused) await video.play();
      else video.pause();
    } catch (error) {
      return result("failed", `the browser blocked playback (${error && error.name})`);
    }
    const seqBefore = playbackSeq;
    const flipped = await waitFor(() => video.paused !== wasPaused, timeoutMs);
    if (flipped) {
      // The play / pause event follows the state change; report the counter after it.
      await waitFor(() => playbackSeq > seqBefore, 300, 10);
      return result("succeeded", "", { paused: video.paused, playback_seq: playbackSeq });
    }
    return result("failed", "playback state did not change", { paused: video.paused, playback_seq: playbackSeq });
  }

  const PLAYBACK_RATES = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];

  async function setPlaybackRate(timeoutMs, rate) {
    // Brief 015: the same speeds YouTube's own menu offers, on the active Short only. The
    // answer carries the rate read back from the video element: YouTube may change it again.
    if (!PLAYBACK_RATES.includes(rate)) return result("rejected", "unsupported playback rate");
    const video = activeVideo();
    if (!video) return result("rejected", "no active video");
    if (adShowing(video)) return result("rejected", "an advertisement is playing");
    if (video.playbackRate === rate) return result("no_change", "already at this speed", { rate });
    video.playbackRate = rate;
    const applied = await waitFor(() => video.playbackRate === rate, timeoutMs);
    await sleep(250); // a player that resets the rate does so right away
    const now = video.playbackRate;
    if (applied && now === rate) return result("succeeded", "", { rate: now });
    return result("failed", "the player did not keep this speed", { rate: now });
  }

  const ACTIONS = {
    next_short: (t) => navigate("down", t),
    previous_short: (t) => navigate("up", t),
    like_short: (t) => like(t),
    toggle_playback: (t, o) => togglePlayback(t, o.expectPaused),
    set_playback_rate: (t, o) => setPlaybackRate(t, o.rate),
  };

  async function perform(action, expectedVideoId, timeoutMs, options) {
    const handler = ACTIONS[action];
    if (!handler) return result("rejected", "unsupported action");
    const state = readState();
    if (!state.is_shorts) return result("rejected", "the active tab is not a YouTube Short");
    if (!state.visible) return result("rejected", "the Shorts tab is not visible");
    if (expectedVideoId && state.video_id !== expectedVideoId) {
      return result("rejected", "the active Short changed before the action");
    }
    const navigation = action === "next_short" || action === "previous_short";
    if (action !== "like_short" && !navigation && !state.video_ready) {
      return result("rejected", "the Short is still loading");
    }
    return handler(Math.max(200, Math.min(timeoutMs || 2500, 5000)), options || {});
  }

  globalThis.InteractiveScrollingShorts = { readState, perform, videoIdFromLocation };
})();
