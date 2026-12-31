"""Slices every printed part with a real slicer, OrcaSlicer, and looks at what the printer would lay down.

    uv run slicing.py --get                 gets the slicer from its official release, 200 MB, into a folder of its own
    uv run slicing.py                       slices every part and writes slicer/sliced.json and PRINTING.md. Five to ten minutes
    uv run slicing.py head_hood nod_cheek   only these, and says where something is missing or hangs in the air. They go into both files too

Our settings are in slicer/: one file for solid parts, one for covers and one for each plastic. They only hold what differs from
the slicer's own profiles for a Bambu Lab P1S. The slicer's window can import them too, with File, Import, Import Configs.
"""

import argparse
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import printing
from core import Item
from layers import HEIGHT, ROUND, Flat, Layers, groups, middle, opened
from parts.plastics import ASA, CLEAR, NYLON, SLICED, SOFT_TPU, TPU, sliced

HERE = Path(__file__).parent
SETTINGS = HERE / "slicer"
OUT = HERE / "_out" / "sliced"

VERSION = "2.5.5"
ZIP = f"https://github.com/OrcaSlicer/OrcaSlicer/releases/download/v{VERSION}/OrcaSlicer_Windows_V{VERSION}_x64_portable.zip"
SHA256 = "19c4abb7d29fc779bdd40c5cd3c2e2ec4b9f02dec4ca3f14325f6677e58a4a3e"  # as its release page gives it
PROFILES = f"https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer/v{VERSION}/resources/profiles/BBL/"  # the program only has them packed, and its command line can't look them up
IN_FOLDERS = {"Fiberon": "Polymaker"}  # some makers' filaments are in a folder of their own
FOLDER = Path(os.environ.get("BOB_SLICER", Path.home() / ".cache" / f"orcaslicer-{VERSION}"))

PRINTER = "Bambu Lab P1S 0.4 nozzle"
FILAMENT = {ASA: "Bob ASA", NYLON: "Bob carbon nylon", SOFT_TPU: "Bob TPU 85A", TPU: "Bob TPU 95A", CLEAR: "Bob clear PETG"}
MIDDLE = 128  # mm, of the bed
OURS = ("Outer wall", "Inner wall", "Overhang wall", "Gap infill", "Sparse infill", "Internal solid infill", "Top surface", "Bottom surface", "Bridge", "Internal Bridge")
WALLS = ("Outer wall", "Inner wall", "Overhang wall")


# ---------------------------------------------------------------- the program and its profiles


def get():
    if (FOLDER / "app").exists():
        sys.exit(f"{FOLDER} is there already")
    FOLDER.mkdir(parents=True, exist_ok=True)
    pack = FOLDER / ZIP.rpartition("/")[2]
    print(f"Getting {ZIP}")
    urllib.request.urlretrieve(ZIP, pack)
    if hashlib.sha256(pack.read_bytes()).hexdigest() != SHA256:
        pack.unlink()
        sys.exit("That isn't the file its makers published: the checksum is another one. I threw it away")
    with zipfile.ZipFile(pack) as inside:
        inside.extractall(FOLDER / "app")
    print(f"OrcaSlicer {VERSION} is in {FOLDER}. Nothing was installed: delete the folder and it is gone")


def profile(name: str) -> dict:
    """One of the slicer's own profiles, with everything it takes over from others."""
    file = FOLDER / "profiles" / f"{name}.json"
    if not file.exists():
        kind = "machine" if name.startswith(("Bambu Lab P", "fdm_machine", "fdm_bbl")) else "process" if name.startswith(("0.", "fdm_process")) else "filament"
        file.parent.mkdir(parents=True, exist_ok=True)
        maker = name.partition(" ")[0]
        for folder in (f"{kind}/", f"{kind}/{IN_FOLDERS.get(maker, maker)}/"):
            try:
                with urllib.request.urlopen(PROFILES + folder + urllib.parse.quote(f"{name}.json")) as page:
                    file.write_bytes(page.read())
                break
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
        else:
            sys.exit(f"OrcaSlicer {VERSION} has no profile called {name}")
    return whole(json.loads(file.read_text(encoding="utf-8")))


def whole(own: dict) -> dict:
    found = profile(own["inherits"]) if own.get("inherits") else {}
    for more in own.get("include", ()):
        found |= {key: value for key, value in profile(more).items() if key not in ("type", "name", "from", "instantiation")}
    return found | {key: value for key, value in own.items() if key not in ("inherits", "include")} | {"from": "User"}


def ours(name: str) -> dict:
    return json.loads((SETTINGS / f"{name}.json").read_text(encoding="utf-8"))


def process(item: Item) -> str:
    return "Bob cover" if printing.settings(item)[1] < 1 else "Bob solid"


# ---------------------------------------------------------------- one part


def write_stl(part: Layers, file: Path):
    mesh = part.solid.to_mesh()
    points = np.asarray(mesh.vert_properties, np.float64)[:, :3] + [MIDDLE - part.size[0] / 2, MIDDLE - part.size[1] / 2, 0]
    rows = np.zeros(len(mesh.tri_verts), dtype=[("out", "<f4", 3), ("corners", "<f4", (3, 3)), ("more", "<u2")])
    rows["corners"] = points[np.asarray(mesh.tri_verts)]
    file.write_bytes(b" " * 80 + struct.pack("<I", len(rows)) + rows.tobytes())


def prepare(item: Item, part: Layers) -> tuple[Path, str]:
    """Writes the part and its settings, each part into a folder of its own. And a mark that changes when any of them does."""
    folder = OUT / item.part.id
    folder.mkdir(parents=True, exist_ok=True)
    way = printing.way(item)
    own = ours(process(item)) | {"enable_support": str(int(bool(way.support))), "brim_type": "outer_only" if way.brim else "no_brim"}
    own |= {"enable_arc_fitting": "0"}  # straight lines are easier to check
    for name, what in (("printer", profile(PRINTER)), ("process", whole(own)), ("filament", whole(ours(FILAMENT[item.part.material])))):
        (folder / f"{name}.json").write_text(json.dumps(what, indent=1), encoding="utf-8")
    write_stl(part, folder / "part.stl")
    mark = hashlib.md5(Path(__file__).read_bytes())
    for name in ("printer.json", "process.json", "filament.json", "part.stl"):
        mark.update((folder / name).read_bytes())
    return folder, mark.hexdigest()


def run(folder: Path) -> tuple[Path, bool]:
    """Slices it. Gives the project the slicer wrote, with the G-code in it, and if the slicer had a warning about the shape."""
    (FOLDER / "data").mkdir(exist_ok=True)  # or it would write into the user's own settings
    command = [FOLDER / "app" / "orca-slicer.exe", "--datadir", FOLDER / "data", "--load-settings", "printer.json;process.json", "--load-filaments", "filament.json", "--slice", "0", "--export-3mf", "part.3mf", "--outputdir", folder]
    project = folder / "part.3mf"
    for strict in (["--strict"], []):  # strict ends with an error if there is a warning, and that is all we get to know on Windows
        project.unlink(missing_ok=True)
        done = subprocess.run([str(x) for x in [*command, *strict, "part.stl"]], cwd=folder, capture_output=True, text=True, errors="replace")
        if not done.returncode and project.exists():
            return project, not strict
    raise RuntimeError(f"{folder.name}: the slicer gave up. {done.stdout} {done.stderr}")


NUMBER = re.compile(r"([XYZEF])(-?[\d.]+)")


def read(gcode: str) -> tuple[dict, dict]:
    """Every line it lays, by layer: rows of x0, y0, x1, y1, width, and the number of the stretch that it lays without a stop. And how many mm
    of filament each kind of line takes."""
    aside, back = (float(x) for x in re.search(r"^; extruder_offset = (\S+)x(\S+)$", gcode, re.M).groups())  # where the nozzle sits in the printer's head
    lines: dict[int, dict[str, list]] = {}
    used: dict[str, float] = {}
    x = y = 0.0
    layer, kind, wide, stretch = -1, "", 0.42, 0
    for line in gcode.splitlines():
        if line.startswith("G1 "):
            words = dict(NUMBER.findall(line.partition(";")[0]))
            nx, ny, e = float(words.get("X", x)), float(words.get("Y", y)), float(words.get("E", 0))
            if e > 0 and layer >= 0 and (nx != x or ny != y):
                lines[layer].setdefault(kind, []).append((x + aside, y + back, nx + aside, ny + back, wide, stretch))
                used[kind] = used.get(kind, 0) + e
            elif nx != x or ny != y:
                stretch += 1
            x, y = nx, ny
        elif line.startswith("; FEATURE: "):
            kind = line[11:].strip()
        elif line.startswith("; LINE_WIDTH: "):
            wide = float(line[14:])
        elif line.startswith("; Z_HEIGHT: "):
            layer = round(float(line[12:]) / HEIGHT) - 1
            lines.setdefault(layer, {})
    return lines, used


def drawn(rows: list, more: float = 0.0) -> Flat:
    """What these lines cover, each of them widened by `more` on both sides."""
    if not rows:
        return Flat()
    rows = np.array(rows)
    start, end, half = rows[:, :2], rows[:, 2:4], rows[:, 4:5] / 2 + more
    along = end - start
    along = along / np.linalg.norm(along, axis=1, keepdims=True)
    across = np.c_[-along[:, 1], along[:, 0]]
    turns = [math.pi * k / 4 for k in range(5)]
    tip = [end + half * (math.sin(a) * along - math.cos(a) * across) for a in turns]
    tail = [start - half * (math.sin(a) * along - math.cos(a) * across) for a in turns]
    from manifold3d import FillRule

    return Flat(list(np.stack(tip + tail, 1)), FillRule.NonZero)


def compare(part: Layers, lines: dict) -> tuple[list, list]:
    """Walls the slicer leaves out, and pieces that start in the air. Not the last tenths of a sharp edge, nor a dot under 1 mm2."""
    walls = {i: [row for kind, some in mine.items() if kind in OURS for row in some] for i, mine in lines.items()}
    beside = [np.subtract(drawn(walls[i]).bounds(), cut.bounds()) for i, cut in enumerate(part.cuts) if i and walls.get(i)]
    shift = tuple(np.median(beside, axis=0).reshape(2, 2).mean(0))  # it lays the part down where it likes, a little beside the middle
    empty, air, before = [], [], []
    for i, cut in enumerate(part.cuts):
        mine, rows = lines.get(i, {}), walls.get(i, [])
        cut = cut.translate(shift)
        edge = cut - cut.offset(-0.8, ROUND, 2, 24)  # further inside may be infill
        if i:
            left = opened(edge - drawn(rows, 0.06), 0.25)
            empty += [(i, piece) for piece in left.decompose() if piece.area() > 0.3]
        everything = drawn([row for some in mine.values() for row in some])
        if i:
            below = before[-1] + (before[-2] if len(before) > 1 else Flat())  # supports keep a layer's distance
            air += [(i, piece) for piece in drawn(rows).decompose() if (piece ^ below).area() < 0.02 * piece.area()]
        before = [*before[-1:], everything]
    found = []
    for pieces in (empty, air):
        told = []
        for group in groups(pieces):
            layers = sorted(pieces[k][0] for k in group)
            big = max(group, key=lambda k: pieces[k][1].area())
            spot = middle(pieces[big][1]) - shift
            at = part.on_robot([[*spot, (pieces[big][0] + 0.5) * HEIGHT]])[0]
            if pieces is empty and layers[-1] - layers[0] < 1 or pieces is air and pieces[big][1].area() < 1:
                continue  # a face just between two layers, or the tip of something that hangs down and is held one layer later
            told.append({"at": at.round(1).tolist(), "from": round(layers[0] * HEIGHT, 1), "to": round((layers[-1] + 1) * HEIGHT, 1), "area": round(pieces[big][1].area(), 2)})
        found.append(sorted(told, key=lambda one: -one["area"] * (one["to"] - one["from"])))
    return found[0], found[1]


def hanging(part: Layers, lines: dict) -> list:
    """Rings round a hole of a screw's size that it lays into the air: over a pocket that is open to the bed the first layer has nothing to lie on,
    and as a ring it drops. Then the screw's head gets a rough seat. printing.py closes such a hole with a skin, so that the lines go straight across."""
    walls = {i: [row for kind, some in mine.items() if kind in OURS for row in some] for i, mine in lines.items()}
    beside = [np.subtract(drawn(walls[i]).bounds(), cut.bounds()) for i, cut in enumerate(part.cuts) if i and walls.get(i)]
    shift, found = tuple(np.median(beside, axis=0).reshape(2, 2).mean(0)), []
    for i, cut in enumerate(part.cuts[1:], 1):
        if not walls.get(i) or (cut - part.cuts[i - 1].offset(HEIGHT, ROUND, 2, 24)).area() < 1:
            continue
        below = drawn([row for k in (i - 1, i - 2) for some in lines.get(k, {}).values() for row in some])  # supports keep a layer's distance
        stretches: dict[int, list] = {}
        for kind in WALLS:
            for row in lines[i].get(kind, []):
                stretches.setdefault(row[5], []).append(row)
        for one in stretches.values():
            long = sum(math.hypot(x1 - x0, y1 - y0) for x0, y0, x1, y1, *_ in one)
            if 6 < long < 20 and math.hypot(one[0][0] - one[-1][2], one[0][1] - one[-1][3]) < 1 and ((laid := drawn(one)) ^ below).area() < 0.1 * laid.area():
                found.append({"at": part.on_robot([[*(middle(laid) - shift), (i + 0.5) * HEIGHT]])[0].round(1).tolist(), "long": round(long, 1)})
    return found


def look(item: Item) -> dict:
    part = printing.lying(item)
    folder, mark = prepare(item, part)
    if (folder / "found.json").exists() and (saved := json.loads((folder / "found.json").read_text(encoding="utf-8")))["mark"] == mark:
        return saved["found"]
    project, warns = run(folder)
    with zipfile.ZipFile(project) as project:
        about = project.read("Metadata/slice_info.config").decode()
        gcode = project.read("Metadata/plate_1.gcode").decode()
    lines, used = read(gcode)
    clock = [int(x or 0) for x in re.search(r"; model printing time: (?:(\d+)d )?(?:(\d+)h )?(?:(\d+)m )?(\d+)s", gcode).groups()]
    density = float(ours(FILAMENT[item.part.material])["filament_density"][0])
    grams = {kind: e * math.pi / 4 * 1.75**2 * density / 1000 for kind, e in used.items()}
    empty, air = compare(part, lines)
    found = {
        "volume": round(part.solid.volume() / 1000, 2),
        "minutes": round(clock[0] * 1440 + clock[1] * 60 + clock[2] + clock[3] / 60, 1),
        "grams": round(sum(g for kind, g in grams.items() if kind in OURS), 2),
        "support": round(sum(g for kind, g in grams.items() if kind.startswith("Support")), 2),
        "brim": round(grams.get("Brim", 0) + grams.get("Skirt", 0), 2),
        "warnings": re.findall(r'<warning msg="([^"]+)"', about),
        "warns": warns,
        "missing": empty,
        "in_air": air,
        "rings": hanging(part, lines),
    }
    (folder / "found.json").write_text(json.dumps({"mark": mark, "found": found}), encoding="utf-8")
    return found


def look_at(id: str) -> tuple[str, dict]:
    printing.lowly()
    return id, look(printing.items()[id])


def main():
    parser = argparse.ArgumentParser(description="Slices every printed part with OrcaSlicer.")
    parser.add_argument("parts", nargs="*", help="ids. All of them if none is given")
    parser.add_argument("--get", action="store_true", help="get the slicer first")
    parser.add_argument("--threads", type=int, default=4)
    a = parser.parse_args()
    if a.get:
        get()
    if not (FOLDER / "app" / "orca-slicer.exe").exists():
        sys.exit(f"The slicer isn't in {FOLDER}. Get it with --get, or say with BOB_SLICER where it is")
    printing.lowly()
    for name in (PRINTER, *(ours(f.stem)["inherits"] for f in SETTINGS.glob("Bob *.json"))):
        profile(name)
    ids = a.parts or list(printing.items())
    for id in ids:
        printing.shapes.build(printing.items()[id].part)  # one after the other: they share the cache
    if len(ids) == 1:
        found = {ids[0]: look(printing.items()[ids[0]])}
    else:
        with ProcessPoolExecutor(min(a.threads, len(ids))) as pool:
            found = dict(pool.map(look_at, ids))
    for id, one in found.items():
        print(f"{id}: {one['minutes']:.0f} min, {one['grams']} g, supports {one['support']} g, brim {one['brim']} g", *one["warnings"], *["the slicer has a warning about its shape"] * one["warns"], sep=", ")
        for name, words in (("missing", "left out"), ("in_air", "starts in the air")):
            for spot in one[name][:6]:
                print(f"   {words}: {spot['area']} mm2 at {spot['at']}, {spot['from']} to {spot['to']} mm above the bed")
    if a.parts:
        found = sliced() | found
    lines = [f' "{id}": {json.dumps(one)}' for id, one in sorted(found.items()) if id in printing.items()]
    SLICED.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8", newline="\n")
    sliced.cache_clear()
    printing.write_page(printing.checked(list(printing.items()), a.threads))


if __name__ == "__main__":
    main()
