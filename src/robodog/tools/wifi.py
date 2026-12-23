"""Join a camera's Wi-Fi hotspot *without losing the internet*, via NetworkManager (nmcli).

The laptop has a single Wi-Fi card. Joining a camera hotspot normally replaces the home
network, cutting the internet (and Claude's session). This helper:

1. refuses to run unless another interface (e.g. Ethernet) is already connected;
2. creates a dedicated NetworkManager profile `robodog-<SSID>` with `never-default`, so the
   camera network never becomes the default route (traffic to the internet stays on Ethernet);
3. reports the camera's address (its DHCP "routers" option), and
4. on exit, brings the profile down and reactivates the Wi-Fi connection that was active before.
"""

from __future__ import annotations

import contextlib
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass

from robodog.tools.proc import run


class WifiError(RuntimeError):
    pass


def nmcli(*args: str, check: bool = True, timeout: float = 60) -> str:
    proc = run(["nmcli", *args], timeout=timeout)
    if check and proc.returncode != 0:
        raise WifiError(f"nmcli {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout}")
    return proc.stdout


@dataclass
class Device:
    name: str
    type: str
    state: str
    connection: str


def parse_devices(terse: str) -> list[Device]:
    """Parse `nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device`. Colons in names are escaped."""
    out = []
    for line in terse.splitlines():
        parts = [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]
        if len(parts) == 4:
            out.append(Device(*parts))
    return out


def devices() -> list[Device]:
    return parse_devices(nmcli("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"))


def parse_routers(dhcp_output: str) -> str | None:
    m = re.search(r"routers = ([0-9.]+)", dhcp_output)
    return m.group(1) if m else None


@contextlib.contextmanager
def camera_network(
    ssid: str, password: str, wait: float = 20.0, allow_offline: bool = False
) -> Iterator[str]:
    """Context manager: join `ssid` on the Wi-Fi card, yield the camera's IP, then restore.

    With only one Wi-Fi card, joining a camera cuts the internet. That is refused unless
    another interface is up, or `allow_offline=True`: meant for probe scripts the owner runs,
    which save their results to disk and always reconnect afterwards (CLAUDE.md).
    """
    devs = devices()
    wifi = next((d for d in devs if d.type == "wifi"), None)
    if wifi is None:
        raise WifiError("no Wi-Fi device found")
    other_up = [
        d
        for d in devs
        if d.type in ("ethernet", "wifi") and d.name != wifi.name and d.state == "connected"
    ]
    if not other_up and not allow_offline:
        raise WifiError(
            "refusing to join the camera hotspot: no other network interface is connected, so "
            "the internet would be lost. Plug in Ethernet (or a second Wi-Fi adapter) first."
        )
    previous = wifi.connection if wifi.state == "connected" else None
    profile = f"robodog-{ssid}"

    nmcli("connection", "delete", profile, check=False)
    nmcli(
        "connection", "add", "type", "wifi", "ifname", wifi.name, "con-name", profile,
        "ssid", ssid, "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password,
        "ipv4.method", "auto", "ipv4.never-default", "yes", "ipv6.method", "disabled",
        "connection.autoconnect", "no",
    )  # fmt: skip
    try:
        nmcli("connection", "up", profile, timeout=wait + 30)
        router = None
        deadline = time.monotonic() + wait
        while router is None and time.monotonic() < deadline:
            router = parse_routers(nmcli("-f", "DHCP4", "connection", "show", profile))
            if router is None:
                time.sleep(1)
        if router is None:
            raise WifiError(f"joined {ssid} but got no DHCP router address")
        yield router
    finally:
        nmcli("connection", "down", profile, check=False)
        nmcli("connection", "delete", profile, check=False)
        if previous:
            nmcli("connection", "up", previous, check=False, timeout=60)


# ---------------------------------------------------------------- scanning (never joins)
_SCAN_FIELDS = ("SSID", "BSSID", "CHAN", "FREQ", "SIGNAL", "SECURITY")


def split_terse(line: str) -> list[str]:
    """Split an `nmcli -t -e yes` line on unescaped colons (BSSIDs contain escaped ones)."""
    out, cur, esc = [], [], False
    for ch in line:
        if esc:
            cur.append(ch)
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def parse_scan(output: str) -> list[dict]:
    nets = []
    for line in output.splitlines():
        if not line.strip():
            continue
        parts = split_terse(line)
        if len(parts) != len(_SCAN_FIELDS):
            continue
        d = dict(zip(_SCAN_FIELDS, parts, strict=True))
        d["SIGNAL"] = int(d["SIGNAL"] or 0)
        nets.append(d)
    return nets


def scan(rescan: bool = True) -> list[dict]:
    """Visible Wi-Fi networks. Read-only: does not change any connection."""
    if rescan:
        nmcli("device", "wifi", "rescan", check=False)
        time.sleep(4)
    out = nmcli("-t", "-e", "yes", "-f", ",".join(_SCAN_FIELDS), "device", "wifi", "list")
    return parse_scan(out)


def diff_scans(before: list[dict], after: list[dict]) -> list[dict]:
    """Networks (by BSSID) present in `after` but not in `before`: a device that switched on."""
    seen = {n["BSSID"] for n in before}
    return [n for n in after if n["BSSID"] not in seen]


CAMERA_SSID_HINTS = (
    "xc201",
    "viidure",
    "dashcam",
    "dvr",
    "car",
    "cam",
    "wifi_",
    "sports",
    "action",
    "4k",
    "jl_",
    "ctp",
    "gp",
    "ecam",
    "rtsp",
)


def looks_like_camera(net: dict, strong: int = 55) -> bool:
    """A camera next to the laptop shows a strong signal; or its name gives it away."""
    ssid = net.get("SSID", "").lower()
    return net.get("SIGNAL", 0) >= strong or any(h in ssid for h in CAMERA_SSID_HINTS)
