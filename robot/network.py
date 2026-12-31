"""Whether anybody could reach him over the network. Only he can tell when his own Wi-Fi is gone.

He has a network when one of his connections is up and leads to a router. A router that has answered once has to go on
answering: a Wi-Fi can look fine while the router behind it hangs. One that never answers a ping isn't blamed for it.

**Nobody has tried this on his real computer yet.**
"""

import logging
import socket
import struct
import subprocess
import threading
from pathlib import Path

log = logging.getLogger("network")

EVERY = 5.0  # s between two looks


def router(routes: Path = Path("/proc/net/route"), devices: Path = Path("/sys/class/net")) -> str | None:
    """The address of the router behind a connection that is up, or None. Linux keeps a list of them."""
    try:
        lines = [line.split() for line in routes.read_text().splitlines()[1:]]
    except OSError:
        return None
    for device, goes_to, by, *_ in lines:
        try:
            up = (devices / device / "carrier").read_text().strip() == "1"
        except OSError:  # it can't even be asked when it is off
            continue
        if goes_to == "00000000" and by != "00000000" and up:
            return socket.inet_ntoa(struct.pack("<L", int(by, 16)))
    return None


def answers(address: str) -> bool:
    try:
        return subprocess.run(["ping", "-c", "1", "-W", "1", address], capture_output=True, timeout=3).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


class Network:
    """Looks in a thread of its own, so it never holds up his round."""

    def __init__(self, router=router, answers=answers):
        self.router, self.answers = router, answers
        self.online = True
        self.known = set()  # routers that have answered
        self.over = threading.Event()

    def start(self) -> "Network":
        threading.Thread(target=self.run, name="network", daemon=True).start()
        return self

    def run(self):
        while not self.over.wait(EVERY):
            self.look()

    def close(self):
        self.over.set()

    def look(self):
        address = self.router()
        heard = bool(address) and self.answers(address)
        if heard:
            self.known.add(address)
        online = heard or bool(address) and address not in self.known
        if online != self.online:
            log.info("The network is %s.", "back" if online else "gone")
        self.online = online
