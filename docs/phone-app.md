# How the phone app works

Three ways to drive the dog from a phone. The decision and the reasons are in
`docs/decisions/0006-phone-apps.md`; this page explains how the pieces fit, for learning.

```
                       home Wi-Fi                       Bluetooth (fake BLE adverts)
  phone browser  ◄──────────────────►  laptop  ─────────────────────────────►  dog
  (web app)        page, video, /ws,    robodog web --phone
                   /ws/audio            (camera, map, voice recogniser)

  iPhone / Android app  ─────────────── Bluetooth, directly ─────────────────►  dog
        └── optional: the laptop's video over Wi-Fi, if the laptop is on
```

## 1. The web app (works today): `uv run robodog web --phone`

- **What the laptop serves.** The same server as the dashboard, plus the phone page
  `/phone`, all listening on the Wi-Fi instead of only on the laptop itself.
- **Why the laptop sits in the middle.** Browsers can't send the special Bluetooth adverts the
  dog listens for. The laptop can (`robodog.dog.fengma`), and it also has the cameras and the
  map.
- **Live video is MJPEG.** A never-ending HTTP response made of one JPEG after another, which
  any `<img>` tag can show.
  - The laptop always sends the *newest* frame, so a slow phone skips frames instead of
    falling behind.
  - `?w=` asks for a phone-sized picture: less data over Wi-Fi.
- **Controls go over a WebSocket (`/ws`).** Holding ▲ sends "forward" every 0.15 s. The
  laptop's **deadman** stops the dog 0.7 s after the last one (phone Wi-Fi
  can pause for a few hundred ms; the dashboard uses 0.4 s), so a dropped connection or a
  phone put to sleep can't leave the dog walking. Closing the page also stops it.
- **The access key.** Anyone on your Wi-Fi could open the page, so the QR link carries a
  random key (`data/phone/key.txt`, never committed). The phone keeps it in a cookie;
  without it every page, stream and socket is refused.
- **Voice (`--https`).** The page records the microphone while you hold the button and
  streams raw sound (16,000 numbers per second) over `/ws/audio`.
  - The laptop's offline recogniser (Vosk, `robodog.voice`) turns it into words, then into
    a command: the same 137 phrases as the laptop microphone.
  - "stop" acts as soon as it's heard, before you finish the sentence.
- **Why https.** Phones only allow the microphone on secure pages. The laptop makes its own
  small *certificate authority* (CA) and a certificate for its Wi-Fi address. Your phone
  warns about it ("not private") until you trust `/robodog.crt` once (H37).
- **Installable.** A manifest, an icon and a tiny service worker. "Add to Home Screen"
  makes it open full-screen like an app.

## 2. The native apps (written, need building): `apps/ios`, `apps/android`

- **They drive the dog without the laptop.** Phones *can* send the adverts. iPhones only
  allow a restricted kind, so the iPhone app hides the dog's packet in 13 two-byte "service
  UUIDs" exactly as the vendor app does. That layout was checked against your recording
  from the iPhone, byte for byte.
- **One protocol, three languages.** Python is the reference.
  - `just protocol-vectors` writes its exact bytes for 12 commands to
    `apps/protocol-vectors.json`.
  - The Swift and Kotlin tests must reproduce every byte.
- **Voice on the phone.** The apps use the phone's own speech recogniser.
  - `just voice-export` copies the phrase table and its decision rules (with Python's answers
    to sample sentences) to both apps, and their tests replay those answers.
  - Result: "shake buttocks" means the same everywhere.
- **Video in the apps** still comes from the laptop, when it's on. Tap **Open in the app**
  on the phone web page to hand the app the laptop's link (`robodog://laptop?url=…`). The
  apps only accept links to your home network.

## Safety, everywhere
- Stop first on connect and on exit; a deadman on every held move.
- Any stop word wins over everything; walking needs a clear, complete phrase.
- Leaving the app or page stops the dog.

## Status
- **[Confirmed]** web app in the simulator, in a phone-sized browser, including voice
  through a fake microphone.
- **[Unknown]** on a real phone and the real dog (H36, H37); native apps on a device (H38, H39).
