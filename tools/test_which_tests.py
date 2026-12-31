"""Which tests start for a change, and when "All tests" says no."""

import re
import subprocess
from pathlib import Path

import pytest

import which_tests
from which_tests import TESTS, failed, needed

HERE = Path(__file__).parent
WORKFLOW = (HERE.parent / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "file, tests",
    [
        ("README.md", set()),
        ("docs/versions.json", set()),
        ("tools/ship.py", set()),
        ("hardware/body/README.md", set()),
        ("hardware/model/FIT_TEST.md", {"body", "model", "viewer", "simulation"}),
        ("hardware/viewer/src/app.ts", {"viewer"}),
        ("robot/page/src/app.ts", {"driving"}),
        ("robot/servo_settings.toml", set(TESTS)),
        ("robot/joints.toml", set(TESTS)),
        ("robot/pins.toml", {"model", "simulation", "driving"}),
        ("training/walk.onnx", set(TESTS)),
        ("training/learn/walk.py", set()),
        ("shared/servos.json", {"model", "simulation", "driving"}),
        ("hardware/body/frame/hips.py", set(TESTS)),
        ("hardware/model/robot.py", {"body", "model", "viewer", "simulation"}),
        (".github/workflows/body.yml", set(TESTS)),
    ],
)
def test_what_a_change_starts(file, tests):
    assert needed([file]) == tests


def test_every_folder_in_the_lists_exists():
    files = subprocess.run(["git", "ls-files"], cwd=HERE.parent, capture_output=True, text=True, check=True).stdout.splitlines()
    for pattern in [p for patterns in TESTS.values() for p in patterns] + which_tests.NOTHING + which_tests.BUT + which_tests.EVERYTHING:
        assert any(which_tests.fits(file, [pattern]) for file in files), pattern


def test_the_workflow_knows_every_test():
    for name in TESTS:
        assert f"{name}: ${{{{ steps.which.outputs.{name} }}}}" in WORKFLOW
        assert f"if: needs.which.outputs.{name} == 'true'" in WORKFLOW
    jobs = re.findall(r"^  (\w+):\n    name:", WORKFLOW, re.M)
    final = re.search(r"needs: \[(.*)\]\n    if: always\(\)", WORKFLOW).group(1).split(", ")
    assert set(final) == set(jobs) - {"all"}


def test_no_file_of_the_model_is_left_out():
    """Its tests run in several jobs side by side. One takes every file the others don't name."""
    runs = re.findall(r"run: pytest (.*)", (HERE.parent / ".github" / "workflows" / "model.yml").read_text(encoding="utf-8"))
    rest = [run for run in runs if "--ignore" in run]
    named = [file for run in runs if run not in rest for file in run.split()]
    assert len(rest) == 1 and len(named) == len(set(named))
    assert sorted(rest[0].split()) == sorted(f"--ignore={file}" for file in named)
    assert all((HERE.parent / "hardware" / "model" / file).is_file() for file in named)


def results(**other):
    asked = {"body": "true", "model": "false"}
    return {"which": {"result": "success", "outputs": asked}, "body": {"result": "success"}, "model": {"result": "skipped"}} | {k: {"result": v} for k, v in other.items()}


def test_all_tests_only_passes_when_nothing_is_missing():
    assert failed(results()) == []
    for bad in ("failure", "cancelled", "skipped"):
        assert failed(results(body=bad)) == [f"body: {bad}"]
    assert "which: failure" in failed(results(which="failure"))
    assert failed(results(small="skipped")) == ["small: skipped"]


def test_nobody_knows_what_changed_so_everything_runs():
    assert which_tests.changed("") is None
    assert which_tests.changed("0" * 40) is None
    assert which_tests.changed("f" * 40) is None
