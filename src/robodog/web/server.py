"""FastAPI app: the dashboard page, an MJPEG video stream and a WebSocket for control + state.

Protocol on `/ws` (JSON):
- browser → server: `{"type": "drive", "motion": "forward"}` (repeat every ~0.15 s while held;
  stopping the repeats stops the dog via the deadman), `{"type": "stop"}`,
  `{"type": "trick", "name": "dance"}`, `{"type": "goto", "x": 1.2, "y": 0.8}`
- server → browser: `{"type": "world", ...}` once, then `{"type": "state", ...}` at 10 Hz.
- `{"type": "ping", "t": ...}` → `{"type": "pong", "t": ...}`: the phone's delay readout.
- `/ws?client=phone` marks the phone page, so recordings say who drove (source "phone").

Other routes: `/video.mjpg` (`?w=` = at most this wide, for phones), `/phone` + manifest,
service worker and icons (the phone app), `/voice-phrases` (its "What can I say?" list),
`/qr.svg` and `/phone-link` (the dashboard's QR panel), `/robodog.crt` (the local CA a phone
can trust, with `--https`).

`/ws/audio` (phone voice): binary frames of 16 kHz mono 16-bit PCM while the talk button is
held, then the text "end". The laptop's offline recogniser turns it into the same commands as
`robodog voice` (robodog.voice.run), including stop-on-partial-result.

Safety: when the last browser disconnects, the dog is told to Stop. The server binds to
127.0.0.1 by default, so only this laptop can drive the dog. With `--phone` it listens on the
Wi-Fi too, and every page, stream and socket then needs the access key (robodog.web.phone).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from importlib import resources
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse

from robodog.dog.commands import Motion, Trick
from robodog.web.phone import COOKIE, qr_svg
from robodog.web.session import RobotSession

log = logging.getLogger(__name__)
STATE_PERIOD = 0.1


# No secrets here: the browser fetches these without the key. (The certificate is public.)
OPEN_PATHS = {"/manifest.webmanifest", "/sw.js", "/icon-192.png", "/icon-512.png", "/robodog.crt"}
DENIED = """<!doctype html><meta name=viewport content="width=device-width">
<body style="font:18px system-ui;padding:2em;background:#111;color:#eee">
<h2>robodog: access key needed</h2><p>Scan the QR code on the laptop again
(it's printed in the terminal and shown on the laptop's dashboard).</p>"""


def _static(name: str) -> bytes:
    return resources.files("robodog.web").joinpath(f"static/{name}").read_bytes()


def _shrunk(cache: dict[int, tuple[int, bytes]], seq: int, jpeg: bytes, width: int) -> bytes:
    """`jpeg` at most `width` pixels wide, re-encoded once per (frame, width)."""
    hit = cache.get(width)
    if hit is not None and hit[0] == seq:
        return hit[1]
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    out = jpeg
    if img is not None and img.shape[1] > width:
        h = round(img.shape[0] * width / img.shape[1])
        small = cv2.resize(img, (width, h), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
        if ok:
            out = buf.tobytes()
    cache[width] = (seq, out)
    return out


def create_app(
    make_session: Callable[[], RobotSession],
    key: str | None = None,
    phone_link: str | None = None,
    cert: Path | None = None,
) -> FastAPI:
    """`key`: require this access key (query `?key=` once, then a cookie) everywhere.
    `cert`: the HTTPS certificate (public part), offered at /robodog.crt so an iPhone can
    install and trust it (iOS may refuse secure WebSockets to an untrusted certificate).
    `phone_link`: the URL the QR code on the dashboard should open."""
    clients: set[WebSocket] = set()

    def allowed(query_key: str | None, cookie_key: str | None) -> bool:
        return key is None or key in (query_key, cookie_key)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        session = make_session()
        await session.start()
        app.state.session = session
        try:
            yield
        finally:
            await session.close()

    app = FastAPI(title="robodog", lifespan=lifespan)
    app.state.closing = asyncio.Event()  # set on Ctrl-C: streams end, sockets close
    app.state.shrunk = {}  # width -> (frame number, smaller JPEG), for /video.mjpg?w=

    @app.middleware("http")
    async def check_key(request: Request, call_next):
        if request.url.path in OPEN_PATHS:
            return await call_next(request)
        query_key = request.query_params.get("key")
        if not allowed(query_key, request.cookies.get(COOKIE)):
            return HTMLResponse(DENIED, status_code=403)
        response = await call_next(request)
        if key is not None and query_key == key:  # remember it: home-screen app, video, ws
            response.set_cookie(COOKIE, key, max_age=10 * 365 * 86400, samesite="strict")
        return response

    @app.get("/phone", response_class=HTMLResponse)
    async def phone_page() -> str:
        page = _static("phone.html").decode()
        if key is not None:  # see manifest(): the home-screen app must start with the key
            page = page.replace(
                'href="/manifest.webmanifest"', f'href="/manifest.webmanifest?key={quote(key)}"'
            )
        return page

    @app.get("/manifest.webmanifest")
    async def manifest(request: Request) -> Response:
        # Owner's H37 (2026-12-24): "saving the page as an app does not appear to work". An
        # iPhone home-screen app has its own cookie storage, so it opened plain /phone without
        # the key and got "access denied". The phone page (served only to someone holding the
        # key) links here with ?key=, and the app then starts on /phone?key=... Without the
        # right key the manifest stays generic, so it never reveals the key.
        data = json.loads(_static("manifest.webmanifest"))
        if key is not None and request.query_params.get("key") == key:
            data["start_url"] = f"/phone?key={quote(key)}"
        return Response(json.dumps(data, indent=2), media_type="application/manifest+json")

    @app.get("/sw.js")
    async def service_worker() -> Response:
        return Response(_static("sw.js"), media_type="text/javascript")

    @app.get("/icon-{size}.png")
    async def icon(size: int) -> Response:
        if size not in (192, 512):
            return Response(status_code=404)
        return Response(_static(f"icon-{size}.png"), media_type="image/png")

    @app.get("/robodog.crt")
    async def certificate() -> Response:
        if cert is None:
            return Response(status_code=404)
        return Response(cert.read_bytes(), media_type="application/x-x509-ca-cert")

    @app.get("/qr.svg")
    async def qr() -> Response:
        if phone_link is None:
            return Response(status_code=404)
        return Response(qr_svg(phone_link), media_type="image/svg+xml")

    @app.get("/voice-phrases")
    async def voice_phrases() -> JSONResponse:
        """What the dog understands, grouped by what it does (for the phone's help list)."""
        from robodog.voice.commands import PHRASES

        groups: dict[str, list[str]] = {}
        for phrase, action in PHRASES.items():
            groups.setdefault(action.label, []).append(phrase)
        return JSONResponse(groups)

    @app.get("/phone-link")
    async def phone_link_json() -> JSONResponse:
        return JSONResponse({"url": phone_link})

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return resources.files("robodog.web").joinpath("static/index.html").read_text()

    @app.get("/frame.jpg")
    async def frame() -> Response:
        jpeg = app.state.session.jpeg
        if not jpeg:
            return Response(status_code=503)
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/floor.jpg")
    async def floor() -> Response:
        jpeg = await asyncio.to_thread(app.state.session.floor_jpeg)
        if not jpeg:
            return Response(status_code=503)
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/video.mjpg")
    async def video(w: int | None = None) -> StreamingResponse:
        """MJPEG. `w`: at most this many pixels wide (the phone asks for its screen width:
        less to send over Wi-Fi, so less delay). Each frame is shrunk once per width."""
        session: RobotSession = app.state.session
        # steps of 160 px, so a few sizes serve every phone
        width = None if w is None else max(160, min(-(-w // 160) * 160, 3840))

        async def frames() -> AsyncIterator[bytes]:
            last = -1
            while not app.state.closing.is_set():
                if session.frame_seq != last and session.jpeg:
                    last = session.frame_seq
                    jpeg = session.jpeg
                    if width is not None:
                        jpeg = await asyncio.to_thread(_shrunk, app.state.shrunk, last, jpeg, width)
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n")
                await asyncio.sleep(0.03)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    async def handle(session: RobotSession, msg: dict, source: str = "web") -> None:
        kind = msg.get("type")
        if kind == "drive":
            await session.drive(Motion(msg["motion"]), source)
        elif kind == "stop":
            await session.stop(source)
        elif kind == "view":
            session.set_view(msg["yaw"], msg["pitch"], msg["fov"])
        elif kind == "show":
            await session.start_show(walk=bool(msg.get("walk", True)))
        elif kind == "trick":
            await session.trick(Trick(msg["name"]), source)
        elif kind == "add_box":
            session.add_box(*(float(msg[k]) for k in ("x0", "y0", "x1", "y1")))
        elif kind == "clear_obstacles":
            session.clear_obstacles()
        elif kind == "save_room":
            await asyncio.to_thread(session.save_room)
        elif kind == "goto":
            await session.go_to(float(msg["x"]), float(msg["y"]))
        else:
            raise ValueError(f"unknown message type {kind!r}")

    @app.websocket("/ws/audio")
    async def ws_audio(websocket: WebSocket) -> None:
        """Push-to-talk from the phone: PCM in, dog commands out (robodog.voice.run)."""
        if not allowed(websocket.query_params.get("key"), websocket.cookies.get(COOKIE)):
            await websocket.close(code=4403)
            return
        session: RobotSession = app.state.session
        await websocket.accept()
        try:
            await session.hear_audio(websocket)
        except FileNotFoundError as e:  # no speech model yet
            await websocket.send_json({"type": "error", "message": str(e)})
        except (WebSocketDisconnect, RuntimeError):
            pass

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        if not allowed(websocket.query_params.get("key"), websocket.cookies.get(COOKIE)):
            await websocket.close(code=4403)
            return
        session: RobotSession = app.state.session
        source = "phone" if websocket.query_params.get("client") == "phone" else "web"
        await websocket.accept()
        clients.add(websocket)
        tricks = [t.value for t in Trick]
        await websocket.send_json({"type": "world", **session.world_json(), "tricks": tricks})

        async def pump_state() -> None:
            while True:
                await websocket.send_json(session.state_json())
                await asyncio.sleep(STATE_PERIOD)

        async def close_on_shutdown() -> None:
            await app.state.closing.wait()
            await websocket.close(code=1001)  # "going away"

        pump = asyncio.create_task(pump_state())
        closer = asyncio.create_task(close_on_shutdown())
        try:
            while True:
                msg = await websocket.receive_json()
                if msg.get("type") == "ping":  # the phone measures its Wi-Fi delay
                    await websocket.send_json({"type": "pong", "t": msg.get("t")})
                    continue
                try:
                    await handle(session, msg, source)
                except (ValueError, KeyError, TypeError) as e:
                    await websocket.send_json({"type": "error", "message": str(e)})
        except (WebSocketDisconnect, RuntimeError):
            pass  # RuntimeError: receiving after our own close during shutdown
        finally:
            for task in (pump, closer):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
            clients.discard(websocket)
            if not clients:
                log.info("last browser left: stopping the dog")
                await session.stop()

    return app


def serve(
    app: FastAPI, host: str = "127.0.0.1", port: int = 8000, ssl: tuple[str, str] | None = None
) -> None:
    """Run the dashboard. Ctrl-C stops the dog at once, then exits within ~1 s.

    uvicorn normally waits for open connections before shutting down, and the video stream
    never ends on its own; that was the owner's "Ctrl-C hangs" (H15). A second Ctrl-C also
    skips the app's shutdown code, so the dog is stopped from the signal handler, first.
    """
    import uvicorn

    class _StopFirstServer(uvicorn.Server):
        def handle_exit(self, sig, frame) -> None:  # type: ignore[override]
            session = getattr(app.state, "session", None)
            if session is not None:
                with contextlib.suppress(Exception):
                    session.dog.stop(source="signal")
            app.state.closing.set()
            super().handle_exit(sig, frame)

    certfile, keyfile = ssl if ssl else (None, None)
    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level="warning",
        timeout_graceful_shutdown=1,
        ssl_certfile=certfile,
        ssl_keyfile=keyfile,
    )
    _StopFirstServer(config).run()
