"""The phone app: access key, app files, QR code, certificate, voice over /ws/audio."""

import ipaddress
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from robodog.voice.listen import DEFAULT_MODEL
from robodog.web import phone
from robodog.web.server import create_app
from robodog.web.session import sim_session


def make():
    return sim_session(fps=10, size=(320, 240))


def test_everything_needs_the_key_except_the_app_shell():
    with TestClient(create_app(make, key="secret")) as c:
        assert c.get("/phone").status_code == 403
        assert "access key needed" in c.get("/").text
        for path in ("/manifest.webmanifest", "/sw.js", "/icon-192.png", "/icon-512.png"):
            assert c.get(path).status_code == 200, path  # the browser fetches these without it
        with pytest.raises(WebSocketDisconnect), c.websocket_connect("/ws") as ws:
            ws.receive_json()

        page = c.get("/phone?key=secret")  # the QR code's link: remembered in a cookie
        assert page.status_code == 200 and 'rel="manifest"' in page.text
        assert c.cookies.get(phone.COOKIE) == "secret"
        assert c.get("/frame.jpg").status_code in (200, 503)  # cookie is enough now
        with c.websocket_connect("/ws") as ws:
            assert ws.receive_json()["type"] == "world"


def test_no_key_means_open_like_before():
    with TestClient(create_app(make)) as c:
        assert c.get("/phone").status_code == 200
        assert c.get("/qr.svg").status_code == 404  # no phone link without --phone


def test_dashboard_qr_code_opens_the_phone_link():
    link = "http://192.168.1.20:8000/phone?key=abc"
    with TestClient(create_app(make, key="abc", phone_link=link)) as c:
        c.get("/?key=abc")
        svg = c.get("/qr.svg")
        assert svg.status_code == 200 and svg.text.lstrip().startswith("<")
        assert c.get("/phone-link").json() == {"url": link}


def test_key_is_kept_between_runs(tmp_path):
    k = phone.load_or_create_key(tmp_path)
    assert len(k) >= 12 and phone.load_or_create_key(tmp_path) == k
    assert (tmp_path / "key.txt").stat().st_mode & 0o077 == 0  # only the owner can read it


def test_self_signed_certificate_names_the_laptop_address(tmp_path):
    from cryptography import x509

    cert, key = phone.ensure_cert("192.168.1.20", tmp_path)
    first = cert.read_bytes()
    san = x509.load_pem_x509_certificate(first).extensions.get_extension_for_class(
        x509.SubjectAlternativeName
    )
    assert ipaddress.ip_address("192.168.1.20") in san.value.get_values_for_type(x509.IPAddress)
    leaf = x509.load_pem_x509_certificate(first)
    ca = x509.load_pem_x509_certificate((tmp_path / "ca.pem").read_bytes())
    leaf.verify_directly_issued_by(ca)  # signed by the local CA a phone can trust
    assert ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    assert phone.ensure_cert("192.168.1.20", tmp_path)[0].read_bytes() == first  # reused
    ca_before = (tmp_path / "ca.pem").read_bytes()
    phone.ensure_cert("10.0.0.7", tmp_path)  # the laptop moved networks: made again...
    assert cert.read_bytes() != first
    assert (tmp_path / "ca.pem").read_bytes() == ca_before  # ...by the same, already trusted CA
    assert key.stat().st_mode & 0o077 == 0


def test_phone_url_and_lan_ip():
    assert phone.phone_url("10.0.0.2", 8000, "k", https=True) == "https://10.0.0.2:8000/phone?key=k"
    ipaddress.ip_address(phone.lan_ip())  # a valid address, whatever the network


def test_web_cli_phone_flags():
    from robodog.cli import build_parser

    a = build_parser().parse_args(["web", "--phone", "--https"])
    assert a.phone and a.https and a.host == "127.0.0.1"  # becomes 0.0.0.0 when serving


def _pcm(text: str, tmp_path) -> bytes:
    from robodog.tools.voice_check import speak

    wav = speak(text, "en-us", 150, tmp_path)
    import wave

    with wave.open(str(wav)) as w:
        return w.readframes(w.getnframes())


@pytest.mark.skipif(
    not DEFAULT_MODEL.is_dir() or not shutil.which("espeak-ng") or not shutil.which("ffmpeg"),
    reason="needs `just voice-model`, espeak-ng and ffmpeg",
)
def test_phone_push_to_talk_drives_the_dog_and_routines_outlive_the_button(tmp_path):
    with TestClient(create_app(make)) as c:
        issued = []
        c.app.state.session.dog.add_listener(issued.append)

        def talk(text: str) -> list[dict]:
            replies = []
            with c.websocket_connect("/ws/audio") as ws:
                pcm = _pcm(text, tmp_path)
                for i in range(0, len(pcm), 3200):  # 0.1 s blocks, like the phone
                    ws.send_bytes(pcm[i : i + 3200])
                ws.send_text("end")
                while True:
                    m = ws.receive_json()
                    replies.append(m)
                    if m.get("final"):
                        return replies

        assert any(r.get("text") == "sit" for r in talk("sit"))
        deadline = time.monotonic() + 3
        while not any(getattr(x.kind, "value", "") == "sit_down" for x in issued):
            assert time.monotonic() < deadline, issued
            time.sleep(0.05)

        talk("good boy")  # a routine: wiggle, then wave
        time.sleep(1.0)  # the button is long released...
        turns = [x for x in issued if x.source == "voice" and "turn" in str(x.kind)]
        assert len(turns) >= 2  # ...and the routine kept going


@pytest.mark.parametrize("page", ["phone.html", "index.html"])
def test_page_scripts_are_valid_javascript(tmp_path, page):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not in this shell")
    from importlib import resources

    html = resources.files("robodog.web").joinpath(f"static/{page}").read_text()
    js = html.split("<script>")[1].split("</script>")[0]
    (tmp_path / "page.js").write_text(js)
    subprocess.run([node, "--check", str(tmp_path / "page.js")], check=True)


def test_voice_phrase_list_for_the_phone():
    with TestClient(create_app(make)) as c:
        groups = c.get("/voice-phrases").json()
    assert "shake buttocks" in groups["wiggle"] and "guard" in groups["patrol"]
    assert "stop" in groups["stop"]


def test_certificate_download_for_iphone_trust(tmp_path):
    phone.ensure_cert("192.168.1.20", tmp_path)
    with TestClient(create_app(make, key="k", cert=tmp_path / "ca.pem")) as c:
        r = c.get("/robodog.crt")  # no key needed: it's the public half
        assert r.status_code == 200 and b"BEGIN CERTIFICATE" in r.content
        assert b"PRIVATE" not in r.content
    with TestClient(create_app(make)) as c:
        assert c.get("/robodog.crt").status_code == 404


def test_video_can_be_shrunk_for_phones():
    import cv2
    import numpy as np

    from robodog.web.server import _shrunk

    big = cv2.imencode(".jpg", np.full((720, 1280, 3), 128, np.uint8))[1].tobytes()
    cache: dict = {}
    small = _shrunk(cache, 1, big, 640)
    img = cv2.imdecode(np.frombuffer(small, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (360, 640)  # same shape, half the width
    assert _shrunk(cache, 1, b"not used: cached", 640) is small  # once per frame and width
    assert _shrunk(cache, 2, big, 1920) == big  # never made bigger
    with TestClient(create_app(make)) as c:  # the 320 px sim stream, asked for at most 160
        with c.stream("GET", "/video.mjpg?w=100") as r:
            chunk = b""
            for part in r.iter_bytes():
                chunk += part
                if chunk.count(b"\xff\xd9"):
                    break
        jpeg = chunk[chunk.index(b"\xff\xd8") : chunk.index(b"\xff\xd9") + 2]
        assert cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR).shape[1] == 160
        c.app.state.closing.set()


def test_ping_for_the_phones_delay_readout():
    with TestClient(create_app(make)) as c, c.websocket_connect("/ws") as ws:
        ws.send_json({"type": "ping", "t": 123.5})
        while (m := ws.receive_json())["type"] != "pong":
            pass
        assert m["t"] == 123.5
        assert c.app.state.session.dog.motion.value == "stop"  # a ping moves nothing


def test_phone_commands_are_recorded_as_from_the_phone():
    with TestClient(create_app(make)) as c:
        issued = []
        c.app.state.session.dog.add_listener(issued.append)
        with c.websocket_connect("/ws?client=phone") as ws:
            ws.send_json({"type": "trick", "name": "sit_down"})
            ws.send_json({"type": "stop"})
            ws.send_json({"type": "ping", "t": 1})  # replies come in order: both handled
            while ws.receive_json()["type"] != "pong":
                pass
        with c.websocket_connect("/ws") as ws:
            ws.send_json({"type": "trick", "name": "greet"})
            ws.send_json({"type": "ping", "t": 1})
            while ws.receive_json()["type"] != "pong":
                pass
    sources = {str(x.kind): x.source for x in issued if x.source in ("phone", "web")}
    assert any(s == "phone" for k, s in sources.items() if "sit" in k)
    assert any(s == "web" for k, s in sources.items() if "greet" in k)


def test_phone_drives_ride_out_wifi_pauses_but_release_stops_at_once():
    from robodog.dog.commands import Motion
    from robodog.web.session import DRIVE_HOLD, DRIVE_HOLD_PHONE

    assert DRIVE_HOLD < DRIVE_HOLD_PHONE <= 1.0  # a lost phone still stops within a second
    with TestClient(create_app(make)) as c:
        issued = []
        c.app.state.session.dog.add_listener(issued.append)
        for path, hold in (("/ws?client=phone", DRIVE_HOLD_PHONE), ("/ws", DRIVE_HOLD)):
            with c.websocket_connect(path) as ws:
                ws.send_json({"type": "drive", "motion": "forward"})
                ws.send_json({"type": "stop"})  # letting go
                ws.send_json({"type": "ping", "t": 0})
                while ws.receive_json()["type"] != "pong":
                    pass
            moves = [x for x in issued if x.kind is Motion.FORWARD]
            assert moves[-1].hold == hold
            after = issued[issued.index(moves[-1]) + 1]
            assert after.kind is Motion.STOP  # the release stops straight away


@pytest.mark.skipif(
    not DEFAULT_MODEL.is_dir() or not shutil.which("espeak-ng") or not shutil.which("ffmpeg"),
    reason="needs `just voice-model`, espeak-ng and ffmpeg",
)
def test_phone_talk_needs_no_wake_word_even_if_the_laptop_mic_has_one(tmp_path):
    with TestClient(create_app(make)) as c:
        c.app.state.session.voice = (None, "atlas")  # as with `web --voice --wake atlas`
        issued = []
        c.app.state.session.dog.add_listener(issued.append)
        with c.websocket_connect("/ws/audio") as ws:
            ws.send_bytes(_pcm("sit", tmp_path))
            ws.send_text("end")
            while not ws.receive_json().get("final"):
                pass
        deadline = time.monotonic() + 3
        while not any(getattr(x.kind, "value", "") == "sit_down" for x in issued):
            assert time.monotonic() < deadline, issued
            time.sleep(0.05)


@pytest.mark.skipif(
    not DEFAULT_MODEL.is_dir() or not shutil.which("espeak-ng") or not shutil.which("ffmpeg"),
    reason="needs `just voice-model`, espeak-ng and ffmpeg",
)
def test_stop_button_also_ends_a_voice_routine(tmp_path):
    with TestClient(create_app(make)) as c:
        issued = []
        c.app.state.session.dog.add_listener(issued.append)
        for _ in range(2):  # twice: the second routine must be stoppable too
            with c.websocket_connect("/ws/audio") as ws:
                ws.send_bytes(_pcm("wiggle", tmp_path))
                ws.send_text("end")
                while not ws.receive_json().get("final"):
                    pass
            time.sleep(0.5)  # the wiggle is under way...
            with c.websocket_connect("/ws?client=phone") as ws:
                ws.send_json({"type": "stop"})  # ...and the STOP button is pressed
                ws.send_json({"type": "ping", "t": 0})
                while ws.receive_json()["type"] != "pong":
                    pass
                pressed = len(issued)
                time.sleep(1.5)
                later = [x for x in issued[pressed:] if x.source == "voice" and x.hold]
                assert later == [], later  # no more voice moves after STOP


def test_home_screen_app_starts_with_the_key():
    """H37: an iPhone home-screen app doesn't share Safari's cookies, so it needs the key in its
    start address; strangers asking for the manifest must not learn the key."""
    with TestClient(create_app(make, key="s3cret")) as c:
        assert "s3cret" not in c.get("/manifest.webmanifest").text
        assert "s3cret" not in c.get("/manifest.webmanifest?key=wrong").text
        page = c.get("/phone?key=s3cret").text
        assert 'href="/manifest.webmanifest?key=s3cret"' in page
        start = c.get("/manifest.webmanifest?key=s3cret").json()["start_url"]
        assert start == "/phone?key=s3cret"
        c.cookies.clear()
        assert c.get(start).status_code == 200  # works with no cookie at all
    with TestClient(create_app(make)) as c:  # no key: unchanged
        assert c.get("/manifest.webmanifest").json()["start_url"] == "/phone"
