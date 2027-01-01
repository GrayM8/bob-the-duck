"""learn/recipe.py needs no graphics card for what it compares, so this runs with the other tests."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent / "learn"))

from recipe import check, code

IN_USE = {"reward.low_feet.weight": "-4", "event.shove.every": "[6, 10]", "code.walk.task": "9c1efcee"}


def starts(now: dict, plan: str, folder: Path) -> bool:
    (folder / "plan.txt").write_text(plan, encoding="utf-8")
    return check(now, IN_USE, folder / "plan.txt", folder)


def test_only_starts_with_exactly_what_was_written_down(tmp_path):
    changed = IN_USE | {"reward.low_feet.weight": "-8"}
    assert starts(IN_USE, "", tmp_path)
    assert starts(changed, "# softer steps\nreward.low_feet.weight = -8\n", tmp_path)
    assert not starts(changed, "", tmp_path)  # nobody wrote it down
    assert not starts(IN_USE, "reward.low_feet.weight = -8", tmp_path)  # it did nothing
    assert not starts(changed, "reward.low_feet.weight = -6", tmp_path)  # it did something else


def test_other_code_has_to_be_written_down_but_not_its_comments(tmp_path):
    for name, text in {"a": "def f():\n    return 1\n", "b": 'def f():\n    "New."\n    return 1  # one\n', "c": "def f():\n    return 2\n"}.items():
        (tmp_path / f"{name}.py").write_text(text, encoding="utf-8")
    a, b, c = (code(tmp_path / f"{name}.py") for name in "abc")
    assert a == b != c
    now = IN_USE | {"code.walk.task": "another"}
    assert not starts(now, "", tmp_path)
    assert starts(now, "code.walk.task = changed", tmp_path)
