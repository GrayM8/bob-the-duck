"""Every connection in Bob, from what to what. The 3D model, the wiring picture and the cable list all use this one list.

    uv run connections.py          prints it, and says which ones have no wire in the 3D model yet

test_connections.py fails if one of them has no wire in the 3D model and gives no reason, if a wire in the model is not
in this list, or if the wiring picture leaves one out. So a new cable starts here.

COLORS is the one place for the colors of the wires in the model and in the picture. They only have to be easy to tell
apart: the colors of the real wires are not decided yet.
"""

from dataclasses import dataclass

COLORS = {  # by job: the color, and what the wiring picture calls it
    "battery": ("#e8322c", "battery power, 11.1 V (9 to 12.6 V)"),
    "ground": ("#2fa84f", "ground"),
    "5 V": ("#ff8a1f", "5 V"),
    "servo": ("#f4c81e", "servo data"),
    "computer": ("#1fb5e6", "what the computer and the servos tell each other"),
    "sensor": ("#a35be0", "motion sensor: 3.3 V, ground and data"),
    "signal": ("#ff5fa8", "a signal or sound"),
    "usb": ("#2f6fd0", "USB: data, and 5 V for small things"),
    "ribbon": ("#8fa3b8", "camera picture or sound"),
}
UNDECIDED = "not decided yet"  # the real color, for the cable list
BUSY = "Its way up the neck, on top of the regulator's wires, is still being worked out."
NOT_DRAWN = "Its way through the head is not drawn yet."


@dataclass(frozen=True)
class Connection:
    id: str
    start: str
    end: str
    job: str  # one of COLORS
    wires: tuple[str, ...] = ()  # the ids of its wires in the 3D model
    open: str = ""  # why it has no wire there yet
    gauge: str = ""  # only for an open one: the others' wires know theirs
    long: int | None = None  # the same: mm, about


def _legs() -> list[Connection]:
    found = []
    for side in ("left", "right"):
        row = {"hip_yaw": "hip turn servo", "hip_roll": "hip side servo", "hip_pitch": "hip swing servo", "knee": "knee servo", "ankle": "ankle servo"}
        found += [Connection(f"{side}_hip", "Power board", f"{side.capitalize()} {row['hip_yaw']}", "servo", (f"{side}_cable",)),
                  Connection(f"{side}_knee", "Power board", f"{side.capitalize()} {row['knee']}", "servo", (f"{side}_knee_cable",))]  # fmt: skip
        found += [Connection(f"{side}_{b}", f"{side.capitalize()} {row[a]}", f"{side.capitalize()} {row[b]}", "servo", (f"{side}_{b}_servo_cable",))
                  for a, b in (("hip_yaw", "hip_roll"), ("hip_roll", "hip_pitch"), ("knee", "ankle"))]  # fmt: skip
    return found


ALL = [
    # ---- in the body
    Connection("battery", "Battery", "Battery's plug", "battery", ("battery_plus", "battery_minus")),
    Connection("board", "Battery's plug", "Power board", "battery", ("board_plus", "board_minus")),
    Connection("jack", "Charging jack", "Power board", "battery", ("jack_plus", "jack_minus")),
    Connection("button", "Power button", "Power board", "signal", ("button_feed", "button_on", "button_on_2", "button_light_wire", "button_ground")),
    Connection("adapter_data", "Servo board", "Power board", "servo", ("adapter_data",)),
    Connection("adapter_talk", "Servo board", "Power board", "computer", ("adapter_talk",)),
    *_legs(),
    # ---- up the neck
    Connection("neck", "Power board", "Neck servo", "servo", ("neck_cable",)),
    Connection("nod", "Neck servo", "Nod servo", "servo", ("head_pitch_servo_cable",)),
    Connection("turn", "Nod servo", "Head turn servo", "servo", ("head_yaw_servo_cable",)),
    Connection("tilt", "Head turn servo", "Head tilt servo", "servo", ("head_roll_servo_cable",)),
    Connection("neck_ground", "Power board", "Blank plug in the head tilt servo", "ground", ("neck_ground",)),
    Connection("regulator", "Power board", "5 V regulator", "battery", ("regulator_plus", "regulator_minus")),
    Connection("servo_link", "Computer, over a small guard on its pins", "Servo board", "computer", open=BUSY, gauge="3 x 30 AWG", long=670),
    Connection("motion_sensor", "Motion sensor", "Computer", "sensor", open=BUSY, gauge="4 x 30 AWG", long=610),
    # ---- in the head
    Connection("computer_power", "5 V regulator, first hole", "Computer's pins 2, 4, 6 and 14", "5 V", ("computer_5v", "computer_ground")),
    Connection("split_power", "5 V regulator, second hole", "5 V split", "5 V", ("split_in_5v", "split_in_ground")),
    Connection("ears_power", "5 V split", "Hearing board", "5 V", ("ears_5v", "ears_ground")),
    Connection("board_power", "5 V split", "Head's little board", "5 V", ("board_in_5v", "board_in_ground")),
    Connection("antennas_power", "Head's little board, after its fuse", "Antennas' servo board", "5 V", ("antennas_5v", "antennas_ground")),
    Connection("left_eye", "Head's little board, after a diode", "Left eye", "5 V", ("left_eye_cable",)),
    Connection("right_eye", "Head's little board, after a diode", "Right eye", "5 V", ("right_eye_cable",)),
    Connection("lamp", "Head's little board, after a resistor", "Headlamp", "5 V", ("lamp_cable",)),
    Connection("antennas_usb", "Computer", "Antennas' servo board", "usb", open=NOT_DRAWN, gauge="USB cable"),
    Connection("left_antenna", "Antennas' servo board", "Left antenna servo", "servo", open=NOT_DRAWN, gauge="its own cable"),
    Connection("right_antenna", "Antennas' servo board", "Right antenna servo", "servo", open=NOT_DRAWN, gauge="its own cable, made longer"),
    Connection("depth_camera", "Computer", "Depth camera", "usb", open=NOT_DRAWN, gauge="USB cable"),
    Connection("camera", "Computer", "Color camera", "ribbon", open=NOT_DRAWN, gauge="its ribbon"),
    Connection("ears_usb", "Computer", "Hearing board", "usb", open=NOT_DRAWN, gauge="USB cable"),
    Connection("microphones", "Hearing board", "Microphone ring", "ribbon", open=NOT_DRAWN, gauge="its ribbon"),
    Connection("speaker", "Hearing board", "Speaker", "signal", open=NOT_DRAWN, gauge="its own wire, 65 mm, made longer"),
    Connection("eyes_data", "Computer's pin 8", "Head's little board, for both eyes", "signal", open=NOT_DRAWN, gauge="28 AWG"),
    Connection("lamp_switch", "Computer's pin 12", "Head's little board, the lamp's switch", "signal", open=NOT_DRAWN, gauge="28 AWG"),
    Connection("fan", "Computer's fan socket", "Cooler's fan", "signal", open=NOT_DRAWN, gauge="its own cable"),
]  # fmt: skip
BY_ID = {one.id: one for one in ALL}
JOB = {wire: one.job for one in ALL for wire in one.wires}


def color(wire: str) -> str:
    """The color of a wire in the 3D model, by its id. Every ground wire on its own has the same one."""
    return COLORS["ground" if wire.endswith(("_minus", "_ground")) else JOB[wire]][0]


def main():
    for one in ALL:
        print(f"{one.start:45} -> {one.end:45} {', '.join(one.wires) or 'open: ' + one.open}")


if __name__ == "__main__":
    main()
