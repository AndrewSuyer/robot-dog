# Common tasks. Run `just --list` inside `nix develop`.

default:
    @just --list

# Install/refresh Python dependencies into .venv
sync:
    uv sync

# Run the test suite (simulation only, no hardware)
test *ARGS:
    uv run pytest {{ARGS}}

# Lint and format-check
lint:
    ruff check .
    ruff format --check .
    nix fmt -- --check flake.nix

# Auto-format Python and Nix
fmt:
    ruff check --fix .
    ruff format .
    nix fmt flake.nix

# Record nearby Bluetooth LE advertisements (label e.g. dog-on / dog-off)
ble-scan label="scan" seconds="20":
    uv run robodog ble-scan --label {{label}} --seconds {{seconds}}

# Show which devices appear in the ON scan but not in the OFF scan
ble-diff on off:
    uv run robodog ble-diff {{on}} {{off}}

# List USB devices and any video devices (for camera webcam-mode tests)
usb-probe:
    lsusb
    v4l2-ctl --list-devices || true

# Watch for USB devices while plugging in a camera; grabs webcam video if it appears
usb-watch label="camera":
    uv run robodog usb-watch --label {{label}}

# Log every BLE advertisement while you use the phone app; type notes + Enter as you go
ble-record label="app-session" seconds="180":
    uv run robodog ble-record --label {{label}} --seconds {{seconds}}

# Classic + LE Bluetooth discovery (finds classic-only devices that ble-scan misses)
bt-discover label="discover" seconds="25":
    uv run robodog bt-discover --label {{label}} --seconds {{seconds}}

# Join the dash cam hotspot (needs Ethernet connected), probe it read-only, then restore Wi-Fi
cam-probe ssid="XC201" password="12345678" label="dashcam":
    uv run robodog cam-probe --ssid {{ssid}} --password {{password}} --label {{label}}

# Drive the simulated dog with the keyboard (no hardware needed)
sim-teleop:
    uv run robodog teleop --driver sim

# Browser dashboard with the simulated dog and camera (http://127.0.0.1:8000)
web-sim:
    uv run robodog web --driver sim

# Browser dashboard driving the real dog (no camera)
web-dog:
    uv run robodog web --driver fengma --pair

# Camera-guided waypoint navigation in the simulator, saved as an MP4 (+ GIF for the docs)
sim-demo:
    uv run robodog sim-demo --out data/recordings/sim-nav-demo.mp4
    ffmpeg -loglevel error -y -i data/recordings/sim-nav-demo.mp4 -vf "fps=6,scale=400:-1:flags=lanczos,hqdn3d=6:6:8:8,split[a][b];[a]palettegen=max_colors=48:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" docs/media/sim-nav-demo.gif

# Drive the real dog over Bluetooth (sends the pairing code first)
teleop:
    uv run robodog teleop --driver fengma --pair

# Guided first contact with the real dog, one harmless command at a time
dog-test:
    uv run robodog dog-test --pair

# Watch for new Wi-Fi networks while switching a camera on (never joins anything)
wifi-watch label="camera":
    uv run robodog wifi-watch --label {{label}}

# Raw Bluetooth capture (asks for your password: btmon needs root). Ctrl-C to stop.
# Run `just ble-record <label>` in a second terminal at the same time so the laptop scans.
ble-sniff label="sniff":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p data/raw
    out="data/raw/$(date -u +%Y%m%dT%H%M%SZ)-{{label}}.btsnoop"
    echo "Recording raw Bluetooth to $out (Ctrl-C to stop)"
    # btmon runs as root; on exit (Ctrl-C) hand the file back to you so the tools can read it
    sudo sh -c 'trap "chown '"$(id -u):$(id -g)"' \"$1\"" EXIT; trap "exit 0" INT; "$0" -w "$1"' \
        "$(command -v btmon)" "$out"

# Broadcast the dog's harmless idle packet for 60 s (check it on the phone with nRF Connect)
ble-beacon:
    uv run robodog ble-beacon

# Download the offline speech model for voice commands (~40 MB, checksum-verified)
voice-model:
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p models/vosk && cd models/vosk
    zip=vosk-model-small-en-us-0.15.zip
    [ -f "$zip" ] || curl -fL -o "$zip" "https://alphacephei.com/vosk/models/$zip"
    echo "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498  $zip" | sha256sum -c -
    [ -d vosk-model-small-en-us-0.15 ] || unzip -q "$zip"
    echo "model ready: models/vosk/vosk-model-small-en-us-0.15"

# Voice commands: talk to the simulator / the real dog ("sit", "pee", "shut up", ...)
voice-sim: voice-model
    uv run robodog voice --driver sim

voice-dog: voice-model
    uv run robodog voice --driver fengma --pair

# Demo: a short narrated routine (lights, hello, walk, sit, dance, push-ups)
show:
    uv run robodog show --driver fengma --pair

show-sim:
    uv run robodog show --driver sim

# Insta360 X3 live in the browser, as a normal view with look-around sliders (H27)
x3-view dev="x3":
    uv run robodog web --camera {{dev}} --reframe auto --pitch 0

# Where is the room camera? Solve its pose from the floor markers (H33 step 5)
room-calib dev="/dev/video2":
    uv run robodog room-calib --camera {{dev}} --reframe auto --layout data/calib/floor-layout.json

# Real dog + calibrated room camera: tracking, floor map, click-to-go (H33 step 6)
web-room dev="/dev/video2" height="0.19":
    uv run robodog web --driver fengma --pair --camera {{dev}} --calib data/calib/room.json --marker-height {{height}} --room-file data/calib/furniture.json

# What happened in the last recorded real-dog session (summary + path picture)
report session="latest":
    uv run robodog session-report {{session}}

# Regenerate docs/voice-commands.md from the phrase table
voice-sheet:
    uv run python -c "from robodog.voice.commands import cheat_sheet; print(cheat_sheet(), end='')" > docs/voice-commands.md

# Regenerate apps/protocol-vectors.json (the phone apps' protocol tests check against it)
protocol-vectors:
    uv run python -m robodog.dog.protocols.vectors

# iPhone app: build + test its dog-protocol module on Linux against apps/protocol-vectors.json
ios-test:
    nix develop .#apps --command bash -c 'cd apps/ios && swift test && for f in RoboDog/*.swift; do swiftc -parse "$f"; done && echo "app sources parse"'

# Android app: test its dog-protocol module against apps/protocol-vectors.json, type-check the app
android-test:
    nix develop .#apps --command bash -c 'mkdir -p apps/android/build && kotlinc apps/android/app/src/main/java/robodog/fengma/Fengma.kt apps/android/app/src/test/java/robodog/fengma/VectorTest.kt -include-runtime -d apps/android/build/vector-test.jar 2>/dev/null && java -jar apps/android/build/vector-test.jar apps/protocol-vectors.json && kotlinc apps/android/app/src/main/java/robodog/fengma/Fengma.kt apps/android/app/src/main/java/robodog/fengma/DogVoice.kt apps/android/app/src/main/java/robodog/fengma/DeepLink.kt apps/android/app/src/test/java/robodog/fengma/VoiceTest.kt -include-runtime -d apps/android/build/voice-test.jar 2>/dev/null && java -jar apps/android/build/voice-test.jar && kotlinc -cp "$ANDROID_ALL_JAR" apps/android/app/src/main/java/robodog -d apps/android/build/typecheck 2>/dev/null && echo "app type-checks against Android 15"'

# Regenerate the native apps' copies of the voice commands (voice-commands.json)
voice-export:
    uv run python -m robodog.voice.export

# Let phones reach `robodog web --phone` through the laptop's firewall (until reboot; asks for your password)
# X3 wireless, with sound: relay the Insta360 app's RTMP live stream (H41). Ctrl-C to stop.
x3-rtmp:
    @echo "Insta360 app: Live > RTMP / Streaming Software, address rtmp://<this laptop's address on the X3 Wi-Fi>:1935/dog"
    @echo "Then in another terminal: uv run robodog web --camera rtsp://127.0.0.1:8554/dog --reframe auto --voice --mic rtsp://127.0.0.1:8554/dog"
    mediamtx tools/mediamtx.yml

phone-open port="8000":
    sudo env -u LD_LIBRARY_PATH iptables -C nixos-fw -p tcp --dport {{port}} -j nixos-fw-accept 2>/dev/null || sudo env -u LD_LIBRARY_PATH iptables -I nixos-fw -p tcp --dport {{port}} -j nixos-fw-accept
    @echo "Port {{port}} open for phones until the next reboot (or: just phone-close)."

# Close the firewall port again
phone-close port="8000":
    sudo env -u LD_LIBRARY_PATH iptables -D nixos-fw -p tcp --dport {{port}} -j nixos-fw-accept
    @echo "Port {{port}} closed."
