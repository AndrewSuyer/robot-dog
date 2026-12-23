import asyncio
import curses

from robodog.clock import SimClock
from robodog.dog.commands import Motion, Trick
from robodog.sim.dog_model import DogModel, DogParams, DogState
from robodog.sim.sim_dog import SimDog
from robodog.sim.world import World
from robodog.teleop import Teleop


def sim(clock=None):
    model = DogModel(
        world=World(5, 5),
        params=DogParams(speed_noise=0, heading_drift=0),
        state=DogState(x=1, y=1),
    )
    return SimDog(model=model, clock=clock)


async def test_arrow_latches_and_heartbeat_keeps_moving():
    clock = SimClock()
    dog = sim(clock)
    t = Teleop(dog)
    async with dog:
        t.handle_key(curses.KEY_UP)
        for _ in range(20):  # 4 s of heartbeats every 0.2 s
            await clock.sleep(0.2)
            t.heartbeat()
        assert dog.motion is Motion.FORWARD
        assert dog.model.state.x > 1.25
        t.handle_key(ord(" "))
        assert dog.motion is Motion.STOP and t.latched is Motion.STOP


async def test_without_heartbeat_deadman_stops_and_unlatches():
    clock = SimClock()
    dog = sim(clock)
    t = Teleop(dog)
    async with dog:
        t.handle_key(curses.KEY_LEFT)
        await clock.sleep(1.0)  # UI "frozen": no heartbeat
        assert dog.motion is Motion.STOP
        t.heartbeat()
        assert t.latched is Motion.STOP


async def test_held_arrow_autorepeat_is_continuous_and_trick_keys_work():
    """Regression: holding ↑ auto-repeats the key; that must not toggle walk/stop."""
    clock = SimClock()
    dog = sim(clock)
    t = Teleop(dog)
    issued = []
    dog.add_listener(issued.append)
    async with dog:
        for _ in range(30):  # ~1 s of auto-repeat at 30 Hz
            t.handle_key(curses.KEY_UP)
            await clock.sleep(1 / 30)
            assert dog.motion is Motion.FORWARD
        assert not [c for c in issued if c.source == "teleop" and c.kind is Motion.STOP]
        t.handle_key(ord(" "))
        assert dog.motion is Motion.STOP
        t.handle_key(ord("d"))
        assert dog.model.state.trick is Trick.DANCE
        t.handle_key(ord("q"))
        assert not t.running


async def test_realtime_sim_moves():
    dog = sim()  # RealClock: model stepped by a background task
    async with dog:
        dog.move(Motion.FORWARD, hold=1.0)
        await asyncio.sleep(0.6)
    assert dog.model.state.x > 1.01
