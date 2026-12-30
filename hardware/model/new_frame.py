"""Our own trunk frame in the robot, behind `--frame new`: its parts, its screws and how to build it.

The shapes and the places of the screws come from hardware/body/frame/. Four kinds of screws hold everything:
M3 x 16, M3 x 10, the PA2 x 6 that come with the servos, and M2.5 x 6 for the motion sensor.

Still being strengthened (29 December 2026): the neck servo's pocket at the front of trunk_top_front, that is x > -12
between the hip servos, and neck_plate. Everything else keeps its outside: wires and covers can be led round it now.
"""

import sys
from dataclasses import replace

import wiring
from core import Item, Step
from parts import hardware, trunk

sys.path.append(str(trunk.FRAME))
UP, DOWN, FRONT, BACK, LEFT, RIGHT = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)
LONG, SHORT, SMALL = hardware.screw("M3", 16), hardware.screw("M3", 10), hardware.screw("M2.5", 6)


def places():
    """The files that draw the frame, for their numbers."""
    import battery_cradle
    import trunk_bottom
    import trunk_top_back
    import trunk_top_front

    return trunk_bottom, trunk_top_front, trunk_top_back, battery_cradle


def fit_into(items: list[Item]) -> list[Item]:
    """The robot's items with the new trunk frame instead of today's."""
    _, _, _, cradle = places()
    gone = ("cradle_screw_", "cradle_insert_", "battery_bar_", "left_hip_yaw_free_horn", "right_hip_yaw_free_horn")  # nothing hangs on these two horns, and there is no room for them under the closed roof
    items = [replace(i, part=trunk.PARTS[i.id]) if i.id in trunk.PARTS else i for i in items if not i.id.startswith(gone)]
    known = {i.id: i for i in items}
    deeper = cradle.JACK_PLATE - 3.0  # the plate round the charging jack is thinner than today's
    jack = known["charging_jack"]
    changed = {
        "charging_jack": replace(jack, at=(round(jack.at[0] + deeper, 3), *jack.at[1:])),
        "neck_pitch_servo": replace(known["neck_pitch_servo"], pull=UP),
        "battery_bar": replace(known["battery_bar"], held_by=()),
        "battery_cradle": replace(known["battery_cradle"], held_by=()),
        "trunk_top_back": replace(known["trunk_top_back"], may_touch=("trunk_top_front", "battery_cradle", "power_board", "motion_sensor")),
        "power_board": replace(known["power_board"], held_by=(), may_touch=("trunk_top_back",), decided=True),
        "motion_sensor": replace(known["motion_sensor"], held_by=(), may_touch=("trunk_top_back",), decided=True),
    }
    plate = Item("neck_plate", trunk.PARTS["neck_plate"], "trunk", "body", pull=FRONT, order=19, may_touch=("trunk_top_front", "neck_pitch_servo"))
    return [changed.get(i.id, i) for i in items] + [plate]


def cases(today: dict) -> dict:
    """Which holes of the servos' cases are used, and how far out the heads rest. See screws.cases()."""
    return today | {
        "neck_pitch_servo": [("trunk_top_front", (3,), 2.6), ("trunk_top_front", (7,), 2.55)],
        **{f"{side}_hip_yaw_servo": [("trunk_top_front", (0, 1), 2.23), ("trunk_top_front", (2, 3), 2.69), ("trunk_top_front", (6, 7), 2.76)] for side in ("left", "right")},
    }


def screws(items: dict[str, Item]) -> list[Item]:
    """Everything that holds the frame's parts to each other, and the boards to the frame."""
    from screws import CASE, facing, screw, tidy

    carrier, deck, cage, cradle = places()
    found = []

    def join(name, part, through, into, head, out, face=None, only=False):
        """A screw through one part into another: into an insert at `face`, or straight into the plastic. only: there is just one, so it has no number."""
        bolt = f"{name}_screw" + ("" if only else f"_{1 + sum(i.id.startswith(f'{name}_screw_') for i in found)}")
        pocket = bolt.replace("_screw", "_insert")
        found.append(screw(bolt, part, items[through], head, out, (into, pocket) if face else (into,)))
        if face:
            found.append(Item(pocket, hardware.insert("M3"), "trunk", "body", tidy(face), facing(out), items[into].pull, 30, (into,), (into, through, bolt, "trunk_top_front")))

    for x, y in carrier.FRONT_SCREWS:
        join("carrier", LONG, "trunk_bottom", "trunk_top_front", (x, y, carrier.FACE - carrier.FRONT_EAR), DOWN, (x, y, carrier.FACE))
    for x, y in carrier.REAR_SCREWS:
        join("carrier", LONG, "trunk_bottom", "trunk_top_back", (x, y, carrier.FACE - carrier.REAR_EAR), DOWN, (x, y, cage.FLOOR))
    for y, z in cage.J2:
        join("deck", SHORT, "trunk_top_back", "trunk_top_front", (cage.FACE - cage.EAR, y, z), BACK, (cage.FACE, y, z))
    for y, z in deck.PLATE_SCREWS:
        join("neck_plate", CASE, "neck_plate", "trunk_top_front", (deck.NOSE + deck.UNDER, y, z), FRONT)
    for x, y in cage.CRADLE:
        join("cradle", LONG, "trunk_top_back", "battery_cradle", (x, y, cage.CRADLE_SEAT), UP, (x, y, cage.SHELF[0]))
    for x, y in cage.POWER:
        join("power_board", SHORT, "power_board", "trunk_top_back", (x, y, cage.POST + 1.6), UP, (x, y, cage.POST))
    for x, y in cage.SENSOR:
        join("motion_sensor", SMALL, "motion_sensor", "trunk_top_back", (x, y, 44.79 - 1.6), DOWN)
    x, y = cradle.EAR
    join("battery_bar", SHORT, "battery_bar", "battery_cradle", (x, y, cradle.PRONGS[0][0] + 3.4), UP, (x, y, cradle.PRONGS[0][0] - 0.05), only=True)
    return found


# Instead of the steps with these names in robot.py
STEPS = {
    "Deck": [
        Step("Front deck and back cage", "Slide the cage's two feet into the hollow middle of the front deck from behind and put in the two screws, from behind, above the shield.",
             ("trunk_top_front", "trunk_top_back", "deck_screw_*"), "2.5 mm hex key", "body")],
    "Neck servo": [],
    "Hip turn servos": [
        Step("Hip turn servos", "Put on only the driven horn, the toothed one. Slide each servo in from the front. Four of its own screws go in from below and two from above, at the back. Plug in the cables through the window in the roof. "
             "The second, free horn from the box stays off: nothing hangs on it.", ("*_hip_yaw_servo", "*_hip_yaw_horn", "*_hip_yaw_*center_screw", "*_hip_yaw_servo_screw_*"), "Small Phillips screwdriver", "body"),
        Step("Neck servo", "Push it down into its pocket from above and put on its horns. One screw goes in from the left and one from the right, past the front of the hip servos. Then the neck plate, with six more of the same screws. "
             "To change this servo later, take the neck off its horns and undo these eight: it comes out upward and the hips stay on.", ("neck_pitch_servo", "neck_pitch_horn", "neck_pitch_free_horn", "neck_pitch_*center_screw", "neck_pitch_servo_screw_*", "neck_plate", "neck_plate_screw_*"), "Small Phillips screwdriver", "body")],
    "Hip carrier": [
        Step("Hip carrier", "Push the two bearings into it by thumb. Bring it up from below, so the lower hip blocks go into the bearings, and put in its four long screws from below. The rear two end in the feet of the back cage and hold all three parts together.",
             ("trunk_bottom", "*_hip_bearing", "carrier_screw_*"), "2.5 mm hex key with a long arm", "body")],
    "Motion sensor": [
        Step("Motion sensor", "Screw it under the back cage and push its cable up through the slot in front of it. It must not wobble, or the robot has a wrong idea of which way is up.", ("motion_sensor", "motion_sensor_screw_*"), "2 mm hex key")],
    "Power board and its wires": [
        Step("Power board and its wires", "Make the cables in the list of `uv run wiring.py`, which also says how long to cut each wire. Test the board on the bench first, as its README says, and take its fuse out until everything else is checked. "
             "Lay the battery's two wires into the notch at the back of the shield, set the board on its four posts and screw it down. Count the screws: none may stay behind under the board.",
             ("power_board", "power_board_screw_*", "battery_plug_*", *(wire.id for wire in wiring.wires() if not wire.id.startswith("regulator_"))), "Soldering iron, wire stripper, crimping pliers, 2.5 mm hex key")],
}  # fmt: skip


def steps(today: list[Step]) -> list[Step]:
    return [new for step in today for new in STEPS.get(step.title, [step])]
