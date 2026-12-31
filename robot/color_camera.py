"""The color camera in his head, an Arducam B0309 102 degrees wide, for the picture on the page.

    uv run color_camera.py      # says how many pictures come, and how big they are. Shows and keeps nothing

Raspberry Pi's own program rpicam-vid reads the camera and makes H.264 of it, in a process of its own with a low priority.
What it writes goes straight to the page (video.py), so the robot's program never has a whole picture in its hands. It
runs only while somebody watches. Nothing gets saved.

The picture is small on purpose: rather a stutter than a delay, and the Pi 5 has no chip that makes video. When a viewer's
connection is slow, it starts again with a third of the data and fewer pictures.

**Nobody has tried it on the real camera yet.** The camera sits with its cable down, so its picture should be upright.
"""

import queue
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

SIZE = 640, 360
VIEW = 102  # degrees from left to right, by its maker
WHOLE = "2304:1296:10:P"  # the sensor's mode that uses all of it. Others cut off the sides
GOOD, SLOW = (700_000, 15), (240_000, 8)  # bits and pictures a second. x264 can't do much less
AFTER = 5.0  # s that a connection has to be slow or good before it changes
GAP = 0.01  # s without another byte: then the picture is complete
SILENT = 5.0  # s. Starting takes about one

LOW_PRIORITY = ["nice", "-n", "10"]


class NoCamera(Exception):
    """In words for the log."""


@dataclass(frozen=True)
class Encoded:
    """One picture, as H.264."""

    data: bytes
    taken: float  # by time.perf_counter(), when it was complete here
    whole: bool  # a page can start with it


def command(bits: int, pictures: int) -> list[str]:
    return [
        *LOW_PRIORITY, "rpicam-vid", "--timeout", "0", "--nopreview", "--output", "-", "--flush",
        *("--codec", "h264", "--libav-format", "h264", "--low-latency", "--profile", "baseline", "--level", "4"),
        *("--mode", WHOLE, "--width", str(SIZE[0]), "--height", str(SIZE[1]), "--denoise", "cdn_off"),
        *("--framerate", str(pictures), "--bitrate", str(bits), "--inline", "--intra", str(pictures)),
    ]  # fmt: skip


def units(stream: bytes) -> list[tuple[int, int, bool]]:
    """Where each piece of an H.264 stream begins, what kind it is, and whether it begins a picture's first slice."""
    found, at = [], stream.find(b"\0\0\1")
    while at >= 0 and at + 4 < len(stream):
        kind = stream[at + 3] & 31
        begins = at - 1 if at and stream[at - 1] == 0 else at  # the marker may have a 0 more in front
        found.append((begins, kind, kind in (1, 5) and stream[at + 4] >= 128))
        at = stream.find(b"\0\0\1", at + 3)
    return found


class Splitter:
    """Cuts the stream into pictures. One can come in several slices, and only a pause or the next one shows its end."""

    def __init__(self):
        self.rest = b""

    def add(self, some: bytes) -> list[bytes]:
        """The pictures that are surely complete now."""
        self.rest += some
        done, begun, seen = [], 0, False
        for at, kind, first in units(self.rest):
            if seen and (first or kind in (6, 7, 8, 9)):  # what belongs in front of a picture
                done.append(self.rest[begun:at])
                begun, seen = at, False
            seen |= kind in (1, 5)
        self.rest = self.rest[begun:]
        return done

    def flush(self) -> list[bytes]:
        """After a pause: what is there is a whole picture."""
        if not any(kind in (1, 5) for _, kind, _ in units(self.rest)):
            return []
        picture, self.rest = self.rest, b""
        return [picture]


def is_whole(picture: bytes) -> bool:
    return any(kind == 5 for _, kind, _ in units(picture))


class Choice:
    """Good or slow, by what the slowest viewer can take. Doesn't change its mind all the time."""

    def __init__(self):
        self.now, self.since = GOOD, None

    def step(self, bits: float, now: float) -> bool:
        """Whether it has just changed."""
        other = SLOW if self.now is GOOD else GOOD
        better = bits < 0.6 * GOOD[0] if other is SLOW else bits > 1.2 * GOOD[0]
        self.since = (self.since if self.since is not None else now) if better else None
        if self.since is None or now - self.since < AFTER:
            return False
        self.now, self.since = other, None
        return True


def pictures(bit_rate: Callable[[], float], watched: Callable[[], bool], start=subprocess.Popen) -> Iterator[Encoded]:
    """All pictures for as long as somebody watches. start: how to start the program, for tests."""
    choice = Choice()
    while watched():
        yield from one_run(choice, bit_rate, watched, start)


def one_run(choice: Choice, bit_rate, watched, start) -> Iterator[Encoded]:
    try:
        program = start(command(*choice.now), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError as error:
        raise NoCamera(f"rpicam-vid doesn't start: {error}")
    chunks, splitter, heard = queue.SimpleQueue(), Splitter(), time.perf_counter()

    def read():
        while some := program.stdout.read1(65536):
            chunks.put(some)
        chunks.put(b"")

    threading.Thread(target=read, name="color camera", daemon=True).start()
    try:
        while watched():
            try:
                some = chunks.get(timeout=GAP if splitter.rest else 0.25)
                heard = time.perf_counter()
                if not some:
                    raise NoCamera("rpicam-vid ended. `rpicam-hello --list-cameras` says whether it finds the camera")
                done = splitter.add(some)
            except queue.Empty:
                done = splitter.flush()
            for data in done:
                yield Encoded(data, time.perf_counter(), is_whole(data))
            now = time.perf_counter()
            if now - heard > SILENT:
                raise NoCamera("no picture for 5 seconds")
            if choice.step(bit_rate(), now):
                return  # starts again, with the other size
    finally:
        program.terminate()
        try:
            program.wait(2)
        except subprocess.TimeoutExpired:
            program.kill()


def main():
    if not shutil.which("rpicam-vid"):
        raise SystemExit("rpicam-vid isn't here. It comes with Raspberry Pi OS: sudo apt install rpicam-apps-lite")
    end = time.perf_counter() + 10
    sizes, whole = [], 0
    try:
        for one in pictures(lambda: GOOD[0], lambda: time.perf_counter() < end):
            sizes.append(len(one.data))
            whole += one.whole
    except NoCamera as trouble:
        raise SystemExit(f"The color camera: {trouble}")
    print(f"{len(sizes)} pictures in 10 s, {whole} of them whole, {8 * sum(sizes) / 10 / 1000:.0f} kbit/s")


if __name__ == "__main__":
    main()
