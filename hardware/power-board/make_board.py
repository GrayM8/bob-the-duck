"""Builds power-board.kicad_pcb from design.py, layout.py and copper.py. Run it with KiCad's own Python:

    <kicad>/bin/python.exe make_board.py            draws the parts and the copper areas, then writes power-board.dsn to be routed
    <kicad>/bin/python.exe make_board.py routed.ses takes the routed wires back in and fills the copper
"""

import json
import subprocess
import sys
from math import cos, radians, sin
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import copper  # noqa: E402
import design  # noqa: E402
import layout  # noqa: E402
from sexp import find, loads  # noqa: E402

KICAD = Path(sys.executable).parent
SHARE = KICAD.parent / "share" / "kicad"
OUT = HERE / "_out"
NAME = "power-board"
X, Y = 100, 80  # where the board's corner sits on the sheet
mm = pcbnew.FromMM
MODELS = "${KICAD10_3DMODEL_DIR}"
OURS = "${KIPRJMOD}/power-board.3dshapes"
FUSE_SHAPE = None  # board v3 has another fuse
SHAPES = {  # 3D shapes where KiCad's pad pattern names a file that doesn't exist, or names none
    "Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal": f"{OURS}/Molex_43045-0600.step",
    "Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal": f"{OURS}/Molex_43045-0400.step",
    "Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical": f"{OURS}/Molex_22-03-5035.step",
    "PowerPAK_SO-8_Single": f"{OURS}/SO-8_flat.step",
    "Battery_lead": f"{OURS}/Battery_lead.step",
    "TI_RGE0024M": f"{MODELS}/Package_DFN_QFN.3dshapes/QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm.step",
    "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm": f"{MODELS}/Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm.step",
}
LAYERS = {"F": pcbnew.F_Cu, "G": pcbnew.In1_Cu, "P": pcbnew.In2_Cu, "B": pcbnew.B_Cu}


def at(x, y):
    return pcbnew.VECTOR2I(mm(X + x), mm(Y + y))


def netlist() -> tuple[dict, dict]:
    """The nets and the parts' ids, as KiCad reads them from the circuit drawing."""
    OUT.mkdir(exist_ok=True)
    file = OUT / "netlist.net"
    subprocess.run([KICAD / "kicad-cli.exe", "sch", "export", "netlist", "-o", file, HERE / f"{NAME}.kicad_sch"], check=True, capture_output=True)
    data = loads(file.read_text(encoding="utf8"))
    pins = {(find(node, "ref")[0][1], find(node, "pin")[0][1]): find(net, "name")[0][1] for net in find(find(data, "nets")[0], "net") for node in find(net, "node")}
    ids = {find(c, "ref")[0][1]: find(c, "tstamps")[0][1] for c in find(find(data, "components")[0], "comp")}
    return pins, ids


def check_drawing(pins: dict):
    """The circuit drawing must join exactly what design.py says."""
    for part in design.parts().values():
        for pin, net in part.pins.items():
            drawn = pins.get((part.ref, pin), "")
            assert drawn.lstrip("/") == net if net else (not drawn or drawn.startswith("unconnected")), (part.ref, pin, net, drawn)


HOLE = 0.254  # mm, the smallest hole all makers drill without extra cost
UNFUSED = "Unfused"  # the battery's copper before the fuse keeps 0.6 mm from everything: a solder ball there would short the battery
RULES = {  # mm. Two ounce copper outside needs 0.16 wide wires and gaps at the usual makers
    "min_clearance": 0.15, "min_track_width": 0.16, "min_via_diameter": 0.45, "min_via_annular_width": 0.1, "min_through_hole_diameter": 0.25,
    "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.7, "min_text_thickness": 0.1,
    "min_resolved_spokes": 1, "solder_mask_to_copper_clearance": 0.0, "use_height_for_length_calcs": True,
}
QUIET = {"lib_footprint_mismatch": "ignore", "lib_footprint_issues": "ignore", "courtyards_overlap": "ignore"}  # check.py measures the gaps between the parts themselves


def project():
    """The project file, with the rules KiCad checks the board by."""
    data = {
        "board": {"design_settings": {"rules": RULES, "rule_severities": QUIET, "defaults": {"board_outline_line_width": 0.1, "silk_text_size_h": 0.8, "silk_text_size_v": 0.8, "silk_text_thickness": 0.12}, "track_widths": [0.0, 0.2, 0.3, 0.5], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.5, "drill": 0.25}, {"diameter": 0.6, "drill": 0.3}]}},
        "meta": {"filename": f"{NAME}.kicad_pro", "version": 3},
        "net_settings": {"classes": [{"name": "Default", "clearance": RULES["min_clearance"], "track_width": 0.2, "via_diameter": 0.5, "via_drill": 0.25, "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.2, "diff_pair_width": 0.2, "wire_width": 6, "bus_width": 12, "line_style": 0, "priority": 2147483647, "schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)"},
                                     {"name": UNFUSED, "clearance": 0.6, "priority": 0, "schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)"}], "netclass_patterns": [{"netclass": UNFUSED, "pattern": "/VBAT"}], "meta": {"version": 5}},
        "schematic": {}, "sheets": [], "text_variables": {},
    }
    (HERE / f"{NAME}.kicad_pro").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")


def rules(board):
    s = board.GetDesignSettings()
    s.SetCopperLayerCount(4)
    s.SetBoardThickness(mm(1.6))
    s.m_MinClearance = mm(RULES["min_clearance"])
    s.m_TrackMinWidth = mm(RULES["min_track_width"])
    s.m_CopperEdgeClearance = mm(RULES["min_copper_edge_clearance"])
    s.m_HoleClearance = mm(RULES["min_hole_clearance"])
    s.m_SolderMaskMinWidth = 0
    default = s.m_NetSettings.GetDefaultNetclass()  # the router comes a few thousandths closer than it is told
    default.SetClearance(mm(RULES["min_clearance"] if len(sys.argv) > 1 else 0.16)), default.SetTrackWidth(mm(0.2)), default.SetViaDiameter(mm(0.5)), default.SetViaDrill(mm(0.25))
    unfused = pcbnew.NETCLASS(UNFUSED)
    unfused.SetClearance(mm(0.6)), unfused.SetPriority(0)
    s.m_NetSettings.SetNetclass(UNFUSED, unfused), s.m_NetSettings.SetNetclassPatternAssignment("/VBAT", UNFUSED)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)  # the router leaves it whole. A few short wires may cross the other one: heat.py shows if that hurts
    board.SetLayerName(pcbnew.In1_Cu, "Ground.Cu")
    board.SetLayerName(pcbnew.In2_Cu, "Power.Cu")


def outline(board):
    w, h = layout.SIZE
    r = 2.0
    for a, b in (((r, 0), (w - r, 0)), ((w, r), (w, h - r)), ((w - r, h), (r, h)), ((0, h - r), (0, r))):
        line = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        line.SetStart(at(*a)), line.SetEnd(at(*b)), line.SetLayer(pcbnew.Edge_Cuts), line.SetWidth(mm(0.1))
        board.Add(line)
    k = r * (1 - 2 ** -0.5)
    for a, m, b in (((0, r), (k, k), (r, 0)), ((w - r, 0), (w - k, k), (w, r)), ((w, h - r), (w - k, h - k), (w - r, h)), ((r, h), (k, h - k), (0, h - r))):
        arc = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        arc.SetArcGeometry(at(*a), at(*m), at(*b)), arc.SetLayer(pcbnew.Edge_Cuts), arc.SetWidth(mm(0.1))
        board.Add(arc)


def place(board, pins, ids):
    nets = {}
    for name in dict.fromkeys(pins.values()):
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    spots = {**{r: (*p, False) for r, p in layout.TOP.items()}, **{r: (*p, True) for r, p in layout.BACK.items()}, **{f"H{i}": (*p, 0, False) for i, p in enumerate(layout.HOLES, 1)}}
    parts = design.parts()
    assert set(spots) == set(parts), set(spots) ^ set(parts)
    for ref, (x, y, turn, back) in spots.items():
        part = parts[ref]
        lib, name = part.footprint.split(":")
        root = HERE / f"{lib}.pretty" if lib == NAME else SHARE / "footprints" / f"{lib}.pretty"
        fp = pcbnew.FootprintLoad(str(root), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref), fp.SetValue(part.value)
        fp.SetPath(pcbnew.KIID_PATH(f"/{ids[ref]}"))
        board.Add(fp)
        fp.SetPosition(at(x, y))
        if back:
            fp.Flip(at(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(turn)
        bought = design.PARTS.get(part.buy)
        fields = {"Datasheet": bought.sheet if bought else "", "Description": part.why}
        if bought:
            fields |= {"Maker": bought.maker, "Part number": bought.number, "Also fits": bought.also}
        for key, value in fields.items():
            fp.SetField(key, value)
            fp.GetField(key).SetVisible(False)
        fp.SetExcludedFromBOM(not bought)
        shapes = [SHAPES[name]] if name in SHAPES else [m.m_Filename for m in fp.Models() if bought]
        if ref == "F1":
            shapes.append(FUSE_SHAPE or f"{OURS}/MINI_fuse_10A.step")
        fp.Models().clear()
        for file in shapes:
            model = pcbnew.FP_3DMODEL()
            model.m_Filename = file
            fp.Models().push_back(model)
        fp.Value().SetVisible(False)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.7), mm(0.7))), fp.Reference().SetTextThickness(mm(0.12))
        fp.Reference().SetVisible(ref in copper.SHOWN)
        if ref[:2] == "TP":  # their names would run into each other
            for item in fp.GraphicalItems():
                if isinstance(item, pcbnew.PCB_TEXT):
                    item.SetTextSize(pcbnew.VECTOR2I(mm(0.5), mm(0.5))), item.SetTextThickness(mm(0.08)), item.SetPosition(at(x, y + 1.1))
        for pad in fp.Pads():
            if net := pins.get((ref, pad.GetNumber())):
                pad.SetNet(nets[net])
            if ref in copper.SOLID:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    return nets


def tidy_print(board):
    """Takes away printed lines that would land on bare pads, on another part's print or off the board."""
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    kept, w, h = [], *layout.SIZE
    edge = pcbnew.BOX2I(at(0.15, 0.15), pcbnew.VECTOR2I(mm(w - 0.3), mm(h - 0.3)))
    gone = {}
    for fp in board.GetFootprints():
        for item in list(fp.GraphicalItems()):
            layer = item.GetLayer()
            if layer not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                continue
            shape, copper_layer = item.GetEffectiveShape(layer), pcbnew.F_Cu if layer == pcbnew.F_SilkS else pcbnew.B_Cu
            bad = not edge.Contains(item.GetBoundingBox()) or any((p.IsOnLayer(copper_layer) or p.GetDrillSize().x) and p.GetEffectiveShape(copper_layer).Collide(shape, mm(0.08)) for p in pads)
            bad = bad or any(other != fp.GetReference() and on == layer and theirs.Collide(shape, 0) for other, on, theirs in kept)
            if bad:
                gone[fp.GetReference()] = gone.get(fp.GetReference(), 0) + 1
                fp.Remove(item)
            else:
                kept.append((fp.GetReference(), layer, shape))
    print("printed lines left out:", ", ".join(f"{ref} {n}" for ref, n in gone.items()))


def polygon(board, layer, points):
    zone = pcbnew.ZONE(board)
    zone.SetLayer(LAYERS[layer])
    zone.AddPolygon(pcbnew.VECTOR_VECTOR2I([at(*p) for p in points]))
    board.Add(zone)
    return zone


def area(board, nets, net, layer, points, rank):
    """Copper. Parts with wires through the board get spokes so they can be soldered by hand; ground gets them everywhere."""
    ground = net == "GND"
    zone = polygon(board, layer, points)
    zone.SetNet(nets[net])
    zone.SetAssignedPriority(rank)
    zone.SetLocalClearance(mm(0.2 if ground else 0.25))
    zone.SetMinThickness(mm(0.2))
    small = net.startswith("/V_J")  # from a small fuse to its socket: too narrow for spokes
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if ground else pcbnew.ZONE_CONNECTION_FULL if small else pcbnew.ZONE_CONNECTION_THT_THERMAL)
    zone.SetThermalReliefGap(mm(0.25)), zone.SetThermalReliefSpokeWidth(mm(0.5 if ground else 1.0))
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    zone.SetZoneName(f"{net.strip('/')} {layer}{rank}")


def bare(board, layer, points, name):
    """No copper fill here."""
    zone = polygon(board, layer, points)
    zone.SetIsRuleArea(True)
    zone.SetDoNotAllowTracks(False), zone.SetDoNotAllowVias(False), zone.SetDoNotAllowZoneFills(True), zone.SetDoNotAllowPads(False), zone.SetDoNotAllowFootprints(False)
    zone.SetZoneName(name)
    return zone


def under_screws(board):
    """Only ground copper where the posts press from below, 7.4 wide, and the screw heads from above, 6 at most."""
    for x, y in layout.HOLES:
        for layer in LAYERS:
            far = 3.35 if layer == "F" else 3.8
            ring = [(x + far * cos(radians(a)), y + far * sin(radians(a))) for a in range(0, 360, 15)]
            zone = bare(board, layer, ring, "post")
            zone.SetDoNotAllowTracks(True), zone.SetDoNotAllowVias(True), zone.SetDoNotAllowZoneFills(False)


def wire(board, nets, net, layer, width, points):
    for a, b in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(at(*a)), t.SetEnd(at(*b)), t.SetWidth(mm(width)), t.SetLayer(LAYERS[layer]), t.SetNet(nets[net]), t.SetLocked(True)
        board.Add(t)


def via(board, nets, net, x, y, size=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(at(x, y)), v.SetDrill(mm(drill)), v.SetWidth(mm(size)), v.SetNet(nets[net]), v.SetIsFree(True), v.SetLocked(True)
    board.Add(v)


class Free:
    """Says where a ground via or a short ground wire still fits."""

    def __init__(self, board, gap=0.2):
        self.gap, self.board = mm(gap), board
        self.pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
        self.power = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() != "GND"]
        self.wires = [t for t in board.GetTracks() if t.GetNetname() != "GND"]
        self.holes = [(t.GetPosition().x / 1e6 - X, t.GetPosition().y / 1e6 - Y) for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]

    def shape(self, shape, layers, plane=True) -> bool:
        box = shape.BBox()
        x0, y0, x1, y1 = (v / 1e6 for v in (box.GetLeft() - pcbnew.FromMM(X), box.GetTop() - pcbnew.FromMM(Y), box.GetRight() - pcbnew.FromMM(X), box.GetBottom() - pcbnew.FromMM(Y)))
        if min(x0, y0, layout.SIZE[0] - x1, layout.SIZE[1] - y1) < 0.6:
            return False
        for item in [*self.pads, *self.wires]:
            if item.GetNetname() == "GND":
                continue
            through = isinstance(item, pcbnew.PAD) and item.GetDrillSize().x > 0
            for layer in layers:
                if (through or item.IsOnLayer(layer)) and item.GetEffectiveShape(layer).Collide(shape, self.gap):
                    return False
        return not any(z.GetLayer() in layers and z.GetLayer() != pcbnew.In2_Cu and z.Outline().Collide(shape, self.gap) for z in self.power) if plane else True

    def via(self, x, y, r=0.25, plane=True) -> bool:
        w, h = layout.SIZE
        if min((x - hx) ** 2 + (y - hy) ** 2 for hx, hy in layout.HOLES) < 4.1**2 or min(x, w - x) + min(y, h - y) < 2.4 or any((x - vx) ** 2 + (y - vy) ** 2 < 0.36 for vx, vy in self.holes):
            return False
        circle = pcbnew.SHAPE_CIRCLE(at(x, y), mm(r))
        if any(p.GetNetname() == "GND" and p.GetEffectiveShape(p.GetLayer()).Collide(circle, mm(0.12)) for p in self.pads):
            return False  # in a ground pad it would drink the solder
        return self.shape(circle, list(LAYERS.values()), plane)


def ground_pads(board, nets):
    """Every ground pad on the surface gets its own via to the ground layer, as close as it fits."""
    free = Free(board)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() != "GND" or pad.GetDrillSize().x or fp.GetReference() in ("U1", "U2"):
                continue
            px, py = pad.GetPosition().x / 1e6 - X, pad.GetPosition().y / 1e6 - Y
            layer = pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu
            name = "B" if fp.IsFlipped() else "F"
            spots = [(plane, r, a) for plane, far in ((True, 2.0), (False, 5.0)) for r in np_range(0.5, far, 0.1) for a in range(0, 360, 15)]
            for plane, r, a in spots:  # close by, or else through one of the power areas
                x, y = round(px + r * cos(radians(a)), 2), round(py + r * sin(radians(a)), 2)
                if free.via(x, y, plane=plane) and free.shape(pcbnew.SHAPE_SEGMENT(at(px, py), at(x, y), mm(0.25)), [layer], plane=False):
                    via(board, nets, "GND", x, y, 0.5, HOLE)
                    free.holes.append((x, y))
                    wire(board, nets, "GND", name, 0.25, [(px, py), (x, y)])
                    break
            else:
                print("no room for a ground via at", fp.GetReference(), pad.GetNumber())


def out_of_pads(board, nets, gap=0.151):
    """The router sometimes puts a hole into the pad of a small part, where it would drink the solder. Moves it beside the pad."""
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    flat = [p for p in pads if not p.GetDrillSize().x and p.IsOnCopperLayer()]
    areas = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() != "GND"]
    moved = left = 0

    def side(pad):
        return pcbnew.B_Cu if pad.GetParentFootprint().IsFlipped() else pcbnew.F_Cu

    def clear(shape, net, layers, whole):
        for item in near:
            if item.GetNetname() == net and item.GetNetname():
                continue
            keep = mm(0.605 if "/VBAT" in (net, item.GetNetname()) else gap)
            holed = isinstance(item, pcbnew.PAD) and item.GetDrillSize().x
            if any((holed or item.IsOnLayer(layer)) and item.GetEffectiveShape(layer).Collide(shape, keep) for layer in layers):
                return False
        return not whole or not any(z.GetNetname() != net and z.GetLayer() in layers and z.Outline().Collide(shape, 0) for z in areas)

    for hole in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and not t.IsLocked()]:
        old, net = hole.GetPosition(), hole.GetNetname()
        circle = pcbnew.SHAPE_CIRCLE(old, mm(0.13))
        under = [p for p in flat if p.GetNetname() == net and p.GetEffectiveShape(side(p)).Collide(circle, 0) and min(p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight()) < mm(1.7)]
        if not under:
            continue
        around = pcbnew.BOX2I(old, pcbnew.VECTOR2I(0, 0))
        around.Inflate(mm(3.5))
        near = [i for i in [*pads, *board.GetTracks()] if around.Intersects(i.GetBoundingBox())]
        others = [t for t in near if isinstance(t, pcbnew.PCB_VIA) and t.GetPosition() != old]
        layers = {side(p) for p in under}
        layers |= {t.GetLayer() for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == net and t.HitTest(old)}
        layers |= {z.GetLayer() for z in areas if z.GetNetname() == net and z.Outline().Contains(old)}
        for whole, r, a in [(w, r, a) for w in (True, False) for r in np_range(0.35, 2.4, 0.05) for a in range(0, 360, 6)]:
            new = pcbnew.VECTOR2I(old.x + mm(r * cos(radians(a))), old.y + mm(r * sin(radians(a))))
            spot, line = pcbnew.SHAPE_CIRCLE(new, mm(0.23)), pcbnew.SHAPE_SEGMENT(old, new, mm(0.17))
            x, y = new.x / 1e6 - X, new.y / 1e6 - Y
            if min(x, y, layout.SIZE[0] - x, layout.SIZE[1] - y) < 0.6 or min((x - hx) ** 2 + (y - hy) ** 2 for hx, hy in layout.HOLES) < 4.05**2 or any((new - o.GetPosition()).EuclideanNorm() < mm(0.51) for o in others):
                continue
            if any(p.GetEffectiveShape(side(p)).Collide(spot, mm(0.02)) for p in flat if p.GetNetname() == net):
                continue
            if clear(spot, net, list(LAYERS.values()), whole) and clear(line, net, list(layers), False):
                hole.SetPosition(new), hole.SetWidth(mm(0.46))
                for layer in layers:
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(old), t.SetEnd(new), t.SetWidth(mm(0.17)), t.SetLayer(layer), t.SetNet(nets[net])
                    board.Add(t)
                moved += 1
                break
        else:
            left += 1
            print("a hole stays in", ", ".join(f"{p.GetParentFootprint().GetReference()} {p.GetNumber()}" for p in under))
    print(moved, "holes moved out of small pads,", left, "left")


def tidy_ends(board):
    """Shortens wires that run on past the last thing they join, and takes away those that join nothing."""
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    areas = [z for z in board.Zones() if not z.GetIsRuleArea()]
    changed = 1
    while changed:
        changed = 0
        for t in [t for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and not t.IsLocked()]:
            net, layer = t.GetNetname(), t.GetLayer()
            others = [o for o in board.GetTracks() if o.GetNetname() == net and o.IsOnLayer(layer) and o.m_Uuid.AsString() != t.m_Uuid.AsString()]

            def held(p):
                near = pcbnew.SHAPE_CIRCLE(p, mm(0.02))
                return any(o.HitTest(p) for o in others) or any(o.GetNetname() == net and o.IsOnLayer(layer) and o.GetEffectiveShape(layer).Collide(near, 0) for o in pads) or any(z.GetNetname() == net and z.GetLayer() == layer and z.HitTestFilledArea(layer, p, 0) for z in areas)

            for end, other, put in ((t.GetStart(), t.GetEnd(), t.SetStart), (t.GetEnd(), t.GetStart(), t.SetEnd)):
                if held(end):
                    continue
                spots = [p for o in others for p in ((o.GetPosition(),) if o.Type() == pcbnew.PCB_VIA_T else (o.GetStart(), o.GetEnd())) if t.HitTest(p) and (p - other).EuclideanNorm() > mm(0.15)]
                if spots:
                    put(min(spots, key=lambda p: (p - end).EuclideanNorm()))
                else:
                    board.Remove(t)
                changed += 1
                break
    for _ in range(3):
        board.BuildConnectivity()
        for t in [t for t in board.GetTracks() if not t.IsLocked() and (t.Type() == pcbnew.PCB_VIA_T or t.GetLength() < mm(0.25)) and board.GetConnectivity().TestTrackEndpointDangling(t, False)]:
            board.Remove(t)


def np_range(a, b, step):
    return [round(a + i * step, 3) for i in range(int((b - a) / step) + 1)]


def stitch(board, nets, step=2.0):
    """Ties the ground copper of all layers together wherever there is room."""
    free, added = Free(board), 0
    w, h = layout.SIZE
    for x in np_range(1, w - 1, step):
        for y in np_range(1, h - 1, step):
            if free.via(x, y, 0.3):
                via(board, nets, "GND", x, y)
                free.holes.append((x, y))
                added += 1
    print(added, "extra ground vias")


def write(board):
    for text, x, y, size, side, *turn in copper.TEXTS:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text), t.SetPosition(at(x, y)), t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))), t.SetTextThickness(mm(max(0.12, size * 0.15)))
        t.SetLayer(pcbnew.B_SilkS if side == "B" else pcbnew.F_SilkS), t.SetMirrored(side == "B")
        t.SetTextAngleDegrees(turn[0] if turn else 0)
        board.Add(t)


def copper_shapes(board):
    """The filled copper, pads and vias as numbers, for heat.py. Millimeters from the board's corner."""

    def spot(p):
        return round(p.x / 1e6 - X, 4), round(p.y / 1e6 - Y, 4)

    def rings(poly):
        return [[spot(line.CPoint(i)) for i in range(line.PointCount())] for line in (poly.Outline(n) for n in range(poly.OutlineCount()))]

    names = {layer: name for name, layer in LAYERS.items()}
    fills = [{"net": z.GetNetname().lstrip("/"), "layer": names[z.GetLayer()], "ring": ring} for z in board.Zones() if not z.GetIsRuleArea() for ring in rings(z.GetFilledPolysList(z.GetLayer()))]
    wires = [{"net": t.GetNetname().lstrip("/"), "layer": names[t.GetLayer()], "width": t.GetWidth() / 1e6, "ends": [spot(t.GetStart()), spot(t.GetEnd())]} for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
    holes = [{"net": t.GetNetname().lstrip("/"), "at": spot(t.GetPosition()), "drill": t.GetDrillValue() / 1e6} for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    pads = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            on = [layer for layer in LAYERS.values() if pad.IsOnLayer(layer)]
            if on and pad.GetNumber():
                shape = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(shape, on[0], 0, mm(0.01), pcbnew.ERROR_INSIDE)
                pads.append({"part": fp.GetReference(), "pin": pad.GetNumber(), "net": pad.GetNetname().lstrip("/"), "layers": [names[n] for n in on], "ring": rings(shape)[0], "drill": pad.GetDrillSize().x / 1e6, "at": spot(pad.GetPosition())})
    (OUT / "copper.json").write_text(json.dumps({"size": layout.SIZE, "fills": fills, "wires": wires, "vias": holes, "pads": pads}))


def main():
    file = HERE / f"{NAME}.kicad_pcb"
    pins, ids = netlist()
    check_drawing(pins)
    project()
    board = pcbnew.CreateEmptyBoard()
    rules(board)
    outline(board)
    nets = place(board, pins, ids)
    named = {n.lstrip("/"): n for n in nets}
    board.SynchronizeNetsAndNetClasses(True)
    for rank, (net, layer, points) in enumerate(copper.AREAS):
        area(board, nets, named[net], layer, points, rank + 1)
    w, h = layout.SIZE
    whole = [(0.4, 0.4), (w - 0.4, 0.4), (w - 0.4, h - 0.4), (0.4, h - 0.4)]
    for layer in "FGB":
        area(board, nets, named["GND"], layer, whole, 0)
    for layer, points in copper.BARE:
        bare(board, layer, points, "sensing")
    under_screws(board)
    for net, x, y, *size in copper.vias():
        via(board, nets, named[net], x, y, *size)
    for net, layer, width, points in copper.WIRES:
        wire(board, nets, named[net], layer, width, points)
    ground_pads(board, nets)
    tidy_print(board)
    write(board)
    board.BuildConnectivity()
    if len(sys.argv) > 1:
        assert pcbnew.ImportSpecctraSES(board, sys.argv[1])
        for ref, (x, y, _) in {**layout.TOP, **layout.BACK}.items():
            board.FindFootprintByReference(ref).SetPosition(at(x, y))  # the routed file also moves parts back to where they were then
        for t in board.GetTracks():  # the router squeezes a little between close pins
            if t.Type() != pcbnew.PCB_VIA_T and t.GetWidth() < mm(RULES["min_track_width"]):
                t.SetWidth(mm(RULES["min_track_width"]))
        out_of_pads(board, nets)
        for t in list(board.GetTracks()):
            if t.Type() == pcbnew.PCB_VIA_T and t.GetDrillValue() < mm(HOLE):
                t.SetDrill(mm(HOLE))
            if t.Type() == pcbnew.PCB_VIA_T:  # and a hair too close to the edge
                x, y, far = t.GetPosition().x / 1e6 - X, t.GetPosition().y / 1e6 - Y, t.GetWidth(pcbnew.F_Cu) / 2e6 + 0.305
                t.SetPosition(at(min(max(x, far), layout.SIZE[0] - far), min(max(y, far), layout.SIZE[1] - far)))
        stitch(board, nets)
        board.BuildConnectivity()
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        tidy_ends(board), tidy_ends(board)
    else:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        plan = OUT / f"{NAME}.dsn"
        assert pcbnew.ExportSpecctraDSN(board, str(plan))
        plan.write_text(plan.read_text(encoding="utf8").replace("    (rule\n      (width", "    (control (via_at_smd off))\n    (rule\n      (width", 1), encoding="utf8")  # no holes in the small pads
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(file), board)
    copper_shapes(board)
    print("saved", file.name, len(board.GetFootprints()), "parts,", len(board.GetTracks()), "wires and vias")


if __name__ == "__main__":
    main()
