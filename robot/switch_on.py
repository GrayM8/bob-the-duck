"""The first switch-on, and every time you want to see his servos without the rest of him: uv run switch_on.py

Hang him on a strap so that his feet touch nothing, with a hand at the key on his back. It wakes all 14 servos up
like the robot does, holds every joint where it is, and shows what they say. Ctrl+C lets go.

    uv run switch_on.py            # hold still
    uv run switch_on.py --stand    # then move slowly into the pose he stands in: does it look like the picture?

To see that he lets go when the program hangs, freeze it from a second window with the number it shows:
kill -STOP 1234, and two seconds later kill -CONT 1234.
"""

import argparse
import os
import time

from servo_watch import SLOWLY, Heard
from servos import JOINTS, PORT, STAND, Servos, open_port

TICK = 0.02  # s
SHOW_EVERY = 2.0  # s
GENTLY = SLOWLY / 4  # rad/s


class SwitchOn:
    def __init__(self, servos: Servos, stand: bool):
        self.servos, self.stand = servos, stand
        self.heard = Heard(False, dict.fromkeys(JOINTS))
        self.goals: dict[str, float] = {}
        self.said = ""

    def round(self):
        do = self.servos.watch.step(self.servos.clock(), self.heard)
        if do.hold:
            self.goals = dict(do.hold)
        elif do.ready and self.stand:
            for joint, goal in STAND.items():
                off = goal - self.goals[joint]
                self.goals[joint] += min(max(off, -GENTLY * TICK), GENTLY * TICK)
        self.heard = self.servos.round(do, self.goals)
        if self.servos.watch.doing == "gave up":
            raise SystemExit("The servos get no power. Check the battery's plug, the key and the fuse, then start this again.")
        now = do.problem or do.warning or ("All 14 are up." if do.ready else "Waking them up.")
        if now != self.said:
            self.said = now
            print(now, flush=True)
        return do

    def show(self) -> str:
        there = {joint: reading for joint, reading in self.servos.readings.items() if reading}
        if not there:
            return "No servo answers."
        hot = max(there, key=lambda joint: there[joint].celsius)
        amps = sum(reading.from_battery for reading in there.values())
        volts = max(reading.volts for reading in there.values())
        return (
            f"{len(there)} of 14 answer, {volts:.1f} V, about {amps:.1f} A in all. "
            f"Warmest: {hot.replace('_', ' ')}, {there[hot].celsius:.0f} °C."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stand", action="store_true", help="move slowly into the pose he stands in")
    parser.add_argument("--port", default=PORT, help=f"where the servos are, {PORT} on the robot")
    options = parser.parse_args()
    servos = Servos(open_port(options.port))
    switch_on = SwitchOn(servos, options.stand)
    print(f"This program is number {os.getpid()}. Ctrl+C lets go.", flush=True)
    due = shown = time.monotonic()
    try:
        while True:
            switch_on.round()
            if time.monotonic() - shown > SHOW_EVERY:
                shown = time.monotonic()
                print(switch_on.show(), flush=True)
            due = max(due + TICK, time.monotonic() - TICK)
            time.sleep(max(0.0, due - time.monotonic()))
    except KeyboardInterrupt:
        print("Letting go.")
    finally:
        servos.stop()


if __name__ == "__main__":
    main()
