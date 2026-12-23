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
