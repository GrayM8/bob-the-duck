"""Every wire that begins and ends in the head: from where to where, how thick, and what to watch for.

Their ways are in head_cables.py. The wires that come up the neck are in wiring.py, and connections.py lists all of them.
"""

import numpy as np

import connections
import head_cables
from core import Wire

THICK = {"22 AWG": 1.7, "26 AWG": 1.4, "29 AWG": 0.8}  # mm with insulation, all of it silicone. 26 AWG is Adafruit 1881, whose page says 1.4 and 1.5. 29 AWG is the wire of 51 thin strands, see bending_wire.md
HEADER = "Goes up in front of the bar over the regulator and along the right rail of the deck, then round the computer's front edge to its pins. Solder two pieces of the same wire, both 25 mm long, to its end, one for each pin. Like that both pins carry the same. Put a tie round both wires behind the computer, so they can't swing."
WAY = "Goes up in front of the bar over the regulator, along the right rail of the deck and down in front."
EARS = "Silicone wire, at most 1.5 mm thick, so measure it first: the plug points down, only a thin wire can turn between it and the floor, and its contacts take no thicker one. Fold the bare end double for the lever connector. In the green terminal of this board 5 V would do nothing: it wants 12 V. That terminal stays empty."
ANTENNAS = "After the fuse. The board says 9 to 12.6 V, but it only passes this voltage on to the servos, and they want 5 V."
EYE = "Three thin wires side by side. A cable with this plug comes with the eye: keep the wires of pins 1 (ground), 2 (5 V) and 12 (data), and pull the other nine out of the plug. If it is too short, solder on wire of 28 AWG, the thickest that fits this plug."

ANTENNA = "Long enough to plug it in while the back of the head stands beside the rest. Both plugs fit both sockets, and either way works: each servo has its own number."
PIN = "Soldered to the little board. Its other end gets a crimped contact and goes into the black housing on the computer's pins 1 to 14."
USB = "Bought with its USB-C plug, the other end cut off. Solder the low USB-A plug onto the four wires, as ../power-board/review/head-5v.md says."


HEAVY = 0.0022  # g per mm3 of a wire with its cover: silicone wire of 22 AWG weighs 5 g per meter. Good to about a third
METER = {"26 AWG": 2.9}  # g, for one wire: 0.13 to 0.15 mm2 of copper under 1.4 mm of silicone, by calculation. HEAVY would say 3.4


def grams(wire: Wire, long: float) -> float:
    """What a wire in the head weighs, without its plugs. long: mm."""
    wide, thick = wire.flat or (wire.d, wire.d)
    if wire.gauge in METER:
        return METER[wire.gauge] * round(wide / thick) * long / 1000
    return HEAVY * np.pi / 4 * wide * thick * long


def wires() -> list[Wire]:
    def wire(id, name, start, end, carries, gauge, note):
        return Wire(id, name, start, end, head_cables.way(id), THICK[gauge], color=connections.color(id), carries=carries, gauge=gauge, decided=False, note=note)

    def cable(id, name, start, end, flat, carries, gauge, note, long=None):
        return Wire(id, name, start, end, head_cables.way(id), flat=flat, color=connections.color(id), carries=carries, gauge=gauge, long=long, decided=False, note=note)

    def usb(id, name, start, end, d, note):
        return Wire(id, name, start, end, head_cables.way(id), d, color=connections.color(id), carries="USB 2", gauge="thin USB 2 cable", decided=False, note=note)

    return [
        wire("computer_5v", "Regulator to computer, 5 V", "regulator.out 1", "computer.5 V pins", "5 V", "22 AWG", HEADER),
        wire("computer_ground", "Regulator to computer, ground", "regulator.ground_out 1", "computer.ground pins", "ground", "22 AWG", HEADER),
        wire("split_in_5v", "Regulator to lever connector, 5 V", "regulator.out 2", "split_5v.1", "5 V", "22 AWG", WAY),
        wire("split_in_ground", "Regulator to lever connector, ground", "regulator.ground_out 2", "split_ground.2", "ground", "22 AWG", WAY),
        wire("ears_5v", "Hearing board, 5 V", "split_5v.3", "ears_board.usb 5 V", "5 V", "26 AWG", EARS),
        wire("ears_ground", "Hearing board, ground", "split_ground.5", "ears_board.usb GND", "ground", "26 AWG", EARS),
        wire("board_in_5v", "Head's little board, 5 V", "split_5v.2", "head_board.5 V in", "5 V", "22 AWG", "For the eyes, the lamp and the antennas."),
        wire("board_in_ground", "Head's little board, ground", "split_ground.4", "head_board.ground in", "ground", "22 AWG", "For the eyes, the lamp and the antennas."),
        wire("antennas_5v", "Antennas' servo board, 5 V", "head_board.antennas 5 V", "antenna_adapter.power plus", "5 V", "22 AWG", ANTENNAS),
        wire("antennas_ground", "Antennas' servo board, ground", "head_board.antennas ground", "antenna_adapter.power minus", "ground", "22 AWG", ANTENNAS),
        cable("lamp_cable", "Headlamp", "head_board.lamp", "headlamp.wires", (2.8, 1.4), "lamp plus and lamp minus", "26 AWG",
              "A bought plug with two wires, soldered to the lamp. If you make it longer, start 60 mm or more from the plug: before that there is no room for a joint. The solder may stand up 2 mm at most, or it touches the reflector's metal coat."),
        cable("fan_cable", "Cooler's fan", "computer.fan", "computer.fan's own wires", (2.8, 0.7), "5 V, ground, speed and how fast it turns", "its own cable", "Hangs on the cooler's fan. Its plug goes into the small socket beside the pins.", long=47),
        cable("left_antenna_cable", "Left antenna servo", "left_antenna_plug.cable", "left_antenna_servo.cable", (3.4, 1.1), "5 V, ground and servo data", "its own cable", ANTENNA, long=150),
        cable("right_antenna_cable", "Right antenna servo", "right_antenna_plug.cable", "right_antenna_servo.cable", (3.4, 1.1), "5 V, ground and servo data", "its own cable, made longer with 3 x 26 AWG", ANTENNA + " This one needs about 60 mm more than its own 150: solder three short wires in, at three different places. There is room for the joints 75 to 105 and 125 to 165 mm from the plug.", long=210),
        cable("speaker_cable", "Speaker", "ears_board.speaker", "speaker.wire", (2.8, 1.4), "speaker plus and speaker minus", "26 AWG", "The speaker's own wire is 65 mm long and has a plug that doesn't fit. Cut that plug off and solder on longer wires with a PH plug, as for the lamp. It can be plugged in from above while the hood is off."),
        wire("eyes_data", "Eyes' data", "computer.eyes' pin", "head_board.eyes' data in", "eye data", "29 AWG", "For both eyes. " + PIN),
        wire("lamp_switch", "Lamp's switch", "computer.lamp's pin", "head_board.lamp switch in", "lamp switch", "29 AWG", "Switches the lamp. " + PIN),
        cable("left_eye_cable", "Left eye", "head_board.left eye", "left_eye.wires", (2.4, 0.8), "5 V, ground and eye data", "28 AWG", EYE),
        cable("right_eye_cable", "Right eye", "head_board.right eye", "right_eye.wires", (2.4, 0.8), "5 V, ground and eye data", "28 AWG", EYE),
        usb("usb_camera_cable", "Depth camera's USB cable", "usb_camera.cable", "usb_camera_end.cable", 3.5, USB + " Drawn as thick as the USB 3 cable that the camera may need one day. Plug it into the computer before the back goes on."),
        usb("usb_antennas_cable", "Antennas' USB cable", "usb_antennas.cable", "usb_antennas_end.cable", 3.5, USB),
        cable("camera_ribbon", "Color camera's flat cable", "camera.ribbon", "computer.camera 0", (11.5, 0.4), "the camera's picture", "flat cable, 300 mm",
              "Raspberry Pi's cable for the Pi 5, the 22 narrow contacts at the computer. It has 15 contacts at the camera: look at the camera's socket first, for if that has 22, the cable needs 22 at both ends. The first 3 cm at the camera are 16 mm wide. Fold it over once at 45 degrees, 64 mm from its wide end, and press the fold flat with a finger, not with a tool. The spare length lies in five loose layers in the corner in front of the computer.", long=300),
        cable("microphone_ribbon", "Microphones' flat cable", "microphone_ring.ribbon", "ears_board.microphones", (12.5, 0.4), "the four microphones", "flat cable, 50 mm",
              "24 contacts, 0.5 mm apart. Fold it twice at 45 degrees, 11.5 and 19.5 mm from its end at the microphones, first forward and then to the left again, like a Z: the two sockets are 8 mm apart sideways. Never fold the 5 mm at its ends. The one in the box is 200 mm long, too much for the 25 mm between the two boards. Look at it first: a short one has to have its contacts on the same sides.", long=50),
        cable("usb_ears_cable", "Hearing board's USB cable", "usb_ears.cable, thin side", "ears_board.usb", (2.4, 0.8), "USB data plus, USB data minus and ground", "thin USB 2 cable without its jacket",
              "What is left of the antennas' cable, with its jacket and shield taken off. The white and green wires go to the two middle contacts of the locking plug and stay twisted up to there. The black one is soldered onto the ground wire 3 cm before the plug. The red one is cut off at both ends: the regulator feeds this board, and its 5 V must not meet the computer's."),
    ]  # fmt: skip
