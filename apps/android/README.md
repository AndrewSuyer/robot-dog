# robodog for Android

A native Android app (ADR 0006), the Android twin of `apps/ios`:

- **Direct**: drives the dog *from the phone itself* over Bluetooth, as the vendor's FENG MA
  Android app does (manufacturer data, company `0x0006`). There's a big STOP, hold-to-move
  arrows, all the tricks, and a Pair button. With a laptop link set, the laptop's camera
  video shows on top.
- **Laptop page**: the web app from `robodog web --phone` inside the app.

| Part | Status |
|---|---|
| `app/src/main/java/robodog/fengma/Fengma.kt` (the dog's radio packets) | **[Confirmed]** byte-identical to the Python encoder: `just android-test` |
| `app/src/main/java/robodog/app/` (screen + Bluetooth) | Type-checks against the Android 15 framework (`just android-test`); **[Unverified]** on a phone. An installable APK needs the Android SDK (Android Studio) |

No libraries: only the Android SDK, with views built in code.

## Building it

The easy way, on any computer (Windows, Mac or Linux):

1. Install **Android Studio** (free, from developer.android.com/studio) and open it once; it
   downloads the Android SDK.
2. **File → Open** this `apps/android` folder. Let it "sync" (downloads the build tools, a few
   minutes the first time).
3. On the phone: Settings → About phone → tap **Build number** 7 times (this turns on
   developer options), then Settings → System → Developer options → **USB debugging** on.
4. Plug the phone in, allow the computer, pick the phone in Android Studio's top bar and
   press ▶ (Run).
5. Open robodog and allow **Nearby devices**. Switch the dog on, tap **Pair with the dog**
   within a few seconds, then try STOP, a trick, and hold ▲.

**Safety:**
- Test with the dog's legs free first.
- STOP is always on screen.
- The dog also stops when you let go of an arrow, when the app leaves the screen, and if a
  held arrow stops being refreshed for half a second.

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
