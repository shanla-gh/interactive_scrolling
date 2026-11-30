# YouTube player application identity — Brief 015 (M119)

## What the platform requires (read 2026-11-30)

Required Minimum Functionality (`developers.google.com/youtube/terms/required-minimum-functionality`,
read in full):

* "API Client Identity and Credentials": API clients using the embedded player "must provide
  identification through the `HTTP Referer` request header".
* "Set the Referer": "In WebView integrations such as a mobile app or desktop app, `HTTP
  Referer` is empty by default". For a desktop app, "set the `Referer` by adding it as an HTTP
  Header"; for .NET the page names `CoreWebView2HttpRequestHeaders.SetHeader`.
* "Referer format": "Within the URL, the domain name must be your application identifier". For
  Windows apps outside a store: "Windows apps contain a package identity in the app manifest:
  `Name_Version_Architecture_ResourceID_PublisherID`. Use only the `Name` attribute."
* Consequence of missing identification: "might result in reduced functionality in the
  YouTube embedded player". Error 153 ("does not include the HTTP Referer header or equivalent
  API Client identification") is listed in the IFrame API reference (read only as a summary).
* "WebView Type": "use one of the OS-provided WebView types when available". WebView2 is
  Windows' OS-provided web view, though the page lists only Android and Apple examples.

## Where the app stands

* **The player sends no application identity.** Its requests carry the local page origin
  (`http://127.0.0.1:<port>/…`). Playback works (5/5 and 10/10 in tests), but this is **not the
  documented identification**.
* The app has **no Windows package identity**. It is installed as a per-user folder by
  `Install.cmd`, not as MSIX.

## The supported route: package identity "with external location"

Microsoft (`learn.microsoft.com/…/grant-identity-to-nonpackaged-apps`, read in full): a small
identity package lets an existing unpackaged desktop app obtain a package identity
("unlocks Windows platform features that are otherwise unavailable to unpackaged apps")
without converting the whole app to MSIX. The program files stay in their installed folder.

| Requirement | Source | Consequence |
|---|---|---|
| Windows 10 2004 (build 19041) or later | "`AllowExternalContent` … introduced in Windows build 10.0.19041.0" | fine for Windows 10/11 |
| The identity package is **signed**, and "`Publisher` must match the `Subject` of the certificate" | same page | needs a certificate |
| "signed with a certificate that is trusted on the target computer" | same page | self-signed works **only** on a computer where its public certificate was added to Trusted People (development) |
| Distribution: "a production certificate from an IT Department or a service like Azure Trusted Signing will be required" | same page | **paid**: a Director decision |
| Tools: MakeAppx / signtool (Windows SDK) | – | **not installed here** |

A full MSIX package would also give an identity. It would replace the per-user installer,
which works today, and needs the same signing, so it brings no benefit over the
external-location route.

**Decision:** MSIX conversion is **unsuitable** (replaces a working installer for no gain).
Packaging with external location is **necessary** for documented compliance, and it needs a
signing certificate. **Blocked on the Director:**
1. Choose the identity `Name` and the publisher (certificate subject).
2. Decide on a signing service (Azure Trusted Signing or another code-signing certificate;
   both paid).
3. Authorize installing the Windows SDK, and for local development trusting a self-signed
   test certificate (a system certificate-store change).

## What was implemented now (ready for the identity)

* `product.app_identity()`: the identity `Name`, read from `product_flags.json`
  (`"youtube_app_id"`, written by a future identity-packaged build) or
  `INTERACTIVE_SCROLLING_APP_ID`. **Empty by default and never invented.** Invalid values are
  ignored.
* The Shared Feed player process sets `Referer: https://<Name>/` on requests to `youtube.com`
  and `youtube-nocookie.com` only, through pywebview's request hook. pywebview applies the
  header with WebView2's `SetHeader`, the mechanism the RMF names for .NET apps.
* **Mechanism verified locally:** `scripts/verify_player_identity_015.py` runs a WebView2
  window against a local echo server with the fake identity `identity-mechanism-test.invalid`.
  The server received `https://identity-mechanism-test.invalid/` with the hook, and no Referer
  or the page URL without it (`reports/b15/identity_mechanism.json`). It was never sent to
  YouTube.
* Unit tests: no identity by default, flag and validation, YouTube hosts only.

## Other platform rules checked against the product

| Rule (source) | Product consequence |
|---|---|
| No background player (Developer Policies III.I.9, summary only) | the player pauses when minimized |
| One autoplaying player per screen (RMF, verbatim) | Dual Feed needs a redesign (M127) |
| No overlays over the embedded player (RMF, verbatim) | previews, effects and gaze are drawn outside the player |
| Don't block or modify ads (III.I.5, summary only) | sync only calls the documented play / pause / seek / rate methods; behaviour during ads is unverified |
| `setPlaybackRate` "does not guarantee that the playback rate will actually change"; loading a video resets the rate to 1 (IFrame API, verbatim) | playback-speed control must read back the actual rate (M124) |

**Still not read verbatim:** Developer Policies III.E, III.F, III.G and III.I (the fetch tool
returns only the first 40 % of that page; the rest came as a summary). They must be read by a
person before any public release. **The app is not described as compliant.**

---

## Brief 015.2 (M139): identity lifecycle and policy review

**Sources read** (30 November 2026):

* *Required Minimum Functionality* (RMF): read in full.
* *Developer Policies*: sections III.A–III.D read verbatim. III.E–III.I only as an
  automatically extracted summary, because the page is longer than the reading tool returns.
  **The verbatim text of III.E, III.F, III.G and III.I, and the 21 items of III.I, still
  needs a manual reading.** Nothing here claims compliance with what was not read.

**Identity, end to end:**

| Step | State |
|---|---|
| Requirement (RMF, "API Client Identity and Credentials") | the embedded player's requests must carry `Referer: https://<app id>/`. For a Windows app outside the Store, the app id is the `Name` of the package identity. `noreferrer` and Referrer-Policy values that suppress the Referer are not allowed |
| What happens without it | RMF: "might result in reduced functionality in the YouTube embedded player". This is not a refusal. Today the Shared Feed player has the local page origin as its Referer: the identity is missing, and the player is a development feature |
| Where the identity comes from | `product.app_identity()`: `product_flags.json` `youtube_app_id`, written by an identity-packaged build, or `INTERACTIVE_SCROLLING_APP_ID`. Validated; never invented |
| Sending it | the WebView2 player process sets the header on every request to youtube.com and youtube-nocookie.com (`player_host`), the mechanism the RMF names for .NET / WebView2 (`CoreWebView2HttpRequestHeaders.SetHeader`). Verified locally (`verify_player_identity_015.py`): sent when set, absent when not |
| Getting a real package identity without the Store | a sparse package ("packaging with external location") gives the existing executable a package identity. It must be **signed with a certificate the computer trusts**. A self-signed certificate works only after it is installed into the machine's *Trusted People* store |
| Free development route | self-signed certificate + sparse package + `Add-AppxPackage -ExternalLocation`. **Not done**: installing a trust certificate into the Director's system is a machine-wide security change the brief does not authorise. Even then it proves only the mechanism, not YouTube's production acceptance |
| Production route | a certificate from a trusted CA, or a paid signing service (Azure Trusted Signing). Requires a purchase and an account: the Director's decision |

**Exact remaining steps** (when the Director authorises them):

1. Choose the package `Name` (reverse-DNS form, e.g. `com.<owner>.interactivescrolling`)
   and the publisher.
2. Install the Windows SDK (for `makeappx` / `signtool`; free).
3. Development: create a self-signed certificate, trust it on this computer only, build and
   sign the sparse package, register it with the app's folder as the external location, set
   `youtube_app_id`, and run the Shared Feed. Expected result: the player's requests carry
   the identity. Security implication: a certificate the machine trusts for packages; remove
   it after the test.
4. Production: sign with the trusted certificate instead, then repeat the same check on a
   clean computer.

**Policy points applied in this run:**

| Rule (source) | Consequence for the product |
|---|---|
| No overlays, frames or other visual elements in front of any part of an embedded player (RMF "Overlays and frames") | effects, previews and controls are placed outside the player area; nothing is drawn over the Shared Feed or Watch player |
| A viewport of at least 200 × 200 px, large enough for its controls (RMF) | the player windows keep their minimum size (240 × 420) |
| Autoplay only when more than half the player is visible; never two simultaneously autoplaying players on one screen (RMF "Autoplay and scripted playbacks") | the Shared Feed never plays while minimised (Brief 014). **Dual Feed cannot have two playing embedded players at once** (M145) |
| Only changes described by the API documentation (RMF "YouTube Player attributes") | the player is driven only through documented IFrame API calls: load, play, pause, seek, `setPlaybackRate` |
| Actions on YouTube resources clearly initiated by the user (Developer Policies III.C.2, verbatim) | Shared Feed playback follows the Host's own playback; the Guest opens the player themselves. Auto Scroll acts in the user's own browser, switched on explicitly |
| No interfering with ads (III.I, summary) | Auto Scroll never advances past an advertisement; speed changes are refused during ads; nothing hides or skips ads |
| No accessing data through non-API technology (III.I, summary); no modifying content (III.C.5) | previous / next previews use no fetched YouTube images or recommendations (M142) |
| No storing of audiovisual content (III.E.1, summary) | the live preview stays in memory; research recordings contain the camera, never YouTube |
