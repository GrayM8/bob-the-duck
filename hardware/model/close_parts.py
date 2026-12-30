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
