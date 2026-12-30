"""Builds power-board-v3.kicad_pcb from design.py, layout.py and copper.py. Run it with KiCad's own Python:

    <kicad>/bin/python.exe build_board.py            draws the parts and the copper areas, then writes _out/power-board-v3.dsn to be routed
    <kicad>/bin/python.exe build_board.py routed.ses takes the routed wires back in and fills the copper
    <kicad>/bin/python.exe build_board.py --shapes   only writes the finished board's copper into _out/copper.json, for drops.py and narrow_copper.py

The tools come from the shelved board next door.
"""

import itertools
import json
import sys
from math import cos, radians, sin
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import copper, design, layout  # noqa: E401, E402, ours first: the tools ask for files of the same names

sys.path.append(str(HERE.parent / "power-board"))
import make_board as tools  # noqa: E402

NAME = "power-board-v3"
SHELVED = "${KIPRJMOD}/../power-board/power-board.3dshapes"
OURS = "${KIPRJMOD}/power-board-v3.3dshapes"
tools.HERE, tools.OUT, tools.NAME, tools.OURS = HERE, HERE / "_out", NAME, SHELVED
tools.FUSE_SHAPE = f"{OURS}/MINI_fuse_7.5A.step"
tools.LAYERS = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
tools.SHAPES |= {name: f"{SHELVED}/{file}" for name, file in (
    ("Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal", "Molex_43045-0600.step"), ("Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal", "Molex_43045-0400.step"),
    ("Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical", "Molex_22-03-5035.step"))}
tools.SHAPES |= {"Pololu_2815": f"{OURS}/Pololu_2815.step", "Battery_wires": f"{OURS}/Battery_wires.step", "D_DO-35_SOD27_P3.81mm_Vertical_AnodeUp": f"{OURS}/D_DO-35_upright.step", "LED_D3.0mm": "${KICAD10_3DMODEL_DIR}/LED_THT.3dshapes/LED_D3.0mm_Green.step"}
tools.SHAPES["TO-220_lying"] = "${KICAD10_3DMODEL_DIR}/Package_TO_SOT_THT.3dshapes/TO-220-3_Horizontal_TabDown.step"
tools.via.__defaults__, tools.Free.__init__.__defaults__ = (0.8, 0.4), (0.32,)  # bigger holes than the shelved board's, and room for them
mm = pcbnew.FromMM
UNFUSED = tools.UNFUSED
RULES = tools.RULES | {  # mm. Wide enough for OSH Park (0.15) and for a soldering iron
    "min_clearance": 0.2, "min_track_width": 0.3, "min_via_diameter": 0.7, "min_via_annular_width": 0.15, "min_through_hole_diameter": 0.35, "min_copper_edge_clearance": 0.4}


def project():
    plain = {"schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)"}
    data = {
        "board": {"design_settings": {"rules": RULES, "rule_severities": tools.QUIET, "defaults": {"board_outline_line_width": 0.1, "silk_text_size_h": 1.0, "silk_text_size_v": 1.0, "silk_text_thickness": 0.15}, "track_widths": [0.0, 0.35, 1.2, 2.0], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.8, "drill": 0.4}]}},
        "meta": {"filename": f"{NAME}.kicad_pro", "version": 3},
        "net_settings": {"classes": [{"name": "Default", "clearance": RULES["min_clearance"], "track_width": 0.35, "via_diameter": 0.8, "via_drill": 0.4, "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.2, "diff_pair_width": 0.35, "wire_width": 6, "bus_width": 12, "line_style": 0, "priority": 2147483647, **plain},
                                     {"name": UNFUSED, "clearance": 0.6, "priority": 0, **plain}], "netclass_patterns": [{"netclass": UNFUSED, "pattern": "/VBAT"}], "meta": {"version": 5}},
        "schematic": {}, "sheets": [], "text_variables": {},
    }  # fmt: skip
    (HERE / f"{NAME}.kicad_pro").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")


def rules(board, routed):
    s = board.GetDesignSettings()
    s.SetCopperLayerCount(2)
    s.SetBoardThickness(mm(1.6))
    s.m_MinClearance, s.m_TrackMinWidth = mm(RULES["min_clearance"]), mm(RULES["min_track_width"])
    s.m_CopperEdgeClearance, s.m_HoleClearance, s.m_SolderMaskMinWidth = mm(RULES["min_copper_edge_clearance"]), mm(RULES["min_hole_clearance"]), 0
    default = s.m_NetSettings.GetDefaultNetclass()  # the router comes a few thousandths closer than it is told
    default.SetClearance(mm(0.2 if routed else 0.22)), default.SetTrackWidth(mm(0.35)), default.SetViaDiameter(mm(0.8)), default.SetViaDrill(mm(0.4))
    unfused = pcbnew.NETCLASS(UNFUSED)
    unfused.SetClearance(mm(0.6)), unfused.SetPriority(0)
    s.m_NetSettings.SetNetclass(UNFUSED, unfused), s.m_NetSettings.SetNetclassPatternAssignment("/VBAT", UNFUSED)


def outline(board):
    """The board's edge, with the two notches in front."""
    w, h = layout.SIZE
    corners = [(0, 0), *[p for a, b in layout.NOTCHES for p in ((a, 0), (a, layout.DEEP), (b, layout.DEEP), (b, 0))], (w, 0), (w, h), (0, h)]
    r = [2 if p[0] in (0, w) else 0.8 for p in corners]
    ends = []
    for i, (x, y) in enumerate(corners):  # each corner becomes an arc between two points on its edges
        near = []
        for ox, oy in (corners[i - 1], corners[(i + 1) % len(corners)]):
            far = abs(ox - x) + abs(oy - y)
            near.append((x + (ox - x) * r[i] / far, y + (oy - y) * r[i] / far))
        middle = near[0][0] + near[1][0] - x, near[0][1] + near[1][1] - y  # of the arc's circle
        ends.append((*near, (middle[0] + (x - middle[0]) * 0.5**0.5, middle[1] + (y - middle[1]) * 0.5**0.5)))
    for i, (start, end, top) in enumerate(ends):
        arc, line = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC), pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        arc.SetArcGeometry(tools.at(*start), tools.at(*top), tools.at(*end))
        line.SetStart(tools.at(*end)), line.SetEnd(tools.at(*ends[(i + 1) % len(ends)][0]))
        for shape in (arc, line):
            shape.SetLayer(pcbnew.Edge_Cuts), shape.SetWidth(mm(0.1))
            board.Add(shape)


class Free(tools.Free):
    """No ground holes in the notches either."""

    def via(self, x, y, r=0.25, plane=True):
        return not (y < layout.DEEP + 1 and any(a - 1 < x < b + 1 for a, b in layout.NOTCHES)) and super().via(x, y, r, plane)


tools.Free = Free


def under_screws(board):
    """No wires under the screws' heads, 6 mm at most. From below only plastic posts press, those may touch a varnished wire."""
    for x, y in layout.HOLES:
        ring = [(x + 3.1 * cos(radians(a)), y + 3.1 * sin(radians(a))) for a in range(0, 360, 15)]
        zone = tools.bare(board, "F", ring, "screw head")
        zone.SetDoNotAllowTracks(True), zone.SetDoNotAllowVias(True), zone.SetDoNotAllowZoneFills(False)


def names(board):
    """Prints every part's name beside it, or its word from copper.WORDS, where no pad, part or other print is in the way."""

    def sides(box, more=0.0):
        return box.GetLeft() / 1e6 - more, box.GetTop() / 1e6 - more, box.GetRight() / 1e6 + more, box.GetBottom() / 1e6 + more

    def meet(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    silk, w, h = pcbnew.F_SilkS, *layout.SIZE
    left, top = (v / 1e6 for v in tools.at(0, 0))
    feet = {f.GetReference(): f for f in board.GetFootprints() if f.GetReference()[0] != "H"}
    taken = [sides(p.GetBoundingBox(), 0.05) for f in board.GetFootprints() for p in f.Pads()]
    taken += [(left + a, top, left + b, top + layout.DEEP + 0.4) for a, b in layout.NOTCHES]
    lines = [i.GetEffectiveShape(silk) for f in board.GetFootprints() for i in f.GraphicalItems() if i.GetLayer() == silk]
    yards = {ref: f.GetCourtyard(pcbnew.F_CrtYd) for ref, f in feet.items()}
    boxes, unnamed = {ref: sides(yard.BBox()) for ref, yard in yards.items()}, []
    for ref in sorted(feet, key=lambda ref: (ref not in copper.FIRST, -len(copper.WORDS.get(ref, "")), ref)):
        text, own = copper.WORDS.get(ref, ref), boxes[ref]
        x0, y0, half_x, half_y = (own[0] + own[2]) / 2, (own[1] + own[3]) / 2, (own[2] - own[0]) / 2, (own[3] - own[1]) / 2
        tries = []
        for size, turn, dx, dy in itertools.product((1.0, 0.8), (0, 90), range(-44, 45), range(-44, 45)):
            dx, dy, long, tall = dx / 4, dy / 4, size * 0.93 * len(text) + 0.1, size * 1.25
            long, tall = (long, tall) if turn == 0 else (tall, long)
            far = max(abs(dx) - half_x, 0) + max(abs(dy) - half_y, 0) + 0.1 * (abs(dx) + abs(dy))
            if far > 4:
                continue
            x, y = x0 + dx, y0 + dy
            box = x - long / 2, y - tall / 2, x + long / 2, y + tall / 2
            hidden = meet(box, own)  # the part will cover it
            tries.append((far + (turn == 90) * 0.4 + (size < 1) * 1.5 + hidden * 4, x, y, size, turn, box))
        for _, x, y, size, turn, box in sorted(tries):
            if box[0] < left + 0.4 or box[1] < top + 0.4 or box[2] > left + w - 0.4 or box[3] > top + h - 0.4 or any(meet(box, o) for o in taken):
                continue
            shape = pcbnew.SHAPE_RECT(pcbnew.BOX2I(pcbnew.VECTOR2I(mm(box[0]), mm(box[1])), pcbnew.VECTOR2I(mm(box[2] - box[0]), mm(box[3] - box[1]))))
            if any(meet(box, boxes[o]) and yards[o].Collide(shape, 0) for o in yards if o != ref) or any(line.Collide(shape, mm(0.1)) for line in lines):
                continue
            taken.append(box)
            word = feet[ref].Reference() if text == ref else pcbnew.PCB_TEXT(board)
            word.SetText(text), word.SetLayer(silk), word.SetVisible(True)
            word.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))), word.SetTextThickness(mm(0.15)), word.SetTextAngleDegrees(turn)
            word.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
            if text != ref:
                board.Add(word)
            break
        else:
            unnamed.append(text)
    print("no room for the names", unnamed)


def main(routed=None):
    pins, ids = tools.netlist()
    tools.check_drawing(pins)
    project()
    board = pcbnew.CreateEmptyBoard()
    rules(board, routed)
    outline(board)
    nets = tools.place(board, pins, ids)
    named = {n.lstrip("/"): n for n in nets}
    for pad in (p for fp in board.GetFootprints() if fp.GetReference() in copper.STRONG for p in fp.Pads() if p.GetNumber() in copper.STRONG[fp.GetReference()]):
        pad.SetLocalThermalSpokeWidthOverride(mm(1.8))
    board.SynchronizeNetsAndNetClasses(True)
    for rank, (net, layer, points) in enumerate(copper.AREAS):
        tools.area(board, nets, named[net], layer, points, rank + 1)
    w, h = layout.SIZE
    for layer in "FB":
        tools.area(board, nets, named["GND"], layer, [(0.5, 0.5), (w - 0.5, 0.5), (w - 0.5, h - 0.5), (0.5, h - 0.5)], 0)
    under_screws(board)
    for layer, points in [] if routed else copper.NO_WIRES:  # only the router needs to know
        tools.bare(board, layer, points, "ground only").SetDoNotAllowTracks(True), board.Zones()[-1].SetDoNotAllowZoneFills(False)
    for net, x, y in copper.VIAS:
        tools.via(board, nets, named[net], x, y, 0.8, 0.4)
    for net, layer, width, points in copper.WIRES:
        tools.wire(board, nets, named[net], layer, width, points)
    tools.tidy_print(board)
    if routed:
        names(board)
    tools.write(board)
    board.BuildConnectivity()
    if routed:
        assert pcbnew.ImportSpecctraSES(board, routed)
        for ref, (x, y, _) in layout.TOP.items():
            board.FindFootprintByReference(ref).SetPosition(tools.at(x, y))
        tools.stitch(board, nets, 2.5)
        board.BuildConnectivity()
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        tools.tidy_ends(board)
    else:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        assert pcbnew.ExportSpecctraDSN(board, str(tools.OUT / f"{NAME}.dsn"))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(HERE / f"{NAME}.kicad_pcb"), board)
    tools.copper_shapes(board)
    print("saved", len(board.GetFootprints()), "parts,", len(board.GetTracks()), "wires and vias")


if __name__ == "__main__":
    if sys.argv[1:] == ["--shapes"]:
        tools.copper_shapes(pcbnew.LoadBoard(str(HERE / f"{NAME}.kicad_pcb")))
    else:
        main(*sys.argv[1:])
