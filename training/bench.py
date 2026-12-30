"""Measure one real servo in half an hour, and get the numbers for servo.py out of it.

    uv run --with pyserial bench.py COM5            # everything, with questions in between
    uv run bench.py --pretend                       # the same with a simulated servo

You need: one STS3215, its USB adapter, the 12 V supply, a plug-in watt meter that counts Ah (the
kind made for model planes, wired between supply and adapter), a printed arm with a hole 150 mm
from the shaft, bolts, and weights of about 500 and 1000 g. Weigh arm and weights. Bolt the servo
to a table's edge with its shaft level, so the arm can hang and swing half a turn. Keep fingers
away from the arm: at 15 cm it pushes with 2 kg.

What it does, most important first:

1. Held still   The arm pushes against a stop at two force limits. Voltage and current give R.
2. Spinning     Nothing on the horn. Speed and current at three voltages give kt, friction and drag.
3. Moving       The arm swings a weight for five minutes while the meter counts Ah. This checks the
                current of a moving servo, which nobody has published. Heat and battery life rest on it.
4. Starting     How fast it gets up to speed gives the inertia of its own motor and gears.
5. Slow lifts   Up and down with two weights: the difference is what the gears lose.
6. Settings     Writes P with the lock on. You cut the power. It must read the old value again.
                Then it checks that the servo lets go when stuck, and that it brakes with its limit
                at 0, which is how the robot falls (robot/falling.py).

With a spare servo you may lose, find out what the gears take:

    uv run --with pyserial bench.py COM5 --sacrifice

Bolt a steel block where it stops the arm. The servo swings the bare arm into it 500 times each, at
five growing speeds, and turns slowly after every round to feel for damaged teeth. That takes about
half an hour, and is as many hits as 5 to 10 minutes of walking backward, so it finds what breaks
them, not what wears them out over weeks. If it survives its own top speed, it asks you to drop
weights on the arm. Wear glasses, and open the servo at the end:
worn teeth show before they break. Nobody has published what they take. Nothing here measures the
torque of a hit, but the speed at which the shaft is stopped says as much, and the simulation knows
that speed too: GEAR_HITS below.

Overnight, find out how many bends the cables take that move at every step:

    uv run --with pyserial bench.py COM5 --bend

Make the servo's own cable from the wire chosen for them (hardware/model/bending_wire.md), 40 cm long.
Fix two smooth round rods of 6 mm side by side, as far apart as the cable is thick, right in front of
the shaft's middle. The cable goes from the table between the rods to the end of the arm and from there
loosely back to the servo. The arm bends it 90 degrees to the left and to the right, once in two
seconds. When the first of its three wires breaks, the servo stops answering, and that's the number.
What it should be: BENDS below, from hardware/model/wire_life.py.
"""

import argparse
import sys
import time
from dataclasses import dataclass, replace

import numpy as np

from servo import Servo

G = 9.81
STEP = 2 * np.pi / 4096  # rad
# How fast a joint of our robot turns when its gears get their hardest hit, in rad/s, simulated
GEAR_HITS = {"usual": 1.5, "hardest tenth": 3.0}
# Bends over a rod of 6 mm until strands of 0.05 mm break, by the strict curve and by the mild one of wire_life.py
BENDS = 2800, 21000
MIDDLE = 2048  # what the servo calls the angle where the arm hangs down. Here that is 0

# The servo's registers that are used here, with their size in bytes and which bit is the sign.
P, D, MODE, STUCK, SWITCH, ACCELERATION = 21, 22, 33, 36, 40, 41
GOAL, OPEN_LOOP, SPEED, LIMIT, LOCK = 42, 44, 46, 48, 55
ANGLE, DUTY, VOLTS, CELSIUS, AMPS, RAMP = 56, 60, 62, 63, 69, 85
SIGN = {GOAL: 15, ANGLE: 15, OPEN_LOOP: 10, DUTY: 10, AMPS: 15}
WIDE = {GOAL, OPEN_LOOP, SPEED, LIMIT, ANGLE, DUTY, AMPS}


class Slips(RuntimeError):
    """The motor turns and the arm doesn't."""


class RealServo:
    """Talks to the servo through the USB adapter. Feetech's protocol, 1 Mbit/s."""

    pretend = False

    def __init__(self, port: str, number: int = 1):
        import serial

        self.port, self.number = serial.Serial(port, 1_000_000, timeout=0.02), number

    def ask(self, order: int, *what: int, answer: int = 0) -> bytes:
        body = [self.number, len(what) + 2, order, *what]
        for _ in range(3):
            self.port.reset_input_buffer()
            self.port.write(bytes([255, 255, *body, ~sum(body) & 255]))
            back = self.port.read(6 + answer)
            good = len(back) == 6 + answer and back[:2] == b"\xff\xff"
            if good and ~sum(back[2:-1]) & 255 == back[-1]:
                return back[5:-1]
        raise ConnectionError("the servo doesn't answer")

    def read(self, *registers: int) -> list[int]:
        """Several at once, as long as they are close together."""
        first = min(registers)
        last = max(r + (r in WIDE) for r in registers)
        data = self.ask(2, first, last - first + 1, answer=last - first + 1)
        found = []
        for r in registers:
            value = data[r - first] + (data[r - first + 1] << 8 if r in WIDE else 0)
            if r in SIGN and value >> SIGN[r]:
                value = -(value & ((1 << SIGN[r]) - 1))
            found.append(value - MIDDLE if r == ANGLE else value)
        return found

    def write(self, register: int, value: int):
        if register == GOAL:
            value += MIDDLE
        if register in SIGN and value < 0:
            value = -value | 1 << SIGN[register]
        data = [value & 255, value >> 8] if register in WIDE else [value]
        self.ask(3, register, *data)

    def now(self) -> float:
        return time.perf_counter()

    def wait(self, seconds: float):
        time.sleep(seconds)

    def person(self, please: str) -> float:
        """Asks the person at the bench to do or read something."""
        while True:
            answer = input(f"\n>> {please} ").strip().replace(",", ".")
            try:
                return float(answer or 0)
            except ValueError:
                print("A number, or just Enter.")


class PretendServo:
    """A simulated servo behind the same registers, to try all of this without one."""

    pretend = True
    TICK = 0.0005

    def __init__(self, servo: Servo, volts=12.0, seed=0):
        self.servo, self.volts, self.t = servo, volts, 0.0
        self.rng = np.random.default_rng(seed)
        self.angle = self.speed = self.aim = self.duty = self.amps = self.charge = 0.0
        self.torque, self.inertia, self.stop = 0.0, 0.0, None  # of the arm. Zero is hanging down
        self.weakest, self.broken = np.inf, False  # rad/s its teeth can be stopped at
        self.stored = {P: 32, D: 32, MODE: 0, STUCK: 80, ACCELERATION: 0, RAMP: 50, LOCK: 0}
        self.start()

    def start(self):
        self.reg = dict.fromkeys((GOAL, OPEN_LOOP, SPEED, SWITCH), 0) | {LIMIT: 1000} | self.stored
        self.stuck_for, self.let_go = 0.0, False

    def advance(self, seconds: float):
        s, dt = self.servo, self.TICK
        for _ in range(max(1, round(seconds / dt))):
            limit = min(self.reg[LIMIT] / 1000, s.full_duty)
            if self.reg[SWITCH] == 0:
                self.duty = 0.0
            elif self.reg[MODE] == 2:
                self.duty = np.clip(self.reg[OPEN_LOOP] / 1000, -limit, limit)
            else:
                goal = self.reg[GOAL] * STEP
                self.aim += np.clip(goal - self.aim, -s.top_speed * dt, s.top_speed * dt)
                off = round((self.aim - self.angle) / STEP)
                push = (abs(off) - 1) * self.reg[P] / 4000 + s.least_duty if abs(off) > 1 else 0
                self.duty = np.clip(np.sign(off) * push, -limit, limit)
                still = abs(self.speed) < 0.05 and abs(self.duty) > self.reg[STUCK] / 100
                self.stuck_for = self.stuck_for + dt if still else 0.0
                self.let_go = (self.let_go or self.stuck_for > 2.0) and abs(self.duty) > 0.2
                if self.let_go:
                    self.duty = np.clip(self.duty, -0.2, 0.2)
            if self.reg[SWITCH]:
                self.amps = (self.duty * self.volts - s.kt * self.speed) / s.ohms
            else:
                self.amps = 0.0
            load = -self.torque * np.sin(self.angle)
            if self.stop is not None and self.angle > self.stop:
                load -= 400 * (self.angle - self.stop) + 2 * self.speed
                self.broken |= self.speed > self.weakest
            inertia = s.inertia + self.inertia
            slips = self.broken and -1.2 < self.angle < -1.0  # a gap where the teeth were
            free = (0.02 if slips else 1.0) * s.kt * self.amps + load
            hold = s.held_back(load, self.speed) + s.drag * abs(self.speed)
            stop = self.speed * inertia / dt + free
            self.speed += (free - np.sign(stop) * min(abs(stop), hold)) / inertia * dt
            self.angle += self.speed * dt
            self.charge += (self.duty * self.amps + s.idle_amps) * dt
            self.t += dt

    def read(self, *registers):
        self.advance(self.TICK)
        now = {
            ANGLE: round(self.angle / STEP), DUTY: -round(self.duty * 1000), VOLTS: round(self.volts * 10),
            CELSIUS: 30, AMPS: round(abs(self.amps) / 0.0065),
        }
        return [now[r] if r in now else self.reg[r] for r in registers]

    def write(self, register, value):
        self.advance(self.TICK)
        self.reg[register] = value
        if not self.reg[LOCK] and register in self.stored:
            self.stored[register] = value

    def now(self):
        return self.t

    def wait(self, seconds):
        self.advance(seconds)

    # What a person would do and read
    def meter_amps(self) -> float:
        before, start = self.charge, self.t
        self.advance(0.3)
        return round((self.charge - before) / (self.t - start) + self.rng.normal(0, 0.004), 2)

    def meter_ah(self) -> float:
        return round(self.charge / 3600, 3)

    def cut_power(self):
        self.start()

    def hang(self, load=0.0, inertia=0.0, stop=None):
        """Puts another arm on, hanging down."""
        self.torque, self.inertia, self.stop = load, inertia, stop
        self.angle = self.speed = self.aim = 0.0


@dataclass
class Found:
    """What came out, in the units of servo.py."""

    ohms: float = 0.0
    kt: float = 0.0
    friction: float = 0.0
    drag: float = 0.0
    inertia: float = 0.0
    loss: float = 0.0
    loss_square: float = 0.0

    def servo(self) -> Servo:
        return replace(Servo(), start_friction=0.0, **self.__dict__)


class Bench:
    def __init__(self, bus, idle_amps=0.0):
        self.bus, self.idle, self.found = bus, idle_amps, Found()

    # --- Small things

    def set_up(self, p=32, limit=1000, mode=0):
        """The robot's own start-up routine. Motor off, lock on, nothing gets stored."""
        self.bus.write(SWITCH, 0)
        for register, value in ((LOCK, 1), (MODE, mode), (P, p), (D, 0), (RAMP, 0), (ACCELERATION, 0), (SPEED, 0), (LIMIT, limit), (OPEN_LOOP, 0)):
            self.bus.write(register, value)
            assert self.bus.read(register) == [value], f"register {register} didn't take {value}"
        self.bus.write(GOAL, self.bus.read(ANGLE)[0])
        self.bus.write(SWITCH, 1)

    def off(self):
        self.bus.write(SWITCH, 0)

    def amps(self) -> float:
        """What the meter shows, less what the servo and adapter take while doing nothing."""
        if self.bus.pretend:
            return self.bus.meter_amps() - self.idle
        return self.bus.person("A on the meter:") - self.idle

    def volts(self) -> float:
        return float(np.median([self.bus.read(VOLTS)[0] for _ in range(9)])) / 10

    def record(self, seconds: float, move=None) -> np.ndarray:
        """Time, angle in rad and duty as fast as the bus allows. move(t) gives a goal in rad."""
        start, rows, turns, last = self.bus.now(), [], 0, None
        while (t := self.bus.now() - start) < seconds:
            if move:
                self.bus.write(GOAL, round(move(t) / STEP))
            angle, duty, celsius = self.bus.read(ANGLE, DUTY, CELSIUS)
            if last is not None and not self.bus.pretend:
                turns += (last - angle > 2048) - (angle - last > 2048)
            last = angle
            rows.append((t, (angle + 4096 * turns) * STEP, -duty / 1000))
            if celsius >= 65:
                self.off()
                raise RuntimeError("the servo is hot, let it cool down")
        return np.array(rows)

    # --- The measurements

    def held_still(self, limits=(300, 500)):
        """R: a share d of the voltage drives V d / R through the motor, and the supply gives d of that."""
        found = []
        for limit in limits:
            self.set_up(limit=limit)
            self.bus.write(GOAL, self.bus.read(ANGLE)[0] + 600)
            self.bus.wait(0.7)
            found.append((limit / 1000) ** 2 * self.volts() / self.amps())
            self.off()
            self.bus.wait(1.0)
        self.found.ohms = float(np.mean(found))
        return found

    def spinning(self, duties=(300, 600, 900, -300, -600, -900)):
        """kt: what is left of the voltage after I R is the motor's own, and goes with the speed."""
        rows = []
        for duty in duties:
            self.set_up(mode=2)
            self.bus.write(OPEN_LOOP, duty)
            self.bus.wait(0.6)
            t, angle, _ = self.record(0.8).T
            speed = abs(np.polyfit(t, angle, 1)[0])
            share, volts = abs(duty) / 1000, self.volts()
            rows.append((speed, share * volts, self.amps() / share))
            self.off()
            self.bus.wait(0.3)
        speed, volts, amps = np.array(rows).T
        self.found.kt = float(speed @ (volts - amps * self.found.ohms) / (speed @ speed))
        # With kt and R known, voltage and speed give the current better than the meter does.
        torque = self.found.kt * (volts - self.found.kt * speed) / self.found.ohms
        self.found.drag, self.found.friction = (float(x) for x in np.polyfit(speed, torque, 1))
        return rows

    def starting(self, duty=500, tries=6):
        """The inertia: how long it takes to get up to speed with nothing on the horn."""
        times = []
        for i in range(tries):
            self.set_up(mode=2)
            self.bus.write(OPEN_LOOP, duty if i % 2 else -duty)
            t, angle, _ = self.record(0.35).T
            self.off()
            self.bus.wait(0.4)
            angle = np.abs(angle - angle[0])
            late = np.arange(0, 0.012, 0.0005)[:, None, None]
            slow = np.arange(0.004, 0.05, 0.0002)[None, :, None]
            since = np.clip(t - late, 0, None)
            shape = since - slow * (1 - np.exp(-since / slow))
            speed = (shape @ angle) / (shape**2).sum(-1)
            miss = ((speed[..., None] * shape - angle) ** 2).sum(-1)
            times.append(slow.ravel()[np.unravel_index(miss.argmin(), miss.shape)[1]])
        self.found.inertia = float(np.median(times) * (self.found.kt**2 / self.found.ohms + self.found.drag))
        return times

    def slow_lifts(self, loads: list[float], attach) -> None:
        """The gears' losses: what it takes to lift, against what it takes to let down slowly."""
        f, rows = self.found, []
        push = f.kt / f.ohms
        for load in loads:  # N·m of arm and weight when level
            attach(load)
            self.set_up()
            for way in (1, -1):
                begin = self.record(1.5, lambda t, way=way: -way * min(t, 1.5) * 1.0)[-1, 1]
                t, angle, duty = self.record(8.0, lambda t, b=begin, way=way: b + way * 0.35 * t).T
                volts, use = self.volts(), t > 0.8
                motor = push * volts * duty[use] - (f.kt**2 / f.ohms) * 0.35 * way
                rows.append(np.column_stack([motor, angle[use], np.full(use.sum(), load), np.full(use.sum(), way)]))
            self.off()
        motor, angle, load, way = np.concatenate(rows).T

        def fit(zero):
            """The gears hold the arm a bit off where it would hang, so find that angle too."""
            weight = load * np.sin(angle - zero)
            size = np.abs(weight)
            parts = way[:, None] * np.column_stack([np.ones_like(size), size, size**2])
            best, *_ = np.linalg.lstsq(parts, motor - weight, rcond=None)
            return ((parts @ best - motor + weight) ** 2).sum(), best

        zeros = np.radians(np.arange(-12, 12.1, 0.25))
        best = min((fit(zero) for zero in zeros), key=lambda found: found[0])[1]
        self.found.friction = float(best[0] - f.drag * 0.35)
        self.found.loss, self.found.loss_square = float(best[1]), float(best[2])

    def moving(self, load: float, inertia: float, seconds: float) -> tuple[float, float]:
        """A from the supply while it swings a weight, as measured and as servo.py expects."""
        middle, swing, times = 1.4, 0.6, 1.0  # rad, rad, a second

        def move(t):
            return middle * min(t, 1.0) + swing * np.sin(2 * np.pi * times * t)

        self.set_up(p=20)
        self.record(1.0, lambda t: middle * t)
        before = self.bus.meter_ah() if self.bus.pretend else self.bus.person("Ah on the meter:")
        start = self.bus.now()
        self.record(seconds, lambda t: move(t + 1.0))
        took = self.bus.now() - start
        after = self.bus.meter_ah() if self.bus.pretend else self.bus.person("Ah on the meter now:")
        self.off()
        measured = (after - before) * 3600 / took - self.idle

        twin = PretendServo(replace(Servo(), idle_amps=0.0), self.volts())
        twin.torque, twin.inertia = load, inertia
        other = Bench(twin)
        other.set_up(p=20)
        other.record(1.0, lambda t: middle * t)
        before = twin.charge
        began = twin.t
        other.record(6.0, lambda t: move(t + 1.0))
        return measured, (twin.charge - before) / (twin.t - began)

    def settings_survive(self, cut_power) -> bool:
        """P written with the lock on must be gone after a power cut, or writing wears it out."""
        self.off()
        stored = self.bus.read(P)[0]
        self.bus.write(LOCK, 1)
        self.bus.write(P, 21 if stored != 21 else 22)
        cut_power()
        return self.bus.read(P)[0] == stored

    def brakes(self) -> tuple[float, float]:
        """s until the bare shaft stands still, with the limit at 0 and with the torque off."""
        found = []
        for register in (LIMIT, SWITCH):
            self.set_up(mode=2)
            self.bus.write(OPEN_LOOP, 600)
            self.bus.wait(0.4)
            self.bus.write(register, 0)
            t, angle, _ = self.record(0.5).T
            moving = np.abs(angle - angle[-1]) > 0.01
            found.append(float(t[moving].max()) if moving.any() else 0.0)
            self.off()
            self.bus.wait(0.3)
        return found[0], found[1]

    def swing_into(self, duty: int, times: int, back=0.5) -> float:
        """Drives the arm into the block again and again. Returns how fast it was, in rad/s."""
        self.set_up(mode=2)
        self.bus.write(OPEN_LOOP, 300)
        block, speeds = float(self.record(2.0)[-1, 1]), []
        for _ in range(times):
            self.bus.write(OPEN_LOOP, -300)
            start = self.bus.now()
            while self.bus.read(ANGLE)[0] * STEP > block - back:
                if self.bus.now() - start > 5:
                    raise Slips
            self.bus.write(OPEN_LOOP, duty)
            t, angle, _ = self.record(back / 0.7 * 300 / duty).T
            before = (angle < block - 0.03) & (angle > block - 0.25)
            if before.sum() > 3:
                speeds.append(np.polyfit(t[before], angle[before], 1)[0])
        self.off()
        return float(np.median(speeds)) if speeds else 0.0

    def feel_teeth(self, back=2.2) -> float:
        """Turns slowly away from the block. The slowest moment against the usual speed: near 1
        is smooth, near 0 means that the shaft stood still while the motor turned."""
        self.set_up(mode=2)
        self.bus.write(OPEN_LOOP, -220)
        t, angle, _ = self.record(back).T
        self.off()
        grid = np.arange(0.3, t[-1], 0.05)
        speed = -np.diff(np.interp(grid, t, angle)) / 0.05
        usual = np.median(speed)
        return float(speed.min() / usual) if usual > 0.1 else 0.0

    def lets_go(self, stuck: int, limit=800) -> bool:
        """Does it let go by itself when it is stuck?"""
        self.set_up(limit=limit)
        self.bus.write(STUCK, stuck)
        self.bus.write(GOAL, self.bus.read(ANGLE)[0] + 600)
        self.bus.wait(3.0)
        duty = abs(self.bus.read(DUTY)[0])
        self.off()
        return duty < 300


def sacrifice(bench: Bench, please, times=500) -> float | None:
    """Hits its own gears harder and harder until they give. Returns the speed that did it."""
    please("Bare arm on, with room to swing back, and a steel block that stops it.", 0.03, 0.0002, 0.0)
    try:
        bench.swing_into(300, 1)
        smooth = bench.feel_teeth()
    except Slips:
        smooth = 0.0
    if smooth < 0.3:
        print("It doesn't even turn smoothly before the first hit. Is the arm tight on its shaft?")
        return 0.0
    print("In simulation our joints turn this fast at their hardest hits, rad/s:", GEAR_HITS)
    print(f"Before: slowest moment {smooth:.0%} of the usual speed")

    def damaged(how: str) -> bool:
        try:
            bench.swing_into(300, 1)  # back to the block
            now = bench.feel_teeth()
        except Slips:
            now = 0.0
        print(f"{how}: slowest moment {now:.0%}")
        if now < 0.5 * smooth:
            print("Something is damaged. Open it and take pictures.")
        return now < 0.5 * smooth

    for duty in (300, 450, 600, 750, 970):
        speed = bench.swing_into(duty, 1)
        try:
            bench.swing_into(duty, times)
        except Slips:
            pass  # damaged() will notice
        if damaged(f"{times} hits at {speed:.1f} rad/s"):
            return speed
    if not bench.bus.pretend:
        for kg, cm in ((0.5, 20), (0.5, 40), (1.0, 40), (1.0, 80)):
            bench.bus.person(f"Arm level, block below it. Drop {kg} kg on it, 100 mm out, from {cm} cm, ten times. Then Enter.")
            speed = kg * np.sqrt(2 * G * cm / 100) * 0.1 / (kg * 0.01 + Servo.inertia)
            bench.bus.person("Weight away, arm free, block back in its first place. Then Enter.")
            if damaged(f"Thrown to about {speed:.1f} rad/s (calculated)"):
                return speed
    print("Still smooth. Open it and look at the teeth.")
    return None


def bend(bench: Bench, times: int = 40_000, every: float = 2.0) -> int | None:
    """Bends its own cable to the left and to the right until it doesn't answer any more. Returns after how many bends."""
    bus = bench.bus
    bench.set_up()
    bus.write(SPEED, 2600)  # steps a second: half a turn in 0.8 s, softer than at full speed
    for done in range(times):
        try:
            for side in (1, -1):
                bus.write(GOAL, side * 1024)  # a quarter turn
                bus.wait(every / 2)
                if abs(bus.read(ANGLE)[0] - side * 1024) > 200:
                    raise RuntimeError(f"The arm doesn't get to its side after {done} bends. Does something hold it?")
        except ConnectionError:
            print(f"The cable broke after {done} bends. We calculate with {BENDS[0]}, and with {BENDS[1]} at best.")
            return done
        if done % 500 == 499:
            print(f"{done + 1} bends, still whole", flush=True)
    print(f"Still whole after {times} bends.")
    return None


def report(found: Found, moving: tuple[float, float] | None):
    ours = Servo()
    print("\n                  this servo   servo.py")
    for name in ("ohms", "kt", "friction", "drag", "inertia", "loss", "loss_square"):
        print(f"  {name:14} {getattr(found, name):10.4f} {getattr(ours, name):10.4f}")
    if moving:
        print(f"\nSwinging a weight it took {moving[0]:.2f} A. servo.py expects {moving[1]:.2f} A.")
        print("Within 15 %: believe the heat and battery numbers. Further off: tell the board's designer.")
    print("\nTo use these, add them to our_robot.toml under [servo.measured].")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("port", nargs="?", help="of the USB adapter, like COM5 or /dev/ttyACM0")
    parser.add_argument("--number", type=int, default=1, help="of the servo, 1 when new")
    parser.add_argument("--arm", type=float, default=20, help="g of the bare arm")
    parser.add_argument("--weights", type=float, nargs=2, default=(500, 1000), help="g, with their bolts")
    parser.add_argument("--reach", type=float, default=150, help="mm from the shaft to the weight")
    parser.add_argument("--pretend", action="store_true", help="use a simulated servo")
    parser.add_argument("--sacrifice", action="store_true", help="hit its gears until they give")
    parser.add_argument("--bend", action="store_true", help="bend its own cable until it breaks")
    args = parser.parse_args()
    if not (args.port or args.pretend):
        parser.error("which port? Or try --pretend")
    reach = args.reach / 1000
    loads = [(g + args.arm / 2) / 1000 * G * reach for g in args.weights]
    inertias = [(g + args.arm / 3) / 1000 * reach**2 for g in args.weights]

    if args.pretend:
        bus = PretendServo(replace(Servo(), kt=2.4, ohms=3.8, friction=0.17, loss=0.26, inertia=0.026))
        bench = Bench(bus, idle_amps=0.03)
    else:
        bus = RealServo(args.port, args.number)
        most, model = bus.read(14)[0], bus.read(3)[0]
        print(f"Model {model}, {bench_volts(bus):.1f} V, stored for up to {most / 10:.1f} V")
        if most < 130:
            sys.exit("This one is stored for less than 13 V. It is a 7.4 V servo: don't use it on 12 V.")
        bench = Bench(bus, bus.person("Nothing moving. A on the meter:"))

    def please(text: str, *arm, hangs=True):
        bench.off()
        if args.pretend:
            bus.hang(*arm)
            return
        bus.person(text + " Then Enter.")
        if hangs:
            bus.write(LOCK, 1)
            bus.write(SWITCH, 128)  # "you are in the middle now", kept until the power goes
            bus.wait(0.1)

    if args.bend:
        please("Arm on, the cable between the rods and straight.", 0.03, 0.0002)
        bend(bench, 5 if args.pretend else 40_000)
        return
    if args.sacrifice:
        if args.pretend:
            bus.weakest = 3.5
        sacrifice(bench, please, times=5 if args.pretend else 500)
        return

    against_stop = "Bare arm on, resting against something solid that stops it from turning up."
    please(against_stop, 0.03, 0.0002, 0.05)
    print("R from each:", np.round(bench.held_still(), 2))
    please("Arm off, only the horn.")
    bench.spinning()
    print("s until it stands still, with the limit at 0 and with the torque off:", bench.brakes())
    print("Times to get up to speed, ms:", np.round(np.array(bench.starting()) * 1000, 1))
    free = "hanging straight down, with room to swing up on both sides."
    please(f"Arm on with {args.weights[1]:.0f} g, {free}", loads[1], inertias[1])
    moving = bench.moving(loads[1], inertias[1], 40 if args.pretend else 300)

    def swap(load):
        i = loads.index(load)
        please(f"{args.weights[i]:.0f} g on, {free}", load, inertias[i])

    bench.slow_lifts(loads[::-1], swap)
    please(against_stop, 0.03, 0.0002, 0.05)
    print("Lets go when stuck, with register 36 at 80:", bench.lets_go(80), "and at 50:", bench.lets_go(50))
    kept = bench.settings_survive(
        bus.cut_power if args.pretend else lambda: bus.person("Unplug the 12 V, count to five, plug it in. Then Enter.")
    )
    print("P written with the lock on is gone after a power cut:", kept)
    report(bench.found, moving)


def bench_volts(bus) -> float:
    return bus.read(VOLTS)[0] / 10


if __name__ == "__main__":
    main()
