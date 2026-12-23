# 007 · 2026-12-23 · X3 room-camera pipeline, path planning, self-localization

Second half of the owner's software hour (from ~16:05). Goal: everything the X3 needs should
be ready and sim-tested before H27/H29, plus more demos.

## Done (all tested; 264 tests pass, lint clean)
- **X3 as the room camera, end to end in the simulator.**
  - `sim/render360.py`: a simulated 360° image of the room.
  - `ReframedSource` turns it into a normal view.
  - The floor markers then give the camera's position to within 3 cm. A reframed view's lens
    is exact, so **no checkerboard calibration** is needed.
  - New command `robodog room-calib` does this with the real camera. It saves the reframe
    settings, and `robodog web --calib` re-applies them.
  - `--reframe auto` guesses the 360° layout from one frame: equirect, dual fisheye, or the
    reportedly *stacked halves* of the X3 webcam (`guess_layout`).
- **Dashboard.**
  - **Demo show** buttons; Stop or any drive cancels the show.
  - **Look around** sliders (turn, tilt, zoom) for an uncalibrated 360° camera.
  - A real camera can run with the sim dog (`web --camera X` without `--driver fengma`) to
    just look.
  - Click-to-go now follows a **planned route** around obstacles, drawn on the map.
- **Path planning (G5)**, `nav/planner.py`:
  - A* on a 5 cm grid, with obstacles inflated by the dog's radius plus 10 cm;
  - line-of-sight smoothing leaves only a few waypoints.
  - Closed loop in the sim: around the demo box with zero bumps.
- **X3 on the dog: self-localization** (`vision/self_localize.py`).
  - The dog finds its own (x, y, heading) from printed markers on the walls. It turns the
    360° image into corner directions, then solves with a grid search plus Gauss-Newton.
  - Sim: <5 cm and <3° at three poses.
  - New print sheet: `wall-markers-id10-14-150mm.pdf`.
- **H22 tooling:** `robodog fit-timing <session>` turns the owner's typed tape-measure
  notes into `data/calib/motion.json`. The real-dog dashboard loads it.
  - A test caught a parsing bug: the "forward 1 s then RELEASE" step would have been counted
    as a distance.
- **Voice:** optional wake word (`--wake atlas`).
  - Vosk accepts any sequence of grammar phrases, so the wake word is just one more phrase.
  - Stop words never need it.
- `docs/demos.md`: every demo, simulator and real, in one table. Linked from the README.

- **`just sim-demo` upgraded:** the full furniture room, with every leg routed around
  obstacles: 4/4 waypoints, 0 bumps, 1.2 cm final error. The GIF is regenerated.
  - Getting there found two real issues. First, with placeholder speeds the first legs
    overshoot by ~50%, so the planner margin went from 5 to 10 cm. Second, the tilted
    ceiling camera lost the dog behind furniture and at the near wall, so it now looks
    straight down from the room centre. That's also the advice for H33.
- **Voice "show off" / "do your tricks"** runs the show's tricks (no walking); any command
  ends it. Checked with synthesized speech through the real model.
- **Real-room support:**
  - `web --room-file` loads furniture as JSON, in the same format the dashboard sends.
  - `web --pair`; `just web-dog` now pairs first. Without it, H30's dashboard step would
    have driven an unpaired dog.
  - `fit-timing latest`; the sim uses the measured speeds once they exist.
- **Fixed a regression I introduced:** a checkerboard-calibrated webcam had stopped opening
  at its calibrated size.
- **H33** (new, conditional on H27): print and lay out the markers, `room-calib`, then the
  first camera-guided walk on the real dog.
- **H34** (new, conditional on H27 + H29): the X3 rides on the dog, with wall markers,
  `self-locate`, then `web --walls`.
- Checked every command in Round 5 and `docs/demos.md` against the real argument parser.
  It's now a permanent test (`tests/test_docs_commands.py`).
- `robodog self-locate`: the dog's pose from one 360° frame (a file or one live X3 frame) and
  a wall-marker file (`docs/print/walls.example.json`).
- `web --walls`: with the X3 on the dog, the dashboard's pose source is the dog's own
  self-localization (`SelfLocator`, which has the tracker's interface). Click-to-go then needs
  no room camera. It's tested through the real session code with a simulated on-dog recording.
  Speed: ~0.3 s per frame on this laptop (0.15 s detection + 0.12 s solve), with the same
  accuracy at 3840, 2880 and 1920 px wide frames. That's fine for stop-and-look navigation.
- New end-to-end test: a simulated X3 recording goes through `room-calib` (auto layout), and
  the dashboard session reuses the saved view.
- The `web-sim` camera is now overhead too. The dashboard was checked visually with headless
  Chromium; the full real-time `just show-sim` ran cleanly.

## Decisions
- **Wall markers rather than floor markers for on-dog localization:**
  - From 25 cm high, floor markers are seen edge-on and are tiny.
  - Wall markers at lens height face the camera.
  - The camera is assumed upright at a known height (3 unknowns instead of 6). That's robust
    with few markers, and the dog's back stays roughly level.
- **The 360° view is fixed once calibrated:** the look-around sliders disappear, because
  tracking depends on the exact view used during `room-calib`.
- **The show reuses the navigation task slot,** so every existing cancel path (Stop, drive,
  trick, disconnect) also stops the show. No new safety code was needed.

## Next
- Owner: Round 5 (H27 first). On H27 success: real `guess_layout` check, `room-calib`, live
  tracking, then a real click-to-go demo.
- Use H22 numbers in the sim's `DogParams` too, so sim demos match the real dog's pace.
- Self-localization on live frames once the X3 rides on the dog (after H29).

## Blocked
- Cameras other than the X3: microSD card (H21).
- `insta360` Wi-Fi package: only the owner may run it (H28); the permission system blocks me.
