"""Parts that come closer to each other than 1 mm, and may: which ones, how close, and why.

Printed parts come out about 0.2 mm off, so check.py reports every gap below 1 mm. Look at each one: would the two rub,
jam or not go together if both came out too big? Then change a part. If not, it gets a row here with its reason.
A row is a promise about these two parts, never a way to make the list shorter.

Each row has a smallest gap. When a change brings the two closer than that, check.py reports them again. It also says
which rows nobody needs any more. Overlaps can't be excused here: see `may_touch` in robot.py for parts that touch on purpose.
"""

from dataclasses import dataclass
from fnmatch import fnmatchcase


@dataclass(frozen=True)
class Close:
    a: str  # ids as in robot.py, in any order. * stands for anything, such as "*_hip_bracket" for left and right
    b: str
    least: float  # mm that have to stay between them
    why: str

    def fits(self, a: str, b: str) -> bool:
        if {a.partition("_")[0], b.partition("_")[0]} == {"left", "right"}:
            return False  # a row speaks of two parts on the same side
        return any(fnmatchcase(one, self.a) and fnmatchcase(two, self.b) for one, two in ((a, b), (b, a)))


CLOSE: tuple[Close, ...] = (
    # ---- the head's little boards
    Close("head_tray", "pin_guard", 0.75, "Neither moves: the guard sits on the computer's pins, and the floor is screwed on below it. If both are 0.2 mm too big, 0.4 mm are left."),
    # ---- hips: what turns here hangs on the same servo as what it passes, so the two can't come closer than drawn by more than
    # the printer's error. Two printed parts that are both 0.2 mm too big still miss each other by 0.1 mm at 0.5
    Close("*_hip_bracket", "*_hip_lower", 0.5, "The horns of the servo in the lower block carry the bracket at both ends, so it can't shift toward the block."),
    Close("*_hip_bracket", "*_hip_roll_servo", 0.75, "The bracket's arms sit on this servo's own two horns, which set the gap."),
    Close("*_hip_bracket", "*_hip_roll_servo_screw_*", 0.5, "Countersunk heads that lie level with the block's walls, so the bracket passes them no closer than the walls."),
    Close("*_hip_roll_horn", "*_hip_lower", 0.55, "The horn turns in a round opening of the block that is screwed to the horn's own servo."),
    Close("*_hip_bracket", "*_hip_pitch_horn", 0.6, "The horn turns in a round opening of the bracket that holds the horn's own servo."),
    Close("*_hip_bracket", "*_thigh_outer_plate", 0.6, "The plate's round shoulder turns in a round opening of the bracket, both centered on the same servo."),
    Close("*_hip_bracket", "*_thigh_inner_plate", 0.9, "The plate is screwed to the free horn of the servo in the bracket, which keeps it at this distance."),
    Close("*_hip_bracket", "*_thigh_spacer_screw_*", 0.6, "Round heads that stand a little out of the inner plate, which the servo's free horn keeps at its distance. They have to be tight before the servo goes in."),
    Close("*_hip_pitch_servo", "*_thigh_inner_plate", 0.75, "The plate is screwed flat to this servo's free horn, which keeps it at this distance."),
    Close("*_hip_pitch_servo_screw_1", "*_thigh_outer_plate", 0.5, "The head has to be tight before the plate goes on, and a tight head can't come closer."),
    Close("*_hip_bracket", "*_thigh_shell", 0.8, "Only at the very end of the swing backward, where the cover's roof passes the bracket's front edge."),
    Close("*_hip_bracket", "*_hip_pad", 0.55, "The soft pad is the stop: it is there to land on the bracket when the leg swings too far forward."),
    Close("trunk_top_front", "*_hip_yaw_horn", 0.55, "The horn turns in a round opening of the deck that its own servo is screwed into."),
    Close("*_hip_yaw_servo", "*_hip_upper", 0.9, "The block is screwed to this servo's horn, which keeps it at this distance."),
    # ---- neck: every part here is screwed to the case or to a horn of the servo beside it, so only the printer's error can close
    # a gap. Two printed parts that are both 0.2 mm too big take 0.4 mm of it, a servo and one printed part 0.2 mm
    Close("neck_pitch_servo", "neck_*_plate", 0.45, "The plates are screwed to this servo's own two horns, which set the gap."),
    Close("trunk_top_front", "neck_*_plate", 0.65, "Only when he leans all the way forward. The plates sit on the horns of the servo in the deck, and at worst 0.25 mm are left."),
    Close("neck_left_plate", "neck_head_link", 0.85, "The link turns on the horns of the servo that both plates hold."),
    Close("head_pitch_servo", "neck_head_link", 0.55, "The link is screwed to this servo's horn, which keeps it at this distance."),
    Close("head_yaw_servo", "neck_head_link", 0.35, "The end of the servo's shaft turns in a round hole of the arm that is screwed to its horn, so it stays in the middle."),
    Close("neck_head_link", "head_deck", 0.85, "Only with the head tilted by 18 and turned by 87 degrees. If both are 0.2 mm too big, they still miss each other by 0.4 mm."),
    Close("head_neck_link", "head_roll_servo", 0.85, "The link is screwed to this servo's horn, which keeps it at this distance."),
    Close("head_neck_link", "head_servo_mount", 0.75, "The link's round end turns in the holder's arch, both centered on the tilt servo."),
    Close("head_servo_mount", "neck_blank_plug", 0.75, "The plug sits in the servo that the holder is screwed to. Neither moves."),
    Close("head_yaw_horn_screw_*", "head_deck", 0.65, "The heads of the screws on top of the turn servo. The deck above hangs on that servo and the tilt servo, whose horns keep it at its height. If both are 0.2 mm too big, 0.4 mm are left."),
    Close("wire_tray", "neck_head_link", 0.95, "The tray turns round the link's post with the head's yoke, whose bearing and servo keep it in the middle."),
    Close("wire_tray", "nod_cheek", 0.95, "The same: the cheek is screwed to the link."),
    Close("wire_tray", "neck_yoke_*", 0.75, "Only with the head nodded all the way. If both are 0.2 mm too big, they still miss each other by 0.35 mm."),
    # ---- head: all but the antennas is screwed to the same deck, floor and carrier, so nothing here moves against anything else.
    # The hood sits on soft washers that give about 0.2 mm in a fall
    Close("head_face", "reflector", 0.22, "Only the small rib on the reflector's side comes this close. It sits in a groove of the carrier with the same play, so a rib that fits there fits the face too."),
    Close("head_face", "*_eye", 0.25, "A ring of soft foam lies between them. It gives way if the face comes out too thick."),
    Close("face_carrier", "headlamp", 0.35, "Only the LED's legs come this close to the floor of the reflector's seat, which is there to keep metal off them. It is plastic, so even touching does no harm."),
    Close("head_hood", "face_carrier", 0.45, "Neither moves, and if both are 0.2 mm too big, the hood still goes over the carrier."),
    Close("head_hood", "depth_camera", 0.55, "The camera has exact sizes and is screwed to the carrier. Only the hood can come out too big."),
    Close("head_hood", "heat_plate", 0.55, "The plate is screwed down with the depth camera. Even with a hood 0.2 mm too big it may be cut 0.3 mm too long."),
    Close("camera_ring", "camera", 0.55, "The cone lies between the face and the carrier with 0.3 mm of play. Pushed aside and 0.2 mm too tight, it still stays off the camera."),
    Close("depth_camera", "right_eye", 0.6, "Two bought parts with exact sizes, both screwed to the carrier."),
    Close("depth_camera", "headlamp", 0.65, "Two bought parts with exact sizes, both held by the heat plate."),
    Close("microphone_ring", "washer_roof_*", 0.65, "The washer is soft and glued to its post, and the ring lies on two pins, so neither moves."),
    Close("head_hood", "microphone_ring", 0.9, "The ring lies on the deck that carries the hood. If the hood is 0.2 mm too big and sinks 0.2 mm in a fall, half a millimeter is left."),
    Close("head_cowl", "computer", 0.85, "The computer is a bought part, screwed to the deck, and two long screws pull the back to a fixed place."),
    Close("head_bearing_mount", "speaker", 0.9, "The clamp holds the speaker in its ring of foam, so it can't move toward the bearing's holder."),
    Close("head_cowl", "*_antenna_horn", 0.65, "The horn turns in the middle of a round opening, on a servo that hangs on the same back."),
    Close("head_cowl", "head_screw_horn_*", 0.55, "The tips turn with the horn. The hub lies flat on it and the screws are bought, so they can't reach much deeper than drawn."),
    Close("head_cowl", "*_antenna", 0.9, "Only with an antenna turned to its limit of 60 degrees. If both are 0.2 mm too big, they still miss each other by half a millimeter."),
    # ---- battery cradle and power button: nothing moves here but the key
    Close("battery_cradle", "trunk_bottom", 0.55, "Neither moves: the carrier is screwed to the front deck, and the cradle hangs on the rear one."),
    Close("battery_cradle", "jack_nut", 0.5, "The nut sits inside the tail cover. Nothing moves there once the tail is on, and a cradle that is 0.2 mm too long leaves 0.3 mm."),
    Close("battery_cradle", "button_light", 0.8, "The LED sits in the button's housing on the cradle. Nothing moves there."),
    Close("battery_cradle", "pan_rear", 0.65, "Neither moves, and if both are 0.2 mm too big, 0.2 mm or more are left to slide the belly on."),
    Close("button_housing", "button_light", 0.4, "The LED goes into its hole together with its board and never moves again. A hole that is 0.2 mm too tight still lets it in."),
    Close("button_housing", "button_switch", 0.55, "The switch sits on the board in the housing, and neither moves."),
    Close("button_housing", "light_bar", 0.65, "The bead sits in the tail's slit and can only go inward. The housing close behind keeps it there."),
    Close("trunk_tail", "button_key", 0.45, "The key's guide in the housing has only 0.2 mm of air, so the key touches there first and never the tail."),
    Close("trunk_tail", "button_housing", 0.6, "The tail slides over the housing and stays there. If both are 0.2 mm too big, it still goes on."),
)


def row(a: str, b: str, gap: float) -> Close | None:
    """The row that allows this gap, if there is one."""
    return next((one for one in CLOSE if one.fits(a, b) and gap > 0 and gap > one.least - 0.02), None)


def unused(pairs) -> list[Close]:
    """Rows about parts that aren't close to each other any more, or not there. pairs: the ids of all that are."""
    return [one for one in CLOSE if not any(one.fits(a, b) for a, b in pairs)]
