import asyncio
import dataclasses
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from aiohttp import web

sys.path.insert(0, str(Path(__file__).parent))
from robot import Said, State
from server import Server, new_loop

PAGE = Path(__file__).parent / "page" / "dist"


class PretendRobot:
    """Does exactly what it is told, at once, and remembers it."""

    SIMULATED = True
    VIEW = 62
    DEPTH = False
    ENCODER = ("libx264", {"preset": "ultrafast", "tune": "zerolatency"})

    def __init__(self):
        self.state = State("standing", 0.0, 0.0, 90.0, "left knee", 30.0)
        self.walk, self.head, self.held = (0, 0, 0), (0, 0), False
        self.filming = False

    def be(self, doing: str):
        self.state = dataclasses.replace(self.state, doing=doing)

    def tick(self):
        time.sleep(0.02)

    def read(self):
        return self.state

    def said(self):
        return Said()

    def sights(self):
        return []

    def drive(self, *walk):
        self.walk, self.held = walk, False

    def look(self, *head):
        self.head = head

    def stop(self):
        self.walk, self.held = (0, 0, 0), True

    def sit(self):
        self.stop()
        self.be("sitting")

    def let_go(self):
        self.stop()
        self.be("fallen")

    def rest_camera(self, on):
        pass

    def light(self, on):
        self.state = dataclasses.replace(self.state, lamp=on)

    def switch_off(self):
        return True

    def close(self):
        self.closed = True

    def picture(self):
        self.filming = True
        time.sleep(1 / 30)
        return np.full((240, 320, 3), 120, np.uint8)

    def camera_off(self):
        self.filming = False


class Running:
    """The real server, in its own thread, only reachable from this computer."""

    def __init__(self, robot):
        self.robot = robot
        self.loop = new_loop()
        ready = threading.Event()

        async def start():
            names = {"localhost", "127.0.0.1", "bob.example.ts.net"}
            self.server = Server(robot, PAGE, names, ["127.0.0.1"])
            self.runner = web.AppRunner(self.server.app, access_log=None, shutdown_timeout=1)
            await self.runner.setup()
            await web.TCPSite(self.runner, "127.0.0.1", 0).start()
            self.port = self.runner.addresses[0][1]
            ready.set()

        def run():
            self.loop.run_until_complete(start())
            self.loop.run_forever()

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        assert ready.wait(60)
        self.url = f"http://localhost:{self.port}"

    def stop(self):
        asyncio.run_coroutine_threadsafe(self.runner.cleanup(), self.loop).result(20)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)


@pytest.fixture
def running():
    """running(robot) starts the server for a robot, and it stops after the test."""
    started = []

    def start(robot=None):
        started.append(Running(robot or PretendRobot()))
        return started[-1]

    yield start
    for one in started:
        one.stop()


def wait_for(what, seconds=5.0):
    """Wait until what() is true. Returns how long that took."""
    start = time.perf_counter()
    while not what():
        if time.perf_counter() - start > seconds:
            pytest.fail("it took too long")
        time.sleep(0.005)
    return time.perf_counter() - start
