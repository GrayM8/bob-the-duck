"""How every printed part goes onto the printer: one table for all of them, and a file for each, turned the right way up.

    uv run printing.py                      checks every part and writes PRINTING.md. Five to ten minutes the first time
    uv run printing.py head_hood nod_cheek  shows only these, with every place that needs support or is thin
    uv run printing.py --files              writes the print files too, into _out/print

WAY says which way is up for each part. It has to be the way its strength was calculated for: test_printing.py checks that
against frame_parts.py. A new part needs a line there, or a test fails. thin_walls.py and overhangs.py do the checking.
Times and grams come from a real slicer: slicing.py runs it, and writes this page too.
"""

import argparse
import hashlib
import inspect
import json
import os
import re
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import manifold3d
import numpy as np

import check
import shapes
from core import Item, turned
from layers import HEIGHT, NOZZLE, Layers, solid_of, turn_up
from overhangs import overhangs
from parts.plastics import ASA, CLEAR, NYLON, SOFT_TPU, TPU, sliced
from robot import NOT_YET, not_yet, robot
from thin_walls import thin_skins, thin_walls

HERE = Path(__file__).parent
OUT = HERE / "_out" / "print"
LOOKED = HERE / "_out" / "looked"  # what it found out about each part last time
PAGE = HERE / "PRINTING.md"
BED = 256  # mm, each way, as in a Bambu Lab P1S. No printer is chosen yet: docs/decisions.md
EDGE = 8  # mm that a brim needs all round
HEAT_UP = 6  # minutes the printer takes before each plate, to heat up and to measure the bed

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def down(axis):
    return tuple(-x for x in axis)


@dataclass(frozen=True)
class Way:
    up: tuple  # robot coordinates. For the legs: of the left one
    stands_on: str
    note: str = ""
    support: str = ""  # where it goes, if it needs any
    brim: bool = False


@dataclass(frozen=True)
class Plastic:
    least: float  # mm, a sensible limit for a wall: two lines, or one of soft TPU
    how: str  # to print it. What it costs and where to get it is in LOADS.md


PLASTICS = {
    ASA: Plastic(2 * NOZZLE, "260 °C, bed 100 °C, closed and warm printer. Fan off, but at 30% where something hangs over"),
    NYLON: Plastic(2 * NOZZLE, "PA612-CF15. Hardened nozzle, 300 °C, bed 50 °C, dried for 10 hours at 100 °C and printed from a dry box. Afterward 16 hours at 100 °C in an oven"),
    SOFT_TPU: Plastic(NOZZLE, "Slow, dry and with the printer's door open. The slicer has to vary the width of its lines: some walls are one line wide"),
    TPU: Plastic(NOZZLE, "Slow, dry and with the door open"),
    CLEAR: Plastic(NOZZLE, "A crumb of it. Any clear PETG will do"),
}
COLORS = {"#e6e5e0": "white", "#17181a": "black", "#2a2c30": "black", "#f4f8ff": "clear"}

# Which way up, by the part's id without its side
WAY = {
    # ---- head. new_head.py is drawn for these ways and holds them itself
    "head_hood": Way((), "its roof, upside down", support="Small ones at the two slanted ledges inside, low on the sides"),
    "head_face": Way((), "its back"),
    "camera_ring": Way((), "its back"),
    "face_carrier": Way((), "its front", support="Low, under the slanted box round the depth camera's lenses"),
    "head_cowl": Way((), "its lip", support="Inside, under the slanted frame of the speaker", brim=True),
    "speaker_clamp": Way((), "its back"),
    "head_tray": Way((), "its floor", support="Low, under the slanted rim all round, and under the holder that stands on the right"),
    "head_deck": Way((), "its underside", support="1 to 3 mm high, under the frame in the middle"),
    "bearing_mount": Way((), "its back, the bearing's hole up"),
    "head_servo_mount": Way(Z, "its lower edge, as it stands in the robot", "Its roof is a bridge of 25 mm. If it sags more than 0.3 mm, scrape it: the servo has to go in all the way", "Under the roof and the four pockets for the screws"),
    "head_pad": Way((), "its underside"),
    "antenna_base": Way((), "its flat side", support="Low, under the rim"),
    "antenna_rod": Way((), "its flat side", support="1 mm high, all along the thin rod", brim=True),
    "washer": Way((), "its flat side"),
    # ---- neck
    "neck_head_link": Way(down(Y), "its left cheek, on its side", support="Under the post and both arms, which hang beside the cheek"),
    "nod_cheek": Way(Y, "its outer face"),
    "head_neck_link": Way(Z, "a foot of its own, tilted by 45 degrees", "**Leave it as it lies in its file,** without supports or a brim: flat on its round face it would be too weak. Afterward cut the two little walls off at their teeth with side cutters, then the thin sheet round the edge it stood on"),
    "head_yoke": Way(down(Z), "its flat top"),
    "wire_tray": Way(Z, "its floor", support="In the wide window, or the strip above it sags"),
    "neck_left_plate": Way(down(Y), "its outer face"),
    "neck_right_plate": Way(Y, "its outer face"),
    "neck_yoke_left": Way(down(Y), "its outer face"),
    "neck_yoke_right": Way(Y, "its outer face"),
    "neck_collar": Way(down(Z), "its top"),
    # ---- body
    "trunk_bottom": Way(Z, "its foot, bearing rings down", "The slicer warns that something hangs over. It means the ceilings of the four pockets for the screws' heads, bridges of 7 mm: go on", brim=True),
    "trunk_top_front": Way(X, "its back face", "Tall on narrow walls", brim=True),
    "neck_plate": Way(down(X), "its front face"),
    "adapter_holder": Way(X, "its back"),
    "trunk_top_back": Way(X, "its back end", brim=True),
    "battery_cradle": Way(X, "its back plate", "The slicer warns of a floating cantilever. It means the bridges over the two openings at its sides, 17 mm long and held at both ends: go on", brim=True),
    "battery_bar": Way(down(X), "its big flat face, the one toward the battery"),
    "button_key": Way((0.7071, 0, -0.7071), "its face"),
    "button_housing": Way((-0.7071, 0, 0.7071), "its open back"),
    "light_bar": Way((-0.7071, 0, 0.7071), "its wide side", brim=True),
    "trunk_front": Way(down(Z), "its top, upside down", brim=True),
    "trunk_mid": Way(down(Z), "its top, upside down", support="Low, under the slanted rear of the roof and the two blocks beside it, and under the edges of the two raised covers over the hips", brim=True),
    "trunk_tail": Way((0.2588, 0, -0.9659), "its slanted top, upside down", support="In the recess for the black catch, under its lower edge, and inside under the thicker wall beside the button and the two ribs"),
    "battery_latch": Way(X, "its outer face"),
    "pan_front": Way(Z, "its floor, as it sits on the robot", brim=True),
    "pan_rear": Way((0.7071, 0, 0.7071), "its slanted back", brim=True),
    "pan_edge": Way((0.7071, 0, 0.7071), "its slanted outside, bulb up", brim=True),
    # ---- legs
    "hip_upper": Way(down(Z), "the round face on the horn, open side up"),
    "hip_bracket": Way(down(Z), "its roof, upside down", support="Under the two arms, in the round openings for the horns, and under the foot of the outer plate", brim=True),
    "hip_lower": Way(Z, "its round pin", support="Under its floor, round the pin", brim=True),
    "thigh_outer_plate": Way(down(Y), "the two posts for the cover's screws", support="5 mm high, under the whole plate", brim=True),
    "thigh_inner_plate": Way(Y, "its inner face"),
    "thigh_spacer": Way(Z, "its large flat face"),
    "thigh_shell": Way(down(Z), "its top, upside down", support="Small ones inside, under the bosses for the caps' screws", brim=True),
    "hip_cap": Way(Y, "its inner face"),
    "knee_cap": Way(Y, "its inner face"),
    "shin_plate": Way(down(Y), "its outer face"),
    "shin_inner_plate": Way(Y, "its outer face"),
    "shin_spacer": Way(Z, "its large flat face"),
    "shin_guard": Way(down(Y), "its outer face", brim=True),
    "ankle_cap": Way(down(Y), "its outer face"),
    "foot_plate": Way(Z, "its flat side, ribs up"),
    "foot_inner_arm": Way(Y, "its outer face"),
    "foot_outer_arm": Way(down(Y), "its outer face"),
    "foot_shell": Way(X, "its heel", support="A thin one under the front edge of the opening", brim=True),
    "toe_cap": Way(X, "its rear face"),
    "sole": Way(down(Z), "its flat side, upside down", "Its outer ribs are two lines wide, the middle one and the walls one. Print two new ones as soon as one has a hole"),
    "soft_pad": Way(Z, "its flat side, pegs up", brim=True),
}


def plain(id: str) -> str:
    """A part's name without its side: both sides print alike."""
    id = id.removeprefix("new_")
    if id.startswith("washer_"):  # ten of the same
        return "washer"
    return id if id in WAY else re.sub(r"^(left|right)_|_(left|right)(?=_|$)", "", id)


@cache
def head_ways() -> dict:
    from parts.head_shell import _drawing

    return _drawing()[0].PRINT_UP


def way(item: Item) -> Way:
    return WAY[plain(item.part.id)]


def way_up(item: Item) -> tuple:
    up = way(item).up
    if not up:
        return tuple(float(x) for x in np.asarray(head_ways()[item.part.id], float))
    return (up[0], -up[1], up[2]) if re.match(r"(new_)?right_", item.part.id) else up


def settings(item: Item) -> tuple[int, float]:
    """Loops and infill. The frame and the neck are solid, as their strength was calculated, and so is everything soft or small."""
    return (4, 0.4) if item.part.layer == "shell" and item.part.material == "ASA" else (5, 1.0)


def special(item: Item):
    """The solid as it goes to the printer, if that isn't the part as it sits on the robot."""
    name = item.part.id.removeprefix("new_")
    if name not in ("head_neck_link", "soft_pad"):
        return None
    from parts.trunk import FRAME

    sys.path += [str(FRAME)] * (str(FRAME) not in sys.path)
    import legs
    import neck_links

    if name == "head_neck_link":
        return neck_links.head_neck_link_to_print()
    return legs.knee_pad()


def drawn(item: Item) -> Layers:
    """As it lies on the printer, but with every hole still open."""
    solid = special(item)
    if solid is None:
        return Layers(check.Solid(item.id, shapes.build(item.part).bodies, item).whole, way_up(item))
    mesh = shapes.mesh_of(item.part.id, solid)
    return Layers(solid_of(mesh.corners, mesh.sides), way_up(item))


def lying(item: Item) -> Layers:
    """As it lies on the printer, with its skins."""
    part = drawn(item)
    discs = [manifold3d.Manifold.cylinder(one.high - one.low, one.wide / 2 + 0.2, circular_segments=48).translate((*one.spot, one.low)) for one in skins(item, part)]
    return Layers(manifold3d.Manifold.batch_boolean([part.solid.transform(back(part)), *(disc.transform(back(part)) for disc in discs)], manifold3d.OpType.Add), way_up(item)) if discs else part


# ---------------------------------------------------------------- skins over screw holes


@dataclass(frozen=True)
class Hole:
    """The hole in the ceiling of a pocket that is open to the bed."""

    at: tuple  # its middle, in robot coordinates
    wide: float
    spot: tuple  # the same on the bed
    low: float  # where a skin has to begin and end, mm above the bed
    high: float
    screw: str  # the one whose head sits on its rim, or ""


def back(part: Layers) -> np.ndarray:
    """From the bed to where it sits on the robot."""
    return np.c_[part.turn.T, -part.turn.T @ part.shift]


def pockets(item: Item, part: Layers) -> list[Hole]:
    """Round holes whose rim has nothing under it, because a wider pocket lies below."""
    screws, found = [other for other in robot().items if check.is_screw(other)], []
    for i, cut in enumerate(part.cuts[1:-1], 1):
        for ring in cut.to_polygons():
            area = np.sum(np.roll(ring[:, 0], -1) * ring[:, 1] - ring[:, 0] * np.roll(ring[:, 1], -1)) / 2  # more than 0 for a hole
            if not 2.5 < area < 20 or np.linalg.norm(ring - np.roll(ring, 1, 0), axis=1).sum() ** 2 > 1.1 * 4 * np.pi * area:
                continue
            hole = manifold3d.CrossSection([ring[::-1]])
            rim = hole.offset(0.6, manifold3d.JoinType.Round, 2, 24) - hole
            if (rim ^ part.cuts[i - 1]).area() > 0.4 * rim.area() or (hole ^ part.cuts[i + 1]).area() > 0.2 * area:
                continue
            spot, wide = (ring.min(0) + ring.max(0)) / 2, 2 * float(np.sqrt(area / np.pi))
            heights = part.solid.to_mesh().vert_properties[:, 2]
            middle = (i + 0.5) * HEIGHT  # of the layer, where the slicer looks whether there is plastic
            ceiling = next((float(z) for z in np.unique(heights[(heights > middle - HEIGHT - 1e-4) & (heights < middle + 1e-4)]) if (rim ^ part.solid.slice(z + 1e-3)).area() > 0.6 * rim.area()), middle)
            low, high = i * HEIGHT, (i + 1) * HEIGHT
            for k in (i - 1, i):
                if abs(ceiling - (k + 0.5) * HEIGHT) < 1e-3:  # it begins in the very middle of a layer, and nobody knows if the slicer prints it with this one or the next
                    low, high = ceiling, (k + 2) * HEIGHT
            at = part.on_robot([[*spot, (low + high) / 2]])[0]
            through = ""
            for screw in screws:
                way, far = turned(screw.turn)[:, 2], np.array(screw.at) - at
                if abs(far @ way) < 1 and np.linalg.norm(far - far @ way * way) < 0.6:
                    through = screw.id
            found.append(Hole(tuple(at.round(2).tolist()), wide, tuple(spot.tolist()), low, high, through))
    return found


def skins(item: Item, part: Layers | None = None) -> list[Hole]:
    """The screw holes that its print file closes with a skin of one layer. Over a pocket the first layer would be laid as rings round the
    hole, and they drop: then the screw's head gets a rough seat. Closed, the lines go straight from side to side, and the screw breaks the skin.
    Only under a screw's head: a hole for a wire, an insert, a shaft or the head itself stays open."""
    return [hole for hole in pockets(item, part or drawn(item)) if hole.screw]


def print_file(item: Item):
    """The exact solid, turned the way it lies on the printer and standing on z = 0."""
    from build123d import Cylinder, Location, Plane, Pos

    solid = special(item)
    if solid is None:
        a, b, c = item.turn
        turn = Location((0, 0, 0), (0, 0, c)) * Location((0, 0, 0), (0, b, 0)) * Location((0, 0, 0), (a, 0, 0))
        solid = Pos(*item.at) * turn * shapes.cad(item.part)[0]
    rows = turn_up(way_up(item))
    solid = Plane((0, 0, 0), x_dir=tuple(rows[0]), z_dir=tuple(rows[2])).location.inverse() * solid
    box, part = solid.bounding_box(), drawn(item)
    solid = Pos(-box.min.X, -box.min.Y, -box.min.Z) * solid
    for one in skins(item, part):
        solid += Pos(*one.spot, (one.low + one.high) / 2) * Cylinder(one.wide / 2 + 0.2, one.high - one.low)
    return Pos(-part.size[0] / 2, -part.size[1] / 2, 0) * solid


# ---------------------------------------------------------------- one part


def by_slicer(item: Item, volume: float) -> dict | None:
    """What the slicer found out about a part, unless it was another shape then."""
    one = sliced().get(item.part.id)
    return one if one and abs(one["volume"] - volume) < 0.004 * volume + 0.011 else None


def look(item: Item) -> dict:
    """Everything the table says about a part. Remembered until its shape, its way up or this check changes."""
    part = lying(item)
    points = part.solid.to_mesh()
    mark = hashlib.md5(np.round(points.vert_properties, 3).tobytes() + points.tri_verts.tobytes() + item.part.material.encode())
    for name in ("layers.py", "thin_walls.py", "overhangs.py"):
        mark.update((HERE / name).read_bytes())
    mark.update(inspect.getsource(look).encode())
    file = LOOKED / f"{item.part.id}.json"
    if file.exists() and (saved := json.loads(file.read_text(encoding="utf-8")))["mark"] == mark.hexdigest():
        return saved
    plastic = PLASTICS[item.part.material]
    air, walls = overhangs(part), thin_walls(part, NOZZLE)
    found = {
        "mark": mark.hexdigest(),
        "size": part.size.round(1).tolist(),
        "on_bed": round(part.cuts[0].area()),
        "bridge": round(air.bridge),
        "bridge_at": None if air.bridge_at is None else air.bridge_at.round(1).tolist(),
        "volume": round(part.solid.volume() / 1000, 2),
        "needs_support": bool(air.area),
        "hangs": [str(hang) for hang in air.hangs],
        "holes": [one.at.round(1).tolist() for one in walls if one.kind == "wall" and one.above_bed[1] - one.above_bed[0] > 1.1],  # a lower one is where a round hole comes out of a slope
        "unprintable": [str(one) for one in walls],
        "thin": [str(one) for one in thin_walls(part, plastic.least)],
        "skins": [str(one) for one in thin_skins(drawn(item))],
        "closed": [round(hole.wide, 1) for hole in skins(item)],
    }  # fmt: skip
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found, indent=1), encoding="utf-8")
    return found


def look_at(id: str) -> tuple[str, dict]:
    lowly()
    return id, look(items()[id])


def lowly():
    """Other programs go first."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
    else:
        os.nice(10)


@cache
def items() -> dict[str, Item]:
    """One item for every printed part, by the part's id."""
    found = {}
    for item in robot().items:
        if item.part.kind == "printed":
            found.setdefault(item.part.id, item)
    return found


def checked(ids: list[str], threads: int) -> dict[str, dict]:
    for id in ids:
        shapes.build(items()[id].part)  # one after the other: they share the cache
    if threads == 1 or len(ids) == 1:
        return {id: look(items()[id]) for id in ids}
    with ProcessPoolExecutor(min(threads, len(ids))) as pool:
        return dict(pool.map(look_at, ids))


# ---------------------------------------------------------------- the page


SECTIONS = {"Head": ("head", "antennas"), "Neck": ("neck",), "Body": ("body",), "Legs": ("left leg", "right leg")}


@dataclass
class Row:
    name: str
    items: list[Item]  # the same shape, or its mirror image
    many: int  # on the robot
    found: dict
    sliced: dict | None  # what the slicer says


def rows(found: dict[str, dict]) -> list[Row]:
    """One for each different part. Left and right share one if they are mirror images."""
    count: dict[str, int] = {}
    for item in robot().items:
        if item.part.kind == "printed":
            count[item.part.id] = count.get(item.part.id, 0) + 1
    joined: dict[str, Row] = {}
    for id, item in items().items():
        if id not in found:
            continue
        name = plain(id)
        if name in joined and abs(joined[name].found["volume"] - found[id]["volume"]) < 0.03 * found[id]["volume"] + 0.01:
            joined[name].items.append(item)
            joined[name].many += count[id]
        else:
            joined[name if name not in joined else id] = Row(item.part.name, [item], count[id], found[id], by_slicer(item, found[id]["volume"]))
    for row in joined.values():
        if len(row.items) > 1:
            row.name = re.sub(r"^(Left|Right) |, (left|right)$| \((left|right)\)", "", row.name)
            row.name = row.name[0].upper() + row.name[1:]
    return list(joined.values())


def clock(minutes: float) -> str:
    """Rounded, because it is only an estimate."""
    if minutes < 55:
        return f"{max(5, 5 * round(minutes / 5))} min"
    return f"{round(minutes / 30) / 2:g} h"


def weight(grams: float) -> str:
    return f"{grams:.1f} g" if grams < 9.95 else f"{grams:.0f} g"


def color(item: Item) -> str:
    return COLORS[shapes.build(item.part).bodies[0].color]


def filament(item: Item) -> str:
    short = item.part.material.partition(" (")[0]
    return short[0].upper() + short[1:] if item.part.material in (NYLON, CLEAR) else f"{short}, {color(item)}"


def closed(sizes: list[float]) -> list[str]:
    """What to say about the skins in a part, by the width of its closed holes."""
    if not sizes:
        return []
    key = "2 mm" if min(sizes) > 2.9 else "1.5 mm"
    return [f"{len(sizes) if len(sizes) > 1 else 'One'} of its screw holes {'are' if len(sizes) > 1 else 'is'} closed by a thin skin: push a {key} hex key through"]


def page(found: dict[str, dict]) -> str:
    every = rows(found)
    lines = [HEAD.format(bed=BED, height=HEIGHT, nozzle=NOZZLE, heat_up=HEAT_UP)]
    lines += ["| Filament | Parts | Grams, with supports and brims | Hours | How |", "|---|---|---|---|---|"]
    kinds = list(dict.fromkeys(filament(row.items[0]) for row in every))
    for kind in sorted(kinds, key=lambda kind: -sum(row.items[0].part.grams * row.many for row in every if filament(row.items[0]) == kind)):
        mine = [row for row in every if filament(row.items[0]) == kind]
        grams = sum((one["grams"] + one["support"] + one["brim"]) * row.many for row in mine if (one := row.sliced))
        hours = sum(one["minutes"] * row.many for row in mine if (one := row.sliced)) / 60
        lines.append(f"| {kind} | {sum(row.many for row in mine)} | {weight(grams)} | {max(1, round(hours))} | {PLASTICS[mine[0].items[0].part.material].how} |")
    if waiting := not_yet([row.items[0] for row in every]):
        lines[1:1] = [f"**Don't print these yet:** {waiting}", ""]
    lines += ["", LEGEND]
    for title, areas in SECTIONS.items():
        lines += [f"## {title}", "", "| Part | How many in all | Filament | Walls | Stands on | Supports | Size on the bed, mm | Time each | Grams each | Watch out for |", "|---|---|---|---|---|---|---|---|---|---|"]
        for row in every:
            if row.items[0].area not in areas:
                continue
            item, one = row.items[0], row.found
            how = way(item)
            real = row.sliced or {}
            support = how.support + (f", {weight(real['support'])}" if real else "") if how.support else ""
            across, deep, tall = (round(x) for x in one["size"])
            note = ". ".join(words.rstrip(".") for words in (["Use a brim"] if how.brim else []) + closed(row.found["closed"]) + ([how.note] if how.note else []) + (["**Don't print it yet**"] if item.id in NOT_YET else []))
            lines.append(f"| {row.name} | {row.many} | {filament(item)} | {'solid' if settings(item)[1] == 1 else 'cover'} | {how.stands_on[0].upper() + how.stands_on[1:]} | {support} | {across} x {deep}, {tall} tall | {clock(real['minutes']) if real else '?'} | {weight(real['grams']) if real else '?'} | {note} |")
        lines.append("")
    lines += ["## Not right yet", ""]
    wrong = problems(every)
    lines += [f"- {line}" for line in wrong] or ["Nothing: every part fits the bed, and no wall is thinner than the nozzle."]
    lines += ["", MARK + ", ".join(f"{id} {one['volume']:.2f}" for id, one in sorted(found.items())) + " -->", ""]
    return "\n".join(lines)


def problems(every: list[Row]) -> list[str]:
    found = []
    for row in every:
        across, deep, tall = row.found["size"]
        edge = 2 * EDGE * way(row.items[0]).brim
        if max(across, deep) + edge > BED or tall > BED:
            found.append(f"**{row.name}** doesn't fit the bed.")
        if row.found["holes"]:
            places = "; ".join(str(tuple(place)) for place in row.found["holes"][:4])
            found.append(f"**{row.name}** has a wall thinner than {NOZZLE} mm, where a hole will stay: at {places} in robot coordinates.")
        if row.found["needs_support"] and not way(row.items[0]).support:
            found.append(f"**{row.name}** needs a support that nobody has thought of: `uv run printing.py {row.items[0].id}` says where.")
        if not row.sliced:
            found.append(f"**{row.name}** has changed since it was sliced. `uv run slicing.py {row.items[0].part.id}` fills in its time and grams.")
            continue
        for name, words in (("missing", "The slicer leaves out a wall of"), ("in_air", "The slicer starts in the air with")):
            for spot in row.sliced[name][:3]:
                found.append(f"**{row.name}:** {words} {spot['area']} mm2 at {tuple(spot['at'])} in robot coordinates.")
        if row.sliced["warns"] and not way(row.items[0]).note:
            found.append(f"**{row.name}:** the slicer has a warning about its shape, mostly because something hangs over. Find out what, and say it in printing.py.")
    return found


HEAD = """# Printing every part

How each part goes onto the printer. `uv run printing.py` writes this page from the drawings, so change `printing.py` and not this file. `uv run printing.py --files` writes a STEP file for each part into `_out/print`, **turned the right way up already**, one folder for each filament, and one with our slicer settings. Slicers open STEP directly, and round holes stay round that way.

It is worked out for a bed of {bed} x {bed} mm, like that of a Bambu Lab P1S, a nozzle of {nozzle} mm and layers of {height} mm. Every part fits, brim included.

**The ways up are the ones the strength was calculated for.** Layers come apart more easily than they tear, so a frame part that lies another way can break in a fall. A test compares them.

**Time and grams are from a real slicer,** OrcaSlicer, set up for a Bambu Lab P1S. `uv run slicing.py` runs it over every part, and looks at each layer for walls that it leaves out and pieces that start in the air. Each plate takes another {heat_up} minutes to heat up. Several parts on one plate save that.

**Our settings are in [`slicer/`](slicer),** one file for solid parts, one for covers and one for each plastic. OrcaSlicer takes them with File, Import, Import Configs. Turn supports and the brim on where the table has them. It will ask to open the printer's door for ASA, because the bed is as warm as ASA softens: leave it closed, or the part warps.
"""
LEGEND = """**Walls:** parts marked solid get 5 loops and 100% infill, because their strength was calculated that way. Covers get 4 loops, 40% infill and 6 solid layers at the top and bottom.

**Closed screw holes:** where a screw's head sits in a pocket that faces the bed, the first layer over the pocket would have to be laid as rings in the air, and the head would get a rough seat. So the print files close these holes with a skin of one layer, 0.2 mm, and the lines go straight across. The table says how many a part has. Push each one open from the side of the head before you screw anything in. No hole for an insert, a bearing, a shaft or a wire is ever closed.

**First print the two small fit tests,** one in each hard plastic: [FIT_TEST.md](FIT_TEST.md). Together 9 g and half an hour. Then the turn and tilt link, because it is the only part that stands tilted and nobody has tried it yet. More on the order and on fitting the bearings is in the [frame's README](../body/frame/README.md#printing).
"""
MARK = "<!-- cm3 of every part, so that a test can tell when this page is out of date: "


def out_of_date() -> list[str]:
    """What has changed since the page was written: parts that are new, gone or have another volume. Quick, because it doesn't look at the layers."""
    text = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
    told = dict(line.rsplit(" ", 1) for line in text.partition(MARK)[2].partition(" -->")[0].split(", ") if line)
    now = {}
    for id, item in items().items():
        solid = special(item)
        mesh = shapes.build(item.part).bodies[0] if solid is None else shapes.mesh_of(id, solid)
        now[id] = solid_of(mesh.corners, mesh.sides).volume() / 1000
    changed = [f"{id}: {told[id]} cm3 on the page, {now[id]:.2f} now" for id in now.keys() & told.keys() if abs(now[id] - float(told[id])) > 0.004 * now[id] + 0.011]
    return changed + [f"{id} is missing" for id in now.keys() - told.keys()] + [f"{id} is gone" for id in told.keys() - now.keys()]


def write_files(found: dict[str, dict]):
    from build123d import export_step

    for old in OUT.glob("*/*.*"):
        old.unlink()
    (OUT / "Slicer settings").mkdir(parents=True, exist_ok=True)
    for file in (HERE / "slicer").glob("Bob *.json"):
        shutil.copy(file, OUT / "Slicer settings")
    for row in rows(found):
        same = plain(row.items[0].part.id) in ("washer", "soft_pad")  # one file is enough
        for item in row.items[:1] if same else row.items:
            folder = OUT / filament(item).replace(", ", " ")
            folder.mkdir(parents=True, exist_ok=True)
            name = plain(item.part.id) if same else item.part.id.removeprefix("new_")
            export_step(print_file(item), str(folder / f"{name}{f' x{row.many}' if same else ''}.step"))


def write_page(found: dict[str, dict]):
    PAGE.write_text(page(found), encoding="utf-8", newline="\n")
    print(f"{PAGE.name} is written.", *problems(rows(found)), sep="\n")


def main():
    parser = argparse.ArgumentParser(description="How every printed part goes onto the printer.")
    parser.add_argument("parts", nargs="*", help="ids. All of them if none is given, and then PRINTING.md is written too")
    parser.add_argument("--files", action="store_true", help="write a STEP file for each part, turned the right way up, into _out/print")
    parser.add_argument("--threads", type=int, default=4)
    a = parser.parse_args()
    lowly()
    by_item = {item.id: item.part.id for item in robot().items if item.part.kind == "printed"}
    if unknown := set(a.parts) - by_item.keys() - items().keys():
        sys.exit(f"{', '.join(sorted(unknown))}? That is no printed part")
    found = checked([by_item.get(name, name) for name in a.parts] or list(items()), a.threads)
    for id, one in found.items() if a.parts else ():
        print(f"{id}: {one['size']} mm, stands on {one['on_bed']} mm2, longest bridge {one['bridge']} mm at {one['bridge_at']}")
        for name, words in (("hangs", ""), ("unprintable", "too thin, "), ("thin", "under two lines, "), ("skins", "")):
            for line in one[name][:8]:
                print(f"   {words}{line}")
    if not a.parts:
        write_page(found)
    if a.files:
        write_files(found)
        print(f"The print files are in {OUT}")


if __name__ == "__main__":
    main()
