import numpy as np
import pytest

from rooms import BOX, STUFF, Home, Thing, make_home
from sensors import DepthCamera, ToF, World

AHEAD = np.eye(3)


def wall(stuff: str, far: float, wide: float = 4.0) -> World:
    """A wall, or a post, this far ahead of a sensor 1 m above the floor."""
    return World(Home([Thing("wall", BOX, stuff, (far + 0.05, 0, 1.5), (0.05, wide / 2, 1.5))]))


def look(sensor, world, times=1) -> np.ndarray:
    pose = np.array([0.0, 0.0, 1.0]), AHEAD
    return np.array([sensor.read(world, [pose]) for _ in range(times)])


@pytest.fixture
def rng():
    return np.random.default_rng(1)


def test_the_small_sensor_reads_as_far_as_its_datasheet_says(rng):
    # A gray sheet up to 2.45 m in the dark, seen by 90 % of the inner zones.
    sensor = ToF(rng, ToF.DARK)
    inner = np.arange(64).reshape(8, 8)[3:5, 3:5].ravel()

    def share(far):
        return np.isfinite(look(sensor, wall("grey fabric", far), 40)[:, inner]).mean()

    # Our gray fabric is almost twice as bright as the sheet, so it goes sqrt(0.30 / 0.17) further.
    assert share(3.0) > 0.8 and share(3.9) < 0.3


def test_the_small_sensor_measures_right_and_loses_range_on_a_robot(rng):
    reach = look(ToF(rng), wall("wall paint", 0.8), 40)[:, 27]
    assert abs(np.nanmean(reach) - 0.8) < 0.05 and np.nanstd(reach) < 0.03
    assert np.isnan(look(ToF(rng), wall("wall paint", 2.0))).all()


def test_the_depth_camera_gets_worse_with_distance_squared(rng):
    camera = DepthCamera(rng)

    def noise(far):
        depth = look(camera, wall("wall paint", far))[0] * camera.along
        above = camera.beams[:, 2] > 0
        assert abs(np.nanmedian(depth[above]) - far) < 0.01
        return np.nanstd(depth[above])

    assert 3 < noise(2.0) / noise(1.0) < 5
    assert 0.01 < noise(2.0) < 0.03  # 0.75 % of 2 m was measured on a D435


def test_the_depth_camera_is_blind_up_close(rng):
    assert np.isnan(look(DepthCamera(rng), wall("wall paint", 0.12))).all()
    seen = np.isfinite(look(DepthCamera(rng), wall("wall paint", 0.3))[0]).reshape(67, 120)
    assert not seen[:, :12].any() and seen[:, 20:].mean() > 0.9  # only one eye sees the left edge
    assert np.isfinite(look(ToF(rng), wall("wall paint", 0.12))).any()


def test_only_the_small_sensor_sees_glass_and_only_head_on(rng):
    def nearest(sensor, turn):
        behind = Thing("wall", BOX, "wall paint", (0.95, 0, 1.5), (0.05, 2, 1.5))
        c, s = np.cos(turn), np.sin(turn)
        glass = Thing("glass door", BOX, "glass", (0.5 * c, 0.5 * s, 1.5), (0.005, 1, 1.5), turn)
        return np.nanmin(look(sensor, World(Home([glass, behind])), 5))

    assert nearest(ToF(rng), 0) < 0.55
    assert nearest(ToF(rng), np.radians(40)) > 0.7
    assert nearest(DepthCamera(rng), 0) > 0.8


def test_a_black_leg_gives_far_fewer_points_than_a_wooden_one(rng):
    camera = DepthCamera(rng)

    def points(stuff):
        reach = look(camera, wall(stuff, 1.0, wide=0.03), 20) * camera.along
        return (np.abs(reach - 1.0) < 0.05).sum()

    assert points("black metal") < 0.5 * points("light wood")


def test_everything_has_its_own_material_also_when_a_person_walks_about():
    home = next(home for home in map(make_home, range(20)) if home.standing)
    world = World(home)
    names = [world.model.geom(i).name for i in range(world.model.ngeom)]
    assert names != ["floor", *(f"home {i}" for i in range(len(home.things)))]  # not in order
    for i, thing in enumerate(home.things):
        number = names.index(f"home {i}")
        assert world.matte[number] == STUFF[thing.stuff].matte
        assert world.width[number] == thing.width
