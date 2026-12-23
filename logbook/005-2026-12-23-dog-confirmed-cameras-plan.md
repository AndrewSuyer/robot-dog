# 005 · 2026-12-23 · The dog works; leg poses found; camera routes without Wi-Fi

## Round 3 results from the owner
- **Dog: success.** `dog-test --pair` worked: light, greet, forward, turn left and stop
  (`data/sessions/20261223T134941Z.jsonl`). The FENG MA protocol (ADR 0004) is now confirmed
  on hardware.
- **iPhone capture (H17):** the iOS app packs the 22-byte packet into 13 16-bit service UUIDs
  (`02 0B 0B` + packet + `00`), at PDU offset 16 and whitened for channel 39. BlueZ only shows a
  growing set of UUIDs, so I matched commands by checking that all of each candidate's chunks
  are in the set. Result: forward, release, left, greet, in the owner's order, all identical
  to our encoder. New: `dog_capture.commands_in_accumulated_uuids` plus a regression test on
  the real capture.
  - The raw capture (1.6 MB, including every neighbour's devices) went to `data/raw/`
    (git-ignored).
  - The committed copy keeps only the 11 dog rows where something changed, plus the markers.
- **Dash cam:**
  - No Wi-Fi: no hotspot appeared, and the full settings menu (4 photos) has no Wi-Fi or USB
    item.
  - USB showed nothing, but the cable was never proven to carry data.
- **Action cam:** nothing with 3 cables. The iPhone enumerated on the same port, so the port is
  fine and the cables are suspect.
- I redacted the iPhone's USB serial from the committed probe files.

## Decisions
- **Main effort goes to the dog** until the SD card arrives (the owner's suggestion, and it
  matches the evidence).
- **Camera direct-access ladder** (`docs/hardware/camera-direct-access.md`), least invasive
  first:
  1. proven cable;
  2. SD card + webcam mode;
  3. HDMI/AV capture stick if a socket exists;
  4. serial console (advanced, no video);
  5. flash read (expert);
  6. offline clips.
  - Opening a camera is deferred: risky for a beginner, and the cheap gaps aren't closed yet.
- **Leg poses:**
  - Decompiled the app's "Program" screen. Its run loop only came out with jadx
    `--show-bad-code --comments-level debug`.
  - Each leg gets code 1-6, shown as 0/30/60/90/120/300 degrees. The codes go in bytes 14-15
    (FL + 16·FR, BL + 16·BR) with action 0. Each pose is held 3 s, there is 1 s of zeros
    between poses, and the run ends with Stop.
  - Implemented in `FengmaDog` (`LegPose` → nearest code), replacing the old
    `NotImplementedError`.
- **`dog-test --plan first|tricks|legs|timing`:** each hardware test is now one command, and
  observations record the plan name.
  - The timing plan includes a "release only, no Stop" step to answer open question 3.

## State
- `just lint && just test`: 164 passed.
- Docs updated:
  - protocol doc (iPhone layout, leg poses, answers);
  - ADR 0004 confirmed;
  - MASTER_PLAN Phases 1-2;
  - dossier rows;
  - Round 4 tasks H22-H26.

## Next
- Dog characterisation from H22 (speeds into the sim and `MotionCalibration`), and whatever H24
  says about legs.
- Dashboard: real-dog mode polish, trick and leg controls.

## Blocked
- Live camera video: needs H23 (proven cable) and/or the SD card (H21).
