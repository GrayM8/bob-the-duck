# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""Tests of the head's outside, on freshly drawn parts.

uv run test_new_head.py
"""

import math

import new_head  # first: it knows where hardware/model is
import check_new_head as c
import numpy as np


def test_corner_caps_are_flat_with_an_even_margin(solids):
    for side in ("left", "right"):
        cap = c.cap(solids, side)
        assert cap["front"] < 0.01 and cap["back"] < 0.01, f"{side} cap isn't flat: {cap}"
        assert cap["short"] < 0.6, f"part of the {side} cap lies outside its one plane: {cap}"
        assert len(cap["margins"]) == 5 and max(cap["margins"]) - min(cap["margins"]) < 0.3, f"{side} cap's margin isn't even: {cap}"


def test_nothing_runs_over_an_edge(solids):
    assert c.folded(solids) == []


def test_the_back_is_solid_behind_the_seam(solids):
    """Nothing is drawn on this strip of the roof, so a hole or a thin place there is a room cut too deep from the inside."""
    points, sides = solids["head_cowl"].pieces[0]
    slope = math.atan(new_head.T15)
    below = new_head.STEP + 0.8  # mm: in the middle of a wall that is still 1.6 thick
    spots = [np.array([x, y, new_head.roof(x) - below / math.cos(slope)]) for x in np.arange(-26, 4, 0.5) for y in np.arange(-60, 61, 1.0)]
    assert [p.round(1).tolist() for p in spots if c.off_surface(p, points, sides) < 0.75] == []


def test_a_folded_cap_is_caught(solids):
    """A cap drawn as a rectangle that runs over the lower edge must fail."""
    pad = new_head.Region("front", [(77, 226), (90, 239), (98, 225), (92, 218)], 55, 109)
    parts = new_head.Parts()
    parts.put("head_pad_left", new_head.HELM.skin(pad, -1.1, 1.2), new_head.BLACK)
    cap = c.cap({**solids, **c.head(new_head.pieces(parts, bought=False))[0]}, "left")
    assert cap["short"] > 0.6 or not max(cap["margins"]) - min(cap["margins"]) < 0.3, cap


def main():
    parts = new_head.Parts()
    for draw in (new_head.hood, new_head.back, new_head.tray):
        draw(parts)
    solids = c.head(new_head.pieces(parts, bought=False))[0]
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test(solids)
            print("ok  ", name[5:].replace("_", " "))


if __name__ == "__main__":
    main()
