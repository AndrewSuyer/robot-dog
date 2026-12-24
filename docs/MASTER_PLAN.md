# Master plan

Living document. Last revised 2026-12-23 (logbook entry 005). Status markers: ✅ done ·
🔄 in progress · ⏳ blocked on hardware/human · ⬜ not started.

## 1. Where we stand

Three cheap devices (see `docs/hardware/`, each dossier's §0 has the test results):

| Device | Most likely interface | Confidence | First test |
|---|---|---|---|
| Atlas dog (Fengma 2444A) | **Decoded:** 2.4 GHz toy-radio packets disguised as BLE advertisements (`docs/protocols/fengma-ble.md`) | High (from app code), untested: H10 hit a laptop Bluetooth fault, now handled | H16 (retry), H17 (record the iPhone app) |
| Action cam ("4K Sports") | **No Wi-Fi.** USB "PC camera" mode, not detected yet (cable? card?) | Low | `usb-watch` with every micro-USB cable (H20), microSD (H21) |
| Dash cam (XC201, 4 lens) | USB "PC camera" mode; Wi-Fi only if this is the Wi-Fi variant (no Wi-Fi menu, no Down key) | Low | `usb-watch` (H19), `wifi-watch` + menu photos (H18) |

Development machine: Framework laptop (i7-1360P, 16 threads, 30 GB RAM, Intel Iris Xe, **no
CUDA GPU**), Intel AX210 Wi-Fi 6E + Bluetooth 5.3, NixOS. BLE scanning from Python works
without root (verified). **Only one Wi-Fi adapter**, which matters (see risk R2).

## 2. Goals

### Owner's goals (from PROJECT.md), restated as testable outcomes

- **G1 Camera streaming:** live frames from each camera into Python on the laptop, no SD card
  swapping. Done when `robodog cam view <source>` shows live video and frames reach code.
- **G2 Simulation of every device:** all software runs against simulators in CI-style tests
  before touching hardware. Done when every hardware driver has a sim twin behind the same
  interface and the test suite needs no hardware.
- **G3 Control library:** low-level (per-leg pose, single action) to high-level (forward
  N cm, turn 90°). Done when `dog.turn(90)` works in sim and on the real dog within a stated
  tolerance.
- **G4 Control client:** drive with arrow keys, trigger actions, set leg poses, see video.
- **G5 Intelligent behaviour from cameras:** navigate a room around obstacles; react to a
  person pointing or giving hand signals.
- **G10 Voice commands** (owner, added 2026-12-23): "sit", "pee", "shut up!". Done when
  spoken commands drive the real dog reliably from a few metres. Status: ✅ offline Vosk
  pipeline + sim (`robodog voice`); ⏳ real dog and real room noise (H32).

### Goals I am adding

- **G6 Safety first:** every motion path has a stop: deadman timeout, Ctrl-C/Esc stops,
  "Stop" is the first command any driver sends. Never send destructive camera commands
  (format, firmware update, power-off) from automated code.
- **G7 Ground truth by external camera:** a printed ArUco marker on the dog's back plus a
  fixed camera gives the dog's position and heading. This turns an open-loop toy (no
  sensors, slipping wheels) into a closed-loop robot, calibrates the motion model, and
  produces labelled data for learning. I expect this to be the single most important piece
  of infrastructure for G3 and G5.
- **G8 Everything is recorded:** sessions log commands, frames and poses with timestamps to a
  standard format, so any run can be replayed into the simulator or used as training data.
- **G9 Reproducible and teachable:** `nix develop && uv sync && just test` works on any
  machine; each subsystem has a short explainer written for someone learning robotics.

## 3. Architecture (target)

```
            ┌──────────── apps ────────────┐
            │ CLI · web dashboard · agents │
            └──────────────┬───────────────┘
   high level  ─  behaviours / planners / ML policies (G5)
                           │
   mid level   ─  motion primitives: forward(cm), turn(deg), go_to(x,y)  ← uses pose feedback
                           │
   low level   ─  DogDriver interface: action(), leg_pose(), stop()      CameraSource interface
                     │            │             │                         │       │       │
                 BLE driver   sim driver   (ESP32 driver)              UVC   RTSP/CTP   sim render
                     │            │                                      │       │
                  real dog    world sim  ◄────── same world ──────────► sim cameras
```

Principles:

1. **Interfaces before hardware.** `DogDriver` and `CameraSource` are small async Python
   protocols. Real and simulated backends implement them identically, so every layer above is
   tested against the sim (G2).
2. **Two kinds of simulation.** (a) *Protocol fakes*: byte-level stand-ins for the dog's BLE
   link and the cameras' network protocols, to test drivers. (b) *World sim*: the dog moving
   in a room with obstacles, rendering what each camera would see, to test planning and ML.
   The world sim's motion model is fitted to real measurements (G7) rather than guessed.
3. **Commands are data.** Every command is a timestamped record; this gives logging (G8),
   replay, and a clean seam for the ML policy to plug into later.
4. **Python first.** One language for drivers, sim, ML and the web backend (ADR 0001).
   Firmware (ESP32) only if the BLE route fails or we want joint-level control.

## 4. Phases and priority order

Priority rule: **unblock hardware unknowns early, because they need the human and decide
everything downstream; build against the simulator in parallel so I'm never idle.**

### Phase 0: Foundations ✅ (this session)
- ✅ Nix dev shell with all tools; uv Python project; tests; lint; justfile
- ✅ Repo layout, CLAUDE.md, master plan, logbook, ADRs, hardware questions for the human
- ✅ BLE scan/diff/inspect tool; Rapidpower packet codec with tests

### Phase 1: Identify the real interfaces ✅ dog / 🔄 cameras
- ✅ Decompiled the FENG MA APK: full protocol, encoder verified byte-for-byte (ADR 0004)
- ✅ H1 BLE scan: the dog is silent (explained by the decompile)
- ✅ H3/H4 action cam: no Wi-Fi; no USB enumeration yet → H12 (data cable, microSD card)
- ✅ Dash cam QR code → Viidure app; long-press DOWN for the hotspot
- ✅ H10/H16 first contact: the dog obeys the laptop; H17 iPhone capture matches the encoder
- ✅ H11/H18 dash cam: no Wi-Fi at all (menu photos). USB: nothing yet (H19) → H23 proven cable
- ⏳ SD card (H21), then webcam mode on both cameras; options: `docs/hardware/camera-direct-access.md`
- ⬜ If the Viidure API doesn't match, decompile the Viidure APK
- Exit: a confirmed command for "Stop" and "Forward", and one live frame from each camera.

### Phase 2: Dog control library + simulator v0 ✅ (confirmed on the real dog 2026-12-23)
- ✅ `DogDriver` base; `SimDog` (noisy unicycle model, room with obstacles, collisions)
- ✅ `FengmaDog`: real dog via BlueZ broadcast advertising (works; fallbacks + diagnosis)
- ✅ Leg poses from the app's Program screen (`LegPose`); ⏳ does the dog obey? (H24)
- ✅ Guided test plans `dog-test --plan first|tricks|legs|timing|program`
- ✅ All 15 tricks confirmed (H25); leg poses: no effect on the Atlas (H24)
- ✅ On-dog programming (record a sequence, dog replays it) decoded; ⏳ H31
- ✅ Demo `robodog show`; voice control `robodog voice` (G10)
- ✅ Safety: Stop on connect/close/exception, deadman timer, latched teleop with heartbeat
- ✅ Keyboard teleop (`just sim-teleop`, `just teleop`), guided first test (`just dog-test`)
- ✅ Session recorder (JSONL), `Clock` abstraction for instant deterministic sim tests
- ⏳ Calibrate the sim from real measurements: tape-measure speeds (H22) now, camera later.
  ✅ `fit-timing` turns H22 notes into `data/calib/motion.json` (used by the dashboard)

### Phase 3: Cameras 🔄
- ✅ `CameraSource` protocol; backends: UVC/OpenCV (also files/RTSP), sim. ⬜ Jieli CTP / Viidure (after H11)
- ✅ `CameraModel` (pinhole + distortion, floor-plane back-projection); sim overhead renderer
- ⬜ Fake camera servers (CTP, GPSOCKET) for tests, adapted from published projects
- 🔄 Lens calibration: code + printable checkerboard done (sim-tested); ⏳ real camera
- ✅ Insta360 X3 (owner's, 2026-12-23): dossier, `panorama.py` 360° → pinhole views,
  `x3-probe` (Wi-Fi preview); ⏳ H27 (USB webcam mode), H28 (Wi-Fi). Now the primary camera.
- ✅ 360° room camera pipeline: `ReframedSource`, `room-calib` (floor markers → camera
  pose, no checkerboard for 360°), sim 360° renderer; dashboard look-around sliders
- ✅ `usb-watch` (USB webcam-mode discovery, keeps cheap cams streaming), `wifi-watch`
  (read-only hotspot detection). Strategy: ADR 0005 (owner's cameras only, USB first)
- ⬜ Latency measurement (film a millisecond clock shown on screen)

### Phase 4: Ground truth and motion model (G7): ✅ software, ⏳ hardware
- ✅ ArUco marker on the dog; floor markers → camera pose (`solvePnP`); printable sheets (H13)
- ✅ Pose tracker → (x, y, heading, t); sim: ~1-2 mm, <1° with a 720p ceiling camera
- ✅ Motion calibration routine (least-squares speed + offset per motion); ⏳ run on real dog
- ✅ Closed-loop `go_to(x, y)` / `turn_to(heading)` (stop-and-look, online speed adaptation)
- ⏳ Needs: dog control (H16), a live camera from the owner's two (H18-H21), printed sheets (H13)

### Phase 5: Web dashboard (G4, full version) 🔄
- ✅ FastAPI + WebSocket backend; browser UI with live MJPEG video, hold-to-drive arrows
  (deadman-backed), trick buttons, top-down map (click = go to), big STOP; stop on disconnect
- ✅ Demo show buttons (Stop cancels), 360° look-around, planned route drawn on the map;
  `--room-file` (furniture JSON), `--pair`, `--walls` (X3-on-dog pose source)
- ✅ Bird's-eye floor map from the calibrated camera; draw furniture (Shift+drag) and save it;
  real-dog sessions recorded (commands + poses); `session-report`
- ⬜ Calibration wizard, multiple cameras
- ✅ Phone app, web (ADR 0006): `web --phone [--https]`: touch UI, video, hold-to-talk voice
  through the laptop's recogniser, access key + QR, installable; ⏳ real phone (H36, H37)
- 🔄 Native phone apps that drive the dog directly over Bluetooth: iPhone (`apps/ios`) and
  Android (`apps/android`); protocol ports byte-exact vs Python ✅; voice with the phone's
  recogniser, same rules as Python (301 shared cases) ✅; "Open in the app" link ✅;
  ⏳ Mac build (H38), Android phone (H39)

### Phase 6: Intelligence (G5)
- 🔄 Room mapping: furniture drawn by hand on the bird's-eye map ✅; automatic obstacle
  detection from the fixed camera ⬜
- ✅ Classical planning first: A* on an inflated grid + smoothing (`nav/planner.py`), followed
  leg by leg with pose feedback; sim: around the demo box with zero bumps
- ✅ Self-localization with the X3 on the dog from wall markers (`self_localize.py`; sim
  <5 cm, <3°); `self-locate` and `web --walls` (dashboard navigates from the dog's own view);
  ⏳ X3 on the dog (H29, then a live link)
- ⬜ Learned components where they beat the baseline: obstacle segmentation from the dog's own
  camera, policies trained in the world sim then fine-tuned on recorded real data
- ⬜ Gesture interface: MediaPipe-style hand/body pose → "come here", "go there" (pointing
  ray intersected with the floor plane), "sit", "stop"
- CPU only: favour small models (MobileNet/YOLO-nano class, ONNX Runtime/OpenVINO on the
  Iris Xe) and short training runs; rent a GPU only if a specific experiment needs it

### Phase 7: Stretch
- ⬜ On-dog camera (action cam over Wi-Fi if it has it, or a cheap ESP32-S3 camera board)
- ⬜ ESP32 control-board replacement for true joint-level control and telemetry, only if
  BLE control is too limited
- ✅ Voice commands: 137 phrases + routines; robot-voice sweep 801/822 over 6 voices, 0 unsafe;
  everyday chatter never moves the dog (`voice-check --chatter`)
  (`voice-check`); ⏳ real voices (H32, H37)
- ⬜ LLM "brain" calling the high-level API as tools

## 5. Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| R1 | ~~Dog's protocol unknown~~ Decoded. Remaining risk: the laptop radio isn't reliable enough | ESP32 transmitter (ADR 0004, option 2) |
| R1b | Laptop Bluetooth refuses to advertise (seen after suspend/resume) | Fallback profiles + automatic adapter reset + diagnosis (`bluez_adv.py`) |
| R2 | Joining a camera's hotspot drops the laptop's only Wi-Fi (and my internet link) | Mitigated: Ethernet + `robodog.tools.wifi` refuses to join without another uplink and uses a never-default profile |
| R3 | Dog has no sensors; wheels slip; open-loop motion is unrepeatable | External camera tracking (G7) |
| R4 | Cameras are fake-spec: low real resolution, high latency | Measure early; design for 640x480 at 10-15 fps |
| R4b | Neither owner camera offers live video (no Wi-Fi, USB not found); no new cameras allowed | ADR 0005: USB webcam mode with data cable + card, vendor-protocol RE, offline clips as last resort |
| R5 | Payload too low to carry a camera | Weigh (H7); use fixed cameras only; ESP32-S3 cam (~10 g) as fallback |
| R6 | Auto power-off interrupts long runs | Measure timeout; periodic harmless keep-alive command |
| R7 | No GPU for ML | Small models; most "intelligence" is classical vision + planning on an overhead view |
| R8 | Vendor apps exfiltrate data (precedent in sibling apps) | Static analysis only; never install vendor APKs on the laptop; prefer our own clients |

## 6. Working cadence

- Each work session: read the latest logbook entry and this plan, pick the top unblocked
  item, work, log, commit.
- Hardware-dependent work is batched into clear, numbered tasks in
  `docs/hardware-questions.md`, so the human can do several at once.
- This plan is updated at the end of each session (status markers + revision line).
