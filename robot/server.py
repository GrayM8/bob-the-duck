"""The web server on the robot: the page, and one WebSocket per open page."""

import asyncio
import logging
import math
import threading
import time
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import WSMsgType, web

from control import Control
from diary import Diary
from edges import Edges
from messages import VERSION, BadMessage, read
from robot import Robot
from video import Video

log = logging.getLogger("server")

STATE_EVERY = 0.1  # s
HEADERS = {
    # The page may only load from and talk to the robot, and no other site may frame it.
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "font-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",
}


class Server:
    def __init__(
        self, robot: Robot, built: Path, names: set[str], addresses: list[str], diary: Diary | None = None,
        first=lambda: None,
    ):  # fmt: skip
        """built: the folder with the page. names: the hosts this may be reached under.
        addresses: this computer's own, that the video may leave from.
        first: what the robot's own thread does before its first round."""
        self.robot, self.diary, self.first = robot, diary, first
        self.built = built
        self.names = names
        self.control = Control(Edges() if robot.DEPTH else None)
        self.video = Video(robot, addresses)
        self.state = robot.read()
        self.running = True
        self.failed = False
        self.empty = False  # the battery: his computer has to switch itself off
        self.pages = set()

        self.app = web.Application(middlewares=[self.guard])
        self.app.router.add_get("/", self.front)
        self.app.router.add_get("/robot", self.talk)
        self.app.router.add_static("/", built)
        self.app.on_startup.append(self.start)
        self.app.on_shutdown.append(self.hang_up)
        self.app.on_cleanup.append(self.stop)

    # --- Starting and stopping

    async def start(self, _):
        self.loop = asyncio.get_running_loop()
        self.body = threading.Thread(target=self.move, name="robot", daemon=True)
        self.body.start()

    async def hang_up(self, _):
        for socket in list(self.pages):
            await socket.close()

    async def stop(self, _):
        await self.video.close()
        self.running = False
        await asyncio.to_thread(self.body.join)

    def move(self):
        """The robot's own thread. Nothing the web server does can hold it up."""
        before = time.perf_counter()
        care = self.control.care
        self.first()
        try:
            while self.running:
                self.state = self.robot.read()
                for sight in self.robot.sights():
                    self.control.see(sight)
                now, said = time.perf_counter(), self.robot.said()
                self.control.watched = bool(self.pages)
                orders = self.control.step(self.state, now, said)
                self.state = replace(
                    self.state, problem=care.ending and care.problem or self.state.problem or care.problem,
                    warning=" ".join(filter(None, (self.state.warning, care.warning))),
                )  # fmt: skip
                if self.diary:
                    roaming = self.control.roaming
                    self.diary.step(self.state, said, now - before, roaming.wander.touches if roaming else 0)
                before = now
                self.robot.rest_camera(self.control.camera_rests)
                if self.control.light != self.state.lamp:
                    self.robot.light(self.control.light)
                if not orders:
                    self.robot.stop()
                elif orders.rest == "sit":
                    self.robot.sit()
                elif orders.rest == "let go":
                    self.robot.let_go()
                else:
                    self.robot.drive(*orders.walk)
                    self.robot.look(*orders.look)
                self.robot.tick()
                if care.off and not self.empty and self.robot.switch_off():
                    self.empty, self.running = True, False
                    self.state = replace(self.state, problem=care.problem)
                    if self.diary:
                        self.diary.say({"switched_off": care.why or "no servo answered"})
                    # The pages still get to hear why
                    self.loop.call_soon_threadsafe(self.loop.call_later, 0.5, give_up)
        except Exception:
            log.exception("The robot failed")
            self.failed = True
            self.loop.call_soon_threadsafe(give_up)
        finally:
            self.robot.stop()
            self.robot.close()
            if self.diary:
                self.diary.close(self.robot.said())

    # --- Who may talk to it

    @web.middleware
    async def guard(self, request: web.Request, handler):
        # Another site can point its own name at this computer. Then the name gives it away.
        if urlsplit(f"//{request.host}").hostname not in self.names:
            raise web.HTTPForbidden(text="The robot isn't reached under this name.")
        response = await handler(request)
        if not response.prepared:
            response.headers.update(HEADERS)
        return response

    async def front(self, _) -> web.FileResponse:
        return web.FileResponse(self.built / "index.html")

    async def talk(self, request: web.Request) -> web.WebSocketResponse:
        # Browsers let any site open a WebSocket to anywhere, but they do say which site it is.
        if urlsplit(request.headers.get("Origin", "")).netloc != request.host:
            raise web.HTTPForbidden(text="Only the robot's own page can talk to it.")
        socket = web.WebSocketResponse(heartbeat=4, max_msg_size=32_000, compress=False)
        await socket.prepare(request)
        self.pages.add(socket)
        telling = None
        try:
            await socket.send_json(
                {
                    "type": "hello",
                    "version": VERSION,
                    "simulated": self.robot.SIMULATED,
                    "view": self.robot.VIEW,
                }
            )
            async for frame in socket:
                if frame.type != WSMsgType.TEXT:
                    continue
                try:
                    message = read(frame.data)
                except BadMessage as error:
                    log.info("Dropped a message: %s", error)
                    continue
                if telling:
                    await self.hear(socket, message)
                elif message["type"] == "hello" and message["version"] == VERSION:
                    telling = asyncio.create_task(self.tell(socket))
                else:
                    break
        except ConnectionResetError:
            pass  # it left while being told something
        finally:
            self.control.let_go(socket)
            self.pages.discard(socket)
            if telling:
                telling.cancel()
            await self.video.stop_watching(socket)
        return socket

    # --- What is said

    async def hear(self, page: web.WebSocketResponse, message: dict):
        now = time.perf_counter()
        match message["type"]:
            case "drive":
                self.control.drive(page, message, now)
            case "stop":
                self.control.stop()
            case "carry_on":
                self.control.carry_on(page)
            case "take_control":
                self.control.take(page, message["take_over"], now)
            case "let_go":
                self.control.let_go(page)
            case "look_ahead":
                self.control.look_ahead(page)
            case "walk_on":
                self.control.walk_on(page)
            case "on_table":
                self.control.on_table(page, message["on"])
            case "light":
                self.control.switch_light(page, message["on"])
            case "wander":
                self.control.wander(page, message["on"], message["minutes"])
            case "ping":
                await page.send_json({"type": "pong", "sent": message["sent"]})
            case "watch":  # takes a while, and a stop must not have to wait for it
                asyncio.create_task(self.show(page, message["sdp"]))
            case "stop_watching":
                asyncio.create_task(self.video.stop_watching(page))

    async def show(self, page: web.WebSocketResponse, offer: str):
        try:
            if answer := await self.video.watch(page, offer):
                await page.send_json({"type": "video", "sdp": answer})
        except Exception as error:  # whatever aiortc makes of a strange offer
            log.warning("Couldn't start the video: %r", error)

    async def tell(self, page: web.WebSocketResponse):
        with suppress(ConnectionResetError):  # the page has gone
            while True:
                await page.send_json(self.report(page))
                await asyncio.sleep(STATE_EVERY)

    def report(self, page) -> dict:
        state, now = self.state, time.perf_counter()
        return {
            "type": "state",
            "time": int(now * 1000),
            "doing": state.doing,
            "speed": round(state.speed, 2),
            "tilt": round(math.degrees(state.tilt), 1),
            "battery": round(state.battery, 1),
            "hottest": {"joint": state.hottest, "celsius": round(state.celsius, 1)},
            "light": state.lamp,
            "camera": self.video.on,
            "watching": len(self.video.tracks),
            "problem": state.problem,
            "warning": state.warning or (self.diary.warning if self.diary else ""),
            **self.control.report(page, now),
        }


def new_loop() -> asyncio.AbstractEventLoop:
    """The kind of event loop to run this in. The usual one on Windows sometimes waits forever
    for a video connection to close (seen with Python 3.12). This one doesn't, but there it
    only notices Ctrl+C when it has something to do."""
    loop = asyncio.SelectorEventLoop()

    def something():
        loop.call_later(0.5, something)

    something()
    return loop


def give_up():
    raise web.GracefulExit
