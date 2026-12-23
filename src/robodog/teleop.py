"""Keyboard teleoperation in the terminal (curses): drive the dog like with its remote.

Terminals report key presses but not key releases, so arrows *latch*: press ↑ and the dog
keeps walking until you press Space (stop) or another arrow. While a motion is latched, this
UI renews the driver's deadman every 0.2 s; if the UI hangs or crashes, the dog stops anyway.

Holding a key down makes the terminal *auto-repeat* it (~30 presses/s after a ~0.5 s delay).
Those repeats must not change anything: an earlier version treated "same arrow again" as stop,
so holding ↑ toggled walk/stop/walk and the dog moved in short bursts (owner report,
2026-12-23, on a hardwood floor). Now a repeated arrow just keeps the motion going. For true
hold-to-drive (stop the moment you let go), use the web dashboard: browsers report key
releases.

For the simulator it also draws a top-down map of the room.
"""

from __future__ import annotations

import asyncio
import curses
import math

from robodog.dog.commands import Motion, Trick
from robodog.dog.driver import DogDriver

ARROWS = {
    curses.KEY_UP: Motion.FORWARD,
    curses.KEY_DOWN: Motion.BACKWARD,
    curses.KEY_LEFT: Motion.TURN_LEFT,
    curses.KEY_RIGHT: Motion.TURN_RIGHT,
}

TRICK_KEYS: dict[str, Trick] = {
    "d": Trick.DANCE,
    "s": Trick.SWIM,
    "p": Trick.PATROL,
    "u": Trick.URINATE,
    "g": Trick.GREET,
    "c": Trick.COQUETRY,
    "b": Trick.BLESSING,
    "k": Trick.KUNGFU,
    "i": Trick.SIT_DOWN,
    "l": Trick.GET_DOWN,
    "h": Trick.HANDSTAND,
    "o": Trick.PUSH_UP,
    "m": Trick.MUSIC,
    "t": Trick.STUDY,
    "a": Trick.AI,
    "f": Trick.LIGHT,
}

HELP = [
    "arrows: walk / turn (keeps going)   space: STOP   q: quit",
    "  ".join(f"{k}:{t.value}" for k, t in list(TRICK_KEYS.items())[:8]),
    "  ".join(f"{k}:{t.value}" for k, t in list(TRICK_KEYS.items())[8:]),
]

HEADING_GLYPHS = ">/^\\</v\\"  # 8 directions, counter-clockwise from +x


class Teleop:
    def __init__(self, dog: DogDriver, renew: float = 0.2) -> None:
        self.dog = dog
        self.renew = renew
        self.latched: Motion = Motion.STOP
        self.last = "connected"
        self.running = True

    def handle_key(self, key: int) -> None:
        """Pure key handling (unit-tested without a terminal)."""
        if key in (ord("q"), 27):  # q or Esc
            self.latched = Motion.STOP
            self.dog.stop(source="teleop")
            self.running = False
        elif key == ord(" "):
            self.latched = Motion.STOP
            self.dog.stop(source="teleop")
            self.last = "stop"
        elif key in ARROWS:
            # A repeat of the latched arrow (keyboard auto-repeat) just renews the motion.
            motion = ARROWS[key]
            self.latched = motion
            self.dog.move(motion, source="teleop")
            self.last = motion.value
        elif 0 <= key < 256 and chr(key) in TRICK_KEYS:
            self.latched = Motion.STOP
            trick = TRICK_KEYS[chr(key)]
            self.dog.trick(trick, source="teleop")
            self.last = trick.value

    def heartbeat(self) -> None:
        # The driver may have stopped on its own (deadman); only renew if it's still moving.
        if self.latched is not Motion.STOP and self.dog.motion is self.latched:
            self.dog.move(self.latched, source="teleop")
        elif self.dog.motion is Motion.STOP:
            self.latched = Motion.STOP

    async def run(self, scr: curses.window) -> None:
        curses.curs_set(0)
        scr.nodelay(True)
        scr.keypad(True)
        last_beat = 0.0
        loop = asyncio.get_running_loop()
        while self.running:
            while (key := scr.getch()) != -1:
                self.handle_key(key)
            now = loop.time()
            if now - last_beat >= self.renew:
                self.heartbeat()
                last_beat = now
            self.draw(scr)
            await asyncio.sleep(0.03)

    # ---------------------------------------------------------------- drawing
    def draw(self, scr: curses.window) -> None:
        scr.erase()
        h, w = scr.getmaxyx()
        lines = [
            f"robodog teleop [{self.dog.name}]   motion: {self.dog.motion.value:<10} "
            f"last: {self.last}",
            *HELP,
        ]
        model = getattr(self.dog, "model", None)
        if model is not None:
            s = model.state
            busy = f"  trick: {s.trick.value}" if s.trick else ""
            bump = "  BUMP!" if s.bumped else ""
            lines.append(
                f"pose x={s.x:5.2f} m  y={s.y:5.2f} m  heading={math.degrees(s.heading):6.1f} deg"
                f"{busy}{bump}"
            )
        for i, line in enumerate(lines):
            if i < h:
                scr.addnstr(i, 0, line, w - 1)
        if model is not None:
            self.draw_map(scr, model, top=len(lines) + 1)
        scr.refresh()

    @staticmethod
    def draw_map(scr: curses.window, model, top: int) -> None:
        h, w = scr.getmaxyx()
        world = model.world
        rows = max(5, min(h - top - 1, 24))
        cols = max(10, min(w - 1, rows * 2 * int(world.width / world.height + 0.5)))
        for r in range(rows):
            y = world.height * (1 - (r + 0.5) / rows)
            chars = []
            for c in range(cols):
                x = world.width * (c + 0.5) / cols
                hit = any(o.distance(x, y) == 0 for o in world.obstacles)
                chars.append("#" if hit else ".")
            if top + r < h:
                scr.addnstr(top + r, 0, "".join(chars), w - 1)
        s = model.state
        c = int(s.x / world.width * cols)
        r = int((1 - s.y / world.height) * rows)
        octant = int(((s.heading + math.pi / 8) % (2 * math.pi)) / (math.pi / 4)) % 8
        if 0 <= r < rows and 0 <= c < cols and top + r < h and c < w - 1:
            scr.addch(top + r, c, HEADING_GLYPHS[octant], curses.A_BOLD)


async def run_teleop(dog: DogDriver) -> None:
    scr = curses.initscr()
    curses.noecho()
    curses.cbreak()
    try:
        async with dog:  # Stop on connect and on exit, whatever happens
            await Teleop(dog).run(scr)
    finally:
        curses.nocbreak()
        scr.keypad(False)
        curses.echo()
        curses.endwin()
