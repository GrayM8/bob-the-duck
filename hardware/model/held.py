"""Does something real hold every part? A screw, glue, a snap, or its neighbors on all sides. "Lies on" is not enough.

    uv run held.py

robot.py says in held_by which parts have to come off first. That alone holds nothing: for a long time the body's covers
only lay on each other. Here a part has to be on one of the robot's screws, or stand in HOLDS with what holds it. Then that
is looked up: glue and tape in the building steps, and "trapped" by pushing the part to all six sides in the finished robot.
"""

import re
import sys
from fnmatch import fnmatchcase

import numpy as np

import build_order
import check
from robot import robot

ROOM = 3.0  # mm a trapped part may move to any side

HOLDS = {  # part: what holds it, if no screw does
    "adapter_blank_plug": "glue",
    "neck_blank_plug": "glue",
    "light_bar": "glue",
    "reflector": "glue",
    "*_antenna": "glue",
    "headlamp": "tape",
    "*_eye_foam": "tape",
    "battery": "trapped",  # in the cradle, by its bar
    "button_*": "trapped",  # board, switch, light and key in the housing
    "camera_ring": "trapped",
    "depth_camera": "trapped",
    "depth_foam": "trapped",
    "head_bearing": "trapped",
    "*_hip_bearing": "trapped",
    "*_toe_cap": "trapped",
    "microphone_ring": "trapped",
    "speaker": "trapped",
    "speaker_foam": "pressed",
    "split_*": "trapped",  # each snaps in between its springs
    "neck_collar": "trapped",  # a hook under the middle, and the chest over its tongues
    "jack_washer": "trapped",
    "tail_washer": "trapped",  # on its screw, in the rib's room
    "charging_jack": "nut",
    "jack_nut": "nut",
    "*_hip_pad": "pressed",  # soft pads with a pin that is a little too big for its hole
    "*_knee_pad_*": "pressed",
    "pan_edge": "pressed",  # its bulb is wider than the mouth of the groove in the rear belly
    "pin_guard": "plug",
    "pin_plug": "plug",
    "*_antenna_plug": "plug",
    "battery_plug_*": "plug",
    "usb_*": "plug",
}


def room(building: build_order.Building, id: str) -> list[str]:
    """The sides to which a part can go further than ROOM in the finished robot."""
    others = set(building.solids) - {id}
    steps = (0.5, 1, 1.5, 2, 2.5, ROOM)
    return [build_order.way_name(way) for way in build_order.SIDES if not any(building.meets({id}, others, (np.eye(3), way * far), 0.15) for far in steps)]


def loose(building: build_order.Building) -> list[str]:
    """Every part that nothing holds, with the reason."""
    screwed = set().union(*(building.joined[screw] for screw in building.screws))
    solids, found = building.solids, []
    for id in sorted(set(solids) - building.screws - screwed):
        how = next((how for name, how in HOLDS.items() if fnmatchcase(id, name)), None)
        if how is None:
            found.append(f"{id}: no screw goes into it, and HOLDS doesn't say what else holds it")
        elif how in ("glue", "tape") and not any(re.search(how, step.text) for step in building.model.steps if id in step.adds):
            found.append(f"{id}: its step says nothing about {how}")
        elif how == "trapped" and (free := room(building, id)):
            found.append(f"{id}: not trapped, it can go {' and '.join(free)}")
        elif how in ("nut", "pressed", "plug") and not any(check.gap(solids[id], solids[o])[0] < 0.3 for o in solids if o != id and check.close(solids[o], solids[id].low, solids[id].high, 1)):
            found.append(f"{id}: it touches nothing")
    return found


def main():
    found = loose(build_order.Building(robot()))
    print("\n".join(found) or "Something real holds every part.")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
