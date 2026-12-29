from itertools import combinations

import mujoco
import numpy as np
import pytest

from sim import HEAD, TICK, Duck, Wigeon, build_model, our_robot


@pytest.fixture(scope="module", params=["stock", "ours"])
def duck(request):
    return Wigeon() if request.param == "ours" else Duck()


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
    assert run(Wigeon(), 8, forward=0.35)[0] > 2.0


def test_our_head_moves_while_walking():
    wigeon = Wigeon()
    look = np.array([0.3, -0.2, 1.0, 0.2])
    wigeon.drive(forward=0.25)
    for _ in range(int(4 / TICK)):
        wigeon.head_pose += np.clip(look - wigeon.head_pose, -0.02, 0.02)
        wigeon.tick()
        assert not wigeon.fallen
    angles = [wigeon.data.joint(joint).qpos[0] for joint in HEAD]
    assert np.allclose(angles, look, atol=0.15)


def test_survives_a_small_shove(duck):
    run(duck, 2, forward=0.15)
    duck.shove(sideways=0.3)
    for _ in range(int(3 / TICK)):
        duck.tick()
        assert not duck.fallen


def test_our_parts_are_where_the_file_says():
    robot = our_robot()
    model, stock, parts = build_model(robot), build_model(), robot["part"]
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(model, data)
    for part in parts:
        body = data.body(part["name"])
        assert np.allclose(body.xpos * 1000, part["at"], atol=0.1)
        assert np.allclose(body.xmat.reshape(3, 3), np.eye(3), atol=0.01)

    printed = robot["body"]["part"].values()
    added = sum(part["grams"] for part in [*parts, *printed]) / 1000
    taken_off = sum(
        stock.body(name).mass[0] - link["mass"]
        for name, link in robot["body"]["link"].items()
    )
    assert model.body_mass.sum() == pytest.approx(stock.body_mass.sum() - taken_off + added)


def test_our_parts_do_not_overlap():
    for one, other in combinations(our_robot()["part"], 2):
        gap = np.abs(np.subtract(one["at"], other["at"])) - np.add(one["size"], other["size"]) / 2
        assert gap.max() >= 0, f"{one['name']} overlaps {other['name']}"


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
    "push", [{"forward": 2.0}, {"forward": -2.0}, {"sideways": 2.0}, {"sideways": -2.0}]
)
def test_gets_up_and_walks_on(push):
    wigeon = Wigeon()
    knock_over(wigeon, **push)
    for _ in range(int(8 / TICK)):
        wigeon.tick()
        if not wigeon.down:
            break
    assert not wigeon.down
    start = wigeon.position
    wigeon.drive(forward=0.25)
    for _ in range(int(4 / TICK)):
        wigeon.tick()
        assert not wigeon.down
    assert np.linalg.norm((wigeon.position - start)[:2]) > 0.6


def test_can_be_told_to_stay_down():
    wigeon = Wigeon()
    knock_over(wigeon, sideways=2.0)
    while wigeon.doing != "getting up":
        wigeon.tick()
    for _ in range(int(0.5 / TICK)):
        wigeon.tick()
    wigeon.hold = True
    for _ in range(int(3 / TICK)):
        wigeon.tick()
        assert wigeon.doing == "lying"
    wigeon.hold = False
    for _ in range(int(8 / TICK)):
        wigeon.tick()
    assert not wigeon.down


def test_stays_down_without_the_get_up_policy():
    wigeon = Wigeon(getup=None)
    knock_over(wigeon, sideways=2.0)
    for _ in range(int(3 / TICK)):
        wigeon.tick()
    assert wigeon.fallen
