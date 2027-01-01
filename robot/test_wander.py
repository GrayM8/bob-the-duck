from types import SimpleNamespace

import numpy as np
import pytest

from judge_wander import Trial, Wandering, as_good, run
from nearby import Nearby, Sight
from wander import Wander, turn_between

HERE = np.zeros(3)


def flat_floor(wall: float | None = None, at: np.ndarray = HERE) -> Sight:
    """What a perfect sensor sees over free floor, with or without a wall this far ahead."""
    left, up = np.meshgrid(np.linspace(-0.8, 0.8, 80), np.linspace(-0.9, 0.0, 60))
    ways = np.stack([np.ones(left.size), left.ravel(), up.ravel()], axis=1)
    start = np.array([0.1, 0, 0.35])
    with np.errstate(divide="ignore"):
        reach = np.where(ways[:, 2] < 0, -start[2] / ways[:, 2], np.nan)
    if wall:
        reach = np.fmin(reach, wall - start[0])
    length = np.linalg.norm(ways, axis=1)
    return Sight(start, ways / length[:, None], reach * length, at)


def see(wander: Wander, sight: Sight):
    wander.map.move_to(*sight.at[:2])
    wander.map.add(sight)


def drive(wander: Wander, sight=None, seconds=1.0, at=HERE) -> np.ndarray:
    for i in range(round(seconds * 50)):
        if sight and i % 3 == 0:
            see(wander, sight)
        walk = wander.step(at, None, 0.02)
    return walk


def test_the_map_stays_put_while_the_robot_walks():
    nearby = Nearby()
    nearby.move_to(0, 0)
    for _ in range(3):
        nearby.add(flat_floor(wall=1.0))
    before, _ = nearby.things(0, 0)
    assert abs(before[:, 0].min() - 1.0) < 0.05
    nearby.move_to(0.5, 0)
    assert np.allclose(np.sort(nearby.things(0.5, 0)[0][:, 0]), np.sort(before[:, 0] - 0.5))
    nearby.move_to(3.5, 0)  # now it is out of reach behind the robot
    nearby.move_to(0, 0)
    assert len(nearby.things(0, 0)[0]) == 0 and not nearby.floor.any()


def test_stands_still_while_it_sees_nothing():
    wander = Wander(Nearby())
    for _ in range(500):
        assert wander.step(HERE, None, 0.02)[0] == 0


def test_walks_over_free_floor_and_turns_away_from_a_wall():
    assert drive(Wander(Nearby()), flat_floor())[0] > 0.2
    wander = Wander(Nearby())
    walk = drive(wander, flat_floor(wall=0.4))
    assert walk[0] < 0.05 and abs(walk[2]) > 0.3


@pytest.mark.parametrize("wall, doing", [(0.7, "curving"), (0.33, "turning")])
def test_turns_in_a_curve_when_there_is_room(wall, doing):
    wander = Wander(Nearby())
    nearby = wander.map
    nearby.move_to(0, 0)
    nearby.floor[:] = True
    ahead, beside = np.mgrid[wall:0.95:0.02, -0.95:0.95:0.02].reshape(2, -1)
    nearby.there[tuple(nearby.cells(np.stack([ahead, beside])) % nearby.MANY)] = 1
    walk = wander.step(HERE, False, 0.02)
    assert wander.doing == doing and abs(walk[2]) > 0.3
    assert (walk[0] >= wander.settings.curve) == (doing == "curving")


def test_a_stair_down_is_in_the_way():
    sight = flat_floor()
    ahead = sight.start[0] + sight.ways[:, 0] * sight.reach
    beyond = ahead > 0.8  # the floor ends there and goes on 18 cm lower
    sight.reach[beyond] *= (sight.start[2] + 0.18) / sight.start[2]
    wander = Wander(Nearby())
    drive(wander, sight, seconds=2)
    drops = wander.map.drops(0, 0)
    assert 0.76 < drops[:, 0].min() < 0.84  # where the edge is, not where the camera hits
    free, known = wander.look_along(0, 0)
    assert np.minimum(free, known)[np.abs(wander.WAYS).argmin()] < 1.4


def test_steps_back_after_a_bump_and_stays_away():
    wander = Wander(Nearby())
    drive(wander, flat_floor())
    assert wander.step(HERE, 0.0, 0.02)[0] < 0
    walk = drive(wander, flat_floor(), seconds=3)
    assert wander.doing != "backing off" and (walk[0] == 0 or abs(walk[2]) > 0.3)
    assert abs(turn_between(0, wander.way)) > 0.5


def test_steps_back_from_where_it_was_felt_if_it_knows_the_floor_there():
    for bump, known in ((0.0, True), (0.0, False), (0.9, True)):
        wander = Wander(Nearby())
        drive(wander, flat_floor())
        if known:
            for x in np.arange(-0.5, 0.05, 0.05):
                for y in (-0.3, 0.0, 0.3):
                    wander.map.stand(x, y)
        walk = wander.step(HERE, bump, 0.02)
        assert walk == pytest.approx([-0.1 * np.cos(bump), -0.1 * np.sin(bump), 0])
        assert (wander.backing > 1) == known
        x, y, _ = np.mean(wander.felt, axis=0)
        assert np.arctan2(y, x) == pytest.approx(bump)


def test_steps_back_until_it_has_really_got_away():
    def seconds_back(speed, blocked=None):
        wander = Wander(Nearby())
        drive(wander, flat_floor())
        for x in np.arange(-0.5, 0.05, 0.05):
            for y in (-0.3, 0.0, 0.3):
                wander.map.stand(x, y)
        wander.step(HERE, 0.0, 0.02)
        for i in range(500):
            wander.step(np.array([-speed * i * 0.02, 0, 0]), blocked if i > 50 else None, 0.02)
            if wander.doing != "backing off":
                return i * 0.02

    assert seconds_back(0.1) == pytest.approx(1.0, abs=0.1)
    assert seconds_back(0.05) == pytest.approx(2.0, abs=0.1)
    assert seconds_back(0.0) == pytest.approx(4.0, abs=0.1)  # then it tries something else
    assert seconds_back(0.0, blocked=np.pi) == pytest.approx(1.0, abs=0.1)


def test_gets_away_when_it_ends_up_where_it_felt_something():
    wander = Wander(Nearby())
    drive(wander, flat_floor())
    wander.step(HERE, 0.0, 0.02)
    there = np.array([0.17, 0.0, 0.0])
    drive(wander, flat_floor(), seconds=5, at=there)
    assert wander.look_along(0.17, 0.0)[0].max() > 1


def at_an_edge(edge=0.0, wall=2.0, drop=2.0) -> Wander:
    """It walks ahead and an edge, a wall and a drop lie across its way, this far ahead."""
    wander = Wander(Nearby())
    nearby = wander.map
    nearby.move_to(0, 0)
    nearby.floor[:] = True
    for layer, where in ((nearby.rug, edge), (nearby.there, wall), (nearby.drop, drop)):
        ahead, beside = np.mgrid[where - 0.03:where + 0.04:0.02, -0.8:0.8:0.02].reshape(2, -1)
        if where < 1:
            layer[tuple(nearby.cells(np.stack([ahead, beside])) % nearby.MANY)] = 1
    wander.walk, wander.way = np.array([0.25, 0, 0]), 0.0
    return wander


def hang(wander: Wander, seconds: float, **more) -> list:
    """It turns as it is told, but its feet stay where they are. What it did, tick by tick."""
    facing, did = 0.0, []
    for _ in range(round(seconds / 0.02)):
        walk = wander.step(np.array([0, 0, facing]), None, 0.02, **more)
        facing += walk[2] * 0.02
        did.append((wander.doing, np.degrees(facing)))
    return did


def test_walks_askew_when_it_hangs_at_an_edge():
    wander = at_an_edge()
    did = hang(wander, 4.5)
    sides = [side for doing, side in did if doing == "getting over"]
    assert len(sides) * 0.02 == pytest.approx(3.0, abs=0.1)
    assert min(sides) == pytest.approx(-20, abs=3) and max(sides) == pytest.approx(15, abs=6)
    assert np.argmin(sides) < np.argmax(sides)
    assert did[-1][0] == "backing off" and wander.felt  # each side only once


def test_stands_when_its_nose_goes_down_and_steps_back_the_second_time():
    wander = at_an_edge(edge=2.0)
    did = []
    for i in range(200):
        nose = np.radians(8 if i in (10, 60) else 3)
        walk = wander.step(np.array([0, 0, 0]), None, 0.02, nose=nose)
        did.append(wander.doing)
        if i in (10, 60):
            assert walk[0] <= 0
    assert did[11] == "waiting" and did[50] == "walking" and did[60] == "backing off"
    assert wander.touches == 1 and wander.felt


@pytest.mark.parametrize("edge, seconds", [(2.0, 15), (0.0, 300)])
def test_it_soon_forgets_a_shoe_but_not_an_edge(edge, seconds):
    wander = at_an_edge(edge=edge)
    for i in range(61):
        wander.step(np.array([0, 0, 0]), None, 0.02, nose=np.radians(8 if i in (10, 60) else 3))
    assert wander.doing == "backing off" and [until - wander.now for *_, until in wander.felt] == pytest.approx([seconds] * 5)
    for _ in range(50 * 16):
        wander.now += 0.02
    assert (len(wander.in_the_way(0, 0)[0]) > 0) == (seconds > 16)


@pytest.mark.parametrize("always_there", [False, True])
def test_what_came_right_in_front_of_its_feet_goes_again(always_there):
    """Closer than half a meter it can't see the floor. But when it sees the floor behind a shoe again, the shoe is gone."""
    nearby = Nearby()
    nearby.move_to(0, 0)

    def look(sight, seconds):
        for _ in range(round(15 * seconds)):
            nearby.now += 1 / 15
            nearby.add(sight)

    if not always_there:
        look(flat_floor(), 1)
    look(flat_floor(wall=0.42), 1)
    assert len(nearby.things(0, 0)[0]) > 0
    look(flat_floor(), 2)
    close = np.hypot(*nearby.things(0, 0)[0].T) < 0.47
    assert close.any() == always_there


def test_stuck_at_a_shoe_it_keeps_trying_to_get_away():
    """It leans on the shoe and can't step back at once. So it has to stand in between, or blocked.py never lets go."""
    wander = at_an_edge(edge=2.0)
    walks, did = [], []
    for _ in range(500):
        bump = np.pi if wander.backing > 0 and did[-20:].count("backing off") == 20 else None
        walks.append(wander.step(np.array([0, 0, 0]), bump, 0.02, nose=np.radians(22))[0])
        did.append(wander.doing)
    tries = sum(before != "backing off" and now == "backing off" for before, now in zip(did, did[1:]))
    assert 3 <= tries <= 8 and did.count("waiting") > 250 and max(walks[60:]) <= 0.25
    assert wander.touches == 1


def test_two_stumbles_far_apart_are_two_different_things():
    wander = at_an_edge(edge=2.0)
    for i in range(200):
        wander.step(np.array([0.3 * (i >= 60), 0, 0]), None, 0.02, nose=np.radians(8 if i in (10, 60) else 3))
    assert wander.touches == 0 and not wander.felt


def test_starting_over_somewhere_else_is_no_hanging():
    wander = at_an_edge()
    hang(wander, 0.7)  # not long enough yet
    assert wander.doing == "walking"
    wander.start_over()
    wander.walk, wander.way = np.array([0.25, 0, 0]), 0.0
    assert "getting over" not in [doing for doing, _ in hang(wander, 0.6)]


def test_rocking_at_the_edge_is_no_step_further():
    wander = at_an_edge()
    for i in range(50):
        wander.step(np.array([0.025 * np.sin(i / 5), 0, 0]), None, 0.02)
    assert wander.doing == "getting over"


def test_walks_on_once_it_is_over_the_edge():
    wander = at_an_edge()
    hang(wander, 1.0)
    assert wander.doing == "getting over"
    for i in range(100):
        wander.step(np.array([0.002 * i, 0, 0]), None, 0.02)
    assert not wander.tries and not wander.felt and wander.doing in ("walking", "curving")


def test_does_not_step_back_when_something_comes_in_its_way_behind_the_edge():
    wander = at_an_edge(wall=0.6)
    hang(wander, 1.0)
    assert wander.doing == "getting over"
    for i in range(40):
        wander.step(np.array([0.009 * i, 0, 0]), None, 0.02)
    assert not wander.tries and not wander.felt and wander.doing != "backing off"


def test_a_bump_does_not_end_the_tries():
    wander = at_an_edge()
    hang(wander, 1.0)
    assert not wander.step(HERE, 0.0, 0.02).any()  # blocked.py lets go when it stands
    assert wander.step(HERE, None, 0.02)[0] > 0 and wander.doing == "getting over"


@pytest.mark.parametrize("what", [{"edge": 0.15}, {"wall": 0.4}, {"drop": 0.4}])
def test_does_not_push_at_glass_a_wall_or_a_drop(what):
    wander = at_an_edge(**what)
    assert "getting over" not in [doing for doing, _ in hang(wander, 1.5)]
    wander.walk = np.array([0.25, 0, 0])
    wander.step(HERE, 0.0, 0.02)
    assert wander.felt and not wander.tries


def test_the_edge_guard_ends_the_tries():
    wander = at_an_edge()
    hang(wander, 1.0)
    assert wander.tries
    wander.step(HERE, None, 0.02, held=0.02)
    assert not wander.tries
    assert "getting over" not in [doing for doing, _ in hang(wander, 1.5, held=0.5)]


def test_waits_when_somebody_steps_in_front_of_it():
    wander = Wander(Nearby())
    assert drive(wander, flat_floor())[0] > 0.2
    drive(wander, flat_floor(wall=0.7), seconds=0.5)
    assert wander.doing == "waiting" and not wander.walk.any()
    drive(wander, flat_floor(wall=0.7), seconds=3)
    assert wander.doing != "waiting"


def test_a_single_wrong_point_is_not_believed():
    nearby = Nearby()
    nearby.move_to(0, 0)
    nearby.add(Sight(np.array([0, 0, 0.3]), np.array([[1.0, 0, 0]]), np.array([0.8]), HERE))
    assert len(nearby.things(0, 0)[0]) == 0


@pytest.mark.parametrize("home", [2, 5])
def test_wanders_through_a_home_without_bumping_into_furniture(home):
    result = run(Trial(home, "depth", minutes=1))
    assert [b for b in result["bumps"] if b["kind"] != "glass door"] == []
    assert not result["falls"] and result["walked"] > 5


def test_blind_it_bumps_into_things_and_feels_it():
    from wander import Settings

    wandering = Wandering(Trial(5, "blind", settings=Settings(blind=True)))
    felt = 0
    for _ in range(60 * 50):
        wandering.tick()
        felt = max(felt, len(wandering.wander.felt))
    assert wandering.bumps and felt


@pytest.mark.parametrize("thick, stays_off", [(0.008, False), (0.013, True)])
def test_a_thick_rug_is_in_the_way_but_not_when_it_stands_on_it(thick, stays_off):
    def rug_ahead(low, high):
        """Floor at one height, and at another further than 0.65 m ahead."""
        sight = flat_floor()
        for height, there in ((low, False), (high, True)):
            reach = (height - sight.start[2]) / np.minimum(sight.ways[:, 2], -1e-9)
            ahead = (sight.start[0] + sight.ways[:, 0] * reach > 0.65) == there
            sight.reach = np.where(ahead & (sight.ways[:, 2] < 0), reach, sight.reach)
        return sight

    for sight, in_the_way in ((rug_ahead(0, thick), stays_off), (rug_ahead(0, -thick), False)):
        nearby = Nearby()
        nearby.move_to(0, 0)
        for _ in range(6):
            nearby.add(sight)
        assert (len(nearby.things(0, 0)[0]) > 0) == in_the_way


@pytest.mark.parametrize("nose, touched, held", [
    ([9] * 40, True, []),  # 0.8 s is only a stumble
    ([9] * 70, True, [1.38]),
    ([9] * 40 + [3] * 10 + [9] * 40, True, [1.78]),
    ([9] * 70, False, []),  # nobody was there
])
def test_the_judge_counts_how_often_a_shoe_holds_it(nose, touched, held):
    one = SimpleNamespace(held=[], leaning=None, touching={"person": 0} if touched else {}, bob=SimpleNamespace(fallen=False))
    for i, down in enumerate([0] * 50 + nose + [0] * 50):
        one.now, one.nose = i * 0.02, lambda down=down: np.radians(down)
        Wandering.count_held(one)
    assert one.held == pytest.approx(held)


def test_a_new_walk_may_turn_back_a_bit_more_often_but_not_fall_or_hit_harder():
    def homes(back, crossed, hits=100, falls=1, first=0):
        return [{"home": first, "minutes": 4, "sensors": "depth", "gave up": back, "crossed": crossed,
                 "hits": {"walking": hits, "turning": 0}, "falls": [(1.0, "sill")] * falls}]

    assert as_good(homes(12, 474), homes(7, 346))  # walk v3.1 against v2
    assert not as_good(homes(27, 340), homes(5, 386))  # one without the turn at edges
    assert not as_good(homes(12, 474, hits=101), homes(7, 346))
    assert not as_good(homes(12, 474, falls=2), homes(7, 346))
    with pytest.raises(SystemExit):
        as_good(homes(0, 10), homes(0, 10, first=1))
