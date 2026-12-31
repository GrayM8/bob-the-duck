"""How long the real robot's program thinks in every round, on this computer: uv run round_time.py

It runs the real loop against simulated hardware for a minute, most of it walking, and leaves out what the simulated
hardware needs. The bytes on the wires come on top. That part is calculated, from how many there are. Both together have
to fit into 20 ms. It also runs on the robot's own computer, which is the only place where the numbers really count.
"""

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import time

import numpy as np

from control import Control
from hardware import RealRobot
from motion_sensor import MotionSensor
from pretend_robot import Hardware


class Watch:
    """Adds up how long some calls take."""

    def __init__(self):
        self.took = {}

    def on(self, name: str, thing, *methods: str):
        self.took[name] = 0.0
        for method in methods:
            setattr(thing, method, self.timed(name, getattr(thing, method)))

    def timed(self, name: str, real):
        def run(*words, **more):
            start = time.perf_counter()
            try:
                return real(*words, **more)
            finally:
                self.took[name] += time.perf_counter() - start

        return run


def main(seconds: float = 60.0) -> dict[str, np.ndarray]:
    hardware = Hardware()
    clock, watch = hardware.time, Watch()
    on_wires = []  # ms

    def sleep(for_how_long: float):  # the round is over
        on_wires.append(1000 * (clock.now - began))
        clock.sleep(for_how_long)

    robot = RealRobot(hardware.port, MotionSensor(hardware.sensor, clock, clock.sleep), clock=clock, sleep=sleep)
    control, page = Control(), object()
    watch.on("wires", hardware.port, "write", "read", "reset_input_buffer")
    watch.on("wires of the sensor", hardware.sensor, "read", "write")
    watch.on("the motion sensor", robot.sensor, "read")
    watch.on("walk, head and fall", robot.mind, "think", "obey")
    watch.on("the servos' messages, and all of the above", robot.servos, "round")
    watch.on("the rules for driving", control, "step")
    rounds = {name: [] for name in [*watch.took, "a whole round"]}
    standing = 0  # rounds
    while clock.now < seconds:
        watch.took = dict.fromkeys(watch.took, 0.0)
        start, began = time.perf_counter(), clock.now
        control.take(page, True, clock.now)
        state = robot.read()
        stick = 0.8 if state.doing == "walking" or standing > 50 else 0.0  # let go of it first, as on the page
        standing = standing + 1 if state.doing == "standing" else 0
        control.wish("app", [stick, 0, 0], [0, 0], clock.now)
        orders = control.step(state, clock.now, robot.said())
        control.confirm()
        robot.drive(*orders.walk) if orders else robot.stop()
        robot.tick()
        whole = time.perf_counter() - start
        if state.doing == "walking":
            for name, took in {**watch.took, "a whole round": whole}.items():
                rounds[name].append(1000 * took)
    found = {name: np.array(took) for name, took in rounds.items()}
    wires, sensor = found.pop("wires"), found.pop("wires of the sensor")
    found["the motion sensor"] -= sensor
    found["the servos' messages, and all of the above"] -= wires + sensor
    found["a whole round"] -= wires + sensor
    found["the bytes on the wires, calculated"] = np.array(on_wires[-len(wires) :])
    return found


if __name__ == "__main__":
    found = main()
    print(f"{'ms in every round while he walks':46} middle   worst 1 %")
    for name, took in found.items():
        print(f"{name:46} {np.median(took):6.2f} {np.percentile(took, 99):9.2f}")
