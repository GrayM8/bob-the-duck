"""The edge guard, first against a made-up edge and then in the simulator."""


import numpy as np
import pytest

from control import Control
from edges import Edges
from judge_edges import Edge, run_edge
from nearby import Sight, wide_gaps
from robot import State

TICK = 0.02
HERE = np.zeros(3)


def flat_floor(side: float = 0.0) -> Sight:
    """What a perfect depth camera sees over free floor when it looks well down, with the
    head turned this far to the left."""
    left, up = np.meshgrid(np.linspace(-0.8, 0.8, 120), np.linspace(-1.5, -0.15, 240))
    ways = np.stack([np.ones(left.size), left.ravel(), up.ravel()], axis=1)
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    c, s = np.cos(side), np.sin(side)
    ways = ways @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    start = np.array([0.1 * c, 0.1 * s, 0.35])
    return Sight(start, ways, -start[2] / ways[:, 2], HERE)


def edge_ahead(at: float, below: float = 0.7, nothing: bool = False) -> Sight:
    """Floor that ends this far ahead. nothing: the camera gets nothing back from down there."""
    sight = flat_floor()
    beyond = sight.start[0] + sight.ways[:, 0] * sight.reach > at
    sight.reach[beyond] *= np.nan if nothing else (sight.start[2] + below) / sight.start[2]
    return sight


def dark_patch(near: float, far: float) -> Sight:
    sight = flat_floor()
    ahead = sight.start[0] + sight.ways[:, 0] * sight.reach
    sight.reach[(ahead > near) & (ahead < far)] = np.nan
    return sight


def put_down() -> Edges:
    """Somebody put it down here, and it is done looking around, but saw nothing."""
    edges = Edges()
    edges.limit(np.ones(3), HERE, TICK)
    edges.first = None
    return edges


def known(*sights) -> Edges:
    """Done looking around, and this is what it saw, with free floor to its sides."""
    edges = put_down()
    for _ in range(4):
        for sight in (flat_floor(1.1), flat_floor(-1.1), *sights):
            edges.see(sight)
    return edges


def limited(edges: Edges, *walk, seconds=0.1, at=HERE) -> np.ndarray:
    for _ in range(round(seconds / TICK)):
        safe = edges.limit(np.array(walk, float), at, TICK)
    return safe


def test_leaves_it_alone_on_free_floor():
    for walk in ((0.5, 0, 0), (0.25, 0.1, 1.0), (0, 0, 1.2)):
        edges = known(flat_floor())
        assert limited(edges, *walk, at=np.array([0.6, 0, 0])) == pytest.approx(walk)
        assert edges.why == ""


def test_slows_down_and_stops_before_an_edge():
    assert limited(known(edge_ahead(0.8)), 0.5, 0, 0) == pytest.approx([0.5, 0, 0])
    assert 0.05 < limited(known(edge_ahead(0.4)), 0.5, 0, 0)[0] < 0.4
    edges = known(edge_ahead(0.4))
    for x in np.arange(0, 0.23, 0.02):
        limited(edges, 0.1, 0, 0, seconds=TICK, at=np.array([x, 0, 0]))
    close = np.array([0.23, 0, 0])  # its toes are 5 cm from the edge
    assert limited(edges, 0.5, 0, 0, at=close)[0] == 0
    assert edges.why == "edge"
    assert limited(edges, -0.2, 0, 0, at=close)[0] < 0  # the way back is floor it remembers
    assert limited(edges, 0, 0, 1.0, at=close)[2] == 1.0


def test_an_edge_it_gets_no_picture_of_stops_it_too():
    edges = known(edge_ahead(0.4, nothing=True))
    close = np.array([0.24, 0, 0])
    assert limited(edges, 0.25, 0, 0, seconds=1, at=close)[0] == 0
    assert edges.why == "unseen" and edges.look[0] < -0.5
    assert limited(edges, 0.25, 0, 0, seconds=5, at=close)[0] == 0
    assert edges.why == "unseen" and edges.look is None  # now the driver may look on


def test_creeps_over_a_dark_patch_when_there_is_floor_behind_it():
    edges = known(dark_patch(0.45, 0.8))
    close = np.array([0.3, 0, 0])
    assert limited(edges, 0.25, 0, 0, at=close)[0] < 0.05
    assert limited(edges, 0.25, 0, 0, seconds=2, at=close)[0] == pytest.approx(Edges.CREEP)


def test_notices_the_edge_of_a_rug_ahead():
    def rug(at, high):
        sight = flat_floor()
        on_it = sight.start[0] + sight.ways[:, 0] * sight.reach > at
        sight.reach[on_it] *= (sight.start[2] - high) / sight.start[2]
        return sight

    for at, high, sees in ((0.5, 0.008, True), (0.5, 0.002, False), (0.8, 0.008, False)):
        edges = known(rug(at, high))
        assert limited(edges, 0.5, 0, 0)[0] == pytest.approx(0.5)
        assert edges.rug == sees, (at, high)


def test_walks_backward_and_sideways_only_onto_floor_it_has_seen():
    edges = known(flat_floor())
    assert limited(edges, -0.2, 0, 0)[0] == 0
    assert limited(edges, -0.2, 0, 0, at=np.array([1.0, 0, 0]))[0] == pytest.approx(-0.2)


def test_the_driver_can_walk_on_anyway_but_slowly_and_not_forever():
    edges = known(edge_ahead(0.4))
    close = np.array([0.23, 0, 0])
    edges.walk_on()
    assert limited(edges, 0.5, 0, 0, at=close)[0] == pytest.approx(Edges.ANYWAY[1])
    assert limited(edges, 0.5, 0, 0, seconds=Edges.ANYWAY[0], at=close)[0] == 0


def test_looks_around_before_the_first_step_and_after_it_was_carried():
    control, now, looks = Control(Edges()), 0.0, []
    walking = State("standing", 0, 0, 90, "", 30)

    def drive(seconds, state=walking, ahead=1.0):
        nonlocal now
        side = looks[-1][1] if looks else 0.0
        for i in range(round(seconds / TICK)):
            now += TICK
            if i % 3 == 0 and not state.lifted:
                control.see(flat_floor(side))
            control.wish("app", [ahead, 0, 0], [0, 0], now)
            orders = control.step(state, now)
            looks.append(orders.look)
            side = orders.look[1]
        return orders

    drive(0.1, ahead=0)
    assert drive(1).walk[0] == 0 and control.report(None, now)["held_back"] == "looking"
    assert drive(4).walk[0] > 0.25
    down, side = np.degrees(looks).T
    assert down.min() < -30 and side.max() > 45 and side.min() < -45
    assert abs(np.degrees(looks[-1])).max() < 1  # and then it looks ahead again
    drive(1, ahead=0)
    drive(0.2, State("standing", 0, 0, 90, "", 30, lifted=True), ahead=0)
    assert drive(1).walk[0] == 0


@pytest.mark.parametrize("place", ["table", "step", "stairs"])
def test_does_not_walk_off(place):
    assert run_edge(Edge(3, "depth", place=place, how="fast", guard=False))["off"]
    result = run_edge(Edge(3, "depth", place=place, how="fast"))
    assert result["off"] is None and result["closest"] < 0.35


def test_finds_the_floor_again_after_it_got_it_wrong():
    edges = known(flat_floor())
    edges.nearby.tilt = np.array([0.0, 0.06, -0.06])  # as after a stumble
    for _ in range(12):
        edges.see(flat_floor())
    assert np.abs(edges.nearby.tilt).max() < 0.005
    assert len(edges.nearby.drops(0, 0)) == 0


def test_on_a_table_it_forgets_floor_that_it_sees_nothing_of_any_more():
    edges = known(flat_floor())
    there = np.array([0.7]), np.array([0.0])
    sight = edge_ahead(0.6, nothing=True)
    sight.blank = np.isnan(sight.reach)
    for on_table in (False, True):  # at home that would only make it hesitate
        edges.on_table = on_table
        for _ in range(6):
            edges.see(sight)
        assert edges.nearby.footing(*there)[2].all() == on_table


def test_gets_careful_by_itself_once_it_sees_an_edge():
    assert not known(flat_floor()).nearby.careful
    edges = known(edge_ahead(0.6))
    assert edges.nearby.careful
    edges.forget()  # somebody carried it
    edges.see(flat_floor())
    assert not edges.nearby.careful


def test_only_a_wide_gap_counts_as_missing_floor():
    """Beside every chair leg the camera's picture has a narrow one."""
    empty = np.zeros((2, 60), bool)
    empty[0, 10:20] = empty[1, 10:40] = True
    assert not wide_gaps(empty)[0].any()
    assert wide_gaps(empty)[1, 20:30].all() and not wide_gaps(empty)[1, 40:].any()


def test_does_not_shuffle_away_while_it_turns_on_unknown_floor():
    edges = put_down()
    edges.nearby.careful = True
    turned = [limited(edges, 0, 0, 1.0, at=np.array([x, 0, 0]))[2] for x in (0, 0.02, 0.1)]
    assert turned == [1.0, 1.0, 0.0]
