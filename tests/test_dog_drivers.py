"""Driver safety, simulator behaviour, motion primitives and the FENG MA driver (fake radio)."""

import asyncio
import inspect
import math

import pytest

from robodog.clock import SimClock
from robodog.dog.commands import Motion, Trick
from robodog.dog.fengma_dog import FengmaDog
from robodog.dog.motion import MotionCalibration, MotionController
from robodog.dog.protocols import fengma as fm
from robodog.recorder import SessionRecorder, load_session
from robodog.sim.dog_model import DogModel, DogParams, DogState
from robodog.sim.sim_dog import SimDog
from robodog.sim.world import Box, World


def quiet_params(**kw) -> DogParams:
    """Noise-free parameters so tests are exact."""
    return DogParams(speed_noise=0.0, heading_drift=0.0, **kw)


def make_sim(**kw):
    clock = SimClock(step=0.01)
    model = DogModel(world=World(5, 5), params=quiet_params(), state=DogState(x=1, y=1), seed=1)
    return SimDog(model=model, clock=clock, **kw), clock


async def test_stop_sent_on_connect_and_close():
    dog, _ = make_sim()
    log = []
    dog.add_listener(log.append)
    async with dog:
        pass
    assert [(c.kind, c.source) for c in log] == [
        (Motion.STOP, "connect"),
        (Motion.STOP, "close"),
    ]


async def test_stop_sent_even_when_block_raises():
    dog, _ = make_sim()
    log = []
    dog.add_listener(log.append)
    with pytest.raises(ZeroDivisionError):
        async with dog:
            dog.move(Motion.FORWARD, hold=10)
            1 / 0  # noqa: B018
    assert log[-1].kind is Motion.STOP and log[-1].source == "close"


async def test_deadman_stops_motion():
    dog, clock = make_sim(deadman=0.5)
    log = []
    dog.add_listener(log.append)
    async with dog:
        dog.move(Motion.FORWARD)
        await clock.sleep(0.4)
        assert dog.motion is Motion.FORWARD
        await clock.sleep(0.2)
        assert dog.motion is Motion.STOP
        assert log[-1].source == "deadman"


async def test_command_on_closed_driver_raises():
    dog, _ = make_sim()
    with pytest.raises(RuntimeError):
        dog.move(Motion.FORWARD)


async def test_forward_moves_along_heading():
    dog, clock = make_sim()
    async with dog:
        dog.move(Motion.FORWARD, hold=5.0)
        await clock.sleep(5.0)
    s = dog.model.state
    # 0.08 m/s for 5 s minus the first-order lag (~tau * v = 0.02 m)
    assert s.x - 1 == pytest.approx(0.4 - 0.02, abs=0.01)
    assert s.y == pytest.approx(1.0)


async def test_motion_controller_turn_and_forward_open_loop():
    dog, _ = make_sim()
    ctl = MotionController(dog, MotionCalibration(settle=0.5))
    async with dog:
        await ctl.turn(90)
        await ctl.forward(0.5)
    s = dog.model.state
    assert math.degrees(s.heading) == pytest.approx(90, abs=2)
    assert s.y - 1 == pytest.approx(0.5, abs=0.02)
    assert s.x == pytest.approx(1.0, abs=0.02)


async def test_wall_blocks_dog():
    clock = SimClock()
    world = World(5, 5, [Box(1.3, 0, 1.5, 5)])
    model = DogModel(world=world, params=quiet_params(), state=DogState(x=1, y=1))
    dog = SimDog(model=model, clock=clock)
    async with dog:
        dog.move(Motion.FORWARD, hold=10)
        await clock.sleep(10)
    assert model.state.x < 1.3 - model.params.radius + 1e-6
    assert model.state.bumped


async def test_trick_blocks_motion_until_done():
    dog, clock = make_sim()
    async with dog:
        dog.trick(Trick.DANCE)
        dog.move(Motion.FORWARD, hold=1)
        await clock.sleep(1)
        assert dog.model.state.x == pytest.approx(1.0)
        assert dog.model.state.trick is Trick.DANCE


async def test_recorder_captures_commands(tmp_path):
    dog, clock = make_sim()
    rec = SessionRecorder(tmp_path / "s.jsonl", meta={"driver": "sim"})
    dog.add_listener(rec.on_command)
    async with dog:
        dog.move(Motion.TURN_LEFT, hold=0.2)
        await clock.sleep(0.5)
    rec.close()
    rows = load_session(tmp_path / "s.jsonl")
    assert rows[0]["type"] == "meta"
    assert [r.get("motion") for r in rows[1:]] == ["stop", "turn_left", "stop", "stop"]
    assert [r["source"] for r in rows[1:]] == ["connect", "api", "deadman", "close"]


class FakeRadio:
    def __init__(self):
        self.sent: list[bytes] = []
        self.started = self.stopped = False

    async def start(self, company_id, data):
        assert company_id == fm.MANUFACTURER_ID
        self.started = True
        self.sent.append(data)

    def update(self, data):
        if data != self.sent[-1]:
            self.sent.append(data)

    async def set_interval(self, ms):
        from robodog.dog.transports.bluez_adv import Profile

        self.intervals = [*getattr(self, "intervals", []), ms]
        return Profile(f"{ms} ms", ms)

    async def stop(self):
        self.stopped = True

    def decoded(self):
        return [fm.decode_packet(p[1:]) for p in self.sent]


async def test_fengma_driver_packets(monkeypatch):
    monkeypatch.setattr("robodog.dog.fengma_dog.PRESS_SECONDS", 0.01)
    radio = FakeRadio()
    clock = SimClock()
    app_id = bytes([9, 8, 7, 6])
    dog = FengmaDog(app_id=app_id, broadcaster=radio, clock=clock, deadman=0.5)
    async with dog:
        dog.move(Motion.FORWARD)
        await clock.sleep(0.3)
        dog.move(Motion.FORWARD)  # renewal: same payload, nothing new on the air
        await clock.sleep(1.0)  # deadman fires -> Stop press -> release
        dog.trick(Trick.LIGHT)
        await clock.sleep(1.0)
    assert radio.started and radio.stopped
    d = radio.decoded()
    assert all(x["crc_ok"] and x["app_id"] == app_id and x["cmd"] == fm.CMD_DATA for x in d)
    actions = [(x["fields"][3], x["fields"][4]) for x in d]
    assert actions == [
        (0, fm.Action.NONE),  # radio started idle
        (0, fm.Action.STOP),  # connect
        (0, fm.Action.FORWARD),
        (0, fm.Action.STOP),  # deadman
        (0, fm.Action.NONE),  # released
        (fm.Flag.LIGHT, 0),  # light press
        (0, fm.Action.NONE),  # released
        (0, fm.Action.STOP),  # close
        (0, fm.Action.NONE),  # final release (flush)
    ]


async def test_fengma_pairing_sends_match_code(monkeypatch):
    sleeps = []

    async def fake_sleep(s):
        sleeps.append(s)

    radio = FakeRadio()
    dog = FengmaDog(app_id=b"\x01\x02\x03\x04", broadcaster=radio, clock=SimClock())
    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    await dog._open()
    dog.connected = True
    await dog.pair(seconds=3)
    kinds = [x["cmd"] for x in radio.decoded()]
    assert kinds == [fm.CMD_DATA, fm.CMD_PAIR, fm.CMD_DATA]
    assert sleeps == [3]


async def test_fengma_leg_pose_like_program_screen():
    """LegPose -> four 1-6 codes in bytes 14-15, held 3 s, then released (app behaviour)."""
    from robodog.dog.commands import LegPose

    radio = FakeRadio()
    clock = SimClock()
    dog = FengmaDog(app_id=bytes([9, 8, 7, 6]), broadcaster=radio, clock=clock)
    async with dog:
        dog.leg_pose(LegPose(front_left=90, front_right=31, back_left=-55, back_right=0))
        await clock.sleep(2.0)
        assert radio.decoded()[-1]["fields"][:2] == (0x24, 0x16)
        await clock.sleep(1.5)
        assert radio.decoded()[-1]["fields"] == (0, 0, 0, 0, fm.Action.NONE)


async def test_every_dog_test_plan_step_runs():
    """The guided hardware test plans (robodog dog-test --plan ...) must not crash mid-test."""
    from robodog.cli import _dog_test_plans

    radio = FakeRadio()
    clock = SimClock()
    dog = FengmaDog(app_id=bytes([9, 8, 7, 6]), broadcaster=radio, clock=clock)
    async with dog:
        plans = _dog_test_plans(dog)
        assert set(plans) == {"first", "tricks", "legs", "timing", "program", "speed", "smooth"}
        for steps in plans.values():
            assert steps[-1][0] == "STOP"  # every plan ends with the dog stopped
            for _label, action in steps:
                result = action()
                if inspect.isawaitable(result):
                    await result
                await clock.sleep(5.0)
    assert all(x["crc_ok"] for x in radio.decoded())
    assert radio.intervals == [100, 50, 20, 20]  # the smooth plan's rate comparison


async def test_fengma_record_and_run_program(monkeypatch):
    """Programming mode as the app does it: 0x02, then 0x02|step for 0.2 s, ..., then zeros."""
    radio = FakeRadio()
    dog = FengmaDog(app_id=bytes([9, 8, 7, 6]), broadcaster=radio, clock=SimClock())
    sleeps = []

    async def fake_sleep(s):
        sleeps.append(s)

    async with dog:
        monkeypatch.setattr("robodog.dog.fengma_dog.asyncio.sleep", fake_sleep)
        start = len(radio.sent)
        await dog.record_program(
            [fm.ButtonState(action=fm.Action.FORWARD), fm.ButtonState(flags=fm.Flag.LIGHT)]
        )
        dog.run_program()
        monkeypatch.undo()
        got = [(d["fields"][3], d["fields"][4]) for d in radio.decoded()[start:]]
    p = fm.Flag.PROGRAM_MODE
    assert got[:5] == [(p, 0), (p, fm.Action.FORWARD), (p, 0), (p | fm.Flag.LIGHT, 0), (p, 0)]
    assert got[5] == (0, fm.Action.NONE)  # execute
    assert 0.2 in sleeps


async def test_speed_plan_sends_byte16_values_then_returns_to_idle():
    from robodog.cli import _dog_test_plans

    radio = FakeRadio()
    clock = SimClock()
    dog = FengmaDog(app_id=bytes([9, 8, 7, 6]), broadcaster=radio, clock=clock)
    async with dog:
        steps = dict(_dog_test_plans(dog)["speed"])
        label = next(k for k in steps if k.startswith("'speed' tap (byte 16 = 22)"))
        await steps[label]()
        await clock.sleep(3.0)
    seen = [x["fields"] for x in radio.decoded()]
    i = next(k for k, f in enumerate(seen) if f[2] == 22)
    assert any(f[2] == 0 and f[4] == 2 for f in seen[i:])  # then idle byte 16, walking forward


async def test_camera_on_dog_refuses_tipping_tricks():
    """--camera-on-dog: handstand etc. become a Stop; harmless tricks still work."""
    from robodog.dog.driver import TIPPING_TRICKS

    dog, _ = make_sim()
    dog.blocked_tricks = TIPPING_TRICKS
    issued = []
    dog.add_listener(issued.append)
    async with dog:
        dog.trick(Trick.HANDSTAND)
        dog.trick(Trick.SIT_DOWN)
    kinds = [c.kind for c in issued]
    assert Trick.HANDSTAND not in kinds and Trick.SIT_DOWN in kinds
