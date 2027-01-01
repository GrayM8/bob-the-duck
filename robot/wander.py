"""Wandering: walk where the floor is free, turn away before bumping into anything.

It only knows what is on the map in nearby.py. It looks along every direction for the longest
free way, and heads there. When there is room it turns in a curve while it walks, because
turning on the spot is hard on its gears. Floor it hasn't seen doesn't count as free, so when
it isn't sure it stops and looks around. Lengths are in m, angles in rad, times in s, left is positive.
"""

import math
from dataclasses import dataclass

import numpy as np

from nearby import Nearby


@dataclass(frozen=True)
class Settings:
    speed: float = 0.25  # m/s, when the way is free
    turning: float = 0.8  # rad/s, in a curve and on the spot
    curve: float = 0.15  # m/s, the slowest and so the narrowest curve, or 0 for none at all
    side: float = 0.19  # half the width it needs. Its feet and head reach 0.14 to a side.
    squeeze: float = 0.155  # and with that it makes do when it gets nowhere otherwise
    stop: float = 0.28  # it stops this far from something, measured from its middle
    brake: float = 1.3  # s, how early it slows down: speed = way left / brake
    enough: float = 0.55  # a way at least this long is worth walking
    # Longer ways than this are all equally good. A shorter one makes it look for another, and
    # that has to be early enough for a curve.
    plenty: float = 1.3
    fresh: float = 0.4  # how much it prefers going where it hasn't been lately
    near: float = 0.50  # closer than this the camera can't see the floor ahead
    shy: float = 0.10  # m more room for what has just moved, because feet move on
    wait: float = 1.2  # s it stands still when something moves right in front of it
    forget: float = 40.0  # s until something it no longer sees is half forgotten
    nod: float = 13.0  # degrees it lowers its head while it wanders, to see what is close
    blind: bool = False  # takes floor it hasn't seen for free, to see what that does


class Wander:
    """Call step() about 50 times a second. The pictures go into the map by themselves."""

    THINK = 0.1  # s between decisions
    WAYS = np.radians(np.arange(-180, 180, 5))
    AS_FAR = 1.5  # it doesn't plan further than this
    BLOCK = 0.3  # size of the squares it counts its own visits in
    BACK_OFF, BACK = 0.10, 0.10  # m it steps back after a bump, and m/s
    GIVE_UP = 4.0  # s it tries to, or until something is there too. Then it turns where it stands.
    # At the edge of a rug or a door sill both feet can hang when it meets it straight on. So it
    # walks on turned a little to the right, then to the left, for so many s each. When that
    # gets it this many m further, it is over. It hangs when it hasn't got one STEP further
    # for so many s.
    ASKEW, ASKEW_FOR, OVER = math.radians(20), 1.5, 0.06
    ASIDE = 0.4  # m it needs to that side
    STEP, HANGS = 0.03, 0.8
    # Somebody's shoe right beside its feet is out of the camera's sight. When it walks against it,
    # its nose goes down, and while it just walks that hardly ever reaches TIPS. Then it stands for CATCH.
    # When it happens again within so many m and s, something is there: it steps back and stands
    # still a bit longer, because people walk on. Then it goes round.
    TIPS, CATCH, STAND_STILL = math.radians(7), 0.6, 1.0
    AGAIN, SOON = 0.10, 5.0
    ANOTHER = 10.0  # s without any of that, until it counts as something else that it touched
    HELD = 1.5  # s. When the edge guard holds it back for so long, there is no way on
    ROOM_TO_TURN = 0.22  # its back and feet reach 0.16 while it turns
    STANDS = 0.12  # what it bumps into is at least 0.17 from its middle
    AFTER = 0.3  # m that have to be free after a curve
    REMEMBER = 300.0  # s that it stays away from where it bumped into something
    SHOE = 15.0  # and from where its nose went down, unless that was at an edge: people walk on

    def __init__(self, nearby: Nearby, settings: Settings = Settings()):
        self.settings = settings
        self.map = nearby
        self.visits = {}  # square: when it was last there
        self.felt = []  # where it bumped into something it can't see: x, y, until when it stays away
        self.side = settings.side
        self.now = 0.0
        self.next_thought = 0.0
        self.way = None  # the direction it wants to go, by its own compass
        self.spin = 0  # 1 turning left on the spot, -1 right, 0 not
        self.stood = None  # where it was when it last got somewhere, and when: x, y, time
        self.backing = 0.0  # s left
        self.from_here = (0.0, 0.0)  # where it began to step back
        self.back = np.zeros(3)  # and how it walks meanwhile
        self.tries = []  # to get over an edge: to which side, -1 is right. The first is under way
        self.trying = 0.0  # s left of it
        self.standing = 0.0  # s it stands still once it has stepped back
        self.touches = 0  # how often its feet met something that it didn't see
        self.touched = -math.inf  # when it last did
        self.tipped = (math.inf, 0.0, 0.0)  # where and when its nose went down
        self.hung = (0.0, 0.0, 0.0)  # where, and which way it wanted to go
        self.further = (0.0, 0.0, 0.0)  # where and when it last got a step further
        self.waiting = 0.0  # s left
        self.patience = 0.0  # s it won't wait again
        self.walk = np.zeros(3)
        self.doing = "looking"

    def start_over(self):
        """After a fall, or when somebody carried it, it doesn't know exactly where things are any
        more. Also call it when the wandering is switched on again."""
        self.doing = "looking"  # so that hangs() starts to count anew
        self.felt.clear()
        self.way, self.spin, self.stood, self.backing = None, 0, None, 0.0
        self.tries.clear()
        self.standing = 0.0
        self.tipped = (math.inf, 0.0, 0.0)

    def step(self, at: np.ndarray, bump: float | None, passed: float, held=0.0, nose=0.0) -> np.ndarray:
        """How to walk now: ahead and left in m/s, turning left in rad/s.

        bump: where something keeps it from walking on, in rad from straight ahead. blocked.py
        notices that. None is nowhere.
        held: for how many s the edge guard has held it back (edges.py). That comes first.
        nose: how far it leans ahead, in rad."""
        self.now += passed
        self.map.now = self.now
        x, y, facing = at
        if nose > self.TIPS and self.walk.any() and self.backing <= 0 and self.standing <= 0:
            self.tips(x, y, facing)
        if self.standing > 0 and self.backing <= 0:
            self.standing -= passed
            self.doing, self.walk = "waiting", np.zeros(3)
            return self.walk
        if held > 0:
            self.tries.clear()
        elif not self.tries and self.hangs(x, y, facing, bump):
            self.try_both_sides(x, y, facing)
        if held > self.HELD:  # as good as a bump
            bump = 0.0
        if self.tries:
            if self.get_over(x, y, facing, bump, passed):
                return self.walk
        elif bump is not None and self.backing <= 0 and self.walk[0] > 0:
            self.feel(x, y, facing, bump)
        if self.backing > 0:
            gone = math.dist((x, y), self.from_here) >= self.BACK_OFF
            behind = bump is not None and self.back[:2] @ (math.cos(bump), math.sin(bump)) > 0
            self.backing = 0.0 if gone or behind else self.backing - passed
            self.doing = "backing off"
            self.walk = self.back
        elif self.now >= self.next_thought:
            self.next_thought = self.now + self.THINK
            self.think(x, y, facing)
        return self.walk

    def tips(self, x, y, facing):
        """Its nose goes down, so its feet can't get past something."""
        from_x, from_y, when = self.tipped
        again = math.dist((x, y), (from_x, from_y)) < self.AGAIN and self.now - when < self.SOON
        self.tipped, self.standing = (x, y, self.now), self.CATCH
        if again:
            self.tries.clear()
            self.feel(x, y, facing, 0.0, self.REMEMBER if self.at_edge(x, y, facing) else self.SHOE)
            self.touch()

    def touch(self):
        """That was somebody's shoe, or something like it. Once it has stepped back, it stands still
        for a moment."""
        self.standing = self.STAND_STILL
        self.touches += self.now - self.touched > self.ANOTHER
        self.touched = self.now

    def hangs(self, x, y, facing, bump) -> bool:
        """Whether it walks and hasn't got any further for a moment, with the edge of a rug or a
        sill right under it. The frame of a glass door looks like a sill, but there its head
        hits the glass before its feet get to the frame."""
        from_x, from_y, since = self.further
        c, s = math.cos(facing), math.sin(facing)
        step = c * (x - from_x) + s * (y - from_y) > self.STEP  # it rocks back too, that's none
        if step or self.doing not in ("walking", "curving"):
            self.further = (x, y, self.now)
            return False
        if bump is None and self.now - since <= self.HANGS:
            return False
        return self.at_edge(x, y, facing)

    def at_edge(self, x, y, facing) -> bool:
        """Whether the edge of a rug or a sill is right under it."""
        c, s = math.cos(facing), math.sin(facing)
        ahead, left = np.meshgrid(np.arange(-0.08, 0.05, 0.02), np.arange(-0.10, 0.11, 0.02))
        return self.map.rugs(x + c * ahead - s * left, y + s * ahead + c * left).sum() >= 12

    def room(self, x, y, way) -> float:
        """How far it can walk that way: no wall, no drop, and floor it has seen."""
        free, known = self.look_along(x, y)
        nearest = np.abs(turn_between(way, self.WAYS)).argmin()
        return min(free[nearest], known[nearest])

    def try_both_sides(self, x, y, facing):
        """Starts to get over an edge, if the way on is free. It hardly gets sideways while it
        turns, so a side is free when the way halfway to it is."""
        if self.room(x, y, facing) > self.settings.enough:
            for side in (-1, 1):
                if self.room(x, y, facing + side * self.ASKEW / 2) > self.ASIDE:
                    self.tries.append(side)
            self.trying, self.hung = self.ASKEW_FOR, (x, y, facing)

    def get_over(self, x, y, facing, bump, passed) -> bool:
        """Walks at the edge askew, first to one side, then to the other. False when it is done:
        it got over, or both didn't help, or something came in its way."""
        self.doing = "getting over"
        from_x, from_y, way = self.hung
        over = (x - from_x) * math.cos(way) + (y - from_y) * math.sin(way) > self.OVER
        self.trying -= passed
        if self.trying <= 0:
            self.tries = [] if over else self.tries[1:]
            self.trying = self.ASKEW_FOR
        if self.now >= self.next_thought:
            self.next_thought = self.now + self.THINK
            if self.room(x, y, facing) < self.settings.stop:
                self.tries = []
        if not self.tries:
            if not over:
                self.feel(x, y, facing, 0.0 if bump is None else bump)
            return False
        if bump is not None:  # blocked.py stops it until it has stood for a moment
            self.walk = np.zeros(3)
        else:
            off = turn_between(facing, way + self.tries[0] * self.ASKEW)
            self.walk = np.array([self.settings.speed, 0.0, np.clip(2 * off, -0.6, 0.6)])
        return True

    def feel(self, x, y, facing, bump, remember=REMEMBER):
        """Something is there that it didn't see. Remember it for so many s and step back from it,
        if it knows that the floor there is free."""
        way = facing + bump
        c, s = math.cos(way), math.sin(way)
        for side in (-0.2, -0.1, 0.0, 0.1, 0.2):
            self.felt.append((x + 0.17 * c - side * s, y + 0.17 * s + side * c, self.now + remember))
        self.felt = self.felt[-100:]
        behind = np.abs(turn_between(way + math.pi, self.WAYS)).argmin()
        far = 0.15 + self.BACK_OFF + 0.05
        out, beside = np.meshgrid(np.arange(0.05, far, 0.04), (-0.1, 0.0, 0.1))
        known = self.map.seen(x - c * out - s * beside, y - s * out + c * beside)
        room = self.look_along(x, y)[0][behind] > far and known.mean() > 0.9
        self.backing, self.from_here = self.GIVE_UP if room else 0.2, (x, y)
        self.back = np.array([-self.BACK * math.cos(bump), -self.BACK * math.sin(bump), 0.0])
        self.way = None

    def think(self, x, y, facing):
        want = self.settings
        self.map.move_to(x, y)
        self.map.fade(0.5 ** (self.THINK / want.forget))
        self.visits[self.block(x, y)] = self.now
        # Where it stands nothing can be, or it would never get out of there again.
        self.felt = [one for one in self.felt if math.dist(one[:2], (x, y)) > self.STANDS]

        if self.stood is None or math.dist((x, y), self.stood[:2]) > 0.4:
            self.stood = x, y, self.now
        self.side = want.side if self.now - self.stood[2] < 8 else want.squeeze
        free, known = self.look_along(x, y)
        way = np.minimum(free, known)  # how far it surely can walk in each direction
        ahead = turn_between(facing, self.WAYS)
        if self.somebody_moves(x, y, facing):
            self.doing, self.walk = "waiting", np.zeros(3)
            return
        best = self.choose(x, y, way, known, free, ahead)
        self.way = self.WAYS[best]
        off, long = ahead[best], way[best]

        straight = way[np.abs(ahead).argmin()]
        # Once it walks it goes on until it has to stop. To set off, the way must be worth it.
        worth = want.stop if self.walk[0] > 0 else want.enough
        if abs(off) < math.radians(35) and long > worth:
            self.doing, self.spin = "walking", 0
            left = min(long, straight if abs(off) > math.radians(10) else long) - want.stop
            speed = np.clip(left / want.brake, 0.0, want.speed)
            speed *= math.cos(off)
            self.walk = np.array([speed if speed > 0.04 else 0.0, 0.0,
                                  np.clip(1.6 * off, -want.turning, want.turning)])
            if self.walk[0] == 0 and abs(off) < math.radians(8):
                self.spin = self.spin or 1  # nowhere to go here, so look around
                self.walk[2] = self.spin * want.turning
            return
        speed = self.curve(x, y, facing, off) if long >= want.enough else 0.0
        if speed or not self.spin:
            self.spin = 1 if off > 0 else -1
        if speed:
            self.doing, self.walk = "curving", np.array([speed, 0.0, self.spin * want.turning])
            return
        self.doing = "turning" if long >= want.enough else "looking"
        # Slow down towards the end of the turn, not to swing past it.
        fast = want.turning if abs(off) > 0.5 else 0.5 * want.turning
        self.walk = np.array([*self.ease_away(x, y, facing), self.spin * fast])

    def head(self) -> float:
        """How far up the head should look, in rad."""
        return -math.radians(self.settings.nod)

    def curve(self, x, y, facing, turn) -> float:
        """How fast it can walk while it turns this far, or 0 when there is no room for that."""
        want = self.settings
        if not want.curve:
            return 0.0
        things, shy = self.in_the_way(x, y)
        now = np.hypot(things[:, 0], things[:, 1])
        angles = np.append(np.arange(0.2, abs(turn), 0.2), abs(turn))
        for speed in (want.speed, (want.speed + want.curve) / 2, want.curve):
            wide = speed / want.turning
            on = np.arange(0.1, self.AFTER + 0.05, 0.1)  # and straight on after it
            ahead = np.append(wide * np.sin(angles), wide * np.sin(abs(turn)) + on * math.cos(turn))
            left = np.append(wide * (1 - np.cos(angles)),
                             wide * (1 - math.cos(turn)) + on * math.sin(abs(turn)))
            left *= math.copysign(1, turn)
            c, s = math.cos(facing), math.sin(facing)
            way = np.stack([c * ahead - s * left, s * ahead + c * left], axis=1)
            if not self.map.seen(x + way[:, 0], y + way[:, 1]).all():
                continue
            far = np.hypot(*(way[:, None] - things).transpose(2, 0, 1))
            if not ((far < self.side + shy) & (far < now)).any():  # away from things is fine
                return speed
        return 0.0

    def ease_away(self, x, y, facing) -> np.ndarray:
        """A slow step ahead, back or sideways, away from what is so close that it would
        touch it while turning."""
        things, _ = self.map.things(x, y)
        far = np.hypot(things[:, 0], things[:, 1])
        close = (far < self.ROOM_TO_TURN) & (far > 0.05)
        if not close.any():
            return np.zeros(2)
        things, far = things[close], far[close, None]
        away = -(things / far * (self.ROOM_TO_TURN - far)).sum(axis=0)
        c, s = math.cos(facing), math.sin(facing)
        step = np.array([c * away[0] + s * away[1], -s * away[0] + c * away[1]])
        return 0.08 * step / max(np.linalg.norm(step), 0.03)

    def somebody_moves(self, x, y, facing) -> bool:
        """Something just moved right in front of it. Let it pass, but not forever."""
        self.waiting, self.patience = self.waiting - self.THINK, self.patience - self.THINK
        things, age = self.map.things(x, y)
        ahead = np.abs(turn_between(facing, np.arctan2(things[:, 1], things[:, 0]))) < 1.0
        close = np.hypot(things[:, 0], things[:, 1]) < 0.9
        if (ahead & close & (age < 0.4)).sum() >= 5 and self.patience <= 0:
            self.waiting = self.settings.wait
        if self.waiting <= 0:
            return False
        if self.waiting <= self.THINK:
            self.patience = 3.0
        return True

    def in_the_way(self, x, y):
        """Everything it has to keep away from, seen from the robot but not turned with it, and
        how many m more room each needs."""
        want = self.settings
        things, age = self.map.things(x, y)
        shy = np.where(age < 10, want.shy, 0.0)
        drops = self.map.drops(x, y)
        things = np.concatenate([things, drops])
        shy = np.append(shy, np.full(len(drops), want.shy))
        felt = [(fx - x, fy - y) for fx, fy, until in self.felt if self.now < until]
        if felt:
            things, shy = np.concatenate([things, felt]), np.append(shy, np.zeros(len(felt)))
        return things, shy

    def look_along(self, x, y):
        """For every direction: how far until something is in the way, and how far it has
        seen the floor."""
        want = self.settings
        things, shy = self.in_the_way(x, y)
        c, s = np.cos(self.WAYS)[:, None], np.sin(self.WAYS)[:, None]
        free = np.full(len(self.WAYS), self.AS_FAR + want.stop)
        if len(things):
            along = c * things[:, 0] + s * things[:, 1]
            beside = np.abs(-s * things[:, 0] + c * things[:, 1])
            in_the_way = (beside < self.side + shy) & (along > -0.1)  # its heels swing out too
            free = np.minimum(free, np.where(in_the_way, along - shy, np.inf).min(axis=1))
        if want.blind:
            return free, free
        steps = np.arange(want.near, self.AS_FAR + want.stop, 0.08)
        known = np.ones((len(self.WAYS), len(steps)), bool)
        for beside in (-0.9 * self.side, 0.0, 0.9 * self.side):
            known &= self.map.seen(x + c * steps - s * beside, y + s * steps + c * beside)
        first = np.where(known.all(axis=1), len(steps), (~known).argmax(axis=1))
        far = np.append(steps, self.AS_FAR + want.stop)[first]
        return free, np.where(first == 0, 0.0, far)

    def choose(self, x, y, way, known, free, ahead) -> int:
        """The best direction: a long free way, not far to turn, not where it just was."""
        want = self.settings
        score = np.minimum(way, want.plenty)
        # A direction it hasn't looked at is worth a look, if nothing else is any good.
        unseen = (known == 0) & (free > want.enough)
        score = np.where(way < want.enough, np.where(unseen, 0.45, 0.2 * way), score)
        score = score - 0.12 * np.abs(ahead)
        for out in (0.5, 1.0):
            spots = zip(x + out * np.cos(self.WAYS), y + out * np.sin(self.WAYS))
            age = np.array([self.now - self.visits.get(self.block(*spot), -1e9) for spot in spots])
            score = score - want.fresh * np.exp(-age / 60) * (way >= out)
        if self.way is not None:  # stay with the last choice unless another is clearly better
            score = score + 0.25 * np.exp(-np.square(turn_between(self.way, self.WAYS) / 0.2))
        if self.spin:  # and don't turn back halfway
            score = score - 0.3 * (np.sign(ahead) != self.spin) * (np.abs(ahead) > 0.3)
        return int(score.argmax())

    def block(self, x, y) -> tuple:
        return math.floor(x / self.BLOCK), math.floor(y / self.BLOCK)


def turn_between(start, end):
    """The shortest turn from one direction to another, left is positive."""
    return (end - start + math.pi) % (2 * math.pi) - math.pi
