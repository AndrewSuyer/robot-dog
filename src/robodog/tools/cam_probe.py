"""Read-only identification of a Wi-Fi camera (dash cam / action cam).

Given the camera's IP address (the gateway of its hotspot), this:
1. checks which TCP ports are open (ports used by the known chip families),
2. sends only **read-only** queries for each family (never format/delete/power-off), and
3. saves everything to data/cam-probes/<timestamp>-<label>.json.

Families and their tell-tale signs (see docs/hardware/4-lens-dash-cam.md §4):
- Viidure "/app/" HTTP API (port 80): GET /app/getdeviceattr returns JSON
- Jieli CTP (port 3333 control, 8080 files with dev_desc.txt)
- Generalplus GPSOCKET (8081 control, 8080 stream)
- Novatek (port 80, /?custom=1&cmd=3012 returns XML)
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

PROBE_DIR = Path("data/cam-probes")

PORTS = [21, 23, 80, 443, 554, 2223, 2229, 3333, 5000, 6666, 7070, 8080, 8081, 8192, 9999]

# Strictly read-only requests. Anything that changes state (setparamvalue, sdformat,
# deletefile, enterrecorder, ...) is deliberately absent.
VIIDURE_GETS = [
    "/app/getproductinfo",
    "/app/getdeviceattr",
    "/app/getmediainfo",
    "/app/getsdinfo",
    "/app/getbatteryinfo",
    "/app/getparamitems?param=all",
    "/app/getparamvalue?param=all",
    "/app/capability",
]
OTHER_GETS = [
    (8080, "/mnt/spiflash/res/dev_desc.txt"),  # Jieli device description
    (80, "/?custom=1&cmd=3012"),  # Novatek firmware version
    (80, "/"),
]

# The 8-byte magic every Generalplus GPSOCKET message starts with.
GPSOCKET_MAGIC = b"GPSOCKET"
# Generalplus "get device status" (group 0, command 1): a read-only request.
GPSOCKET_STATUS = GPSOCKET_MAGIC + bytes([0x01, 0x00, 0x00, 0x01])


def port_open(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def scan_ports(host: str, ports: list[int] = PORTS) -> list[int]:
    with ThreadPoolExecutor(max_workers=len(ports)) as pool:
        results = pool.map(lambda p: (p, port_open(host, p)), ports)
    return [p for p, ok in results if ok]


def http_get(url: str, timeout: float = 4.0, limit: int = 65536) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(limit)
            return {
                "status": r.status,
                "content_type": r.headers.get("Content-Type"),
                "body": _decode(body),
            }
    except urllib.error.HTTPError as e:
        return {"status": e.code, "error": str(e)}
    except Exception as e:
        return {"error": repr(e)}


def _decode(body: bytes) -> object:
    text = body.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except ValueError:
        return text


def tcp_hello(host: str, port: int, payload: bytes, timeout: float = 3.0) -> dict:
    """Send one request and return the first bytes of the reply (hex)."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.sendall(payload)
            s.settimeout(timeout)
            data = s.recv(4096)
            return {"sent": payload.hex(), "reply_hex": data.hex(), "reply_len": len(data)}
    except Exception as e:
        return {"sent": payload.hex(), "error": repr(e)}


def ctp_message(topic: str, op: str = "GET", param: dict | None = None) -> bytes:
    """Encode a Jieli CTP message.

    Layout: "CTP:" | topic len (u16 LE) | topic | json len (u32 LE) | json.
    """
    body = json.dumps({"errno": 0, "op": op, "param": param or {}}).encode()
    t = topic.encode()
    return b"CTP:" + len(t).to_bytes(2, "little") + t + len(body).to_bytes(4, "little") + body


def classify(result: dict) -> list[str]:
    """Best guesses at the chip/app family from a probe result."""
    guesses = []
    open_ports = set(result["open_ports"])
    viidure = result.get("viidure", {}).get("/app/getdeviceattr", {})
    if isinstance(viidure.get("body"), dict):
        guesses.append("viidure-app-api")
    if 3333 in open_ports:
        guesses.append("jieli-ctp")
    if {8080, 8081} <= open_ports:
        guesses.append("generalplus-gpsocket")
    nova = result.get("other", {}).get("80 /?custom=1&cmd=3012", {})
    if isinstance(nova.get("body"), str) and "<Function>" in nova["body"]:
        guesses.append("novatek")
    return guesses or ["unknown"]


def probe(host: str) -> dict:
    result: dict = {"host": host, "utc": datetime.now(UTC).isoformat()}
    result["open_ports"] = scan_ports(host)
    if 80 in result["open_ports"]:
        result["viidure"] = {path: http_get(f"http://{host}{path}") for path in VIIDURE_GETS}
    result["other"] = {
        f"{port} {path}": http_get(f"http://{host}:{port}{path}")
        for port, path in OTHER_GETS
        if port in result["open_ports"]
    }
    if 3333 in result["open_ports"]:
        # Ask for access the way the Jieli apps do; this is a session login, not a change.
        result["jieli_access"] = tcp_hello(
            host, 3333, ctp_message("APP_ACCESS", "PUT", {"type": "0", "ver": "25"})
        )
    if 8081 in result["open_ports"]:
        result["gpsocket_status"] = tcp_hello(host, 8081, GPSOCKET_STATUS)
    result["guesses"] = classify(result)
    return result


def save(result: dict, label: str) -> Path:
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = PROBE_DIR / f"{stamp}-{label}.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return path
