"""FastAPI app: the dashboard page, an MJPEG video stream and a WebSocket for control + state.

Protocol on `/ws` (JSON):
- browser → server: `{"type": "drive", "motion": "forward"}` (repeat every ~0.15 s while held;
  stopping the repeats stops the dog via the deadman), `{"type": "stop"}`,
  `{"type": "trick", "name": "dance"}`, `{"type": "goto", "x": 1.2, "y": 0.8}`
- server → browser: `{"type": "world", ...}` once, then `{"type": "state", ...}` at 10 Hz.

Safety: when the last browser disconnects, the dog is told to Stop. The server binds to
127.0.0.1 by default, so only this laptop can drive the dog.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from importlib import resources

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response, StreamingResponse

from robodog.dog.commands import Motion, Trick
from robodog.web.session import RobotSession

log = logging.getLogger(__name__)
STATE_PERIOD = 0.1


def create_app(make_session: Callable[[], RobotSession]) -> FastAPI:
    clients: set[WebSocket] = set()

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

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return resources.files("robodog.web").joinpath("static/index.html").read_text()

    @app.get("/frame.jpg")
    async def frame() -> Response:
        jpeg = app.state.session.jpeg
        if not jpeg:
            return Response(status_code=503)
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/video.mjpg")
    async def video() -> StreamingResponse:
        session: RobotSession = app.state.session

        async def frames() -> AsyncIterator[bytes]:
            last = -1
            while True:
                if session.frame_seq != last and session.jpeg:
                    last = session.frame_seq
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + session.jpeg + b"\r\n")
                await asyncio.sleep(0.03)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    async def handle(session: RobotSession, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "drive":
            await session.drive(Motion(msg["motion"]))
        elif kind == "stop":
            await session.stop()
        elif kind == "trick":
            await session.trick(Trick(msg["name"]))
        elif kind == "goto":
            await session.go_to(float(msg["x"]), float(msg["y"]))
        else:
            raise ValueError(f"unknown message type {kind!r}")

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        session: RobotSession = app.state.session
        await websocket.accept()
        clients.add(websocket)
        tricks = [t.value for t in Trick]
        await websocket.send_json({"type": "world", **session.world_json(), "tricks": tricks})

        async def pump_state() -> None:
            while True:
                await websocket.send_json(session.state_json())
                await asyncio.sleep(STATE_PERIOD)

        pump = asyncio.create_task(pump_state())
        try:
            while True:
                msg = await websocket.receive_json()
                try:
                    await handle(session, msg)
                except (ValueError, KeyError, TypeError) as e:
                    await websocket.send_json({"type": "error", "message": str(e)})
        except WebSocketDisconnect:
            pass
        finally:
            pump.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await pump
            clients.discard(websocket)
            if not clients:
                log.info("last browser left: stopping the dog")
                await session.stop()

    return app
