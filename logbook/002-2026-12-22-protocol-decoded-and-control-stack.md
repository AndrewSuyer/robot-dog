# 002: Dog protocol decoded; control stack and simulator

2026-12-22 · session length: ~1 h 15 min · author: Claude

## Inputs from the human
Round-1 answers: iPhone only (no Android); has a printer, Ethernet, tools, scale, tape;
room size flexible; dash cam rear camera included; no microSD card. Photos of the remote,
dash cam manual cover, dog belly, dog battery, and remote battery bay. BLE scans with the dog
off and on. Action cam: no USB device, no Wi-Fi.

## What I did, in order
1. **BLE scans:** the on and off scans had identical device sets, so the dog doesn't
   advertise. That counted against the Rapidpower GATT hypothesis.
2. **Photos:** converted the HEIC files (added libheif, imagemagick and zbar to the flake);
   indexed them in `docs/hardware/photos/README.md`. Findings: 18650 1200 mAh battery; 2×AA
   remote; every remote key label readable. The dash cam QR code decodes to a Viidure app page,
   and the manual says to **long-press DOWN** for the hotspot.
3. **Action cam:** the kernel log shows no USB connection attempt at all, so either the cable
   is charge-only or the camera needs a card. No Wi-Fi.
4. **New tools:** `ble-record` (every advertisement plus typed markers), `bt-discover` (classic
   + LE), `cam-probe` (read-only Wi-Fi camera identification), and
   `robodog.tools.wifi.camera_network` (joins a hotspot only if Ethernet is up, with a
   never-default NetworkManager profile, then restores the previous Wi-Fi).
5. **Decompiled the FENG MA APK** (84 MB; jadx). Package `com.frank.fengma`, the same developer
   as the YEL dog app. The dog has **no Bluetooth stack**. The app builds XN297-style 2.4 GHz
   packets and hides them in BLE advertisements, pre-whitened for channel 39. Full write-up:
   `docs/protocols/fengma-ble.md`.
6. **Verification:** compiled the decompiled `AdvData.java` with a JDK (added `jdk_headless`)
   and generated 66 golden vectors. The Python encoder matches all of them byte for byte. The
   app's three XOR tables are exactly the BLE whitening keystream at PDU offset 13, which also
   pins down the advertisement layout we must reproduce.
7. **BlueZ source check:** "broadcast"-type advertisements get no Flags AD, and updating
   `ManufacturerData` refreshes the advertisement live. Wrote `BlueZBroadcaster` (dbus-fast)
   and **verified that registration works without root** on this laptop.
8. **Control stack (Phase 2):**
   - `DogDriver` base: Stop on connect, close and exception; deadman timer; listeners.
   - `Clock` abstraction; `SimClock` makes sim tests instant and deterministic.
   - World sim: room, box and disc obstacles, collisions. Noisy unicycle dog model with
     placeholder speeds.
   - `FengmaDog` with the same button semantics as the app (held arrows, 0.5 s presses);
     `MotionController` (open-loop forward/turn); `SessionRecorder` (JSONL).
   - curses teleop with latched arrows and a heartbeat; `just dog-test`, a guided step-by-step
     first contact that records the human's observations.
   - 123 tests, lint clean.
9. Updated the dossiers' §0 tables, ADR 0004, the master plan, and a new round of hardware tasks
   (H10-H12).

## Decisions and why
- **Laptop Bluetooth as the transmitter (ADR 0004)** rather than buying an ESP32: zero
  hardware, and BlueZ's behaviour matches the protocol's layout requirement. The ESP32 stays the
  fallback.
- **Latched arrows in teleop:** terminals can't report key releases. Latching plus a 0.2 s
  heartbeat and a 0.7 s deadman gives remote-like driving that still fails safe.
- **Synchronous `_send`:** lets the deadman fire from either the real-time watchdog or the
  simulated clock, with identical behaviour in both.
- **No USB Wi-Fi adapter needed:** the human has Ethernet; the wifi helper enforces that it's
  connected before touching the camera network.
- Kept the Rapidpower codec but marked it superseded, as a record of the disproved hypothesis.

## Things I'm unsure about
- Whether the laptop's advertising interval and update latency are good enough. BlueZ honours
  `MinInterval`/`MaxInterval`; the kernel may still pick a slightly different interval.
- When the dog accepts pairing. H10 tries "pair right after power-on" first.
- The kernel could in theory send ADV_SCAN_IND instead of ADV_NONCONN_IND. The PDU layout is
  the same either way, so the offset still holds.

## Next
- Phase 3 camera layer, which needs no hardware: `CameraSource` interface, file and sim
  sources, and a simple renderer of the sim world from an overhead camera.
- Phase 4 groundwork in the sim: ArUco marker detection → dog pose.

## Blocked on the human
H10 (first contact with the dog), H11 (dash cam probe), H12 (data cable + microSD card).
