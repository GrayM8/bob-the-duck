"""Do the building steps work in the order that robot.py gives? Takes every step apart again and tells what is stuck.

    uv run build_order.py                    # all steps
    uv run build_order.py "Head deck" foot   # only steps with these words in their title

A step works if everything it adds can come off again in some order, with only the parts on the robot that are on it by then:
a screw needs room for its key and its way out, a part needs a way out, straight or with the parts that are already on it. A
piece from the bench has to get to its place as a whole, and a plug needs room in front of its socket. Wires don't count: a
hand moves them aside. That an iron reaches the regulator in the head is in test_head_floor.py; all else is soldered on the bench.
"""

import argparse
import re
import sys
from collections.abc import Iterable
from functools import cached_property

import fcl
import numpy as np
from scipy.spatial.transform import Rotation

import check
import joints
import pull_out
import shapes
from core import Item, Robot, turned
from robot import robot

# The bench pieces that get to their place in each step. "body" is what all others are put on.
BRINGS = {"Neck onto the body": ("head",), "Legs onto the hips": ("left leg", "right leg"), "Left lower leg": ("left foot",), "Right lower leg": ("right foot",), "Battery cradle": ("cradle",),
          "Neck post onto the turn servo": ("neck post",), "Head floor": ("head's floor",), "Back onto the head": ("back of the head",), "Face onto the head": ("face",), "Tail onto the body": ("tail",), "Leg covers": ("covers",)}  # fmt: skip
PLUGGED = {"head_yaw_servo.a": "Head turn servo", "left_hip_pitch_servo.a": "Left hip swing servo", "right_hip_pitch_servo.b": "Right hip swing servo"}  # plugs that go in before the step of their cable
OWN = {"Neck post with its wire tray": "neck post"}  # steps on a shared bench whose parts still are a piece of their own
TURNED = {"Head nod servo": {"head_yaw": -100.0}}  # steps that ask for a turned joint
EARLY = {"neck_collar": "Neck onto the body"}  # what has to be round its place long before it gets there
LATE = {"pin_plug": "Back onto the head"}  # what hangs beside its place for a while
KEYS = {r"m3x\d+_socket": 2.5, r"m3x\d+_button": 2, r"m2_5x\d+_socket": 2, r"m2x\d+_socket": 1.5, r"m2x\d+_flat": 1.3, r"m3x\d+_flat": 2, "servo_case_screw_2x8": 1.3}  # mm. The others are Phillips screws
ARMS = {1.3: (13, 45), 1.5: (15, 50), 2: (17, 55), 2.5: (19, 88)}  # mm: the short and the long arm of each hex key. The 2.5 is a long one, for the hip carrier's two rear screws
DRIVER = 3.6, 100  # mm: a screwdriver's width and length
RUB = 0.4  # mm a part may rub on its way, as in its place
FAR = 200  # mm: then a part is out
SOON = {**pull_out.PLUGS, "pin_plug": 10, "head_tray": 45}  # mm: these are out sooner. The head's floor lies round the neck then, and test_head_floor.py knows how it got there
# What only comes out on a way of its own, as its step's text says: mm forward, left and up, then degrees about these three through the middle of it.
# The first word is a part of what moves.
WAYS = {
    "left_knee_servo": [(0, 8.5, -8.5, 0, 0, 0), (0, 210, -8.5, 0, 0, 0)],  # the hip servo's rear shaft leaves through a groove at 45 degrees
    "right_knee_servo": [(0, -8.5, -8.5, 0, 0, 0), (0, -210, -8.5, 0, 0, 0)],
    "charging_jack": [(12, 0, 1, 0, 0, 0), (13, 3, 4, 0, 0, 0), (98, 1, 40, 0, 0, 0)],
    "tail_screw": [(-11.2, 0, 0, 0, 0, 0), (-10.6, 0, -2.2, 0, -22.5, 0), (-9.1, 0, -4, 0, -45, 0), (-24.7, 0, -19.6, 0, -45, 0)],  # back, then its head swings down out of the room with a click
    "trunk_tail": [(-8, 0, 8, 0, 0, 0), (-150, 0, 150, 0, 0, 0)],  # along the power button's way, whose key stands out when he is off
    "trunk_mid": [(0, 0, 19, 0, 0, 0), (-32, 0, 39, 0, -30, 0), (-155, 0, 102, 0, -65, 0)],
}  # fmt: skip
GIVES = {"trunk_mid": 2.0}  # mm by which its sides spring apart on the first bit of that way, until its hooks are over the deck's edges
CAPTIVE = {"tail_screw": "trunk_tail"}  # a screw that stays in its part when it is turned out
SIDES = [np.array(way, float) for way in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))]


def rod(start, way, d: float, long: float) -> fcl.CollisionObject:
    way = np.array(way, float) / np.linalg.norm(way)
    turn = Rotation.align_vectors([way], [[0, 0, 1]])[0].as_matrix()
    return fcl.CollisionObject(fcl.Cylinder(d / 2, long), fcl.Transform(turn, np.array(start) + way * long / 2))


def touching(one, two) -> bool:
    return bool(fcl.collide(one, two, fcl.CollisionRequest(), fcl.CollisionResult()))


def between(spots, fine: float):
    """All places on the way from spot to spot. fine: mm and degrees from one to the next, or if whole, how many there are between two."""
    for one, two in zip(np.array(spots, float), np.array(spots, float)[1:]):
        count = fine if isinstance(fine, int) else int(np.linalg.norm(two - one) / fine) + 1
        yield from ((part, one + (two - one) * part) for part in np.linspace(0, 1, count + 1)[1:])


class Building:
    def __init__(self, model: Robot):
        self.model = model
        self.items = {item.id: item for item in model.items if item.part.kind != "wire"}
        self.host = {id: item.held_by[0] for id, item in self.items.items() if item.part.id.startswith("insert_")}  # an insert is part of what it sits in
        self.solids = {id: check.Solid(id, shapes.build(item.part).bodies, item) for id, item in self.items.items() if id not in self.host}
        self.screws = {id for id, solid in self.solids.items() if check.is_screw(solid.item)}
        self.rubs: dict[tuple[str, str], float] = {}
        self.always = {}  # joints that a step wants turned
        self.turn_to({})

    def turn_to(self, pose: dict):
        pose = {**self.always, **pose}
        moved = joints.pose(pose)
        self.pose = pose
        self.at = {id: moved[solid.item.on] for id, solid in self.solids.items()}
        self.object = {id: fcl.CollisionObject(solid.tree, fcl.Transform(*self.at[id])) for id, solid in self.solids.items()}
        self.box = {}
        for id, solid in self.solids.items():
            turn, shift = self.at[id]
            corners = solid.corners @ turn.T + shift
            self.box[id] = corners.min(0), corners.max(0)

    # -------------------------------------------------------- what holds what

    @cached_property
    def joined(self) -> dict[str, set[str]]:
        """The parts each screw goes through or bites into."""
        found = {}
        for id in self.screws:
            solid = self.solids[id]
            near = [other for other in self.solids if other not in self.screws and check.close(self.solids[other], solid.low, solid.high, 0.1)]
            mine = {other for other in near if id in self.items[other].held_by or check.gap(self.solids[other], solid)[0] < 0.02}
            for insert, host in self.host.items():
                spot = np.array(self.items[insert].at)
                if (solid.low - 1 < spot).all() and (spot < solid.high + 1).all() and host in self.solids:
                    mine.add(host)
            found[id] = {CAPTIVE[id]} if id in CAPTIVE else mine
        return found

    # -------------------------------------------------------- a part's way out

    def deep(self, one: str, other: str, move, rub: float = RUB) -> bool:
        """Does a part, moved from its place, go deeper into another than it does there?"""
        still = check.between(self.at[other], self.at[one])
        if (one, other) not in self.rubs:
            self.rubs[one, other] = check.overlap(self.solids[other].whole, self.solids[one].whole, still)[0]
        turn, shift = move
        a, b = self.at[one]
        moved = check.between(self.at[other], (turn @ a, turn @ b + shift))
        return check.overlap(self.solids[other].whole, self.solids[one].whole, moved)[0] > max(self.rubs[one, other], rub)

    def far(self, group: Iterable[str]) -> float:
        """How far a group has to go until a hand can do what it likes with it."""
        group = list(group)
        if len(group) == 1:
            if group[0] in self.screws:
                turn = turned(self.items[group[0]].turn)[:, 2]
                points = self.solids[group[0]].pieces[0][0]
                return np.ptp(points @ turn) + 1
        return next((SOON[id] for id in group if id in SOON), FAR)

    def blockers(self, group: Iterable[str], others: Iterable[str], way: np.ndarray) -> set[str]:
        """The first parts that a group meets on a straight way out, or nothing if it gets all the way."""
        group, others = list(group), list(others)
        low = np.min([self.box[id][0] for id in group], 0)
        high = np.max([self.box[id][1] for id in group], 0)
        far = self.far(group)
        near = [o for o in others if (self.box[o][0] < np.maximum(high, high + way * far)).all() and (self.box[o][1] > np.minimum(low, low + way * far)).all()]
        for gone in [0.5, *range(1, 20), *range(20, 60, 3), *range(60, FAR, 8)]:
            if gone > far:
                return set()
            shift = way * gone
            if gone > 20 and not any((self.box[o][0] < high + shift).all() and (self.box[o][1] > low + shift).all() for o in near):
                return set()
            met = set()
            for id in group:
                a, b = self.box[id][0] + shift, self.box[id][1] + shift
                close = [o for o in near if (self.box[o][0] < b).all() and (self.box[o][1] > a).all()]
                if not close:
                    continue
                turn, at = self.at[id]
                here = fcl.CollisionObject(self.solids[id].tree, fcl.Transform(turn, at + shift))
                met |= {o for o in close if touching(here, self.object[o]) and self.deep(id, o, (np.eye(3), shift))}
            if met:
                return met
        return set()

    def on_its_way(self, group: set[str], there: set[str]) -> bool:
        """Whether a group comes out on the way that WAYS has for it."""
        way = next((WAYS[id] for id in sorted(group) if id in WAYS and not (id in CAPTIVE and len(group) > 1)), None)
        if way is None and (swing := next((id for id in group if id.endswith("_hip_pitch_servo")), None)):
            side = 1 if swing.startswith("left") else -1
            moves = [pull_out.tilted(x, z, tilt, side) for _, (x, z, tilt) in between(((0, 0, 0), *pull_out.TILTED), 7)]
            rub = pull_out.TILTED_RUB
        elif way is None:
            return False
        else:
            middle = np.mean([np.mean(self.box[id], 0) for id in group], 0)
            moves, rub = [], RUB
            if give := next((GIVES[id] for id in group if id in GIVES), 0):
                if any(self.meets(group, there - group, (np.eye(3), np.array(way[0][:3], float) * part), give) for part in np.linspace(0.05, 1, 12)):
                    return False
            for _, spot in between([way[0] if give else (0,) * 6, *way[give > 0 :]], 1.5):
                turn = Rotation.from_euler("xyz", spot[3:], degrees=True).as_matrix()
                moves.append((turn, middle - turn @ middle + spot[:3]))
        return not any(self.meets(group, there - group, move, rub) for move in moves)

    def meets(self, group: set[str], others: set[str], move, rub: float) -> bool:
        """Whether a group, moved from its place, is in the way of anything."""
        turn, all_of_it = move
        for id in group:
            a, b = self.at[id]
            shift = all_of_it + (turn @ np.array(WAYS[id][0][:3]) if id in CAPTIVE and len(group) > 1 else 0)  # turned out, but still in its part
            corners = np.array([[self.box[id][k >> j & 1][j] for j in range(3)] for k in range(8)]) @ turn.T + shift
            low, high = corners.min(0), corners.max(0)
            here = fcl.CollisionObject(self.solids[id].tree, fcl.Transform(turn @ a, turn @ b + shift))
            for other in others:
                if (self.box[other][0] < high).all() and (self.box[other][1] > low).all() and touching(here, self.object[other]) and self.deep(id, other, (turn, shift), rub):
                    return True
        return False

    def tied(self, group: set[str], there: set[str]) -> set[str]:
        """Screws that still hold the group to something else, and those that just go along with it."""
        hold, along = set(), set()
        for screw in self.screws & there:
            holds = self.joined[screw] & there
            if screw not in group and holds and holds <= group:
                along.add(screw)
            elif holds & group and holds - group or screw in group and holds - group:
                hold.add(screw)
        return hold, along

    def out(self, id: str, there: set[str], new: set[str], ways) -> tuple[set[str] | None, dict]:
        """What comes off together with a part, on the best of these ways. Else None and what stops it on each way."""
        best, stops = None, {}
        group = {id} | (new & {f"{id.partition('_')[0]}_{part}" for part in pull_out.ON_THE_SERVO} if id.endswith("_hip_pitch_servo") else set())
        if id in WAYS or len(group) > 1:
            hold, along = self.tied(group, there)
            if not hold and self.on_its_way(group | along, there):
                return group | along, {}
        for way in ways:
            group = {id}
            while True:
                hold, along = self.tied(group, there)
                if hold:
                    stops[tuple(way)] = hold
                    break
                group |= along
                met = self.blockers(group, there - group, way)
                if not met:
                    if best is None or len(group) < len(best):
                        best = group
                    break
                if met - new:
                    stops[tuple(way)] = met
                    break
                group |= met
            if best == {id}:
                break
        return best, stops

    # -------------------------------------------------------- a screw's key

    def key(self, id: str, there: set[str]) -> str:
        """Which tool turns this screw: a straight screwdriver, or a hex key's long arm, its ball end or its short arm."""
        solid, item = self.solids[id], self.items[id]
        turn, at = self.at[id]
        out = turn @ turned(item.turn)[:, 2]
        spot = turn @ np.array(item.at) + at
        points = solid.pieces[0][0] @ turn.T + at
        top = spot + out * (points @ out - spot @ out).max()
        others = [self.object[o] for o in there - {id}]
        free = lambda *bars: not any(touching(bar, other) for bar in bars for other in others)
        if free(rod(top + 0.2 * out, out, *DRIVER)):
            return "straight"
        size = next((size for words, size in KEYS.items() if re.search(words, item.part.id)), None)
        if size is None:
            return "straight" if free(rod(top + 0.2 * out, out, DRIVER[0], 60), rod(top + 60 * out, out, 15, 70)) else ""
        thick, (short, long) = size * 1.15, ARMS[size]
        side = np.cross(out, (0, 0, 1) if abs(out[2]) < 0.9 else (1, 0, 0))
        side /= np.linalg.norm(side)
        other_side = np.cross(out, side)
        around = lambda axis, a, b, n: [a * np.cos(t) + b * np.sin(t) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)]

        def turns(end, arm) -> bool:
            """Can the arm at the end go on by 60 degrees somewhere?"""
            ok = [free(rod(end, way, thick, arm)) for way in around(out, side, other_side, 36)]
            return any(all(ok[(k + j) % 36] for j in range(7)) for k in range(36))

        if free(rod(top + 0.2 * out, out, thick, long)) and turns(top + long * out, short):
            return "long arm"
        for tilt in (12, 25):
            for lean in around(out, side, other_side, 12):
                way = out * np.cos(np.radians(tilt)) + lean * np.sin(np.radians(tilt))
                if free(rod(top + 0.6 * out, way, thick, long)):
                    return "ball end"
        if free(rod(top + 0.2 * out, out, thick, short)) and turns(top + short * out, long):
            return "short arm"
        return ""

    def plug_meets(self, id: str, name: str, there: set[str]) -> set[str]:
        """What stands in the way of a plug on its way into a socket."""
        item = self.items[id]
        port = next(port for port in item.part.ports if port.name == name)
        size = next((size for words, size in check.PLUGS.items() if words in port.plug), None)
        if size is None:
            return set()
        turn, at = self.at[id]
        way = turn @ turned(item.turn)
        bar = rod(way @ np.array(port.at) + turn @ np.array(item.at) + at + way @ np.array(port.out), way @ np.array(port.out), 0.9 * size[0], size[1])
        return {other for other in there - {id, *item.may_touch} if touching(bar, self.object[other])}

    # -------------------------------------------------------- taking a step apart

    def poses_for(self, id: str) -> list[dict]:
        on = self.items[id].on
        near = [body["joint"] for body in joints.bodies() if body["joint"] and on in (body["id"], body["parent"])]
        return [{joint["name"]: float(angle)} for joint in near for angle in np.linspace(joint["min"], joint["max"], 7)]

    def with_a_joint_turned(self, there: set[str], new: set[str], whole: list[set[str]], notes: list[str]):
        """Takes off the first part that needs a joint turned for it."""
        for id in sorted(new - self.screws, key=lambda id: self.items[id].order):
            for pose in self.poses_for(id):
                self.turn_to(pose)
                group, _ = self.out(id, there, new, SIDES)
                self.turn_to({})
                if group and group < there:
                    there -= group
                    new -= group
                    notes.append(f"{', '.join(sorted(group))}: with {check.told(pose)}")
                    return
        for piece in list(whole):
            for pose in self.poses_for(max(piece)):
                self.turn_to(pose)
                hold, along = self.tied(piece, there)
                free = not hold and any(not self.blockers(piece | along, there - piece - along, way) for way in SIDES)
                self.turn_to({})
                if free:
                    there -= piece | along
                    new -= along
                    whole.remove(piece)
                    notes.append(f"the piece with {min(piece)}: with {check.told(pose)}")
                    return

    def apart(self, there: set[str], new: set[str], notes: list[str], base: bool = True, whole: list[set[str]] = ()) -> set[str]:
        """Takes the new parts off again, one by one, and gives back those that are stuck. The whole pieces come off as they are."""
        there, new, whole = set(there), set(new), [set(piece) for piece in whole]
        while new or whole:
            before = len(new) + len(whole)
            for piece in list(whole):
                hold, along = self.tied(piece, there)
                if not hold and all(self.key(id, there) for id in piece & set(CAPTIVE)) and (self.on_its_way(piece | along, there) or any(not self.blockers(piece | along, there - piece - along, way) for way in SIDES)):
                    there -= piece | along
                    new -= along
                    whole.remove(piece)
            for id in sorted(new & self.screws):
                way = self.at[id][0] @ turned(self.items[id].turn)[:, 2]
                tool = self.key(id, there)
                if not tool:
                    for pose in self.poses_for(id):
                        self.turn_to(pose)
                        if tool := self.key(id, there):
                            tool += f" with {check.told(pose)}"
                            break
                    self.turn_to({})
                if tool and (not self.blockers({id}, there - {id}, way) or id in WAYS and self.on_its_way({id}, there)):
                    if tool != "straight":
                        notes.append(f"{id}: {tool}")
                    there.discard(id)
                    new.discard(id)
            for alone in (True, False):
                for id in sorted(new - self.screws, key=lambda id: self.items[id].order):
                    if id not in new or not base and len(there) == 1:
                        continue
                    pull = np.array(self.items[id].pull, float)
                    pull = self.at[id][0] @ pull / np.linalg.norm(pull)
                    group, _ = self.out(id, there, new, [pull, *(way for way in SIDES if way @ pull < 0.99)])
                    if group and (alone and len(group) == 1 or not alone and group < there):
                        there -= group
                        new -= group
                        if len(group) > 1 and base:
                            notes.append(f"go on together: {', '.join(sorted(group - self.screws))}")
                        if len(group) > 1 and (stuck := self.apart(group, group, notes, base=False)):
                            notes.append(f"together with {id}, but {', '.join(sorted(stuck))} don't come off each other")
                if len(new) + len(whole) < before:
                    break
            if len(new) + len(whole) == before:
                self.with_a_joint_turned(there, new, whole, notes)
            if len(new) + len(whole) == before or not base and len(there) <= 1:
                break
        return new.union(*whole) if base or len(there) > 1 else set()


def plan(model: Robot):
    """For each step: what is there before it, what it adds, and which whole pieces it brings."""
    pieces: dict[str, set[str]] = {"": set()}
    items = {item.id for item in model.items if item.part.kind != "wire" and not item.part.id.startswith("insert_")}
    for step in model.steps:
        bench = OWN.get(step.title, "" if step.bench == "body" else step.bench)
        piece = pieces.setdefault(bench, set())
        brought = [pieces.pop(name) for name in BRINGS.get(step.title, ())]
        if step.title == "Leg covers":
            brought = [{id for id in both if id.startswith(side)} for both in brought for side in ("left", "right")]
        new = {id for id in set(step.adds) & items if id not in EARLY and id not in LATE}
        new |= {id for id, title in {**EARLY, **LATE}.items() if title == step.title}
        yield step, set(piece), new, brought
        piece |= new.union(*brought)
        if step.title in EARLY.values():
            piece -= set(EARLY)  # it lies loose until then, and gives way to a hand
    assert set(pieces) == {""}, f"never brought: {set(pieces)}"


def sockets(model: Robot) -> dict[str, list[str]]:
    """The sockets that get their plug in each step, as "item.port"."""
    wires, found = {wire.id: wire for wire in model.wires}, {}
    for step in model.steps:
        for wire in (wires[id] for id in step.adds if id in wires):
            for end in (wire.start, wire.end):
                found.setdefault(PLUGGED.get(end, step.title), []).append(end)
    return found


def look(building: Building, title: str, there: set[str], new: set[str], brought: list[set[str]], plugs: Iterable[str] = ()) -> tuple[list[str], list[str]]:
    """What is wrong with a step, and what is good to know."""
    building.always = TURNED.get(title, {})
    building.turn_to({})
    wrong, notes = [], []
    before, after = there.union(*brought), there | new.union(*brought)
    for end in plugs:
        id, _, name = end.partition(".")
        if id in building.solids and (met := min(building.plug_meets(id, name, before), building.plug_meets(id, name, after), key=len)):
            wrong.append(f"the plug for {end}: {', '.join(sorted(met))} in its way")
    left = building.apart(after, new, notes, whole=brought)
    rest = there | left
    for piece in brought:
        if piece & left:
            left -= piece
            hold, along = building.tied(piece, rest)
            stops = {tuple(way): building.blockers(piece | along, rest - piece - along, way) for way in SIDES}
            wrong.append(f"the piece with {min(piece)}: " + (f"held by {', '.join(sorted(hold))}; " if hold else "") + told(stops))
    for id in sorted(left):
        if id in building.screws:
            tool = building.key(id, rest)
            way = building.at[id][0] @ turned(building.items[id].turn)[:, 2]
            wrong.append(f"{id}: tool {tool or 'none'}, its way out is blocked by {', '.join(sorted(building.blockers({id}, rest - {id}, way))) or 'nothing'}")
        else:
            _, stops = building.out(id, rest, left, SIDES)
            wrong.append(f"{id}: " + told(stops))
    return wrong, notes


def told(stops: dict) -> str:
    return "; ".join(f"{way_name(way)}: {', '.join(sorted(met)[:4])}" for way, met in stops.items())


def way_name(way) -> str:
    names = {(0, 0, 1): "up", (0, 0, -1): "down", (1, 0, 0): "forward", (-1, 0, 0): "back", (0, 1, 0): "left", (0, -1, 0): "right"}
    return names.get(tuple(int(round(v)) for v in way), str(np.round(way, 2)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("words", nargs="*", help="only steps with one of these words in their title")
    parser.add_argument("--part", default="1/1", help="such as 2/4: only every fourth step, beginning with the second")
    args = parser.parse_args()
    part, parts = map(int, args.part.split("/"))
    building, bad = Building(robot()), 0
    plugs = sockets(building.model)
    for number, (step, there, new, brought) in enumerate(plan(building.model), 1):
        if number % parts != part % parts or args.words and not any(word.lower() in step.title.lower() for word in args.words):
            continue
        wrong, notes = look(building, step.title, there, new, brought, plugs.get(step.title, ()))
        bad += len(wrong)
        print(f"{number}. {step.title}: " + (f"{len(wrong)} wrong" if wrong else "fine"), *(f"   WRONG {line}" for line in wrong), *(f"   {line}" for line in notes), sep="\n", flush=True)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
