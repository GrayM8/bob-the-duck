"""Our own trunk frame and neck links in the robot: the right parts, every screw sits where its hole is, and no carbon near the boards."""

import sys
from collections import Counter
from types import SimpleNamespace

import manifold3d
import numpy as np
import pytest
from build123d import GeomType

import check
import design_rules as rules
import new_neck
import printing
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
    names = ("carrier_screw", "deck_screw", "foot_screw", "neck_plate_screw", "cradle_screw", "power_board_screw", "motion_sensor_screw", "battery_bar_screw", "button_screw", "neck_pitch_servo_screw", "left_hip_yaw_servo_screw", "right_hip_yaw_servo_screw",
             "head_yaw_servo_screw", "nod_cheek_screw", "head_yoke_screw", "wire_tray_screw")
    return [item for id, item in items.items() if id.startswith(names)]


def test_only_eight_kinds_of_screws(items):
    assert Counter(item.part.name for item in our_screws(items)) == {"M3 x 16 screw": 8, "M3 x 10 screw": 15, "M3 x 10 round-head screw": 3, "M3 x 8 countersunk screw": 4, "Servo case screw 2 x 6": 18, "Servo case screw 2 x 8": 10, "M2.5 x 6 screw": 4, "M2.5 x 30 screw": 2}


def test_every_screw_has_a_hole_and_a_whole_ring_of_plastic_under_its_head(items, solid):
    """The owner once found a hole that ran into a cutout. This finds that."""
    for screw in our_screws(items):
        through = screw.may_touch[0]
        if through == "power_board" or through == "motion_sensor":
            continue
        thick, inside, outside = {"Servo case screw 2 x 6": (1.0, 1.0, 1.8), "Servo case screw 2 x 8": (1.0, 1.0, 1.8), "M2.5 x 6 screw": (1.0, 1.25, 2.2), "M2.5 x 30 screw": (1.0, 1.25, 2.2)}.get(screw.part.name, (1.6, 1.5, 2.7))
        part = solid(through)
        assert (tube(screw, 0.05, 1.5, 0, inside) ^ part).volume() < 0.05, f"{screw.id} runs into {through}"
        room = 0.3 if inside > 1.2 else 0.35  # the hole is wider than the screw
        near = 0.05
        if screw.part.name.endswith("countersunk screw"):  # its head lies in a cone, so the ring is below that
            near, thick, outside = 1.9, 2.6, 3.4
        ring = tube(screw, near, thick, inside + room, outside)
        assert (ring ^ part).volume() > 0.95 * ring.volume(), f"{screw.id}: the ring under its head is cut open"


def test_every_insert_has_its_hole(items, solid):
    for id, item in items.items():
        if item.part.id.startswith("insert_") and item.held_by and not item.held_by[0].startswith(("left_", "right_")):  # test_new_legs.py has the legs
            around = tube(item, 0.1, 5.7, 2.2, 3.6)
            part = solid(item.held_by[0])
            most = 0.94 if id.startswith("head_insert_ears") else 0.95  # the hearing board's holes are only 3.1 mm above the deck's underside
            assert (around ^ part).volume() > most * around.volume(), f"{id}: less than 1.5 mm of plastic round it"
            assert (tube(item, 0.1, 5.7, 0, 2.0) ^ part).volume() < 0.05, f"{id} has no hole"


def test_every_hole_for_an_insert_has_one(items):
    """An insert that isn't in the model is missing on the shopping list and in the weight. The head's 30 once were."""
    hole = rules.INSERT["M3"].hole / 2
    for id, item in printing.items().items():
        axes = []
        for face in (face for part in shapes.cad(item.part) for face in part.faces() if face.geom_type == GeomType.CYLINDER and abs(face.radius - hole) < 0.02):
            way, middle = np.array(tuple(face.axis_of_rotation.direction)), np.array(tuple(face.center()))
            at = np.array(tuple(face.axis_of_rotation.position))
            at = at + (middle - at) @ way * way
            if not any(np.linalg.norm(np.cross(at - other, way)) < 0.05 and np.linalg.norm(at - other) < 8 for other in axes):  # one hole can have several faces
                axes.append(at)
        there = [one for one in items.values() if one.part.id.startswith("insert_") and one.held_by[0] == item.id]
        assert len(axes) == len(there), f"{id} has {len(axes)} holes for inserts, but {len(there)} inserts"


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


STANDS = ("trunk_bottom", "trunk_top_front", "neck_plate", "trunk_top_back", "battery_cradle", "battery_bar", "adapter_holder", "nod_cheek", "head_yoke", "wire_tray", "neck_left_plate", "neck_right_plate",
          "head_servo_mount", "left_hip_upper", "right_hip_upper")  # these print without supports, or almost. printing.py says which way up


@pytest.mark.parametrize("id", STANDS)
def test_nothing_starts_printing_in_the_air(solid, id):
    mesh = solid(id).to_mesh()
    stands_well((mesh.vert_properties[:, :3], mesh.tri_verts), printing.way_up(printing.items()[id]))


def test_the_turn_link_stands_on_its_foot():
    """It prints tilted. The file for the printer has it turned already, with something below everything that hangs."""
    v, f = drawn.head_neck_link_to_print().tessellate(0.01, 0.1)
    stands_well((np.array([tuple(p) for p in v]), np.array(f)), (0, 0, 1))


def stands_well(mesh, up):
    part = SimpleNamespace(mesh=(np.array(mesh[0], float), np.array(mesh[1], int)))
    assert check_frame.layers(part, np.array(up))[0].sum() * 0.25**2 > 200, "it would stand on too little"
    assert not check_frame.in_the_air(part, np.array(up))
