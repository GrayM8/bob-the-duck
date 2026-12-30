import numpy as np

from find_room import Space, dots, inside, parts_by_id, roomiest
from shapes import from_cad


def surface(solid):
    points, _, faces = from_cad(solid)
    return dots(points, faces)


def hollow_cube():
    """40 mm outside with 2 mm walls, open in front like a drawer."""
    from build123d import Box, Pos

    return Box(40, 40, 40) - Pos(2, 0, 0) * Box(40, 36, 36)


def test_the_roomiest_place_is_the_middle():
    room, places = roomiest(Space([surface(hollow_cube())]), (10, 10, 10))
    assert room in (12, 13)
    assert (np.abs(places) <= 5).all()


def test_the_inside_of_a_solid_part_is_taken():
    from build123d import Box

    filled = Space([surface(hollow_cube()), surface(Box(30, 30, 30))])
    assert roomiest(filled, (10, 10, 10)) is None


def test_what_moves_past_takes_room():
    way = np.array([[0, 0, z] for z in range(-18, 19)], float)
    room, places = roomiest(Space([surface(hollow_cube())], [way]), (10, 10, 10))
    assert room < 6 and (np.abs(places[:, :2]).max(1) > 5).all()


def test_parts_can_be_named():
    assert {"raspberry_pi_5", "wide_camera", "sts3215"} <= set(parts_by_id())


def test_a_room_can_be_kept_free():
    from build123d import Box, Pos

    points, _, faces = from_cad(Pos(-3, 0, 0) * Box(30, 30, 30))
    assert roomiest(Space([surface(hollow_cube())], rooms=[(points, faces)]), (10, 10, 10)) is None
    points, _, faces = from_cad(Pos(35.5, 20.5, 20) * Box(50, 20, 200))  # from 10.5 to beyond the grid
    assert inside(points, faces, (40, 40, 40)).sum() == 29 * 20 * 40
