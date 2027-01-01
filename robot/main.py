"""Starts the robot and the page to drive it.

    uv run main.py                   # the simulated robot
    uv run main.py --real --strap    # on the robot's own computer, the first times, while he hangs on a strap
    uv run main.py --real            # he lies on the floor, and gets up when somebody presses Carry on

With --real, Enter in this window does the same as Carry on. Ctrl+C lets go of all his servos: he falls down.
"""

import argparse
import gc
import ipaddress
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from aiohttp import web

from servo_watch import CALLED, PLUGS

HERE = Path(__file__).parent
PAGE = HERE / "page"
BUILT = PAGE / "dist"
SOURCES = [PAGE / "src", PAGE / "package-lock.json", HERE.parent / "shared" / "messages.json"]
THIS_COMPUTER = "127.0.0.1"
BATTERY_EMPTY = 64  # what this program ends with then: bob.service switches the computer off


def main():
    options = arguments()
    build_page()

    # Imported late, so a wrong option doesn't have to wait for them.
    from diary import FOLDER, Diary
    from own_core import take
    from server import Server, new_loop

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    listen, names, video_from = options.listen, {options.listen}, [options.listen]
    if listen == THIS_COMPUTER:
        names.add("localhost")
    if options.tailscale:
        name, addresses = tailscale()
        names.add(name)
        video_from += addresses

    print(f"Starting the {'real' if options.real else 'simulated'} robot ...", flush=True)
    robot = real_robot(options.strap, options.level) if options.real else simulated_robot(options)
    # A simulated robot's hours don't belong in the real one's diary
    folder = options.diary or (None if robot.SIMULATED else FOLDER)
    server = Server(robot, BUILT, names, video_from, Diary(folder) if folder else None, first=take if options.real else lambda: None)

    if options.real:
        sys.setswitchinterval(0.001)  # so that the page never holds up his round for long
        gc.freeze()  # nor does Python, when it looks for memory to free
        threading.Thread(target=keyboard, args=(server.control,), daemon=True).start()

    def tell(_):
        at = "localhost" if listen == THIS_COMPUTER else url_host(listen)
        print(f"\nDrive it at http://{at}:{options.port}")
        if options.tailscale:
            print(
                f"and from your other devices at https://{name}\n"
                f"once this is on: tailscale serve --bg {options.port}\n"
                "Everybody on your tailnet who may reach this computer can watch and drive."
            )
        elif listen != THIS_COMPUTER:
            print("Everybody on this network can watch and drive, and nothing is encrypted.")
        print("Ctrl+C stops it.", flush=True)

    try:
        web.run_app(
            server.app, host=listen, port=options.port, print=tell, access_log=None,
            shutdown_timeout=2, loop=new_loop(),
        )
    except OSError as error:
        raise SystemExit(f"Can't listen on {listen}, port {options.port}: {error.strerror}")
    if server.failed:
        raise SystemExit(1)
    if server.empty:
        switch_off()


def simulated_robot(options):
    from simulated import SimulatedRobot

    return SimulatedRobot(options.table, options.pull, options.battery)


def real_robot(strap: bool, level: bool = False):
    from depth_camera import D421
    from extras import Extras
    from hardware import RealRobot
    from level import FILE
    from motion_sensor import I2C, MotionSensor
    from network import Network
    from seeing import Seeing
    from servos import open_port

    if level:
        FILE.unlink(missing_ok=True)
    try:
        port, sensor = open_port(), I2C()
        return RealRobot(port, MotionSensor(sensor), strap, seeing=Seeing(D421), extras=Extras().start(), network=Network().start(), level=FILE)
    except (OSError, ImportError) as error:
        raise SystemExit(f"This isn't the robot's own computer, or its pins aren't set up as robot/pins.toml says: {error}")


def switch_off():
    """With bob.service, systemd does it as soon as this program has ended."""
    from care import SWITCHED_OFF

    print(SWITCHED_OFF, flush=True)
    if "INVOCATION_ID" not in os.environ and shutil.which("systemctl"):  # somebody started it by hand
        os.sync()
        subprocess.run(["sudo", "-n", "systemctl", "poweroff"], check=False)
    raise SystemExit(BATTERY_EMPTY)


def keyboard(control):
    """Enter is Carry on, for whoever stands beside him."""
    for _ in sys.stdin:
        control.confirm()


def arguments():
    parser = argparse.ArgumentParser(description="Starts the robot and the page to drive it.")
    where = parser.add_mutually_exclusive_group()
    where.add_argument(
        "--listen", metavar="ADDRESS", type=one_address, default=THIS_COMPUTER,
        help="one of this computer's own addresses, to let others on that network in "
        "(normally only this computer can open the page)",
    )
    where.add_argument(
        "--tailscale", action="store_true",
        help="also send video to your tailnet, for use with 'tailscale serve'",
    )
    parser.add_argument("--port", type=int, default=8460)
    parser.add_argument(
        "--table", action="store_true", help="start on a table, to see it stop at the edge"
    )
    parser.add_argument(
        "--pull", choices=["power", "program", *PLUGS, *(f"{name} servo" for name in CALLED.values())], metavar="PLUG",
        help="after 15 s this plug comes off for 10 s, to see the robot let go and wake up again: "
        f"power, {', '.join(PLUGS)}, or a single servo, for example \"left hip turn servo\". program: it hangs for 1 s",
    )
    parser.add_argument("--real", action="store_true", help="the real robot, on its own computer")
    parser.add_argument("--strap", action="store_true", help="with --real: he hangs on a strap and asks before every new step")
    parser.add_argument("--level", action="store_true", help="with --real: he finds out anew how his motion sensor sits, on a flat floor")
    parser.add_argument(
        "--battery", type=float, default=90, metavar="PERCENT", help="how full it is. With 5 he soon sits down"
    )
    parser.add_argument(
        "--diary", type=Path, metavar="FOLDER", help="write down how the simulated robot is doing, see diary.py"
    )
    options = parser.parse_args()
    if (options.strap or options.level) and not options.real:
        parser.error("--strap and --level are only for the real robot, together with --real")
    return options


def one_address(text: str) -> str:
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        raise argparse.ArgumentTypeError("give an address in numbers, like 192.168.1.20")
    if address.is_unspecified:
        raise argparse.ArgumentTypeError("that means every network at once, so pick one address")
    if address.is_global:
        raise argparse.ArgumentTypeError("the whole internet could reach that address")
    return str(address)


def url_host(address: str) -> str:
    return f"[{address}]" if ":" in address else address


def tailscale() -> tuple[str, list[str]]:
    """This computer's name and addresses on the tailnet. Only asks, changes nothing."""
    try:
        answer = subprocess.run(
            ["tailscale", "status", "--json"], capture_output=True, check=True, text=True,
            encoding="utf-8",
        )
        this = json.loads(answer.stdout)["Self"]
        return this["DNSName"].rstrip(".").lower(), this["TailscaleIPs"]
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError):
        raise SystemExit("Tailscale isn't running on this computer, or isn't signed in.")


def build_page():
    """The page is TypeScript, so it has to be built once, and again when it changes."""
    files = [file for source in SOURCES for file in (source, *source.rglob("*")) if file.is_file()]
    built = BUILT / "app.js"
    if built.exists() and built.stat().st_mtime > max(file.stat().st_mtime for file in files):
        return
    npm = shutil.which("npm")
    if not npm and built.exists():
        return  # like on the robot, which gets it built
    if not npm:
        raise SystemExit("Building the page needs Node.js 24 or newer: https://nodejs.org")
    print("Building the page ...", flush=True)
    subprocess.run([npm, "ci", "--no-fund", "--no-audit"], cwd=PAGE, check=True)
    subprocess.run([npm, "run", "--silent", "build"], cwd=PAGE, check=True)


if __name__ == "__main__":
    main()
