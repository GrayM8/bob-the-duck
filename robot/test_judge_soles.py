import judge_blocked
import pytest
from judge_soles import HARD, PLANNED, as_good, put_on

import sole


def walk(**falls):
    """So many falls on each sole, each in another course of 60."""
    names = dict(zip(("planned", "twice", "four", "worn"), (PLANNED, *HARD)))
    return [{"sole": names[kind], "thing": thing, "number": number, "crossed": 10, "hung": 0,
             "falls": int(number + 30 * (thing == "rugs") < falls.get(kind, 0))}
            for kind in names for thing in ("sills", "rugs") for number in range(30)]


def test_a_new_walk_may_not_fall_more_often_on_hard_soles():
    old = walk(planned=12, twice=6, four=5, worn=2)
    assert as_good(old, old)
    assert as_good(walk(planned=0, twice=7, four=6, worn=3), old)  # that much is chance
    assert not as_good(walk(planned=0, twice=18, four=5, worn=2), old)
    assert not as_good(walk(planned=0, twice=10, four=9, worn=7), walk(planned=20, twice=6, four=5, worn=3))
    with pytest.raises(SystemExit):
        as_good(old[1:], old)


def test_a_worn_sole_gives_way_half_as_far(monkeypatch):
    planned = sole.SOLES[sole.IN_USE]
    for name in ("SOLES", "HARD", "RIM", "STEPS"):
        monkeypatch.setattr(sole, name, dict(sole.SOLES) if name == "SOLES" else getattr(sole, name))
    monkeypatch.setattr(judge_blocked, "STEPS", sole.STEPS)
    hard = sole.HARD
    put_on("worn")
    assert sole.SOLES["worn"].newtons == planned.newtons and sole.SOLES["worn"].mm[-1] == planned.mm[-1] / 2
    assert sole.HARD == hard / 2
    put_on("four times as stiff")
    assert sole.SOLES["four times as stiff"].newtons[4] == 4 * planned.newtons[4]
