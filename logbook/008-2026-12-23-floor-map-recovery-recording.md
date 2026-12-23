# 008 · 2026-12-23 · Floor map, drawn furniture, lost-dog recovery, recordings

The owner asked for 30 more minutes (from 17:10), then the same hardware tests plus more.

## Done (all tested; 306 tests pass, lint clean)
- **Bird's-eye floor map** (`vision/birdseye.py`).
  - A calibrated camera's frame is redrawn from above through the floor homography, and
    the dashboard map uses it as its background. Floor behind the camera is masked out,
    because the homography would otherwise mirror it.
  - Tested by a round trip through a tilted camera, then checked visually in the
    simulator.
- **Draw furniture on the map:** Shift+drag adds a box, and the planner rebuilds at once.
  Clear and Save buttons; `--room-file` names the file, which is created on first save.
  - Checked in a real browser: headless Chromium, driven over the DevTools protocol, did a
    shift+drag. The box appeared, with its notice.
  - In the simulator, a drawn box also becomes real furniture, because the sim shares the
    world object. That's consistent.
- **Lost-dog recovery in the navigator.** If the camera loses the marker right after a
  move, the navigator undoes that move once and looks again. Each loss halves the next
  step; three losses in a row still give up.
  - The first version retried the same step and got lost again. The sim test caught it,
    hence the halving.
- **The map shows the calibrated camera's position,** a quick sanity check after
  `room-calib`.
- **Real-dog dashboard sessions are recorded:** commands, plus tracked poses at 2 per
  second (`--no-record` turns it off).
- **`robodog session-report <file|latest>`:** a summary plus a path picture. On the owner's
  teleop recording it shows the old pulsing: 383 forwards and 154 stops in 321 s.
- **`dog-test --plan speed` + H35:** do the Program screen's byte-16 values (speed 22,
  rotate 64/128) work in normal driving? A slower walk might suit hardwood.
- **Learning furniture by bumping** (`nav/planner.follow_route`). If the dog makes no
  progress, a 16 cm box goes on the map in front of its nose, then it replans and continues
  (at most 3 bumps). The dashboard uses this; learned boxes show on the map and can be saved.
  Sim test: a hidden box the map doesn't know is learned and walked around.
- **`room-calib --auto-aim`** for a camera on a shelf rather than overhead. It looks in 32
  directions, aims at the markers' middle and sizes the field of view to fit them all.
  - Sim: on a corner bookshelf at 1.6 m it found 3-4 markers and the camera position to
    within 5 cm. From a 1 m shelf, the marker 3 m away is too oblique to read at any aim.
    That's a physical limit, now written into H33's advice.
- `just x3-view`, `just room-calib`, `just web-room`: short forms of H27/H33's long
  commands. The `robodog` lines in the justfile are now parse-tested as well.
- **`web --voice [--wake]`:** voice commands while the dashboard runs. A spoken command
  first cancels a click-to-go or the show (a new `before_action` hook in `run_voice`). Heard
  text appears as the page's notice, and a microphone failure shows there too instead of
  killing the task silently. A smoke run with the real microphone started cleanly.
- Learned (bumped) boxes are yellow on the map and tagged `"learned"` in the saved room file.
  The file still loads, because `World.from_dict` ignores extra keys.
- H32 step 7 tries voice together with the dashboard. H33 step 8 puts an undrawn shoe box in
  the dog's way to see bump learning.
- H33 now has the owner draw furniture on the map instead of measuring it. New tasks H34
  and H35 are in Round 5.

## Tried and dropped
- **Calibration without a tape measure, from one floor marker:** in the sim, one 15 cm
  marker leaves the camera position off by 1-11 cm (2-4 cm with a 25 cm marker), versus
  3 cm with four measured markers. That's not good enough to replace measuring. Kept the
  four-marker method.

## Next
- The owner's Round 5 results.
- If H35 finds a slow speed, add it to teleop and the dashboard.

## Blocked
- Unchanged: the microSD card (H21) and the owner-run Wi-Fi package (H28).
