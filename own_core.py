"""His 20 ms round has one of the Pi's four cores for itself, and a priority that no other program gets.

Two files keep everything else off that core: /etc/systemd/system.conf for all programs, see README.md, and bob.service for
what he starts himself, such as the page and the cameras. Only the round's own thread goes there, with take().

bob.service also gives the rest of his program Nice=-10. Python lets only one thread run at a time, so if some other program
held up the page's thread at the wrong moment, the round would wait for it too, whatever its own priority is.
"""

import logging
import os
from contextlib import contextmanager

log = logging.getLogger("own_core")

ROUND = 3  # the core of the round
OTHERS = {0, 1, 2}
PRIORITY = 40  # real-time, 1 to 99. Only the kernel's own threads for the wires are above it, at 50: they bring him the servos' bytes


def take() -> bool:
    """Call it in the round's own thread. Says no when that isn't allowed, as when somebody started him by hand. He runs
    without it too, only less surely on time."""
    try:
        os.sched_setaffinity(0, {ROUND})  # 0 is only the thread that calls this
        # Whatever that thread starts begins without the priority
        os.sched_setscheduler(0, os.SCHED_FIFO | os.SCHED_RESET_ON_FORK, os.sched_param(PRIORITY))
        return True
    except (AttributeError, OSError) as error:  # not Linux, fewer cores, or not allowed
        log.warning("His round couldn't get its own core and priority (%s), so it may be late. bob.service allows both.", error)
        return False


@contextmanager
def elsewhere():
    """What the round's thread starts in here runs on the other cores, not on its own one."""
    if not hasattr(os, "sched_getaffinity") or (here := os.sched_getaffinity(0)) != {ROUND}:
        yield
        return
    os.sched_setaffinity(0, OTHERS)
    try:
        yield
    finally:
        os.sched_setaffinity(0, here)
