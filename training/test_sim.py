import subprocess
import sys

import mujoco
import numpy as np
import pytest

import sim
from sim import HEAD, TICK, Duck, Bob, build_model, our_robot


@pytest.fixture(scope="module", params=["stock", "ours"])
def duck(request):
    return Bob() if request.param == "ours" else Duck()


def run(duck, seconds, **command):
    """Stand for a second, then drive. Returns distance forward, sideways, and turned."""
    duck.reset()
    for _ in range(int(1 / TICK)):
        duck.tick()
    start, turned, last = duck.position, 0.0, duck.heading
    duck.drive(**command)
    for _ in range(int(seconds / TICK)):
        duck.tick()
        assert not duck.fallen
        turned += (duck.heading - last + np.pi) % (2 * np.pi) - np.pi
        last = duck.heading
    return *(duck.position - start)[:2], turned


def test_pushes_a_body_where_it_should():
    """Not at the body's middle of mass, which for "base" is up at the neck."""
    bob = Bob()
    base = bob.model.body("base").id
    place, force = bob.data.xpos[base] + [0.05, 0, 0.03], np.array([10.0, -5.0, 0.0])
    bob.push_at(base, place, force)
    ours, right = np.zeros(bob.model.nv), np.zeros(bob.model.nv)
    push = bob.data.xfrc_applied[base]
    mujoco.mj_applyFT(bob.model, bob.data, push[:3], push[3:], bob.data.xipos[base], base, ours)
    mujoco.mj_applyFT(bob.model, bob.data, force, np.zeros(3), place, base, right)
    assert ours == pytest.approx(right, abs=1e-9)


def test_stands_still(duck):
    forward, sideways, turned = run(duck, 5)
    assert abs(forward) < 0.05 and abs(sideways) < 0.05 and abs(turned) < 0.1


def test_walks_forward(duck):
    assert run(duck, 8, forward=0.15)[0] > 0.7


def test_walks_backward(duck):
    assert run(duck, 8, forward=-0.15)[0] < -0.25


def test_walks_sideways(duck):
    assert run(duck, 8, sideways=0.2)[1] > 0.6


def test_turns(duck):
    assert run(duck, 8, turn=1.0)[2] > np.pi


def test_our_walk_is_faster():
    assert run(Bob(), 8, forward=0.3)[0] > 1.8


def test_our_head_moves_while_walking():
    bob = Bob()
    look = np.array([0.3, -0.2, 1.0, 0.2])
    bob.drive(forward=0.25)
    angles = []
    for _ in range(int(4 / TICK)):
        bob.head_pose += np.clip(look - bob.head_pose, -0.02, 0.02)
        bob.tick()
        assert not bob.fallen
        angles.append([bob.data.joint(joint).qpos[0] for joint in HEAD])
    # Over whole steps, because the neck also counters the sway of every step.
    assert np.allclose(np.mean(angles[-2 * round(bob.STEP_PERIOD / TICK):], axis=0), look, atol=0.15)


def leaning(level, seconds=5, **command):
    """How far body and head lean to the left, in degrees, and what the neck was told."""
    bob = Bob()
    bob.LEVEL = level
    bob.reset()
    bob.drive(**command)
    leans, told = [], []
    for _ in range(int(seconds / TICK)):
        bob.tick()
        # How far the left side of each points down. The head's own axes are as it was drawn.
        sides = [bob.data.body(part).xmat.reshape(3, 3)[2, 1] for part in ("base", "head_assembly")]
        leans.append(-np.degrees(np.arcsin(sides)))
        told.append(np.degrees(bob.targets[bob.head]))
    after = int(2 / TICK)
    return *np.array(leans[after:]).T, np.ptp(told[after:], axis=0)


def test_the_head_leans_with_the_body_but_less():
    body, head, told = leaning(Bob.LEVEL, forward=0.3)  # it sways most when it walks fast, about 4 degrees
    assert np.ptp(body) > 3
    assert 0.45 < np.ptp(head) / np.ptp(body) < 0.85
    assert np.corrcoef(body, head)[0, 1] > 0.7  # at the same moment, but for small wobbles
    assert (-head * np.sign(body)).max() < 1  # and never the other way
    assert told[0] == 0  # the lowest joint stays out of it


def test_a_still_neck_leans_as_much_as_the_body():
    body, head, _ = leaning(None, forward=0.1)
    assert np.ptp(head) == pytest.approx(np.ptp(body), rel=0.1)


def test_the_neck_keeps_quiet_while_standing():
    _, head, told = leaning(Bob.LEVEL)
    assert np.ptp(head) < 0.5 and told.max() < 0.8  # it still settles to how he leans while he stands


def test_the_neck_leaves_getting_up_alone():
    bob = Bob()
    knock_over(bob, sideways=2.0)
    while bob.doing != "lying":
        bob.tick()
    held = bob.targets[bob.head].copy()
    while bob.doing == "lying":
        assert (bob.targets[bob.head] == held).all()
        bob.tick()
    assert bob.doing == "getting up"
    asked = bob.keep_off_the_stops(bob.stand + sim.GETUP_SCALE * bob.action)
    turn_and_tilt = bob.head[2:]  # the nod also keeps the shells apart
    assert bob.targets[turn_and_tilt] == pytest.approx(asked[turn_and_tilt])


def test_survives_a_small_shove(duck):
    run(duck, 2, forward=0.15)
    duck.shove(sideways=0.3)
    for _ in range(int(3 / TICK)):
        duck.tick()
        assert not duck.fallen


def test_our_parts_are_where_the_file_says():
    robot = our_robot()
    model, parts = build_model(robot), robot["part"]
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(model, data)
    for part in parts:
        body = data.body(part["name"])
        assert np.allclose(body.xpos * 1000, part["at"], atol=0.1)
        assert np.allclose(body.xmat.reshape(3, 3), np.eye(3), atol=0.01)


def test_every_section_weighs_what_the_3d_model_says():
    robot = our_robot()
    model = build_model(robot)
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(model, data)
    for name, section in robot["section"].items():
        parts = model.body_weldid == model.body_weldid[model.body(name).id]
        grams = model.body_mass[parts] * 1000
        middle = (grams @ data.xipos[parts] / grams.sum() - data.body("base").xpos) * 1000
        assert grams.sum() == pytest.approx(section["grams"])
        assert middle == pytest.approx(section["at"], abs=0.1)
    assert model.body_mass.sum() == pytest.approx(sum(s["grams"] for s in robot["section"].values()) / 1000)


def knock_over(duck, **push):
    duck.reset()
    duck.shove(**push)
    for _ in range(int(2 / TICK)):
        duck.tick()
        if duck.fallen:
            return
    pytest.fail("it is still standing")


def test_notices_a_fall(duck):
    knock_over(duck, forward=-2.0)
    assert duck.down


@pytest.mark.parametrize(
    "push, falls, may_miss",
    [({"forward": 2.0}, 3, 1), ({"forward": -2.0}, 8, 2), ({"sideways": 2.0}, 3, 1), ({"sideways": -2.0}, 3, 1)],
)
def test_gets_up_and_walks_on(push, falls, may_miss):
    """With get-up v4 he is up within two goes after all pushes like these, only from his back he needs a third one in
    1 of 16. Falls that are nearly the same end the same, so from there it takes more of them, further apart. By chance
    that fails once in 100 times."""
    told, missed = [], 0
    for off in np.linspace(-0.15, 0.15, falls):
        fine, said = gets_up_and_walks_on({"forward": off, "sideways": off} | {way: v + off for way, v in push.items()})
        told.append(said)
        missed += not fine
        if missed > may_miss or len(told) - missed >= falls - may_miss:
            break
    assert missed <= may_miss, told


def gets_up_and_walks_on(push) -> tuple[bool, str]:
    bob = Bob()
    knock_over(bob, **push)
    for k in range(int(2 * bob.STUCK / TICK)):  # after STUCK he drops and tries again, so this is time for two goes
        bob.tick()
        if not bob.down:
            break
    else:
        return False, "still down after two goes"
    said, start = f"up after {k * TICK:.1f} s", bob.position
    bob.drive(forward=0.25)
    for k in range(int(4 / TICK)):
        if bob.down:
            return False, f"{said}, down again {k * TICK:.1f} s later"
        bob.tick()
    far = np.linalg.norm((bob.position - start)[:2])
    return far > 0.6, f"{said}, {far:.2f} m in 4 s"


@pytest.mark.parametrize("model", ["datasheet", "measured"])
def test_lets_go_in_a_fall_and_only_then(model):
    robot = our_robot()
    robot["servo"]["model"] = model
    bob = Bob(build_model(robot), robot=robot)
    for push in ({"forward": 0.35}, {"sideways": -0.35}):  # it catches these
        bob.reset()
        bob.shove(**push)
        for _ in range(100):
            bob.tick()
            assert bob.doing == "walking"

    bob.reset()
    bob.shove(forward=1.5)
    did = []
    for _ in range(200):
        bob.tick()
        if bob.doing != (did[-1] if did else "walking"):
            did.append(bob.doing)
            if bob.doing == "falling":
                assert bob.upright > 0.5  # still early in the fall
        if bob.doing == "falling":
            assert not bob.data.actuator_force.any()
    assert did[:3] == ["falling", "lying", "getting up"]


def test_the_walk_never_aims_at_an_end_stop():
    bob = Bob()
    bob.drive(forward=0.45)
    aimed = []
    for i in range(140):
        if i == 60:
            bob.shove(-0.9, 0.9)
        bob.tick()
        if bob.doing == "walking":
            aimed.append(bob.targets[bob.legs])
            asked = bob.stand[bob.legs] + bob.ACTION_SCALE * bob.action
            within = np.abs(asked - aimed[-1]) < 1e-9
            assert within.any()  # the others go where the walk wants them
    room = 0.999 * bob.ROOM
    assert (np.array(aimed) > bob.low[bob.legs] + room).all()
    assert (np.array(aimed) < bob.high[bob.legs] - room).all()


def test_can_be_told_to_stay_down():
    bob = Bob()
    knock_over(bob, sideways=2.0)
    while bob.doing != "getting up":
        bob.tick()
    for _ in range(int(0.5 / TICK)):
        bob.tick()
    bob.hold = True
    for _ in range(int(3 / TICK)):
        bob.tick()
        assert bob.doing == "lying"
    bob.hold = False
    for _ in range(int(8 / TICK)):
        bob.tick()
    assert not bob.down


def test_stays_down_without_the_get_up_policy():
    bob = Bob(getup=None)
    knock_over(bob, sideways=2.0)
    for _ in range(int(3 / TICK)):
        bob.tick()
    assert bob.fallen


def test_the_head_keeps_to_its_rule():
    rng = np.random.default_rng(0)
    neck, nod, tilt = (rng.uniform(*sim.LIMITS[j], 2000) for j in ("neck_pitch", "head_pitch", "head_roll"))
    kept = sim.keep_head(neck, nod, tilt)
    lean, tip = np.degrees(neck + kept), np.degrees(np.abs(tilt))
    assert (lean >= -(55 - 2 * tip) - 1e-6).all() and (lean <= 30 - tip / 2 + 1e-6).all()
    assert (np.degrees(np.abs(kept)) + tip <= 60 + 1e-6).all()
    fine = np.array([0.0, 0.3, 0.1])
    assert sim.keep_head(*fine) == pytest.approx(0.3)


def test_the_legs_keep_to_the_rules_for_joints_turned_together():
    rng = np.random.default_rng(0)
    low, high = np.array([sim.LIMITS[joint] for joint in sim.JOINTS]).T
    for _ in range(300):
        kept = dict(zip(sim.JOINTS, np.degrees(sim.rein_in(rng.uniform(low, high))), strict=True))
        for side, sign in (("left", 1), ("right", -1)):
            turn, lean, swing = (sign * kept[f"{side}_hip_{j}"] for j in ("yaw", "roll", "pitch"))
            assert abs(turn) <= sim.TURN_AND_LEAN - max(-lean, 0) + 1e-6
            assert turn <= max(sim.TURN_AND_SWING - max(-swing, 0), 0) + 1e-6
            assert kept[f"{side}_knee"] + kept[f"{side}_ankle"] <= sim.KNEE_AND_ANKLE + 1e-6
    stand = np.array([sim.STAND.get(joint, 0.0) for joint in sim.JOINTS])
    assert (sim.rein_in(stand) == stand).all()


def test_the_judge_starts():
    """A test, because the other ones import judge.py without its options."""
    done = subprocess.run([sys.executable, "judge.py", "--help"], cwd=sim.HERE, capture_output=True)
    assert done.returncode == 0, done.stderr.decode()


def test_antennas_bend_out_of_the_way():
    """The floor must not push on the thin rods, or he falls onto two stiff struts. Their hubs and the hood do land."""
    model = sim.build_model(sim.our_robot())
    lands = {model.body(b).name for b, on in zip(model.geom_bodyid, model.geom_conaffinity, strict=True) if on}
    assert not {"left_antenna", "right_antenna"} & lands
    assert {"left_antenna_hub", "right_antenna_hub", "head_hood"} <= lands


# Thin parts that may push on the floor, because they lie flat on something stiff, or sit inside where the floor never gets
BACKED = {
    "head_pad_left": "on the hood",
    "head_pad_right": "on the hood",
    "head_face": "on the carrier, with four screws",
    "head_assembly": "the lid of the tilt servo, inside",
    "trunk_assembly": "the lid of the neck servo, inside",
    "speaker_clamp": "inside the head",
    "battery_latch": "2.5 mm behind the tail's white face, where the floor never gets",
}


def test_nothing_thin_holds_him_up():
    """The floor pushes on every part as if it were stiff. A long thin one, whatever its name, would give way like a spring
    instead: it must not touch the floor, or needs a place in BACKED. An antenna once took 1,290 N in a fall."""
    model = sim.build_model(sim.our_robot())
    found = {}
    for geom, on in enumerate(model.geom_conaffinity):
        thick, wide, long = sorted(2000 * model.geom_size[geom])  # mm
        name = model.body(model.geom_bodyid[geom]).name
        if on and name != "world" and name not in BACKED:
            found[name] = min(found.get(name, 1e9), 3 * 2000 * wide * thick**3 / 12 / long**3)  # N/mm at its tip, of plastic
    thin = {name: round(float(k), 2) for name, k in found.items() if k < 3}
    assert not thin, f"these would bend away, so take them off the floor in build_model() or put them into BACKED: {thin}"
