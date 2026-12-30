"""The list of results makes sense, the page says the same, and nothing gets in without a version, a command and a source.

    uv run --with pytest pytest docs/test_results.py
"""

import copy
import json
import shutil
import subprocess
import sys

import pytest

import results


@pytest.fixture
def data():
    return copy.deepcopy(results.load())


def test_the_list_makes_sense(data):
    assert results.problems(data) == []


def test_the_page_matches_the_list(data):
    assert results.PAGE.read_text(encoding="utf-8") == results.page(data), "Run `python docs/results.py`."
    assert results.DATA.read_text(encoding="utf-8") == results.text(data)


@pytest.mark.parametrize("change, said", [
    (lambda test, one: one.update(on=["walk v99"]), "there is no such version"),
    (lambda test, one: one.update(on=["wings v1"]), 'there is no "wings"'),
    (lambda test, one: one.update(on=[]), "it needs a note"),
    (lambda test, one: test.pop("run"), "it needs the command that runs it again"),
    (lambda test, one: test.update(run="cd training && uv run guess.py"), "there is no guess.py in training"),
    (lambda test, one: one.update(run="by hand"), "it needs the command that runs it again"),
    (lambda test, one: one.pop("from"), "it needs --from"),
    (lambda test, one: (one.pop("commit", None), one.update({"from": "training/NOTES.md"})), "there is no training/NOTES.md"),
    (lambda test, one: one.update(passed=True), "if the test has a goal, and only then"),
    (lambda test, one: test.update(goal="all of them"), "if the test has a goal, and only then"),
    (lambda test, one: one.update(note="Better than the old walk."), "say which version you mean"),
    (lambda test, one: test.update(group="flying"), "its group has to be one of"),
    (lambda test, one: test["results"].append(dict(one)), "the same result is there twice"),
])  # fmt: skip
def test_what_is_missing_gets_named(data, change, said):
    test = data["tests"]["shoves"]
    test["results"] = test["results"][-1:]
    change(test, test["results"][-1])
    found = results.problems(data)
    assert found and all(line.startswith("shoves") for line in found) and any(said in line for line in found), found


def test_the_page_shows_the_newest_that_holds(data):
    test = data["tests"]["shoves"]
    test["results"] = [
        {"day": "2027-01-02", "on": ["walk v2"], "got": "3 of 288", "measured": False, "from": "README.md"},
        {"day": "2027-01-03", "on": ["walk v2"], "got": "4 of 288", "measured": False, "from": "README.md", "void": "Counted wrong that day."},
        {"day": "2027-01-01", "on": ["walk v1"], "got": "2 of 288", "measured": False, "from": "README.md"},
    ]
    now, _, older = results.page(data).partition("## Walking")[2].partition("<details>")
    assert "**3 of 288**" in now and "4 of 288" not in now and "2 of 288" not in now
    assert older.index("~~4 of 288~~") < older.index("| 3 of 288") < older.index("| 2 of 288")
    assert "No longer valid: counted wrong that day." in older


def test_it_says_whether_anything_was_measured(data):
    assert "Nothing has been measured on a real part yet" in results.page({"tests": {id: {**test, "results": [one for one in test["results"] if not one["measured"]]} for id, test in data["tests"].items()}})
    data["tests"]["sole-scale"]["results"].append({"day": "2027-01-01", "on": ["sole v2.1"], "got": "7.5 kg", "measured": True, "passed": True, "note": "On a bathroom scale."})
    assert results.problems(data) == []
    page = results.page(data)
    assert "results were measured on real parts" in page and "| **7.5 kg**<br>passes<br>On a bathroom scale.<br>Sole v2.1<br>Jan 1, 2027 |" in page


def test_two_lists_go_together(data):
    main, mine = copy.deepcopy(data), copy.deepcopy(data)
    new = {"day": "2027-01-01", "measured": False, "from": "README.md"}
    main["tests"]["shoves"]["results"].append({**new, "on": ["walk v2"], "got": "theirs"})
    main["tests"]["shoves"]["what"] = "They say it better."
    mine["tests"]["shoves"]["results"].append({**new, "on": ["walk v2"], "got": "mine"})
    mine["tests"]["shoves"]["results"][0]["void"] = "It was counted wrong."
    mine["tests"]["mine"] = {**mine["tests"]["shoves"], "results": []}
    both, _ = results.merge(data, main, mine)
    test = both["tests"]["shoves"]
    assert [one["got"] for one in test["results"][-2:]] == ["theirs", "mine"] and test["what"] == "They say it better."
    assert test["results"][0]["void"] == "It was counted wrong." and "mine" in both["tests"]
    assert results.merge(data, main, data)[0] == main and results.merge(data, data, mine)[0] == mine


@pytest.fixture
def run(tmp_path):
    """Runs the command on a copy, with the files the list names."""
    shutil.copytree(results.HERE, tmp_path / "docs", ignore=shutil.ignore_patterns("__pycache__", "versions"))
    for file in {word for test in results.load()["tests"].values() for word in [test.get("run", ""), *(one.get("run", "") for one in test["results"])]}:
        folder, _, rest = file.removeprefix("cd ").partition(" && ")
        for script in (word for word in rest.split() if word.endswith(".py")):
            (tmp_path / folder / script).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / folder / script).touch()
    (tmp_path / "README.md").touch()

    def run(*words: str):
        done = subprocess.run([sys.executable, "docs/results.py", *words], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
        now = json.loads((tmp_path / "docs" / "results.json").read_text(encoding="utf-8"))
        assert (tmp_path / "docs" / "results.md").read_text(encoding="utf-8") == results.page(now)
        return done.returncode, done.stdout + done.stderr, now["tests"]

    return run


def test_the_commands(run):
    code, said, tests = run("add", "shoves", "288 of 288", "--on", "walk v2", "get-up v3", "--from", "README.md", "--day", "2027-01-01")
    assert code == 0 and "Now commit docs/results.json" in said, said
    assert tests["shoves"]["results"][-1] == {"day": "2027-01-01", "on": ["walk v2", "get-up v3"], "got": "288 of 288", "measured": False, "from": "README.md"}

    code, said, tests = run("void", "shoves", "--on", "walk v2", "--why", "The floor was tilted by mistake.")
    assert code == 0 and tests["shoves"]["results"][-1]["void"] == "The floor was tilted by mistake.", said
    assert not any("void" in one for one in tests["shoves"]["results"] if "walk v2" not in one["on"])

    new = ["--group", "walking", "--name", "Hopping", "--what", "How high he hops on one leg.", "--goal", "over 5 mm", "--run", "cd training && uv run judge.py walk"]
    code, said, tests = run("new", "hopping", *new)
    assert code == 0 and tests["hopping"]["results"] == [], said
    code, said, tests = run("add", "hopping", "6 mm", "--on", "walk v2", "--passed", "--from", "README.md")
    assert code == 0 and tests["hopping"]["results"][0]["passed"] is True, said

    code, said, tests = run("add", "one-servo", "2.25 and 0.4 A", "--short", "--note", "One STS3215 with a watt meter.")
    assert code == 0 and tests["one-servo"]["results"][0]["measured"] is True, said


@pytest.mark.parametrize("words, answer", [
    (["add", "shoves", "9", "--on", "walk v77", "--from", "README.md"], "there is no such version"),
    (["add", "shoves", "9", "--on", "walk v2"], "it needs --from"),
    (["add", "shovse", "9", "--on", "walk v2"], "Did you mean shoves"),
    (["void", "shoves", "--on", "sole v1", "--why", "No such result."], "that still holds"),
    (["new", "shoves", "--group", "walking", "--name", "Again", "--what", "The same thing again.", "--run", "cd training && uv run judge.py walk"], "is there already"),
])  # fmt: skip
def test_mistakes_change_nothing(run, words, answer):
    before = results.load()["tests"]
    code, said, tests = run(*words)
    assert code and answer in said and tests == before, said
