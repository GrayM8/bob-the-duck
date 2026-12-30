# /// script
# requires-python = ">=3.12"
# dependencies = ["pymupdf==1.26.7", "openpyxl==3.1.5", "matplotlib==3.10.8"]
# ///
"""Makes handout/ and handout.zip: all an engineer needs to review the board, and nothing more.

    uv run handout.py <kicad>            the folder KiCad 10 is installed in

Run it after every change of the board. It stops if KiCad finds a mistake in the copy it hands out.
"""

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

import matplotlib
import openpyxl
import pymupdf
from openpyxl.styles import Alignment, Font

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import design  # noqa: E402
import layout  # noqa: E402
from sexp import Text as T  # noqa: E402
from sexp import dumps, find, loads  # noqa: E402

NAME = "power-board"
OUT, WORK = HERE / "handout", HERE / "_out" / "handout"
KICAD = Path(sys.argv[1]) if len(sys.argv) > 1 else Path()
SHARE = KICAD / "share" / "kicad"
A4 = 842, 595
TIMES = 4.6  # how much larger the layers are drawn
GERBERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"


def cli(*words, bare=False):
    """KiCad's command line. bare: as on a computer that doesn't know where our KiCad keeps its libraries."""
    where = {} if bare else {"KICAD10_3DMODEL_DIR": str(SHARE / "3dmodels"), "KICAD10_FOOTPRINT_DIR": str(SHARE / "footprints"), "KICAD10_SYMBOL_DIR": str(SHARE / "symbols")}
    clean = {k: v for k, v in os.environ.items() if not k.startswith("KICAD")}
    done = subprocess.run([str(KICAD / "bin" / "kicad-cli.exe"), *map(str, words)], capture_output=True, text=True, env=clean | where | {"KICAD_CONFIG_HOME": str(WORK / "config")})
    assert done.returncode == 0, (words, done.stdout[-500:], done.stderr[-500:])
    return done.stdout


def save(pdf: pymupdf.Document, file: Path, title: str):
    pdf.set_metadata({"title": title, "producer": "", "creator": "", "author": ""})
    pdf.del_xml_metadata()
    pdf.save(file, garbage=4, deflate=True)


# ---------------------------------------------------------------- 1. the block picture and the page that explains it
def blocks(file: Path):
    ink, green, pale = "#22252b", "#1d5c3f", "#e8f1ea"
    fig, ax = plt.subplots(figsize=(10, 3.75))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 37.5))
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((14, 1), 67.5, 35.5, boxstyle="round,pad=0,rounding_size=1.5", fc=pale, ec=green, lw=1.4))
    ax.text(15.2, 34.9, "power board", fontsize=9.5, color=green, weight="bold", va="center")

    def box(x, y, w, text, inside=True, h=4.6):
        ax.add_patch(FancyBboxPatch((x, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.6", fc="white" if inside else "#f4efe2", ec=ink, lw=1, zorder=3))
        ax.text(x + w / 2, y, text, ha="center", va="center", fontsize=7.6, zorder=4, linespacing=1.15)

    def way(*points, color="#d3302b", wide=1.8, tip=True):
        ax.plot(*zip(*points), color=color, lw=wide, zorder=2, solid_joinstyle="round")
        if tip:
            ax.annotate("", points[-1], points[-2], arrowprops={"arrowstyle": "-|>", "color": color, "lw": wide}, zorder=2)

    signal = {"color": "#2f6fd0", "wide": 1.1}
    box(1, 26, 10, "3-cell battery\n9 to 12.6 V", False), box(1, 14.5, 10, "charging jack\n12.6 V, 2 A", False), box(1, 32.8, 10, "slide switch", False, 3.2), box(1, 5, 10, "computer, USB", False, 3.6)
    box(15.5, 26, 7.5, "F1\n10 A blade"), box(25, 26, 8.5, "Q1 blocks a\nreversed one"), box(35.5, 26, 8, "R2 + U6\nmeasure"), box(48, 31, 11, "U2 e-fuse, 5 A"), box(48, 21, 11, "U1 e-fuse\n12 A for 0.1 s"), box(62, 21, 7, "660 uF\nD4 clamps"), box(71.5, 21, 8, "F4 to F8\n4 A slow each")
    box(20, 14.5, 12, "U3 guard, 60 V\n2.2 A"), box(84.5, 31, 14, "head: 5 V converter,\nup to 2.7 A", False), box(84.5, 21, 14, "14 servos on 5 sockets,\n9 A for 0.1 s at most", False), box(17, 5, 11, "U4 FT231X"), box(48, 12.6, 11, "Q2, U11: stop after\n0.7 s of silence"), box(48, 5, 11, "U5, U7, U8\na driver per chain"), box(33, 5, 10, "U9, U10\nlisten"), box(64, 5, 9, "R26 to R30\n330 ohm")
    way((11, 26), (15.5, 26)), way((23, 26), (25, 26)), way((33.5, 26), (35.5, 26)), way((43.5, 26), (45.5, 26), (45.5, 31), (48, 31)), way((45.5, 26), (45.5, 21), (48, 21)), way((59, 31), (84.5, 31)), way((59, 21), (62, 21)), way((69, 21), (71.5, 21)), way((79.5, 21), (84.5, 21))
    way((11, 14.5), (20, 14.5)), way((32, 14.5), (44.5, 14.5), (44.5, 26), tip=False)
    way((11, 33.2), (53.5, 33.2), color="#2f6fd0", wide=1.1, tip=False), way((11, 5), (17, 5), **signal), way((22.5, 7.3), (22.5, 9.9), (46, 9.9), (46, 12.6), (48, 12.6), **signal), way((53.5, 14.9), (53.5, 18.7), **signal)
    way((22.5, 2.7), (22.5, 1.7), (53.5, 1.7), (53.5, 2.7), **signal), way((59, 5), (64, 5), **signal), way((73, 5), (91.5, 5), (91.5, 18.7), **signal), way((48, 5), (43, 5), **signal), way((33, 5), (28, 5), **signal)
    ax.text(82.4, 9.3, "one data wire\nfor each chain,\n1 Mbit/s, 3.3 V", fontsize=7.4, color="#2f6fd0", va="center")
    fig.savefig(file, dpi=170, metadata={"Creator": None, "Producer": None, "CreationDate": None} if file.suffix == ".pdf" else {"Software": None})
    plt.close(fig)


PAGE = """
<h1>Bob the Duck: power board, please review</h1>
<p>Bob is a small two-legged walking robot, a hobby project. This board shares out his battery's power, protects against faults, talks to his 14 servos and lets the computer cut their power. <b>Nothing has been built or ordered yet.</b></p>
<h2>Numbers</h2>
<table>
<tr><td><b>Battery</b></td><td>3 lithium cells with their own protection, 9 to 12.6 V, 10 A, about 0.2 ohm in all</td><td><b>Servos</b></td><td>14 Feetech STS3215, 12 V. Mean 2.1 A walking fast, 5 A for 1 s, 9.1 A for 0.1 s (simulated)</td></tr>
<tr><td><b>Head</b></td><td>12 V to a 5 V, 5.5 A converter, so 2.7 A at most</td><td><b>Cut-offs</b></td><td>10 A blade fuse; servos 12 A (10.7 to 13.2) for 0.1 s or 25 A at once; head 5 A; 4 A slow for each socket</td></tr>
<tr><td><b>Charging</b></td><td>through the same battery wires, 2.2 A at most, from 6.6 to about 14.5 V; a wrong charger is blocked to 60 V</td><td><b>Start</b></td><td>servo supply rises in 0.13 s (C10). Board 680 uF, <b>servos' own capacitors unknown</b>. Air inside up to 45 &#176;C</td></tr>
<tr><td><b>Board</b></td><td>50 x 40 x 1.6 mm, 4 layers: parts and power, ground, power, parts. 1 oz outside, 0.5 oz inside</td><td><b>Smallest</b></td><td>wire 0.16, gap 0.15, hole 0.25, ring 0.10 mm. {parts} parts of {kinds} kinds, on both sides, bodies 0.25 mm apart or more (KiCad's check for overlapping outlines is off: 46)</td></tr>
</table>
PICTURE
<h2>Questions, worst doubt first</h2>
<ol>
<li><b>Can U1 (TPS25982) start 14 servos?</b> It charges their capacitors through its slope control while each already draws some 30 mA, a guess like the capacitor. By TI's figure 8-2 the worst chip manages 188 uF in each servo in 45 &#176;C air, and only 86 uF at 40 mA. Beyond that it shuts off and stays off. We measure one servo first. Is there a better way than picking C10?</li>
<li><b>When does the FT231X let go of the data wire?</b> Its data sheet only says TXDEN falls "at the same time as the stop bit". At its end, all is well. At its start, 4.7 k alone has to lift the wire within 0.5 us.</li>
<li><b>Does the power path hold?</b> Fuse, Q1, R2, U1 on 1 oz copper with this many holes, and the ground on layer 2.</li>
<li><b>Servos push energy back when they brake.</b> D5 leads it around U1 to the battery, D4 (SMDJ13A) catches it if the battery is gone. Enough?</li>
<li><b>The stop.</b> The servos have power only while DTR is set, RTS is clear and the computer sent something in the last 0.7 s. Do you see a state where they stay on by accident, or twitch at switch-on?</li>
<li><b>What didn't we ask?</b></li>
</ol>
<h2>Files</h2>
<table class="files">
<tr><td><b>schematic.pdf</b></td><td>the circuit on one large page</td><td><b>board.step, board.png</b></td><td>3D model and a picture of it</td></tr>
<tr><td><b>layout.pdf</b></td><td>all four copper layers, and both sides with part names</td><td><b>kicad/</b></td><td>the whole project for KiCad 10, with every symbol, pad pattern and 3D shape it needs</td></tr>
<tr><td><b>parts.xlsx</b></td><td>parts list with data sheets and second sources</td><td><b>fabrication.zip</b></td><td>gerbers, drill files and part places</td></tr>
</table>
<p class="end">Calculations, simulations and an earlier review exist: ask if you want them. Symbols, pad patterns and shapes from KiCad's libraries are under CC-BY-SA 4.0.</p>
"""
STYLE = """
* {font-family: sans-serif; font-size: 9.7px; line-height: 1.22; color: #22252b}
h1 {font-size: 17px; margin: 0 0 4px 0} h2 {font-size: 12.5px; margin: 8px 0 3px 0; color: #1d5c3f}
p {margin: 3px 0} li {margin: 3px 0} b {color: #000}
td {padding: 2px 6px 2px 0; vertical-align: top}
.end {margin-top: 5px; color: #666c77}
"""


def readme():
    picture = WORK / "blocks.pdf"
    blocks(picture), blocks(HERE / "blocks.png")
    counts = Counter(p.buy for p in design.parts().values() if p.buy)
    html = PAGE.format(parts=sum(counts.values()), kinds=len(counts))
    pdf = pymupdf.open()
    page = pdf.new_page(width=595, height=842)
    top = 28
    for piece in html.split("PICTURE"):
        frame = pymupdf.Rect(38, top, 557, 822)
        left, scale = page.insert_htmlbox(frame, piece, css=STYLE)
        assert left >= 0 and scale == 1, ("the text doesn't fit on one page", left, scale)
        if top == 28:
            top = 822 - left + 4
            page.show_pdf_page(pymupdf.Rect(38, top, 557, top + 195), pymupdf.open(picture), 0)
            top += 197
    assert len(pdf) == 1
    save(pdf, OUT / "README.pdf", "Bob the Duck: power board, please review")
    return left


# ---------------------------------------------------------------- 2. and 3. drawings
def schematic():
    cli("sch", "export", "pdf", "--exclude-pdf-property-popups", "--no-background-color", "-o", WORK / "schematic.pdf", HERE / f"{NAME}.kicad_sch")
    save(pymupdf.open(WORK / "schematic.pdf"), OUT / "schematic.pdf", "Power board: schematic")


SHEETS = [
    ("Top side with part names, seen from above. The robot's front is up", "F.Fab,Edge.Cuts", False),
    ("Bottom side with part names, seen from below. The robot's front is up", "B.Fab,Edge.Cuts", True),
    ("Copper 1, top, seen from above: parts and power", "F.Cu,Edge.Cuts", False),
    ("Copper 2, inside, seen from above: ground", "In1.Cu,Edge.Cuts", False),
    ("Copper 3, inside, seen from above: power and a few signals", "In2.Cu,Edge.Cuts", False),
    ("Copper 4, bottom, seen from above, through the board", "B.Cu,Edge.Cuts", False),
]


def layers():
    out, (w, h), big = pymupdf.open(), layout.SIZE, 72 / 25.4 * TIMES
    for i, (title, names, mirror) in enumerate(SHEETS):
        file = WORK / f"layer{i}.pdf"
        cli("pcb", "export", "pdf", "--mode-single", "--no-property-popups", "--sketch-pads-on-fab-layers", "--drill-shape-opt", "2", "--scale", "1", "--layers", names, *(["--mirror"] if mirror else []), *(["--black-and-white"] if "Fab" in names else []), "-o", file, HERE / f"{NAME}.kicad_pcb")
        source = pymupdf.open(file)
        x, y = (source[0].rect.width * 25.4 / 72 - 100 - w if mirror else 100), 80  # where make_board.py puts the board on the sheet
        box = pymupdf.Rect(x, y, x + w, y + h) * (72 / 25.4)
        page = out.new_page(width=A4[0], height=A4[1])
        page.show_pdf_page(pymupdf.Rect((A4[0] - w * big) / 2, 40, (A4[0] + w * big) / 2, 40 + h * big * (h * 72 / 25.4 + 14) / (h * 72 / 25.4 + 4)), source, 0, clip=box + (-2, -2, 2, 12))
        page.insert_text((36, 26), f"{title}. {w:.0f} x {h:.0f} mm, drawn {TIMES} times as large", fontsize=11)
    save(out, OUT / "layout.pdf", "Power board: layout")


# ---------------------------------------------------------------- 4. parts list
def parts_list():
    parts = design.parts()
    book = openpyxl.Workbook()
    book.properties.creator = book.properties.lastModifiedBy = ""
    sheet = book.active
    sheet.title = "Parts"
    sheet.append(["Reference", "Count", "Value", "Maker", "Part number", "Package", "What it is", "What it is for (first one)", "Second source", "Data sheet", "USD each"])
    for key in sorted({p.buy for p in parts.values() if p.buy}, key=lambda k: [r for r, p in parts.items() if p.buy == k][0]):
        bought, mine = design.PARTS[key], [p for p in parts.values() if p.buy == key]
        link = bought.sheet or f"https://www.digikey.com/en/products/result?keywords={bought.number.split('(')[0]}"
        sheet.append([" ".join(p.ref for p in mine), len(mine), mine[0].value, bought.maker, bought.number, mine[0].footprint.split(":")[1], bought.what, mine[0].why, bought.also, link, bought.price])
        cell = sheet.cell(sheet.max_row, 10)
        cell.hyperlink, cell.font = link, Font(color="1155CC", underline="single")
    last = sheet.max_row
    sheet.append(["All", f"=SUM(B2:B{last})", None, None, None, None, None, None, None, None, f"=SUMPRODUCT(B2:B{last},K2:K{last})"])
    for column, wide in zip("ABCDEFGHIJK", (24, 7, 14, 17, 24, 30, 44, 60, 38, 40, 9)):
        sheet.column_dimensions[column].width = wide
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if cell.row in (1, last + 1):
                cell.font = Font(bold=True)
    sheet.freeze_panes = "B2"
    sheet.page_setup.orientation, sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = "landscape", 1, 0
    sheet.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
    book.save(OUT / "parts.xlsx")


# ---------------------------------------------------------------- 5. to 7. KiCad's own files
def project():
    """The project with a copy of all it borrows from KiCad's libraries."""
    to = OUT / "kicad"
    (to / "3d").mkdir(parents=True)
    board = (HERE / f"{NAME}.kicad_pcb").read_text(encoding="utf8")

    def local(text):
        for file in re.findall(r"\$\{KICAD10_3DMODEL_DIR\}/([^\"]+)", text):
            shutil.copy(SHARE / "3dmodels" / file, to / "3d")
        for file in re.findall(r"\$\{KIPRJMOD\}/([^\"]*3dshapes/[^\"]+)", text):
            shutil.copy(HERE / file, to / "3d")
        return re.sub(r"\$\{(KICAD10_3DMODEL_DIR|KIPRJMOD)\}/(\.\./)?([^\"/]+/)+", "${KIPRJMOD}/3d/", text)

    (to / f"{NAME}.kicad_pcb").write_text(local(board), encoding="utf8", newline="\n")
    shutil.copy(HERE / f"{NAME}.kicad_sch", to), shutil.copy(HERE / f"{NAME}.kicad_pro", to)

    patterns, symbols = {p.footprint for p in design.parts().values()}, {}
    drawing = loads((HERE / f"{NAME}.kicad_sch").read_text(encoding="utf8"))
    for sym in find(find(drawing, "lib_symbols")[0], "symbol"):
        lib, name = sym[1].split(":")
        symbols.setdefault(lib, []).append(["symbol", T(name), *sym[2:]])
    for lib, found in symbols.items():
        text = ["kicad_symbol_lib", ["version", 20241209], ["generator", T("handout")], ["generator_version", T("10.0")], *found]
        (to / "symbols").mkdir(exist_ok=True)
        (to / "symbols" / f"{lib}.kicad_sym").write_text(dumps(text) + "\n", encoding="utf8", newline="\n")
    for pattern in patterns:
        lib, name = pattern.split(":")
        folder = HERE / f"{lib}.pretty" if lib == NAME else SHARE / "footprints" / f"{lib}.pretty"
        (to / "footprints" / f"{lib}.pretty").mkdir(parents=True, exist_ok=True)
        text = (folder / f"{name}.kicad_mod").read_text(encoding="utf8")
        text = re.sub(r"\$\{KICAD10_3DMODEL_DIR\}/[^\"]*/([^\"/]+)", lambda m: "${KIPRJMOD}/3d/" + m[1], text)
        (to / "footprints" / f"{lib}.pretty" / f"{name}.kicad_mod").write_text(text, encoding="utf8", newline="\n")
    for kind, libs, ending in (("sym", symbols, "symbols/{}.kicad_sym"), ("fp", {p.split(":")[0] for p in patterns}, "footprints/{}.pretty")):
        table = [f"{kind}_lib_table", ["version", 7], *[["lib", ["name", T(lib)], ["type", T("KiCad")], ["uri", T("${KIPRJMOD}/" + ending.format(lib))], ["options", T("")], ["descr", T("")]] for lib in sorted(libs)]]
        (to / f"{kind}-lib-table").write_text(dumps(table) + "\n", encoding="utf8", newline="\n")


def check_project():
    """Opens a copy in an empty folder, without KiCad's own libraries: no mistakes, nothing missing."""
    copy = WORK / "elsewhere" / "kicad"
    shutil.copytree(OUT / "kicad", copy)
    for what, file in ((("sch", "erc"), "kicad_sch"), (("pcb", "drc", "--schematic-parity"), "kicad_pcb")):
        report = copy / f"{what[1]}.json"
        cli(*what, "--severity-all", "--format", "json", "-o", report, copy / f"{NAME}.{file}", bare=True)
        data = json.loads(report.read_text(encoding="utf8"))
        found = [v["type"] for v in [*data.get("violations", []), *data.get("unconnected_items", []), *data.get("schematic_parity", []), *[v for s in data.get("sheets", []) for v in s["violations"]]]]
        assert not found, (what, Counter(found))
    cli("pcb", "export", "step", "--force", "--no-optimize-step", "-o", WORK / "elsewhere.step", copy / f"{NAME}.kicad_pcb", bare=True)
    names = [set(re.findall(r"PRODUCT\('([^']+)'", f.read_text(encoding="utf8", errors="replace"))) - {f"{f.stem} 1"} for f in (WORK / "elsewhere.step", OUT / "board.step")]
    assert names[0] == names[1], ("3D shapes missing", names[0] ^ names[1])
    return len(names[0])


def shape():
    board = HERE / f"{NAME}.kicad_pcb"
    cli("pcb", "export", "step", "--force", "--subst-models", "-o", OUT / "board.step", board)
    cli("pcb", "render", "--rotate", "-45,0,30", "--perspective", "--zoom", "0.86", "--width", "1600", "--height", "1200", "--background", "opaque", "--quality", "high", "-o", OUT / "board.png", board)


def fabrication():
    folder = WORK / "fabrication"
    folder.mkdir()
    board = HERE / f"{NAME}.kicad_pcb"
    cli("pcb", "export", "gerbers", "--layers", GERBERS, "-o", f"{folder}/", board)
    cli("pcb", "export", "drill", "--excellon-separate-th", "-o", f"{folder}/", board)
    cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--exclude-dnp", "-o", folder / "places.csv", board)
    kept = [row for row in csv.DictReader((folder / "places.csv").open(encoding="utf8")) if (p := design.parts().get(row["Ref"])) and p.buy]
    with (folder / "places.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation", "Part number"])
        writer.writerows([r["Ref"], r["PosX"], r["PosY"], r["Side"], r["Rot"], design.PARTS[design.parts()[r["Ref"]].buy].number] for r in kept)
    pack(folder, OUT / "fabrication.zip")
    return len(kept)


def pack(folder: Path, file: Path, under=""):
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for f in sorted(p for p in folder.rglob("*") if p.is_file()):
            out.writestr(zipfile.ZipInfo(under + f.relative_to(folder).as_posix(), (2026, 1, 1, 0, 0, 0)), f.read_bytes(), zipfile.ZIP_DEFLATED, 9)


def no_names():
    """Nothing about whoever made it: no user name, no folder of this computer, no mail address."""
    home = Path.home().name.lower().encode()
    for f in [p for p in OUT.rglob("*") if p.is_file()]:
        if f.suffix == ".png":
            assert b"tEXt" not in f.read_bytes() and b"eXIf" not in f.read_bytes(), f.name
            continue
        if f.suffix == ".pdf":
            pdf = pymupdf.open(f)
            inside = [str((pdf.metadata, pdf.get_xml_metadata(), [p.get_text() for p in pdf])).encode()]
        else:
            inside = [f.read_bytes()] if f.suffix not in (".zip", ".xlsx") else [zipfile.ZipFile(f).read(n) for n in zipfile.ZipFile(f).namelist()]
        for data in inside:
            text = data.lower()
            more = rb"[\w.]+@[\w-]+\.(com|edu|org)|(?<![a-z])[a-z]:[\\/]|" if f.parent.name != "3d" else b""  # KiCad's shapes name their authors and their folders, and that credit stays
            found = re.search(more + rb"users[\\/]|\b" + home + rb"\b", text)
            assert not found, (f.name, "holds something private", found)


def main():
    for folder in (OUT, WORK):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    room = readme()
    print("page done,", round(room), "points left")
    schematic(), layers(), parts_list()
    print("drawings and parts list done")
    shape(), project()
    print("project copy fine,", check_project(), "shapes in the 3D model")
    print(fabrication(), "parts placed")
    no_names()
    pack(OUT, HERE / "handout.zip", "power-board/")
    print(*(f"{f.relative_to(HERE).as_posix()} {f.stat().st_size // 1000} kB" for f in [*sorted(OUT.iterdir()), HERE / "handout.zip"] if f.is_file()), sep="\n")


if __name__ == "__main__":
    main()
