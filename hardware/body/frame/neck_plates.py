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
OUTER = 23.15, 21.75                        # how far out the left and the right plate reach. The neck cover rests on them
HORN = 18.9, 17.6                           # faces of the neck servo's horns
CASE = 16.1, 15.9                           # sides of the nod servo's case where its screws are
RAISED = (7.4, 121.4, 17.55), (9.55, 125.9, 18.15)     # what stands out of the case there: half its width, from which height up, and how far out it reaches
UNDER = 120.7                               # underside of the nod servo's case
SCREWS = 127.0, 123.26                      # heights of its two screws in each plate, 2 x 6
HEADS, POCKET = (19.5, 19.4), 4.4           # where their heads rest, and how wide the pockets for them are: wider ones would leave too little plastic beside them
SEAT = 3.6                                  # plastic under the heads of the horns' screws, M3 x 6, as in the neck's links
TURN = -20.0, 33.2                          # how far the neck leans back and forward, in degrees
BLOCK = 12.36, 10.11, 1.1                   # the neck servo's case, seen from the side: half its width, how far it reaches over its axis, and the room round it
ROUND = 11.3                                # radius of the lower end. The front deck and a cable pass close below it
LEDGE = 4.0, 3.0                            # how thick the ledge under the case is, and how far it reaches in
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
    p += (side(whole, near, HORN[k] + .01) & box(-60, 60, 0, s * 60, z - 2, 200)) - rod(2 * DISC, (x, 0, z), (x, s * 40, z))
    p += side(whole, CASE[k], near + .01) - side(swept(), 0, near + .02)
    low = UNDER - LEDGE[0]
    p += side([(-10.5, UNDER), (12.5, UNDER), (12.5, low), (-10.5, low)], CASE[k] - LEDGE[1], CASE[k] + .01)
    half, up, out = RAISED[k]
    p -= box(x - half, x + half, 0, s * out, up, 200)
    p -= horn_holes((x, s * HORN[k], z), (0, s, 0), SEAT, (6.8 if left else FREE, 9))
    for q in (-10.25, 10.25):
        p -= rod(2.5, (x + q, 0, SCREWS[k]), (x + q, s * 40, SCREWS[k])) + rod(POCKET, (x + q, s * HEADS[k], SCREWS[k]), (x + q, s * 40, SCREWS[k]))
    return p - rod(4.2, (COVER[0], s * (OUTER[k] - 5.95), COVER[1]), (COVER[0], s * 40, COVER[1]))


def neck_left_plate(): return plate()
def neck_right_plate(): return plate(False)


if __name__ == "__main__":
    save("neck_left_plate", neck_left_plate())
    save("neck_right_plate", neck_right_plate())
