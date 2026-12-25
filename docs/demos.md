# Demos: things to run and watch

Every demo works in the **simulator** (no hardware) and, where it says so, on the **real dog**.
Run the commands in a terminal in the project folder (direnv loads the environment, or run
`nix develop` first). For the real dog, switch it on **just before** running the command: the
command first sends the pairing code for 3 seconds, like the phone app's "connect" button.

| Demo | Simulator | Real dog | What you'll see |
|---|---|---|---|
| Narrated show | `just show-sim` | `just show` | Lights, hello, a short walk, sit, dance, push-ups, bow, each step printed as it runs (~70 s) |
| Voice control | `just voice-sim` | `just voice-dog` | Say "sit", "pee", "come here", "turn left", "shut up", or "show off" (the show's tricks; "stop" ends it); the terminal shows what it heard |
| Phone app | `uv run robodog web --phone` | `uv run robodog web --driver fengma --pair --phone` | Scan the QR code with your phone (same Wi-Fi; first `just phone-open` for the firewall). Add `--https` for hold-to-talk voice |
| Voice check | `uv run robodog voice-check` | (no dog) | Speaks every voice phrase with a robot voice and counts how many are understood. `--more`: 4 harder voices; `--chatter`: everyday talk that must never move the dog |
| Dashboard + voice | `uv run robodog web --voice` | `uv run robodog web --driver fengma --pair --voice` | The dashboard, and you can also talk to the dog; a spoken command cancels a click-to-go |
| Keyboard driving | `just sim-teleop` | `just teleop` | Arrows walk/turn (keep going until Space), letters do tricks (shown on screen) |
| Browser dashboard | `just web-sim` | `just web-dog` | Hold-to-drive arrows, trick buttons, **Demo show** buttons, map (click = go there, Shift+drag = draw furniture); open http://127.0.0.1:8000 |
| Camera-guided navigation | `just sim-demo` | `web --calib` click-to-go, after H27 + H33 | The sim dog visits 4 waypoints around the furniture (A* routes, dashed), steered only by what the overhead camera sees; saved as a video |
| Guided hardware tests | | `uv run robodog dog-test --plan first\|tricks\|timing\|program\|smooth --pair` | One command at a time; you type what the dog did |
| X3 view (USB) | `just x3-view` | add `--driver fengma --pair --camera-on-dog` | The X3 as a webcam (`--camera x3` finds it), with turn/tilt/zoom sliders. `uv run robodog voice --device x3` listens through the X3's microphone |
| X3 wireless, with sound | `just x3-rtmp`, then `web --camera rtsp://127.0.0.1:8554/dog` | same, with `--driver fengma --pair` | The Insta360 app's live stream relayed to the dashboard; `--voice --mic rtsp://127.0.0.1:8554/dog` hears you through the camera (H43) |

## How each one works (for the curious)

- **Every real-dog command** travels as a disguised Bluetooth advertisement that the dog's
  2.4 GHz toy radio understands (`docs/protocols/fengma-ble.md`). There's no reply. The laptop
  can't know whether the dog heard, which is why the plans ask *you*.
- **Safety:** each program sends Stop first, when it ends, and on Ctrl-C. Walking always has a
  timer (the "deadman"): if the program stops renewing a walk command, the dog is told to stop.
- **Voice** runs fully offline. A small speech model (Vosk, 40 MB) only listens for the
  ~40 phrases in `src/robodog/voice/commands.py`, which makes it fast and robust. "Stop",
  "shut up" and "no" act before you've even finished the word.
- **The show** is a list of steps in `src/robodog/demo/show.py`. Edit it to make your own
  routine: each step is a trick or a walk with a duration.
- **Navigation** needs to *see* the dog. That's the job of the room camera (the Insta360 X3,
  once H27 works) plus the printed markers (H13). `robodog room-calib` then works out where the
  camera is, and the dashboard can send the dog to any spot you click.
  If the dog gets stuck on something nobody drew, it adds a yellow box to the map and goes
  around it.
- **Smooth walking** depends on how often the laptop repeats the packet: every 20 ms now. On
  connect the terminal prints the rate it got; a WARNING means Bluetooth fell back to its
  slow default (about once a second), and walking will pulse (`dog/transports/bluez_adv.py`).
- **After a real run**, `just report` summarizes the last recorded session: commands by kind
  and source, your notes, and a picture of the path the camera tracked.
