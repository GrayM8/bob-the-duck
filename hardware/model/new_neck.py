"""Our own neck plates, and the links between the head's servos: their items, and what holds them together.

neck_plates.py and neck_links.py in hardware/body/frame/ draw them and say why they look like this.
"""

from dataclasses import replace

from core import Item
from parts import hardware, trunk

UP, DOWN, FRONT, BACK, LEFT, RIGHT = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)


def places():
    """The file that draws the links, for its numbers."""
    import neck_links

    return neck_links


def links() -> list[Item]:
    def ours(name, on, pull, order, *touch, rides=""):
        return Item(name, trunk.PARTS[name], on, "neck", pull=pull, order=order, may_touch=touch, rides=rides)

    return [
        ours("neck_left_plate", "neck_lower", LEFT, 10, "head_pitch_servo"),
        ours("neck_right_plate", "neck_lower", RIGHT, 10, "head_pitch_servo"),
        # The yoke and the tray come off together with the post, then up and over it on the table
        ours("head_yoke", "neck_yaw", UP, 9, "head_neck_link", "head_bearing", "wire_tray", rides="neck_head_link"),
        ours("wire_tray", "neck_yaw", UP, 10, "head_yoke", rides="neck_head_link"),
        ours("nod_cheek", "neck_upper", RIGHT, 7, "neck_head_link", "head_pitch_free_horn"),
        ours("neck_head_link", "neck_upper", BACK, 8, "nod_cheek", "head_yaw_horn", "head_yaw_free_horn", "head_pitch_horn"),
        ours("head_neck_link", "neck_yaw", FRONT, 41, "head_yaw_servo", "head_roll_horn", "head_yoke"),
    ]


def screws(items: dict[str, Item]) -> list[Item]:
    """What holds the links' parts together."""
    from screws import CASE, facing, screw, tidy

    links = places()
    short = hardware.screw("M3", 10)
    x, y = links.AXIS
    found = []

    def insert(bolt, into, through, face, out):
        pocket = bolt.replace("_screw", "_insert")
        found.append(Item(pocket, hardware.insert("M3"), items[into].on, "neck", tidy(face), facing(out), out, items[into].order + 1, (into,), (into, through, bolt), rides=items[into].rides))
        return pocket

    for n, (a, z) in enumerate(links.CHEEK_SCREWS, 1):
        bolt = f"nod_cheek_screw_{n}"
        pocket = insert(bolt, "neck_head_link", "nod_cheek", (a, links.RIGHT, z), RIGHT)
        found.append(screw(bolt, hardware.screw("M3", 10, "button"), items["nod_cheek"], (a, links.RIGHT - 4, z), RIGHT, ("neck_head_link", pocket)))
    for n, (q, a) in enumerate(links.YOKE_SCREWS, 1):
        bolt = f"head_yoke_screw_{n}"
        pocket = insert(bolt, "head_yoke", "head_neck_link", (a, y + q, links.YOKE[3]), UP)
        found.append(replace(screw(bolt, short, items["head_neck_link"], (a, y + q, links.YOKE[3] + 4), UP, ("head_yoke", pocket)), order=items["head_yoke"].order - 1))
    for n, f in enumerate(links.FINS, 1):
        px, py = links.around(links.TRAY[1] + links.LIP, f)
        out = (px - x, py - y, 0)
        far = (out[0] ** 2 + out[1] ** 2) ** 0.5
        bolt = screw(f"wire_tray_screw_{n}", CASE, items["wire_tray"], (px, py, links.YOKE[3] - 5), (out[0] / far, out[1] / far, 0), ("head_yoke",), 9)
        found.append(replace(bolt, rides="neck_head_link"))
    return found
