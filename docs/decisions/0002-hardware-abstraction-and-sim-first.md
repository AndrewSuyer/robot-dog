# 0002: Driver interfaces with real and simulated backends

Date: 2026-12-22 · Status: Accepted

## Context
All three devices have unverified interfaces, the human is available only part-time, and
the owner wants everything testable in simulation before it touches hardware.

## Decision
- Define small async interfaces: `DogDriver` (stop, action, leg pose, ...) and `CameraSource`
  (timestamped frames). Each real backend (BLE dog, UVC camera, Jieli/Generalplus Wi-Fi camera)
  has a simulated twin with the same interface.
- Simulation exists at two levels: **protocol fakes** (byte-exact stand-ins for wire protocols,
  to test drivers) and a **world simulator** (dog kinematics in a room plus rendered camera
  views, to test control, planning and ML).
- Candidate wire protocols live as pure encode/decode modules
  (`robodog/dog/protocols/*`) with unit tests against published examples, separate from the
  transport (BLE) code.

## Consequences
- Work above the driver layer never waits for hardware.
- The world sim's motion model must be calibrated against measurements of the real dog
  (planned via an external camera and ArUco marker); until then its numbers are placeholders
  and labelled as such.
