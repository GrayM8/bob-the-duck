"""Messages to Feetech's servos and back, over one wire that all of them share.

A message is FF FF, the servo's number, how many bytes follow, the order, its values and a checksum. An answer looks
the same, with the servo's error bits in place of the order. Values start at a register, the servo's numbered memory.

Keep messages below 128 bytes. By an open rewrite of the STS3215's program that is all it can remember before it looks
(https://github.com/0o8o0-blip/sts3215-firmware). The same program answers a question for many servos in fixed turns, so
one that is missing leaves a gap and holds up nobody.

The two kinds of servos on this robot differ in one nasty way: STS3215 put the low byte of a number first, SCS0009 the
high byte. So never put both on one wire. What is in the registers: servo_settings.toml.
"""

import time
from collections import Counter

START = b"\xff\xff"
READ, WRITE, READ_MANY, WRITE_MANY = 2, 3, 0x82, 0x83
ALL = 0xFE  # the number that every servo listens to, and none answers
LONGEST = 0.03  # s that anybody may babble


class TooLate(Exception):
    """This message didn't go out, because its time was over. See may_send() in servo_watch.py."""


class NoAnswer(Exception):
    """Nothing came back, or only rubbish."""


def checksum(body: bytes) -> int:
    return ~sum(body) & 255


def message(number: int, order: int, values: bytes) -> bytes:
    body = bytes([number, len(values) + 2, order]) + values
    return START + body + bytes([checksum(body)])


def pick(heard: bytes, wanted: dict[int, int]) -> tuple[dict[int, tuple[int, bytes]], set[int], int]:
    """Finds answers between all kinds of rubbish. wanted: how many values each servo should send.
    Returns the error bits and values by servo, the servos whose answer was garbled, and how many bytes came after
    the last good answer."""
    found, garbled, at, done = {}, set(), 0, 0
    while at + 6 <= len(heard):
        number, long = heard[at + 2], heard[at + 3]
        if heard[at : at + 2] != START or wanted.get(number, -9) + 2 != long:
            at += 1
            continue
        end = at + 4 + long
        if end <= len(heard) and checksum(heard[at + 2 : end - 1]) == heard[end - 1]:
            found[number] = heard[at + 4], bytes(heard[at + 5 : end - 1])
            at = done = end
        else:
            garbled.add(number)
            at += 1
    return found, garbled - set(found), len(heard) - done


class Bus:
    def __init__(self, port, may_send=lambda: True, high_first=False, clock=time.monotonic):
        """port: a serial.Serial with 1,000,000 baud, or a PretendPort. After as much silence as its timeout, nobody
        else is taken to answer.
        may_send: asked before every single message. high_first: for the SCS0009."""
        self.port, self.may_send, self.clock = port, may_send, clock
        self.order = "big" if high_first else "little"
        self.said = b""  # since it last listened
        self.asked, self.silent, self.garbled = Counter(), Counter(), Counter()  # answers by servo, for the log

    # --- Numbers

    def pack(self, value: int, size: int, sign: int | None = None) -> bytes:
        """sign: the bit that says that a number is below 0."""
        if sign is not None and value < 0:
            value = -value | 1 << sign
        return value.to_bytes(size, self.order)

    def unpack(self, values: bytes, sign: int | None = None) -> int:
        value = int.from_bytes(values, self.order)
        return -(value & (1 << sign) - 1) if sign is not None and value >> sign & 1 else value

    # --- Messages

    def say(self, what: bytes):
        if not self.may_send():
            raise TooLate
        if not self.said:
            self.port.reset_input_buffer()
        self.port.write(what)
        self.said += what

    def hear(self, wanted: dict[int, int]) -> dict[int, tuple[int, bytes]]:
        """Waits until all of them have answered, or it has taken too long. An adapter may also send back what we
        said ourselves, and that can look just like an answer."""
        heard, found, garbled, begun, end = b"", {}, set(), 0, self.clock() + LONGEST
        while len(found) < len(wanted) and self.clock() < end:
            missing = sum(6 + wanted[number] for number in wanted if number not in found)
            new = self.port.read(max(missing - begun, 1))
            if not new:
                break
            heard += new
            found, garbled, begun = pick(heard.removeprefix(self.said), wanted)
        self.said = b""
        self.asked.update(list(wanted))
        self.garbled.update(garbled)
        self.silent.update(number for number in wanted if number not in found and number not in garbled)
        return found

    def read(self, number: int, register: int, size: int) -> bytes:
        self.say(message(number, READ, bytes([register, size])))
        if number not in (found := self.hear({number: size})):
            raise NoAnswer(f"No answer from servo {number}.")
        return found[number][1]

    def write(self, number: int, register: int, values: bytes):
        """To one servo, and waits until it says that it got it."""
        self.say(message(number, WRITE, bytes([register]) + values))
        if number not in self.hear({number: 0}):
            raise NoAnswer(f"Servo {number} doesn't say that it got it.")

    def read_many(self, numbers: list[int], register: int, size: int) -> dict[int, tuple[int, bytes]]:
        """The same registers of several servos, with one question. They answer one after the other. Error bits and
        values, only of those that did. SCS0009 can't do this."""
        self.say(message(ALL, READ_MANY, bytes([register, size, *numbers])))
        return self.hear(dict.fromkeys(numbers, size))

    def write_many(self, register: int, values: dict[int, bytes]):
        """To several servos in one message, the same registers in each. Nobody answers."""
        if values:
            size = len(next(iter(values.values())))
            each = b"".join(bytes([number]) + value for number, value in values.items())
            self.say(message(ALL, WRITE_MANY, bytes([register, size]) + each))
