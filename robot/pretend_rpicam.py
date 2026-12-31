"""Stands in for rpicam-vid in the tests: takes its words and writes the same kind of H.264, of a moving pattern."""

import sys
import time

import av
import numpy as np


def main(words: list[str]):
    word = lambda name: int(words[words.index(name) + 1])  # noqa: E731
    wide, high, rate = word("--width"), word("--height"), word("--framerate")
    encoder = av.CodecContext.create("libx264", "w")
    encoder.width, encoder.height, encoder.pix_fmt = wide, high, "yuv420p"
    encoder.framerate, encoder.bit_rate, encoder.gop_size = rate, word("--bitrate"), word("--intra")
    encoder.profile = "Baseline"
    encoder.options = {"preset": "ultrafast", "tune": "zerolatency", "threads": "4", "x264-params": "slices=4:repeat-headers=1"}
    due = time.monotonic()
    for count in range(100_000):
        picture = np.roll(np.linspace(0, 255, wide * high * 3).astype(np.uint8), 999 * count).reshape(high, wide, 3)
        for packet in encoder.encode(av.VideoFrame.from_ndarray(picture, format="rgb24")):
            sys.stdout.buffer.write(bytes(packet))
            sys.stdout.buffer.flush()
        due += 1 / rate
        time.sleep(max(0.0, due - time.monotonic()))


if __name__ == "__main__":
    main(sys.argv[1:])
