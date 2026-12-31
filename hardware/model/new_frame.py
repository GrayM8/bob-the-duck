"""What holds the trunk frame together: its screws and brass inserts, and those of the boards on it.

The shapes and the places of the screws come from hardware/body/frame/. Five kinds of screws hold everything: M3 x 16,
M3 x 10, the PA2 x 6 that come with the servos, M2.5 x 6 for the motion sensor and the servo board, and four M3 x 8 with
countersunk heads, because the hip servos lie right against them.
"""

import sys

from core import Item
from parts import hardware, trunk

sys.path.append(str(trunk.FRAME))
UP, DOWN, FRONT, BACK = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0)
LONG, SHORT, SMALL, SUNK = hardware.screw("M3", 16), hardware.screw("M3", 10), hardware.screw("M2.5", 6), hardware.screw("M3", 8, "flat")


def places():
    """The files that draw the frame, for their numbers."""
    import adapter_holder
    import battery_cradle
    import power_button
    import trunk_bottom
    import trunk_top_back
    import trunk_top_front

    return trunk_bottom, trunk_top_front, trunk_top_back, battery_cradle, adapter_holder, power_button


def screws(items: dict[str, Item]) -> list[Item]:
    """Everything that holds the frame's parts to each other, and the boards to the frame."""
    from screws import CASE, facing, screw, tidy

    carrier, deck, cage, cradle, holder, button = places()
    found = []

    def join(name, part, through, into, head, out, face=None, only=False):
        """A screw through one part into another: into an insert at `face`, or straight into the plastic. only: there is just one, so it has no number."""
        bolt = f"{name}_screw" + ("" if only else f"_{1 + sum(i.id.startswith(f'{name}_screw_') for i in found)}")
        pocket = bolt.replace("_screw", "_insert")
        found.append(screw(bolt, part, items[through], head, out, (into, pocket) if face else (into,), items[into].order if through == "trunk_top_front" else 99))
        if face:
            found.append(Item(pocket, hardware.insert("M3"), "trunk", "body", tidy(face), facing(out), items[into].pull, 30, (into,), (into, through, bolt, "trunk_top_front")))

    for x, y in carrier.FRONT_SCREWS:
        join("carrier", LONG, "trunk_bottom", "trunk_top_front", (x, y, carrier.FACE - carrier.FRONT_EAR), DOWN, (x, y, carrier.FACE))
    for x, y in carrier.REAR_SCREWS:
        join("carrier", LONG, "trunk_bottom", "trunk_top_back", (x, y, carrier.FACE - carrier.REAR_EAR), DOWN, (x, y, cage.FLOOR))
    for y, z in cage.J2:
        join("deck", SHORT, "trunk_top_back", "trunk_top_front", (cage.FACE - cage.EAR, y, z), BACK, (cage.FACE, y, z))
    for x, y in cage.J3:
        join("deck", SHORT, "trunk_top_front", "trunk_top_back", (x, y, carrier.FACE), DOWN, (x, y, cage.FLOOR))
    for x, z in cage.J4:
        for side in (1, -1):
            join("deck", SUNK, "trunk_top_front", "trunk_top_back", (x, side * (deck.SUNK - 0.1), z), (0, side, 0), (x, side * (cage.TUBE + cage.PAD), z))
    for y, z in deck.PLATE_SCREWS:
        join("neck_plate", CASE, "neck_plate", "trunk_top_front", (deck.NOSE + deck.UNDER, y, z), FRONT)
    for y, z in holder.SCREWS:
        join("adapter_holder", CASE, "adapter_holder", "neck_plate", (holder.BACK + holder.HEAD, y, z), FRONT)
    for y, z in holder.HOLES:
        join("servo_adapter", SMALL, "servo_adapter", "adapter_holder", (holder.SEAT + 1.6, y, z), FRONT)
    for x, y in cage.CRADLE:
        join("cradle", LONG, "trunk_top_back", "battery_cradle", (x, y, cage.CRADLE_SEAT), UP, (x, y, cage.SHELF[0]))
    for x, y in cage.POWER:
        join("power_board", SHORT, "power_board", "trunk_top_back", (x, y, cage.POST + 1.6), UP, (x, y, cage.POST))
    for x, y in cage.SENSOR:
        join("motion_sensor", SMALL, "motion_sensor", "trunk_top_back", (x, y, 44.79 - 1.6), DOWN)
    for right in (button.EARS, -button.EARS):
        seat = button.at(button.BOARD - button.BOARD_SIZE[2], button.SCREW_UP, right).origin
        join("button", SHORT, "button_housing", "battery_cradle", tuple(seat + button.OUT * button.EAR), tuple(button.OUT), tuple(seat))
    x, y = cradle.EAR
    join("battery_bar", SHORT, "battery_bar", "battery_cradle", (x, y, cradle.PRONGS[0][0] + 3.4), UP, (x, y, cradle.PRONGS[0][0] - 0.05), only=True)
    return found
