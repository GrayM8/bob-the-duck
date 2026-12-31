"""A pretend motion sensor behind the same two wires as the real one, for tests without one.

It answers like ST's driver says that the LSM6DSV16X does. feel(turning, down) is what happens to the body.
"""

import numpy as np

import motion_sensor as real

BYTE = 9 / 400_000  # s on the wire


class PretendSensor:
    def __init__(self, time):
        self.time = time
        self.axes = real.axes()
        self.turning, self.down = np.zeros(3), np.array([0.0, 0.0, -1.0])
        self.shake = np.zeros(3)  # g, on top of its weight
        self.noise = np.random.default_rng(0)
        self.gravity_is = -1  # -1: its "gravity" points up, like what it weighs. Nobody has looked yet
        self.gone = False  # its plug is off
        self.holds = 0  # clock pulses until it lets go of the wire
        self.stuck = False  # says the same all the time
        self.garbage = 0.0  # share of answers with a wrong bit
        self.power_on()

    def power_on(self):
        self.now = {real.WHO_AM_I: real.ITS_NAME}
        self.behind = {real.FUSION_RATE: 0x5B}  # the registers behind FUNCTIONS
        self.since, self.frozen = self.time(), None

    def feel(self, turning, down):
        self.turning, self.down = np.array(turning, float), np.array(down, float)

    # --- The two wires

    def there(self):
        if self.gone or self.holds:
            raise OSError("Remote I/O error")

    def free(self) -> bool:
        self.holds = max(0, self.holds - 9)
        return True

    def write(self, register: int, value: int):
        self.there()
        self.time.sleep(3 * BYTE)
        if register == real.CTRL_COMMON and value & 1:
            self.power_on()
        elif self.now.get(real.FUNCTIONS) and register != real.FUNCTIONS:
            self.behind[register] = value
        else:
            self.now[register] = value

    def read(self, register: int, count: int) -> bytes:
        self.there()
        self.time.sleep((3 + count) * BYTE)  # its address twice, and the register
        if self.now.get(real.FUNCTIONS):
            answer = bytes(self.behind.get(register + k, 0) for k in range(count))
        elif register == real.FIFO_COUNT:
            answer = self.outputs()
            assert len(answer) == count
        elif register == real.FIFO_TAG:
            assert count % 7 == 0
            answer = b"".join(self.word() for _ in range(count // 7))
        else:
            answer = bytes(self.now.get(register + k, 0) for k in range(count))
        if self.noise.random() < self.garbage:
            k = self.noise.integers(len(answer))
            answer = answer[:k] + bytes([answer[k] ^ 1 << self.noise.integers(8)]) + answer[k + 1 :]
        return answer

    # --- What it feels

    def running(self) -> bool:
        ready = self.now.get(real.CTRL_GYRO) == 0x07 and self.now.get(real.CTRL_ACCEL) == 0x07 and self.now.get(real.FIFO_MODE) == 0x06
        return ready and self.behind.get(real.FUSION_ON, 0) & 2 and self.behind.get(real.FUSION_TO_FIFO, 0) & 0x10 and self.behind[real.FUSION_RATE] == 0x63

    def steps(self, body: np.ndarray, size: float, noise: float) -> bytes:
        """From the body's axes into its own, in its own steps."""
        value = np.round((self.axes.T @ body) / size + self.noise.normal(0, noise, 3))
        return np.clip(value, -32768, 32767).astype("<i2").tobytes()

    def outputs(self) -> bytes:
        waiting = min(int((self.time() - self.since) * real.RATE), 511) if self.running() and not self.stuck else 0
        gyro = self.steps(self.turning, real.DPS, 0.8)
        accel = self.steps(-self.down + self.shake, real.G, 2.5)
        if self.stuck:
            self.frozen = self.frozen or gyro + accel
            gyro, accel = self.frozen[:6], self.frozen[6:]
        return bytes([waiting & 255, waiting >> 8, 0, 0, 0, 0, 0]) + gyro + accel

    def word(self) -> bytes:
        if self.time() - self.since < 1 / real.RATE:
            return bytes(7)  # its list is empty
        self.since += 1 / real.RATE
        return bytes([real.GRAVITY << 3]) + self.steps(self.gravity_is * self.down, real.GRAVITY_G, 1.0)
