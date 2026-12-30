"""The 3D model in the simulator: everything in its place, and nothing changes how the robot moves."""

import json

import mujoco
import numpy as np
import pytest

import full_model
from film import Film
from full_model import COVERS, LAYERS
from sim import Bob, build_model, our_robot
from sim_shapes import straight


@pytest.fixture(scope="module")
def full():
    return build_model(our_robot(), full_model.add())


@pytest.fixture(scope="module")
def drawn():
    return json.loads((full_model.export() / "robot.json").read_text(encoding="utf-8"))


def test_walking_and_falling_stay_the_same_to_the_last_digit(full):
    ends = []
    for model in (build_model(our_robot()), full):
        bob = Bob(model)
        bob.drive(0.25, 0, 0.3)
        for _ in range(100):
            bob.tick()
        walked = bob.data.qpos.copy()
        bob.shove(sideways=2.0)
        for _ in range(100):
            bob.tick()
        assert bob.down
        ends.append(np.concatenate([walked, bob.data.qpos, bob.data.qvel]))
    assert (ends[0] == ends[1]).all()


def test_every_part_is_where_the_3d_model_has_it(full, drawn):
    data = straight(full)
    base = data.body("base").xpos
    corners = {}
    for geom in range(full.ngeom):
        name, mesh = full.geom(geom).name, full.geom_dataid[geom]
        if full.geom_group[geom] and mesh >= 0:
            first, count = full.mesh_vertadr[mesh], full.mesh_vertnum[mesh]
            points = full.mesh_vert[first : first + count] @ data.geom_xmat[geom].reshape(3, 3).T
            points = (points + data.geom_xpos[geom] - base) * 1000
            corners.setdefault(name.rsplit(" ", 1)[0], []).extend([points.min(0), points.max(0)])
    parts = {part["id"]: part for part in drawn["parts"] if part["layer"] != "wire"}
    assert set(corners) == set(parts)
    for name, found in corners.items():
        low, high = parts[name]["box"]
        assert np.min(found, 0) == pytest.approx(low, abs=0.1), name
        assert np.max(found, 0) == pytest.approx(high, abs=0.1), name


def test_every_wire_is_drawn_from_plug_to_plug(full, drawn):
    data = straight(full)
    scene = mujoco.MjvScene(full, 20_000)
    full_model.Wires(full, full_model.export()).draw(scene, data, steps=1)
    pieces = iter(scene.geoms[: scene.ngeom])
    for wire in drawn["wires"]:
        path = np.array([at for _, *at in wire["path"]])
        for before, after in zip(path, path[1:]):  # one straight piece between each two points
            piece = next(pieces)
            assert (piece.pos - data.body("base").xpos) * 1000 == pytest.approx((before + after) / 2, abs=0.1), wire["id"]
            assert piece.rgba[:3] == pytest.approx([int(wire["color"][i : i + 2], 16) / 255 for i in (1, 3, 5)], abs=0.01)
    assert next(pieces, None) is None


def test_the_loop_at_the_knee_bends_with_it(tmp_path):
    """Its first point stays on the thigh, and its last one follows the shin."""
    duck = full_model.bob()
    knee = duck.model.joint("left_knee").qposadr[0]
    wire = next(wire for wire in duck.wires.wires if [loop[0] for loop in wire["loops"]] == [[knee]])
    ((turning, first, angles, shapes),) = wire["loops"]
    drawn = []
    for angle in (0, 60):
        duck.data.qpos[turning] = np.radians(angle)
        mujoco.mj_forward(duck.model, duck.data)
        scene = mujoco.MjvScene(duck.model, 20_000)
        duck.wires.wires = [wire]
        duck.wires.draw(scene, duck.data, steps=1)
        drawn.append(np.array([geom.pos.copy() for geom in scene.geoms[: scene.ngeom]]))
    moved = np.linalg.norm(drawn[1] - drawn[0], axis=1) * 1000
    long = np.linalg.norm(np.diff(drawn[1], axis=0), axis=1).max() * 1000
    assert moved[first - 1] < 0.5 and moved[-1] > 20 and long < 15


def test_covers_go_see_through_and_off_and_nothing_else_does(full):
    option = mujoco.MjvOption()
    option.geomgroup[:] = 1
    shell = full.geom_group == LAYERS["shell"]
    others = (full.geom_group > 0) & ~shell
    before = full.mat_rgba[full.geom_matid[others]].copy()
    for solid in COVERS.values():
        full_model.set_covers(full, option, solid)
        assert (full.mat_rgba[full.geom_matid[shell], 3] == np.float32(solid)).all()
        assert (full.mat_rgba[full.geom_matid[others]] == before).all()
        assert option.geomgroup[LAYERS["shell"]] == (solid > 0) and option.geomgroup.sum() == 5 + (solid > 0)


def test_a_film_says_what_it_shows(full, tmp_path):
    bob = Bob(full)
    film = Film(full, tmp_path / "test.mp4", full_model.shows())
    for covers in COVERS.values():
        bob.tick()
        film.note(bob.data, 200, covers=covers)
    film.save()
    assert film.file.name == "test-new-head-body-and-legs.mp4"
    assert film.file.stat().st_size > 10_000
