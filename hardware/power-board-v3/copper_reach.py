"""Does every wide copper area of the board really reach the pads it is there for, and nowhere through a narrow neck?

    <kicad>/bin/python copper_reach.py               # every net that has wide copper
    <kicad>/bin/python copper_reach.py --neck 1.5    # mm: call everything narrower a neck

KiCad's own check only sees whether pads are joined at all. A hair of copper is enough for that, and would melt. This
shrinks each area by half the neck's width: pads that then lie on different pieces were only joined through a neck.
The thin spokes round a pad, which keep it easy to solder, don't count as one.

A neck isn't always wrong: there may be several side by side, such as between a row of holes, or copper on the board's
other side. It says where to look. What all of them cost together, in volts and heat, says drops.py.
"""

import argparse
from collections import defaultdict
from pathlib import Path

import pcbnew

BOARD = Path(__file__).resolve().parent / "power-board-v3.kicad_pcb"
SMALL = 2.0  # mm2: smaller areas carry nothing
SPOKES = 0.8  # mm round a pad that its spokes may bridge


def pieces(area: pcbnew.SHAPE_POLY_SET) -> list[pcbnew.SHAPE_POLY_SET]:
    found = []
    for i in range(area.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET()
        one.AddOutline(area.Outline(i))
        for hole in range(area.HoleCount(i)):
            one.AddHole(area.Hole(i, hole), 0)
        found.append(one)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("board", nargs="?", default=str(BOARD))
    parser.add_argument("--neck", type=float, default=1.0, metavar="MM")
    parser.add_argument("--all", action="store_true", help="list every area, not only what is wrong")
    args = parser.parse_args()
    board = pcbnew.LoadBoard(args.board)
    pads = defaultdict(list)
    for part in board.GetFootprints():
        for pad in part.Pads():
            pads[pad.GetNetname()].append((f"{part.GetReference()}.{pad.GetNumber()}", pad))

    areas, necks = 0, 0
    for zone in board.Zones():
        if zone.GetIsRuleArea():
            continue
        net, layer = zone.GetNetname(), zone.GetLayer()
        for area in pieces(zone.GetFilledPolysList(layer)):
            if area.Area() / 1e12 < SMALL:
                continue
            areas += 1
            touch = [(name, pad) for name, pad in pads[net] if pad.IsOnLayer(layer) and area.Collide(pad.GetEffectiveShape(layer), 0)]
            thin = pcbnew.SHAPE_POLY_SET(area)
            for _, pad in touch:
                pad.TransformShapeToPolygon(thin, layer, pcbnew.FromMM(SPOKES), pcbnew.FromMM(0.01), pcbnew.ERROR_OUTSIDE)
            thin.Simplify()
            thin.Deflate(pcbnew.FromMM(args.neck / 2), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(0.01))
            parts, near = pieces(thin), pcbnew.FromMM(args.neck / 2 + 0.05)
            groups = [{name for name, pad in touch if one.Collide(pad.GetEffectiveShape(layer), near)} for one in parts]
            groups = [group for group in groups if group]
            alone = {name for name, _ in touch} - set().union(*groups)
            where = f"{net.lstrip('/')} on {board.GetLayerName(layer)}, {area.Area() / 1e12:.0f} mm2"
            if len(groups) > 1 or alone:
                necks += 1
                print(f"{where}: narrower than {args.neck:g} mm between " + " and ".join(", ".join(sorted(group)) for group in [*groups, alone] if group))
            elif args.all:
                print(f"{where}: {', '.join(name for name, _ in touch) or 'reaches no pad'}")
    print(f"{areas} areas, {necks} with a neck")


if __name__ == "__main__":
    main()
