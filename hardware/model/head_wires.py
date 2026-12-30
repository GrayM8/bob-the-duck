"""Every wire that begins and ends in the head: from where to where, how thick, and what to watch for.

Their ways are in head_cables.py. The wires that come up the neck are in wiring.py, and connections.py lists all of them.
"""

import connections
import head_cables
from core import Wire

THICK = {"22 AWG": 1.7, "24 AWG": 1.15}  # mm with insulation. 24 AWG has the thin cover of UL1061: 1.1 to 1.2
HEADER = "Goes up in front of the bar over the regulator and along the right rail of the deck, then round the computer's front edge to its pins. Solder two pieces of the same wire, both 25 mm long, to its end, one for each pin. Like that both pins carry the same. Put a tie round both wires behind the computer, so they can't swing."
WAY = "Goes up in front of the bar over the regulator, along the right rail of the deck and down in front."
EARS = "24 AWG with a thin cover, such as UL1061: the plug points down, and only a thin wire can turn between it and the floor. In the green terminal of this board 5 V would do nothing: it wants 12 V. That terminal stays empty."
ANTENNAS = "After the fuse. The board says 9 to 12.6 V, but it only passes this voltage on to the servos, and they want 5 V."
EYE = "Three thin wires side by side. A cable with this plug comes with the eye: keep the wires of pins 1 (ground), 2 (5 V) and 12 (data), and pull the other nine out of the plug. If it is too short, solder on wire of 28 AWG, the thickest that fits this plug."


def wires() -> list[Wire]:
    def wire(id, name, start, end, carries, gauge, note):
        return Wire(id, name, start, end, head_cables.way(id), THICK[gauge], color=connections.color(id), carries=carries, gauge=gauge, decided=False, note=note)

    def cable(id, name, start, end, flat, carries, gauge, note):
        return Wire(id, name, start, end, head_cables.way(id), flat=flat, color=connections.color(id), carries=carries, gauge=gauge, decided=False, note=note)

    return [
        wire("computer_5v", "Regulator to computer, 5 V", "regulator.out 1", "computer.5 V pins", "5 V", "22 AWG", HEADER),
        wire("computer_ground", "Regulator to computer, ground", "regulator.ground_out 1", "computer.ground pins", "ground", "22 AWG", HEADER),
        wire("split_in_5v", "Regulator to lever connector, 5 V", "regulator.out 2", "split_5v.1", "5 V", "22 AWG", WAY),
        wire("split_in_ground", "Regulator to lever connector, ground", "regulator.ground_out 2", "split_ground.2", "ground", "22 AWG", WAY),
        wire("ears_5v", "Hearing board, 5 V", "split_5v.3", "ears_board.usb 5 V", "5 V", "24 AWG", EARS),
        wire("ears_ground", "Hearing board, ground", "split_ground.5", "ears_board.usb GND", "ground", "24 AWG", EARS),
        wire("board_in_5v", "Head's little board, 5 V", "split_5v.2", "head_board.5 V in", "5 V", "22 AWG", "For the eyes, the lamp and the antennas."),
        wire("board_in_ground", "Head's little board, ground", "split_ground.4", "head_board.ground in", "ground", "22 AWG", "For the eyes, the lamp and the antennas."),
        wire("antennas_5v", "Antennas' servo board, 5 V", "head_board.antennas 5 V", "antenna_adapter.power plus", "5 V", "22 AWG", ANTENNAS),
        wire("antennas_ground", "Antennas' servo board, ground", "head_board.antennas ground", "antenna_adapter.power minus", "ground", "22 AWG", ANTENNAS),
        cable("lamp_cable", "Headlamp", "head_board.lamp", "headlamp.wires", (2.8, 1.4), "lamp plus and lamp minus", "26 AWG",
              "A bought plug with two wires, soldered to the lamp. The solder may stand up 2 mm at most, or it touches the reflector's metal coat."),
        cable("left_eye_cable", "Left eye", "head_board.left eye", "left_eye.wires", (2.4, 0.8), "5 V, ground and eye data", "28 AWG", EYE),
        cable("right_eye_cable", "Right eye", "head_board.right eye", "right_eye.wires", (2.4, 0.8), "5 V, ground and eye data", "28 AWG", EYE),
    ]  # fmt: skip
