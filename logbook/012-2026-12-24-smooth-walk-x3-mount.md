# 012 · 2026-12-24 · Pulsing walk root cause, X3 webcam and mic, wireless relay, mount

Session 21:58–22:4x (owner asked for 30–45 min). Owner answered H27, H30, H32, H36–H39.

## Done
- **Pulsing walk (H30/H36): root cause, very likely.** Session logs showed the held command
  never paused, so the cause was below the software. The vendor app does the same (one packet
  state while held, 0 on release, 100 ms repeat), so the protocol was right. But
  `journalctl -u bluetooth` shows "Failed to add advertisement: Failed (0x03)" **at the exact
  second each of the owner's six sessions started** (02:21:28Z = 21:21:28 local, and so on).
  The timed profile was refused, and the old code silently fell back to BlueZ's default
  timing: the kernel's 0x0800 slots = 1.28 s between packets [Inferred from the kernel
  source]. Walking pulsed; tricks still worked (one packet is enough).
  Checked in BlueZ 5.86's source: `MinInterval` is *not* experimental, so no system config is
  needed.
  - Fix: a 20 ms repeat (Bluetooth's minimum; this adapter accepts it, tested with a
    non-dog test beacon).
  - Fallbacks, in order: 20 ms at default TX power, 100 ms, a retry, a power cycle, then the
    slow default *with a printed WARNING*.
  - The rate is printed on connect. `--adv-interval`, `dog-test --plan smooth` (100/50/20 ms
    comparison) → H40.
  - Why the refusals happened that evening is unknown (the same profile works now).
- **X3 USB (H27):** `video1` is the UVC metadata node → `resolve_camera()`: `--camera x3|auto`,
  and a metadata node is swapped for its picture sibling (sysfs only, no camera access).
  Plain advice when the X3 isn't in webcam mode.
- **X3 microphone:** webcam mode includes a UAC mic. `--device x3` (voice) / `web --mic x3`,
  with conversion to 16 kHz mono when the device refuses 16 kHz.
- **Echo guard (H32):** after a trick, show or routine, always-on mics obey only stop words
  for 8 s. Phone push-to-talk is exempt (deliberate).
- **Wireless with sound:** the Insta360 app can push RTMP to a custom address. Added
  `mediamtx` to the flake; `just x3-rtmp` relays to `rtsp://127.0.0.1:8554/dog`. Voice can
  read a stream's audio (`--mic rtsp://...`, ffmpeg).
  - Tested end to end with a synthetic H.264 + AAC stream: OpenCV frames; "sit" recognised.
  - Topology: the laptop and phone both join the X3's Wi-Fi (the dog is Bluetooth, so no
    internet needed) → H43.
- **Mount:** `docs/hardware/x3-mount.md`: a waist "saddle" between the leg joints (from the
  belly photo), upright camera, lanyard, optional selfie-stick "drone view", USB "leash".
  `--camera-on-dog` refuses tipping tricks (they become Stop).
- **Phone "save as app" (H37):** iPhone home-screen apps don't share Safari's cookies → the
  app opened without the key and was denied. The phone page now links
  `/manifest.webmanifest?key=…`, whose `start_url` carries the key (only for key holders).
- X3 probe serial number redacted before committing. The probe's webcam frames show the
  owner: untracked (in one earlier commit, 6a2c2c1) and usb-probe JPEGs are now git-ignored.
- **X3 webcam picture is 16:9 stacked** (back lens on top), not the 1:2 shape reviews
  described, so `--reframe auto` would have refused it. `--camera x3` now uses the stacked
  layout at 1920x1080. Geometry [Inferred]; the yaw of "straight ahead" is checked in H42.

## Decisions
- No system Bluetooth changes (no Experimental flag needed); everything stays user-level.
- RTMP via the vendor *phone* app is acceptable: nothing is installed on the laptop, and
  mediamtx is open source and comes from nixpkgs.

## Next / blocked
- Owner: H40 (most important), H42, H44, H41, H43; leftovers H28, H22, H31, H33–35, H21.
- If H40 is still pulsing at 20 ms: try toggling a trailing dummy byte to force fresh
  advertising events, and measure packet spacing with nRF Connect on the iPhone.
- If H43 works: a `--camera x3-wifi` shortcut, and phone-app video from the relay.
