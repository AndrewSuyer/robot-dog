# Master plan

Living document. Last revised 2026-12-22 (logbook entry 001). Status markers: ✅ done ·
🔄 in progress · ⏳ blocked on hardware/human · ⬜ not started.

## 1. Where we stand

Three cheap devices, all with **unverified** interfaces (see `docs/hardware/`):

| Device | Most likely interface | Confidence | First test |
|---|---|---|---|
| Atlas dog (Fengma 2444A) | BLE GATT, maybe the Rapidpower 7-byte protocol | Low/medium | BLE on/off scan from the laptop (H1) |
| Action cam ("4K Sports") | USB webcam (UVC), maybe Generalplus Wi-Fi | Medium | Plug in by USB, `lsusb` (H3) |
| Dash cam (XC201, 4 lens) | Wi-Fi hotspot, probably Jieli CTP on TCP 3333 | Medium | Join hotspot, port scan (H5) |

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

### Phase 1: Identify the real interfaces ⏳ (needs short human tasks H1-H6)
- ⬜ **Solo:** download and statically decompile the FENG MA Android APK with jadx; extract
  the BLE UUIDs and command bytes. Highest-value thing I can do with no human.
- ⏳ H1 BLE on/off scan of the dog → GATT dump → compare with Rapidpower.
- ⏳ H3/H4 action cam: USB webcam mode? Wi-Fi?
- ⏳ H5 dash cam: hotspot port scan → Jieli/Generalplus/Viidure.
- ⬜ Decompile the dash cam's app once the QR code identifies it.
- Exit: a confirmed command for "Stop" and "Forward", and one live frame from each camera.

### Phase 2: Dog control library + simulator v0 🔄 next
- ⬜ `DogDriver` protocol; `SimDog` backend (kinematic: actions → velocity profiles + noise)
- ⬜ BLE driver behind the same protocol (Rapidpower first; swap codec if the APK says otherwise)
- ⬜ Safety: deadman timer, stop-on-exit, command rate limiting
- ⬜ Keyboard teleop client (terminal first, arrow keys + action hotkeys)
- ⬜ Session recorder (commands + timestamps, JSONL)

### Phase 3: Cameras
- ⬜ `CameraSource` protocol; backends: UVC/OpenCV, ffmpeg/RTSP, Jieli CTP, file replay, sim
- ⬜ Fake camera servers (CTP, GPSOCKET) for tests, adapted from published projects
- ⬜ Lens calibration (checkerboard) for each camera: these are 170° fisheye-ish lenses
- ⬜ Latency measurement (film a millisecond clock shown on screen)

### Phase 4: Ground truth and motion model (G7)
- ⬜ ArUco marker on the dog; fixed overhead/corner camera; floor-plane homography
- ⬜ Pose tracker → (x, y, heading, t)
- ⬜ Calibrate motion primitives: cm per second of "forward", degrees per second of "turn",
  variance; feed these into the sim
- ⬜ Closed-loop `go_to(x, y)` and `turn_to(heading)` using tracker feedback

### Phase 5: Web dashboard (G4, full version)
- ⬜ FastAPI + WebSocket backend; browser UI with live video, arrow-key driving, leg poses,
  action buttons, a top-down map with the tracked pose, and a big STOP button

### Phase 6: Intelligence (G5)
- ⬜ Room mapping: obstacle detection from the fixed camera → occupancy grid
- ⬜ Classical planning first (A* + pose feedback) as a baseline that works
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
- ⬜ Voice commands; LLM "brain" calling the high-level API as tools

## 5. Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| R1 | Dog's BLE protocol is not Rapidpower and hard to decode | APK decompile; Android HCI snoop capture; fallback to wiring the remote's buttons or an ESP32 board swap |
| R2 | Joining a camera's hotspot drops the laptop's only Wi-Fi (and my internet link) | Buy a cheap USB Wi-Fi adapter (H0); meanwhile write probe scripts the human runs offline that save results to files |
| R3 | Dog has no sensors; wheels slip; open-loop motion is unrepeatable | External camera tracking (G7) |
| R4 | Cameras are fake-spec: low real resolution, high latency | Measure early; design for 640x480 at 10-15 fps |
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
