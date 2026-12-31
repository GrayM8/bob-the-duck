"""Pretend servos behind a pretend serial port, for testing servos.py and servo_numbers.py without real ones.

They answer like the documents say that STS3215 and SCS0009 do, and do wrong what real ones do wrong: they forget
their settings without power, turn their force on by themselves when they hear a goal, garble their answers, lose bytes,
or have the same number as another. Where nobody knows what a real one does, this takes the nastier way. It can't show
that real ones are the same.
"""

import random

BYTE = 10 / 1_000_000  # s
STORED = [*range(40), *range(80, 87)]  # registers that survive without power
FAST = 3200  # steps in a second


class PretendTime:
    """A clock that only goes on when somebody waits."""

    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float):
        self.now += max(seconds, 0.0)


class PretendServo:
    def __init__(self, number: int = 1, kind: str = "STS3215", steps: int = 2048, volts: float = 12.0):
        self.kind, self.at, self.volts, self.celsius = kind, float(steps), volts, 25
        self.order = "little" if kind == "STS3215" else "big"
        self.stored = bytearray(128)
        self.store(5, number)
        self.store(8, 1)
        if kind == "STS3215":
            self.lock = 55
            for register, value in {3: 9, 4: 3, 18: 12, 21: 32, 22: 32, 24: 16, 26: 1, 27: 1, 34: 20, 35: 200, 36: 80, 85: 50}.items():
                self.store(register, value)
            self.store(11, 4095, 2)
        else:
            self.lock = 48
            for register, value in {3: 5, 4: 4, 37: 20, 38: 200, 39: 80}.items():
                self.store(register, value)
            self.store(9, 20, 2)
            self.store(11, 1003, 2)
        self.store(16, 1000, 2)
        self.unplugged = self.mute = False
        self.trouble = 0  # its error bits
        self.stuck = False  # something holds its shaft
        self.speed_unit = 1  # steps/s for each count of its speed. Some say it can be 50
        self.moving = 0.0  # steps/s
        self.jerks = []  # how far away its goal was in steps, and with which force, whenever its force went on
        self.wrong_orders = []  # what it should never have been told
        self.start()

    def store(self, register: int, value: int, size: int = 1):
        self.stored[register : register + size] = value.to_bytes(size, self.order)

    def start(self):
        """It gets power."""
        self.now = bytearray(128)
        for register in STORED:
            self.now[register] = self.stored[register]
        self.now[self.lock] = 1
        if self.kind == "STS3215":
            self.now[48:50] = self.stored[16:18]
        self.live = True

    @property
    def number(self) -> int:
        return self.now[5]

    def get(self, register: int, size: int = 2) -> int:
        return int.from_bytes(self.now[register : register + size], self.order)

    def go_on(self, seconds: float):
        before = self.at
        limit = self.get(48) if self.kind == "STS3215" else self.get(16)
        if self.live and self.now[40] == 1 and limit and not self.stuck:
            goal = min(max(self.get(42), self.get(9)), self.get(11))
            speed = self.get(46) or FAST
            self.at += min(max(goal - self.at, -speed * seconds), speed * seconds)
        if seconds:
            self.moving = (self.at - before) / seconds

    def read(self, register: int, size: int) -> bytes:
        load = 200 if self.now[40] == 1 else 0
        speed = round(abs(self.moving) / self.speed_unit) | (self.moving < 0) << 15
        for at, value, long in ((56, round(self.at), 2), (58, speed, 2), (60, load, 2), (62, round(self.volts * 10), 1), (63, self.celsius, 1), (65, self.trouble, 1), (69, load // 4, 2)):
            self.now[at : at + long] = value.to_bytes(long, self.order)
        return bytes(self.now[register : register + size])

    def write(self, register: int, values: bytes):
        hears_goal = register <= 42 < register + len(values)
        was_on, lock = self.now[40] == 1, self.now[self.lock]
        for k, value in enumerate(values):
            self.now[register + k] = value
            if not lock and register + k in STORED:
                self.stored[register + k] = value
        if hears_goal:
            self.now[40] = 1
        if self.now[40] == 1 and not was_on:
            force = self.get(48) if self.kind == "STS3215" else self.get(16)
            self.jerks.append((abs(self.get(42) - self.at), force))


class PretendBoard:
    """The power board: power only while there are messages."""

    def __init__(self, rises: float = 0.4, holds: float = 0.5):
        self.rises, self.holds = rises, holds
        self.first = self.last = None
        self.battery = True

    def hears(self, now: float):
        if not self.live(now) and (self.last is None or now - self.last > self.holds):
            self.first = now
        self.last = now

    def live(self, now: float) -> bool:
        return self.battery and self.last is not None and now - self.last <= self.holds and now - self.first >= self.rises


class PretendPort:
    """Looks like a serial.Serial. Without a board the servos always have power."""

    def __init__(self, servos: list[PretendServo], time: PretendTime, board: PretendBoard | None = None, timeout=0.002):
        self.servos, self.time, self.board, self.timeout = servos, time, board, timeout
        self.echo = False  # sends back what it was told
        self.lose, self.garble = 0.0, 0.0  # share of bytes that get lost, and of answers with a wrong bit
        self.dice = random.Random(0)
        self.coming: list[tuple[float, int]] = []  # bytes on their way, and when they arrive
        self.seen = self.free = 0.0  # when it last looked at the servos, and when the wire is free again
        self.messages = 0
        self.unpowered = 0  # messages other than a question that went out while no servo had power
        for servo in servos:
            servo.live = board is None

    def go_on(self):
        now = self.time.now
        for servo in self.servos:
            live = (self.board is None or self.board.live(now)) and not servo.unplugged
            if live and not servo.live:
                servo.start()
            servo.live = live
            servo.go_on(now - self.seen)
        self.seen = now

    # --- What serial.Serial can do

    def reset_input_buffer(self):
        self.coming = [(when, byte) for when, byte in self.coming if when > self.time.now]

    def write(self, said: bytes):
        self.go_on()
        self.messages += 1
        if self.board:
            self.board.hears(self.time.now)
        start = max(self.time.now, self.free)
        at = self.free = start + len(said) * BYTE
        assert said[:2] == b"\xff\xff" and said[3] == len(said) - 4 and ~sum(said[2:-1]) & 255 == said[-1], said.hex(" ")
        assert len(said) < 128
        number, order, values = said[2], said[4], said[5:-1]
        self.unpowered += order != 2 and not any(servo.live for servo in self.servos)
        if self.echo:
            self.send(said, start)
        heard = [servo for servo in self.servos if servo.live and number in (servo.number, 0xFE)]
        if order == 2:
            self.answer([servo for servo in heard if number != 0xFE], at, values[0], values[1])
        elif order == 3:
            for servo in heard:
                servo.write(values[0], values[1:])
            self.answer([servo for servo in heard if number != 0xFE], at, 0, 0, number)
        elif order == 0x82:
            for asked in values[2:]:  # one after the other, and a missing one leaves a gap
                at = self.answer([servo for servo in heard if servo.number == asked], at, values[0], values[1])
        elif order == 0x83:
            register, size, rest = values[0], values[1], values[2:]
            for k in range(0, len(rest), size + 1):
                for servo in heard:
                    if servo.number == rest[k]:
                        servo.write(register, rest[k + 1 : k + 1 + size])

    def answer(self, servos: list[PretendServo], at: float, register: int, size: int, number=None) -> float:
        said = None
        for servo in servos:
            if servo.mute:
                continue
            body = bytes([number or servo.number, size + 2, servo.trouble]) + servo.read(register, size)
            one = b"\xff\xff" + body + bytes([~sum(body) & 255])
            said = one if said is None else bytes(a & b for a, b in zip(said, one, strict=True))  # both at once
        if said is None:
            return at + (size + 6) * BYTE
        if self.dice.random() < self.garble:
            k = self.dice.randrange(5, len(said))
            said = said[:k] + bytes([said[k] ^ 1 << self.dice.randrange(8)]) + said[k + 1 :]
        return self.send(said, at + 0.00005)

    def send(self, said: bytes, at: float) -> float:
        for byte in said:
            at += BYTE
            if self.dice.random() >= self.lose:
                self.coming.append((at, byte))
        self.free = max(self.free, at)
        self.coming.sort(key=lambda one: one[0])
        return at

    def read(self, size: int) -> bytes:
        end = self.time.now + self.timeout
        got = [one for one in self.coming if one[0] <= end][:size]
        self.coming = self.coming[len(got) :]
        self.time.now = max(self.time.now, got[-1][0]) if len(got) == size else end
        self.go_on()
        return bytes(byte for _, byte in got)
