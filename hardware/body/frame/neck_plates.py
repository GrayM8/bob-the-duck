"""neck_left_plate and neck_right_plate: they stand on the horns of the neck servo and hold the nod servo between them.

Drawn from the servos' data, the axes' places, our own neck links and the inside of the neck cover. Down at the horns
a plate is as thick as the neck servo's case leaves it. Above that it reaches in to the nod servo's case, and a ledge
goes under the case, so in a fall the case pushes on plastic and not on two small screws.
Each prints lying on its outer face, without supports.
"""
from trunk_shapes import *
from neck_links import horn_holes

PIVOT, NOD = (1.0, 90.0), 156.0              # x, z of the axis the neck turns round, and the height of the nod axis
MIDDLE = .1                                 # y of the middle of both servos
OUTER = 24.4, 21.75                         # how far out the left and the right plate reach. The neck cover rests on them, see neck() in design.py
HORN = 18.9, 17.6                           # faces of the neck servo's horns
CASE = 16.1, 15.9                           # sides of the nod servo's case where its screws are
RAISED = (7.4, 121.4, 17.55), (9.55, 125.9, 18.15)     # what stands out of the case there: half its width, from which height up, and how far out it reaches
UNDER = 120.7                               # underside of the nod servo's case
SCREWS = 127.0, 123.26                      # heights of its two screws in each plate, 2 x 8 on both sides
HEADS, POCKET = (21.5, 19.8), 4.4           # where their heads rest, on the right just below the outer face, and how wide the pockets for them are: wider ones would leave too little plastic beside them
SEAT = 5.5, 3.6                             # plastic under the heads of the horns' screws: M3 x 8 on the left, where the servo drives, and M3 x 6 on the right. Any less, and a screw could reach the servo's case
TURN = -20.0, 33.2                          # how far the neck leans back and forward, in degrees
BLOCK = 12.36, 10.11, 1.1                   # the neck servo's case, seen from the side: half its width, how far it reaches over its axis, and the room round it
ROUND = 11.3                                # radius of the lower end. The front deck and a cable pass close below it
LEDGE = 4.0, 3.0                            # how thick the ledge under the case is, and how far it reaches in
LIPS = 12.36, .2, 133.0                     # half the case's width, the room between it and the lips in front and behind, and how high they go. The screws have .25 mm of play in their holes, so in a fall the lips catch the case first
BEVEL = .4, 1.0                             # on the outer edges. The nod servo's cables pass over the right ones
COVER = 1.0, 107.0                          # x, z of the insert for the neck cover's screw, M3 x 8. A longer one would need a hole right through the left plate, just where it bends most in a fall
DISC, BESIDE = 10.6, .5                     # radius of a horn, and the room between a plate and the side of the neck servo's case above the horn
EDGE = [(14.8, 105), (16.5, 117), (16.8, 128), (15.6, 134), (12, 138.2)]     # front edge, from the horn's round up. The rear one mirrors it round the axis
FRONT = [(14.4, 85.5), (15.6, 94), (15.2, 101)], [(13.4, 86.5), (13.8, 94), (14.0, 98)]     # the same, beside the horn. On the right two cables pass close by
REAR = [(-9.9, 89), (-10.6, 92.3), (-12.3, 95.6), (-12.8, 101)], [(-9.9, 89), (-10.6, 92.3), (-12.2, 95.6), (-12.4, 100)]    # narrower: this edge swings down to the front deck when he leans forward
FREE = 7.8                                  # hole for the wide middle screw of the free horn, on the right


def swept():
    """What the neck servo's case sweeps as the neck leans, seen from the side. Everything farther in than the horns stays out of it."""
    wide, high, room = BLOCK
    corner = math.atan2(wide, high)

    def reach(a):   # of the case itself, at this angle from straight up
        return high / math.cos(a) if abs(a) < corner else wide / math.sin(min(abs(a), math.pi / 2))
    steps = [i * math.pi / 90 for i in range(-45, 46)]
    lean = [math.radians(TURN[0] + (TURN[1] - TURN[0]) * i / 40) for i in range(41)]
    far = [max(reach(a + q) for q in lean) + room for a in steps]
    x, z = PIVOT
    return [(x + f * math.sin(a), z + f * math.cos(a)) for a, f in zip(steps, far)] + [(x + 20, z - 60), (x - 20, z - 60)]


def plate(left=True):
    k, s = (0, 1) if left else (1, -1)
    x, z = PIVOT
    side = lambda points, a, b: prism("side", points, *sorted((s * a, s * b)))
    around = [(x + ROUND * math.sin(a), z - ROUND * math.cos(a)) for a in [math.radians(i) for i in range(-60, 61, 10)]]
    whole = around + FRONT[k] + EDGE + [(2 * x - q, h) for q, h in reversed(EDGE)] + REAR[k][::-1]
    p = side(whole, HORN[k], OUTER[k])
    p = chamfer([e for e in p.edges() if abs(abs(e.center().Y) - OUTER[k]) < .001], BEVEL[k])
    # farther in above the horn, where only the flat side of the neck servo's case is, and all the way in where the case never comes
    near = CASE[k] + BESIDE
    # (behind the horn it begins higher up: beside the disc only a thin sliver would be left there, and it would break first)
    p += (side(whole, near, HORN[k] + .01) & box(-60, 60, 0, s * 60, z - 2, 200)) - rod(2 * DISC, (x, 0, z), (x, s * 40, z)) - side([(-20, 80), (-5, 80), (-5, 93), (-11, 96.5), (-20, 101)], 0, HORN[k])
    # the two boxes let that room end square at the plate's edges, not in a sliver
    p += side(whole, CASE[k], near + .01) - side(swept(), 0, near + .02) - box(-30, -11.4, 0, s * (near + .02), 60, 101.6) - box(13.5, 30, 0, s * (near + .02), 60, 101.6)
    low = UNDER - LEDGE[0]
    # the ledge under the case, and a lip in front of it and behind it: a frame that is open at the top
    far, high = LIPS[0] + LIPS[1], LIPS[2]
    inside = [(x - far, 200), (x - far, UNDER), (x + far, UNDER), (x + far, 200)]
    frame = side([(x - 30, low), (x + 30, low), (x + 30, high), (x - 30, high)], CASE[k] - LEDGE[1], CASE[k] + .01) - side(inside, 0, 60)
    p += frame & side(whole, 0, 60)
    half, up, out = RAISED[k]
    p -= fillet(box(x - half, x + half, 0, s * out, up, 200).edges().filter_by(Axis.Y).group_by(Axis.Z)[0], .8)   # with round corners: in a fall a sharp one beside a screw would tear first
    p -= horn_holes((x, s * HORN[k], z), (0, s, 0), SEAT[k], (6.8 if left else FREE, 9))
    if not left: p -= rod(9.6, (x, s * (HORN[k] + SEAT[k]), z), (x, s * 40, z)) + box(x - 13, x - 7, s * (HORN[k] + SEAT[k]), s * 40, z - 2.4, z + 2.4)   # one opening with the four pockets, or edges as thin as a knife would be left between them. The rear one is open to the plate's edge for the same reason
    for q in (-10.25, 10.25):
        p -= rod(2.5, (x + q, 0, SCREWS[k]), (x + q, s * 40, SCREWS[k])) + rod(POCKET, (x + q, s * HEADS[k], SCREWS[k]), (x + q, s * 40, SCREWS[k]))
    return p - rod(4.2, (COVER[0], s * (OUTER[k] - (6.3 if left else 5.95)), COVER[1]), (COVER[0], s * 40, COVER[1]))


def neck_left_plate(): return plate()
def neck_right_plate(): return plate(False)


if __name__ == "__main__":
    save("neck_left_plate", neck_left_plate())
    save("neck_right_plate", neck_right_plate())
