"""The server with a pretend robot, talked to the way a page does, or shouldn't."""

import asyncio
import json
import time

import aiohttp
import pytest
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription

from control import FASTEST, SILENCE
from messages import FROM_ROBOT, VERSION, check

STILL = {"forward": 0, "left": 0, "turn_left": 0, "look_up": 0, "look_left": 0}


class Page:
    """Talks to the robot like the real page."""

    def __init__(self, socket):
        self.socket, self.number, self.state = socket, 0, None
        self.waiting = {}  # type of message: whoever waits for the next one
        self.listening = asyncio.create_task(self.listen())

    async def listen(self):
        """Checks everything the robot says against shared/."""
        async for frame in self.socket:
            message = check(json.loads(frame.data), FROM_ROBOT)
            if message["type"] == "state":
                self.state = message
            if waiting := self.waiting.pop(message["type"], None):
                waiting.set_result(message)

    async def say(self, type, **more):
        await self.socket.send_json({"type": type, **more})

    async def hear(self, type):
        """The next message of this type."""
        self.waiting[type] = asyncio.get_running_loop().create_future()
        return await asyncio.wait_for(self.waiting[type], 5)

    async def drive(self, seconds, **sticks):
        """Hold the controls like this for a while."""
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            self.number += 1
            await self.say("drive", number=self.number, seen=self.state["time"], **STILL | sticks)
            await asyncio.sleep(0.03)

    async def take_control(self, take_over=False):
        await self.say("take_control", take_over=take_over)
        await self.drive(0.2)


class Visit:
    """Opens the robot's page, or tries to: async with Visit(server) as page."""

    def __init__(self, server, **headers):
        self.server = server
        self.headers = {"Origin": server.url, "Host": server.url.split("//")[1]} | headers

    async def __aenter__(self):
        self.browser = aiohttp.ClientSession()
        try:
            url = f"http://127.0.0.1:{self.server.port}/robot"
            self.socket = await self.browser.ws_connect(url, headers=self.headers)
        except BaseException:
            await self.browser.close()
            raise
        self.page = Page(self.socket)
        await self.page.say("hello", version=VERSION)
        await self.page.hear("state")
        return self.page

    async def __aexit__(self, *_):
        await self.browser.close()
        await self.page.listening  # fails if the robot said something it shouldn't


def test_drives_and_stops_when_the_page_goes_quiet(running):
    server = running()

    async def visit():
        async with Visit(server) as page:
            await page.take_control()
            assert (await page.hear("state"))["driver"] == "you"
            await page.drive(1, forward=1)
            assert server.robot.walk[0] == pytest.approx(FASTEST[0])
            await asyncio.sleep(SILENCE + 0.3)  # still connected, but nothing more is sent
            assert server.robot.walk == (0, 0, 0)

    asyncio.run(visit())


def test_stops_when_the_page_closes(running):
    server = running()

    async def visit():
        async with Visit(server) as page:
            await page.take_control()
            await page.drive(1, forward=1)
        await asyncio.sleep(0.3)
        assert server.robot.walk == (0, 0, 0) and server.server.control.driver is None

    asyncio.run(visit())


def test_rubbish_neither_breaks_it_nor_keeps_it_walking(running):
    server = running()

    async def visit():
        async with Visit(server) as page:
            await page.take_control()
            await page.drive(0.6, forward=1)
            for _ in range(30):
                await page.socket.send_str('{"type": "drive", "forward": 1}')
                await page.socket.send_bytes(b"\0\1\2")
                await asyncio.sleep(0.02)
            assert server.robot.walk == (0, 0, 0)
            await page.drive(0.1)
            await page.drive(0.5, forward=1)
            assert server.robot.walk[0] > 0

    asyncio.run(visit())


def test_a_second_page_watches_can_stop_and_can_take_over(running):
    server = running()

    async def visit():
        async with Visit(server) as first, Visit(server) as second:
            await first.take_control()
            await second.take_control()  # without saying take over
            assert second.state["driver"] == "someone else"
            await first.drive(0.5, forward=1)
            await second.drive(0.4, forward=-1)
            assert server.robot.walk[0] >= 0

            await second.say("stop")
            await first.drive(0.2, forward=1)
            assert server.robot.held
            await first.say("carry_on")
            await first.drive(0.2)
            await first.drive(0.5, forward=1)
            assert server.robot.walk[0] > 0

            await second.take_control(take_over=True)
            await first.drive(0.5, forward=1)
            assert first.state["driver"] == "someone else"
            assert server.robot.walk == (0, 0, 0)
            await second.drive(0.5, forward=-1)
            assert second.state["driver"] == "you" and server.robot.walk[0] < 0

    asyncio.run(visit())


def test_a_fall_while_driving(running):
    server = running()

    async def visit():
        async with Visit(server) as page:
            await page.take_control()
            await page.drive(0.5, forward=1)
            server.robot.be("fallen")
            await page.drive(0.3, forward=1)
            assert page.state["doing"] == "fallen" and server.robot.walk == (0, 0, 0)
            server.robot.be("standing")
            await page.drive(0.4, forward=1)
            assert page.state["let_go_first"] and server.robot.walk == (0, 0, 0)

    asyncio.run(visit())


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://example.com"},
        {"Origin": "http://localhost:1"},  # another program on this computer
        {"Origin": "null"},
        {"Origin": ""},
        {"Host": "example.com", "Origin": "http://example.com"},  # a name pointed at us
    ],
)
def test_other_sites_cannot_connect(running, headers):
    server = running()

    async def visit():
        async with Visit(server, **headers):
            pass

    with pytest.raises(aiohttp.WSServerHandshakeError) as refused:
        asyncio.run(visit())
    assert refused.value.status == 403


def test_can_be_reached_through_tailscale_serve(running):
    server = running()
    name = "bob.example.ts.net"

    async def visit():
        async with Visit(server, Host=name, Origin=f"https://{name}") as page:
            assert page.state["doing"] == "standing"

    asyncio.run(visit())


def test_other_names_get_no_page_either(running):
    server = running()

    async def visit(host):
        async with aiohttp.ClientSession() as browser:
            async with browser.get(server.url, headers={"Host": host}) as answer:
                return answer

    assert asyncio.run(visit("example.com")).status == 403
    page = asyncio.run(visit("localhost"))
    assert page.status == 200
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]


def test_hangs_up_on_another_version(running):
    server = running()

    async def visit():
        async with aiohttp.ClientSession() as browser:
            url = f"{server.url}/robot"
            async with browser.ws_connect(url, headers={"Origin": server.url}) as socket:
                await socket.send_json({"type": "hello", "version": VERSION + 1})
                async for _ in socket:  # ends when the robot hangs up
                    pass

    asyncio.run(asyncio.wait_for(visit(), 5))


def test_the_camera_is_only_on_while_somebody_watches(running):
    server = running()

    async def visit():
        async with Visit(server) as page:
            assert not (await page.hear("state"))["camera"] and not server.robot.filming
            viewer = RTCPeerConnection(RTCConfiguration(iceServers=[]))
            viewer.addTransceiver("video", direction="recvonly")
            pictures = []
            viewer.on("track", lambda track: pictures.append(track))
            await viewer.setLocalDescription(await viewer.createOffer())
            await page.say("watch", sdp=viewer.localDescription.sdp)
            answer = (await page.hear("video"))["sdp"]

            # The robot may only be reached where it was told to listen.
            offered = [line.split()[4] for line in answer.splitlines() if "a=candidate" in line]
            assert set(offered) == {"127.0.0.1"}

            await viewer.setRemoteDescription(RTCSessionDescription(answer, "answer"))
            picture = await asyncio.wait_for(pictures[0].recv(), 10)
            assert (picture.width, picture.height) == (320, 240)
            await page.hear("state")
            assert page.state["camera"] and page.state["watching"] == 1

            await page.say("stop_watching")
            await asyncio.sleep(0.5)
            assert not (await page.hear("state"))["camera"] and not server.robot.filming
            await viewer.close()

    asyncio.run(visit())


def test_strange_video_offers_do_no_harm(running):
    server = running()

    async def visit():
        async with Visit(server) as page:
            for sdp in ("", "rubbish", "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\n"):
                await page.say("watch", sdp=sdp)
            await page.take_control()
            await page.drive(0.3, forward=1)
            assert server.robot.walk[0] > 0

    asyncio.run(visit())
