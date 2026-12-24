"""Make the dashboard reachable from a phone on the same Wi-Fi (`robodog web --phone`).

The phone app is a web page (`/phone`) served by the laptop, which stays the hub: it holds
the Bluetooth link to the dog and the camera. See ADR 0006 for why, and for the native-app
plan. Opening the server to the Wi-Fi needs three things:

- **An access key.** Anyone on the Wi-Fi could otherwise drive the dog. The key is random,
  kept in `data/phone/key.txt` (git-ignored) so a home-screen shortcut keeps working, and
  travels in the QR code's link. The first visit stores it in a cookie.
- **HTTPS (optional, `--https`).** Phone browsers only allow the microphone (for voice) on
  secure pages. A self-signed certificate is made once in `data/phone/`; the phone warns
  about it the first time ("not private"), which is expected for a device on your own Wi-Fi.
- **The laptop's address,** shown as a link and a QR code in the terminal and on the
  dashboard.

The NixOS firewall blocks incoming connections by default; `FIREWALL_HINT` says how to open
the port until the next reboot.
"""

from __future__ import annotations

import datetime
import ipaddress
import secrets
import socket
from pathlib import Path

FOLDER = Path("data/phone")
COOKIE = "robodog_key"
FIREWALL_HINT = (
    "If the phone can't connect, the laptop's firewall is blocking it. Open the port until the "
    "next reboot with:\n    sudo iptables -I nixos-fw -p tcp --dport {port} -j nixos-fw-accept"
)


def lan_ip() -> str:
    """The laptop's address on the local network (no packet is sent: UDP connect only)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # TEST-NET-1: never routed, nothing is sent
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def load_or_create_key(folder: Path = FOLDER) -> str:
    path = folder / "key.txt"
    if path.exists():
        return path.read_text().strip()
    folder.mkdir(parents=True, exist_ok=True)
    key = secrets.token_urlsafe(9)
    path.write_text(key + "\n")
    path.chmod(0o600)
    return key


def ensure_cert(ip: str, folder: Path = FOLDER) -> tuple[Path, Path]:
    """Self-signed certificate for this laptop's address (made again if the address changed)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    cert_path, key_path = folder / "cert.pem", folder / "cert-key.pem"
    if cert_path.exists() and key_path.exists():
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        still_valid = cert.not_valid_after_utc > datetime.datetime.now(datetime.UTC)
        if ipaddress.ip_address(ip) in san.get_values_for_type(x509.IPAddress) and still_valid:
            return cert_path, key_path
    folder.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "robodog")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address(ip)),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    key_path.chmod(0o600)
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def phone_url(ip: str, port: int, key: str, https: bool) -> str:
    return f"{'https' if https else 'http'}://{ip}:{port}/phone?key={key}"


def qr_svg(text: str) -> str:
    import qrcode
    import qrcode.image.svg

    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathFillImage, box_size=8)
    return img.to_string(encoding="unicode")


def print_qr(text: str) -> None:
    import qrcode

    qr = qrcode.QRCode(border=2)
    qr.add_data(text)
    qr.print_ascii(invert=True)
