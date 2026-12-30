"""How the head gives when he lands on it.

Its hood, floor, back and face hang together on one frame. So a push on one corner also moves the others, and the
corners that touch share the blow. hardware/model/head_falls.py works out from the solved head how much each place
gives, and keeps it in head_springs.json. `uv run head_falls.py --save-springs` there writes that file again.
"""

import json
from pathlib import Path

import numpy as np

FILE = Path(__file__).parent / "head_springs.json"
# what of the head can reach the floor: the part of the robot's model, and the solved part it belongs to
SHELLS = dict(
    head_hood="hood", head_pad_left="hood", head_pad_right="hood", head_tray="tray", head_cowl="back",
    left_antenna_hub="back", right_antenna_hub="back", head_face="front",
)  # fmt: skip
SKIN = 1500.0  # N/mm, of a landing place itself


class Springs:
    def __init__(self, stiffer=1.0, rug=None, file=FILE):
        """rug: (mm it gives for 1 N, mm until it is flat)"""
        found = json.loads(Path(file).read_text(encoding="utf-8"))
        self.part = np.array(found["part"])
        self.at = np.array(found["at"], float)  # mm, on the left side
        self.gives = np.array(found["gives"]) / stiffer  # mm for 1 N: how far the place in each row moves when the one in each column is pushed
        self.rug = rug or (0.0, 1.0)

    def stiffness(self, parts, places, deep) -> np.ndarray:
        """N/mm at every point of the head that touches, so that together they push as the head does. parts: the solved part
        each point is on. places: mm in the head as it is drawn. deep: mm in the floor."""
        k = np.zeros(len(deep))
        for side in (1, -1):  # the two sides hardly feel each other
            groups = {}  # landing place: the points that touch there. They share one spring
            for i in np.flatnonzero((places[:, 1] >= 0) == (side > 0)):
                far = np.linalg.norm(self.at - places[i] * [1, side, 1], axis=1)
                groups.setdefault(int(np.where(self.part == parts[i], far, 1e9).argmin()), []).append(i)
            if groups:
                force = self.together(list(groups), np.array([deep[i].max() for i in groups.values()]))
                for f, i in zip(force, groups.values(), strict=True):
                    k[i] = f / max(deep[i].sum(), 1e-9)
        return k

    def together(self, places, deep) -> np.ndarray:
        """N on each of these landing places when they are pushed in by so many mm. None of them pulls."""
        gives, thick = self.gives[np.ix_(places, places)] + np.eye(len(places)) / SKIN, self.rug[1]
        soft = np.full(len(places), self.rug[0])
        on = np.ones(len(places), bool)
        for _ in range(20):
            force = np.zeros(len(places))
            q = np.flatnonzero(on)
            force[q] = np.linalg.solve((gives + np.diag(soft))[np.ix_(q, q)], deep[q])
            flat = force * soft > thick  # the rug is pressed flat there: from then on it is hard
            if (force >= 0).all() and not flat.any():
                break
            deep, soft, on = np.where(flat, deep - thick, deep), np.where(flat, 0, soft), on & (force >= 0)
        return np.maximum(force, 0)
