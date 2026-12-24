# 009 · 2026-12-23 · Many more voice phrases; phone apps (web, iPhone, Android)

The owner asked for 2 hours (from 19:07): more voice commands ("many common things you would
say to a dog", plus "guard" and "shake buttocks", added to PROJECT.md), and a mobile app to
drive the dog and see its camera. Order: web, then iPhone, then Android.

## Voice
- **About 140 phrases**, grouped by what the Atlas can do: "guard" → patrol, "play dead" →
  lie down, "high five" → paw, "treat" → beg, ... The full list is generated into
  `docs/voice-commands.md`, and a test keeps it in sync.
- **Routines** for things the dog has no button for, cancelled by any new command:
  - "shake buttocks": a wiggle, quick left/right turns that swing its back end;
  - "good boy": a happy wiggle, then a wave of the paw;
  - "fetch": out, turn around, back, sit.
- **`robodog voice-check`** speaks every phrase with espeak-ng (US and UK voices) through the
  real model. The first run understood **83 %**, and it taught me that Vosk matches *word by
  word* inside the phrase list:
  - "good dog" came out as "go dog", and "go" walked the dog;
  - "sit" became "seat" (from "take a seat"), then "it" (from "get it").
- Fixes:
  - **Use the recogniser's 5 best guesses** and pick the one whose phrase covers every word
    heard.
  - **A stop in the top two guesses wins.**
  - **Moving (walk, turn, routine) needs the top guess and full coverage.**
  - **Phrases that collide were dropped:** potty/party, beg/wag, settle/paw, "let's dance"
    heard as "left", and others.
- Result: **93 %, 0 unsafe**: no stop phrase lost, and no trick phrase turned into a walk.
  A robot voice is harder than a person, so treat that as a floor.
- A test checks that every phrase word is in the model's vocabulary ("walkies" wasn't).

## Phone app, step 1: web (`robodog web --phone [--https]`)
- Decision: **ADR 0006**. The laptop stays the hub: it holds the Bluetooth link and the
  cameras. A browser *can't* advertise to the dog, so the web app must go through it.
- The `/phone` page:
  - video (drag to look around a 360° view, pinch to zoom);
  - a big STOP, and a hold-to-drive pad with the same deadman repeats as the dashboard;
  - tricks + "show off", a tap-to-go map, and a landscape layout.
- **Hold to talk:** the phone streams 16 kHz audio over `/ws/audio`; the laptop's offline
  recogniser feeds *one* long-lived voice runner. A routine therefore keeps going after you
  let go of the button, and the next command cancels it.
- **Access key:** in the QR code's link, then a cookie; stored git-ignored in `data/phone/`.
  Without it the phone gets a "scan the QR code" page.
- **Optional HTTPS:** a self-signed certificate for the laptop's address, because phones
  only allow the microphone on secure pages.
- **Installable:** manifest, service worker (an "is the laptop on?" page), paw icons drawn in
  code.
- **The NixOS firewall is on** (checked). The phone needs a temporary rule; the exact
  command is printed and goes in H36.
- Checked in headless Chromium emulating a 390×844 phone: hold ▲ moved the sim dog, release
  stopped it. Screenshots in portrait and landscape caught a CSS bug (`hidden` overridden by
  `display: grid`), now fixed. A test pushes real speech through `/ws/audio`.

## Native apps, steps 2 and 3
- `fengma.ios_service_uuids`: the iPhone layout, now **verified on the owner's capture** (the
  first advertisement, all 13 UUIDs in order).
- `apps/protocol-vectors.json`, generated from Python, is the contract for both ports.
- **iPhone (`apps/ios`):**
  - the protocol package passes `swift test` here (the new `nix develop .#apps` shell);
  - the SwiftUI app has a Direct tab (advertises to the dog itself: Stop-first, deadman,
    Stop on background) and a Laptop tab (the web app);
  - XcodeGen project and a beginner Mac guide;
  - the app part is only syntax-checked: it needs a Mac (H38).
- **Android (`apps/android`):**
  - the Kotlin protocol matches all vectors;
  - the app (manufacturer-data advertiser, laptop video and page) **type-checks against
    the Android 15 framework**: AOSP classes from Maven Central, pinned in the flake;
  - not built into an APK: that needs Google's SDK and its licence, which I didn't accept
    on the owner's behalf.
- Nix quirk: SwiftPM in `nix shell` can't find libdispatch. A `mkShell` with Swift's stdenv
  fixes it.

## Next
- Hardware questions for all of this (H36 to H39).
- More phone polish.
