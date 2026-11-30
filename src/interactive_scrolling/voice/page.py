# ruff: noqa: E501 - JavaScript inside a Python string
"""The voice page (Brief 015, M121): WebRTC audio inside the WebView2 voice process.

Design (VOICE_ARCHITECTURE_015.md):
* **Joining never opens the microphone.** The connection is negotiated with an audio
  transceiver whose sender has no track; ``enableMic`` attaches a microphone track with
  ``replaceTrack`` (no renegotiation), ``revoke`` stops the track at once and detaches it.
* **Encryption is WebRTC's own** (DTLS-SRTP); no custom cryptography. Signalling messages
  (offer, answer, ICE candidates) leave the page only through ``pywebview.api.signal``; the
  application relays them over its encrypted session.
* **No STUN or TURN server** (``iceServers: []``): host candidates only, so private networks
  (LAN or a private VPN) work and nothing contacts a third party.
* **Separate audio paths:** the microphone track is the only thing sent; the friend's voice
  plays in its own ``<audio>`` element; no system or YouTube audio is captured.
* Echo cancellation, noise suppression and automatic gain are requested from the browser's
  audio processing; whether they are applied is reported by ``getSettings``.
"""

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Voice</title>
<style>body{background:#111;color:#ddd;font:12px system-ui;margin:8px}</style></head>
<body><div id="s">voice</div><audio id="remote" autoplay></audio>
<script>
"use strict";
const audio = document.getElementById("remote");
const V = {
  pc: null, transceiver: null, track: null, stream: null, remote: null, ctx: null,
  muted: false, ptt: false, pttDown: false, remoteMuted: false, volume: 1.0,
  levels: {local: 0, remote: 0}, speaking: {local: false, remote: false},
  speakSince: {local: 0, remote: 0}, quietSince: {local: 0, remote: 0},
  events: [], error: null, micError: null, ready: true, sinkId: "",
};
function log(kind, extra) { V.events.push(Object.assign({kind, t: performance.now()}, extra || {})); }
function send(msg) { window.pywebview.api.signal(JSON.stringify(msg)); }
function context() {
  if (!V.ctx) V.ctx = new AudioContext();
  if (V.ctx.state === "suspended") V.ctx.resume();
  return V.ctx;
}
function meter(which, stream) {
  const ctx = context();
  const src = ctx.createMediaStreamSource(stream);
  const an = ctx.createAnalyser();
  an.fftSize = 1024;
  src.connect(an);
  const buf = new Float32Array(an.fftSize);
  const tick = () => {
    if (which === "local" && !V.track) { V.levels.local = 0; return; }
    an.getFloatTimeDomainData(buf);
    let sum = 0;
    for (const x of buf) sum += x * x;
    const rms = Math.sqrt(sum / buf.length);
    V.levels[which] = rms;
    const now = performance.now();
    // Speaking: above the threshold for 150 ms; silent again after 400 ms below it.
    if (rms > 0.02) { V.quietSince[which] = 0; if (!V.speakSince[which]) V.speakSince[which] = now; }
    else { V.speakSince[which] = 0; if (!V.quietSince[which]) V.quietSince[which] = now; }
    if (!V.speaking[which] && V.speakSince[which] && now - V.speakSince[which] > 150) V.speaking[which] = true;
    if (V.speaking[which] && V.quietSince[which] && now - V.quietSince[which] > 400) V.speaking[which] = false;
    setTimeout(tick, 50);
  };
  tick();
}
window.voice = {
  ready: true,
  async devices() {
    const list = await navigator.mediaDevices.enumerateDevices();
    return list.filter(d => d.kind !== "videoinput").map(d => ({kind: d.kind, id: d.deviceId, label: d.label}));
  },
  async join(role) {
    if (V.pc) return "already joined";
    V.pc = new RTCPeerConnection({iceServers: []});
    V.transceiver = V.pc.addTransceiver("audio", {direction: "sendrecv"});
    V.pc.onicecandidate = e => { if (e.candidate) send({type: "ice", candidate: e.candidate.toJSON()}); };
    V.pc.onconnectionstatechange = () => log("connection", {state: V.pc.connectionState});
    V.pc.ontrack = e => {
      V.remote = new MediaStream([e.track]);
      audio.srcObject = V.remote;
      audio.volume = V.volume;
      audio.muted = V.remoteMuted;
      audio.play().catch(err => { V.error = "playback: " + err.name; });
      meter("remote", V.remote);
      log("remote_track");
    };
    log("join", {role});
    if (role === "offer") {
      const offer = await V.pc.createOffer();
      await V.pc.setLocalDescription(offer);
      send({type: "offer", sdp: offer.sdp});
    }
    return "joined";
  },
  async signal(msg) {
    try {
      if (msg.type === "offer") {
        if (!V.pc) await window.voice.join("answer");
        await V.pc.setRemoteDescription({type: "offer", sdp: msg.sdp});
        const answer = await V.pc.createAnswer();
        await V.pc.setLocalDescription(answer);
        send({type: "answer", sdp: answer.sdp});
      } else if (msg.type === "answer") {
        await V.pc.setRemoteDescription({type: "answer", sdp: msg.sdp});
      } else if (msg.type === "ice" && V.pc) {
        await V.pc.addIceCandidate(msg.candidate);
      } else if (msg.type === "bye") {
        window.voice.leave("friend left");
      }
    } catch (err) { V.error = "signal " + msg.type + ": " + err.name + " " + err.message; }
  },
  async enableMic(deviceId, processing) {
    // Only after the user's explicit switch: the app's permission gate denies the
    // microphone otherwise, so this fails with NotAllowedError.
    V.micError = null;
    try {
      // Voice processing is on by default; off only for measurements with a test tone (noise
      // suppression would treat a steady tone as noise).
      const on = processing !== false;
      const audioRequest = {echoCancellation: on, noiseSuppression: on, autoGainControl: on};
      if (deviceId) audioRequest.deviceId = {exact: deviceId};
      V.stream = await navigator.mediaDevices.getUserMedia({audio: audioRequest, video: false});
      V.track = V.stream.getAudioTracks()[0];
      // Brief 015.2: a microphone that disappears (unplugged, taken by the system) ends the
      // track; capture is over and the app is told, never silently resumed.
      V.track.addEventListener("ended", () => {
        if (!V.track) return;
        V.micError = "device removed";
        if (V.transceiver) V.transceiver.sender.replaceTrack(null);
        V.track = null; V.stream = null; V.levels.local = 0; V.speaking.local = false;
        log("mic_lost");
      });
      V.track.enabled = !V.muted && (!V.ptt || V.pttDown);
      if (V.transceiver) await V.transceiver.sender.replaceTrack(V.track);
      meter("local", V.stream);
      log("mic_on", {label: V.track.label});
      return {ok: true, settings: V.track.getSettings()};
    } catch (err) {
      V.micError = err.name;
      log("mic_error", {name: err.name});
      return {ok: false, error: err.name};
    }
  },
  async revoke() {
    // Consent withdrawn or session over: capture stops now, the sender sends nothing.
    const t0 = performance.now();
    if (V.transceiver) await V.transceiver.sender.replaceTrack(null);
    if (V.stream) V.stream.getTracks().forEach(t => t.stop());
    const ended = V.track ? V.track.readyState : "none";
    V.track = null; V.stream = null; V.levels.local = 0; V.speaking.local = false;
    log("mic_off", {ms: performance.now() - t0});
    return {state: ended, ms: performance.now() - t0};
  },
  mute(on) { V.muted = !!on; if (V.track) V.track.enabled = !V.muted && (!V.ptt || V.pttDown); log("mute", {on: V.muted}); return V.muted; },
  pushToTalk(on) { V.ptt = !!on; V.pttDown = false; if (V.track) V.track.enabled = !V.muted && !V.ptt; return V.ptt; },
  talk(down) { V.pttDown = !!down; if (V.track && V.ptt) V.track.enabled = !V.muted && V.pttDown; return V.pttDown; },
  muteFriend(on) { V.remoteMuted = !!on; audio.muted = V.remoteMuted; return V.remoteMuted; },
  volume(v) { V.volume = Math.max(0, Math.min(1, v)); audio.volume = V.volume; return V.volume; },
  async speaker(id) {
    try { await audio.setSinkId(id || ""); V.sinkId = id || ""; return {ok: true}; }
    catch (err) { return {ok: false, error: err.name}; }
  },
  leave(reason) {
    if (V.stream) V.stream.getTracks().forEach(t => t.stop());
    V.track = null; V.stream = null;
    if (V.pc) { try { send({type: "bye"}); } catch (e) {} V.pc.close(); }
    V.pc = null; V.transceiver = null; audio.srcObject = null;
    log("leave", {reason: reason || ""});
    return "left";
  },
  status() {
    return {
      connection: V.pc ? V.pc.connectionState : "none",
      ice: V.pc ? V.pc.iceConnectionState : "none",
      micActive: !!(V.track && V.track.readyState === "live"),
      micSending: !!(V.track && V.track.enabled),
      muted: V.muted, ptt: V.ptt, remoteMuted: V.remoteMuted, volume: V.volume,
      levels: V.levels, speaking: V.speaking, error: V.error, micError: V.micError,
      audioContext: V.ctx ? V.ctx.state : "none",
    };
  },
  async stats() {
    if (!V.pc) return null;
    const out = {};
    const report = await V.pc.getStats();
    report.forEach(s => {
      if (s.type === "transport") Object.assign(out, {dtlsState: s.dtlsState, dtlsCipher: s.dtlsCipher, srtpCipher: s.srtpCipher, tlsVersion: s.tlsVersion, selectedPair: s.selectedCandidatePairId});
      if (s.type === "inbound-rtp" && s.kind === "audio") Object.assign(out, {packetsReceived: s.packetsReceived, bytesReceived: s.bytesReceived, headerBytesReceived: s.headerBytesReceived, packetsLost: s.packetsLost, jitter: s.jitter, jitterBufferDelay: s.jitterBufferDelay, jitterBufferEmittedCount: s.jitterBufferEmittedCount, concealedSamples: s.concealedSamples, totalSamplesReceived: s.totalSamplesReceived, audioLevel: s.audioLevel, codecId: s.codecId});
      if (s.type === "outbound-rtp" && s.kind === "audio") Object.assign(out, {packetsSent: s.packetsSent, bytesSent: s.bytesSent});
    });
    report.forEach(s => {
      if (s.id === out.selectedPair) Object.assign(out, {rtt: s.currentRoundTripTime, pairState: s.state});
      if (s.id === out.codecId) Object.assign(out, {codec: s.mimeType, clockRate: s.clockRate});
    });
    return out;
  },
  drain() { const e = V.events; V.events = []; return e; },
  // pywebview's evaluate_js does not wait for promises: start an async call, then poll.
  results: {},
  call(id, name, ...args) {
    window.voice.results[id] = {pending: true};
    Promise.resolve(window.voice[name](...args))
      .then(r => { window.voice.results[id] = {value: r === undefined ? null : r}; })
      .catch(e => { window.voice.results[id] = {error: e.name + " " + e.message}; });
    return id;
  },
  result(id) { const r = window.voice.results[id]; if (r && !r.pending) delete window.voice.results[id]; return r || null; },
};
document.getElementById("s").textContent = "voice ready";
</script></body></html>
"""
