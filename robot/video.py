"""Sends the camera to everybody who is watching, with WebRTC.

Every picture is encoded once, however many are watching. The camera is only on while
somebody is.
"""

import asyncio
import fractions
import logging
import time

import aioice.ice
import av
from aiortc import (
    MediaStreamTrack,
    RTCConfiguration,
    RTCPeerConnection,
    RTCRtpSender,
    RTCSessionDescription,
)

from robot import Robot

log = logging.getLogger("video")

CLOCK = fractions.Fraction(1, 90000)  # what video over RTP counts time in
BIT_RATE = 1_500_000  # to start with, then what the slowest connection can take
BIT_RATES = (300_000, 2_500_000)
BEHIND = 15  # pictures waiting for one viewer before it skips ahead


class Video:
    def __init__(self, robot: Robot, addresses: list[str]):
        self.robot = robot
        self.connections = {}  # page: its connection
        self.tracks = set()  # those that are being sent
        self.fresh = False  # start over with a whole picture
        self.filming = None
        self.one_at_a_time = asyncio.Lock()
        # aioice would open a port on every network this computer is on. Only use ours.
        aioice.ice.get_host_addresses = lambda **_: addresses

    @property
    def on(self) -> bool:
        return self.filming is not None

    async def watch(self, page, offer: str) -> str | None:
        """Start sending to a page. Takes its WebRTC offer and returns the answer."""
        async with self.one_at_a_time:
            await self.hang_up(page)
            return None if page.closed else await self.connect(page, offer)

    async def stop_watching(self, page):
        async with self.one_at_a_time:
            await self.hang_up(page)

    async def hang_up(self, page):
        if connection := self.connections.pop(page, None):
            try:
                await asyncio.wait_for(connection.close(), 2)
            except TimeoutError:  # the others mustn't have to wait for it
                log.warning("A video connection didn't close")

    async def connect(self, page, offer: str) -> str:
        # No servers to find a way through routers with: they would be outside requests.
        connection = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        self.connections[page] = connection
        connection.addTrack(Track(self))
        connection.getTransceivers()[0].setCodecPreferences(
            [c for c in RTCRtpSender.getCapabilities("video").codecs if c.name in ("H264", "rtx")]
        )
        try:
            await connection.setRemoteDescription(
                RTCSessionDescription(sdp=without_addresses(offer), type="offer")
            )
            await connection.setLocalDescription(await connection.createAnswer())
        except Exception:
            await self.hang_up(page)
            raise
        # aiortc has no public way to hear that a viewer lost a picture.
        for sender in connection.getSenders():
            sender._send_keyframe = self.start_over
        return connection.localDescription.sdp

    async def close(self):
        for page in list(self.connections):
            await self.stop_watching(page)
        if self.filming:
            await self.filming

    def start_over(self):
        self.fresh = True

    def add(self, track):
        self.tracks.add(track)
        self.start_over()
        if not self.filming:
            self.filming = asyncio.create_task(self.keep_filming())

    async def keep_filming(self):
        loop = asyncio.get_running_loop()
        while self.tracks:
            try:
                await asyncio.to_thread(self.film, loop)
            except Exception:
                log.exception("The camera failed, trying again")
                await asyncio.sleep(1)
        self.filming = None

    def film(self, loop):
        """Runs in its own thread for as long as somebody is watching."""
        if self.robot.ENCODER is None:  # his camera's own program makes the video
            for one in self.robot.encoded(self.bit_rate, lambda: bool(self.tracks)):
                packet = av.Packet(one.data)
                packet.pts = packet.dts = round(one.taken / CLOCK)
                packet.time_base, packet.is_keyframe = CLOCK, one.whole
                loop.call_soon_threadsafe(self.hand_out, packet)
            return
        encoder = None
        try:
            while self.tracks:
                picture = self.robot.picture()
                taken = time.perf_counter()
                frame = av.VideoFrame.from_ndarray(picture, format="rgb24")
                frame = frame.reformat(format="yuv420p")
                frame.pts, frame.time_base = round(taken / CLOCK), CLOCK
                encoder = encoder or new_encoder(self.robot.ENCODER, frame)
                encoder.bit_rate = self.bit_rate()
                if self.fresh:
                    self.fresh = False
                    frame.pict_type = av.video.frame.PictureType.I
                for packet in encoder.encode(frame):
                    loop.call_soon_threadsafe(self.hand_out, packet)
        finally:
            self.robot.camera_off()

    def hand_out(self, packet: av.Packet):
        for track in self.tracks:
            track.offer(packet)

    def bit_rate(self) -> int:
        """What the slowest viewer says it can take. aiortc keeps that to itself."""
        estimates = [
            getattr(sender, "_RTCRtpSender__target_bitrate", None)
            for connection in list(self.connections.values())
            for sender in connection.getSenders()
        ]
        slowest = min((rate for rate in estimates if rate), default=BIT_RATE)
        return max(BIT_RATES[0], min(slowest, BIT_RATES[1]))


class Track(MediaStreamTrack):
    """The video for one viewer."""

    kind = "video"

    def __init__(self, video: Video):
        super().__init__()
        self.video = video
        self.packets = asyncio.Queue()
        self.started = False

    async def recv(self) -> av.Packet:
        if self not in self.video.tracks:  # asked for the first time, so it is connected
            self.video.add(self)
        return await self.packets.get()

    def offer(self, packet: av.Packet):
        if self.packets.qsize() > BEHIND:
            self.packets = asyncio.Queue()
            self.started = False
            self.video.start_over()
        self.started = self.started or packet.is_keyframe
        if self.started:
            self.packets.put_nowait(packet)

    def stop(self):
        super().stop()
        self.video.tracks.discard(self)


def new_encoder(codec: tuple[str, dict], frame: av.VideoFrame) -> av.VideoCodecContext:
    name, options = codec
    encoder = av.CodecContext.create(name, "w")
    encoder.width, encoder.height = frame.width, frame.height
    encoder.pix_fmt = "yuv420p"
    encoder.time_base = CLOCK
    encoder.framerate = fractions.Fraction(30)
    encoder.bit_rate = BIT_RATE
    encoder.profile = "Baseline"
    encoder.options = options
    return encoder


def without_addresses(offer: str) -> str:
    """The robot waits for the page to reach it, and never sends anything to an address just
    because a page named it. That also spares it looking up the made-up names in there."""
    lines = offer.splitlines()
    skip = ("a=candidate:", "a=end-of-candidates")
    return "\r\n".join(line for line in lines if not line.startswith(skip)) + "\r\n"
