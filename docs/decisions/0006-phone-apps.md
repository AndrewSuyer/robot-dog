# 0006: Phone apps: a web app served by the laptop first, then native apps that also talk to the dog directly

Date: 2026-12-24 · Status: Accepted

## Context
The owner wants a mobile app to drive the dog and watch the dog's camera: "web first, then
iPhone, then Android". The owner has an iPhone. Facts that shape the design:

- **The dog** listens for Bluetooth LE *advertisements* (ADR 0004). A browser can't send
  them: Web Bluetooth only *connects* to devices. Native apps can:
  - Android: manufacturer data, as the vendor app does.
  - iPhone: the 16-bit service-UUID trick of the vendor's iPhone app
    (`fengma.ios_service_uuids`). **[Confirmed]**: it reproduces the owner's capture.
- **The cameras** (the X3, or later the action cam and dash cam) deliver video to the
  *laptop*: USB, or the laptop on the camera's Wi-Fi. Tracking, maps, planning and recording
  also live on the laptop.
- Phone browsers allow the microphone only on HTTPS pages, and the laptop's NixOS firewall
  blocks incoming connections by default.
- Building an iPhone app needs a Mac with Xcode; this laptop runs Linux. Android apps build
  on Linux, but need the Android SDK and Gradle.

## Decision
1. **Web app first** (`robodog web --phone`, page `/phone`): the laptop stays the hub, and
   the phone is a remote screen.
   - The laptop serves video, controls, tricks, the map, and voice: the phone streams
     audio to the laptop's offline recogniser.
   - Opened to the Wi-Fi only with an access key (QR code + cookie); optional self-signed
     HTTPS for the microphone.
   - Installable from the browser ("Add to Home Screen") on iPhone and Android.
2. **Native apps second** (`apps/ios`, `apps/android`): the same controls, but the phone
   **advertises to the dog itself**, so driving works with no laptop at all.
   - Video still comes from the laptop when it's running (its MJPEG stream).
   - The dog protocol is ported to Swift and Kotlin as small pure modules, unit-tested on
     Linux against `apps/protocol-vectors.json`, which Python generates. The Python encoder
     stays the single reference.
3. Order: iPhone before Android, because the owner has an iPhone. The iPhone app can only
   be built on a Mac (owner question H38); its protocol module is still compiled and tested
   here with the Linux Swift toolchain.

## Consequences
- The web app works today on any phone, but needs the laptop on, the same Wi-Fi, and a
  firewall opening (H36).
- Two copies of the protocol (Swift, Kotlin) besides Python. The shared vectors file keeps
  them honest: any difference fails their tests.
- What only the real dog can confirm:
  - **[Unknown]** whether iOS keeps the 13 UUIDs in order and unchanged (the vendor app
    suggests yes);
  - **[Unknown]** whether the Android radio whitens the packet at the same PDU offset as
    the vendor app (13; it should, with no extra data in the advertisement).
- If the laptop is off, the native apps still drive the dog but have no video: the cameras
  can't stream to the phone without the laptop. Linking the X3 to the phone directly would
  need Insta360's own app or SDK, which we don't use (vendor apps stay off our machines).
- The laptop has one Wi-Fi card. For the X3 riding on the dog **over Wi-Fi** (H28/H34) and
  the phone at the same time: plug the laptop into the router with **Ethernet** (it has a
  port, H11). Its Wi-Fi then joins the X3, and the phone (on the home Wi-Fi) reaches the
  laptop through the router. The QR link uses the address of the default route, normally
  Ethernet, which is the right one. **[Inferred]**, not yet tried.
- Voice in the native apps uses the phone's own recogniser (Apple / Android), not Vosk:
  it's built in, works offline on most phones, and needs no 40 MB model in the app. What the
  words *mean* is not re-invented: `just voice-export` ships the phrase table, routines and
  sample answers from `robodog.voice.commands`, and the Swift and Kotlin tests replay them.
  The free-text recognisers return whole sentences, so walking needs the command on its own
  ("come here" walks; "can you come here please" doesn't); tricks and stops are lenient.
