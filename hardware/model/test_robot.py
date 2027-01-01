"""The robot's lists make sense, and the exported files say the same."""

import inspect
import json
import re
import struct
import subprocess
import sys
import tomllib
from fnmatch import fnmatchcase
from functools import partial

import numpy as np
import pytest

import check
import export
import joints
import design_rules as rules
import screws
import shapes
import simulation
from parts import hardware, head_shell
from robot import robot

AREAS = {"head", "neck", "body", "left leg", "right leg", "antennas"}


@pytest.fixture(scope="module")
def model():
    return robot()


def test_every_id_is_used_once_and_every_mention_exists(model):
    ids = [item.id for item in model.items] + [wire.id for wire in model.wires]
    assert len(ids) == len(set(ids))
    for item in model.items:
        assert not set(item.held_by + item.may_touch) - set(ids), item.id
    for step in model.steps:
        assert not set(step.adds) - set(ids), step.title


def test_every_part_is_built_in_exactly_once(model):
    added = [id for step in model.steps for id in step.adds]
    assert sorted(added) == sorted([item.id for item in model.items] + [wire.id for wire in model.wires])


def test_every_part_is_explained(model):
    bodies = {body["id"] for body in joints.bodies()}
    for item in model.items:
        assert item.on in bodies and item.area in AREAS, item.id
        assert item.part.name and item.part.purpose.endswith("."), item.id
        assert item.part.shape.truth not in ("estimated", "placeholder") or item.part.shape.note, item.id
        assert np.linalg.norm(item.pull) == pytest.approx(1, abs=0.02), item.id


def test_every_screw_has_the_color_that_was_chosen(model):
    """And screws.py knows which parts are white, so that the color can depend on that again."""
    items = {item.id: item for item in model.items}
    color = lambda item: shapes.build(item.part).bodies[0].color
    found = [item for item in items.values() if check.is_screw(item)]
    assert len(found) > 200
    for item in found:
        assert color(item) == screws.color_of(item.may_touch[0]), item.id
    for item in items.values():
        if item.part.kind == "printed":
            assert (color(item) == "#e6e5e0") == any(fnmatchcase(item.id, name) for name in screws.WHITE), item.id


def test_parts_with_the_same_id_have_the_same_shape(model):
    """The exporter draws one shape for each part id."""

    def recipe(make):
        """The function that draws the part, and the values it was given."""
        if isinstance(make, partial):
            return recipe(make.func), make.args, tuple(make.keywords.items())
        make = inspect.unwrap(make)
        return make.__code__, tuple(repr(cell.cell_contents) for cell in make.__closure__ or ())

    made = {}
    for item in model.items:
        assert made.setdefault(item.part.id, recipe(item.part.bodies)) == recipe(item.part.bodies), item.id


def test_every_shape_is_closed(model):
    for item in model.items:
        for body in shapes.build(item.part).bodies:
            assert body.closed and body.volume > 0, f"{item.id}: {body.name}"


KEYS = {  # screw, as its part's id says it: the tool in the build step
    r"m3x\d+_socket": "2.5 mm",
    r"m3x\d+_button": "2 mm",
    r"m2_5x\d+_socket": "2 mm",
    r"m2x\d+_socket": "1.5 mm",
    r"m2x\d+_flat": "1.3 mm",
    r"m3x\d+_flat": "2 mm",
    r"servo_case_screw_2x8": "1.3 mm",  # bought, with a hex socket
    r"servo_case_screw_2x6|3x5_wide|m3x6_pan": "Phillips",
}


def test_each_build_step_names_the_keys_its_screws_need(model):
    done = set()
    for step in model.steps:
        new = [item for item in model.items if item.id not in done and any(fnmatchcase(item.id, name) for name in step.adds)]
        done |= {item.id for item in new}
        needs = {tool for item in new if item.part.kind == "screw" for screw, tool in KEYS.items() if re.search(screw, item.part.id)}
        named = {f"{size} mm" for size in re.findall(r"(?<![\d.])(\d(?:\.\d)?)(?= mm|,| and| or)", step.tool)} & set(KEYS.values())
        assert named == needs - {"Phillips"} or not new, step.title  # without a new part the keys are for something else
        assert "Phillips" not in needs or "screwdriver" in step.tool, step.title


def test_no_servo_socket_is_used_twice(model):
    """Half cables share a plug: plus, minus and data of one chain go into one socket."""
    used = {}
    for wire in model.wires:
        for end in (wire.start, wire.end):
            if "_servo." in end:
                used.setdefault(end, set()).add(wire.id.rsplit("_", 1)[0] if wire.carries != "11.1 V, ground and servo data" else wire.id)
    assert {end: ids for end, ids in used.items() if len(ids) > 1} == {}


def test_wires_end_on_real_ports(model):
    items = {item.id: item for item in model.items}
    for wire in model.wires:
        check.way_points(wire, items)


def test_the_files_for_the_viewer(model):
    export.main()
    about = json.loads((shapes.OUT / "robot.json").read_text(encoding="utf-8"))
    raw = (shapes.OUT / "robot.glb").read_bytes()
    assert len(raw) < 10e6
    magic, version, total = struct.unpack_from("<III", raw)
    assert (magic, version, total) == (0x46546C67, 2, len(raw))
    size, _ = struct.unpack_from("<II", raw, 12)
    glb = json.loads(raw[20 : 20 + size])
    data = raw[20 + size + 8 :]
    parts = {part["id"]: part for part in about["parts"]}
    assert [node["name"] for node in glb["nodes"]] == list(parts) == [item.id for item in model.items]

    from scipy.spatial.transform import Rotation

    for node in glb["nodes"]:  # read the points back and see that they fill the box in robot.json
        points = []
        for piece in glb["meshes"][node["mesh"]]["primitives"]:
            spots = glb["accessors"][piece["attributes"]["POSITION"]]
            view = glb["bufferViews"][spots["bufferView"]]
            table = np.frombuffer(data, "<i2", view["byteLength"] // 2, view["byteOffset"]).reshape(spots["count"], -1)
            points.append(table[:, :3] * node["scale"][0])
        points = Rotation.from_quat(node["rotation"]).apply(np.vstack(points)) + node["translation"]
        low, high = parts[node["name"]]["box"]
        assert points.min(0) == pytest.approx(low, abs=0.06), node["name"]
        assert points.max(0) == pytest.approx(high, abs=0.06), node["name"]


def test_the_mark_of_a_robot_is_the_same_in_every_run(model):
    """Otherwise the exporter would throw away what check.py found."""
    code = "import export, robot; print(export.mark(robot.robot()))"
    said = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=shapes.HERE).stdout
    assert said.strip() == export.mark(model)


def test_differences_with_the_simulation_are_noticed():
    ours = [{"name": "battery", "on": "body", "grams": 155, "size": [72, 58, 21], "at": [-92, 0, 20]}]
    same = {**ours[0], "grams": 155.3}
    assert not simulation.differences(ours, [same])
    assert "grams" in simulation.differences(ours, [{**same, "grams": 100}])[0]
    assert "at" in simulation.differences(ours, [{**same, "at": [-80, 0, 20]}])[0]
    assert "on the head" in simulation.differences(ours, [{**same, "on": "head"}])[0]
    assert "missing" in simulation.differences(ours, [])[0]
    assert "not in the model" in simulation.differences([], [same])[0]


def test_the_simulation_has_the_same_parts_and_weights():
    model = robot()
    said = tomllib.loads(simulation.TOML.read_text(encoding="utf-8"))
    lines = simulation.differences(simulation.parts(model), said["part"])
    lines += simulation.heavier(simulation.sections(model), said["section"])
    lines += simulation.other_shapes(simulation.printed(model), said["printed"])
    assert not lines, "\n".join(lines + ["Put it right with `uv run simulation.py --write`."])


NECK_AND_HEAD = 1069  # g, with servos, screws, inserts and wires. When something up there gets lighter, take this down with it


def test_neck_and_head_do_not_creep_up():
    """Every gram up there makes getting up harder for the hip brackets, which have the least to spare: LOADS.md. Who needs more
    has to save it somewhere else up there. `uv run made_of.py head` lists what is in the head, heaviest first."""
    weigh = {one["name"]: one["grams"] for one in simulation.sections(robot()).values()}
    here = {name: weigh[name] for name in ("neck lower", "neck upper", "neck yaw", "head", "left antenna", "right antenna")}
    assert sum(here.values()) < NECK_AND_HEAD + 0.5, here


def test_the_heads_screws_bite_into_brass_or_nuts():
    """Hood and back come off after a hard fall, so their screws may not cut into plastic: that wears out. And every screw that goes
    into an insert or a nut has to reach far enough into it."""
    head = head_shell.about()
    covers = [name for name in head["screws"] if name.startswith(("roof", "side", "low", "cap", "back"))]
    assert len(covers) == 14 and not set(covers) - set(head["inserts"])
    for kind, long in (("inserts", lambda size: rules.INSERT[size].length), ("nuts", lambda size: rules.NUT[size][1])):
        for name, metal in head[kind].items():
            screw, out = head["screws"][name], np.array(head["screws"][name]["out"])
            assert screw["size"] == metal["size"] and np.dot(out, metal["out"]) > 0.999, name
            tip = np.array(screw["at"]) - out * screw["long"]
            top = np.array(metal["at"]) + (out * long(metal["size"]) if kind == "nuts" else 0)  # a nut stands on its place, an insert hangs from it
            deep = (top - tip) @ out
            assert np.linalg.norm(top - tip - deep * out) < 0.05, f"{name} misses it"
            assert deep > min(1.25 * rules.THREAD[metal["size"]], long(metal["size"]) - 0.01), f"{name} only reaches {deep:.1f} mm into it"


def test_the_plugs_and_boards_in_the_head_come_out_again():
    """Each in the order and the way that robot.py says. `uv run pull_out.py` tries all parts of the robot."""
    import pull_out

    assert not pull_out.stuck(("usb_camera", "usb_antennas", "usb_ears", "usb_camera_end", "usb_antennas_end", "left_antenna_plug", "right_antenna_plug", "pin_guard", "pin_plug", "computer", "ears_board", "antenna_adapter"))


def test_the_steps_name_the_longer_servo_screws(model):
    """A short one where a long one belongs hardly holds, and a long one anywhere else reaches the servo's gears."""
    parts = {item.id: item.part.id for item in model.items}
    for step in model.steps:
        long = sum(parts.get(id) == "servo_case_screw_2x8" for id in step.adds)
        assert bool(long) == ("M2 x 8" in step.text), f"{step.title}: {long} of the longer screws"
