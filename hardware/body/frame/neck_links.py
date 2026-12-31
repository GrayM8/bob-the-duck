"""The two links between the head's servos, our own version.

neck_head_link sits on the horns of the servo that nods the head and carries the servo that turns it: a post behind
that servo, with an arm to its upper horn and one to its lower horn. nod_cheek closes it on the right.
head_neck_link is a box round the front end of the turn servo. The tilt servo's horn is screwed to its front, and
head_yoke goes from its sides round the post to the pin of the head's bearing behind.
wire_tray hangs under the yoke. The head's wires lie in it on edge, in one flat loop that rolls along as the head turns.

RAISE lifts the turn servo along its own axis. Its two plugs point down and sweep a ring round the axis as the head
turns. Under that ring there is now room for a roof over the nod servo, which closes the link into a box, and for the
wires behind. No axis moves.
"""
from trunk_shapes import *
from frame_spec import Servo

RAISE = 6.5
ROOF = 172.8                                # top of the roof over the nod servo, 0.65 mm under the plugs
AXIS = 1.0, .1                              # x, y of the turn axis
NOD, TILT = 156.0, 193.85                   # heights of the nod and tilt axes
TURN_SERVO = Servo((*AXIS, 193.95 + RAISE), (0, 0, 1), (1, 0, 0))
UPPER, LOWER = 212.75 + RAISE, 176.25 + RAISE        # faces of the turn servo's two horns
LEFT, RIGHT = 18.9, -17.6                   # faces of the nod servo's two horns
THIN, SEAT, THICK, LONG_SEAT = 2.4, 3.6, 4.2, 5.5       # plastic under the heads of the horns' screws: M3 x 5 in the thin left cheek, M3 x 8 at the tilt servo's horn and at both of the turn servo's, M3 x 6 elsewhere. Any less, and a screw could reach the servo's case
ROOT = 2.15                                  # how much deeper the upper arm's root reaches than the horn's face. The case turns by .65 mm below it
OPENING = 5.3, 3.0, 2.5                     # beside the lower arm that roof would thin out to a sliver and tear, so it's left open: half as wide as this, and how round its outer and its inner corners are
CLEAR = 1.0                                 # room round everything that turns past the link
UNDER_ROOF = 16.55                          # radius of the room for the nod servo's corners, which reach 16.0. The roof above is thinnest there, and in a fall he'd break there first
BACK, FLOOR = 27.0, 25.0                    # how far from the turn axis the post's back is, and the floor of the wires' way in it
TURN = 108.9                                # how far the head turns each way
SIDES = 23.0                                # how far out the two cheeks reach. The neck's plates and cover turn past at 24
CHEEK_SCREWS = [(-18.2, 165), (-24.6, 166), (19.8, 166)]        # x, z: M3 x 10
BAR = [(13, 169.8), (21.7, 169.8), (23.5, 168), (23.5, 161), (20, 157.5), (13, 157.5)]     # side view of the crossbar in front of the nod servo. It ties the two cheeks together
FRONT, STOP = 42.2, 36.8                    # face of the tilt servo's horn, and where the yoke's arms end in front
HEADS = 3.0                                 # radius of the seats at the tilt servo's horn
TOP_SEAT, TOP_TURNED = 7.5, 45              # plastic under the heads at the turn servo's upper horn, M3 x 10, and how far that horn is turned. Four screws carry all that twists the head, so they need a long hold
HORN_TURNED = 58                            # degrees. Straight up and down, the head of its lowest screw would cut into the floor of the box. At 45 its pull in a fall goes just across the layers, and he'd break there. Of all angles from 28 to 90, 55 to 60 hold best
BED = 236.0                                 # head_neck_link prints upside down and tilted by 45 degrees, so its layers lie across no big pull. It stands on a flat strip along its upper left edge, where y + z is this
TIPS = [(233.1, 203, 210, 22.4, 30.8), (216.6, 185, 191.2, 22.4, 34.0)]     # the two tips of its left rail hang beside that strip and need something below them. y + z of a flat edge there, and from where to where: z, z, x, x
CHANNEL = 7.0, 177.2                        # how wide the way for the tilt servo's cable is under the box, and how far up it goes
SIDE, WALL = 12.56, 3.4                     # inside of the box's side walls, and how thick they are
YOKE = 28.2, 36.2, 191.0, 202.9             # from radius to radius, and heights. The wires pass under it
YOKE_WALL, HOLLOW = 1.8, (23, 126)          # its ring is hollow with walls this thick, on both sides from here to here, in degrees from straight back. As stiff as a full one, nearly, and 3 g lighter
PIN = 19.95, -44.0, 11.0                    # the head's bearing sits on it: how thick, where it ends behind, and the hole through it
ARMS = 27.0                                 # how far out the yoke's arms reach to each side
YOKE_SCREWS = [(k * 21, x) for k in (1, -1) for x in (25.6, 32.3)]   # y, x: M3 x 10 from above
FINS = 57, -50, 131, -111                   # degrees from straight back, where the tray hangs. With only the first two its long arms would swing into the boards in a knock
EARS = 6, 6, 5, 5                           # half the width of the tray's ears there, in degrees
EAR, HANG, EAR_TOP = 2.0, 195.5, 199.9      # how thick the ears are, the height of their screws, and their top. Above it the head's deck and cowl come close
ARM = [(10, 58), (11.9, 51), (13, 39.5), (14, 32.5), (15.3, 28), (17, 31), (19.3, 36), (22.5, 36), (26, 34)]   # the lower arm's edge: distances and degrees. The turn servo's plugs sweep past it 1 mm away
TRAY = 29.6, 44.0, 171.2, 189.0             # inner edge of its floor, inside of its lip on the right and behind, bottom, top of the lip
WIDE = 52.1, 29, 48                         # on the left the lip is this far out. It gets there between these two angles
CORNER = 5.4, 2.0                           # how much of the tray's lower outer corner is cut off, on the right and on the left: the head's boards come close there when it tilts
END = -133, 152                             # where the tray begins and ends, in degrees from straight back. The wires' turn rolls from 45 to 150
LIP = 1.2                                   # how thick the tray is
TIES = -38, -119, -129                      # degrees from straight back: here the wires are tied to the lip
WINDOW = -100, -43, 173.5, 186.3              # degrees and heights: most of the wires leave the tray here, for the boards at the head's right rear


def around(r, angle):
    """A point at this distance from the turn axis. 0 degrees is straight back, plus is to the robot's left."""
    a = math.radians(angle)
    return AXIS[0] - r * math.cos(a), AXIS[1] + r * math.sin(a)


def post_plan(back=BACK, wide=36):
    """The post seen from the top: what the turning servo leaves free behind it."""
    half, tail = 12.36 + CLEAR, math.hypot(10.11, 12.36) + CLEAR

    def front(angle):   # the servo's long side, turned all the way, comes closest
        return max(tail, half / math.cos(math.radians(abs(angle) + TURN - 90)))
    steps = [wide * i / 12 for i in range(-12, 13)]
    return outline([around(front(a), a) for a in steps] + [around(back, a) for a in reversed(steps)])


def horn_holes(face, way, seat, middle, turned=0, sloped=0):
    """What the four screws and the middle screw of a horn need in the part on it. face: a point on the horn's axis and face. way: away from the horn.
    middle: how wide and how deep the hole for the horn's middle screw is. turned: how far the horn is turned, in degrees.
    sloped: radius at the bottom of the heads' pockets, if they widen from there by half a millimeter at 45 degrees. The layers don't tear as easily from a slope as from a sharp corner."""
    f, w = Vector(*face), Vector(*way)
    side = Vector(1, 0, 0) if abs(w.X) < .5 else Vector(0, 1, 0)
    other = w.cross(side)
    c, d = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    side, other = side * c + other * d, other * c - side * d
    s = rod(middle[0], f - w, f + w * middle[1])
    for d in (side, other, other * -1, side * -1):
        at = f + d * 7
        s += rod(3.4, at - w, at + w * 30) + rod(2 * sloped or 6.4, at + w * seat, at + w * 30)
        if sloped:
            s += Pos(*(at + w * seat)) * (Plane((0, 0, 0), z_dir=tuple(w)).location * Cone(sloped, sloped + .5, .5, align=(Align.CENTER, Align.CENTER, Align.MIN))) + rod(2 * sloped + 1, at + w * (seat + .5), at + w * 30)
    return s


def shoulder(y0, y1):
    """The wall reaches up between the ring that the turn servo's plugs sweep and the wire tray. Its front slopes, so nothing ends abruptly."""
    x, y = AXIS
    side = prism("side", [(-30, 168), (-30, 177.9), (-14, 177.9), (-8, 171.9), (-8, 168)], y0, y1)
    return side & (rod(2 * 27.6, (x, y, 100), (x, y, 200)) - rod(2 * 19.8, (x, y, 100), (x, y, 200)))


def cheek(y0, y1, lower):
    """One side of the nod link, seen from the side: round the horn, then back to the wall. lower: how its lower edge goes, from the horn back.
    The right one comes off sideways through the tray's opening, once the head is turned all the way to the right."""
    x, y = AXIS
    left = y1 > 0
    plan = [(x, NOD), (x + 9, NOD + 9), (x + 12, ROOF), (-28, ROOF), (-30, ROOF - 2), (-30, 162)] + lower
    s = prism("side", plan, y0, y1) + rod(24.8 if left else 20.4, (x, y0, NOD), (x, y1, NOD))   # on the right the servo's plugs sweep close round the horn
    s &= rod(71, (x, y, 100), (x, y, 200)) - (box(-60, 60, -60, 60, 169.6, 173) - rod(2 * 27.6, (x, y, 100), (x, y, 300)))   # the wire tray's inner edge turns past
    s += prism("side", [(x, 169.8), *BAR[1:-1], (x, 157.5)], y0, y1)
    return s + (shoulder(y0, y1) if left else shoulder(y0, y1) & box(-60, 60, -60, 60, 100, 173.4))


def wires_way():
    """What the wires need of the post and the wall: straight behind, they come up from the neck over a ramp, so that the wall below stays thick.
    From z 167 on they turn to the left, each in its own arc, and leave round the post's left edge into the tray."""
    steps = [(FLOOR, a) for a in range(-60, 28, 3)] + [(24.8, 30), (24.3, 33), (23.4, 36), (23, 45), (23, 90)]
    core = prism("top", [AXIS] + [around(r, a) for r, a in steps], 100, 300) + prism("side", [(0, 100), (-30.2, 100), (-30.2, 158.5), (-25.5, 167.98), (-24.45, 171), (0, 171)], -60, 60)
    # where the ramp ends the floor bends softly, over 4 mm of height: a sharp corner there would be the post's weakest spot
    core += Pos(*AXIS, 171) * Cone(FLOOR + .45, FLOOR, 4, align=(Align.CENTER, Align.CENTER, Align.MIN)) & prism("top", [AXIS] + [around(40, a) for a in range(-60, 28, 3)], 100, 300)
    y = AXIS[1]
    way = prism("front", [(y - 7.5, 140), (y + 7.5, 140), (y + 7.5, 167), (y + 7.8, 168.3), (y + 8.6, 169.6), (y + 10, 171.3), (y + 12, 172.4), (40, 172.4), (40, 190), (y - 7.5, 190)], -60, -12)
    # the edge where the ramp begins is rounded with a radius of 4, for the wires bend over it
    (ex, ez), down, up, r = (-28.93, 161.06), math.radians(-41.1), math.radians(63.7), 4
    far, mid = r / math.sin((up - down) / 2), (up + down) / 2
    turns = [down - math.pi / 2 + (up - down - math.pi) * i / 6 for i in range(7)]
    arc = [(ex + far * math.cos(mid) + r * math.cos(a), ez + far * math.sin(mid) + r * math.sin(a)) for a in turns]
    over = box(-14, -7, 17, 40, 172.4, 190)   # the lowest wire passes over the front end of the left cheek
    return way - core + over + prism("side", [(ex - math.cos(mid), ez - math.sin(mid)), *arc], y - 7.5, y + 7.5)


def corners():
    """What is cut off the two lower rear corners of the nod link. The links' plastic has carbon in it, which conducts, and when the head tilts
    and turns all the way the computer and the hearing board come down there. Like this at least 3.5 mm stay."""
    far = box(-80, 0, -40, 40, 100, 175)
    cut = [Plane(origin=(-25, k * 22, 162.1), z_dir=(-.628, k * .462, -.626)) for k in (1, -1)]
    return [Part() + extrude(p * Rectangle(200, 200), amount=60) & far for p in cut]


def neck_head_link():
    x, y = AXIS
    circle = lambda r, lo, hi: rod(2 * r, (x, y, lo), (x, y, hi))
    # post, and the wall behind the nod servo
    s = prism("top", post_plan(), 170, UPPER + 1)
    s += prism("side", [(-13, 159), (-13, 150), (-18, 151.5), (-21, 154), (-26, 158.5), (-30, 162), (-30, 167.5), (-28, 169.6), (-13, 169.6)], RIGHT, LEFT + .1) & circle(34.5, 100, 200)
    s += box(-30, -14, RIGHT, LEFT + .1, 169, 172) & circle(BACK, 100, 200)
    s += shoulder(RIGHT, LEFT)
    # A roof over the nod servo ties the wall, the lower arm, the cheeks and the crossbar in front together. On both sides of the post a rib runs up inside the ring that the turn servo's plugs leave free
    s += (box(-15, 23.5, RIGHT, LEFT + .1, 164, ROOF) & circle(27.6, 100, 200)) + prism("side", BAR, RIGHT, LEFT + .1)
    for k, far in ((1, 22.9), (-1, 23.9)):
        s += prism("top", [around(19.8, k * 30), around(far, k * 30), around(far, k * 45), around(far, k * 58), around(19.8, k * 58), around(19.8, k * 45)], 172, 183) & prism("front", [(0, 170), (k * 8, 183), (k * 13, 183), (k * 20.4, 175.6), (k * 20.4, 170)], -60, 60) & box(-60, 60, RIGHT, 60, 100, 200)
    # Upper arm. All that twists the head goes through this one, for the horn below turns freely. Its root reaches down beside the horn, over the case
    top = UPPER + 4.8
    s += prism("top", [around(10, 27), around(12.6, 30), around(16, 38), around(19, 42), around(26, 34), around(26, -34), around(19, -42), around(16, -38), around(12.6, -30), around(10, -27)], UPPER - ROOT, UPPER + .01) - circle(10.9, 200, 230)
    s += circle(12.4, UPPER, top) + prism("top", [around(26, 34), around(26, -34), around(19, -42), (x, y - 12.4), (x, y + 12.4), around(19, 42)], UPPER, top)
    # lower arm: between the plugs' ring only 29 degrees to each side. In front it reaches 0.4 mm closer to the plugs, for the wall round the front screw's head is thin
    s += circle(10.8, 168, LOWER) + (circle(11.2, 168, LOWER) & prism("top", [AXIS, around(25, 140), around(25, 220)], 160, 200)) + prism("top", [around(r, a) for r, a in ARM] + [around(r, -a) for r, a in reversed(ARM)], 160, LOWER)
    # left cheek. It also fills the room beside the horn, over the servo's label
    beside = LEFT - .9
    s += cheek(beside, SIDES, [(-26, 158.5), (-21, 154), (-16, 149), (-12.5, 146.5), (-9, 146)]) - rod(22.6, (x, 0, NOD), (x, LEFT, NOD))
    # a gusset in the corner between the left cheek and the wall
    s += prism("side", [(-13, 159), (-13, 147.6), (-18, 149.4), (-23, 155), (-25, 159)], 16, LEFT)
    # the nod servo, nodding 45 degrees each way: nothing nearer than its corners reach, nor below the lines of its long sides. Then its narrower label on the left
    for half, r, side in ((12.36, UNDER_ROOF, 16.7), (7, 11.6, beside)):
        q = (half + .9) * math.sqrt(2)
        s -= rod(2 * r, (x, RIGHT - 1, NOD), (x, side, NOD)) + prism("side", [(x - q / 2, NOD + q / 2), (x + q / 2, NOD + q / 2), (x + 60, NOD - 60 + q), (x - 60, NOD - 60 + q)], RIGHT - 1, side)
    s -= rod(22.6, (x, 10, NOD), (x, LEFT, NOD))   # its driving horn
    half, corner, inner = OPENING; cone = lambda r0, r1, lo, hi: Pos(x, y, ROOF + lo) * Cone(r0, r1, hi - lo, align=(Align.CENTER, Align.CENTER, Align.MIN))
    opening = Pos(x, (16.7 + RIGHT) / 2) * RectangleRounded(2 * half, 16.7 - RIGHT, corner) - Pos(x, y) * Circle(11.2)
    opening = fillet([v for v in opening.vertices() if abs(math.hypot(v.X - x, v.Y - y) - 11.2) < .01], inner)
    opening = extrude(Plane.XY.offset(ROOF - 4) * opening, 5)
    s = s - (opening & box(-60, 60, -60, 60, 160, ROOF + .01)) + ((cone(12.3, 11.6, -.3, .6) + cone(11.6, 11.2, .6, 3)) - opening)   # with a slope where the disc stands on the roof, .6 mm from the plugs
    # the head's deck comes down over the top when the head tilts
    s &= prism("side", [(-60, 100), (60, 100), (60, top), (x - 13.5, top), (x - 17.4, top - 2.2), (x - 22.3, UPPER - 1), (x - 27, UPPER - 5.4), (-60, UPPER - 5.4)], -60, 60)
    lid = [(60, 100), (60, UPPER - 5), (16.6, UPPER - 5), (12.5, UPPER - .3), (12.5, 300)]
    s &= prism("front", [(y + a, z) for a, z in lid] + [(y - a, z) for a, z in lid[::-1]], -60, 60)   # and over its rear corners when it turns, too
    s += circle(12.3, top - .01, UPPER + 6.6) + Pos(x, y, UPPER + 6.6) * Cone(12.3, 11.2, TOP_SEAT - 6.6, align=(Align.CENTER, Align.CENTER, Align.MIN))   # over the middle there is room for more plastic under the horn's screws, if they sit like an X
    s -= horn_holes((x, y, UPPER), (0, 0, 1), TOP_SEAT, (6.4, 9), turned=TOP_TURNED) + horn_holes((x, y, LOWER), (0, 0, -1), LONG_SEAT, (6.8, 1.5)) + horn_holes((x, LEFT, NOD), (0, 1, 0), THIN, (6.4, 3.2)) + rod(7, (x, LEFT - 1, NOD), (x, 40, NOD)) + rod(9.6, (x, LEFT + THIN, NOD), (x, 40, NOD))   # at the nod servo's horn all five pockets are one, for no thin walls stay between them
    s -= box(x, x + 15, y - 3.4, y + 3.4, LOWER - 1.5, LOWER + 1)   # the end of the servo's lower shaft slides in through here
    s -= wires_way()
    # a tongue keeps the wires in their way: push them in one by one past its end
    s += prism("top", [(-28, 11), (-30, 8.5), (-30.6, 7.4), (-30.6, -4), (-32.2, -4.5), (-32.2, 7.5), (-30, 11)], 164, 168)
    for corner in corners():
        s -= corner
    for a, z in CHEEK_SCREWS:
        s -= rod(4.2, (a, RIGHT - 1, z), (a, RIGHT + 6.6, z))
    return s


def nod_cheek():
    x, y = AXIS
    s = cheek(-SIDES, RIGHT, [(-26, 158.5), (-24, 157), (-18, 157), (-13.5, 155.7), (-7, 147.5), (x, NOD - 10.2)])
    s -= horn_holes((x, RIGHT, NOD), (0, -1, 0), SEAT, (9, 3.2)) + rod(9, (x, RIGHT + 1, NOD), (x, -40, NOD))
    # the plugs leave no room for plastic round the heads of the lowest and the front screw
    s -= box(x - 3.2, x + 3.2, RIGHT - SEAT, -40, 100, NOD - 7) + box(x + 7, x + 30, RIGHT - SEAT, -40, NOD - 3.2, NOD + 3.2)
    s -= corners()[1]
    for a, z in CHEEK_SCREWS:
        s -= rod(3.4, (a, -30, z), (a, 0, z)) + rod(6.4, (a, RIGHT - 4, z), (a, -40, z))
    (a, z), (b, _), _ = CHEEK_SCREWS
    return s - box(b, a, -40, RIGHT - 4, z - 1.5, z + 2.5)   # the two pockets behind are one: the wall between them would be thinner than paper


def nose():
    """The tilt servo's holder turns past the front edges, so they are cut off by a cone."""
    at = Pos(FRONT - 12, AXIS[1], TILT) * Rot(0, 90, 0)
    return at * Cone(31, 19, 12, align=(Align.CENTER, Align.CENTER, Align.MIN)) + box(-99, FRONT - 12, -99, 99, 0, 400)


def head_neck_link():
    x, y = AXIS
    mid, land, deep = TURN_SERVO.mid[2], 16.0, 36.4
    low, high, back = mid - land - 5, mid + land + 5.5, 25.4
    lo, hi = YOKE[2:]
    s = box(back, FRONT, y - SIDE - WALL, y + SIDE + WALL, low, high)
    s += prism("side", [(28, low), (30, low - 5.5), (FRONT, low - 5.5), (FRONT, low)], y - SIDE - WALL, y + SIDE + WALL)   # thicker below the lower screws, in front of what the post reaches
    # on both sides a rail that the yoke's arms slide into from behind. It takes the head's nodding; the screws only keep them there
    rail = prism("top", [(24.9, SIDE + 2), (22, 21), (22, ARMS), (FRONT, ARMS), (FRONT, SIDE + 2)], lo - 4.6, hi + 4.5) - box(0, STOP + .1, SIDE + WALL + .01, 60, lo - .1, hi + .1)
    s += Pos(0, y) * both(rail)
    s &= nose()
    # the tilt servo's cable goes forward under the box. Its channel is rounded all round, for the cable bends over the ends
    wide, top = CHANNEL
    s -= box(20, 50, -wide / 2, wide / 2, 160, top)
    s = fillet([e for e in s.edges() if e.bounding_box().max.Z < top + .01 and abs(abs(e.center().Y) - wide / 2) < .01 or abs(e.center().Z - top) < .01 and abs(e.center().Y) < .01], 1.0)
    # the turn servo's front end: case, cover, label and plugs. The case has round edges in front, so the box can be thicker in its corners there, except on top
    case = box(back - 1, deep, y - SIDE, y + SIDE, mid - land, mid + land)
    case = chamfer(case.edges().group_by(Axis.X)[-1].filter_by(Axis.Z), 1.4)
    s -= chamfer(case.edges().group_by(Axis.X)[-1].filter_by(Axis.Y).sort_by(Axis.Z)[0], 1.0)
    s -= box(back - 1, 35.2, y - 7.2, y + 7.2, mid, mid + 17.3) + box(back - 1, 27, y - 30, y + 30, low - 1, mid - land + .01) + box(back - 1, 30.9, y - 9.3, y + 9.3, mid - land - 2.1, mid)
    s += prism("side", [(31, mid - land - 2.2), (30.3, mid - land - 2.2), (31, mid - land - 1.5)], y - 9.6, y + 9.6)   # softens the corner where the pocket for the label ends, close to the lower screws
    for d in (10.25, -10.25):
        s -= rod(2.5, (x + 29, y + d, mid), (x + 29, y + d, high + 1)) + rod(4.8, (x + 29, y + d, mid + land + 3.2), (x + 29, y + d, high + 9))
        s -= rod(2.3, (x + 32.75, y + d, mid), (x + 32.75, y + d, low - 1)) + rod(4.4, (x + 32.75, y + d, mid - land - 5.3), (x + 32.75, y + d, low - 9))
    for q, a in YOKE_SCREWS:
        s -= rod(3.4, (a, y + q, hi - 1), (a, y + q, hi + 9)) + rod(6.4, (a, y + q, hi + 4), (a, y + q, hi + 30))
    s -= prism("front", [(0, BED), (40, BED), (40, BED - 40)], 0, 60)
    for at, low, high, *_ in TIPS:
        s -= prism("front", [(at - 240, 240), (60, 240), (60, at - 60)], 0, 60) & box(0, 60, 24, 40, low, high)
    return s - (horn_holes((FRONT, y, TILT), (-1, 0, 0), THICK, (6.4, 3.2), turned=HORN_TURNED, sloped=HEADS) & box(0, 60, -40, 40, mid - land, 300))   # the pockets of the heads end at the floor


def head_neck_link_to_print():
    """The same link as the printer gets it: turned the right way, on a foot that is cut off afterward.

    The foot is a sheet two layers thick round the strip the link stands on, and a wall under each tip of the left rail.
    Each wall ends in teeth 0.8 mm wide, so it holds the first layers there and still comes off with side cutters."""
    r = math.sqrt(2)
    s = Pos(0, -140, BED / r) * Rot(225, 0, 0) * head_neck_link()
    s += box(13, 47, -31, 24, 0, .4)
    for at, low, high, x0, x1 in TIPS:
        y, top = (at - 2 * 26.4) / r - 140, (BED - at) / r      # the flat edge's middle is 26.4 to the left
        s += box(x0, x1, y - 1.2, y + 1.2, 0, top - .8)
        if top > 5:
            s += prism("front", [(y - 5, 0), (y + 5, 0), (y + 1.2, 6), (y - 1.2, 6)], x0, x1)
        n = round((x1 - x0 - .8) / 2.5)
        for k in range(n + 1):
            x = x0 + (x1 - x0 - .8) * k / n
            s += box(x, x + .8, y - .7, y + .7, top - .9, top + .05)
    return s


def ring(r0, r1, lo, hi, a, b):
    """Part of a ring round the turn axis, from angle a to b."""
    n = max(2, int(abs(b - a) / 6)); steps = [a + (b - a) * i / n for i in range(n + 1)]
    far = r1 / math.cos(math.radians(abs(b - a) / n / 2)) + 1
    return (rod(2 * r1, (*AXIS, lo), (*AXIS, hi)) - rod(2 * r0, (*AXIS, lo - 1), (*AXIS, hi + 1))) & prism("top", [AXIS] + [around(far, q) for q in steps], lo, hi)


def head_yoke():
    x, y = AXIS
    r0, r1, lo, hi = YOKE
    s = ring(r0, r1, lo, hi, -148, 0) + ring(r0, r1, lo, hi, 0, 148)
    for k in (1, -1):
        s += box(22, STOP, y + k * (SIDE + WALL + .15), y + k * ARMS, lo, hi)
        s -= box(24, 60, y, y + k * (SIDE + WALL + .15), lo - 1, hi + 1)
    s -= rod(2 * r0, (x, y, lo - 1), (x, y, hi + 1))
    # pin of the head's bearing, with a shoulder for its inner ring. Flat on top, where it lies on the printer. The topmost wire in the tray passes under the shoulder
    thick, end, bore = PIN
    s += (rod(thick, (-30, y, TILT), (end, y, TILT)) & box(end, -39.3, -20, 20, 100, hi)) + (rod(21.8, (-30, y, TILT), (-39.9, y, TILT)) & (box(-60, -38.6, -20, 20, 188, hi) + box(-60, 0, -20, 20, 190.3, hi))) - rod(2 * r0, (x, y, lo - 1), (x, y, hi + 1))
    s &= nose()
    s -= lying(bore, (end - 9, y, TILT), (-33.4, y, TILT), (0, 0, -1))
    # the hollow in the ring. Below it ends in a roof of 45 degrees, because it prints upside down: over a flat one the lines would hang free along the ring
    inner, outer, below = r0 + YOKE_WALL, r1 - YOKE_WALL, lo + YOKE_WALL
    middle, tall = (inner + outer) / 2, (outer - inner) / 2
    roof = [Pos(x, y, below + tall / 2) * Cone(middle, side, tall) for side in (inner, outer)]
    for k in (1, -1):
        turn = sorted(k * q for q in HOLLOW)
        s -= ring(inner, outer, below + tall, hi - YOKE_WALL, *turn) + ((ring(inner, outer, below, below + tall, *turn) & roof[1]) - roof[0])
    for a in FINS:
        arm = prism("top", [around(r1 - 1, a - 5.5), around(r1 - 1, a + 5.5), around(lip(a) - .1, a + 4), around(lip(a) - .1, a - 4)], lo + 1, hi)
        s += chamfer(max(arm.edges().group_by(Axis.Z)[-1], key=lambda e: math.hypot(e.center().X - x, e.center().Y - y)), 2)   # two USB cables pass close by when the head tilts
        p, q = Vector(*around(lip(a) - 5, a), HANG), Vector(*around(60, a), HANG)
        s -= rod(1.75, tuple(p), tuple(q))
    for q, a in YOKE_SCREWS:
        s -= rod(4.2, (a, y + q, hi + 1), (a, y + q, hi - 7.2))
    return s


def left(angle):
    """0 on the right and behind, 1 on the left, where the tray is wide, with a soft change between them."""
    share = min(1, max(0, (angle - WIDE[1]) / (WIDE[2] - WIDE[1])))
    return share * share * (3 - 2 * share)


def lip(angle):
    """How far from the turn axis the inside of the tray's lip is there."""
    return TRAY[1] + (WIDE[0] - TRAY[1]) * left(angle)


def layer(z, far):
    """The tray's outline at one height, as a wire. far: tells how far out it goes at an angle."""
    count = round((END[1] - END[0]) / 2.5)
    angles = [END[0] + (END[1] - END[0]) * i / count for i in range(count + 1)]
    return Pos(0, 0, z) * make_face(Polyline(AXIS, *(around(far(a), a) for a in angles), close=True)).wire()


def round_end(b, lo, hi, c, brace, r=0.95):
    """What rounds the outer edge of the lip where the wires leave through the window: the regulator's bend round it when the head tilts."""
    angle, r1 = b - 4, TRAY[1]
    edge, top = r1 * math.sin(math.radians(4)), hi - brace      # along the lip from here to its end, and where the slope under the fin begins
    foot = -r1 * math.sin(math.radians(4) + math.asin(brace / r1)) + edge

    def opening(deep):
        """The window's outline, this far into the lip from outside. At the outside it is r wider."""
        e = r - math.sqrt(r * r - (r - deep) ** 2)
        way = math.hypot(edge - foot, brace)
        up, aside = (edge - foot) / way, brace / way      # the slope's direction outward
        points = [(-9, lo), (edge - c + math.sqrt(2) * e, lo), (edge + e, lo + c - (math.sqrt(2) - 1) * e), (edge + e, top + e * (1 - aside) / up), (foot + e / aside, hi), (-9, hi)]
        return [(-w, z) for w, z in points]

    def wire(far, deep):
        return Wire.make_polygon([Vector(far, *q) for q in opening(deep)], close=True)

    layers = [wire(48, 0)] + [wire(r1 + LIP - deep, deep) for deep in (0, 0.1, 0.3, 0.6, r)] + [wire(40, r)]
    return Pos(*AXIS) * Rot(0, 0, 180 - angle) * sum((Part() + Solid.loft([one, two], ruled=True) for one, two in zip(layers, layers[1:])), Part())


def wire_tray():
    """The wires come from the post and roll over into this tray as the head turns. The wider the way from the post to the lip,
    the softer they bend and the longer they last, so on the left, where they roll, the lip is as far out as the head allows."""
    x, y = AXIS
    r0, r1, lo, top = TRAY
    t = LIP
    cut = lambda a: CORNER[0] + (CORNER[1] - CORNER[0]) * left(a)
    slope = lambda a: t * math.hypot(cut(a), 5.4) / 5.4      # the wall's thickness, measured level

    def part(section):
        return Pos(x, y) * revolve(Plane.XZ * outline(section), Axis.Z)

    def body(*layers):
        return sum((Part() + Solid.loft([below, above], ruled=True) for below, above in zip(layers, layers[1:])), Part())

    s = body(layer(lo, lambda a: lip(a) + t - cut(a)), layer(lo + 5.4, lambda a: lip(a) + t), layer(top, lambda a: lip(a) + t))
    s -= body(layer(lo + t, lambda a: lip(a) + t - cut(a) * (1 - t / 5.4) - slope(a)), layer(lo + 5.9, lip), layer(top + 1, lip))
    s = (s - rod(2 * r0, (x, y, lo - 1), (x, y, top + 1))) & box(-38.6, 99, -99, 99, 0, 300)
    s -= prism("top", [around(26, 141.5), around(42, 153), around(42, 165), around(26, 165)], lo - 1, top)     # the nod cheek slides out past this corner
    s -= prism("side", [(43.4, top + 1), (45.2, 186.0), (50, 186.0), (50, top + 1)], 23, 27.6)     # and this one passes the turn link when the post slides on from behind
    s += box(-38.6, -38.6 + t, y - 25, y + 25, lo, 187.4) & rod(2 * r1 + 1, (x, y, lo), (x, y, top))
    for f, wide in zip(FINS, EARS):
        half, foot = lip(f) * math.sin(math.radians(wide)), 6      # each ear gets wider toward the lip, so that it doesn't break off there
        ear = prism("front", [(-half - foot, top - 3), (half + foot, top - 3), (half + foot, top), (half, top + foot), (half, EAR_TOP), (-half, EAR_TOP), (-half, top + foot), (-half - foot, top)], 34, 60)
        far = lip(f) + EAR
        s += part([(lip(f), top - 3), (lip(f) + t, top - 3), (lip(f) + t, top - 2), (far, top - 2 + EAR - t), (far, EAR_TOP), (lip(f), EAR_TOP)]) & Pos(x, y) * Rot(0, 0, 180 - f) * ear
        s -= rod(2.5, (*around(lip(f) - 3, f), HANG), (*around(60, f), HANG))
    a, b, lo, hi = WINDOW
    half, c, brace = r1 * math.sin(math.radians(b - a) / 2), 2, 8      # brace: the slope under the foot of the rear right fin, which carries the tray
    s -= Pos(x, y) * Rot(0, 0, 180 - (a + b) / 2) * prism("front", [(-half + c, lo), (half - c, lo), (half, lo + c), (half, hi - c), (half - c, hi), (-half + brace, hi), (-half, hi - brace), (-half, lo + c)], 34, 52)
    s -= round_end(b, lo, hi, c, brace)
    for f in TIES:   # each tie goes through a slot under the wires and over a notch in the lip's edge
        slot = box(36, 50, -1.6, 1.6, 174.9, 176.6) + box(36, 50, -1.6, 1.6, top - 1.5, top + 9)
        s -= Pos(x, y) * Rot(0, 0, 180 - f) * slot
    return s


PARTS = {f.__name__: f for f in (neck_head_link, nod_cheek, head_neck_link, head_yoke, wire_tray)}

if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        save(name, PARTS[name]())
        if name == "head_neck_link":
            save("head_neck_link_to_print", head_neck_link_to_print())
