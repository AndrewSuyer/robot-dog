"""The demo show runs start to finish in the simulator and always ends stopped."""

from robodog.clock import SimClock
from robodog.demo.show import SHOW, perform
from robodog.dog.commands import Motion, Trick
from robodog.sim.dog_model import DogModel
from robodog.sim.sim_dog import SimDog


async def run(walk: bool):
    clock = SimClock()
    dog = SimDog(model=DogModel(), clock=clock)
    issued, said = [], []
    dog.add_listener(issued.append)
    async with dog:
        done = await perform(dog, clock, walk=walk, say=said.append)
        assert dog.motion is Motion.STOP
    return dog, done, [c for c in issued if c.source == "show"], said


async def test_full_show_walks_and_ends_stopped():
    dog, done, cmds, said = await run(walk=True)
    assert done == SHOW
    assert cmds[-1].kind is Motion.STOP
    assert any(c.kind is Trick.DANCE for c in cmds)
    s = dog.model.state
    assert abs(s.x - DogModel().state.x) + abs(s.y - DogModel().state.y) > 0.1  # it walked
    assert said[-1].startswith("The end")


async def test_no_walk_show_never_moves():
    _, done, cmds, _ = await run(walk=False)
    assert all(not s.walks for s in done)
    assert not [c for c in cmds if c.kind in (Motion.FORWARD, Motion.TURN_LEFT, Motion.TURN_RIGHT)]


def test_only_confirmed_commands_and_short_walks():
    confirmed = {Trick.LIGHT, Trick.GREET, Trick.SIT_DOWN, Trick.DANCE, Trick.PUSH_UP}
    for s in SHOW:
        assert s.trick is None or s.trick in confirmed
        if s.motion is not None:
            assert s.walks and s.seconds <= 3
