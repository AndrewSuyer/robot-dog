# robodog for iPhone

A native iPhone app (ADR 0006) with two tabs:

- **Direct**: drives the dog *from the phone itself* over Bluetooth, the same way the
  vendor's FENG MA app does. No laptop is needed. There's a big STOP, hold-to-move arrows,
  all the tricks, and a Pair button. If a laptop link is set, the laptop's camera video
  shows on top.
- **Laptop**: the web app from `robodog web --phone` (video, map, voice) inside the app.

| Part | Status |
|---|---|
| `Sources/FengmaProtocol` (the dog's radio packets) | **[Confirmed]** byte-identical to the Python encoder, which matches the owner's iPhone capture. `just ios-test` builds and tests it on Linux |
| `RoboDog/` (SwiftUI + CoreBluetooth app) | **[Unverified]**: syntax-checked on Linux only. It needs a Mac to compile |

## Do you need this app?

You can try the **web app** first. It works on the iPhone today with no Mac (hardware
question H36): open the link the laptop prints, then Share → **Add to Home Screen**. The
native app adds driving without the laptop.

## Building it (needs a Mac; about 20 minutes the first time)

An iPhone app can only be built with Apple's Xcode, which runs only on macOS. A free Apple
account is enough to put it on your own iPhone; the app then runs for 7 days before Xcode has
to install it again.

1. On the Mac, install **Xcode** from the App Store (large: about 10 GB) and open it once.
2. Install Homebrew (see https://brew.sh), then in Terminal: `brew install xcodegen`.
3. Copy this repository to the Mac (for example with a USB stick, or `git clone` it from the
   laptop), then in Terminal:
   ```
   cd robot-dog/apps/ios
   xcodegen
   open RoboDog.xcodeproj
   ```
4. In Xcode: click **RoboDog** (the blue icon, top left) → **Signing & Capabilities** →
   Team: **Add an Account…** and sign in with your Apple ID, then pick "(Personal Team)".
5. Plug the iPhone into the Mac and tap **Trust** on the phone. On the iPhone: Settings →
   Privacy & Security → **Developer Mode** → on (the phone restarts).
6. In Xcode's top bar, choose your iPhone as the destination and press ▶ (Run).
7. The first time, the iPhone refuses to open the app. Go to Settings → General → **VPN &
   Device Management** → your Apple ID → **Trust**.
8. Open robodog and allow Bluetooth. Switch the dog on, tap **Pair with the dog** within a few
   seconds, then try STOP, a trick, and hold ▲.

**Safety:**
- Test with the dog's legs free first.
- STOP is always on screen.
- The dog also stops when you let go of an arrow, when the app goes to the background, and
  if the app stops refreshing a held arrow for half a second.

## How it talks to the dog

`DogRadio.swift` advertises 13 Bluetooth "service UUIDs" that spell out the dog's radio packet
(`Fengma.iosServiceUUIDs`). The dog's receiver isn't real Bluetooth; the trick is explained
in `docs/protocols/fengma-ble.md`. iOS only keeps advertising this while the app is on screen.

## Voice (hold to talk, no laptop)

The Direct tab has a **Hold to talk** button. The phone's own speech recogniser hears you,
and the app decides what you meant with the same phrases and safety rules as the laptop:
any stop word stops the dog mid-sentence; walking needs the command on its own
("come here" walks, "can you come here please" doesn't).

The phrase list, routines and answer checks are in `voice-commands.json`, generated from the
Python code by `just voice-export` (a test fails if it's out of date). The app asks for the
microphone (and on iPhone speech recognition) the first time you hold the button.

## Getting the laptop link into the app

On the phone, open the web app first (scan the QR code that `robodog web --phone` prints),
then tap **Open in the app** at the bottom of the page. The app keeps the link and shows the
laptop's video above the Direct controls. It only accepts a laptop on your home network.
