"""How late is the picture that the driver sees, and how late does the robot hear a key? The real server and page, in a real browser.

    uv run judge_delay.py                       # everything on this computer
    uv run judge_delay.py --latency 40 --loss 2 # as if over a slow network: ms for each way, percent of packets lost
    uv run judge_delay.py --watchers 3          # with more people watching
    uv run judge_delay.py --window              # shows the browser

The camera's pictures are made up: something colorful that moves, with the time painted into it. The page gives the time
back, and then W is pressed thirty times. A real camera, and the Pi's slower encoding, come on top. Needs `uv run playwright install chromium` once.
"""

import argparse
import time

import numpy as np
from playwright.sync_api import sync_playwright

from conftest import Running
from main import build_page
from simulated import PICTURE, PICTURES_PER_SECOND, SimulatedRobot

BITS, SIDE = 32, 24  # the time is painted as so many squares, each so many pixels wide
WATCH = """([bits, side]) => {
  const video = document.querySelector('#video'), canvas = document.createElement('canvas');
  canvas.width = bits * side; canvas.height = side;
  const pen = canvas.getContext('2d', {willReadFrequently: true});
  window.seen = [];
  const look = () => {
    pen.drawImage(video, 0, 0, bits * side, side, 0, 0, bits * side, side);
    const dots = pen.getImageData(0, 0, bits * side, side).data;
    let taken = 0;
    for (let i = 0; i < bits; i++) if (dots[(side / 2 * bits * side + i * side + side / 2) * 4] > 128) taken += 2 ** i;
    window.seen.push([Date.now() % 2 ** bits - taken, performance.now()]);
    video.requestVideoFrameCallback(look);
  };
  video.requestVideoFrameCallback(look);
}"""


class Clocked(SimulatedRobot):
    """Sends pictures with the time in them, and notes when it is told to walk."""

    DEPTH = False  # without a depth camera nothing looks at the floor first, before it may walk
    told, due, count = None, 0.0, 0
    WIDE, TALL = PICTURE
    COLORS = np.random.default_rng(0).integers(0, 255, (TALL // 40, WIDE // 40, 3), np.uint8).repeat(40, 0).repeat(40, 1)

    def picture(self):
        self.due = max(self.due + 1 / PICTURES_PER_SECOND, time.perf_counter())
        time.sleep(max(0.0, self.due - time.perf_counter()))
        taken = int(time.time() * 1000) % 2**BITS
        self.count += 1
        picture = np.roll(self.COLORS, 3 * self.count, axis=1)
        for i in range(BITS):
            picture[:SIDE, i * SIDE : (i + 1) * SIDE] = 255 * (taken >> i & 1)
        return picture

    def drive(self, *walk):
        if self.told is None and abs(walk[0]) > 0.001:
            self.told = time.time()
        super().drive(*walk)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seconds", type=float, default=20, help="of video")
    parser.add_argument("--presses", type=int, default=30)
    parser.add_argument("--latency", type=float, default=0, metavar="MS")
    parser.add_argument("--loss", type=float, default=0, metavar="PERCENT")
    parser.add_argument("--watchers", type=int, default=1, help="how many see the video, the driver included")
    parser.add_argument("--window", action="store_true")
    args = parser.parse_args()

    build_page()
    robot = Clocked()
    running = Running(robot)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=not args.window)
        pages = [browser.new_page(viewport={"width": 1280, "height": 720}) for _ in range(args.watchers)]
        for page in pages[::-1]:
            if args.latency or args.loss:
                session = page.context.new_cdp_session(page)
                session.send("Network.enable")
                session.send("Network.emulateNetworkConditions", {"offline": False, "latency": args.latency, "downloadThroughput": -1, "uploadThroughput": -1, "packetLoss": args.loss})
            page.goto(running.url)
            while page.evaluate("document.querySelector('#video').getVideoPlaybackQuality().totalVideoFrames") < 4:
                page.wait_for_timeout(50)
        page.bring_to_front()
        page.click("#main")
        page.wait_for_timeout(1500)
        page.evaluate(WATCH, [BITS, SIDE])
        page.wait_for_timeout(args.seconds * 1000)
        late, at = np.array(page.evaluate("window.seen")).T
        print(f"Picture: {np.median(late):.0f} ms old in the middle, {np.quantile(late, 0.95):.0f} at the worst 5 %, {late.max():.0f} at worst")
        print(f"   {1000 * (len(at) - 1) / np.ptp(at):.0f} a second, and at most {np.diff(at).max():.0f} ms without a new one")

        page.evaluate("addEventListener('keydown', event => { if (event.code == 'KeyW' && !event.repeat) window.pressed = Date.now() }, true)")
        delays = []
        for i in range(args.presses):
            page.wait_for_timeout(700 + 7 * i)
            robot.told = None
            page.keyboard.down("w")
            page.wait_for_timeout(250 + 2 * args.latency)
            page.keyboard.up("w")
            if robot.told:
                delays.append(robot.told * 1000 - page.evaluate("window.pressed"))
        if delays:
            print(f"Key: {np.median(delays):.0f} ms until the robot starts to walk, {max(delays):.0f} at worst")
        if len(delays) < args.presses:
            print(f"   {args.presses - len(delays)} of {args.presses} never got there")
        browser.close()
    running.stop()


if __name__ == "__main__":
    main()
