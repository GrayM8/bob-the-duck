"""Tests of the help for leading single wires."""

import json
from types import SimpleNamespace

import cable_tries
import numpy as np
import pytest
from one_body import Way


def test_wires_that_come_close_are_found_the_closest_first(tmp_path):
    """One along x, one across it 1.5 mm higher, a flat one beside it that only reaches it with its edge, and one far away."""
    ways = {
        "along": Way("a", "b", 1.0),
        "across": Way("c", "d", 1.0),
        "flat": Way("e", "f", 0.4, half=3),
        "far": Way("g", "h", 1.0),
    }
    lines = {"along": [(-20, 0, 0), (20, 0, 0)], "across": [(0, -20, 1.5), (0, 20, 1.5)], "flat": [(-20, 3.8, 0), (-10, 3.8, 0)], "far": [(-20, 0, 30), (20, 0, 30)]}
    known = {name: {"on": "head", "points": [np.linspace(*line, 21).tolist()]} for name, line in lines.items()}
    known["flat"]["thin"] = [(0, 0, 1)] * 21
    file = tmp_path / "ways.json"
    file.write_text(json.dumps(known))
    found = cable_tries.near(SimpleNamespace(FILE=file, WAYS=ways), closer=0.6)
    assert [set(pair[1:3]) for pair in found] == [{"along", "flat"}, {"along", "across"}]
    assert found[0][0] == pytest.approx(0.1, abs=0.02) and found[1][0] == pytest.approx(0.5, abs=0.02)
