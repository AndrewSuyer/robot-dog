# 003: Camera geometry, marker tracking and closed-loop navigation (all in the simulator)

**Date:** 2026-12-22 · **Phase:** 3 and 4 · **Hardware needed:** none (no SD card yet)

## What was done
- **Camera model** (`camera/model.py`): a pinhole camera with lens distortion. It projects room
  points to pixels and back-projects pixels onto a horizontal plane at any height. This is the
  maths that turns "the marker is at pixel (612, 330)" into "the dog is at x=1.2 m, y=0.8 m".
- **Frame sources** (`camera/source.py`): one `CameraSource` interface, with backends for
  OpenCV (USB webcam, video file, RTSP) and the sim.
- **Sim overhead renderer** (`sim/render.py`): draws the simulated room as a fixed camera
  would see it. The dog carries a perspective-correct ArUco marker on its back, so the real
  tracking code can be tested against it.
- **ArUco tracker** (`vision/aruco_tracker.py`): marker corners → plane at the marker's
  height → dog position and heading.
- **Calibration** (`vision/calibration.py`): lens intrinsics come from checkerboard photos, and
  the camera's position in the room comes from 4 floor markers at taped-out positions
  (`solvePnP`). The result saves to and loads from JSON.
- **Printable sheets**:
  - `robodog print-sheets` writes exact-scale PDFs with 10 cm scale bars to `docs/print/`.
  - Tests check that the printed markers decode and are the stated size.
- **Navigation** (`nav/`):
  - `Navigator.go_to(x, y)` and `turn_to(heading)` use "stop and look": move a short step, stop,
    measure, correct.
  - It adapts its speed calibration online and raises errors on blocked paths and lost tracking.
  - `calibrate_motion` drives a stay-in-place pattern and fits speed + offset per motion.
- **Tests**: 146 pass. They include `go_to` through the full rendered camera pipeline, with the
  sim dog's true speeds set 60% off the controller's assumptions.

## Decisions and why
- **Stop-and-look navigation**, not continuous steering. The dog has four discrete motions and
  no curves, the cheap cameras have latency, and the dog wobbles while walking. Measuring while
  it stands still sidesteps all three. It's a baseline to beat later.
- **Marker size 12 cm (dog) and 15 cm (floor)**, chosen from a sim sweep (60 random poses,
  noise + blur):

  | Camera | 10 cm marker detected | 14 cm marker detected |
  |---|---|---|
  | Corner, 640×480 | 3/60 | 26/60 |
  | Corner, 1280×720 | 43/60 | 57/60 |
  | Ceiling, 1280×720 | 60/60 | 60/60 |

  When the marker is found, the error is ~1-2 mm and under 2°. Resolution and viewing angle
  matter more than anything else.
- **Recommend a USB webcam (H14)** as the room camera instead of fighting the dash cam. The
  tracking job needs a known, fixed, plug-and-play camera. The vendor cameras stay in the plan
  for on-dog video (Phase 7).
- **Checkerboard 20 mm squares** (not 25). A 10×7 board at 25 mm doesn't fit a Letter page with
  margins.

## Bugs worth remembering
- `cv2.copyMakeBorder(img, ..., cv2.BORDER_CONSTANT, 255)` passes 255 as the *dst* argument,
  not the border value. The padding came out black, and no marker was ever detected. Use
  `value=255`.
- A floor marker cut off by the image edge isn't detected. Real setups must keep all floor
  markers fully in view (the H-task will say so).

## Next
- Short demo video of a sim navigation run, so the owner can *see* it working.
- Phase 5: web dashboard (FastAPI + WebSocket), since opencv-headless has no GUI windows.
- Viidure/Jieli camera backends once H11 says which protocol the dash cam speaks.

## Blocked / waiting on the owner
- H10 (dog first contact): the single most important test.
- H13 (print sheets), H14 (buy webcam), H11 (dash cam probe), H12 (microSD).
