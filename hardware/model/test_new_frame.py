"""Our own trunk frame and neck links in the robot: the right parts, every screw sits where its hole is, and no carbon near the boards."""

import sys
from collections import Counter
from types import SimpleNamespace

import manifold3d
import numpy as np
import pytest

import check
import new_neck
import robot
import shapes
from core import turned
from parts import trunk

sys.path += [str(trunk.FRAME), str(trunk.FRAME.parent / "design")]
import check_frame  # noqa: E402
import neck_links as drawn  # noqa: E402

neck_links = new_neck.places()


@pytest.fixture(scope="module")
def items():
    return {item.id: item for item in robot.robot().items}


@pytest.fixture(scope="module")
def solid(items):
    built = {}

    def get(id):
        if id not in built:
            built[id] = check.Solid(id, shapes.build(items[id].part).bodies, items[id]).whole
        return built[id]

    return get


def tube(screw, near, far, inside, outside):
    """A ring round a screw, from `near` to `far` mm below its head."""
    ring = manifold3d.Manifold.cylinder(far - near, outside, circular_segments=48)
    if inside:
        ring -= manifold3d.Manifold.cylinder(far - near, inside, circular_segments=48)
    ring = ring.translate((0, 0, -far))
    return ring.transform(np.c_[turned(screw.turn), screw.at])


def our_screws(items):
    names = ("carrier_screw", "deck_screw", "neck_plate_screw", "cradle_screw", "power_board_screw", "motion_sensor_screw", "battery_bar_screw", "button_screw", "neck_pitch_servo_screw", "left_hip_yaw_servo_screw", "right_hip_yaw_servo_screw",
             "head_yaw_servo_screw", "nod_cheek_screw", "head_yoke_screw", "wire_tray_screw")
    return [item for id, item in items.items() if id.startswith(names)]


def test_only_six_kinds_of_screws(items):
    assert Counter(item.part.name for item in our_screws(items)) == {"M3 x 16 screw": 8, "M3 x 10 screw": 15, "M3 x 10 round-head screw": 3, "Servo case screw 2 x 6": 22, "Servo case screw 2 x 8": 4, "M2.5 x 6 screw": 4}


def test_every_screw_has_a_hole_and_a_whole_ring_of_plastic_under_its_head(items, solid):
    """The owner once found a hole that ran into a cutout. This finds that."""
    for screw in our_screws(items):
        through = screw.may_touch[0]
        if through == "power_board" or through == "motion_sensor":
            continue
        thick, inside, outside = {"Servo case screw 2 x 6": (1.0, 1.0, 1.8), "Servo case screw 2 x 8": (1.0, 1.0, 1.8), "M2.5 x 6 screw": (1.0, 1.25, 2.2)}.get(screw.part.name, (1.6, 1.5, 2.7))
        part = solid(through)
        assert (tube(screw, 0.05, 1.5, 0, inside) ^ part).volume() < 0.05, f"{screw.id} runs into {through}"
        room = 0.3 if inside > 1.2 else 0.35  # the hole is wider than the screw
        ring = tube(screw, 0.05, thick, inside + room, outside)
        assert (ring ^ part).volume() > 0.95 * ring.volume(), f"{screw.id}: the ring under its head is cut open"


def test_every_insert_has_its_hole(items, solid):
    for id, item in items.items():
        if item.part.id == "insert_m3" and item.held_by and item.held_by[0] in trunk.PARTS:
            around = tube(item, 0.1, 5.7, 2.2, 3.6)
            part = solid(item.held_by[0])
            assert (around ^ part).volume() > 0.95 * around.volume(), f"{id}: less than 1.5 mm of plastic round it"
            assert (tube(item, 0.1, 5.7, 0, 2.0) ^ part).volume() < 0.05, f"{id} has no hole"


def test_the_weights_match_the_shapes():
    for name, part in trunk.PARTS.items():
        assert part.grams == pytest.approx(trunk.shape(name).volume / 1000 * trunk.WEIGHT[part.material], rel=0.03), name


def test_no_carbon_near_the_power_board(solid):
    """Carbon fiber conducts. The board's copper starts 0.5 mm inside its edge, and its screws leave it 0.2 mm of play."""
    assert trunk.PARTS["trunk_top_back"].material == trunk.ASA
    assert solid("trunk_top_front").min_gap(solid("power_board"), 6) > 2.2


def turned_about(at, axis, degrees):
    """How something moves that turns about an axis through `at`."""
    turn = turned(tuple(np.multiply(axis, degrees)))
    return np.c_[turn, np.subtract(at, turn @ at)]


@pytest.mark.parametrize("board", ["computer", "ears_board"])
def test_no_carbon_near_the_boards_in_the_head(solid, board):
    """They come closest when the head tilts and turns all the way. The links' two lower rear corners are cut off for this."""
    links = [solid("neck_head_link"), solid("nod_cheek")]
    x, y = neck_links.AXIS
    for tilt in (-30, -27, -22, 22, 27, 30):
        tilted = solid(board).transform(turned_about((0, y, neck_links.TILT), (1, 0, 0), tilt))
        assert min(solid(part).min_gap(tilted, 6) for part in ("head_neck_link", "head_yoke")) > 5
        for turn in range(-108, 109, 6):
            seen = tilted.transform(turned_about((x, y, 0), (0, 0, 1), turn))
            assert min(link.min_gap(seen, 6) for link in links) > 3, f"turned by {turn}, tilted by {tilt}"


STANDS = {  # which way is up on the printer. hardware/body/frame/README.md says the same in words
    "trunk_bottom": (0, 0, 1), "trunk_top_front": (1, 0, 0), "neck_plate": (-1, 0, 0), "trunk_top_back": (1, 0, 0), "battery_cradle": (1, 0, 0), "battery_bar": (-1, 0, 0),
    "adapter_holder": (1, 0, 0), "nod_cheek": (0, 1, 0), "head_yoke": (0, 0, -1), "wire_tray": (0, 0, 1), "neck_left_plate": (0, -1, 0), "neck_right_plate": (0, 1, 0),
    "head_servo_mount": (0, 0, 1), "left_hip_upper": (0, 0, -1), "right_hip_upper": (0, 0, -1),
}


@pytest.mark.parametrize("id", STANDS)
def test_nothing_starts_printing_in_the_air(solid, id):
    mesh = solid(id).to_mesh()
    stands_well((mesh.vert_properties[:, :3], mesh.tri_verts), STANDS[id])


def test_the_turn_link_stands_on_its_foot():
    """It prints tilted. The file for the printer has it turned already, with something below everything that hangs."""
    v, f = drawn.head_neck_link_to_print().tessellate(0.01, 0.1)
    stands_well((np.array([tuple(p) for p in v]), np.array(f)), (0, 0, 1))


def stands_well(mesh, up):
    part = SimpleNamespace(mesh=(np.array(mesh[0], float), np.array(mesh[1], int)))
    assert check_frame.layers(part, np.array(up))[0].sum() * 0.25**2 > 200, "it would stand on too little"
    assert not check_frame.in_the_air(part, np.array(up))
