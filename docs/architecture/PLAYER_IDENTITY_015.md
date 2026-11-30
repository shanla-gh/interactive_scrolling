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
