"""`robodog` command-line entry point. Run `uv run robodog --help`."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import sys
from datetime import UTC, datetime
from pathlib import Path


def _cmd_ble_scan(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    seen = asyncio.run(ble_scan.scan(args.seconds, passive=args.passive))
    for d in sorted(seen.values(), key=lambda d: -d.rssi_max):
        print(ble_scan.format_device(d))
    path = ble_scan.save_scan(seen, args.label, args.seconds)
    print(f"\n{len(seen)} devices; saved to {path}")
    return 0


def _cmd_ble_diff(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    only = ble_scan.diff_scans(ble_scan.load_scan(args.on), ble_scan.load_scan(args.off))
    print(f"{len(only)} device(s) seen in {args.on} but not in {args.off}:")
    for d in only:
        print(ble_scan.format_device(d))
    return 0


def _cmd_ble_inspect(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    result = asyncio.run(ble_scan.inspect(args.address))
    text = json.dumps(result, indent=2)
    print(text)
    out_dir = Path("data/ble-gatt")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{_stamp()}-{args.address.replace(':', '')}.json"
    path.write_text(text + "\n")
    print(f"saved to {path}", file=sys.stderr)
    return 0


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def _cmd_ble_record(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    path = Path("data/ble-records") / f"{_stamp()}-{args.label}.jsonl"
    print(f"Recording every BLE advertisement for {args.seconds:.0f}s to {path}")
    if not args.no_markers:
        print("Type a note and press Enter at each step (e.g. 'app connect', 'forward').")
    n = asyncio.run(ble_scan.record(args.seconds, path, markers=not args.no_markers))
    print(f"{n} advertisement events saved to {path}")
    return 0


def _cmd_bt_discover(args: argparse.Namespace) -> int:
    from robodog.tools import bt_discover

    print(f"Classic + LE discovery for {args.seconds}s ...")
    found = bt_discover.discover(args.seconds)
    for d in found:
        kind = "CLASSIC?" if d["classic_likely"] else "le"
        print(f"{d['address']}  {kind:8} name={d.get('Name')!r} class={d.get('Class')}")
    out = Path("data/bt-discover") / f"{_stamp()}-{args.label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(found, indent=2) + "\n")
    print(f"{len(found)} devices; saved to {out}")
    return 0


def _cmd_cam_probe(args: argparse.Namespace) -> int:
    from robodog.tools import cam_probe, wifi

    if args.host:
        result = cam_probe.probe(args.host)
    else:
        with wifi.camera_network(args.ssid, args.password) as host:
            print(f"Joined {args.ssid}; camera at {host}; probing (read-only) ...")
            result = cam_probe.probe(host)
        print("Left the camera network and restored the previous Wi-Fi.")
    path = cam_probe.save(result, args.label)
    print(f"open ports: {result['open_ports']}  guesses: {result['guesses']}")
    print(f"saved to {path}")
    return 0


def _add_radio_args(s: argparse.ArgumentParser) -> None:
    """Options for commands that broadcast to the real dog."""
    s.add_argument(
        "--no-reset-bluetooth",
        action="store_true",
        help="real dog: don't switch Bluetooth off/on if broadcasting fails",
    )
    s.add_argument(
        "--adv-interval",
        type=int,
        default=20,
        metavar="MS",
        help="real dog: repeat the packet every MS ms (20 = fastest, the default; the vendor "
        "app uses 100, which made the dog walk in pulses)",
    )
    s.add_argument(
        "--camera-on-dog",
        action="store_true",
        help="real dog: a camera rides on it, so refuse tricks that tip it (handstand, ...)",
    )


def _radio(args: argparse.Namespace):
    from robodog.dog.transports.bluez_adv import BlueZBroadcaster

    return BlueZBroadcaster(
        interval_ms=getattr(args, "adv_interval", 20),
        reset_on_failure=not getattr(args, "no_reset_bluetooth", False),
    )


def _fengma(args: argparse.Namespace):
    """The real dog over the laptop's Bluetooth (see dog/transports/bluez_adv.py)."""
    from robodog.dog.driver import TIPPING_TRICKS
    from robodog.dog.fengma_dog import FengmaDog

    dog = FengmaDog(broadcaster=_radio(args))
    if getattr(args, "camera_on_dog", False):
        dog.blocked_tricks = TIPPING_TRICKS
    return dog


def _make_dog(args: argparse.Namespace):
    if args.driver == "sim":
        from robodog.sim.dog_model import DogModel
        from robodog.sim.sim_dog import SimDog
        from robodog.tools.fit_timing import measured_sim_params

        params = measured_sim_params()  # the real dog's pace, once H22 has measured it
        return SimDog(model=DogModel(params=params) if params else DogModel())
    return _fengma(args)


def _attach_recorder(dog, args: argparse.Namespace):
    if getattr(args, "no_record", False):
        return None
    from robodog.recorder import SessionRecorder

    rec = SessionRecorder(meta={"driver": dog.name, "command": args.command})
    dog.add_listener(rec.on_command)
    return rec


def _cmd_teleop(args: argparse.Namespace) -> int:
    from robodog.teleop import run_teleop

    dog = _make_dog(args)
    rec = _attach_recorder(dog, args)

    async def go() -> None:
        if args.driver == "fengma" and args.pair:
            await _pair_banner(dog)
        await run_teleop(dog)

    try:
        asyncio.run(go())
    finally:
        if rec:
            rec.close()
            print(f"session recorded to {rec.path}")
    return 0


async def _pair_banner(dog) -> None:
    # Pairing needs the radio running but must happen before the normal connect sequence.
    await dog._open()
    print("Broadcasting the pairing code for 3 s (switch the dog on just before this) ...")
    await dog.pair(3.0)
    await dog._close()


def _cmd_dog_pair(args: argparse.Namespace) -> int:

    dog = _fengma(args)
    print(f"app id {dog.app_id.hex()}")
    asyncio.run(_pair_banner(dog))
    print("done")
    return 0


def _dog_test_plans(dog) -> dict[str, list[tuple[str, object]]]:
    """Scripted hardware tests: (what the human should watch for, action) pairs."""
    from robodog.dog import fengma_dog as fd
    from robodog.dog.commands import LegPose, Motion, Trick
    from robodog.dog.protocols import fengma as fm

    def legs(fl: float, fr: float, bl: float, br: float):
        return lambda: dog.leg_pose(LegPose(fl, fr, bl, br))

    tricks = [t for t in fd.TRICK_STATES if t is not Trick.LIGHT]
    return {
        "first": [
            ("light toggle (eyes/side lights should change)", lambda: dog.trick(Trick.LIGHT)),
            ("light toggle again", lambda: dog.trick(Trick.LIGHT)),
            ("STOP", lambda: dog.stop()),
            ("greet (a short canned action + sound)", lambda: dog.trick(Trick.GREET)),
            ("STOP", lambda: dog.stop()),
            (
                "forward for 1 s (hold the dog or give it room)",
                lambda: dog.move(Motion.FORWARD, 1.0),
            ),
            ("turn left for 1 s", lambda: dog.move(Motion.TURN_LEFT, 1.0)),
            ("STOP", lambda: dog.stop()),
        ],
        "tricks": [
            *[
                (
                    f"trick '{t.value}' (wait for it to finish before answering)",
                    (lambda t=t: dog.trick(t)),
                )
                for t in tricks
            ],
            ("STOP", lambda: dog.stop()),
        ],
        "legs": [
            ("all legs to pose 1 (0 deg), held 3 s", legs(0, 0, 0, 0)),
            ("front-left leg only to 90 deg (others 0), held 3 s", legs(90, 0, 0, 0)),
            ("both front legs to 90 deg, held 3 s", legs(90, 90, 0, 0)),
            ("all legs to 30 deg, held 3 s", legs(30, 30, 30, 30)),
            ("all legs to -60 deg (the app's 300 deg), held 3 s", legs(-60, -60, -60, -60)),
            ("all legs to 120 deg, held 3 s", legs(120, 120, 120, 120)),
            ("STOP", lambda: dog.stop()),
        ],
        # Does the app's programming-screen "speed" / "rotate" value (byte 16 = 22 / 64 / 128)
        # also work in normal driving? [Unknown] Same packets the app sends; harmless.
        "speed": [
            (
                "forward 2 s, normal: measure the distance (cm)",
                lambda: dog.move(Motion.FORWARD, 2.0),
            ),
            (
                "'speed' tap (byte 16 = 22), then forward 2 s: distance (cm)? faster/slower?",
                lambda: _speed_then_forward(dog, 22),
            ),
            (
                "'speed' tap again, then forward 2 s: distance (cm)? (a 3-level setting cycles)",
                lambda: _speed_then_forward(dog, 22),
            ),
            (
                "'speed' tap a third time, then forward 2 s: distance (cm)?",
                lambda: _speed_then_forward(dog, 22),
            ),
            (
                "hold 'rotate right' value (byte 16 = 64) for 2 s: does it spin? which way?",
                lambda: dog.send_raw(fm.ButtonState(data2=64), press=2.0),
            ),
            (
                "hold 'rotate left' value (byte 16 = 128) for 2 s: does it spin? which way?",
                lambda: dog.send_raw(fm.ButtonState(data2=128), press=2.0),
            ),
            ("STOP", lambda: dog.stop()),
        ],
        "program": [
            (
                "record a program INTO the dog: forward, turn left, greet (watch for beeps)",
                lambda: dog.record_program(
                    [
                        fm.ButtonState(action=fm.Action.FORWARD),
                        fm.ButtonState(action=fm.Action.TURN_LEFT),
                        fm.ButtonState(action=fm.Action.GREET),
                    ]
                ),
            ),
            (
                "EXECUTE: does the dog now play forward, left, greet by itself? (wait 15 s)",
                lambda: dog.run_program(),
            ),
            ("STOP", lambda: dog.stop()),  # in the app, Stop also deletes the program
        ],
        # The pulsing walk (H30/H36): same 4 s forward walk at three packet rates. Which one
        # walks smoothly tells us how fast the dog needs packets (bluez_adv.py docstring).
        "smooth": [
            *[
                (
                    f"forward 4 s, packet every {ms} ms{note}: smooth or pulsing?",
                    (lambda ms=ms: _walk_at_rate(dog, ms)),
                )
                for ms, note in ((100, " (the vendor app's rate)"), (50, ""), (20, " (fastest)"))
            ],
            (
                "turn left 4 s, packet every 20 ms: smooth or pulsing?",
                lambda: _walk_at_rate(dog, 20, Motion.TURN_LEFT),
            ),
            ("STOP", lambda: dog.stop()),
        ],
        "timing": [
            ("forward 2 s: measure how far it went (cm)", lambda: dog.move(Motion.FORWARD, 2.0)),
            ("forward 4 s: measure how far it went (cm)", lambda: dog.move(Motion.FORWARD, 4.0)),
            ("backward 2 s: measure how far (cm)", lambda: dog.move(Motion.BACKWARD, 2.0)),
            (
                "turn left 2 s: estimate the angle turned (degrees)",
                lambda: dog.move(Motion.TURN_LEFT, 2.0),
            ),
            (
                "turn right 2 s: estimate the angle turned (degrees)",
                lambda: dog.move(Motion.TURN_RIGHT, 2.0),
            ),
            (
                "forward 1 s then RELEASE ONLY (no Stop): does it stop by itself, keep walking, "
                "or finish a step?",
                lambda: dog.send_raw(fm.ButtonState(action=fm.Action.FORWARD), press=1.0),
            ),
            ("STOP", lambda: dog.stop()),
        ],
    }


async def _walk_at_rate(dog, interval_ms: int, motion=None) -> None:
    """Switch the packet repeat rate, then walk (default forward) for 4 s (`smooth` plan)."""
    from robodog.dog.commands import Motion

    name = await dog.set_repeat(interval_ms)
    print(f"   (repeating every {name})")
    dog.move(motion or Motion.FORWARD, 4.0)
    await dog.clock.sleep(4.0)


async def _speed_then_forward(dog, value: int) -> None:
    """Tap the byte-16 value like the app's button (200 ms), pause, then walk forward 2 s."""
    from robodog.dog.commands import Motion
    from robodog.dog.protocols import fengma as fm

    dog.send_raw(fm.ButtonState(data2=value), press=0.2)
    await dog.clock.sleep(0.8)
    dog.move(Motion.FORWARD, 2.0)


def _cmd_dog_test(args: argparse.Namespace) -> int:
    """Guided tests of the real dog: one command at a time, the human notes what happened."""
    dog = _fengma(args)
    rec = _attach_recorder(dog, args)
    steps = _dog_test_plans(dog)[args.plan]

    async def go() -> None:
        if args.pair:
            await _pair_banner(dog)
        async with dog:
            for i, (label, action) in enumerate(steps, 1):
                prompt = f"[{i}/{len(steps)}] Enter = send '{label}', s = skip, q = quit: "
                answer = (await asyncio.to_thread(input, prompt)).strip().lower()
                if answer == "q":
                    break
                if answer == "s":
                    continue
                result = action()
                if inspect.isawaitable(result):  # multi-step actions (e.g. record_program)
                    await result
                await asyncio.sleep(1.2)
                note = await asyncio.to_thread(input, "   what did the dog do? ")
                if rec:
                    rec.write(
                        {"type": "observation", "plan": args.plan, "step": label, "note": note}
                    )

    try:
        asyncio.run(go())
    finally:
        if rec:
            rec.close()
            print(f"session recorded to {rec.path}")
    return 0


def _cmd_print_sheets(args: argparse.Namespace) -> int:
    from robodog.tools import print_sheets

    for path in print_sheets.write_all():
        print(path)
    return 0


def _cmd_sim_demo(args: argparse.Namespace) -> int:
    from robodog.sim import demo

    r = demo.main(Path(args.out))
    cal = r.calibration
    print(f"wrote {args.out}: {len(r.frames)} frames, {r.sim_seconds:.0f} s simulated")
    print(f"final position error {r.final_error * 100:.1f} cm")
    print(f"learned forward {cal.forward_speed * 100:.1f} cm/s, turn {cal.turn_rate_deg:.1f} deg/s")
    return 0


def _web_session(args: argparse.Namespace):
    from robodog.web.session import RobotSession, sim_session

    if args.driver == "sim" and args.camera is None:
        from robodog.tools.fit_timing import measured_sim_params

        return _attach_voice(sim_session(params=measured_sim_params()), args)
    from robodog.camera.panorama import ReframedSource
    from robodog.camera.source import OpenCVSource
    from robodog.sim.world import World
    from robodog.tools.room_calib import view_from_meta
    from robodog.vision.aruco_tracker import MarkerTracker
    from robodog.vision.calibration import load_model

    camera = cam_model = tracker = None
    if args.camera is not None:
        target = int(args.camera) if args.camera.isdigit() else args.camera
        reframe = None
        if args.calib:
            cam_model = load_model(Path(args.calib))
            tracker = MarkerTracker(cam_model, marker_height=args.marker_height)
            # A 360° camera calibrated by room-calib: re-apply the exact same virtual view.
            reframe = view_from_meta(json.loads(Path(args.calib).read_text()))
        if reframe is None and (view := _view_from_args(args)) is not None:
            reframe = (view, args.reframe)
        x3 = args.camera == "x3"
        if x3 and isinstance(reframe, tuple) and reframe[1] == "auto":
            from robodog.camera.source import X3_WEBCAM_LAYOUT

            reframe = (reframe[0], X3_WEBCAM_LAYOUT)  # auto-detection can't tell (source.py)
        # 360°: the camera's native size (the view sets the output size). Ordinary camera: the
        # size it was calibrated at, since K is only valid there.
        size = None if reframe or args.walls else cam_model.size if cam_model else (1280, 720)
        if x3 and size is None:
            from robodog.camera.source import X3_WEBCAM_SIZE

            size = X3_WEBCAM_SIZE  # its sharpest mode (H27 grabbed only 640x360)
        camera = OpenCVSource(target, size=size)
        if args.walls:  # X3 on the dog: the dog finds itself; the video shows its 360° view
            from robodog.vision.self_localize import SelfLocator, load_walls

            room = (args.room[0], args.room[1])
            tracker = SelfLocator(load_walls(Path(args.walls)), args.x3_height, room)
            cam_model = reframe = None
        if reframe is not None:
            camera = ReframedSource(camera, *reframe)
    # Furniture to route around: measured (docs/print/room.example.json) or drawn on the map and
    # saved there. A file that doesn't exist yet is where "Save furniture" will write.
    room_file = Path(args.room_file) if args.room_file else None
    if room_file is not None and room_file.exists():
        world = World.from_dict(json.loads(room_file.read_text()))
    else:
        world = World(args.room[0], args.room[1])
    if args.driver == "sim":  # a real camera with the simulated dog: just look, nothing moves
        from robodog.sim.dog_model import DogModel
        from robodog.sim.sim_dog import SimDog

        dog = SimDog(model=DogModel(world=world))
        session = RobotSession(dog, camera, cam_model, tracker, world)
    else:
        from robodog.tools.fit_timing import load_calibration

        dog = _fengma(args)
        session = RobotSession(dog, camera, cam_model, tracker, world)
        session.motion.cal = load_calibration(Path(args.motion_calib))  # H22 measurements
        session.recorder = _attach_recorder(dog, args)  # real dog: keep a record to learn from
    session.room_file = room_file
    return _attach_voice(session, args)


def _attach_voice(session, args: argparse.Namespace):
    """`web --voice`: listen to the laptop microphone while the dashboard runs."""
    if getattr(args, "voice", False):
        from robodog.voice import listen
        from robodog.voice.commands import grammar

        if not listen.DEFAULT_MODEL.exists():
            print("voice: the speech model is missing; run `just voice-model` once. No voice.")
            return session
        phrases = grammar(args.wake)
        mic = getattr(args, "mic", None)
        session.voice = (lambda: listen.microphone(device=mic, phrases=phrases), args.wake)
        print("voice: listening (say 'stop' any time)")
    return session


def _cmd_web(args: argparse.Namespace) -> int:
    from robodog.web.server import create_app, serve

    key = link = ssl = None
    scheme = "https" if args.https else "http"
    if args.phone or args.https:  # reachable from a phone on the Wi-Fi (robodog.web.phone)
        from robodog.web import phone

        if args.host == "127.0.0.1":
            args.host = "0.0.0.0"
        ip = phone.lan_ip()
        key = phone.load_or_create_key()
        if args.https:
            ssl = tuple(str(p) for p in phone.ensure_cert(ip))
        link = phone.phone_url(ip, args.port, key, args.https)
    elif args.host not in ("127.0.0.1", "localhost"):
        print(f"WARNING: anyone on your network who can reach {args.host} can drive the dog.")
    if args.driver == "fengma" and args.pair:  # like the app's connect button, before serving
        asyncio.run(_pair_banner(_fengma(args)))
    local = f"{scheme}://127.0.0.1:{args.port}/" + (f"?key={key}" if key else "")
    print(f"open {local} in a browser (Ctrl-C to quit; the dog stops)", flush=True)
    if link:
        print(f"\nOn your phone (same Wi-Fi), scan this or open {link}")
        phone.print_qr(link)
        if args.https:
            print("The phone will warn that the connection isn't private (self-signed); that's")
            print("expected on your own Wi-Fi: choose 'Show details' / 'Advanced', then continue.")
        print(phone.FIREWALL_HINT.format(port=args.port), flush=True)
    cert = phone.FOLDER / "ca.pem" if ssl else None  # what a phone installs to trust us
    app = create_app(lambda: _web_session(args), key=key, phone_link=link, cert=cert)
    serve(app, host=args.host, port=args.port, ssl=ssl)
    return 0


def _cmd_wifi_watch(args: argparse.Namespace) -> int:
    """Baseline Wi-Fi scan, then report every new network until Ctrl-C. Never joins anything."""
    from robodog.tools import wifi

    out = Path("data/wifi-scans") / f"{_stamp()}-{args.label}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    print("Scanning the current Wi-Fi networks (camera should be OFF) ...")
    baseline = wifi.scan()
    baseline += [n for n in wifi.scan() if n["BSSID"] not in {b["BSSID"] for b in baseline}]
    seen = {n["BSSID"] for n in baseline}
    with out.open("w") as f:
        f.write(json.dumps({"type": "baseline", "utc": _stamp(), "networks": baseline}) + "\n")
        print(f"{len(baseline)} networks known. Now switch the camera ON and try its buttons.")
        print("New networks will be shown here. Type a note + Enter any time; Ctrl-C to finish.")
        import select

        try:
            while True:
                for n in wifi.scan():
                    if n["BSSID"] not in seen:
                        seen.add(n["BSSID"])
                        print(
                            f"\a*** NEW NETWORK: '{n['SSID'] or '(hidden)'}' {n['BSSID']} "
                            f"ch {n['CHAN']} signal {n['SIGNAL']} {n['SECURITY']}"
                        )
                        f.write(json.dumps({"type": "new", "utc": _stamp(), **n}) + "\n")
                        f.flush()
                if select.select([sys.stdin], [], [], 0)[0]:
                    note = sys.stdin.readline().strip()
                    if note:
                        f.write(json.dumps({"type": "note", "utc": _stamp(), "text": note}) + "\n")
                        f.flush()
                        print(f"(noted: {note})")
        except KeyboardInterrupt:
            pass
    print(f"\nsaved to {out}")
    return 0


def _cmd_dog_find(args: argparse.Namespace) -> int:
    """Search a BLE capture for FENG MA packets (e.g. the iPhone app talking to the dog)."""
    from robodog.tools import dog_capture

    hits = dog_capture.analyze(Path(args.capture))
    summary = dog_capture.summarize(hits)
    print(json.dumps(summary, indent=2))
    out = Path(args.capture).with_suffix(".dog-packets.json")
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"saved {out}" if hits else "no FENG MA packets found")
    return 0 if hits else 1


def _cmd_ble_beacon(args: argparse.Namespace) -> int:
    """Broadcast the dog's idle packet so a phone (nRF Connect) can confirm the laptop sends."""
    from robodog.dog.fengma_dog import IDLE, load_or_create_app_id
    from robodog.dog.protocols import fengma as fm

    payload = fm.command_payload(load_or_create_app_id(), IDLE)

    async def go() -> None:
        radio = _radio(args)
        await radio.start(fm.MANUFACTURER_ID, payload)
        try:
            print(f"Broadcasting for {args.seconds:.0f} s with profile '{radio.profile.name}'.")
            print("In nRF Connect on the iPhone (Scanner tab, pull down to refresh), look for a")
            print("device with the strongest signal whose 'Manufacturer data' shows company")
            print(f"0x0006 (Microsoft) and data 0x{payload.hex().upper()}")
            print("(iPhones may show a random name like 'N/A' and a random identifier.)")
            await asyncio.sleep(args.seconds)
        finally:
            await radio.stop()

    asyncio.run(go())
    print("stopped")
    return 0


def _cmd_usb_watch(args: argparse.Namespace) -> int:
    from robodog.tools.usb_watch import UsbWatcher

    UsbWatcher(Path("data/usb-probes") / f"{_stamp()}-{args.label}").run()
    return 0


def _cmd_x3_probe(args: argparse.Namespace) -> int:
    from robodog.tools import x3_probe

    return x3_probe.run(seconds=args.seconds, password=args.password, ssid=args.ssid)


def _cmd_voice(args: argparse.Namespace) -> int:
    """Voice control: the laptop microphone (or WAV files) drives the dog or the simulator."""
    from pathlib import Path

    from robodog.voice import listen
    from robodog.voice.commands import PHRASES, grammar
    from robodog.voice.run import ECHO_GUARD_SECONDS, run_voice

    dog = _make_dog(args)
    rec = _attach_recorder(dog, args)

    phrases = grammar(args.wake)

    async def from_wavs():
        for w in args.wav:
            for heard in listen.hear_wav(Path(w), phrases=phrases):
                yield heard

    async def go() -> None:
        if args.driver == "fengma" and args.pair:
            await _pair_banner(dog)
        async with dog:
            if args.wav:
                await run_voice(dog, from_wavs(), wake=args.wake)
                return
            print("Listening. Say one of: " + ", ".join(sorted(PHRASES)))
            if args.wake:
                print(f"Start each command with '{args.wake}', e.g. '{args.wake} sit'.")
            print("('stop' / 'shut up' / 'no' stop the dog at once.)  Ctrl-C quits.")
            mic = listen.microphone(device=args.device, phrases=phrases)
            await run_voice(dog, mic, wake=args.wake, echo_guard=ECHO_GUARD_SECONDS)

    try:
        asyncio.run(go())
    except KeyboardInterrupt:
        print("\nbye (the dog was told to stop)")
    finally:
        if rec:
            rec.close()
            print(f"session recorded to {rec.path}")
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    """A short narrated routine: lights, hello, a walk, sit, dance, push-ups."""
    from robodog.demo import show

    dog = _make_dog(args)
    rec = _attach_recorder(dog, args)

    async def go() -> None:
        if args.driver == "fengma" and args.pair:
            await _pair_banner(dog)
        async with dog:
            if not args.step:
                await show.countdown(dog.clock)
            await show.perform(
                dog,
                dog.clock,
                walk=not args.no_walk,
                before_step=show.enter_to_continue() if args.step else None,
            )
            model = getattr(dog, "model", None)
            if model is not None:
                st = model.state
                print(f"(sim) final pose x={st.x:.2f} m y={st.y:.2f} m")

    try:
        asyncio.run(go())
    except KeyboardInterrupt:
        print("\nshow stopped (Stop sent)")
    finally:
        if rec:
            rec.close()
            print(f"session recorded to {rec.path}")
    return 0


MOTION_CALIB = "data/calib/motion.json"


def _add_reframe_args(s: argparse.ArgumentParser) -> None:
    g = s.add_argument_group("360° camera (Insta360 X3): turn its frames into a normal view")
    g.add_argument(
        "--reframe",
        choices=["auto", "equirect", "stacked_equirect", "dual_fisheye"],
        help="360° frame layout (auto = guess from the first frame)",
    )
    g.add_argument("--yaw", type=float, default=0.0, help="view direction, degrees (+ = right)")
    g.add_argument("--pitch", type=float, default=-90.0, help="degrees (+ up, -90 = straight down)")
    g.add_argument("--fov", type=float, default=100.0, help="horizontal field of view, degrees")
    g.add_argument("--view-size", default="1280x960", help="virtual view size WxH")


def _view_from_args(args: argparse.Namespace):
    from robodog.camera.panorama import VirtualView

    if not getattr(args, "reframe", None):
        return None
    w, h = (int(v) for v in args.view_size.lower().split("x"))
    return VirtualView(args.yaw, args.pitch, args.fov, w, h)


def _cmd_voice_check(args: argparse.Namespace) -> int:
    from robodog.tools import voice_check

    if args.chatter:
        return 1 if voice_check.chatter() + voice_check.chatter("atlas") else 0
    return voice_check.run(args.phrases or None, more=args.more)


def _cmd_session_report(args: argparse.Namespace) -> int:
    from robodog.tools import session_report

    path = Path(args.session)
    if args.session == "latest":
        found = sorted(Path("data/sessions").glob("*.jsonl"))
        if not found:
            print("no sessions in data/sessions/")
            return 1
        path = found[-1]
    return session_report.run(path)


def _cmd_fit_timing(args: argparse.Namespace) -> int:
    from robodog.tools import fit_timing

    session = Path(args.session)
    if args.session == "latest":  # the newest session that holds timing measurements
        found = fit_timing.latest_timing_session(Path("data/sessions"))
        if found is None:
            print("no timing measurements in data/sessions/ (run dog-test --plan timing first)")
            return 1
        session = found
        print(f"using {session}")
    return fit_timing.run(session, Path(args.out))


def _cmd_self_locate(args: argparse.Namespace) -> int:
    from robodog.vision import self_localize

    return self_localize.run(
        args.image, Path(args.walls), args.height, tuple(args.room), camera=args.camera
    )


def _cmd_room_calib(args: argparse.Namespace) -> int:
    from robodog.tools import room_calib

    return room_calib.run(
        args.camera,
        Path(args.layout),
        Path(args.out),
        view=_view_from_args(args),
        reframe_layout=args.reframe or "equirect",
        intrinsics=Path(args.intrinsics) if args.intrinsics else None,
        aim=args.auto_aim,
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="robodog", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("ble-scan", help="record BLE advertisements to data/ble-scans/")
    s.add_argument("--seconds", type=float, default=15.0)
    s.add_argument("--label", default="scan", help="tag for the file name, e.g. dog-on")
    s.add_argument("--passive", action="store_true", help="passive scan (no scan requests)")
    s.set_defaults(func=_cmd_ble_scan)

    s = sub.add_parser("ble-diff", help="devices in scan ON that are absent from scan OFF")
    s.add_argument("on", type=Path)
    s.add_argument("off", type=Path)
    s.set_defaults(func=_cmd_ble_diff)

    s = sub.add_parser("ble-inspect", help="connect and dump a device's GATT table")
    s.add_argument("address")
    s.set_defaults(func=_cmd_ble_inspect)

    s = sub.add_parser("ble-record", help="log every BLE advertisement (+ typed markers)")
    s.add_argument("--seconds", type=float, default=120.0)
    s.add_argument("--label", default="record")
    s.add_argument("--no-markers", action="store_true", help="don't read markers from stdin")
    s.set_defaults(func=_cmd_ble_record)

    s = sub.add_parser("bt-discover", help="classic + LE discovery with device details")
    s.add_argument("--seconds", type=int, default=25)
    s.add_argument("--label", default="discover")
    s.set_defaults(func=_cmd_bt_discover)

    s = sub.add_parser("cam-probe", help="identify a Wi-Fi camera (read-only)")
    s.add_argument("--host", help="camera IP if already connected; else join --ssid first")
    s.add_argument("--ssid", default="XC201")
    s.add_argument("--password", default="12345678")
    s.add_argument("--label", default="dashcam")
    s.set_defaults(func=_cmd_cam_probe)

    s = sub.add_parser("teleop", help="drive the dog (or the simulator) with the keyboard")
    s.add_argument("--driver", choices=["sim", "fengma"], default="sim")
    s.add_argument("--pair", action="store_true", help="send the pairing code first (fengma)")
    s.add_argument("--no-record", action="store_true", help="don't record the session")
    _add_radio_args(s)
    s.set_defaults(func=_cmd_teleop)

    s = sub.add_parser("dog-pair", help="broadcast the FENG MA pairing code for 3 s")
    _add_radio_args(s)
    s.set_defaults(func=_cmd_dog_pair)

    s = sub.add_parser("dog-test", help="guided tests of the real dog, step by step")
    s.add_argument(
        "--plan",
        choices=["first", "tricks", "legs", "timing", "program", "speed", "smooth"],
        default="first",
        help="first: basics; tricks: all tricks; legs: leg poses; timing: speed + release; "
        "program: record a sequence into the dog and play it; speed: speed/rotate values",
    )
    s.add_argument("--pair", action="store_true", help="send the pairing code first")
    s.add_argument("--no-record", action="store_true")
    _add_radio_args(s)
    s.set_defaults(func=_cmd_dog_test)

    s = sub.add_parser(
        "x3-probe", help="owner-run: record the Insta360 X3's Wi-Fi preview (cuts internet ~30 s)"
    )
    s.add_argument("--seconds", type=float, default=10.0)
    s.add_argument("--password", default="88888888", help="X3 hotspot password")
    s.add_argument("--ssid", help="hotspot name, if the scan doesn't find it")
    s.set_defaults(func=_cmd_x3_probe)

    s = sub.add_parser("voice", help="drive the dog (or the simulator) with spoken commands")
    s.add_argument("--driver", choices=["sim", "fengma"], default="sim")
    s.add_argument("--pair", action="store_true", help="send the pairing code first (fengma)")
    s.add_argument(
        "--device",
        help="microphone: x3 (the Insta360's, over USB), a number or a name from "
        "`python -m sounddevice`",
    )
    s.add_argument("--wav", nargs="*", default=[], help="use 16 kHz mono WAV files instead")
    s.add_argument("--wake", help="require a wake word before commands, e.g. --wake atlas")
    s.add_argument("--no-record", action="store_true", help="don't record the session")
    _add_radio_args(s)
    s.set_defaults(func=_cmd_voice)

    s = sub.add_parser("show", help="demo: a short narrated routine for the dog (or the sim)")
    s.add_argument("--driver", choices=["sim", "fengma"], default="sim")
    s.add_argument("--pair", action="store_true", help="send the pairing code first (fengma)")
    s.add_argument("--no-walk", action="store_true", help="tricks only (e.g. on a table)")
    s.add_argument("--step", action="store_true", help="press Enter before each step")
    s.add_argument("--no-record", action="store_true", help="don't record the session")
    _add_radio_args(s)
    s.set_defaults(func=_cmd_show)

    s = sub.add_parser(
        "room-calib", help="where is the camera? solve its pose from printed floor markers"
    )
    s.add_argument(
        "--camera", required=True, help="webcam: x3, auto, index (0), /dev/videoN, or URL"
    )
    s.add_argument("--layout", required=True, help="floor marker positions JSON")
    s.add_argument("--out", default="data/calib/room.json")
    s.add_argument("--intrinsics", help="ordinary camera: checkerboard calibration JSON")
    s.add_argument(
        "--auto-aim", action="store_true", help="360°: look around and aim the view at the markers"
    )
    _add_reframe_args(s)
    s.set_defaults(func=_cmd_room_calib)

    s = sub.add_parser(
        "self-locate", help="X3 on the dog: where is the dog? (from markers on the walls)"
    )
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--image", help="a saved 360° frame")
    g.add_argument("--camera", help="grab one frame: x3, auto, webcam index or /dev/videoN")
    s.add_argument("--walls", required=True, help="wall markers JSON (walls.example.json)")
    s.add_argument("--height", type=float, default=0.25, help="X3 lens height above floor, m")
    s.add_argument("--room", type=float, nargs=2, default=(3.0, 3.0), metavar=("W", "H"))
    s.set_defaults(func=_cmd_self_locate)

    s = sub.add_parser(
        "voice-check", help="speak every voice command with a robot voice; how many are understood?"
    )
    s.add_argument("phrases", nargs="*", help="only these phrases (default: all)")
    s.add_argument("--more", action="store_true", help="also 4 harder voices (3x as long)")
    s.add_argument(
        "--chatter", action="store_true", help="everyday non-commands: does the dog ever move?"
    )
    s.set_defaults(func=_cmd_voice_check)

    s = sub.add_parser("session-report", help="summary + path picture of a recorded session")
    s.add_argument("session", help="data/sessions/<stamp>.jsonl, or 'latest'")
    s.set_defaults(func=_cmd_session_report)

    s = sub.add_parser(
        "fit-timing", help="H22: turn the timing test's measurements into the dog's speeds"
    )
    s.add_argument(
        "session", help="data/sessions/<stamp>.jsonl from dog-test --plan timing, or 'latest'"
    )
    s.add_argument("--out", default=MOTION_CALIB)
    s.set_defaults(func=_cmd_fit_timing)

    s = sub.add_parser("print-sheets", help="write exact-scale PDFs of markers + checkerboard")
    s.set_defaults(func=_cmd_print_sheets)

    s = sub.add_parser("sim-demo", help="camera-guided navigation in the sim, saved as a video")
    s.add_argument("--out", default="data/recordings/sim-nav-demo.mp4")
    s.set_defaults(func=_cmd_sim_demo)

    s = sub.add_parser("ble-beacon", help="broadcast the dog's idle packet (phone check)")
    s.add_argument("--seconds", type=float, default=60)
    _add_radio_args(s)
    s.set_defaults(func=_cmd_ble_beacon)

    s = sub.add_parser("usb-watch", help="report USB devices as they appear; grab webcam video")
    s.add_argument("--label", default="camera")
    s.set_defaults(func=_cmd_usb_watch)

    s = sub.add_parser("dog-find", help="find FENG MA packets in a ble-record or btmon capture")
    s.add_argument("capture")
    s.set_defaults(func=_cmd_dog_find)

    s = sub.add_parser("wifi-watch", help="show Wi-Fi networks that appear (camera hotspots)")
    s.add_argument("--label", default="camera")
    s.set_defaults(func=_cmd_wifi_watch)

    s = sub.add_parser("web", help="browser dashboard: video, map, driving, tricks, go-to")
    s.add_argument("--driver", choices=["sim", "fengma"], default="sim")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument(
        "--camera", help="x3 (the Insta360 over USB), auto, webcam index, /dev/videoN or URL"
    )
    s.add_argument("--calib", help="real driver: camera model JSON (enables tracking + go-to)")
    s.add_argument("--marker-height", type=float, default=0.20, help="m above the floor")
    s.add_argument("--room", type=float, nargs=2, default=(3.0, 3.0), metavar=("W", "H"))
    s.add_argument("--motion-calib", default=MOTION_CALIB, help="speeds from fit-timing")
    s.add_argument(
        "--room-file", help="room size + furniture JSON (routes go around it; map edits save here)"
    )
    s.add_argument("--pair", action="store_true", help="real dog: send the pairing code first")
    s.add_argument("--no-record", action="store_true", help="real dog: don't record the session")
    s.add_argument("--voice", action="store_true", help="also obey voice commands (microphone)")
    s.add_argument("--mic", help="with --voice: x3 (the Insta360's microphone) or a device name")
    s.add_argument(
        "--phone",
        action="store_true",
        help="also serve the phone app on the Wi-Fi (access key + QR)",
    )
    s.add_argument(
        "--https", action="store_true", help="with --phone: HTTPS, needed for phone voice"
    )
    s.add_argument("--wake", help="with --voice: require a wake word, e.g. --wake atlas")
    s.add_argument("--walls", help="X3 on the dog: wall markers JSON; the dog locates itself")
    s.add_argument("--x3-height", type=float, default=0.25, help="with --walls: lens height, m")
    _add_reframe_args(s)
    _add_radio_args(s)
    s.set_defaults(func=_cmd_web)
    return p


def main(argv: list[str] | None = None) -> int:
    from robodog.dog.transports.bluez_adv import BroadcastError

    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BroadcastError as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
