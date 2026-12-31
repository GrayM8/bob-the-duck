"""How long the real robot's program thinks in every round, on this computer.

    uv run round_time.py            # somebody drives him, without a depth camera
    uv run round_time.py --wander   # he wanders through a room, with the edge guard and a pretend depth camera
    uv run round_time.py --wander --busy    # the check on his own computer, see "An own core for his round" in README.md

It runs the real loop against simulated hardware for a minute, most of it walking, and leaves out what the simulated
hardware needs. The bytes on the wires come on top. That part is calculated, from how many there are. Both together have
to fit into 20 ms. It also runs on the robot's own computer, which is the only place where the numbers really count.

With --busy the round gets its own core, begins every 20 ms as in real life, and three other programs work as hard as they
can beside it, on the processor and on the memory.
"""

import argparse
import multiprocessing
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import time

import numpy as np

from control import Control
from edges import Edges
from hardware import RealRobot
from motion_sensor import MotionSensor
from own_core import take
from pretend_robot import Hardware
from seeing import Seeing

import room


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


def work_hard():
    """Another program that never rests: it copies more than fits into the processor's own memory."""
    full = np.random.default_rng(1).random(4_000_000)
    while True:
        full[:] = full[::-1].copy()


def main(seconds: float = 60.0, wander: bool = False, beat: float = 0.0) -> dict[str, np.ndarray]:
    """beat: s from one round to the next. 0: as fast as they come."""
    hardware = Hardware(home=room.home(False), start=(-1.0, 0.0, 0.0)) if wander else Hardware()
    clock, watch = hardware.time, Watch()
    on_wires = []  # ms

    def sleep(for_how_long: float):  # the round is over
        on_wires.append(1000 * (clock.now - began))
        clock.sleep(for_how_long)

    seeing = Seeing(lambda: hardware.camera, clock, apart=False) if wander else None
    robot = RealRobot(hardware.port, MotionSensor(hardware.sensor, clock, clock.sleep), clock=clock, sleep=sleep, seeing=seeing)
    control, page = Control(Edges() if wander else None), object()
    watch.on("wires", hardware.port, "write", "read", "reset_input_buffer")
    watch.on("wires of the sensor", hardware.sensor, "read", "write")
    watch.on("the motion sensor", robot.sensor, "read")
    watch.on("walk, head and fall", robot.mind, "think", "obey")
    watch.on("the servos' messages, and all of the above", robot.servos, "round")
    watch.on("the rules for driving", control, "step")
    if wander:
        watch.on("a thought of the wandering", control.roaming.wander, "think")
        watch.on("handing the map over and back", control, "see")
        watch.on("elsewhere", seeing.line.eye, "read")  # what the camera's own process does on the robot
        watch.on("elsewhere too", seeing.line.mapmaker, "add")
    rounds = {name: [] for name in [*watch.took, "a whole round"]}
    standing = 0  # rounds
    due = time.perf_counter()
    while clock.now < seconds:
        if beat:  # rests a little in any case, or the kernel would hold up a thread with this priority
            due = max(due + beat, time.perf_counter() + 0.1 * beat)
            time.sleep(due - time.perf_counter())
        watch.took = dict.fromkeys(watch.took, 0.0)
        start, began = time.perf_counter(), clock.now
        control.take(page, True, clock.now)
        state = robot.read()
        for sight in robot.sights():
            control.see(sight)
        stick = 0.8 if state.doing == "walking" or standing > 50 else 0.0  # let go of it first, as on the page
        standing = standing + 1 if state.doing == "standing" else 0
        if wander:
            if stick and not control.wandering:
                control.wander(page, True, 60)
            stick = 0.0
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
    if wander:
        map_, eye = found.pop("elsewhere too"), found.pop("elsewhere")
        found["handing the map over and back"] -= map_
        found["a whole round"] -= map_ + eye
        thoughts = found["a thought of the wandering"]
        found["a thought of the wandering"] = thoughts[thoughts > 0]
    found["the bytes on the wires, calculated"] = np.array(on_wires[-len(wires) :])
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wander", action="store_true")
    parser.add_argument("--busy", action="store_true")
    options = parser.parse_args()
    if options.busy:
        for _ in range(3):
            multiprocessing.Process(target=work_hard, daemon=True).start()
        time.sleep(2)  # until they work
        take()
    found = main(wander=options.wander, beat=0.02 if options.busy else 0.0)
    print(f"{'ms in every round while he walks':46} middle   worst 1 %")
    for name, took in found.items():
        print(f"{name:46} {np.median(took):6.2f} {np.percentile(took, 99):9.2f}")
    if options.busy:
        whole = found["a whole round"] + found["the bytes on the wires, calculated"]
        print(f"{np.sum(whole > 20)} of {len(whole)} rounds took longer than 20 ms with their bytes")
