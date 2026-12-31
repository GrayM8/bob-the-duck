"""Starts the robot and the page to drive it: uv run main.py

There is only the simulated robot so far, so that is the one it starts.
"""

import argparse
import ipaddress
import json
import logging
import shutil
import subprocess
from pathlib import Path

from aiohttp import web

from servo_watch import PLUGS, SERVOS

HERE = Path(__file__).parent
PAGE = HERE / "page"
BUILT = PAGE / "dist"
SOURCES = [PAGE / "src", PAGE / "package-lock.json", HERE.parent / "shared" / "messages.json"]
THIS_COMPUTER = "127.0.0.1"


def main():
    options = arguments()
    build_page()

    # Imported late, so a wrong option doesn't have to wait for them.
    from diary import FOLDER, Diary
    from server import Server, new_loop
    from simulated import SimulatedRobot

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    listen, names, video_from = options.listen, {options.listen}, [options.listen]
    if listen == THIS_COMPUTER:
        names.add("localhost")
    if options.tailscale:
        name, addresses = tailscale()
        names.add(name)
        video_from += addresses

    print("Starting the simulated robot ...", flush=True)
    robot = SimulatedRobot(options.table, options.pull, options.battery)
    # A simulated robot's hours don't belong in the real one's diary
    folder = options.diary or (None if robot.SIMULATED else FOLDER)
    server = Server(robot, BUILT, names, video_from, Diary(folder) if folder else None)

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
        "--pull", choices=["power", "program", *PLUGS, *SERVOS], metavar="PLUG",
        help="after 15 s this plug comes off for 10 s, to see the robot let go and wake up again: "
        f"power, {', '.join(PLUGS)}, or a single servo like left hip yaw. program: it hangs for 1 s",
    )
    parser.add_argument(
        "--battery", type=float, default=90, metavar="PERCENT", help="how full it is. With 5 he soon sits down"
    )
    parser.add_argument(
        "--diary", type=Path, metavar="FOLDER", help="write down how the simulated robot is doing, see diary.py"
    )
    return parser.parse_args()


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
