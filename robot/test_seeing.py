"""The depth camera's way into the map, with a pretend camera behind the real robot's program."""

import sys
import time
import types

import mujoco
import numpy as np
import pytest

import seeing as module
from conftest import wait_for
from test_hardware import Drill  # isort: skip  it finds the training folder
import room
from depth_camera import BLOCK, D421, PIXELS, Blocks, CameraTrouble, Lens, Wall
from edges import Edges
from hardware import BLIND, GONE_BLIND
from nearby import Nearby
from control import CAMERA_RESTS
from seeing import Eye, Glance, Seeing, camera_at
from sensors import mount
from sim import HEAD, JOINTS, LIMITS, TICK, Bob, build_model, our_robot


# --- Where his camera is


def test_the_neck_is_the_one_in_the_3d_model():
    bob = Bob(build_model(our_robot(), lambda spec: mount(spec, "depth camera", module.LOOKS_DOWN)))
    rng = np.random.default_rng(0)
    for _ in range(20):
        angles = np.array([rng.uniform(*LIMITS[joint]) for joint in JOINTS])
        bob.data.qpos[:7] = 0, 0, 0, 1, 0, 0, 0
        bob.data.qpos[bob.qpos] = angles
        mujoco.mj_kinematics(bob.model, bob.data)
        place, turn = camera_at([angles[JOINTS.index(joint)] for joint in HEAD])
        site = bob.data.site("depth camera")
        assert place == pytest.approx(site.xpos, abs=1e-4) and turn == pytest.approx(site.xmat.reshape(3, 3), abs=1e-4)


def standing(**hardware) -> Drill:
    """In the room, awake and on his feet."""
    drill = Drill(lying=False, home=room.home(hardware.pop("on_table", False)), **hardware)
    drill.run(10, lambda drill: drill.state.asks)
    drill.carry_on()
    assert drill.run(15, lambda drill: drill.state.doing == "standing")
    drill.run(0.5)  # with the stick in the middle, or he doesn't listen to it
    return drill


@pytest.fixture(scope="module")
def walked():
    """Every picture of some seconds of walking a curve, with where its camera really was."""
    drill = standing(start=(-1.0, 0.0, 0.0))
    really, found = {}, []
    camera, seeing = drill.hardware.camera, drill.robot.seeing
    take, look = camera.picture, seeing.picture

    def picture():
        body = drill.hardware.body
        site, c, s = body.data.site("depth camera"), np.cos(body.heading), np.sin(body.heading)
        level = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        floor = [*body.position[:2], 0.002 * (0 < body.position[0])]  # the rug
        really[camera.time()] = level @ (site.xpos - floor), level @ site.xmat.reshape(3, 3)
        return take()

    def looked(taken):
        glance = look(taken)
        found.append((taken, glance, drill.state.doing))
        return glance

    camera.picture, seeing.picture = picture, looked
    drill.wish[:] = 0.8, 0, 0.3
    drill.run(10)  # at first he looks around
    assert drill.state.sees and seeing.count["pictures"] > 200 and seeing.count["too late"] <= 1  # the very first one
    return [(glance, *really[taken]) for taken, glance, doing in found if doing == "walking"]


def test_knows_where_its_camera_was(walked):
    """Seen from the floor under him. A degree is 2 cm at 1 m."""
    off = [np.abs(glance.start - start).max() for glance, start, _ in walked]
    turned = [np.degrees(np.arccos(np.clip((np.trace(glance.turn.T @ turn) - 1) / 2, -1, 1))) for glance, _, turn in walked]
    print(f"{len(walked)} pictures: place {1000 * np.median(off):.1f} mm off, worst {1000 * max(off):.1f}. "
          f"Turned {np.median(turned):.2f} degrees off, worst {max(turned):.2f}")  # fmt: skip
    assert len(walked) > 50 and np.percentile(off, 95) < 0.012 and np.percentile(turned, 95) < 1.0


# --- What he does with it


def test_the_map_has_floor_and_the_wall():
    drill = standing(start=(1.9, -0.4, 0.0))  # the wall with the window is at 2.99
    drill.run(5)
    nearby, (x, y, facing) = drill.control.edges.nearby, drill.robot.where
    ahead = lambda m: (np.array([[x + m * np.cos(facing)]]), np.array([[y + m * np.sin(facing)]]))  # noqa: E731
    assert not any(part.any() for part in nearby.footing(*ahead(0.5)))
    wall = [m for m in np.arange(0.4, 1.6, 0.02) if nearby.footing(*ahead(m))[1].any()]
    print("something tall from", min(wall))
    assert min(wall) == pytest.approx(1.08, abs=0.1)


@pytest.mark.parametrize("bad", [{}, {"late": 0.15, "holes": 0.35, "sun": 0.3}])
def test_does_not_walk_off_a_table(bad):
    drill = standing(on_table=True, start=(-0.7, 0.9, 0.0), high=0.72)
    for name, value in bad.items():
        setattr(drill.hardware.camera, name, value)
    drill.control.edges.on_table = True
    drill.run(1)
    start = drill.hardware.body.position
    drill.wish[0] = 1.0
    why = set()
    drill.run(14, lambda drill: why.add(drill.control.edges.why))
    walked = np.linalg.norm(drill.hardware.body.position[:2] - start[:2])
    print(bad, f"walked {walked:.2f} m, held back by {why}")
    assert drill.hardware.body.position[2] > 0.8 and drill.state.doing != "fallen"
    assert why & {"edge", "unseen"} and (bad or walked > 0.15)


def test_stops_when_the_camera_goes_silent():
    drill = standing(start=(-1.0, 0.0, 0.0))
    drill.wish[0] = 0.8
    drill.run(6)  # at first he looks around
    assert drill.state.sees and drill.state.doing == "walking"
    drill.hardware.camera.gone = True
    assert drill.run(0.7, lambda drill: drill.control.stopped)
    drill.run(1)
    assert drill.state.problem == GONE_BLIND and drill.state.doing == "standing"

    drill.wish[0] = 0
    drill.carry_on()  # somebody wants to drive him without it
    drill.run(0.5)
    assert not drill.state.problem and drill.state.warning == BLIND
    drill.wish[0] = 0.8
    drill.run(1)
    assert drill.state.doing == "walking"

    drill.control.edges.on_table = True  # but not on a table
    drill.run(1)
    assert drill.state.doing == "standing" and drill.control.held_back() == "unseen"
    drill.control.edges.on_table = False
    drill.control.let_go(drill.page)
    drill.wish[0] = 0
    drill.hardware.camera.gone = False
    drill.run(1)
    assert drill.state.sees and not drill.state.warning


def test_never_wanders_blind():
    drill = Drill()  # without a depth camera
    drill.up()
    drill.control.edges = Edges()
    assert not drill.state.sees and drill.state.warning == BLIND
    for _ in range(100):
        drill.control.wish("wandering", [0, 0, 0] if _ < 10 else [1, 0, 0], [0, 0], drill.time.now)
        assert not drill.control.step(drill.robot.read(), drill.time.now).walk.any()
        drill.time.sleep(TICK)


def test_a_picture_nobody_wants_holds_up_nothing():
    """While he is down, the map takes no pictures."""
    drill = Drill(home=room.home(False))
    drill.run(5)
    seeing = drill.robot.seeing
    assert drill.state.doing == "fallen" and drill.state.sees and seeing.count["pictures"] > 60 and not seeing.asked


# --- When nobody wants anything


@pytest.fixture(scope="module")
def idle():
    """He has stood in the room for a while, facing the table's leg."""
    drill = standing(start=(-1.0, 0.0, 0.0))
    drill.wish[0] = 0.8
    drill.run(6)  # he has looked around, and walked a little
    drill.wish[0] = 0
    drill.run(CAMERA_RESTS + 2)
    return drill


def test_the_camera_rests_while_he_only_stands_and_wakes_before_he_walks(idle):
    drill, seeing, camera = idle, idle.robot.seeing, idle.hardware.camera
    nearby = drill.control.edges.nearby
    assert not camera.dots and drill.state.rests and drill.state.sees and not drill.state.warning and not drill.state.problem
    before, pictures = nearby.there.copy(), seeing.count["pictures"]
    drill.run(3)
    assert (nearby.there == before).all() and seeing.count["pictures"] - pictures <= 1 and drill.state.sees

    drill.wish[0] = 0.8
    began, mapped = drill.time.now, []
    take = seeing.mapped
    seeing.mapped = lambda rest: (mapped.append(drill.time.now), take(rest))[1]
    assert drill.run(2, lambda drill: drill.control.walk.any())
    print(f"walks {drill.time.now - began:.2f} s after somebody pushed the stick, with {len(mapped)} new pictures in his map")
    assert camera.dots and len(mapped) >= module.ENOUGH and drill.time.now - began < 0.5
    drill.run(1)
    assert drill.state.doing == "walking" and not drill.state.rests
    seeing.mapped = take
    drill.wish[0] = 0


@pytest.mark.parametrize("wish, look", [([0, 0, 0], [0, 0.5]), ([0, 0, 0.5], [0, 0])])
def test_it_wakes_for_every_stick(idle, wish, look):
    drill = idle
    drill.wish[:] = 0
    drill.run(CAMERA_RESTS + 1)
    assert drill.state.rests
    drill.control.wish("controller", wish, look, drill.time.now)
    drill.round()
    assert drill.hardware.camera.dots


def test_it_never_rests_where_he_could_fall_off():
    drill = standing(on_table=True, start=(-0.7, 0.9, 0.0), high=0.72)
    drill.control.edges.on_table = True
    drill.run(CAMERA_RESTS + 3)
    assert drill.hardware.camera.dots and not drill.state.rests


def test_a_camera_that_goes_silent_at_rest_still_shows():
    drill = standing(start=(-1.0, 0.0, 0.0))
    drill.run(CAMERA_RESTS + 1)
    assert drill.state.rests
    drill.hardware.camera.gone = True
    drill.run(0.7)
    assert not drill.state.sees and not drill.state.rests and drill.state.problem == GONE_BLIND


def test_after_a_rest_it_waits_until_its_pictures_are_as_full_as_before():
    small = lambda taken, full: types.SimpleNamespace(taken=taken, reach=np.where(np.arange(100) < full, 1.0, np.nan))  # noqa: E731
    coming, dots = [], []
    eye = Eye(types.SimpleNamespace(read=lambda: coming.pop(0), project=dots.append))
    coming[:] = small(0.0, 90), small(1.0, 20)
    good = lambda: (eye.read(), eye.good)[1]  # noqa: E731
    assert good()
    eye.rest(True)
    assert eye.read().taken == 1.0 and not eye.good  # it is still there
    eye.rest(False)
    coming[:] = small(2.0, 20), None, small(2.1, 60), small(2.2, 80)
    assert [good() for _ in range(4)] == [False, False, False, True] and dots == [False, True]
    eye.rest(True), eye.rest(False)
    coming[:] = small(3.0, 30), small(3.9, 30), small(4.0, 30)  # somebody has hung a cloth over it
    assert [good() for _ in range(3)] == [False, False, True]


def test_a_camera_that_takes_long_to_wake_isnt_taken_for_silent(idle):
    drill = idle
    drill.wish[:] = 0
    drill.run(CAMERA_RESTS + 1)
    drill.hardware.camera.sun = 0.9  # so hardly a spot has an answer any more
    drill.wish[0], began = 0.8, drill.time.now
    assert drill.run(2, lambda drill: drill.control.walk.any() or not drill.state.sees)
    print(f"{drill.time.now - began:.2f} s")
    assert drill.state.sees and drill.time.now - began == pytest.approx(module.AT_MOST + 0.2, abs=0.15)


# --- The process of its own


def test_works_in_its_own_process(monkeypatch):
    monkeypatch.setattr(module, "AGAIN", 0.5)
    seeing, edges = Seeing(Wall), Edges()
    longest = 0.0

    def round_():
        nonlocal longest
        seeing.remember(np.zeros(4), np.zeros(10), np.array([0, 0, -1.0]), np.zeros(3))
        start = time.perf_counter()
        for sight in seeing.new():
            if isinstance(sight, Glance):
                sight.start, sight.turn = np.array([0, 0, 0.4]), np.eye(3)
            edges.see(sight)
        longest = max(longest, time.perf_counter() - start)
        time.sleep(0.005)
        return seeing.count["pictures"] > 8 and edges.nearby.floor.sum() > 100 and not seeing.asked

    try:
        wait_for(round_, 60)
        assert seeing.fresh() and seeing.trouble == ""
        print(f"at most {1000 * longest:.1f} ms in a round")
        seeing.process.kill()
        seeing.count.clear()
        wait_for(lambda: round_() and seeing.count["started again"] == 1, 60)
        assert seeing.fresh()

        seeing.rest(True)
        wait_for(lambda: (round_(), seeing.told)[1], 10)
        pictures, still = seeing.count["pictures"], time.monotonic() + 1
        while time.monotonic() < still:
            round_()
            assert seeing.fresh() and seeing.rests
        assert seeing.count["pictures"] == pictures
        seeing.rest(False)
        began = time.monotonic()
        wait_for(lambda: round_() and not seeing.rests, 10)
        print(f"awake after {time.monotonic() - began:.2f} s")
        seeing.answer("wake")  # one too many does no harm
        pictures = seeing.count["pictures"]
        wait_for(lambda: round_() and seeing.count["pictures"] > pictures + 5, 10)
    finally:
        seeing.close()


def test_forgets_a_map_that_comes_back_after_a_fall():
    camera = Wall()
    seeing, nearby = Seeing(lambda: camera, apart=False), Nearby()
    seeing.remember(np.zeros(4), np.zeros(10), np.array([0, 0, -1.0]), np.zeros(3))
    glance = Glance(np.array([0, 0, 0.4]), np.eye(3), np.zeros(3), seeing)
    assert seeing.line.poll()
    nearby.move_to(0, 0)
    glance.add_to(nearby)
    nearby.forget_all()
    nearby.move_to(0, 0)
    for one in seeing.new():
        if not isinstance(one, Glance):
            one.add_to(nearby)
    assert not nearby.floor.any()


# --- The camera itself


def test_makes_blocks():
    picture = np.full((PIXELS[1], PIXELS[0]), 1000, np.uint16)
    picture[:BLOCK, :BLOCK] = 0
    picture[0, :8] = 1000  # a quarter of the first block isn't enough
    picture[:BLOCK, 2 * BLOCK : 3 * BLOCK] = 2000
    picture[0, 2 * BLOCK : 3 * BLOCK] = 9000  # a few wild dots don't matter
    small = Blocks()(picture, 0.001, 5.0)
    assert small.shape == (67, 120) and small.taken == 5.0
    ahead = small.reach * small.beams[:, 0]
    assert np.isnan(ahead[0]) and ahead[1] == pytest.approx(1.0) and ahead[2] == pytest.approx(2.0)
    middle = small.beams.reshape(67, 120, 3)[33, 59:61].mean(0)
    assert middle == pytest.approx([1, 0, 0], abs=0.01)
    assert small.beams[0, 1] > 0 and small.beams[0, 2] > 0  # the first one looks up and to the left


class Frame:
    number, age, known = 0, 0.08, True

    def get_depth_frame(self):
        return self

    def get_frame_number(self):
        return self.number

    def get_data(self):
        return np.full((PIXELS[1], PIXELS[0]), 1500, np.uint16)

    def get_frame_timestamp_domain(self):
        return "global" if self.known else "arrived"

    def get_timestamp(self):
        return 1000 * (time.time() - self.age)


@pytest.fixture
def maker(monkeypatch):
    """Its maker's program, as far as we use it."""
    rs, frame, log = types.ModuleType("pyrealsense2"), Frame(), {"options": {}, "stopped": 0}

    class Pipe:
        def start(self, wanted):
            log["wanted"] = wanted.stream
            return self

        def stop(self):
            log["stopped"] += 1

        def wait_for_frames(self, most):
            if frame.age > 10:
                raise RuntimeError("Frame didn't arrive within 1000")
            return frame

        get_device = first_depth_sensor = get_stream = as_video_stream_profile = lambda self, *_: self
        get_depth_scale = lambda self: 0.001  # noqa: E731
        supports = lambda self, option: option != "emitter"  # noqa: E731
        set_option = lambda self, option, value: log["options"].update({option: value})  # noqa: E731
        get_intrinsics = lambda self: types.SimpleNamespace(fx=310.0, fy=311.0, ppx=241.0, ppy=134.0)  # noqa: E731

    class Config:
        def enable_stream(self, *stream):
            self.stream = stream

    rs.pipeline, rs.config = Pipe, Config
    rs.stream, rs.format = types.SimpleNamespace(depth="depth"), types.SimpleNamespace(z16="z16")
    rs.option = types.SimpleNamespace(emitter_enabled="emitter", global_time_enabled="global time", frames_queue_size="queue")
    rs.timestamp_domain = types.SimpleNamespace(global_time="global")
    monkeypatch.setitem(sys.modules, "pyrealsense2", rs)
    return frame, log


def test_the_real_cameras_class(maker):
    frame, log = maker
    camera = D421()
    assert log["wanted"] == ("depth", 480, 270, "z16", 15) and log["options"] == {"global time": 1, "queue": 1}
    small = camera.read() if frame.number != camera.number else None
    assert time.monotonic() - small.taken == pytest.approx(0.08, abs=0.02)
    assert np.nanmedian(small.reach * small.beams[:, 0]) == pytest.approx(1.5)
    assert camera.blocks.beams == pytest.approx(Blocks(Lens(310.0, 311.0, 241.0, 134.0)).beams)
    frame.number, frame.known = 1, False
    assert time.monotonic() - camera.read().taken == pytest.approx(0.05, abs=0.01)  # a guess, when it can't say
    with pytest.raises(CameraTrouble, match="same picture"):
        camera.read()
    camera.project(False)
    assert "emitter" not in log["options"]  # this one can't switch them
    camera.rs.option.emitter_enabled = "dots"
    camera.project(False)
    assert log["options"]["dots"] == 0
    frame.number, frame.age = 2, 60
    with pytest.raises(CameraTrouble, match="no picture"):
        camera.read()
    assert log["stopped"] == 2


def test_says_so_without_its_makers_program(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyrealsense2", None)
    with pytest.raises(CameraTrouble, match="Python 3.12"):
        D421()


def test_notices_when_somebody_carries_him():
    """By his knees. Never while he stands or walks, or he would look around for nothing."""
    drill = standing(start=(-1.0, 0.0, 0.0))
    lifted = []
    for wish in ([0.8, 0, 0], [-1, 0, 0], [0, 0, 0.8], [0, 0, 0]):
        drill.wish[:] = wish
        drill.run(3, lambda drill: lifted.append(drill.state.lifted))
    assert not any(lifted)
    drill.hardware.hang = 0.45
    assert drill.run(1.5, lambda drill: drill.state.lifted)
    drill.run(0.1)
    assert drill.control.edges.first == 0  # nothing he remembers is where it was
