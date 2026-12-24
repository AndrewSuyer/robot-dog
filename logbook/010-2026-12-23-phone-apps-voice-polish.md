# 010 · 2026-12-23 · Phone apps: voice everywhere, HTTPS trust, deep link

Second hour of the owner's 2-hour block (from 19:43).

## Done
- **Round 6 hardware tasks:** H36 (phone web app + firewall), H37 (phone voice over https),
  H38 (Mac for the iPhone app?), H39 (Android phone?).
  - The docs-command test now checks *every open round*, not only the newest. With round 6
    on top it had silently stopped checking round 5's commands.
- **Phone voice verified end to end:** headless Chromium over HTTPS, with a fake microphone
  playing "sit". The sim dog sat.
  - The audio context is now created inside the tap: iOS Safari keeps ones made later
    suspended.
- **HTTPS that an iPhone can trust:**
  - Decision: a tiny local CA (in `data/phone/`, never committed) signs a 397-day server
    certificate for the laptop's address.
  - Why: iOS only offers "full trust" to root certificates and rejects server certificates
    valid for over 398 days. A changed address then only needs a new server certificate,
    not a new trust step on the phone.
  - `/robodog.crt` serves the CA, and H37 has the trust steps.
  - Checked: curl verifies the server strictly against only the CA.
- **The native apps understand voice like the laptop:**
  - `just voice-export` writes `voice-commands.json`: phrases, routines, and Python's answers
    to 24 sample inputs (a test keeps it in sync).
  - Swift and Kotlin ports of the choice rules replay those answers in `swift test` and
    `just android-test`.
  - The apps use the phone's own recogniser (Apple / Android SpeechRecognizer): stop words act
    on partial results; routines are cancellable and cancelled when the app leaves the
    screen.
- **Deep link:** "Open in the app" on the phone web page hands the laptop link (with its key)
  to the native apps (`robodog://laptop?url=`).
  - Any website could fire such a link, so the apps accept only http(s) `/phone` on a private
    address or `.local` (tested in both languages).
- **Phone page extras:**
  - a "What can I say?" list;
  - the screen stays awake (Wake Lock);
  - a short buzz on press (Android);
  - a screenshot in `docs/images/phone-app.png`, linked from H36.
- **14 more dog phrases** (good night, rest, give me five, goodbye, sit pretty, protect,
  celebrate, follow me, spin around, stand still...).
  - The sweep caught five candidates that broke *other* phrases. For example, "stand up"
    taught the recogniser "up", so "back up" came out as "up". Those five were dropped, and
    the reasons are recorded in `commands.py`.
- **Silence matters:** the sweep fed speech with no silence around it. Vosk then misses short
  first words ("come", "back").
  - Real microphones have silence, so the sweep now pads: **269/276 (97 %), 0 unsafe**.
  - Phone push-to-talk had the same problem for real: people speak the instant they press.
    The laptop now adds 0.4 s of silence before and after each phone utterance.
  - The first version of that dropped the final result (the padding itself ends the
    sentence); the push-to-talk test caught it.
- ADR 0006: the X3 over Wi-Fi plus the phone needs the laptop on Ethernet (one Wi-Fi card).

## Not possible here
- Building the iPhone app (needs a Mac and Xcode) or an Android APK (needs the Android SDK
  licence; I won't accept it for the owner). Both type-check or parse, and their protocol and
  voice logic is tested.

## Next
- Owner tests: round 5 + H36 to H39.
- After H36, measure phone video delay; scale the stream down for phones if it's slow.
