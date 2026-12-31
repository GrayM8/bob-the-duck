# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "pypardiso==0.4.7", "gmsh==5.0.0", "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "rtree", "pytest==9.2.0",
# ]
# ///
"""Can cover_break.py be trusted? A bar with textbook answers: how far it bends, what it takes at most, what it costs to tear it, and
that nothing holds it afterward.

    uv run test_cover_break.py
"""

import os
import sys

os.environ.setdefault("THREADS", "2")

import numpy as np
import pytest

gmsh = pytest.importorskip("gmsh")  # the model's own tests run without the solver
pytest.importorskip("pypardiso")
import cover_break as B
import strength as S

LONG, WIDE, HIGH = 45, 10, 8  # mm, held at one end
TILT = np.radians(25)  # the floor comes from above, tilted so that it only ever touches the other end's upper edge
DOWN, ALONG = np.cos(TILT), np.sin(TILT)
ROOT = DOWN * LONG - ALONG * HIGH / 2  # mm, the lever of its push where the bar is held
MANY = 1e9


@pytest.fixture
def bar(tmp_path, monkeypatch):
    gmsh.initialize(interruptible=False)
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.addBox(0, 0, 0, LONG, WIDE, HIGH)
    gmsh.model.occ.synchronize()
    gmsh.write(str(tmp_path / "bar.step"))
    gmsh.finalize()
    np.savez(tmp_path / "behind.npz")  # nothing behind it
    monkeypatch.setitem(B.PARTS, "bar", (None, (1, 0, 0)))
    monkeypatch.setitem(B.CASES, "bar", ("bar", [S.Glue((0, WIDE / 2, HIGH / 2), (1, 0, 0), 50)], (3, WIDE / 2, HIGH / 2), (-ALONG, 0, -DOWN), 8))

    monkeypatch.setattr(B, "HARD", 1e5)  # so that what holds it doesn't give

    def push(along, tear, depths):
        monkeypatch.setitem(B.PRINT, "bar", (along, MANY, MANY, 1.0))
        monkeypatch.setattr(B, "TEAR", (tear, tear))
        body, solver, forces = B.Break(tmp_path, "bar", "bar", size=4, fine=1.5, alone=True), B.PyPardisoSolver(mtype=-2), []
        for depth in depths:
            body.step(depth, solver)
            forces.append(body.floor_force(depth))
        solver.free_memory(everything=True)
        return np.array(forces)

    return push


def test_it_bends_as_far_as_it_should(bar):
    m = S.MATERIALS["ASA"]  # it is printed standing up, so it is pulled across its layers
    bent = (ROOT**3 + (ALONG * HIGH / 2) ** 3) / (3 * DOWN) / m.Ez / (WIDE * HIGH**3 / 12)
    sheared = 1.2 * DOWN**2 * LONG / (m.Ez / 2 / (1 + m.nu)) / WIDE / HIGH
    assert bar(MANY, MANY, [0.5])[0] == pytest.approx(0.5 / (bent + sheared), rel=0.05)


def test_what_it_takes_at_most_if_it_never_tears(bar):
    """Then its whole cross-section yields where it is held, the pressed side at 1.3 times the stress of the other."""
    q = S.MATERIALS["ASA"].squash
    most = 40 * WIDE * HIGH**2 * q / 2 / (1 + q) / ROOT
    assert bar(40, 1e6, np.arange(1.5, 12.1, 1.5)).max() == pytest.approx(most, rel=0.1)


def test_nothing_holds_it_once_it_is_torn(bar):
    forces = bar(40, 3.0, np.arange(0.5, 9.1, 0.5))
    assert forces[-1] < 0.05 * forces.max()


def test_tearing_costs_the_energy_it_should(bar, tmp_path, monkeypatch):
    """The whole bar is stretched evenly here. Then every piece of it should take the energy that one crack through it costs."""
    monkeypatch.setitem(B.PARTS, "bar", (None, (0, 0, 1)))  # pulled along its layers
    monkeypatch.setitem(B.PRINT, "bar", (40, MANY, MANY, 1.0))
    monkeypatch.setattr(B, "TEAR", (3.0, 3.0))
    body, m = B.Break(tmp_path, "bar", "bar", size=4, fine=1.5, alone=True), S.MATERIALS["ASA"]
    stretch, stress = np.linspace(0, 0.4, 400), []
    for e in stretch:
        body.u = (body.P * [e, -m.nu * e, -m.nu * e]).ravel()
        body.tear()
        stress.append(m.E * e * body.left)
    work = np.trapezoid(np.array(stress), stretch, axis=0) * body.band
    assert np.median(work) == pytest.approx(3.0, rel=0.1)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", *sys.argv[1:]]))
