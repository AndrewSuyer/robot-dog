# 0005: Use only the owner's two cameras; USB webcam mode first

Date: 2026-12-23 · Status: Accepted

## Context
The owner declined H14 (buying a USB webcam): "use these cameras that we already have, no matter
how bad they may be". The cameras so far:

- **4K action cam** (micro-USB): no Wi-Fi; never enumerated over USB with the boxed cable and
  no memory card.
- **XC201 4-lens dash cam** (Viidure manual): the documented hotspot key doesn't exist on this
  unit, no Wi-Fi menu was found, and the manual is shared with non-Wi-Fi versions.
- Both show "No card".

Ways to get live video out of such cameras, roughly in order of how often they work:

1. **USB "PC camera" mode** (standard UVC: plug-and-play on Linux, low latency). Common to
   most cheap action cams and dash cams; often hidden behind a menu choice, a data-capable
   cable, sometimes a memory card; cheap action cams drop out unless read continuously.
2. **Wi-Fi hotspot** (RTSP/HTTP/vendor protocol; dossiers §5-§7). Only if the hardware has it.
3. A proprietary USB protocol (vendor-specific interface): reverse engineering from
   descriptors and, if needed, the vendor's PC tool.
4. Offline only: record to a memory card and copy the files (no live video).
5. Display/HDMI capture or opening the camera to tap the sensor: out of scope (needs new
   hardware or risks destroying the camera).

## Decision
- Pursue route 1 for **both** cameras first, with `robodog usb-watch` (watches sysfs, keeps
  any video node busy, logs descriptors). Route 2 for the dash cam in parallel, with the
  read-only `robodog wifi-watch`. Route 3 only if a device appears with a vendor-specific
  interface. Route 4 as the fallback that always works once there's a card.
- Ask the owner for a 32 GB microSD card: it's the cameras' own missing part, not a new
  camera, and it may unlock routes 1 and 2.
- The tracking stack (ArUco, calibration, navigation) stays camera-agnostic: it consumes a
  `CameraSource`, so whichever route works plugs in unchanged. Expect wide-angle distortion and
  low frame rates; the stop-and-look navigator was designed for that.

## Consequences
- If neither camera gives live video, G7 (external ground truth) must fall back to recorded
  clips (offline calibration of the motion model), and live closed-loop navigation waits.
- If webcam mode needs the video device read constantly, the capture loop must never pause:
  `RobotSession._capture_loop` already reads continuously.

## Update 2026-12-23: the owner added an Insta360 X3
The owner brought their own Insta360 X3 (a 360° camera) into the project. It is the owner's
camera, so this decision still holds: nothing is bought. The X3 is far better documented
(USB webcam mode, a reverse-engineered Wi-Fi preview, an official SDK), so it becomes the
**primary** camera: room camera first (USB webcam, G7), on the dog later.

The action cam and dash cam stay on the plan. They wait for the microSD card; the dash cam
also has an "AV" jack (photos 2026-12-23) that may be composite video out.
See `docs/hardware/insta360-x3.md` and `docs/hardware/camera-direct-access.md`.
