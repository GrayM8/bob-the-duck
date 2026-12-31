"""That his round gets its own core and priority, and nothing else does."""

import logging
import os
import subprocess
import sys
import threading
import types
from configparser import ConfigParser
from pathlib import Path

import pytest

import own_core
from own_core import OTHERS, PRIORITY, ROUND, elsewhere, take

HERE = Path(__file__).parent
FOUR_CORES = hasattr(os, "sched_getaffinity") and os.sched_getaffinity(0) >= OTHERS | {ROUND}


def service() -> dict[str, str]:
    file = ConfigParser(interpolation=None, strict=False, delimiters="=")
    file.optionxform = str
    file.read_string((HERE / "bob.service").read_text(encoding="utf-8"))
    return dict(file["Service"])


def test_bob_service_keeps_the_core_free_and_allows_the_priority():
    says = service()
    assert {int(core) for core in says["CPUAffinity"].split()} == OTHERS and ROUND not in OTHERS
    assert int(says["LimitRTPRIO"]) == PRIORITY
    assert int(says["Nice"]) < 0  # the page's thread must not wait for other programs while the round waits for it
    assert "CPUSchedulingPolicy" not in says and "CPUSchedulingPriority" not in says  # the cameras would get it too


def test_the_readme_keeps_all_other_programs_off_that_core():
    assert f"`CPUAffinity={service()['CPUAffinity']}`" in (HERE / "README.md").read_text(encoding="utf-8")


def pretend(**more) -> tuple[types.SimpleNamespace, list]:
    done = []
    say = lambda name: lambda *what: done.append((name, *what))  # noqa: E731
    return types.SimpleNamespace(
        **{
            "sched_setaffinity": say("core"), "sched_setscheduler": say("priority"), "sched_getaffinity": lambda _: {ROUND},
            "sched_param": lambda number: number, "SCHED_FIFO": 1, "SCHED_RESET_ON_FORK": 0x40000000, **more,
        }
    ), done  # fmt: skip


def test_the_round_takes_both(monkeypatch):
    system, done = pretend()
    monkeypatch.setattr(own_core, "os", system)
    assert take()
    assert done == [("core", 0, {ROUND}), ("priority", 0, 0x40000001, PRIORITY)]


def test_he_runs_without_it_and_says_so(monkeypatch, caplog):
    def no(*_):
        raise PermissionError("not allowed")

    system, _ = pretend(sched_setscheduler=no)
    with caplog.at_level(logging.WARNING):
        monkeypatch.setattr(own_core, "os", system)
        assert not take()
        monkeypatch.setattr(own_core, "os", types.SimpleNamespace())  # not Linux
        assert not take()
        with elsewhere():
            pass
    assert [record.message.count("it may be late") for record in caplog.records] == [1, 1]


@pytest.mark.skipif(not FOUR_CORES, reason="needs Linux with four cores")
def test_only_that_thread_goes_there_and_what_it_starts_stays_away():
    """The priority works only where the system allows it, as on GitHub: see driving.yml. The core always does."""
    import resource

    allowed = resource.getrlimit(resource.RLIMIT_RTPRIO)[0] >= PRIORITY
    assert allowed or "GITHUB_ACTIONS" not in os.environ
    where = "import os; print(sorted(os.sched_getaffinity(0)), os.sched_getscheduler(0) & 0xFF)"
    run = lambda: subprocess.run([sys.executable, "-c", where], capture_output=True, text=True).stdout.strip()  # noqa: E731
    before, found, first = os.sched_getaffinity(0), {}, []

    def body():
        may = take()
        first.append(may and os.sched_getscheduler(0) & 0xFF == os.SCHED_FIFO and os.sched_getparam(0).sched_priority == PRIORITY)
        found["thread"] = os.sched_getaffinity(0)
        with elsewhere():
            found["started"] = run()
        found["after"] = os.sched_getaffinity(0)

    thread = threading.Thread(target=body)
    thread.start()
    thread.join()
    assert found == {"thread": {ROUND}, "started": f"{sorted(OTHERS)} 0", "after": {ROUND}}
    assert os.sched_getaffinity(0) == before and os.sched_getscheduler(0) == os.SCHED_OTHER
    assert first == [True] or not allowed


def test_the_robots_own_thread_takes_it_before_its_first_round():
    """main.py hands it over for the real robot."""
    from server import Server

    robot, order = types.SimpleNamespace(DEPTH=False), []
    robot.read = lambda: order.append("read") or types.SimpleNamespace()
    robot.sights = robot.stop = robot.close = lambda: ()
    made = Server(robot, HERE, {"x"}, ["127.0.0.1"], first=lambda: order.append(threading.current_thread().name))
    made.running, order[:] = False, []
    made.body = threading.Thread(target=made.move, name="robot")
    made.body.start()
    made.body.join(5)
    assert order == ["robot"]
