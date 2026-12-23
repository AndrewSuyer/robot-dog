# 004: Triage of round-2 hardware failures; tools to make the owner's cameras work

**Date:** 2026-12-23 · **Phase:** 1-3 · **Trigger:** owner's round-2 answers (H10-H15)

## What the owner reported
- H10 dog: four tries, all `DBusError: Failed to register advertisement`. The iPhone FENG MA
  app does control the dog. The dog doesn't appear in nRF Connect (expected: it only receives).
- H11 dash cam: no Down key (keys: power, left, M, right, OK); no Wi-Fi menu; "No Card". My
  `cam-probe` crashed with `GLIBC_2.43 not found` from `nmcli`.
- H12 action cam: micro-USB, unsure if the cable carries data. H13 deferred. **H14 declined:
  no new cameras.** H15: sim dashboard fine, Ctrl-C hangs for minutes.

## Diagnosis and fixes
- **BLE registration**:
  - The bluetoothd log has `Failed to add advertisement: Failed (0x03)` at 07:55-08:05. That
    was right after the laptop resumed from suspend at 07:52, which reset a USB device.
  - Registration works now, while a Bose speaker streams A2DP and during an active scan. So
    the cause was not audio, scanning, power source or TX power; most likely a transient
    controller state after resume.
  - Fix: `BlueZBroadcaster` now checks the adapter and clamps TX power to the adapter's maximum
    (7 dBm; I had asked for 10). It tries a fast profile, then BlueZ defaults. It can switch
    the adapter off and on through D-Bus (verified a normal user may write `Powered`). If all
    of that fails, it prints a plain diagnosis.
  - The CLI resets by default (`--no-reset-bluetooth` turns it off) and shows the error without
    a traceback. The fallback path was verified live by forcing the first profile to fail.
- **nmcli crash**: the dev shell's `LD_LIBRARY_PATH` (needed by Python wheels) leaked into the
  host's `nmcli`. New `tools/proc.run` strips loader variables for every external program; it
  is used by `wifi` and `bt_discover`, and the rule is noted in CLAUDE.md.
- **Ctrl-C hang**: reproduced (still running 20 s after SIGINT, with an MJPEG stream and a
  WebSocket open). uvicorn waits for connections to close and the video stream never does; a
  second Ctrl-C (force exit) would also skip the app's Stop.
  - Fix: `web.server.serve` sends Stop from the signal handler, sets a closing event that ends
    the streams and closes sockets, and uses a 1 s graceful timeout.
  - Measured exit: 0.4 s, clean.

## New tools (all with tests; 160 pass)
- `robodog ble-beacon`: broadcasts the idle packet and prints what nRF Connect should show,
  to prove the laptop transmits.
- `fengma.search_packets`, `tools/dog_capture`, `robodog dog-find`: find dog packets in any
  capture (JSONL from `ble-record`, or a raw btsnoop file from `just ble-sniff`).
  - Purpose: decode the **iPhone app's** packets. iOS forbids manufacturer data, so that app
    must use another layout, which the dog accepts.
  - Finding: several (channel, offset) pairs give the same whitening keystream (one 127-bit
    LFSR sequence), so hits are reported with all equivalent interpretations.
- `robodog wifi-watch`: read-only. It takes a baseline scan, then flags new strong or
  camera-like networks while the owner tries the buttons.
- `robodog usb-watch`: polls sysfs and reports and classifies new USB devices (UVC, mass
  storage, vendor-specific).
  - A UVC device is read continuously, because cheap action cams drop out of webcam mode
    otherwise (Linux report). The tool saves formats, snapshots and fps.
  - It also saves `lsusb -v` and the kernel log lines.

## Decisions
- **ADR 0005**: use only the owner's cameras. The order is USB "PC camera" mode first, then
  Wi-Fi if the hardware has it, then a vendor USB protocol, then offline clips. I ask for a
  microSD card because both cameras say "No card", and many cheap cameras disable USB webcam
  mode and Wi-Fi without one.
- The manual text "非WIFI无需下载" ("non-Wi-Fi models: no need to download the app") means the
  manual covers non-Wi-Fi variants. The owner's unit may be one, which H18 will settle.

## Next
- Owner tasks, round 3: H16 (dog retry + iPhone check of the beacon), H17 (record the iPhone
  app), H18 (dash cam Wi-Fi + menu photos), H19/H20 (USB webcam mode, cable hunt), H21 (microSD).
- If a camera shows a vendor-specific USB interface, research its protocol from the descriptors.
- Viidure APK static analysis, if the dash cam turns out to have Wi-Fi.

## Blocked
Everything on real hardware waits for round 3.
