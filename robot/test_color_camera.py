"""The color camera, with a stand-in for Raspberry Pi's program."""

import asyncio
import random
import subprocess
import sys
import time
from pathlib import Path

import aiohttp
import av
import pytest
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription

import color_camera
from color_camera import AFTER, GOOD, SLOW, Choice, NoCamera, Splitter, command, is_whole, pictures
from conftest import PretendRobot
from messages import VERSION

STAND_IN = Path(__file__).with_name("pretend_rpicam.py")


class Program:
    """Starts the stand-in instead, and remembers how."""

    def __init__(self):
        self.commands, self.running = [], []

    def __call__(self, words, **pipes):
        self.commands.append(words)
        self.running.append(subprocess.Popen([sys.executable, str(STAND_IN), *words], **pipes))
        return self.running[-1]


def for_seconds(seconds):
    end = time.perf_counter() + seconds
    return lambda: time.perf_counter() < end


def test_cuts_the_stream_into_pictures():
    """However the pieces come. Each picture has four slices here."""
    encoder = av.CodecContext.create("libx264", "w")
    encoder.width, encoder.height, encoder.pix_fmt, encoder.gop_size = 640, 360, "yuv420p", 5
    encoder.options = {"tune": "zerolatency", "x264-params": "slices=4:repeat-headers=1:scenecut=0"}
    sent = []
    for count in range(20):
        frame = av.VideoFrame(640, 360, "yuv420p")
        for plane in frame.planes:
            plane.update(random.Random(count).randbytes(plane.buffer_size))
        sent += [bytes(packet) for packet in encoder.encode(frame)]
    stream, splitter, got, dice = b"".join(sent), Splitter(), [], random.Random(0)
    while stream:
        many = dice.choice([1, 7, 1000, 40_000])
        got += splitter.add(stream[:many])
        stream = stream[many:]
    got += splitter.flush()
    assert got == sent and not splitter.flush()
    assert [is_whole(one) for one in got] == [count % 5 == 0 for count in range(20)]


def test_small_pictures_for_as_long_as_somebody_watches():
    program = Program()
    got = list(pictures(lambda: 800_000, for_seconds(5), start=program))
    assert 20 < len(got) < 5 * GOOD[1] + 5 and got[0].whole and 1 < sum(one.whole for one in got) < 8
    words = program.commands[0]
    assert words[:4] == ["nice", "-n", "10", "rpicam-vid"] and words[words.index("--output") + 1] == "-"
    assert program.running[0].poll() is not None and len(program.running) == 1  # it is off again


def test_sends_less_to_a_slow_connection():
    choice = Choice()
    assert not any(choice.step(300_000, at) for at in (0, 1, 2, 3)) and not choice.step(800_000, 4)
    assert not choice.step(300_000, 5) and choice.step(300_000, 5 + AFTER) and choice.now is SLOW
    assert not choice.step(500_000, 20) and not choice.step(500_000, 40)  # not good enough to go back
    assert not choice.step(900_000, 41) and choice.step(900_000, 41 + AFTER) and choice.now is GOOD


def test_starts_again_with_less(monkeypatch):
    monkeypatch.setattr(color_camera, "AFTER", 0.5)
    program = Program()
    assert len(list(pictures(lambda: 250_000, for_seconds(6), start=program))) > 5
    assert program.commands == [command(*GOOD), command(*SLOW)] and program.running[0].poll() is not None


def test_says_so_without_a_camera():
    with pytest.raises(NoCamera, match="doesn't start"):
        next(pictures(lambda: 1, lambda: True, start=lambda *_, **__: subprocess.Popen(["no-such-program"])))
    nothing = lambda words, **pipes: subprocess.Popen([sys.executable, "-c", ""], **pipes)  # noqa: E731
    with pytest.raises(NoCamera, match="ended"):
        next(pictures(lambda: 1, lambda: True, start=nothing))


def test_the_page_gets_it(running):
    program = Program()

    class Bob(PretendRobot):
        ENCODER = None

        def encoded(self, bit_rate, watched):
            return pictures(bit_rate, watched, start=program)

    server = running(Bob())

    async def visit():
        async with aiohttp.ClientSession() as browser:
            async with browser.ws_connect(f"{server.url}/robot", headers={"Origin": server.url}) as socket:
                await socket.send_json({"type": "hello", "version": VERSION})
                viewer, tracks = RTCPeerConnection(RTCConfiguration(iceServers=[])), []
                viewer.addTransceiver("video", direction="recvonly")
                viewer.on("track", tracks.append)
                await viewer.setLocalDescription(await viewer.createOffer())
                await socket.send_json({"type": "watch", "sdp": viewer.localDescription.sdp})
                while (message := await socket.receive_json())["type"] != "video":
                    pass
                await viewer.setRemoteDescription(RTCSessionDescription(message["sdp"], "answer"))
                got = [await asyncio.wait_for(tracks[0].recv(), 20) for _ in range(20)]
                await viewer.close()
                return got

    got = asyncio.run(visit())
    assert (got[-1].width, got[-1].height) == color_camera.SIZE
    took = float((got[-1].pts - got[4].pts) * got[4].time_base)
    assert took == pytest.approx(15 / GOOD[1], abs=0.5)
